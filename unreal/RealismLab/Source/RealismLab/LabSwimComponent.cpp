#include "LabSwimComponent.h"

#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "LabPlayerComponent.h"
#include "Materials/MaterialInterface.h"

namespace
{
	constexpr float FloatDepth = 55.f;      // capsule centre this far under the water line: the head stays above it
	constexpr float SwimSpeed = 140.f;      // cm/s, a calm breaststroke
	bool GWaterOpen = false;                // the water planes of this world no longer carry pawns (once per world)
}

ULabSwimComponent::ULabSwimComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
}

void ULabSwimComponent::BeginPlay()
{
	Super::BeginPlay();
	FParse::Value(FCommandLine::Get(), TEXT("LabWaterZ="), WaterZ);
	static TWeakObjectPtr<UWorld> OpenedIn;
	if (OpenedIn.Get() != GetWorld())
	{
		OpenedIn = GetWorld();
		int32 N = 0;
		for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
		{
			UStaticMeshComponent* M = It->GetStaticMeshComponent();
			const UMaterialInterface* Mat = M ? M->GetMaterial(0) : nullptr;
			if (It->Tags.Contains(FName("lab_water")) || (Mat && Mat->GetName().Contains(TEXT("Water")) && M->GetStaticMesh() && M->GetStaticMesh()->GetName() == TEXT("Plane")))
			{
				M->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);     // bullets (Visibility) still hit the surface
				++N;
			}
		}
		UE_LOG(LogTemp, Warning, TEXT("[swim] %d water planes open for swimming (water line %.0f cm)"), N, WaterZ);
	}
}

void ULabSwimComponent::Enter()
{
	ACharacter* C = Cast<ACharacter>(GetOwner());
	UCharacterMovementComponent* M = C->GetCharacterMovement();
	bSwimming = true;
	SavedWalkSpeed = M->MaxFlySpeed;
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
	M->MaxFlySpeed = SavedWalkSpeed > 0.f ? SavedWalkSpeed : M->MaxFlySpeed;
	M->SetMovementMode(MOVE_Walking);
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
	if (bClimbing)
	{
		// pulled up the quay wall in ~0.7 s: first up, then over the edge
		ClimbT = FMath::Min(1.f, ClimbT + DeltaTime / 0.7f);
		const FVector Up(ClimbFrom.X, ClimbFrom.Y, ClimbTo.Z);
		const FVector At = ClimbT < 0.6f ? FMath::Lerp(ClimbFrom, Up, ClimbT / 0.6f) : FMath::Lerp(Up, ClimbTo, (ClimbT - 0.6f) / 0.4f);
		C->SetActorLocation(At, false, nullptr, ETeleportType::None);
		M->Velocity = FVector::ZeroVector;
		if (ClimbT >= 1.f)
		{
			Leave();
		}
		return;
	}
	if (!bSwimming)
	{
		// fallen in: the capsule's middle under the water line with nothing to stand on near the feet
		if (P.Z < WaterZ - FloatDepth * 0.5f && M->MovementMode == MOVE_Falling)
		{
			Enter();
		}
		return;
	}
	// afloat: hold the body at the water line (no gravity in flying mode), swimming only flat
	M->Velocity.Z = 0.f;
	const float Want = WaterZ - FloatDepth;
	if (FMath::Abs(P.Z - Want) > 1.f)
	{
		P.Z = FMath::FInterpTo(P.Z, Want, DeltaTime, 4.f);
		C->SetActorLocation(P, true, nullptr, ETeleportType::None);
	}
	// standing ground under the feet again (a slipway, steps): walk out
	FHitResult G;
	if (GetWorld()->LineTraceSingleByChannel(G, P, P - FVector(0.f, 0.f, Half + 30.f), ECC_Visibility, Q) && G.ImpactPoint.Z > WaterZ - 40.f)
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
		if (GetWorld()->LineTraceSingleByChannel(Top, FVector(Over.X, Over.Y, WaterZ + 220.f), FVector(Over.X, Over.Y, WaterZ - 10.f), ECC_Visibility, Q)
			&& Top.ImpactPoint.Z > WaterZ + 10.f && Top.ImpactNormal.Z > 0.7f)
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
