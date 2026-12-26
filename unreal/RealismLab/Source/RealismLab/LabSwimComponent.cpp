#include "LabSwimComponent.h"

#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "LabPlayerComponent.h"
#include "LabBodyAnimInstance.h"
#include "Animation/AnimSequenceBase.h"
#include "Materials/MaterialInterface.h"
#include "Camera/CameraActor.h"
#include "WaterBodyActor.h"
#include "WaterBodyComponent.h"
#include "WaterBodyOceanActor.h"
#include "WaterSplineComponent.h"

namespace
{
	constexpr float FloatDepth = 15.f;      // capsule centre just under the water line: the camera (on the capsule) stays above it
	constexpr float HeadAbove = 8.f;        // cm the head bone (base of the skull) is above the water, on average over a stroke
	constexpr float SwimSpeed = 140.f;      // cm/s, a calm breaststroke
	constexpr float WadeDepth = 130.f;      // walking into the sea: swimming once the water is this deep above the feet

	bool Inside(const TArray<FVector2D>& Poly, const FVector2D& P)
	{
		bool bIn = false;
		for (int32 i = 0, j = Poly.Num() - 1; i < Poly.Num(); j = i++)
		{
			if ((Poly[i].Y > P.Y) != (Poly[j].Y > P.Y)
				&& P.X < (Poly[j].X - Poly[i].X) * (P.Y - Poly[i].Y) / (Poly[j].Y - Poly[i].Y) + Poly[i].X)
			{
				bIn = !bIn;
			}
		}
		return bIn;
	}
	bool GWaterOpen = false;                // the water planes of this world no longer carry pawns (once per world)
}

ULabSwimComponent::ULabSwimComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = true;
	bAutoActivate = true;
}

void ULabSwimComponent::BeginPlay()
{
	Super::BeginPlay();
	FParse::Value(FCommandLine::Get(), TEXT("LabWaterZ="), WaterZ);
	Surface = WaterZ;
	for (TActorIterator<AWaterBodyOcean> It(GetWorld()); It; ++It)
	{
		Ocean = *It;
		if (const UWaterSplineComponent* S = It->GetWaterSpline())
		{
			const int32 N = S->GetNumberOfSplinePoints() * 8;        // the loop, sampled every 1/8 point (curved quay corners)
			for (int32 i = 0; i < N; ++i)
			{
				const FVector W = S->GetLocationAtTime(float(i) / N, ESplineCoordinateSpace::World, true);
				Land.Add(FVector2D(W.X, W.Y));
			}
		}
		UE_LOG(LogTemp, Warning, TEXT("[swim] ocean %s, coast loop %d points"), *It->GetName(), Land.Num());
		break;
	}
	static TWeakObjectPtr<UWorld> OpenedIn;
	if (OpenedIn.Get() != GetWorld())
	{
		OpenedIn = GetWorld();
		int32 N = 0;
		for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
		{
			UStaticMeshComponent* M = It->GetStaticMeshComponent();
			// the water planes, and the district tiles' own water surfaces (one mesh per material: M_Water / MI_..Water..)
			bool bWater = It->Tags.Contains(FName("lab_water"));
			for (int32 s = 0; M && !bWater && s < M->GetNumMaterials(); ++s)
			{
				const UMaterialInterface* Mat = M->GetMaterial(s);
				bWater = Mat && Mat->GetName().Contains(TEXT("Water")) && M->GetNumMaterials() == 1;
			}
			if (bWater)
			{
				M->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);     // bullets (Visibility) still hit the surface
				M->SetCollisionResponseToChannel(ECC_Vehicle, ECR_Ignore);  // a car sinks too (its wheels know the water by this)
				M->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);   // swimming, the camera arm was pulled into the back
				++N;
			}
		}
		UE_LOG(LogTemp, Warning, TEXT("[swim] %d water planes open for swimming (water line %.0f cm)"), N, WaterZ);
	}
}

float ULabSwimComponent::SurfaceAt(const FVector& P, bool& bOcean) const
{
	bOcean = false;
	const AWaterBody* O = Ocean.Get();
	if (!O || !O->GetWaterBodyComponent() || (Land.Num() > 2 && Inside(Land, FVector2D(P.X, P.Y))))
	{
		return WaterZ;
	}
	// GetWaterSurfaceInfoAtLocation leaves the waves out: ask for them
	const auto Q = O->GetWaterBodyComponent()->TryQueryWaterInfoClosestToWorldLocation(P,
		EWaterBodyQueryFlags::ComputeLocation | EWaterBodyQueryFlags::IncludeWaves);
	if (!Q.HasValue())
	{
		return WaterZ;
	}
	bOcean = true;
	return Q.GetValue().GetWaterSurfaceLocation().Z;    // with the Gerstner waves, and the tide (the ocean actor's own height)
}

void ULabSwimComponent::SetClip(const TCHAR* Name, bool bLoop)
{
	const FString Want = Name ? Name : TEXT("");
	if (Playing == Want)
	{
		return;
	}
	Playing = Want;
	const ULabPlayerComponent* L = GetOwner()->FindComponentByClass<ULabPlayerComponent>();
	USkeletalMeshComponent* V = L ? L->GetVisible() : nullptr;
	ULabBodyAnimInstance* A = V ? Cast<ULabBodyAnimInstance>(V->GetAnimInstance()) : nullptr;
	if (!A)
	{
		return;
	}
	UAnimSequenceBase* Clip = Name ? LoadObject<UAnimSequenceBase>(nullptr, *FString::Printf(TEXT("/Game/Anim/Swim/%s_Anim_Pieter.%s_Anim_Pieter"), Name, Name)) : nullptr;
	A->SetSwim(Clip, bLoop);       // no clip imported yet: the walking pose stays (tools/unreal/import_swim.py)
}

void ULabSwimComponent::Strokes(bool bOn)
{
	if (bOn && !StrokeSound)
	{
		StrokeSound = NewObject<UAudioComponent>(GetOwner());
		StrokeSound->SetupAttachment(GetOwner()->GetRootComponent());
		StrokeSound->SetSound(LoadObject<USoundBase>(nullptr, TEXT("/Game/Lab/Fx/S_Swim.S_Swim")));     // loops (tools/props/real_fx.py)
		StrokeSound->bOverrideAttenuation = true;
		StrokeSound->AttenuationOverrides.bAttenuate = StrokeSound->AttenuationOverrides.bSpatialize = true;
		StrokeSound->AttenuationOverrides.AttenuationShapeExtents = FVector(300.f);
		StrokeSound->AttenuationOverrides.FalloffDistance = 2500.f;
		StrokeSound->bAutoDestroy = true;
		StrokeSound->RegisterComponent();
		StrokeSound->FadeIn(0.3f, 0.6f);
		UE_LOG(LogTemp, Warning, TEXT("[swim] strokes (%s)"), StrokeSound->Sound ? TEXT("sound ok") : TEXT("NO SOUND"));
	}
	else if (!bOn && StrokeSound)
	{
		StrokeSound->FadeOut(0.5f, 0.f);
		StrokeSound = nullptr;
	}
}

void ULabSwimComponent::HoldCamera()
{
	// the sample's camera follows the body into the water: in the water our own shoulder camera, kept above the surface
	ACharacter* C = Cast<ACharacter>(GetOwner());
	ULabPlayerComponent* L = C->FindComponentByClass<ULabPlayerComponent>();
	APlayerController* PC = Cast<APlayerController>(C->GetController());
	if (!C->IsLocallyControlled() || !L || !PC || !L->ShoulderCam || L->bFirstPerson)
	{
		return;
	}
	// Rafi 25-12: he did not see himself swim. Further back and higher than the aiming camera: a body lying in the water shows
	// only from above
	const FRotator V = C->GetControlRotation();
	const FVector Pivot(C->GetActorLocation().X, C->GetActorLocation().Y, Surface + 60.f);
	FVector At = Pivot + V.RotateVector(FVector(-420.f, 0.f, 45.f));
	At.Z = FMath::Max(At.Z, Surface + 70.f);
	FHitResult H;
	FCollisionQueryParams Q(TEXT("LabSwimCam"), false, C);
	Q.AddIgnoredActor(L->GetBody());
	if (GetWorld()->SweepSingleByChannel(H, Pivot, At, FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(12.f), Q))
	{
		At = H.Location;
	}
	L->ShoulderCam->SetActorLocationAndRotation(At, V);
	if (PC->GetViewTarget() != L->ShoulderCam)
	{
		PC->SetViewTargetWithBlend(L->ShoulderCam, 0.3f, VTBlend_EaseInOut, 2.f);
	}
}

void ULabSwimComponent::Enter()
{
	ACharacter* C = Cast<ACharacter>(GetOwner());
	UCharacterMovementComponent* M = C->GetCharacterMovement();
	bSwimming = true;
	SavedWalkSpeed = M->MaxFlySpeed;
	Drop = 0.f;
	M->SetMovementMode(MOVE_Flying);
	M->MaxFlySpeed = SwimSpeed;
	M->BrakingDecelerationFlying = 300.f;
	M->Velocity *= 0.3f;                                   // the splash eats the speed
	if (ULabPlayerComponent* L = C->FindComponentByClass<ULabPlayerComponent>())
	{
		L->Holster();                                      // no shooting while swimming
	}
	UE_LOG(LogTemp, Warning, TEXT("[swim] %s in the water"), *C->GetName());
}

void ULabSwimComponent::Leave()
{
	ACharacter* C = Cast<ACharacter>(GetOwner());
	UCharacterMovementComponent* M = C->GetCharacterMovement();
	bSwimming = false;
	bClimbing = false;
	Strokes(false);
	SetClip(nullptr);
	M->MaxFlySpeed = SavedWalkSpeed > 0.f ? SavedWalkSpeed : M->MaxFlySpeed;
	C->GetMesh()->AddRelativeLocation(FVector(0.f, 0.f, Drop));
	Drop = 0.f;
	M->SetMovementMode(MOVE_Walking);
	if (ULabPlayerComponent* L = C->FindComponentByClass<ULabPlayerComponent>(); L && C->IsLocallyControlled())
	{
		L->ApplyView();                                    // back to the sample's camera
	}
	UE_LOG(LogTemp, Warning, TEXT("[swim] %s out of the water"), *C->GetName());
}

void ULabSwimComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	ACharacter* C = Cast<ACharacter>(GetOwner());
	if (!C || !(C->HasAuthority() || C->IsLocallyControlled()))
	{
		return;
	}
	UCharacterMovementComponent* M = C->GetCharacterMovement();
	const float Half = C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const float Radius = C->GetCapsuleComponent()->GetScaledCapsuleRadius();
	FVector P = C->GetActorLocation();
	FCollisionQueryParams Q(TEXT("LabSwim"), false, C);
	bool bOcean = false;
	Surface = SurfaceAt(P, bOcean);
	if (bClimbing)
	{
		// pulled up the quay wall in ~1.6 s (the climbing clip): first up, then over the edge
		ClimbT = FMath::Min(1.f, ClimbT + DeltaTime / 1.6f);
		Strokes(false);
		SetClip(TEXT("climbing_to_top"), false);
		const FVector Up(ClimbFrom.X, ClimbFrom.Y, ClimbTo.Z);
		const FVector At = ClimbT < 0.6f ? FMath::Lerp(ClimbFrom, Up, ClimbT / 0.6f) : FMath::Lerp(Up, ClimbTo, (ClimbT - 0.6f) / 0.4f);
		C->SetActorLocation(At, false, nullptr, ETeleportType::None);
		M->Velocity = FVector::ZeroVector;
		HoldCamera();
		if (ClimbT >= 1.f)
		{
			Leave();
		}
		return;
	}
	if (FParse::Param(FCommandLine::Get(), TEXT("LabDebugSwim")))      // also while swimming: the sea height under the swimmer
	{
		static double Next = 0.0;
		if (GetWorld()->GetTimeSeconds() > Next)
		{
			Next = GetWorld()->GetTimeSeconds() + 2.0;
			UE_LOG(LogTemp, Warning, TEXT("[swim] at z %.0f, mode %d, vel z %.0f, water %.0f (%s)"), P.Z, (int32)M->MovementMode.GetValue(), M->Velocity.Z,
				Surface, bOcean ? TEXT("sea") : TEXT("plane"));
			FHitResult F;
			if (GetWorld()->LineTraceSingleByChannel(F, P, P - FVector(0.f, 0.f, Half + 50.f), ECC_Pawn, Q))
			{
				const UPrimitiveComponent* FC = F.GetComponent();
				const UStaticMeshComponent* SMC = Cast<UStaticMeshComponent>(FC);
				UE_LOG(LogTemp, Warning, TEXT("[swim] standing on %s / %s mesh %s mat %s at z %.0f (feet %.0f)"), F.GetActor() ? *F.GetActor()->GetName() : TEXT("-"),
					FC ? *FC->GetName() : TEXT("-"), SMC && SMC->GetStaticMesh() ? *SMC->GetStaticMesh()->GetName() : TEXT("-"),
					FC && FC->GetMaterial(F.ElementIndex >= 0 ? F.ElementIndex : 0) ? *FC->GetMaterial(F.ElementIndex >= 0 ? F.ElementIndex : 0)->GetName() : TEXT("-"),
					F.ImpactPoint.Z, P.Z - Half);
			}
		}
	}
	if (!bSwimming)
	{
		// fallen in: the capsule's middle under the water line with nothing to stand on near the feet
		if (P.Z < Surface - FloatDepth && M->MovementMode == MOVE_Falling)
		{
			Enter();
		}
		// or walked into the sea off the beach until the water is deep enough
		else if (bOcean && M->MovementMode == MOVE_Walking && Surface - (P.Z - Half) > WadeDepth)
		{
			Enter();
		}
		return;
	}
	// treading water when still, the breaststroke when moving
	const bool bMoving = M->Velocity.Size2D() > 40.f;
	SetClip(bMoving ? TEXT("swimming") : TEXT("treading_water"));
	Strokes(bMoving);
	// the clips keep the head at different heights (upright treading water, flat in the stroke): the body is moved in the
	// capsule until the head is out of the water, slowly, so the bob of the stroke stays
	const ULabPlayerComponent* L = C->FindComponentByClass<ULabPlayerComponent>();
	if (const USkeletalMeshComponent* Vis = L ? L->GetVisible() : nullptr)
	{
		const float Was = Drop;
		Drop = FMath::Clamp(Drop + (Vis->GetSocketLocation(TEXT("head")).Z - Surface - HeadAbove) * FMath::Min(1.f, DeltaTime * 2.5f), -110.f, 110.f);
		C->GetMesh()->AddRelativeLocation(FVector(0.f, 0.f, Was - Drop));
	}
	// afloat: hold the body at the water line (no gravity in flying mode), swimming only flat
	M->Velocity.Z = 0.f;
	const float Want = Surface - FloatDepth;      // on the sea: rides the waves (the interp below keeps it calm)
	if (FMath::Abs(P.Z - Want) > 1.f)
	{
		P.Z = FMath::FInterpTo(P.Z, Want, DeltaTime, 4.f);
		C->SetActorLocation(P, true, nullptr, ETeleportType::None);
	}
	HoldCamera();
	// standing ground under the feet again (a slipway, steps): walk out
	FHitResult G;
	if (GetWorld()->LineTraceSingleByChannel(G, P, P - FVector(0.f, 0.f, Half + 30.f), ECC_Visibility, Q) && G.ImpactPoint.Z > Surface - 40.f)
	{
		Leave();
		return;
	}
	// climbing out: pushing against a wall whose top is within ~1.7 m above the water: after 0.3 s pulled up onto it
	const FVector Dir = M->GetCurrentAcceleration().GetSafeNormal2D();
	FHitResult W;
	if (!Dir.IsNearlyZero() && GetWorld()->SweepSingleByChannel(W, P, P + Dir * (Radius + 25.f), FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(15.f), Q))
	{
		FHitResult Top;
		const FVector Over = W.ImpactPoint + Dir * 45.f;
		if (GetWorld()->LineTraceSingleByChannel(Top, FVector(Over.X, Over.Y, Surface + 220.f), FVector(Over.X, Over.Y, Surface - 10.f), ECC_Visibility, Q)
			&& Top.ImpactPoint.Z > Surface + 10.f && Top.ImpactNormal.Z > 0.7f)
		{
			PushTime += DeltaTime;
			if (PushTime > 0.3f)
			{
				bClimbing = true;
				ClimbT = 0.f;
				ClimbFrom = P;
				ClimbTo = Top.ImpactPoint + FVector(0.f, 0.f, Half + 2.f);
				PushTime = 0.f;
				UE_LOG(LogTemp, Warning, TEXT("[swim] %s climbs out onto %s"), *C->GetName(), Top.GetActor() ? *Top.GetActor()->GetName() : TEXT("-"));
			}
			return;
		}
	}
	PushTime = 0.f;
}
