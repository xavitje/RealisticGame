#include "LabPlayerComponent.h"

#include "LabBodyAnimInstance.h"
#include "LabCombatComponent.h"
#include "LabHUD.h"
#include "PasserbySubsystem.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Net/UnrealNetwork.h"
#include "Containers/Ticker.h"
#include "UObject/ConstructorHelpers.h"
#include "UnrealClient.h"

namespace
{
	struct FGearSpec
	{
		const TCHAR* Low;      // upper body while in the hand: held forward at the hip (retargeted to Pieter)
		const TCHAR* Hold;     // ... while aiming (right mouse)
		const TCHAR* Mesh;
		const TCHAR* Bone;
		FTransform Holster;
		FTransform Hand;
	};
	// Rafi's props (tools/props/gear.py: X = barrel/beam forward). Offsets from the bone's position in actor axes,
	// pinned to the bone at BeginPlay (Rafi 29-11: offsets from the capsule centre left them floating).
	const FGearSpec GearSpecs[] = {
		// rifle slung across the back, muzzle up over the right shoulder
		{TEXT("/Game/Anim/Pieter/Hold/MF_Rifle_Walk_Fwd_Pieter.MF_Rifle_Walk_Fwd_Pieter"),
		 TEXT("/Game/Anim/Pieter/Hold/MF_Rifle_Idle_ADS_Pieter.MF_Rifle_Idle_ADS_Pieter"), TEXT("/Game/Lab/Gear/rifle/rifle/StaticMeshes/rifle.rifle"), TEXT("spine_04"),
		 FTransform(FRotator(35.f, 90.f, 0.f), FVector(-24.f, -4.f, -4.f)), FTransform(FRotator::ZeroRotator, FVector(-20.f, 0.f, -6.f))},
		// pistol in a holster on the outside of the right thigh, muzzle down, grip to the back
		{TEXT("/Game/Anim/Pieter/Hold/MF_Pistol_Walk_Fwd_Pieter.MF_Pistol_Walk_Fwd_Pieter"),
		 TEXT("/Game/Anim/Pieter/Hold/MF_Pistol_Idle_ADS_Pieter.MF_Pistol_Idle_ADS_Pieter"), TEXT("/Game/Lab/Gear/pistol/pistol/StaticMeshes/pistol.pistol"), TEXT("thigh_r"),
		 FTransform(FRotator(-90.f, 0.f, 0.f), FVector(0.f, 9.f, -20.f)), FTransform(FRotator::ZeroRotator, FVector(-6.f, 0.f, -4.f))},
		// flashlight in a loop on the left of the belt, beam down
		{TEXT("/Game/Anim/Pieter/Hold/MF_Pistol_Walk_Fwd_Pieter.MF_Pistol_Walk_Fwd_Pieter"),
		 TEXT("/Game/Anim/Pieter/Hold/MF_Pistol_Idle_ADS_Pieter.MF_Pistol_Idle_ADS_Pieter"), TEXT("/Game/Lab/Gear/flashlight/flashlight/StaticMeshes/flashlight.flashlight"), TEXT("pelvis"),
		 FTransform(FRotator(-90.f, 0.f, 0.f), FVector(5.f, -17.f, -2.f)), FTransform(FRotator::ZeroRotator, FVector(-3.f, 0.f, 0.f))},
	};
	const FVector BeltOffset(0.f, 0.f, -9.f);   // from the pelvis: on the trousers, below the jumper
	constexpr float BeltScale = 1.12f;          // made for the guard (Jan); Pieter is wider
}

ULabPlayerComponent::ULabPlayerComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork;    // after the bones of this frame
	SetIsReplicatedByDefault(true);
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Leather(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	LeatherBase = Leather.Object;
}

void ULabPlayerComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ULabPlayerComponent, InHand);
	DOREPLIFETIME(ULabPlayerComponent, Carried);
	DOREPLIFETIME(ULabPlayerComponent, bAiming);
	DOREPLIFETIME_CONDITION(ULabPlayerComponent, BodyClass, COND_InitialOnly);
}

ACharacter* ULabPlayerComponent::Owner() const
{
	return Cast<ACharacter>(GetOwner());
}

void ULabPlayerComponent::BeginPlay()
{
	Super::BeginPlay();
	ACharacter* C = Owner();
	if (!C)
	{
		return;
	}
	if (!BodyClass)
	{
		BodyClass = LoadClass<AActor>(nullptr, TEXT("/Game/MetaHumans/Pieter_Heist/BP_Pieter_Heist.BP_Pieter_Heist_C"));
	}
	SpawnBody();
	BuildGear();
	PlaceGear();
	// a spawned pawn begins play before its player possesses it: the local setup waits for the restart
	C->ReceiveRestartedDelegate.AddDynamic(this, &ULabPlayerComponent::OnRestarted);
	OnRestarted(C);
}

void ULabPlayerComponent::OnRestarted(APawn* Pawn)
{
	ACharacter* C = Owner();
	if (!bLocalSetup && C && C->IsLocallyControlled() && Cast<APlayerController>(C->GetController()) && C->InputComponent)
	{
		bLocalSetup = true;
		// Rafi 29-11: switching the sample's camera off and on for first person left it at his side afterwards; it
		// now stays on, and first person views through a camera actor at the eyes (aimed by the view, every tick)
		FActorSpawnParameters P;
		P.Owner = C;
		FirstCam = GetWorld()->SpawnActor<ACameraActor>(P);
		FirstCam->GetCameraComponent()->SetConstraintAspectRatio(false);
		FirstCam->GetCameraComponent()->SetFieldOfView(85.f);
		// not attached: placed every tick after the bones (attached to the head it turned with the head's late pose
		// changes, and looking through the sights it rolled sideways, 30-11)
		// aiming in third person: our own camera over the right shoulder (the sample's aim camera kept Pieter's head
		// in front of the crosshair, 30-11)
		ShoulderCam = GetWorld()->SpawnActor<ACameraActor>(P);
		ShoulderCam->GetCameraComponent()->SetConstraintAspectRatio(false);
		ShoulderCam->GetCameraComponent()->SetFieldOfView(75.f);
		BindInput();
		TestArgs();
	}
}

void ULabPlayerComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Body)
	{
		Body->Destroy();
	}
	if (FirstCam)
	{
		FirstCam->Destroy();
	}
	if (ShoulderCam)
	{
		ShoulderCam->Destroy();
	}
	Super::EndPlay(Reason);
}

void ULabPlayerComponent::SpawnBody()
{
	ACharacter* C = Owner();
	Visible = C->GetMesh();
	if (!BodyClass)
	{
		return;        // keep the mannequin visible
	}
	FActorSpawnParameters P;
	P.Owner = C;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	USkeletalMeshComponent* Driver = C->GetMesh();
	Body = GetWorld()->SpawnActor<AActor>(BodyClass, FTransform(C->GetActorRotation(), Driver->GetComponentLocation()), P);
	if (!Body)
	{
		return;
	}
	Body->AttachToComponent(Driver, FAttachmentTransformRules::KeepWorldTransform);
	if (UPasserbySubsystem* S = GetWorld()->GetSubsystem<UPasserbySubsystem>())
	{
		S->AddPerson(Body);      // hair and beard only when near the camera, like the passers-by (M2: 10 enemies cost 10 fps)
	}
	// the sample's mannequin keeps animating (motion matching) but is not drawn; every MetaHuman part follows its bones
	Driver->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Driver->SetHiddenInGame(true);
	USkeletalMeshComponent* BodyMesh = nullptr;
	for (USkeletalMeshComponent* S : TInlineComponentArray<USkeletalMeshComponent*>(Body))
	{
		if (S->GetName() == TEXT("Body"))
		{
			BodyMesh = S;
		}
	}
	for (USkeletalMeshComponent* S : TInlineComponentArray<USkeletalMeshComponent*>(Body))
	{
		// leader pose copies bone transforms in component space: a follower must sit exactly where the driver sits,
		// or the body is drawn turned (Rafi 29-11: running sideways)
		S->SetWorldLocationAndRotation(Driver->GetComponentLocation(), Driver->GetComponentQuat());
		if (S == BodyMesh)
		{
			// the body copies the driver and raises the arms with a hold pose (ULabBodyAnimInstance)
			S->SetLeaderPoseComponent(nullptr);
			S->SetAnimInstanceClass(ULabBodyAnimInstance::StaticClass());
			S->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			if (ULabBodyAnimInstance* A = Cast<ULabBodyAnimInstance>(S->GetAnimInstance()))
			{
				A->SetDriver(Driver);
			}
			S->AddTickPrerequisiteComponent(Driver);
			if (FParse::Param(FCommandLine::Get(), TEXT("LabNoBodyPost")))
			{
				S->SetDisablePostProcessBlueprint(true);
			}
			continue;
		}
		S->SetLeaderPoseComponent(BodyMesh ? BodyMesh : Driver, true);
		if (S->GetName() == TEXT("SkeletalMesh") && !FParse::Param(FCommandLine::Get(), TEXT("LabOutfitHands")))
		{
			// the heist outfit carries its own hands, skinned to the wrist only: they stayed open over Pieter's
			// bending fingers (Rafi 29-11: "houdt het wapen niet echt vast"); draw the body's hands instead
			S->HideBoneByName(TEXT("hand_r"), PBO_None);
			S->HideBoneByName(TEXT("hand_l"), PBO_None);
		}
		// Rafi 29-11: "a see-through second head while running": the face was drawn with last frame's body pose
		S->AddTickPrerequisiteComponent(BodyMesh ? BodyMesh : Driver);
		if (S->GetName() == TEXT("Face"))
		{
			HeadParts.Add(S);
		}
	}
	Visible = BodyMesh ? BodyMesh : Driver;
	for (USkinnedMeshComponent* K : TInlineComponentArray<USkinnedMeshComponent*>(Body))
	{
		UE_LOG(LogTemp, Warning, TEXT("[lab] body part %s (%s) mesh %s leader %s visible %d"), *K->GetName(), *K->GetClass()->GetName(),
		       K->GetSkinnedAsset() ? *K->GetSkinnedAsset()->GetName() : TEXT("-"),
		       K->LeaderPoseComponent.IsValid() ? *K->LeaderPoseComponent->GetName() : TEXT("-"), K->IsVisible());
	}
	for (UPrimitiveComponent* P2 : TInlineComponentArray<UPrimitiveComponent*>(Body))
	{
		if (!P2->IsA<USkeletalMeshComponent>() && P2->GetClass()->GetName().Contains(TEXT("Groom")))
		{
			HeadParts.Add(P2);       // hair, brows, lashes: not in front of the first-person eyes
		}
	}
}

void ULabPlayerComponent::BuildGear()
{
	ACharacter* C = Owner();
	for (const FGearSpec& S : GearSpecs)
	{
		FLabGear G;
		G.Mesh = NewObject<UStaticMeshComponent>(C);
		G.Mesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, S.Mesh));
		G.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		G.Mesh->SetupAttachment(Visible, S.Bone);
		G.Mesh->RegisterComponent();
		G.HolsterBone = S.Bone;
		G.HolsterOffset = S.Holster;
		G.HandOffset = S.Hand;
		Gear.Add(G);
		HoldPoses.Add(LoadObject<UAnimSequenceBase>(nullptr, S.Hold));
		LowPoses.Add(LoadObject<UAnimSequenceBase>(nullptr, S.Low));
	}
	// the black duty belt of the museum heist props; its glTF materials came in white: black leather in code
	// (shortcut: flat colour, until the belt textures are fixed)
	Belt = NewObject<UStaticMeshComponent>(C);
	Belt->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Heist/Props/duty_belt/duty_belt/StaticMeshes/duty_belt.duty_belt")));
	Belt->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Belt->SetupAttachment(Visible, TEXT("pelvis"));
	Belt->RegisterComponent();
	Belt->SetWorldLocationAndRotation(Visible->GetSocketLocation(TEXT("pelvis")) + C->GetActorQuat().RotateVector(BeltOffset), C->GetActorQuat());
	Belt->SetWorldScale3D(FVector(BeltScale));
	Belt->AttachToComponent(Visible, FAttachmentTransformRules::KeepWorldTransform, TEXT("pelvis"));
	for (int32 i = 0; i < Belt->GetNumMaterials(); ++i)
	{
		if (UMaterialInstanceDynamic* M = Belt->CreateDynamicMaterialInstance(i, LeatherBase))
		{
			M->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.012f, 0.012f, 0.013f));
		}
	}
}

void ULabPlayerComponent::PlaceGear()
{
	ACharacter* C = Owner();
	if (!C)
	{
		return;
	}
	USkeletalMeshComponent* M = Visible ? Visible.Get() : C->GetMesh();
	const FQuat Q = C->GetActorQuat();
	if (ULabBodyAnimInstance* A = Cast<ULabBodyAnimInstance>(M->GetAnimInstance()))
	{
		A->SetHoldPoses(LowPoses.IsValidIndex(InHand) ? LowPoses[InHand].Get() : nullptr, HoldPoses.IsValidIndex(InHand) ? HoldPoses[InHand].Get() : nullptr);
		A->SetAiming(bAiming);
	}
	for (int32 i = 0; i < Gear.Num(); ++i)
	{
		FLabGear& G = Gear[i];
		const bool bHand = i == InHand;
		const FName Bone = bHand ? FName(TEXT("hand_r")) : G.HolsterBone;
		const FTransform& O = bHand ? G.HandOffset : G.HolsterOffset;
		G.Mesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
		G.Mesh->SetWorldLocationAndRotation(M->GetSocketLocation(Bone) + Q.RotateVector(O.GetLocation()), Q * O.GetRotation());
		G.Mesh->AttachToComponent(M, FAttachmentTransformRules::KeepWorldTransform, Bone);
	}
}

void ULabPlayerComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	ACharacter* C = Owner();
	if (C && C->IsLocallyControlled() && Cast<APlayerController>(C->GetController()))     // enemies aim via SetAimingAI
	{
		// Rafi 29-11: "pas richten als je op rechtermuisknop klikt": right mouse is the sample's aim; only with an item
		if (FParse::Param(FCommandLine::Get(), TEXT("LabAim")) && Gear.IsValidIndex(InHand) && !GetSampleFlag(TEXT("WantsToAim")))
		{
			SetSampleFlag(TEXT("WantsToAim"), true);    // test: as if right mouse is held (the sample's aim camera too)
		}
		const bool bWant = Gear.IsValidIndex(InHand) && GetSampleFlag(TEXT("WantsToAim"));
		if (bWant != bAiming)
		{
			bAiming = bWant;
			OnRep_Aiming();
			if (GetOwnerRole() < ROLE_Authority)
			{
				ServerSetAiming(bAiming);
			}
			UpdateStrafe();
			APlayerController* PC = Cast<APlayerController>(C->GetController());
			if (PC && ShoulderCam && !bFirstPerson)
			{
				PlaceShoulderCam();
				PC->SetViewTargetWithBlend(bAiming ? Cast<AActor>(ShoulderCam) : Cast<AActor>(C), 0.18f, VTBlend_EaseInOut, 2.f);
			}
		}
		if (bAiming && !bFirstPerson)
		{
			PlaceShoulderCam();
		}
	}
	if (FirstCam && bFirstPerson && C)
	{
		// eyes: a steady point above the capsule plus a tenth of the head's own movement (Rafi 29-11: glued to the head
		// bone the view shook with every step, even standing); looking where the player looks
		const FRotator V = C->GetControlRotation();
		const FQuat Yaw = FRotator(0.f, V.Yaw, 0.f).Quaternion();
		const FVector Head = Visible->GetSocketLocation(TEXT("head")) + Yaw.RotateVector(FVector(12.f, 0.f, 6.f));
		const FVector Steady(C->GetActorLocation().X, C->GetActorLocation().Y, Head.Z);
		const FVector Target = FMath::Lerp(Steady + Yaw.RotateVector(FVector(12.f, 0.f, 0.f)), Head, 0.1f);
		EyeZ = EyeZ == 0.f ? Target.Z : FMath::FInterpTo(EyeZ, Target.Z, DeltaTime, 4.f);    // smooth the bob
		FVector Eye(Target.X, Target.Y, EyeZ);
		// aiming: the eye goes behind the gun's sights (top of the gun, rear third) in ~0.15 s (M2: the sights sat low
		// right of the crosshair); shortcut: the sight point from the mesh bounds, per-weapon sight sockets later
		SightAlpha = FMath::FInterpConstantTo(SightAlpha, bAiming && Gear.IsValidIndex(InHand) ? 1.f : 0.f, DeltaTime, 7.f);
		if (SightAlpha > 0.f && Gear.IsValidIndex(InHand) && Gear[InHand].Mesh->GetStaticMesh())
		{
			const UStaticMeshComponent* M = Gear[InHand].Mesh;
			const FBox B = M->GetStaticMesh()->GetBoundingBox();
			const FVector SightLocal(B.Min.X + 0.3f * (B.Max.X - B.Min.X), B.GetCenter().Y, B.Max.Z);
			const FVector Sight = M->GetComponentTransform().TransformPosition(SightLocal) - V.Vector() * 18.f - FVector(0.f, 0.f, 3.f);   // the scope's axis, ~3 cm below its top
			Eye = FMath::Lerp(Eye, Sight, FMath::SmoothStep(0.f, 1.f, SightAlpha));
		}
		FirstCam->SetActorLocationAndRotation(Eye, V);
		if (FParse::Param(FCommandLine::Get(), TEXT("LabDebugCam")))
		{
			// shake test: how far the eye moves up/down and sideways (relative to the capsule) per frame
			const FVector Rel = Yaw.UnrotateVector(FirstCam->GetActorLocation() - C->GetActorLocation());
			UE_LOG(LogTemp, Warning, TEXT("[cam] side %.1f up %.1f head side %.1f up %.1f"), Rel.Y, Rel.Z,
			       Yaw.UnrotateVector(Head - C->GetActorLocation()).Y, Yaw.UnrotateVector(Head - C->GetActorLocation()).Z);
		}
	}
	if (C && FParse::Param(FCommandLine::Get(), TEXT("LabDebugYaw")))
	{
		static double Last = 0.0;
		if (FPlatformTime::Seconds() - Last > 2.0)
		{
			Last = FPlatformTime::Seconds();
			UE_LOG(LogTemp, Warning, TEXT("[yaw] pitch control %.0f cam %s sight %.2f"), C->GetControlRotation().Pitch,
			       FirstCam ? *FirstCam->GetActorRotation().ToString() : TEXT("-"), SightAlpha);
			UE_LOG(LogTemp, Warning, TEXT("[yaw] fp %d control %.0f actor %.0f driver-root %.0f body-pelvis %.0f"), bFirstPerson,
			       C->GetControlRotation().Yaw, C->GetActorRotation().Yaw,
			       C->GetMesh()->GetSocketRotation(TEXT("root")).Yaw, Visible ? Visible->GetSocketRotation(TEXT("pelvis")).Yaw : 0.f);
		}
	}
	if (C && C->IsLocallyControlled() && Cast<APlayerController>(C->GetController()) && FParse::Param(FCommandLine::Get(), TEXT("LabRun")))
	{
		C->AddMovementInput(C->GetControlRotation().Vector());     // tests: keep running forward (screenshots in motion)
	}
	if (!C || !Gear.IsValidIndex(InHand) || !Visible)
	{
		return;
	}
	if (ULabBodyAnimInstance* A = Cast<ULabBodyAnimInstance>(Visible->GetAnimInstance()))
	{
		A->SetAimPitch(FRotator::NormalizeAxis(C->GetBaseAimRotation().Pitch));
	}
	// the item in the hand, placed by the hands of the aim pose (Rafi 29-11: it floated beside open hands): the grip in
	// the right palm, the barrel along right hand -> left hand when the left hand is ahead (rifle), else along the
	// view (pistol, lamp). HandOffset = grip position in the item's own axes (cm, X forward, Z up).
	// Shortcut: hand positions instead of a grip socket per weapon; per-weapon sockets come with shooting (M2).
	FLabGear& G = Gear[InHand];
	static double LastLog = 0.0;
	if (FParse::Param(FCommandLine::Get(), TEXT("LabDebugHands")) && FPlatformTime::Seconds() - LastLog > 5.0)
	{
		LastLog = FPlatformTime::Seconds();
		UE_LOG(LogTemp, Warning, TEXT("[lab] hands: LOD %d, post %s, index_02_r %s, anim %s"), Visible->GetPredictedLODLevel(),
		       Visible->GetPostProcessInstance() ? *Visible->GetPostProcessInstance()->GetClass()->GetName() : TEXT("none"),
		       *(Visible->GetBoneSpaceTransforms().IsValidIndex(Visible->GetBoneIndex(TEXT("index_02_r"))) ? Visible->GetBoneSpaceTransforms()[Visible->GetBoneIndex(TEXT("index_02_r"))].Rotator().ToString() : FString(TEXT("?"))),
		       Visible->GetAnimInstance() ? *Visible->GetAnimInstance()->GetClass()->GetName() : TEXT("none"));
	}
	const FVector R = Visible->GetSocketLocation(TEXT("hand_r"));
	const FVector L = Visible->GetSocketLocation(TEXT("hand_l"));
	const FVector Palm = (R + Visible->GetSocketLocation(TEXT("middle_metacarpal_r"))) * 0.5f;
	// third person: along the body (Rafi 29-11: "het wapen draait mee" with the camera); first person: along the view
	const FRotator View = bFirstPerson ? FRotator(C->GetBaseAimRotation().Pitch, C->GetBaseAimRotation().Yaw, 0.f)
	                                   : FRotator(0.f, C->GetActorRotation().Yaw, 0.f);
	FVector Fwd = View.Vector();
	// first person, aiming: the gun exactly along the view, so the sights sit on the crosshair (the aim clip held it
	// ~10 degrees left; the hands are mostly out of view there)
	if (FVector::DotProduct(L - R, Fwd) > 15.f && !(bFirstPerson && bAiming))
	{
		Fwd = (L - R).GetSafeNormal();
	}
	const FQuat Q = FRotationMatrix::MakeFromXZ(Fwd, FVector::UpVector).ToQuat();
	G.Mesh->SetWorldLocationAndRotation(Palm - Q.RotateVector(G.HandOffset.GetLocation()), Q);
}

void ULabPlayerComponent::ToggleGear(int32 Index)
{
	const int32 Want = (Index == InHand || !Gear.IsValidIndex(Index)) ? INDEX_NONE : Index;
	if (GetOwnerRole() < ROLE_Authority)
	{
		ServerSetInHand(Want);
	}
	InHand = Want;      // locally at once; the server replicates it to the others
	PlaceGear();
	UpdateStrafe();
}

void ULabPlayerComponent::ServerSetInHand_Implementation(int32 Index)
{
	InHand = Gear.IsValidIndex(Index) ? Index : INDEX_NONE;
	PlaceGear();
	UpdateStrafe();
}

void ULabPlayerComponent::Interact()
{
	ServerInteract();     // the server decides, so two players cannot take the same bag
}

void ULabPlayerComponent::ServerInteract_Implementation()
{
	ACharacter* C = Owner();
	if (!C)
	{
		return;
	}
	constexpr float Reach = 250.f;      // cm from the capsule centre: an item on the street ±2 m ahead
	ULabCombatComponent* Mine = C->FindComponentByClass<ULabCombatComponent>();
	if (Mine && Mine->IsDown())
	{
		return;
	}
	// M2: a team mate who is down nearby comes first: help him up (takes a few seconds, ULabCombatComponent)
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		ULabCombatComponent* K = It->FindComponentByClass<ULabCombatComponent>();
		if (*It != C && It->IsPlayerControlled() && K && K->IsDown() && FVector::Dist(K->GetDownLocation(), C->GetActorLocation()) < Reach)
		{
			K->StartRevive(C);
			return;
		}
	}
	if (Carried)
	{
		// put it down in front of the feet
		Carried->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
		const FVector Feet = C->GetActorLocation() - FVector(0.f, 0.f, C->GetSimpleCollisionHalfHeight());
		Carried->SetActorLocationAndRotation(Feet + C->GetActorForwardVector() * 70.f, FRotator(0.f, C->GetActorRotation().Yaw, 0.f));
		Carried = nullptr;
		return;
	}
	AActor* Best = nullptr;
	float BestD = Reach;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		const float D = FVector::Dist(It->GetActorLocation(), C->GetActorLocation());
		if (It->Tags.Contains(FName("lab_pickup")) && D < BestD && !It->GetAttachParentActor())
		{
			Best = *It;
			BestD = D;
		}
	}
	if (Best)
	{
		// carried on the back, like the rifle: the bag hangs from the upper back
		USkeletalMeshComponent* M = C->GetMesh();
		const FQuat Q = C->GetActorQuat();
		Best->SetActorLocationAndRotation(M->GetSocketLocation(TEXT("spine_03")) + Q.RotateVector(FVector(-28.f, 0.f, -5.f)), Q);
		Best->AttachToComponent(M, FAttachmentTransformRules::KeepWorldTransform, TEXT("spine_03"));
		Carried = Best;
	}
	UE_LOG(LogTemp, Warning, TEXT("[lab] interact: carrying %s"), Carried ? *Carried->GetName() : TEXT("nothing"));
}

void ULabPlayerComponent::ToggleView()
{
	bFirstPerson = !bFirstPerson;
	ApplyView();
	UpdateStrafe();
	ACharacter* C = Owner();
	if (C && !bFirstPerson && C->GetController())
	{
		// back in third person: the camera behind the body you SEE. The sample keeps the mesh's root turned away from
		// the capsule until a turn-in-place catches up (measured 30-11: capsule at -150 deg, root still at 0), so turning
		// to the capsule's yaw left the camera at his side (Rafi 29-11). The mannequin's root faces +Y: +90 deg.
		const float BodyYaw = C->GetMesh()->GetSocketRotation(TEXT("root")).Yaw + 90.f;
		C->GetController()->SetControlRotation(FRotator(C->GetControlRotation().Pitch, BodyYaw, 0.f));
	}
}

void ULabPlayerComponent::SetSampleFlag(const TCHAR* Prefix, bool bOn)
{
	// the sample keeps its wishes in a blueprint struct "CharacterInputState" (Wants to Strafe/Aim/...); blueprint
	// member names carry a suffix, so match the start
	ACharacter* C = Owner();
	FStructProperty* State = C ? CastField<FStructProperty>(C->GetClass()->FindPropertyByName(TEXT("CharacterInputState"))) : nullptr;
	if (!State)
	{
		UE_LOG(LogTemp, Warning, TEXT("[lab] sample flag %s: no CharacterInputState on %s"), Prefix, C ? *C->GetClass()->GetName() : TEXT("-"));
		return;
	}
	void* Data = State->ContainerPtrToValuePtr<void>(C);
	int32 Hits = 0;
	FString Names;
	for (TFieldIterator<FProperty> It(State->Struct); It; ++It)
	{
		Names += It->GetName() + TEXT(" ");
		FBoolProperty* B = CastField<FBoolProperty>(*It);
		if (B && It->GetName().StartsWith(Prefix))
		{
			B->SetPropertyValue_InContainer(Data, bOn);
			++Hits;
		}
	}
	UE_LOG(LogTemp, Warning, TEXT("[lab] sample flag %s=%d: %d fields set (fields: %s)"), Prefix, bOn, Hits, *Names);
}

bool ULabPlayerComponent::GetSampleFlag(const TCHAR* Prefix) const
{
	ACharacter* C = Owner();
	FStructProperty* State = C ? CastField<FStructProperty>(C->GetClass()->FindPropertyByName(TEXT("CharacterInputState"))) : nullptr;
	if (!State)
	{
		return false;
	}
	const void* Data = State->ContainerPtrToValuePtr<void>(C);
	for (TFieldIterator<FBoolProperty> It(State->Struct); It; ++It)
	{
		if (It->GetName().StartsWith(Prefix))
		{
			return It->GetPropertyValue_InContainer(Data);
		}
	}
	return false;
}

void ULabPlayerComponent::PlayAction(UAnimSequenceBase* Clip, float Weight)
{
	if (ULabBodyAnimInstance* A = Visible ? Cast<ULabBodyAnimInstance>(Visible->GetAnimInstance()) : nullptr)
	{
		A->PlayAction(Clip, Weight);
	}
}

void ULabPlayerComponent::SetAimingAI(bool bOn)
{
	const bool bWant = bOn && Gear.IsValidIndex(InHand);
	if (bWant != bAiming)
	{
		bAiming = bWant;
		OnRep_Aiming();
		UpdateStrafe();
	}
}

void ULabPlayerComponent::ServerSetAiming_Implementation(bool bOn)
{
	bAiming = bOn && Gear.IsValidIndex(InHand);
	OnRep_Aiming();
}

void ULabPlayerComponent::OnRep_Aiming()
{
	if (ULabBodyAnimInstance* A = Visible ? Cast<ULabBodyAnimInstance>(Visible->GetAnimInstance()) : nullptr)
	{
		A->SetAiming(bAiming);
	}
}

void ULabPlayerComponent::UpdateStrafe()
{
	// Rafi 29-11: after first person the third-person camera looked at his side: in first person the body turns with
	// the view (the sample's strafe mode), so back in third person the camera is behind him
	// (only in first person: the sample's strafe camera in third person zooms in to an aim view over the shoulder)
	// 30-11: aiming in third person too: he faces where the crosshair is (our shoulder camera replaces the sample's)
	SetSampleFlag(TEXT("WantsToStrafe"), bFirstPerson || bAiming);
}

void ULabPlayerComponent::PlaceShoulderCam()
{
	ACharacter* C = Owner();
	if (!ShoulderCam || !C)
	{
		return;
	}
	// behind the right shoulder at head height, looking where the player looks; pulled in front of walls
	const FRotator V = C->GetControlRotation();
	const FVector Pivot = C->GetActorLocation() + FVector(0.f, 0.f, C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() * 0.72f);
	FVector Want = Pivot + V.RotateVector(FVector(-140.f, 48.f, 8.f));
	FHitResult H;
	FCollisionQueryParams Q(TEXT("LabShoulderCam"), false, C);
	if (Body)
	{
		Q.AddIgnoredActor(Body);
	}
	if (GetWorld()->SweepSingleByChannel(H, Pivot, Want, FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(12.f), Q))
	{
		Want = H.Location;
	}
	ShoulderCam->SetActorLocationAndRotation(Want, V);
}

void ULabPlayerComponent::ApplyView()
{
	ACharacter* C = Owner();
	// third person is the sample's own camera rig (never switched off); first person views through FirstCam
	if (APlayerController* PC = Cast<APlayerController>(C->GetController()))
	{
		if (bFirstPerson && FirstCam)
		{
			PC->SetViewTarget(FirstCam);
		}
		else if (bAiming && ShoulderCam)
		{
			PlaceShoulderCam();
			PC->SetViewTarget(ShoulderCam);
		}
		else
		{
			PC->SetViewTarget(C);
		}
	}
	for (UPrimitiveComponent* P : HeadParts)
	{
		P->SetVisibility(!bFirstPerson);
	}
}

void ULabPlayerComponent::BindInput()
{
	ACharacter* C = Owner();
	APlayerController* PC = Cast<APlayerController>(C->GetController());
	UEnhancedInputComponent* In = Cast<UEnhancedInputComponent>(C->InputComponent);
	if (!PC || !In)
	{
		return;
	}
	auto NewAction = [this](const TCHAR* Name)
	{
		UInputAction* A = NewObject<UInputAction>(this, Name);
		A->ValueType = EInputActionValueType::Boolean;
		return A;
	};
	Context = NewObject<UInputMappingContext>(this, TEXT("IMC_Lab"));
	ViewAction = NewAction(TEXT("IA_LabView"));
	HolsterAction = NewAction(TEXT("IA_LabHolster"));
	InteractAction = NewAction(TEXT("IA_LabInteract"));
	PauseAction = NewAction(TEXT("IA_LabPause"));
	Context->MapKey(InteractAction, EKeys::E);
	Context->MapKey(PauseAction, EKeys::Escape);
	Context->MapKey(ViewAction, EKeys::V);
	Context->MapKey(HolsterAction, EKeys::X);
	const FKey Keys[] = {EKeys::One, EKeys::Two, EKeys::Three};
	for (int32 i = 0; i < Gear.Num() && i < 3; ++i)
	{
		UInputAction* A = NewAction(*FString::Printf(TEXT("IA_LabGear%d"), i + 1));
		Context->MapKey(A, Keys[i]);
		GearActions.Add(A);
		In->BindAction(A, ETriggerEvent::Started, this, &ULabPlayerComponent::ToggleGear, i);
	}
	In->BindAction(ViewAction, ETriggerEvent::Started, this, &ULabPlayerComponent::ToggleView);
	In->BindAction(HolsterAction, ETriggerEvent::Started, this, &ULabPlayerComponent::Holster);
	In->BindAction(InteractAction, ETriggerEvent::Started, this, &ULabPlayerComponent::Interact);
	In->BindAction(PauseAction, ETriggerEvent::Started, this, &ULabPlayerComponent::Pause);
	if (UEnhancedInputLocalPlayerSubsystem* S = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
	{
		S->AddMappingContext(Context, 1);    // above the sample's IMC_Sandbox
	}
}

void ULabPlayerComponent::Pause()
{
	APlayerController* PC = Owner() ? Cast<APlayerController>(Owner()->GetController()) : nullptr;
	if (ALabHUD* H = PC ? Cast<ALabHUD>(PC->GetHUD()) : nullptr)
	{
		H->TogglePause();
	}
}

void ULabPlayerComponent::TestArgs()
{
	int32 GearNo = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabGear="), GearNo)) ToggleGear(GearNo - 1);
	if (FParse::Param(FCommandLine::Get(), TEXT("LabFirst"))) ToggleView();
	// -LabFirst -LabLook=90: in first person turn the view after 100 s, back to third person after 115 s (after the start-up stall)
	float Look = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabLook="), Look))
	{
		TWeakObjectPtr<ULabPlayerComponent> Self(this);
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self, Look](float)
		{
			if (Self.IsValid() && Self->Owner() && Self->Owner()->GetController())
			{
				AController* K = Self->Owner()->GetController();
				K->SetControlRotation(K->GetControlRotation() + FRotator(0.f, Look, 0.f));
			}
			return false;
		}), 100.f);
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self](float)
		{
			if (Self.IsValid()) Self->ToggleView();
			return false;
		}), 115.f);
	}
	float InteractAfter = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabInteract="), InteractAfter))
	{
		TWeakObjectPtr<ULabPlayerComponent> Self(this);
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self](float)
		{
			if (Self.IsValid()) Self->Interact();
			return false;
		}), InteractAfter);
	}
	// -LabShot=30: a screenshot from inside the game after that many seconds (a screen grab caught other windows)
	float ShotAfter = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabShot="), ShotAfter))
	{
		UE_LOG(LogTemp, Warning, TEXT("[lab] screenshot in %.0f s"), ShotAfter);
		FString ShotFile = TEXT("LabShot.png");
		FParse::Value(FCommandLine::Get(), TEXT("LabShotFile="), ShotFile);
		// real time (a world timer set while the map was still loading never fired)
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([ShotFile](float)
		{
			FScreenshotRequest::RequestScreenshot(ShotFile, true, false);   // with the HUD (crosshair)
			UE_LOG(LogTemp, Warning, TEXT("[lab] screenshot %s"), *ShotFile);
			return false;
		}), ShotAfter);
	}
}
