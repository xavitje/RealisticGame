#include "LabPlayerComponent.h"
#include "LabEnemyController.h"

#include "LabBodyAnimInstance.h"
#include "LabCar.h"
#include "LabCombatComponent.h"
#include "Algo/AnyOf.h"
#include "LabHeist.h"
#include "LabPlanBoard.h"
#include "LabHUD.h"
#include "ContentStreaming.h"
#include "RHI.h"
#include "LabSwimComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Misc/ConfigCacheIni.h"
#include "MuseumDoor.h"
#include "PasserbySubsystem.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "UObject/UObjectIterator.h"
#include "Components/CapsuleComponent.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Net/UnrealNetwork.h"
#include "Containers/Ticker.h"
#include "AnimationRuntime.h"
#include "UObject/ConstructorHelpers.h"
#include "UnrealClient.h"
#include "LabSave.h"
#include "LabSettings.h"
#include "LabShop.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "GroomComponent.h"

namespace
{
	const TCHAR* BoardEn = TEXT("view plan board");
	const TCHAR* BoardNl = TEXT("planbord bekijken");
	const TCHAR* NoSaleEn = TEXT("The fence won't buy while the police are after you");
	const TCHAR* NoSaleNl = TEXT("De heler koopt niets zolang de politie je zoekt");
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
		// rifle slung across the back, muzzle up over the right shoulder: steep, its middle on the spine, flat on the back
	// (Rafi 30-11: "wapen op mn rug klopt niet": at 35 degrees it stuck out sideways, a hand's width off the back)
		{TEXT("/Game/Anim/Pieter/Hold/MF_Rifle_Walk_Fwd_Pieter.MF_Rifle_Walk_Fwd_Pieter"),
		 TEXT("/Game/Anim/Pieter/Hold/MF_Rifle_Idle_ADS_Pieter.MF_Rifle_Idle_ADS_Pieter"), TEXT("/Game/Lab/Gear/rifle/rifle/StaticMeshes/rifle.rifle"), TEXT("spine_04"),
		 FTransform(FRotator(55.f, 90.f, 0.f), FVector(-21.f, 0.f, 2.f)), FTransform(FRotator::ZeroRotator, FVector(-20.f, 0.f, -6.f))},
		// pistol in a holster on the outside of the right thigh, muzzle down, grip to the back
		{TEXT("/Game/Anim/Pieter/Hold/MF_Pistol_Walk_Fwd_Pieter.MF_Pistol_Walk_Fwd_Pieter"),
		 TEXT("/Game/Anim/Pieter/Hold/MF_Pistol_Idle_ADS_Pieter.MF_Pistol_Idle_ADS_Pieter"), TEXT("/Game/Lab/Gear/pistol/pistol/StaticMeshes/pistol.pistol"), TEXT("thigh_r"),
		 FTransform(FRotator(-90.f, 0.f, 0.f), FVector(0.f, 9.f, -20.f)), FTransform(FRotator::ZeroRotator, FVector(-6.f, 0.f, -4.f))},
		// flashlight in a loop on the left of the belt, beam down
		// the pistol's poses (Rafi 30-11: without a pose he did not hold it at all, and aiming did nothing); the left hand
		// stays off it (PlaceHands)
		{TEXT("/Game/Anim/Pieter/Hold/MF_Pistol_Walk_Fwd_Pieter.MF_Pistol_Walk_Fwd_Pieter"),
		 TEXT("/Game/Anim/Pieter/Hold/MF_Pistol_Idle_ADS_Pieter.MF_Pistol_Idle_ADS_Pieter"), TEXT("/Game/Lab/Gear/flashlight/flashlight/StaticMeshes/flashlight.flashlight"), TEXT("pelvis"),
		 FTransform(FRotator(-90.f, 0.f, 0.f), FVector(5.f, -17.f, -2.f)), FTransform(FRotator::ZeroRotator, FVector(-3.f, 0.f, 0.f))},
	};
	const FVector BeltOffset(0.f, 0.f, -9.f);   // from the pelvis: on the trousers, below the jumper
	// SM_tasbanden was made on Pieter: cm ahead, cm up, scale across and front to back for the other bodies. Anne by eye
	// (lab.straps, 21-12: they stood ~10 cm off her chest), the rest computed from that (tools/people/tasbanden.py, 31-12)
	const struct { const TCHAR* Who; float Ahead, Up, Across, Deep; } StrapFits[] = {
		{TEXT("Anne"), -4.5f, 0.f, 0.92f, 0.76f}, {TEXT("Bo"), 0.5f, -1.6f, 1.02f, 1.08f}, {TEXT("Dennis"), 0.5f, 0.9f, 0.96f, 1.02f},
		{TEXT("Dewi"), -3.9f, 0.4f, 0.94f, 0.84f}, {TEXT("Esra"), -2.9f, 1.f, 0.98f, 0.96f}, {TEXT("Femke"), -3.8f, 1.2f, 0.98f, 0.92f},
		{TEXT("Jayden"), 0.4f, -0.5f, 0.85f, 0.79f}, {TEXT("Mei"), -4.4f, 0.8f, 0.96f, 0.74f}, {TEXT("Milan"), -0.9f, 0.f, 0.91f, 0.86f},
		{TEXT("Naomi"), -3.5f, 1.4f, 0.99f, 0.96f}, {TEXT("Ravi"), 0.f, -1.4f, 1.18f, 1.11f}, {TEXT("Tarik"), 0.f, 0.f, 0.84f, 0.86f},
		{TEXT("Yara"), -3.9f, 0.9f, 0.98f, 0.89f}};
	FTransform StrapFit(const UClass* BodyClass)
	{
		for (const auto& F : StrapFits)
		{
			if (BodyClass && BodyClass->GetName().StartsWith(FString::Printf(TEXT("BP_%s_"), F.Who)))
			{
				return FTransform(FQuat::Identity, FVector(F.Ahead, 0.f, F.Up), FVector(F.Across, F.Deep, 1.f));
			}
		}
		return FTransform::Identity;
	}
	constexpr float BeltScale = 1.12f;          // made for the guard (Jan); Pieter is wider
	// museum guards (coordinator 13-12, Rafi to confirm): a radio, no guns; true brings the rifle and pistol back on them
	constexpr bool bGuardsArmed = false;
	// their shirt hangs over the trousers: the belt a little wider and higher, so it sits over the hem
	const FVector GuardBeltOffset(0.f, 0.f, -13.f);
	constexpr float GuardBeltScale = 1.32f;
	/** Where something hangs on a bone, given as an offset in "he stands upright, X is ahead" axes. From the skeleton's reference
	 *  pose and not from the pose of this moment: bent over or mid-turn it ended low and skewed (16-12). Meshes face +Y. */
	FTransform OnUprightBone(const USkeletalMeshComponent* M, FName Bone, const FTransform& Offset)
	{
		const FReferenceSkeleton& R = M->GetSkeletalMeshAsset()->GetRefSkeleton();
		FTransform B = FTransform::Identity;
		for (int32 i = R.FindBoneIndex(Bone); i != INDEX_NONE; i = R.GetParentIndex(i))
		{
			B = B * R.GetRefBonePose()[i];
		}
		const FQuat Q = FRotator(0.f, 90.f, 0.f).Quaternion();
		return FTransform(Q * Offset.GetRotation(), B.GetLocation() + Q.RotateVector(Offset.GetLocation()), Offset.GetScale3D()) * B.Inverse();
	}
}

void ULabPlayerComponent::FitStraps(const FTransform& Offset)
{
	if (Straps && Visible)
	{
		Straps->SetRelativeTransform(OnUprightBone(Visible, TEXT("spine_03"), Offset));
	}
}

// test: lab.straps <ahead cm> <up cm> <scale across> <scale front to back> [<scale up>] fits the bag straps of every player
static FAutoConsoleCommandWithWorldAndArgs GLabStraps(TEXT("lab.straps"), TEXT("Test: lab.straps <ahead cm> <up cm> <scale across> <scale front-back> [scale up]"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* World)
	{
		auto F = [&A](int32 i, float Default) { return A.IsValidIndex(i) ? FCString::Atof(*A[i]) : Default; };
		const FTransform T(FQuat::Identity, FVector(F(0, 0.f), 0.f, F(1, 0.f)), FVector(F(2, 1.f), F(3, 1.f), F(4, 1.f)));
		for (TObjectIterator<ULabPlayerComponent> It; It; ++It)
		{
			if (It->GetWorld() == World)
			{
				It->FitStraps(T);
			}
		}
	}));

#if !UE_BUILD_SHIPPING
void ULabPlayerComponent::TestBody(const FString& Name, bool bGeared)
{
	BodyClass = LoadClass<AActor>(nullptr, *FString::Printf(TEXT("/Game/MetaHumans/%s/BP_%s.BP_%s_C"), *Name, *Name, *Name));
	OnRep_BodyClass();
	FitStraps(StrapFit(BodyClass));
	bMasked = bGeared;
	OnRep_Masked();
	if (bGeared && !Carried)
	{
		USkeletalMeshComponent* M = Owner()->GetMesh();
		Carried = GetWorld()->SpawnActor<ALabBigBag>();
		Carried->AttachToComponent(M, FAttachmentTransformRules::KeepWorldTransform, TEXT("spine_03"));
		Carried->SetActorRelativeTransform(BagOnBack(M));
	}
	Straps->SetHiddenInGame(!bGeared);
	UE_LOG(LogTemp, Warning, TEXT("[lichaam] %s at %s"), *Name, *Owner()->GetActorLocation().ToCompactString());
}

static FAutoConsoleCommandWithWorldAndArgs GLabBody(TEXT("lab.body"), TEXT("Test: be somebody else: lab.body <Mei_Heist> [1 = with bag and balaclava]"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* World)
	{
		const APlayerController* PC = World->GetFirstPlayerController();
		if (ULabPlayerComponent* L = PC && PC->GetPawn() ? PC->GetPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr; L && A.Num())
		{
			L->TestBody(A[0], A.Num() > 1 && A[1] == TEXT("1"));
		}
	}));
#endif

// lab.walk x y [x y ...]: walk there on foot with collision, like a player holding W and steering (play tests without teleports)
static TArray<FVector> GLabWalk;
static int32 GLabWalkAt = 0;
static FAutoConsoleCommandWithWorldAndArgs GLabWalkCmd(TEXT("lab.walk"), TEXT("Test: lab.walk x y z finds a way there (the guards' path search); lab.walk x y x y ... walks these points (cm); nothing = stop"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* World)
	{
		GLabWalk.Reset();
		GLabWalkAt = 0;
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		if (A.Num() == 3 && PC && PC->GetPawn())
		{
			GLabWalk = ALabEnemyController::FindWay(World, PC->GetPawn()->GetActorLocation(), FVector(FCString::Atof(*A[0]), FCString::Atof(*A[1]), FCString::Atof(*A[2])));
		}
		for (int32 i = 0; A.Num() != 3 && i + 1 < A.Num(); i += 2)
		{
			GLabWalk.Add(FVector(FCString::Atof(*A[i]), FCString::Atof(*A[i + 1]), 0.f));
		}
		FString Pts;
		for (const FVector& P : GLabWalk)
		{
			Pts += FString::Printf(TEXT(" %.0f %.0f %.0f"), P.X, P.Y, P.Z);
		}
		UE_LOG(LogTemp, Warning, TEXT("[walk] %d points:%s"), GLabWalk.Num(), *Pts);      // a test can walk them with the keys instead
		if (A.Num() == 3 && A[2].EndsWith(TEXT("k")))
		{
			GLabWalk.Reset();        // "lab.walk x y zk": only the path, walked with the keyboard by the test
		}
	}));

// the police aim too badly to down a player on cue for a screenshot
static FAutoConsoleCommandWithWorldAndArgs GLabHurt(TEXT("lab.hurt"), TEXT("Test (on the host): lab.hurt <damage> hits the host's own player"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* World)
	{
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		if (ULabCombatComponent* K = PC && PC->GetPawn() ? PC->GetPawn()->FindComponentByClass<ULabCombatComponent>() : nullptr)
		{
			K->ApplyHit(A.Num() ? FCString::Atof(*A[0]) : 100.f, false, FVector::ForwardVector, nullptr);
		}
	}));

static FString Euros(int32 N)      // € 2.400.000, as in the HUD
{
	FString S = FString::FromInt(N);
	for (int32 At = S.Len() - 3; At > 0; At -= 3)
	{
		S.InsertAt(At, TEXT('.'));
	}
	return TEXT("\u20AC ") + S;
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
	DOREPLIFETIME(ULabPlayerComponent, CardLevel);
	DOREPLIFETIME(ULabPlayerComponent, Seen);
	DOREPLIFETIME(ULabPlayerComponent, bSeenByCamera);
	DOREPLIFETIME(ULabPlayerComponent, ActionProgress);
	DOREPLIFETIME(ULabPlayerComponent, BagValue);
	DOREPLIFETIME(ULabPlayerComponent, Saldo);
	DOREPLIFETIME_CONDITION(ULabPlayerComponent, bSaldoIn, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(ULabPlayerComponent, WorldId, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(ULabPlayerComponent, WorldTitle, COND_OwnerOnly);
	DOREPLIFETIME(ULabPlayerComponent, bArriving);
	DOREPLIFETIME(ULabPlayerComponent, Owned);
	DOREPLIFETIME(ULabPlayerComponent, WakeAt);
	DOREPLIFETIME_CONDITION(ULabPlayerComponent, Basket, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(ULabPlayerComponent, Pocket, COND_OwnerOnly);
	DOREPLIFETIME(ULabPlayerComponent, ClerkPose);
	DOREPLIFETIME(ULabPlayerComponent, ClerkTill);
	DOREPLIFETIME(ULabPlayerComponent, bCivilian);
	DOREPLIFETIME(ULabPlayerComponent, bMasked);
	DOREPLIFETIME(ULabPlayerComponent, BagPieces);
	DOREPLIFETIME(ULabPlayerComponent, BigBag);
	DOREPLIFETIME(ULabPlayerComponent, bAiming);
	DOREPLIFETIME(ULabPlayerComponent, Loadout);
	DOREPLIFETIME(ULabPlayerComponent, bLampOn);
	DOREPLIFETIME(ULabPlayerComponent, BodyClass);
	DOREPLIFETIME(ULabPlayerComponent, Haircut);
	DOREPLIFETIME(ULabPlayerComponent, HairColour);
	DOREPLIFETIME(ULabPlayerComponent, Outfit);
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
	// a person leans on things with ~600 N; the engine default (7500 N) walked parked cars away (15-12)
	C->GetCharacterMovement()->PushForceFactor = 60000.f;
	// walking only needs queries; as a physics body the capsule was a post that stopped a car at full throttle (15-12)
	C->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	// Rafi 1-12: swimming in the canals (its own component: water, floating, climbing out)
	if (!C->FindComponentByClass<ULabSwimComponent>())
	{
		ULabSwimComponent* Swim = NewObject<ULabSwimComponent>(C, TEXT("Swim"));
		Swim->RegisterComponent();
		Swim->SetComponentTickEnabled(true);
	}
	bCivilian |= C->Tags.Contains(FName("lab_clerk"));
	for (const FName& Tag : C->Tags)   // guard posts name the body by tag (LabHeist: set before the components exist)
	{
		FString Name;
		if (Tag.ToString().Split(TEXT("lab_body:"), nullptr, &Name))
		{
			BodyClass = LoadClass<AActor>(nullptr, *FString::Printf(TEXT("/Game/MetaHumans/%s/BP_%s.BP_%s_C"), *Name, *Name, *Name));
		}
	}
	if (!BodyClass)
	{
		FString Name = TEXT("Pieter_Heist");
		FParse::Value(FCommandLine::Get(), TEXT("LabBody="), Name);      // tests: -LabBody=Anne_Heist
		BodyClass = LoadClass<AActor>(nullptr, *FString::Printf(TEXT("/Game/MetaHumans/%s/BP_%s.BP_%s_C"), *Name, *Name, *Name));
	}
	if (C->HasAuthority() && BodyClass)
	{
		const int32 Worn0 = ALabShop::Outfits().IndexOfByPredicate([&](const FLabLook& O) { return BodyClass->GetName().EndsWith(FString::Printf(TEXT("_%s_C"), O.Key)); });
		Outfit = (uint8)FMath::Max(0, Worn0);
	}
	SpawnBody();
	OnRep_Arriving();
	OnRep_Haircut();                  // it can arrive before the body stands
	BuildGear();
	ApplyLoadout();
	PlaceGear();
	// a spawned pawn begins play before its player possesses it: the local setup waits for the restart
	C->ReceiveRestartedDelegate.AddDynamic(this, &ULabPlayerComponent::OnRestarted);
	OnRestarted(C);
}

void ULabPlayerComponent::OnRestarted(APawn* Pawn)
{
	ACharacter* C = Owner();
	Arrive();
	if (!bLocalSetup && C && C->IsLocallyControlled() && Cast<APlayerController>(C->GetController()) && C->InputComponent)
	{
		bLocalSetup = true;
		// Rafi 29-11: switching the sample's camera off and on for first person left it at his side afterwards; it
		// now stays on, and first person views through a camera actor at the eyes (aimed by the view, every tick)
		FActorSpawnParameters P;
		P.Owner = C;
		FirstCam = GetWorld()->SpawnActor<ACameraActor>(P);
		FirstCam->GetCameraComponent()->SetConstraintAspectRatio(false);
		FirstCam->GetCameraComponent()->SetFieldOfView(FLabSettings::Get(TEXT("fov")));
		// not attached: placed every tick after the bones (attached to the head it turned with the head's late pose
		// changes, and looking through the sights it rolled sideways, 30-11)
		// aiming in third person: our own camera over the right shoulder (the sample's aim camera kept Pieter's head
		// in front of the crosshair, 30-11)
		BuildFirstPersonArms();
		// the sight and suppressor chosen last time (GameUserSettings.ini [LabLoadout])
		FLabLoadout Saved;
		int32 SightNo = int32(ELabSight::Holo);
		GConfig->GetInt(TEXT("LabLoadout"), TEXT("RifleSight"), SightNo, GGameUserSettingsIni);
		GConfig->GetBool(TEXT("LabLoadout"), TEXT("Suppressor"), Saved.bSuppressor, GGameUserSettingsIni);
		Saved.RifleSight = ELabSight(FMath::Clamp(SightNo, 0, 2));
		FString Arg;
		if (FParse::Value(FCommandLine::Get(), TEXT("LabSight="), Arg))      // tests: -LabSight=iron|holo|scope -LabSuppressor
		{
			Saved.RifleSight = Arg == TEXT("iron") ? ELabSight::Iron : Arg == TEXT("scope") ? ELabSight::Scope : ELabSight::Holo;
		}
		if (FParse::Param(FCommandLine::Get(), TEXT("LabSuppressor")))
		{
			Saved.bSuppressor = true;
		}
		SetLoadout(Saved);
		ShoulderCam = GetWorld()->SpawnActor<ACameraActor>(P);
		ShoulderCam->GetCameraComponent()->SetConstraintAspectRatio(false);
		ShoulderCam->GetCameraComponent()->SetFieldOfView(FLabSettings::Get(TEXT("fov")) - 10.f);
		BindInput();
		TestArgs();
		SendSaldo();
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
	UE_LOG(LogTemp, Warning, TEXT("[scale] actor %s, capsule half %.1f x %s, driver world %s (mesh %s), body world %s, body mesh tall %.1f cm (ref bounds)"),
		*C->GetActorScale3D().ToString(), C->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight(), *C->GetCapsuleComponent()->GetComponentScale().ToString(),
		*Driver->GetComponentScale().ToString(), Driver->GetSkeletalMeshAsset() ? *Driver->GetSkeletalMeshAsset()->GetName() : TEXT("-"),
		*Visible->GetComponentScale().ToString(),
		Visible->GetSkeletalMeshAsset() ? Visible->GetSkeletalMeshAsset()->GetBounds().BoxExtent.Z * 2.f * Visible->GetComponentScale().Z : -1.f);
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

// the police uniform (tools/people/make_police_uniform.py, import_police.py; approved by Rafi 15-12) over the guard's body
// and clothes: own shirt and trouser materials, and the cap, belt, microphone and shoulder slides, which were modelled in
// the man's reference pose, so a piece sits right when it undoes its bone's reference transform
static void DressPolice(USkeletalMeshComponent* Skin, const FString& Name)
{
	AActor* Man = Skin->GetOwner();
	const TCHAR* Dir = TEXT("/Game/Outfits/Politie/");
	auto Material = [&](const TCHAR* What)
	{
		const FString N = FString::Printf(TEXT("MI_%s_%s"), What, *Name);
		return LoadObject<UMaterialInterface>(nullptr, *(Dir + N + TEXT(".") + N));
	};
	UMaterialInterface* Shirt = Material(TEXT("Overhemd"));
	UMaterialInterface* Trousers = Material(TEXT("Broek"));
	int32 Cloth = 0, Pieces = 0;
	for (USkeletalMeshComponent* S : TInlineComponentArray<USkeletalMeshComponent*>(Man))
	{
		for (int32 i = 0; i < S->GetNumMaterials(); ++i)
		{
			const FString Path = S->GetMaterial(i) && S->GetMaterial(i)->GetBaseMaterial() ? S->GetMaterial(i)->GetBaseMaterial()->GetPathName() : FString();
			if (UMaterialInterface* M = Path.Contains(TEXT("/Shirt_04/")) ? Shirt : Path.Contains(TEXT("/Cargopants/")) ? Trousers : nullptr)
			{
				S->SetMaterial(i, M);
				++Cloth;
			}
		}
	}
	for (USceneComponent* G : TInlineComponentArray<USceneComponent*>(Man))
	{
		if (G->GetName() == TEXT("Hair"))
		{
			G->SetHiddenInGame(true);      // it would stick through the cap: SM_<name>_Haar is the short hair below it
		}
	}
	const FReferenceSkeleton& Ref = Skin->GetSkeletalMeshAsset()->GetRefSkeleton();
	const TPair<const TCHAR*, const TCHAR*> Parts[] = {{TEXT("Pet"), TEXT("head")}, {TEXT("Haar"), TEXT("head")}, {TEXT("SchouderL"), TEXT("clavicle_l")}, {TEXT("SchouderR"), TEXT("clavicle_r")}};
	for (const TPair<const TCHAR*, const TCHAR*>& Part : Parts)
	{
		const FString N = FString::Printf(TEXT("SM_%s_%s"), *Name, Part.Key);
		UStaticMesh* SM = LoadObject<UStaticMesh>(nullptr, *(Dir + N + TEXT(".") + N));
		const int32 Bone = Ref.FindBoneIndex(Part.Value);
		if (!SM || Bone == INDEX_NONE)
		{
			continue;
		}
		UStaticMeshComponent* E = NewObject<UStaticMeshComponent>(Man);
		E->SetStaticMesh(SM);
		E->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		E->SetupAttachment(Skin, Part.Value);
		E->SetRelativeTransform(FAnimationRuntime::GetComponentSpaceTransformRefPose(Ref, Bone).Inverse());
		E->RegisterComponent();
		++Pieces;
	}
	for (const TCHAR* Part : {TEXT("Koppel"), TEXT("Mic")})        // these bend with the shirt they lie on
	{
		const FString N = FString::Printf(TEXT("SKM_%s_%s"), *Name, Part);
		if (USkeletalMesh* SM = LoadObject<USkeletalMesh>(nullptr, *(Dir + N + TEXT(".") + N)))
		{
			USkeletalMeshComponent* E = NewObject<USkeletalMeshComponent>(Man);
			E->SetSkeletalMeshAsset(SM);
			E->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			E->SetupAttachment(Skin);
			E->RegisterComponent();
			E->SetLeaderPoseComponent(Skin, true);
			++Pieces;
		}
	}
	UE_LOG(LogTemp, Warning, TEXT("[heist] police uniform %s: %d materials, %d of %d pieces"), *Name, Cloth, Pieces, (int32)UE_ARRAY_COUNT(Parts) + 2);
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
		LowPoses.Add(S.Low ? LoadObject<UAnimSequenceBase>(nullptr, S.Low) : nullptr);
	}
	// the black duty belt of the museum heist props; its glTF materials came in white: black leather in code
	// (shortcut: flat colour, until the belt textures are fixed)
	Belt = NewObject<UStaticMeshComponent>(C);
	Belt->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Heist/Props/duty_belt/duty_belt/StaticMeshes/duty_belt.duty_belt")));
	Belt->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Belt->SetupAttachment(Visible, TEXT("pelvis"));
	Belt->RegisterComponent();
	const bool bGuard = BodyClass && BodyClass->GetName().Contains(TEXT("Bewaker"));
	Belt->SetWorldLocationAndRotation(Visible->GetSocketLocation(TEXT("pelvis")) + C->GetActorQuat().RotateVector(bGuard ? GuardBeltOffset : BeltOffset), C->GetActorQuat());
	Belt->SetWorldScale3D(FVector(bGuard ? GuardBeltScale : BeltScale));
	Belt->AttachToComponent(Visible, FAttachmentTransformRules::KeepWorldTransform, TEXT("pelvis"));
	for (int32 i = 0; i < Belt->GetNumMaterials(); ++i)
	{
		if (UMaterialInstanceDynamic* M = Belt->CreateDynamicMaterialInstance(i, LeatherBase))
		{
			M->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.012f, 0.012f, 0.013f));
		}
	}
	// the shoulder straps of the bag he carries, over the jacket (Rafi 20-12: the bag floated behind him)
	Straps = NewObject<UStaticMeshComponent>(C);
	Straps->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Heist/Props/sporttas/SM_tasbanden.SM_tasbanden")));
	Straps->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Straps->SetCastHiddenShadow(Carried != nullptr);
	Straps->SetHiddenInGame(!Carried);
	Straps->SetupAttachment(Visible, TEXT("spine_03"));
	Straps->RegisterComponent();
	FitStraps(StrapFit(BodyClass));
	if (bCivilian)
	{
		Belt->SetStaticMesh(nullptr);
		for (FLabGear& G : Gear)
		{
			G.Mesh->SetStaticMesh(nullptr);
		}
	}
	FString Officer = BodyClass ? BodyClass->GetName() : FString();      // BP_<name>_Politie_C
	if (Officer.RemoveFromEnd(TEXT("_Politie_C")) && Officer.RemoveFromStart(TEXT("BP_")))
	{
		Belt->SetStaticMesh(nullptr);              // his own belt comes with the uniform
		if (Gear.Num())
		{
			Gear[0].Mesh->SetStaticMesh(nullptr);   // no rifle on his back: the service pistol only
		}
		DressPolice(Visible, Officer);
	}
	// museum guards (Rafi 13-12: Jan's uniform): navy epaulettes with a silver trim on both shoulders, from the
	// clavicle towards the upper arm as tools/people/guard_epaulettes.py placed them on Jan (mesh 13 cm long).
	// By body name (<Name>_Bewaker), not the lab_guard tag: tags do not replicate, BodyClass does
	if (bGuard)
	{
		if (!bGuardsArmed)
		{
			for (int32 i = 0; i < 2 && i < Gear.Num(); ++i)   // rifle and pistol; the torch (2) stays
			{
				Gear[i].Mesh->SetStaticMesh(nullptr);
			}
		}
		UStaticMesh* Ep = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Outfits/Guard/SM_Epaulette.SM_Epaulette"));
		UStaticMesh* Trim = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Outfits/Guard/SM_EpauletteTrim.SM_EpauletteTrim"));
		for (const TCHAR* Side : {TEXT("l"), TEXT("r")})
		{
			const FName Clav(*FString::Printf(TEXT("clavicle_%s"), Side)), Arm(*FString::Printf(TEXT("upperarm_%s"), Side));
			const FVector P0 = Visible->GetSocketLocation(Clav), P1 = Visible->GetSocketLocation(Arm);
			const FVector A = FMath::Lerp(P0, P1, 0.12f) + FVector(0.f, 0.f, 7.f), B = FMath::Lerp(P0, P1, 0.98f) + FVector(0.f, 0.f, 10.f);
			for (UStaticMesh* SM : {Ep, Trim})
			{
				if (!SM)
				{
					continue;
				}
				UStaticMeshComponent* E = NewObject<UStaticMeshComponent>(C);
				E->SetStaticMesh(SM);
				E->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				E->RegisterComponent();
				E->SetWorldLocationAndRotation((A + B) * 0.5f, FRotationMatrix::MakeFromXZ(B - A, FVector::UpVector).Rotator());
				E->SetWorldScale3D(FVector((B - A).Size() / 13.f, 1.5f, 2.f));   // 1.5x wider, thicker: readable at 3 m (13-12)
				E->AttachToComponent(Visible, FAttachmentTransformRules::KeepWorldTransform, Clav);
			}
		}
		// Rafi 13-12: unarmed, with a radio: the museum's own portofoon prop on the belt at the left hip, antenna up
		if (UStaticMesh* Radio = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Stad/Props/portofoon/portofoon/StaticMeshes/portofoon.portofoon")))
		{
			UStaticMeshComponent* R = NewObject<UStaticMeshComponent>(C);
			R->SetStaticMesh(Radio);
			R->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			R->RegisterComponent();
			// the prop came in at museum-model scale and lying down: stand its longest side up and make it 20 cm long
			const FBox Bx = Radio->GetBoundingBox();
			const FVector Sz = Bx.GetSize();
			const FQuat Up = Sz.X >= Sz.Y && Sz.X >= Sz.Z ? FRotator(90.f, 0.f, 0.f).Quaternion()
			               : (Sz.Y >= Sz.Z ? FRotator(0.f, 0.f, 90.f).Quaternion() : FQuat::Identity);
			const float K = 20.f / FMath::Max(Sz.GetMax(), 1.f);
			const FQuat Q = C->GetActorQuat() * FRotator(0.f, -90.f, 0.f).Quaternion() * Up;
			R->SetWorldScale3D(FVector(K));
			R->SetWorldLocationAndRotation(Visible->GetSocketLocation(TEXT("pelvis")) + C->GetActorQuat().RotateVector(FVector(3.f, -21.f, -12.f))
			                               - Q.RotateVector(Bx.GetCenter() * K), Q);
			R->AttachToComponent(Visible, FAttachmentTransformRules::KeepWorldTransform, TEXT("pelvis"));
		}
		UE_LOG(LogTemp, Warning, TEXT("[heist] guard epaulettes: %s %s"), Ep ? TEXT("ok") : TEXT("missing"), Trim ? TEXT("ok") : TEXT("missing"));
	}
}

// how far (cm) the shop's loose clothes stand off the body: X = shirt (rifle on the back), Y = trousers (pistol on the thigh).
// The gear was placed on the close-fitting work clothes and sank into these
static FVector2D ClothesRoom(const UClass* Body)
{
	static const struct { const TCHAR* Key; FVector2D Value; } Room[] = {{TEXT("_Leer_C"), FVector2D(0.f, 3.f)}, {TEXT("_Sport_C"), FVector2D(0.f, 3.f)}, {TEXT("_Ruit_C"), FVector2D(3.5f, 0.f)},
		{TEXT("_Werk_C"), FVector2D(3.5f, 3.f)}, {TEXT("_Tshirt_C"), FVector2D(3.5f, 0.f)}, {TEXT("_Training_C"), FVector2D(3.5f, 3.f)}, {TEXT("_Oranje_C"), FVector2D(3.5f, 0.f)}, {TEXT("_Donker_C"), FVector2D(3.5f, 0.f)}};
	for (const auto& R : Room)
	{
		if (Body && Body->GetName().EndsWith(R.Key))
		{
			return R.Value;
		}
	}
	return FVector2D::ZeroVector;
}

void ULabPlayerComponent::PlaceGear()
{
	// the duty belt fits the heist clothes and the guards; through jeans and shirts only bits of it stuck out (1-1)
	if (Belt && BodyClass)
	{
		Belt->SetHiddenInGame(!BodyClass->GetName().Contains(TEXT("_Heist")) && !BodyClass->GetName().Contains(TEXT("Bewaker")));
	}
	ACharacter* C = Owner();
	if (!C)
	{
		return;
	}
	USkeletalMeshComponent* M = Visible ? Visible.Get() : C->GetMesh();
	const FQuat Q = C->GetActorQuat();
	if (ULabBodyAnimInstance* A = Cast<ULabBodyAnimInstance>(M->GetAnimInstance()))
	{
		// Rafi 13-12: with the torch he stood as if holding a pistol: the torch has no stance, the body walks as with
		// empty hands and only the right hand reaches for the lamp (PlaceHands)
		const bool bStance = InHand != 2;
		A->SetHoldPoses(bStance && LowPoses.IsValidIndex(InHand) ? LowPoses[InHand].Get() : nullptr,
		                bStance && HoldPoses.IsValidIndex(InHand) ? HoldPoses[InHand].Get() : nullptr);
		A->SetAiming(bAiming);
	}
	for (int32 i = 0; i < Gear.Num(); ++i)
	{
		FLabGear& G = Gear[i];
		const bool bHand = i == InHand;
		const FName Bone = bHand ? FName(TEXT("hand_r")) : G.HolsterBone;
		const FTransform& O = bHand ? G.HandOffset : G.HolsterOffset;
		G.Mesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
		const FVector Room(0.f, !bHand && i == 1 ? ClothesRoom(BodyClass).Y : 0.f, 0.f);
		FVector At = M->GetSocketLocation(Bone) + Q.RotateVector(O.GetLocation() + Room);
		if (!bHand && i == 0 && G.Mesh->GetStaticMesh())
		{
			SlingRifle();
			continue;
		}
		G.Mesh->SetWorldLocationAndRotation(At, Q * O.GetRotation());
		G.Mesh->AttachToComponent(M, FAttachmentTransformRules::KeepWorldTransform, Bone);
	}
}

static FVector BagHalf(const AActor* Bag)
{
	return Bag->CalculateComponentsBoundingBoxInLocalSpace(true).GetExtent();
}

FTransform ULabPlayerComponent::BagOnBack(const USkeletalMeshComponent* M) const
{
	// worn like a duffel with shoulder straps: upright along the spine, its base against the jacket, handles out
	// (Rafi 16-12: it sat inside his back; 19-12: not skewed)
	const FBox Box = Carried->CalculateComponentsBoundingBoxInLocalSpace(true);
	const FVector Half = Box.GetExtent();
	const FQuat Up = (Half.X > Half.Y ? FRotationMatrix::MakeFromXZ(FVector::UpVector, FVector::BackwardVector)
		: FRotationMatrix::MakeFromYZ(FVector::UpVector, FVector::BackwardVector)).ToQuat();
	const FVector At = FVector(-9.f - Half.Z, -1.f, 7.f) - Up.RotateVector(Box.GetCenter());
	return OnUprightBone(M, TEXT("spine_03"), FTransform(Up, At, Carried->GetActorScale3D()));
}

void ULabPlayerComponent::SlingRifle()
{
	USkeletalMeshComponent* M = Visible ? Visible.Get() : Owner() ? Owner()->GetMesh() : nullptr;
	if (!M || !Gear.IsValidIndex(0) || InHand == 0 || !Gear[0].Mesh || !Gear[0].Mesh->GetStaticMesh())
	{
		return;
	}
	FLabGear& G = Gear[0];
	const FVector Scale = G.Mesh->GetRelativeScale3D();
	// with a bag on his back: flat against the outside of the bag, through its handles. Beside the bag (19-12) the upper arm
	// went through it; 26-12 it hung in the air: measured to the top of the handles (38 of 30 cm), and on another bone than
	// the bag, so every bend of the back pulled them apart
	const float Deep = Carried ? 9.f + 0.79f * 2.f * BagHalf(Carried).Z + G.Mesh->GetStaticMesh()->GetBoundingBox().GetExtent().Y * Scale.Y : 0.f;
	const FTransform O = Carried ? FTransform(FRotationMatrix::MakeFromXY(FVector(0.f, 0.1f, 1.f), FVector::BackwardVector).ToQuat(), FVector(-Deep, 0.f, 7.f)) : G.HolsterOffset;
	const FName Bone = Carried ? FName(TEXT("spine_03")) : G.HolsterBone;
	// the offset is for the rifle's middle (the mesh origin sits at the grip)
	const FVector At = O.GetLocation() - FVector(Carried ? 0.f : ClothesRoom(BodyClass).X, 0.f, 0.f) - O.GetRotation().RotateVector(G.Mesh->GetStaticMesh()->GetBoundingBox().GetCenter() * Scale);
	G.Mesh->AttachToComponent(M, FAttachmentTransformRules::KeepWorldTransform, Bone);
	G.Mesh->SetRelativeTransform(OnUprightBone(M, Bone, FTransform(O.GetRotation(), At, Scale)));
}

void ULabPlayerComponent::HoldOnFloor(ACharacter* C)
{
	// Rafi 14-12: standing still before the museum he sank through the street: World Partition had not (or no longer)
	// streamed the ground in. Like the guards (ALabGuardController): no floor within 50 m under him, he is held at the
	// last spot that had one until it is back (nothing in the city is deeper)
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextFloorCheck)
	{
		return;
	}
	NextFloorCheck = Now + 0.2;
	if (Cast<ALabCar>(C->GetAttachParentActor()))
	{
		// Rafi 26-12: over the hole in the N201 this let go of him in his seat: he "fell" into the water and out again, and that gave
		// him his own eyes back, inside the car. The car has its own floor check
		bHeldNoFloor = false;
		return;
	}
	UCharacterMovementComponent* M = C->GetCharacterMovement();
	if (!M || M->MovementMode == MOVE_Flying)     // flying (the -LabRoute walk) needs no floor
	{
		return;
	}
	FHitResult Hit;
	FCollisionQueryParams Q(TEXT("LabPlayerFloor"), false, C);
	const FVector At = C->GetActorLocation();
	bool bGround = GetWorld()->LineTraceSingleByChannel(Hit, At, At - FVector(0.f, 0.f, 5000.f), ECC_Visibility, Q);
	if (!bGround && GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0.f, 0.f, 150.f), At, ECC_Visibility, Q))
	{
		// 15-12: just under the water line far from the quay there is no bottom: that is ULabSwimComponent's, not a gap in the city
		bGround = Hit.GetComponent() && Hit.GetComponent()->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Ignore;
	}
	if (!bGround && !bHeldNoFloor)
	{
		bHeldNoFloor = true;
		M->DisableMovement();
		if (!SafeGround.IsZero() && FVector::Dist2D(SafeGround, At) < 1000.f)     // not after a teleport: held where he is
		{
			C->SetActorLocation(SafeGround, false, nullptr, ETeleportType::TeleportPhysics);
		}
		UE_LOG(LogTemp, Warning, TEXT("[lab] no floor under %s at %s: held until it streams in"), *C->GetName(), *At.ToString());
	}
	else if (bGround && bHeldNoFloor)
	{
		bHeldNoFloor = false;
		M->SetMovementMode(MOVE_Falling);     // lands on the floor that is back
		UE_LOG(LogTemp, Warning, TEXT("[lab] floor back under %s"), *C->GetName());
	}
	else if (bGround && M->IsMovingOnGround())
	{
		SafeGround = At;
	}
}

void ULabPlayerComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	TRACE_CPUPROFILER_EVENT_SCOPE(LabPlayerTick);
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (GetOwnerRole() == ROLE_Authority)
	{
		TickHeist();
		Arrive();                     // a friend's player: only his own machine hears of the restart
	}
	ACharacter* C = Owner();
	if (C && Cast<APlayerController>(C->GetController()))
	{
		HoldOnFloor(C);
	}
	if (bLocalSetup && !bSaldoIn && GetWorld()->GetTimeSeconds() >= NextSaldoSend)
	{
		SendSaldo();
	}
	if (const APlayerController* PCS = C && C->IsLocallyControlled() ? Cast<APlayerController>(C->GetController()) : nullptr)
	{
		Scout(PCS);
	}
	if (C && C->IsLocallyControlled() && Cast<APlayerController>(C->GetController()))     // enemies aim via SetAimingAI
	{
		// Rafi 29-11: "pas richten als je op rechtermuisknop klikt": right mouse is the sample's aim; only with an item
		if (FParse::Param(FCommandLine::Get(), TEXT("LabAim")) && Gear.IsValidIndex(InHand) && !GetSampleFlag(TEXT("WantsToAim")))
		{
			SetSampleFlag(TEXT("WantsToAim"), true);    // test: as if right mouse is held (the sample's aim camera too)
		}
		// Rafi 1-12: looking far up/back the view went over the top (upside down) and the body bent back through itself:
		// the view's pitch kept between 70 down and 65 up
		if (APlayerController* PCP = Cast<APlayerController>(C->GetController()))
		{
			FRotator CR = PCP->GetControlRotation();
			// Rafi 1-12 again ("wapen door mn lichaam, en over mn hoofd"): third person tighter, 40 down and 40 up; further
			// the camera went over the head and the gun into the chest or over the head
			const float Lo = bFirstPerson ? -70.f : -40.f, Hi = bFirstPerson ? 65.f : 40.f;
			const float P = FMath::Clamp(FRotator::NormalizeAxis(CR.Pitch), Lo, Hi);
			if (!FMath::IsNearlyEqual(P, FRotator::NormalizeAxis(CR.Pitch)))
			{
				CR.Pitch = P;
				PCP->SetControlRotation(CR);
			}
			if (PCP->PlayerCameraManager)
			{
				PCP->PlayerCameraManager->ViewPitchMin = Lo;
				PCP->PlayerCameraManager->ViewPitchMax = Hi;
			}
		}
		if (APlayerController* PCA = Cast<APlayerController>(C->GetController()))
		{
			// Rafi 2-12 settings "Aim: toggle": one click aims, the next stops (the sample only knows holding)
			if (FLabSettings::GetInt(TEXT("aimmode")) == 1)
			{
				bAimLatch = Gear.IsValidIndex(InHand) && (PCA->WasInputKeyJustPressed(EKeys::RightMouseButton) ? !bAimLatch : bAimLatch);
				SetSampleFlag(TEXT("WantsToAim"), bAimLatch);
			}
			FLabSettings::ApplyLook(PCA, bAiming);
		}
		const bool bWant = Gear.IsValidIndex(InHand) && GetSampleFlag(TEXT("WantsToAim")) && !Cast<ALabCar>(C->GetAttachParentActor());      // nor does aiming take the car's camera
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
	if (C && bFirstPerson && C->IsLocallyControlled())
	{
		// Rafi 30-11: down in first person the camera sat inside his own clothes: third person while down
		const ULabCombatComponent* K = C->FindComponentByClass<ULabCombatComponent>();
		APlayerController* PC = Cast<APlayerController>(C->GetController());
		const bool bDownNow = K && K->IsDown();
		if (PC && bDownNow != bDownView)
		{
			bDownView = bDownNow;
			if (bDownNow)
			{
				bFirstPerson = false;      // the third-person view and the whole body, for as long as he is down
				ApplyView();
				bFirstPerson = true;
			}
			else
			{
				ApplyView();
			}
		}
	}
	if (FirstCam && bFirstPerson && C && !bDownView)
	{
		// eyes: a steady point above the capsule plus a tenth of the head's own movement (Rafi 29-11: glued to the head
		// bone the view shook with every step, even standing); looking where the player looks
		const FRotator V = C->GetControlRotation();
		const FQuat Yaw = FRotator(0.f, V.Yaw, 0.f).Quaternion();
		const FVector Head = Visible->GetSocketLocation(TEXT("head")) + Yaw.RotateVector(FVector(12.f, 0.f, 6.f));
		const FVector Steady(C->GetActorLocation().X, C->GetActorLocation().Y, Head.Z);
		const FVector Target = FMath::Lerp(Steady + Yaw.RotateVector(FVector(12.f, 0.f, 0.f)), Head, 0.1f);
		EyeZ = EyeZ == 0.f ? Target.Z : FMath::FInterpTo(EyeZ, Target.Z, DeltaTime, 4.f);    // smooth the bob
		if (const ULabSwimComponent* Swim = C->FindComponentByClass<ULabSwimComponent>(); Swim && Swim->IsSwimming())
		{
			EyeZ = FMath::Max(EyeZ, Swim->GetSurface() + 20.f);      // the swimming clips dip the head: the eyes stay above the water
		}
		const FVector Eye(Target.X, Target.Y, EyeZ);
		// Rafi 30-11: the camera stays at the eyes; aiming zooms in (the rifle: through its scope, ALabHUD draws the
		// scope picture), and the gun is held in front of the camera (PlaceViewModel), not by the body's hands
		SightAlpha = FMath::FInterpConstantTo(SightAlpha, bAiming && Gear.IsValidIndex(InHand) ? 1.f : 0.f, DeltaTime, 6.f);
		// zoom per sight: iron and holo a little (~1.3x), the scope ~3.5x, the pistol less
		const float Zoom = InHand == 0 ? (Loadout.RifleSight == ELabSight::Scope ? 24.f : 62.f) : InHand == 1 ? 70.f : FLabSettings::Get(TEXT("fov"));
		FirstCam->GetCameraComponent()->SetFieldOfView(FMath::Lerp(FLabSettings::Get(TEXT("fov")), FMath::Min(Zoom, FLabSettings::Get(TEXT("fov"))), FMath::SmoothStep(0.f, 1.f, SightAlpha)));
		FirstCam->SetActorLocationAndRotation(Eye, V);
		// the camera manager already made this frame's picture from where the camera stood last frame, while the gun on
		// the camera is drawn where it stands now: turning, the gun ran ahead of the crosshair (Rafi 30-11). Read it again.
		if (APlayerController* PCV = Cast<APlayerController>(C->GetController()); PCV && PCV->PlayerCameraManager)
		{
			PCV->PlayerCameraManager->UpdateCamera(0.f);
		}
		if (FParse::Param(FCommandLine::Get(), TEXT("LabDebugCam")))
		{
			// shake test: how far the eye moves up/down and sideways (relative to the capsule) per frame
			const FVector Rel = Yaw.UnrotateVector(FirstCam->GetActorLocation() - C->GetActorLocation());
			UE_LOG(LogTemp, Warning, TEXT("[cam] side %.1f up %.1f head side %.1f up %.1f"), Rel.Y, Rel.Z,
			       Yaw.UnrotateVector(Head - C->GetActorLocation()).Y, Yaw.UnrotateVector(Head - C->GetActorLocation()).Z);
		}
	}
	if (Carried != SeenCarried)
	{
		SeenCarried = Carried;
		CarriedAt = GetWorld()->GetTimeSeconds();
	}
	if (HoldSince >= 0.f)
	{
		const APlayerController* PCH = C ? Cast<APlayerController>(C->GetController()) : nullptr;
		const bool bDone = GetWorld()->GetTimeSeconds() - HoldSince >= 1.5f;      // 25-12 play test: at 0.7 s a hold meant for loot or a lock out of reach dropped the bag three times
		if (bDone || !Carried || !PCH || !PCH->IsInputKeyDown(FLabSettings::Key(TEXT("k_use"))))
		{
			HoldSince = -1.f;
			if (bDone && Carried)
			{
				ServerPutDown();
			}
		}
	}
	// the bag hangs from the hidden driver mesh (that attachment replicates), but punches, dodges and take-downs move only the
	// body you see: it follows that one's spine (Rafi 26-12: hitting, the bag stayed hanging in the air)
	if (Carried && Visible)
	{
		if (Worn != Carried || WornOn != Visible)
		{
			Worn = Carried;
			WornOn = Visible;
			WornAt = BagOnBack(Visible);
		}
		Carried->SetActorTransform(WornAt * Visible->GetSocketTransform(TEXT("spine_03")));
	}
	else
	{
		Worn = nullptr;
	}
	// back against a wall the third person camera can end up inside the big bag: only then is it hidden for its owner (20-12;
	// Rafi 26-12: at 110 cm from him it was already gone)
	if (const APlayerController* PCB = C && C->IsLocallyControlled() ? Cast<APlayerController>(C->GetController()) : nullptr; PCB && PCB->PlayerCameraManager)
	{
		const bool bIn = Carried && !bFirstPerson && Carried->CalculateComponentsBoundingBoxInLocalSpace(true).ExpandBy(bCamInBag ? 16.f : 12.f)
			.IsInside(Carried->GetActorTransform().InverseTransformPosition(PCB->PlayerCameraManager->GetCameraLocation()));
		if (bIn != bCamInBag)
		{
			bCamInBag = bIn;
			ShowBag(Carried);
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
	// -LabTrack: ten times a second where the player (or his car) is, for a test that walks and drives by itself
	static const bool bTrack = FParse::Param(FCommandLine::Get(), TEXT("LabTrack"));
	if (bTrack)
	{
		static double NextTrack = 0.0;
		const APlayerController* PCT = GetWorld()->GetFirstPlayerController();
		if (const APawn* T = PCT ? PCT->GetPawn() : nullptr; T && FPlatformTime::Seconds() > NextTrack)
		{
			NextTrack = FPlatformTime::Seconds() + 0.1;
			const ULabCombatComponent* K = T->FindComponentByClass<ULabCombatComponent>();
			UE_LOG(LogTemp, Warning, TEXT("[track] %s %.0f %.0f %.0f yaw %.1f view %.1f speed %.0f down %d"), *T->GetName(), T->GetActorLocation().X, T->GetActorLocation().Y,
			       T->GetActorLocation().Z, T->GetActorRotation().Yaw, PCT->GetControlRotation().Yaw, T->GetVelocity().Size2D(), K && K->IsDown());
		}
	}
	if (C && C->IsLocallyControlled() && Cast<APlayerController>(C->GetController()) && FParse::Param(FCommandLine::Get(), TEXT("LabRun")))
	{
		C->AddMovementInput(C->GetControlRotation().Vector());     // tests: keep running forward (screenshots in motion)
	}
	// -LabPerf: every 5 s a line with frame times and video memory (stap 18: "Video memory over budget", stalls after a
	// minute); hitches = frames over 60 ms since the last line
	if (C && C->IsLocallyControlled() && Cast<APlayerController>(C->GetController()) && FParse::Param(FCommandLine::Get(), TEXT("LabPerf")))
	{
		static double NextPerf = 0.0;
		static int32 Hitches = 0, Frames = 0;
		static float Worst = 0.f;
		++Frames;
		Worst = FMath::Max(Worst, DeltaTime);
		Hitches += DeltaTime > 0.06f ? 1 : 0;
		const double T = FPlatformTime::Seconds();
		if (T > NextPerf)
		{
			NextPerf = T + 5.0;
			FTextureMemoryStats M;
			RHIGetTextureMemoryStats(M);
			extern ENGINE_API float GAverageFPS;
			UE_LOG(LogTemp, Warning, TEXT("[perf] t %.0f fps %.0f game %.1f render %.1f gpu %.1f ms, worst %.0f ms, hitches %d/%d, vram %lld MB dedicated, demoted %llu MB, streaming %lld MB, other tex %lld MB, pool %lld MB, wanting %d, at %s"),
			       GetWorld()->GetTimeSeconds(), GAverageFPS, FPlatformTime::ToMilliseconds(GGameThreadTime), FPlatformTime::ToMilliseconds(GRenderThreadTime),
			       FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0)), Worst * 1000.f, Hitches, Frames,
			       M.DedicatedVideoMemory >> 20, GDemotedLocalMemorySize >> 20, M.StreamingMemorySize >> 20, M.NonStreamingMemorySize >> 20, M.TexturePoolSize >> 20,
			       IStreamingManager::Get().GetNumWantingResources(), *C->GetActorLocation().ToString());
			Hitches = Frames = 0;
			Worst = 0.f;
			static bool bDumped = false;
			if (!bDumped && GetWorld()->GetTimeSeconds() > 150.f)
			{
				bDumped = true;     // once, mid-walk: who holds the video memory
				GEngine->Exec(GetWorld(), TEXT("rhi.DumpMemory"), *GLog);
				GEngine->Exec(GetWorld(), TEXT("rhi.DumpResourceMemory 40"), *GLog);
			}
		}
	}
	// -LabRoute=x_y_x_y...: the performance walk (stap 18, tools/unreal/walk_route.py): once the start cover is gone, walk
	// the points in turn (the view turned towards the next one), and log where and when each is reached
	if (C && C->IsLocallyControlled() && Cast<APlayerController>(C->GetController()) && ALabHUD::WorldReady(GetWorld()))
	{
		static TArray<FVector> Route;
		static int32 RouteAt = -1;
		if (RouteAt < 0)
		{
			RouteAt = 0;
			FString R;
			if (FParse::Value(FCommandLine::Get(), TEXT("LabRoute="), R, false))
			{
				TArray<FString> P;
				R.ParseIntoArray(P, TEXT("_"));
				for (int32 i = 0; i + 1 < P.Num(); i += 2)
				{
					Route.Add(FVector(FCString::Atof(*P[i]), FCString::Atof(*P[i + 1]), 0.f));
				}
				UE_LOG(LogTemp, Warning, TEXT("[route] %d points"), Route.Num());
				if (Route.Num() > 0)
				{
					// shortcut: the road lines cut through corners and house fronts, so the walk flies through walls at
					// head height and walking pace; for streaming and frame times the same as walking the street
					C->SetActorEnableCollision(false);
					C->GetCharacterMovement()->SetMovementMode(MOVE_Flying);
					C->GetCharacterMovement()->MaxFlySpeed = 450.f;
				}
			}
		}
		if (Route.IsValidIndex(RouteAt))
		{
			FVector To = Route[RouteAt] + FVector(0.f, 0.f, 350.f) - C->GetActorLocation();
			if (To.Size2D() < 250.f)
			{
				UE_LOG(LogTemp, Warning, TEXT("[route] point %d of %d at %.0f s"), RouteAt + 1, Route.Num(), GetWorld()->GetTimeSeconds());
				++RouteAt;
			}
			else if (AController* K = C->GetController())
			{
				FRotator CR = K->GetControlRotation();
				CR.Yaw = FMath::FixedTurn(CR.Yaw, To.GetSafeNormal2D().Rotation().Yaw, 180.f * DeltaTime);
				K->SetControlRotation(CR);
				C->AddMovementInput(To.GetSafeNormal());
			}
		}
	}
	if (C && C->IsLocallyControlled() && GLabWalk.IsValidIndex(GLabWalkAt))
	{
		static double Since = 0.0;
		static FVector From = FVector::ZeroVector;
		const double Now = GetWorld()->GetTimeSeconds();
		const FVector To = GLabWalk[GLabWalkAt] - C->GetActorLocation();
		if (To.Size2D() < 80.f)
		{
			UE_LOG(LogTemp, Warning, TEXT("[walk] point %d of %d at %.0f s"), GLabWalkAt + 1, GLabWalk.Num(), Now);
			++GLabWalkAt;
			Since = Now;
			From = C->GetActorLocation();
		}
		else
		{
			if (AController* K = C->GetController())
			{
				FRotator CR = K->GetControlRotation();
				CR.Yaw = FMath::FixedTurn(CR.Yaw, To.GetSafeNormal2D().Rotation().Yaw, 270.f * DeltaTime);
				K->SetControlRotation(CR);
			}
			C->AddMovementInput(To.GetSafeNormal2D());
			if (Now - Since > 4.0)      // no 1 m of progress in 4 s: report it and give up, the test decides what next
			{
				if (FVector::Dist2D(From, C->GetActorLocation()) < 100.f)
				{
					UE_LOG(LogTemp, Warning, TEXT("[walk] stuck before point %d at %.0f %.0f %.0f"), GLabWalkAt + 1, C->GetActorLocation().X, C->GetActorLocation().Y, C->GetActorLocation().Z);
					GLabWalk.Reset();
				}
				Since = Now;
				From = C->GetActorLocation();
			}
		}
	}
	if (FPArms && FParse::Param(FCommandLine::Get(), TEXT("LabDebugArms")))
	{
		static double LastA = 0.0;
		if (FPlatformTime::Seconds() - LastA > 3.0)
		{
			LastA = FPlatformTime::Seconds();
			const FTransform Cam = FirstCam->GetActorTransform();
			UE_LOG(LogTemp, Warning, TEXT("[arms] visible %d, hand_r in view %s, hand_l %s, gun %s, anim %s"), FPArms->IsVisible(),
			       *Cam.InverseTransformPosition(FPArms->GetSocketLocation(TEXT("hand_r"))).ToString(),
			       *Cam.InverseTransformPosition(FPArms->GetSocketLocation(TEXT("hand_l"))).ToString(),
			       Gear.IsValidIndex(InHand) ? *Cam.InverseTransformPosition(Gear[InHand].Mesh->GetComponentLocation()).ToString() : TEXT("-"),
			       FPArms->GetAnimInstance() ? *FPArms->GetAnimInstance()->GetClass()->GetName() : TEXT("none"));
		}
	}
	if (FPArms && bFirstPerson && !bDownView && FPArms->IsVisible() != Gear.IsValidIndex(InHand))
	{
		// first-person arms only with something in the hands (empty, they would hang in their rest pose)
		FPArms->SetVisibility(Gear.IsValidIndex(InHand));
		if (FPSleeves)
		{
			FPSleeves->SetVisibility(Gear.IsValidIndex(InHand));
		}
	}
	if (C && Visible && !Gear.IsValidIndex(InHand))
	{
		if (ULabBodyAnimInstance* A = Cast<ULabBodyAnimInstance>(Visible->GetAnimInstance()))
		{
			A->SetHandTargets(0.f, FVector::ZeroVector, FVector::ZeroVector, 0.f, FVector::ZeroVector, FVector::ZeroVector);
			PlaceClerkHands(A, DeltaTime);
		}
	}
	if (!C || !Gear.IsValidIndex(InHand) || !Visible)
	{
		return;
	}
	if (ULabBodyAnimInstance* A = Cast<ULabBodyAnimInstance>(Visible->GetAnimInstance()))
	{
		A->SetAiming(bAiming || GetWorld()->GetTimeSeconds() < ShotUntil);
		A->SetAimPitch(FMath::Clamp(FRotator::NormalizeAxis(C->GetBaseAimRotation().Pitch), -60.f, 60.f));   // no bending through himself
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
	const bool bView = bFirstPerson && FirstCam && Cast<APlayerController>(C->GetController());
	if (bView)
	{
		PlaceViewModel(G);
	}
	else if (InHand == 1)
	{
		HoldPistol(G);
		return;
	}
	else
	{
		// third person the same hold as first person (Rafi 30-11: "in first person kloppen de wapens wel, in third person
		// niet ... pistool draait wel en handen niet"): the gun in front of the body's eyes, both hands put on it by IK,
		// instead of hanging from the right palm while the hands followed the clip.
		// the yaw of the body you SEE (the sample turns the mesh's root after the capsule; Rafi 30-11: pressing S the gun
		// flipped round at once and the body after it). The mannequin's root faces +Y: +90 degrees.
		SightAlpha = FMath::FInterpConstantTo(SightAlpha, bAiming ? 1.f : 0.f, GetWorld()->GetDeltaSeconds(), 6.f);
		const float SeenYaw = bAiming ? C->GetActorRotation().Yaw : C->GetMesh()->GetSocketRotation(TEXT("root")).Yaw + 90.f;
		// Rafi 1-12: the gun went over the head looking up and into the chest looking down: in third person it follows
		// the view's pitch only to 30 degrees, and at rest only half of that
		const float GunPitch = FMath::Clamp(FRotator::NormalizeAxis(C->GetBaseAimRotation().Pitch), -30.f, 30.f) * (bAiming ? 1.f : 0.5f);
		const FQuat EyeQ = FRotator(GunPitch, SeenYaw, 0.f).Quaternion();
		const FTransform Eye(EyeQ, Visible->GetSocketLocation(TEXT("head")) + FRotator(0.f, SeenYaw, 0.f).RotateVector(FVector(12.f, 0.f, 6.f)));
		PlaceViewModel(G, &Eye);
	}
	PlaceHands(G, bView);
}

void ULabPlayerComponent::HoldPistol(FLabGear& G)
{
	// Rafi 19-12 ("de politieagenten zijn geglitcht"): the pistol hung in front of the eyes at the first-person distance and
	// the hands were pulled to it: elbows behind the back, open hands beside the gun. The clips already hold a pistol with two
	// hands, so it sits in the right hand and goes wherever that goes. Place measured from MF_Pistol_Idle_ADS (hand_r's axes).
	const FName Hand(TEXT("hand_r"));
	if (G.Mesh->GetAttachParent() != Visible || G.Mesh->GetAttachSocketName() != Hand)
	{
		G.Mesh->AttachToComponent(Visible, FAttachmentTransformRules::KeepWorldTransform, Hand);
		G.Mesh->SetVisibility(true, true);
	}
	G.Mesh->SetRelativeTransform(FTransform(FQuat(-0.0697f, 0.1758f, 0.981f, 0.0448f).GetNormalized(), FVector(-12.56f, 1.81f, -0.23f), G.Mesh->GetRelativeScale3D()));
	if (ULabBodyAnimInstance* A = Cast<ULabBodyAnimInstance>(Visible->GetAnimInstance()))
	{
		const ULabCombatComponent* K = GetOwner()->FindComponentByClass<ULabCombatComponent>();
		const bool bFree = K && (K->IsDown() || K->IsReloading() || K->IsPlayingBodyClip());
		const ACharacter* C = Owner();
		// the low clip looks at the ground: 18 degrees up makes that straight ahead. An officer does look down at who lies in front
		// of him (ALabEnemyController focuses on him)
		const float Look = C->IsPlayerControlled() ? 18.f
			: FMath::GetMappedRangeValueClamped(FVector2f(-30.f, 0.f), FVector2f(-18.f, 18.f), float(FRotator::NormalizeAxis(C->GetBaseAimRotation().Pitch)));
		A->SetGunInHand(bFree ? 0.f : 1.f, -35.f, Look);
	}
}

void ULabPlayerComponent::PlaceHands(FLabGear& G, bool bViewModel)
{
	// Rafi 30-11: "handen houden de wapens niet goed vast": wrists onto grip points of the gun (from its bounds, per
	// item), elbows down and out. First person both hands (the gun hangs from the camera); third person the left hand
	// (the gun hangs from the right palm). Shortcut: grip points from the mesh bounds; grip sockets per weapon later.
	USkeletalMeshComponent* Rig = bViewModel && FPArms ? FPArms.Get() : Visible.Get();
	ULabBodyAnimInstance* A = Cast<ULabBodyAnimInstance>(Rig->GetAnimInstance());
	const UStaticMesh* SM = G.Mesh->GetStaticMesh();
	if (!A || !SM)
	{
		return;
	}
	const FBox B = SM->GetBoundingBox();
	auto At = [&](float FX, float FZ, float DY)
	{
		const FVector Local(B.Min.X + FX * (B.Max.X - B.Min.X), B.GetCenter().Y + DY, B.Min.Z + FZ * (B.Max.Z - B.Min.Z));
		return G.Mesh->GetComponentTransform().TransformPosition(Local);
	};
	const FQuat Q = G.Mesh->GetComponentQuat();
	FVector GripR, GripL;
	float AlphaL = 1.f;
	switch (InHand)
	{
		case 0:
			GripR = At(0.30f, 0.30f, 0.f);                                                      // rifle: pistol grip
			GripL = G.Mesh->GetComponentTransform().TransformPosition(FVector(9.f, 0.f, 3.5f));  // under the handguard
			break;
		case 1: GripR = At(0.22f, 0.30f, 0.f); GripL = At(0.25f, 0.20f, -2.f); break;   // pistol: both round the grip
		default: GripR = At(0.30f, 0.50f, 0.f); GripL = GripR; AlphaL = 0.f; break;    // lamp: one hand
	}
	// the wrist sits behind and under the grip point
	const FVector WristR = GripR + Q.RotateVector(InHand == 1 ? FVector(-8.f, 1.f, -7.f) : FVector(-7.f, 2.f, -3.f));
	// pistol: the support hand under and round the grip (Rafi 30-11: a finger in front of the sights)
	// the palm under the handguard: the wrist behind it, a little to the left and below (Rafi 30-11: the hand hung open
	// ~10 cm under the rifle)
	const FVector WristL = GripL + Q.RotateVector(InHand == 0 ? FVector(-7.f, -3.f, -4.f) : FVector(-6.f, -5.f, -10.f));
	const FVector ShR = Rig->GetSocketLocation(TEXT("upperarm_r")), ShL = Rig->GetSocketLocation(TEXT("upperarm_l"));
	const FVector PoleR = ShR + Q.RotateVector(FVector(-20.f, 30.f, -40.f));
	const FVector PoleL = ShL + Q.RotateVector(FVector(-10.f, -35.f, -40.f));
	// down (ragdoll) or reloading (the left hand fetches a magazine): the animation's own hands
	const ULabCombatComponent* K = GetOwner()->FindComponentByClass<ULabCombatComponent>();
	const bool bFree = K && (K->IsDown() || K->IsReloading());
	if (bViewModel && FPArms)
	{
		// the first-person arms: targets in their own component space, both hands on the gun (not while reloading the left)
		const FTransform T = FPArms->GetComponentTransform();
		// (the torch has no hold pose of its own: the camera arms use the pistol's, its left hand is free)
		UAnimSequenceBase* ArmsLow = LowPoses.IsValidIndex(InHand) && LowPoses[InHand] ? LowPoses[InHand].Get() : (LowPoses.IsValidIndex(1) ? LowPoses[1].Get() : nullptr);
		A->SetHoldPoses(ArmsLow, HoldPoses.IsValidIndex(InHand) ? HoldPoses[InHand].Get() : nullptr);
		A->SetAiming(bAiming);
		// the torch is one-handed: the arms' pistol pose would keep the left hand up in the picture, so it goes down
		const bool bLamp = InHand == 2;
		const FVector LowL = ShL + FVector(0.f, 0.f, -60.f);
		A->SetHandTargets(1.f, T.InverseTransformPosition(WristR), T.InverseTransformPosition(PoleR),
		                  K && K->IsDown() ? 0.f : (bLamp ? 1.f : AlphaL), T.InverseTransformPosition(bLamp ? LowL : WristL), T.InverseTransformPosition(PoleL), true);
		return;
	}
	// third person too both hands on the gun (it no longer hangs from the right palm); none while down
	const bool bClip = K && K->IsPlayingBodyClip();     // a punch with the torch in the hand: the clip's own arms
	A->SetHandTargets(K && (K->IsDown() || bClip) ? 0.f : 1.f, WristR, PoleR, bFree || bClip ? 0.f : AlphaL, WristL, PoleL);
}

void ULabPlayerComponent::BuildFirstPersonArms()
{
	if (!FirstCam || !Visible || !Body)
	{
		return;
	}
	USceneComponent* Root = FirstCam->GetRootComponent();
	auto Copy = [&](USkeletalMeshComponent* Src, const TCHAR* Name)
	{
		USkeletalMeshComponent* M = NewObject<USkeletalMeshComponent>(FirstCam, MakeUniqueObjectName(FirstCam, USkeletalMeshComponent::StaticClass(), Name));
		M->SetSkeletalMeshAsset(Src->GetSkeletalMeshAsset());
		for (int32 i = 0; i < Src->GetNumMaterials(); ++i)
		{
			M->SetMaterial(i, Src->GetMaterial(i));
		}
		M->SetupAttachment(Root);
		M->SetCastShadow(false);
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		M->bOnlyOwnerSee = false;
		M->RegisterComponent();
		// only the arms: no head, no legs (hiding a bone hides everything below it)
		for (const TCHAR* Bone : {TEXT("neck_01"), TEXT("thigh_l"), TEXT("thigh_r")})
		{
			M->HideBoneByName(Bone, PBO_None);
		}
		return M;
	};
	FPArms = Copy(Visible, TEXT("FPArms"));
	FPArms->SetAnimInstanceClass(ULabBodyAnimInstance::StaticClass());     // no driver: hold/aim pose + hand IK only
	FPArms->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	for (USkeletalMeshComponent* S : TInlineComponentArray<USkeletalMeshComponent*>(Body))
	{
		if (S->GetName() == TEXT("SkeletalMesh"))     // the outfit: sleeves over the arms
		{
			FPSleeves = Copy(S, TEXT("FPSleeves"));
			FPSleeves->SetLeaderPoseComponent(FPArms, true);
			FPSleeves->HideBoneByName(TEXT("hand_r"), PBO_None);
			FPSleeves->HideBoneByName(TEXT("hand_l"), PBO_None);
		}
	}
	// the rig's eyes at the camera: the MetaHuman faces +Y (yaw -90), the head bone ~10 cm behind and 6 cm under the eyes
	const FQuat Rot = FRotator(0.f, -90.f, 0.f).Quaternion();
	const FVector Head = FPArms->GetSocketTransform(TEXT("head"), RTS_Component).GetLocation();
	// shoulders ~12 cm further forward than a real body, so the arms reach the guns held out in front (at +18 the
	// shoulders showed at the bottom of the picture)
	FPArms->SetRelativeLocationAndRotation(FVector(2.f, 0.f, -6.f) - Rot.RotateVector(Head), Rot);
	if (FPSleeves)
	{
		FPSleeves->SetRelativeTransform(FPArms->GetRelativeTransform());
	}
	FPArms->SetVisibility(false, true);
	if (FPSleeves)
	{
		FPSleeves->SetVisibility(false);
	}
	UE_LOG(LogTemp, Warning, TEXT("[lab] first-person arms: head at %s, sleeves %d, mesh %s"), *Head.ToString(), FPSleeves != nullptr,
	       FPArms->GetSkeletalMeshAsset() ? *FPArms->GetSkeletalMeshAsset()->GetName() : TEXT("none"));
}

void ULabPlayerComponent::PlaceViewModel(FLabGear& G, const FTransform* Eye)
{
	// further out than a hand's length so the hands show at the bottom of the picture; first person (Rafi 30-11: "de wapens zitten te veel in de weg"; "het pistool altijd onder de crosshair"): the item
	// hangs in front of the camera, along the view. The sight point (top, rear third of the mesh) sits at a fixed spot in
	// view space: pistol just under the crosshair, on it when aiming; rifle low right, on the crosshair when aiming
	// lamp low right.
	const float A = FMath::SmoothStep(0.f, 1.f, SightAlpha);
	FVector Hip, Aim;
	switch (InHand)
	{
		case 0: Hip = FVector(30.f, 9.f, -3.5f);  Aim = FVector(32.f, 0.f, 0.f); break;        // rifle: stock at the shoulder; dot on the eye line
		case 1: Hip = FVector(30.f, 4.f, -6.5f); Aim = FVector(38.f, 0.f, -0.2f); break;       // pistol
		default: Hip = FVector(30.f, 12.f, -13.f); Aim = FVector(34.f, 3.f, -4.f); break;     // lamp: low right in the hand (Rafi 13-12), up ahead aiming
	}
	const FVector At = FMath::Lerp(Hip, Aim, A);
	const UStaticMesh* SM = G.Mesh->GetStaticMesh();
	const FBox B = SM ? SM->GetBoundingBox() : FBox(FVector(-10.f), FVector(10.f));
	// the rifle: the centre of its holographic sight's window (tools/props/gear.py prints it); others: top, rear third
	// the eye line per sight (cm in the rifle's frame, printed by tools/props/attachments.py; glb Y is Unreal -Y)
	FVector RifleSight(-5.15f, -0.35f, 14.52f);                                   // holo: its red dot
	if (Loadout.RifleSight == ELabSight::Iron)
	{
		RifleSight = FVector(20.f, -0.33f, 14.2f);                                // along the rail to the front sight post
	}
	else if (Loadout.RifleSight == ELabSight::Scope)
	{
		RifleSight = FVector(-13.12f, -0.43f, 14.69f);                            // middle of the scope's rear lens
	}
	const FVector Sight = (InHand == 0 ? RifleSight
	                                   : FVector(B.Min.X + 0.3f * (B.Max.X - B.Min.X), B.GetCenter().Y, B.Max.Z)) * G.Mesh->GetRelativeScale3D();
	// held BY the camera (attached), so it moves with the view in the same frame (Rafi 30-11: turning fast, the
	// sight fell behind the crosshair: the camera showed last frame's place while the gun was set to this frame's)
	USceneComponent* Parent = Eye ? Visible.Get() : FirstCam->GetRootComponent();
	if (G.Mesh->GetAttachParent() != Parent)
	{
		G.Mesh->AttachToComponent(Parent, FAttachmentTransformRules::KeepWorldTransform);
	}
	// Rafi 30-11 evening: not aiming = at rest, "rust modus": the gun lowered and turned in a little (muzzle down-left),
	// both hands on it, out of the way; right mouse brings it up to the eye
	FRotator RestRot(0.f, 0.f, 0.f);
	switch (InHand)
	{
		case 0: RestRot = FRotator(-12.f, -10.f, -6.f); break;    // rifle: low ready
		case 1: RestRot = FRotator(-25.f, -8.f, 0.f); break;      // pistol: low ready, two hands
		default: RestRot = FRotator(-10.f, -20.f, 0.f); break;    // lamp: beam ahead, down and in, its body seen past the hand
	}
	ReadyAlpha = FMath::FInterpTo(ReadyAlpha, GetWorld()->GetTimeSeconds() < ShotUntil ? 1.f : 0.f, GetWorld()->GetDeltaSeconds(), 12.f);
	FQuat R = FQuat::Slerp(RestRot.Quaternion(), FQuat::Identity, FMath::Max(A, ReadyAlpha));
	// reloading (Rafi 30-11: in first person you saw nothing of it): the gun rolls onto its side and dips towards the
	// chest, the left hand goes to the magazine well, then everything comes back
	const ULabCombatComponent* K = GetOwner()->FindComponentByClass<ULabCombatComponent>();
	ReloadAlpha = FMath::FInterpTo(ReloadAlpha, K && K->IsReloading() ? 1.f : 0.f, GetWorld()->GetDeltaSeconds(), 8.f);
	FVector Dip = FVector::ZeroVector;
	if (ReloadAlpha > 0.01f)
	{
		R = R * FQuat::Slerp(FQuat::Identity, FRotator(-12.f, 8.f, 38.f).Quaternion(), ReloadAlpha);
		Dip = FVector(-4.f, -3.f, -7.f) * ReloadAlpha;
	}
	// recoil: back and muzzle up, gone in ~0.15 s (Rafi 30-11: "het pistool reageert niet op schoten")
	KickAlpha = FMath::FInterpTo(KickAlpha, 0.f, GetWorld()->GetDeltaSeconds(), 14.f);
	if (KickAlpha > 0.01f)
	{
		const float Up = InHand == 1 ? 9.f : 3.5f;
		R = R * FRotator(Up * KickAlpha, 0.f, 0.f).Quaternion();
		Dip += FVector(-(InHand == 1 ? 3.f : 2.5f) * KickAlpha, 0.f, 0.4f * KickAlpha);
	}
	if (Eye)
	{
		// third person: lower at rest than the first-person view (there it only has to stay out of the picture)
		// (there the gun at the eye line read as aiming all the time): at rest the gun at the chest, muzzle further down
		const float Rest = 1.f - FMath::Max(A, ReadyAlpha);
		// the torch: low at the right side of the chest, the arm bent, beam ahead (not at the eye like a gun)
		// Rafi 13-12: the torch at rest hangs in the hand at the side (arm low, beam ahead and down); aiming brings it up
		const FVector Low = (InHand == 2 ? FVector(-22.f, 18.f, -72.f) : FVector(-6.f, -3.f, -24.f)) * Rest;
		const FQuat RT = FQuat::Slerp(FQuat::Identity, FRotator(-15.f, -5.f, 0.f).Quaternion(), Rest) * R;
		G.Mesh->SetWorldLocationAndRotation(Eye->TransformPosition(At + Dip + Low - RT.RotateVector(Sight)), Eye->GetRotation() * RT);
		G.Mesh->SetVisibility(true, true);
		return;
	}
	G.Mesh->SetRelativeLocationAndRotation(At + Dip - R.RotateVector(Sight), R);
	// the scope picture covers everything when fully up: the rifle out of the way then
	const bool bHide = InHand == 0 && Loadout.RifleSight == ELabSight::Scope && SightAlpha > 0.9f;
	G.Mesh->SetVisibility(!bHide, true);
	if (FPArms)
	{
		FPArms->SetVisibility(!bHide && Gear.IsValidIndex(InHand));
		if (FPSleeves)
		{
			FPSleeves->SetVisibility(!bHide && Gear.IsValidIndex(InHand));
		}
	}
}

float ULabPlayerComponent::GetScopeAlpha() const
{
	// the scope: looked through as a picture (its lenses are solid in the model); holo and iron sights are real 3D
	return bFirstPerson && InHand == 0 && Loadout.RifleSight == ELabSight::Scope ? SightAlpha : 0.f;
}

void ULabPlayerComponent::SetLoadout(const FLabLoadout& L)
{
	Loadout = L;
	ApplyLoadout();
	if (GetOwnerRole() < ROLE_Authority)
	{
		ServerSetLoadout(L);
	}
}

void ULabPlayerComponent::ServerSetLoadout_Implementation(FLabLoadout L)
{
	Loadout = L;
	ApplyLoadout();
}

void ULabPlayerComponent::CycleSight()
{
	FLabLoadout L = Loadout;
	L.RifleSight = ELabSight((uint8(L.RifleSight) + 1) % 3);
	SetLoadout(L);
	GConfig->SetInt(TEXT("LabLoadout"), TEXT("RifleSight"), int32(L.RifleSight), GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}

void ULabPlayerComponent::ToggleSuppressor()
{
	FLabLoadout L = Loadout;
	L.bSuppressor = !L.bSuppressor;
	SetLoadout(L);
	GConfig->SetBool(TEXT("LabLoadout"), TEXT("Suppressor"), L.bSuppressor, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}

void ULabPlayerComponent::SetLamp(bool bOn)
{
	bLampOn = bOn;
	OnRep_Lamp();
	if (GetOwnerRole() < ROLE_Authority)
	{
		ServerSetLamp(bOn);
	}
}

void ULabPlayerComponent::ServerSetLamp_Implementation(bool bOn)
{
	bLampOn = bOn;
	OnRep_Lamp();
}

void ULabPlayerComponent::OnRep_Lamp()
{
	if (!Gear.IsValidIndex(2) || !Gear[2].Mesh)
	{
		return;
	}
	if (!Beam)
	{
		// a torch: a narrow bright cone with a soft edge, ~30 m, casting shadows (it is the light you search with)
		Beam = NewObject<USpotLightComponent>(GetOwner(), TEXT("LampBeam"));
		Beam->SetupAttachment(Gear[2].Mesh);
		Beam->SetIntensityUnits(ELightUnits::Lumens);
		Beam->SetIntensity(6000.f);      // a strong tactical torch (~1000 lm real) reads as one in daylight too
		Beam->SetInnerConeAngle(9.f);
		Beam->SetOuterConeAngle(22.f);
		Beam->SetAttenuationRadius(3000.f);
		Beam->SetLightColor(FLinearColor(1.f, 0.96f, 0.9f));
		Beam->SetCastShadows(true);
		Beam->RegisterComponent();
		const FBox B = Gear[2].Mesh->GetStaticMesh() ? Gear[2].Mesh->GetStaticMesh()->GetBoundingBox() : FBox(FVector(-7.f), FVector(7.f));
		Beam->SetRelativeLocationAndRotation(FVector(B.Max.X + 1.f, B.GetCenter().Y, B.GetCenter().Z), FRotator::ZeroRotator);   // the lens: +X
	}
	// hidden, not invisible: changing the view turns the visibility of all gear and what hangs on it back on, and then the
	// torch on his belt lit his leg (19-12)
	Beam->SetHiddenInGame(!(bLampOn && InHand == 2));
}

void ULabPlayerComponent::ApplyLoadout()
{
	// the parts hang on the rifle at the identity: they were exported in the rifle's own frame (tools/props/attachments.py)
	if (!Gear.IsValidIndex(0) || !Gear[0].Mesh || !Gear[0].Mesh->GetStaticMesh())   // no rifle (unarmed guard): no parts
	{
		return;
	}
	auto Part = [&](TObjectPtr<UStaticMeshComponent>& P, const TCHAR* Name)
	{
		if (!P)
		{
			P = NewObject<UStaticMeshComponent>(GetOwner(), Name);
			P->SetupAttachment(Gear[0].Mesh);
			P->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			P->RegisterComponent();
		}
	};
	Part(SightPart, TEXT("RifleSight"));
	Part(MuzzlePart, TEXT("RifleMuzzle"));
	static const TCHAR* Sights[] = {nullptr, TEXT("/Game/Lab/Parts/sight_holo/sight_holo/StaticMeshes/sight_holo.sight_holo"),
	                                TEXT("/Game/Lab/Parts/sight_acog/sight_acog/StaticMeshes/sight_acog.sight_acog")};
	const TCHAR* S = Sights[uint8(Loadout.RifleSight)];
	SightPart->SetStaticMesh(S ? LoadObject<UStaticMesh>(nullptr, S) : nullptr);
	MuzzlePart->SetStaticMesh(Loadout.bSuppressor ? LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Lab/Parts/suppressor/suppressor/StaticMeshes/suppressor.suppressor")) : nullptr);
	SightPart->SetRelativeTransform(FTransform::Identity);
	MuzzlePart->SetRelativeTransform(FTransform::Identity);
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
	OnRep_Lamp();
	if (bFirstPerson && FPArms)
	{
		// Rafi 30-11: the torch never showed in first person: it was hidden with the body when first person began
		for (int32 i = 0; i < Gear.Num(); ++i)
		{
			Gear[i].Mesh->SetVisibility(i == InHand, true);
		}
	}
	UpdateStrafe();
}

void ULabPlayerComponent::ServerSetInHand_Implementation(int32 Index)
{
	InHand = Gear.IsValidIndex(Index) ? Index : INDEX_NONE;
	PlaceGear();
	UpdateStrafe();
}

bool ULabPlayerComponent::NoWallTo(const AActor* A, const FVector& At, float Slack) const
{
	const APawn* P = Cast<APawn>(GetOwner());
	FCollisionQueryParams Q(TEXT("NoWall"), true, P);
	Q.AddIgnoredActor(Body);
	Q.AddIgnoredActor(Carried);
	FHitResult H;
	return P && (!GetWorld()->LineTraceSingleByChannel(H, P->GetPawnViewLocation(), At, ECC_Visibility, Q) || H.GetActor() == A
		|| FVector::Dist(H.ImpactPoint, At) < Slack);
}

ALabPlanBoard* ULabPlayerComponent::BoardInView() const
{
	const APawn* P = Cast<APawn>(GetOwner());
	for (TActorIterator<ALabPlanBoard> It(GetWorld()); P && It; ++It)
	{
		const FVector To = It->GetActorLocation() - P->GetPawnViewLocation();
		if (To.Size() < 260.f && FVector::DotProduct(To.GetSafeNormal(), P->GetBaseAimRotation().Vector()) > 0.75f
			&& NoWallTo(*It, It->GetActorLocation(), 5.f))      // 20-12: it opened through the hallway wall
		{
			return *It;
		}
	}
	return nullptr;
}

static const TCHAR* const BookEn = TEXT("read the handbook");
static const TCHAR* const BookNl = TEXT("handboek lezen");
static const TCHAR* const BedEn = TEXT("sleep");
static const TCHAR* const BedNl = TEXT("slapen");

// the four beds in the base (tools/buildings/basis.py, export basis.json): the middle of the mattress
static const FVector LabBeds[] = {FVector(-64343.f, -5874.f, 420.f), FVector(-64343.f, -5874.f, 740.f), FVector(-64245.f, -6627.f, 740.f), FVector(-64245.f, -6627.f, 1045.f)};

bool ULabPlayerComponent::BedInView() const
{
	const APawn* P = Cast<APawn>(GetOwner());
	for (const FVector& Bed : LabBeds)
	{
		const FVector To = P ? Bed - P->GetPawnViewLocation() : FVector::ZeroVector;
		// flat angle: right beside the bed you look over it
		if (P && To.Size() < 260.f && FVector::DotProduct(To.GetSafeNormal2D(), P->GetBaseAimRotation().Vector().GetSafeNormal2D()) > 0.5f && NoWallTo(nullptr, Bed, 110.f))
		{
			return true;
		}
	}
	return false;
}

bool ULabPlayerComponent::BookInView() const
{
	const APawn* P = Cast<APawn>(GetOwner());
	const ALabHeistState* HS = ALabHeistState::Get(GetWorld());
	const AActor* B = HS ? HS->Handbook.Get() : nullptr;
	const FVector To = P && B ? B->GetActorLocation() - P->GetPawnViewLocation() : FVector::ZeroVector;
	return P && B && To.Size() < 220.f && FVector::DotProduct(To.GetSafeNormal(), P->GetBaseAimRotation().Vector()) > 0.9f && NoWallTo(B, B->GetActorLocation(), 30.f);
}

void ULabPlayerComponent::ServerSleep_Implementation(float Hour)
{
	const ALabHeistState* HS = ALabHeistState::Get(GetWorld());
	const ULabCombatComponent* K = GetOwner()->FindComponentByClass<ULabCombatComponent>();
	const bool bNearBed = Algo::AnyOf(LabBeds, [this](const FVector& B) { return FVector::Dist(B, GetOwner()->GetActorLocation()) < 400.f; });
	if (!HS || !bNearBed || (K && K->IsDown()) || !FMath::IsFinite(Hour))
	{
		return;
	}
	if (HS->IsAlarm())
	{
		ClientNotice(FLabSettings::Both(TEXT("You cannot sleep now: the police are looking for you"), TEXT("Nu slapen kan niet: de politie zoekt je")));
		return;
	}
	WakeAt = FMath::Clamp(Hour, 0.f, 23.99f);
	SleptAt = GetOwner()->GetActorLocation();
}

void ULabPlayerComponent::WakeUp(bool bRested)
{
	WakeAt = -1.f;
	if (ULabCombatComponent* K = GetOwner()->FindComponentByClass<ULabCombatComponent>(); K && bRested)
	{
		K->Heal(100.f);
	}
}

void ULabPlayerComponent::ClientSleep_Implementation(bool bAsleep, bool bRing)
{
	const APawn* P = Cast<APawn>(GetOwner());
	APlayerController* PC = P ? Cast<APlayerController>(P->GetController()) : nullptr;
	if (PC && PC->PlayerCameraManager)
	{
		PC->PlayerCameraManager->StartCameraFade(bAsleep ? 0.f : 1.f, bAsleep ? 1.f : 0.f, bAsleep ? 1.5f : 2.5f, FLinearColor::Black, true, bAsleep);
	}
	if (bRing)
	{
		if (USoundBase* S = LoadObject<USoundBase>(nullptr, TEXT("/Game/Lab/Fx/S_Wekker.S_Wekker")))
		{
			UGameplayStatics::PlaySound2D(this, S, 0.7f);
		}
	}
}

void ULabPlayerComponent::Scout(const APlayerController* PC)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const ALabHeistState* HS = ALabHeistState::Get(GetWorld());
	const APawn* P = PC->GetPawn();
	if (Now < NextScout || !HS || !P || !PC->PlayerCameraManager)
	{
		return;
	}
	NextScout = Now + 0.1;
	const FVector Eye = PC->PlayerCameraManager->GetCameraLocation();
	const FVector Dir = PC->PlayerCameraManager->GetCameraRotation().Vector();
	AActor* Best = nullptr;
	float BestDot = 0.f;
	FCollisionQueryParams Q(TEXT("Scout"), true, P);
	Q.AddIgnoredActor(Body);
	auto Look = [&](AActor* A, const FVector& At, float Size)
	{
		const FVector To = At - Eye;
		const float D = To.Size(), Dot = FVector::DotProduct(To / FMath::Max(D, 1.f), Dir);
		// within 15 m and in the middle of the view: 6 degrees, or on the thing itself when close by
		if (FVector::Dist(At, P->GetActorLocation()) > 1500.f || Dot < BestDot || Dot < 0.5f
			|| (Dot < 0.9945f && FMath::Sqrt(1.f - Dot * Dot) * D > Size) || HS->HasNote(A))
		{
			return;
		}
		FHitResult H;
		if (GetWorld()->LineTraceSingleByChannel(H, Eye, At, ECC_Visibility, Q) && H.GetActor() != A && FVector::Dist(H.ImpactPoint, At) > Size)
		{
			return;      // something in between
		}
		Best = A;
		BestDot = Dot;
	};
	for (TActorIterator<ALabSecurityCamera> It(GetWorld()); It; ++It)
	{
		Look(*It, It->GetActorLocation(), 40.f);
	}
	for (TActorIterator<ALabCameraRecorder> It(GetWorld()); It; ++It)
	{
		Look(*It, It->GetActorLocation(), 80.f);
	}
	for (TActorIterator<AMuseumDoor> It(GetWorld()); It; ++It)
	{
		if (It->NeedsCode() || It->GetCardLevel() > 0)
		{
			Look(*It, It->UsePoint->GetComponentLocation() + FVector(0.f, 0.f, 140.f), 90.f);      // the use point is on the floor
		}
	}
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		// by body name: the tag lab_guard does not replicate
		const ULabPlayerComponent* G = It->FindComponentByClass<ULabPlayerComponent>();
		if (G && G->BodyClass && G->BodyClass->GetName().Contains(TEXT("_Bewaker")))
		{
			Look(*It, It->GetActorLocation() + FVector(0.f, 0.f, 30.f), 60.f);
		}
	}
	if (Best != ScoutAt.Get())
	{
		ScoutAt = Best;
		ScoutSince = Now;
	}
	else if (Best && Now - ScoutSince >= 2.0)
	{
		ScoutSince = Now;       // not asked again before the answer is here
		UE_LOG(LogTemp, Display, TEXT("[verkennen] looked at %s"), *Best->GetName());
		ServerNote(Best);
	}
}

void ULabPlayerComponent::ServerNote_Implementation(AActor* What)
{
	ALabHeistState* HS = ALabHeistState::Get(GetWorld());
	UE_LOG(LogTemp, Display, TEXT("[verkennen] %s noted %s"), *GetOwner()->GetName(), *GetNameSafe(What));
	if (HS && What && FVector::Dist(What->GetActorLocation(), GetOwner()->GetActorLocation()) < 2000.f)
	{
		if (const FName Sheet = HS->AddNote(What); !Sheet.IsNone())
		{
			ClientNoted(Sheet);
		}
	}
}

void ULabPlayerComponent::ClientNoted_Implementation(FName Sheet)
{
	const FString S = Sheet.ToString();
	FString T;
	if (S.StartsWith(TEXT("ronde_")))
	{
		const FString Who = S.Mid(6, 1).ToUpper() + S.Mid(7);
		T = FLabSettings::L(*FString::Printf(TEXT("the round of guard %s"), *Who), *FString::Printf(TEXT("de ronde van bewaker %s"), *Who));
	}
	else
	{
		T = S == TEXT("camera") ? FLabSettings::L(TEXT("camera"), TEXT("camera"))
		  : S == TEXT("code") ? FLabSettings::L(TEXT("door with a code lock"), TEXT("deur met cijferslot"))
		  : S == TEXT("pas") ? FLabSettings::L(TEXT("door that needs a keycard"), TEXT("deur met paslezer"))
		  : S == TEXT("beveiliging") ? FLabSettings::L(TEXT("security room"), TEXT("beveiligingsruimte"))
		  : S == TEXT("briefje") ? FLabSettings::L(TEXT("note"), TEXT("briefje")) : FLabSettings::L(TEXT("guard"), TEXT("bewaker"));
	}
	ClientNotice_Implementation(FLabSettings::L(TEXT("Noted: "), TEXT("Genoteerd: ")) + T);
}

void ULabPlayerComponent::Interact()
{
	if (!ALabHUD::WorldReady(GetWorld()))
	{
		UE_LOG(LogTemp, Warning, TEXT("[lab] interact ignored: the start cover is up"));      // 16-12: every game began with the loot bag on the back
		return;
	}
	// the plan board is only a view, on this machine; whatever else E would do here goes first
	if (ALabPlanBoard* B = BoardInView(); B && GetInteractPrompt().EndsWith(FLabSettings::L(BoardEn, BoardNl)))
	{
		B->Begin(Cast<APlayerController>(Owner() ? Owner()->GetController() : nullptr));
		return;
	}
	// the handbook and the alarm clock too
	if (const FString P = GetInteractPrompt(); P.EndsWith(FLabSettings::L(BookEn, BookNl)) || P.EndsWith(FLabSettings::L(BedEn, BedNl)))
	{
		const APlayerController* PC = Cast<APlayerController>(Owner() ? Owner()->GetController() : nullptr);
		if (ALabHUD* H = PC ? Cast<ALabHUD>(PC->GetHUD()) : nullptr)
		{
			H->OpenPanel(P.EndsWith(FLabSettings::L(BedEn, BedNl)) ? ALabHUD::EPanel::Alarm : ALabHUD::EPanel::Book);
		}
		return;
	}
	// the barber and the clothing shop: choose from a list, this machine's own
	if (const FString P = GetInteractPrompt(); !P.IsEmpty() && P == ALabShop::Prompt(this) && !ALabShop::LookService(this).IsNone())
	{
		const APlayerController* PC = Cast<APlayerController>(Owner() ? Owner()->GetController() : nullptr);
		if (ALabHUD* H = PC ? Cast<ALabHUD>(PC->GetHUD()) : nullptr)
		{
			if (bMasked && ALabShop::LookService(this) == TEXT("hair"))
			{
				ClientNotice_Implementation(FLabSettings::L(TEXT("Take your balaclava off first"), TEXT("Zet eerst je bivakmuts af")));
				return;
			}
			H->OpenPanel(ALabHUD::EPanel::Look);
		}
		return;
	}
	// a short press never puts the bag down (20-12: a step too far from the loot and it lay on the floor): hold the key
	if (const FString P = GetInteractPrompt(); Carried && (P.IsEmpty() || P == PutDownPrompt()))
	{
		HoldSince = GetWorld()->GetTimeSeconds();
		return;
	}
	ServerInteract();     // the server decides, so two players cannot take the same bag
}

// 25-12 play test: the monitor guard drops within reach of the recorder (often between you and it), so E dragged his body every
// time: a recorder within reach that still has work wins; drag him from a step further away, or once it is done
static bool RecorderFirst(const UWorld* World, const FVector& At, int32 Card)
{
	const ALabHeistState* HS = ALabHeistState::Get(World);
	if (!HS || (HS->bCamerasOff && (HS->bAlarmOff || Card < 2)))
	{
		return false;
	}
	for (TActorIterator<ALabCameraRecorder> It(World); It; ++It)
	{
		if (FVector::Dist(It->GetActorLocation(), At) < It->Reach)
		{
			return true;
		}
	}
	return false;
}

FString ULabPlayerComponent::PutDownPrompt()
{
	return FLabSettings::KeyText(FLabSettings::Key(TEXT("k_use"))) + TEXT(": ") + FLabSettings::L(TEXT("hold to put bag down"), TEXT("ingedrukt houden: tas neerzetten"));
}

float ULabPlayerComponent::GetActionProgress() const
{
	const float Held = HoldSince >= 0.f ? GetWorld()->GetTimeSeconds() - HoldSince : 0.f;
	return Held > 0.25f ? FMath::Min((Held - 0.25f) / 0.45f, 1.f) : ActionProgress;      // a tap shows no ring
}

void ULabPlayerComponent::ServerPutDown_Implementation()
{
	const ACharacter* C = Owner();
	const ULabCombatComponent* K = C ? C->FindComponentByClass<ULabCombatComponent>() : nullptr;
	if (!C || !Carried || (K && K->IsDown()) || ActionLoot.IsValid() || ActionDoor.IsValid())
	{
		return;
	}
	// put it down in front of the feet
	Carried->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	const FVector Feet = C->GetActorLocation() - FVector(0.f, 0.f, C->GetSimpleCollisionHalfHeight());
	Carried->SetActorLocationAndRotation(Feet + C->GetActorForwardVector() * 70.f, FRotator(0.f, C->GetActorRotation().Yaw, 0.f));
	AActor* Bag = Carried;
	Carried = nullptr;
	ShowBag(Bag);
	SlingRifle();
	UE_LOG(LogTemp, Warning, TEXT("[lab] put down %s"), *Bag->GetName());
}

/** Rafi 19-12: what the fence sells, and his prices. */
struct FLabWare
{
	const TCHAR* Tag;
	const TCHAR* En;
	const TCHAR* Nl;
	int32 Price;
};
enum { WareLockpick, WareMask, WareCutter, WareBigBag };      // saved as bits: keep the order
static const FLabWare LabWares[] = {
	{TEXT("lab_koop_lockpick"), TEXT("lockpick set"), TEXT("lockpickset"), 150},
	{TEXT("lab_koop_bivakmuts"), TEXT("balaclava"), TEXT("bivakmuts"), 40},
	{TEXT("lab_koop_betonschaar"), TEXT("bolt cutter"), TEXT("betonschaar"), 120},      // for the chain on the gates behind the museum (AMuseumGate)
	{TEXT("lab_koop_tas"), TEXT("big bag"), TEXT("grote tas"), 200},
};

int32 ULabPlayerComponent::WareInView() const
{
	const ACharacter* C = Cast<ACharacter>(GetOwner());
	if (!C)
	{
		return INDEX_NONE;
	}
	const FVector Eye = C->GetPawnViewLocation(), Look = C->GetBaseAimRotation().Vector();
	int32 Best = INDEX_NONE;
	float BestDot = 0.85f;         // wide: in third person the camera looks from beside him
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (It->IsHidden() || FVector::Dist(It->GetActorLocation(), C->GetActorLocation()) > 250.f)
		{
			continue;
		}
		const float Dot = FVector::DotProduct((It->GetActorLocation() - Eye).GetSafeNormal(), Look);
		if (!Carried && Dot > BestDot && It->Tags.Contains(FName("lab_pickup")) && !It->GetAttachParentActor())
		{
			Best = INDEX_NONE;      // a bag on the floor (just bought) is what he looks at: E picks it up
			BestDot = Dot;
		}
		for (int32 i = 0; i < UE_ARRAY_COUNT(LabWares) && Dot > BestDot; ++i)
		{
			// already his: skipped, or it hides what lies beside it (20-12); his big bag he can take along in a new game
			if (It->Tags.Contains(FName(LabWares[i].Tag)) && !(Owns(i) && (i != WareBigBag || BigBag)) && NoWallTo(*It, It->GetComponentsBoundingBox().GetCenter(), 60.f))
			{
				Best = i;
				BestDot = Dot;
			}
		}
	}
	return Best;
}

void ULabPlayerComponent::Buy(int32 Ware)
{
	const FLabWare& W = LabWares[Ware];
	ACharacter* C = Owner();
	if (!Owns(Ware))
	{
		if (Saldo < W.Price)
		{
			ClientNotice(FString::Printf(TEXT("%s: %s (%s %s)"), *FLabSettings::Both(TEXT("Not enough money"), TEXT("Te weinig geld")), *Euros(W.Price), *FLabSettings::Both(TEXT("you have"), TEXT("je hebt")), *Euros(Saldo)));
			return;
		}
		Saldo -= W.Price;
		Owned |= 1 << Ware;
		ClientSaveSaldo(Saldo, Owned);
		ClientNotice(FString::Printf(TEXT("%s: %s.  %s %s"), *FLabSettings::Both(TEXT("Bought"), TEXT("Gekocht")), *FLabSettings::Both(W.En, W.Nl), *FLabSettings::Both(TEXT("Balance"), TEXT("Saldo")), *Euros(Saldo)));
		UE_LOG(LogTemp, Warning, TEXT("[heist] %s bought %s for EUR %d (balance %d)"), *C->GetName(), W.En, W.Price, Saldo);
	}
	if (Ware == WareBigBag && !BigBag)
	{
		// in front of his feet, like a bag put down; E picks it up
		FActorSpawnParameters P;
		P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		const FVector Feet = C->GetActorLocation() - FVector(0.f, 0.f, C->GetSimpleCollisionHalfHeight());
		BigBag = GetWorld()->SpawnActor<ALabBigBag>(Feet + C->GetActorForwardVector() * 70.f, FRotator(0.f, C->GetActorRotation().Yaw, 0.f), P);
	}
}

bool ULabPlayerComponent::IsBagFull() const
{
	return Carried && BagPieces >= (Carried->IsA<ALabBigBag>() ? 8 : 4);
}

bool ULabPlayerComponent::Spend(int32 Amount)
{
	if (Saldo < Amount)
	{
		return false;
	}
	Saldo -= Amount;
	ClientSaveSaldo(Saldo, Owned);
	return true;
}

void ULabPlayerComponent::ServerEat_Implementation()
{
	ULabCombatComponent* K = GetOwner()->FindComponentByClass<ULabCombatComponent>();
	if (!K || K->IsDown())
	{
		return;
	}
	if (Pocket.IsEmpty())
	{
		ClientNotice(FLabSettings::Both(TEXT("You have nothing to eat. A supermarket sells food"), TEXT("Je hebt niets te eten. Een supermarkt verkoopt eten")));
		return;
	}
	if (K->GetHealth() >= 100.f)
	{
		ClientNotice(FLabSettings::Both(TEXT("You are not hurt"), TEXT("Je bent niet gewond")));
		return;
	}
	const FLabFood& F = ALabShop::Food(Pocket.Pop());
	K->Heal(F.Heal);
	K->MulticastSound((uint8)ELabMeleeSound::Eat, GetOwner()->GetActorLocation());
	ClientNotice(FString::Printf(TEXT("%s: %s (+%d)"), *FLabSettings::Both(TEXT("Eaten"), TEXT("Opgegeten")), *FLabSettings::Both(F.En, F.Nl), FMath::RoundToInt(F.Heal)));
	UE_LOG(LogTemp, Warning, TEXT("[shop] %s ate %s, health %.0f"), *GetOwner()->GetName(), F.En, K->GetHealth());
}

void ULabPlayerComponent::PlaceClerkHands(ULabBodyAnimInstance* A, float Dt)
{
	HandsUp = FMath::FInterpTo(HandsUp, ClerkPose == 1 ? 1.f : 0.f, Dt, 7.f);
	HandInTill = FMath::FInterpTo(HandInTill, ClerkPose == 2 ? 1.f : 0.f, Dt, 5.f);
	const ULabCombatComponent* K = GetOwner()->FindComponentByClass<ULabCombatComponent>();
	if (HandsUp + HandInTill < 0.01f || (K && K->IsDown()))
	{
		return;
	}
	const FVector Fwd = GetOwner()->GetActorForwardVector(), Right = GetOwner()->GetActorRightVector(), Up = FVector::UpVector;
	const FVector ShR = Visible->GetSocketLocation(TEXT("upperarm_r")), ShL = Visible->GetSocketLocation(TEXT("upperarm_l"));
	// beside the head, a little in front; or both hands going in and out of the drawer
	const float Dip = 6.f * FMath::Sin(GetWorld()->GetTimeSeconds() * 6.f);
	const float Till = HandInTill / (HandsUp + HandInTill);
	const FVector R = FMath::Lerp(ShR + Fwd * 16.f + Right * 14.f + Up * 30.f, FVector(ClerkTill) + Right * 8.f + Up * (12.f + Dip), Till);
	const FVector L = FMath::Lerp(ShL + Fwd * 16.f - Right * 14.f + Up * 30.f, FVector(ClerkTill) - Right * 8.f + Up * (12.f - Dip), Till);
	const float Alpha = FMath::Min(1.f, HandsUp + HandInTill);
	A->SetHandTargets(Alpha, R, ShR + Right * 45.f - Up * 25.f, Alpha, L, ShL - Right * 45.f - Up * 25.f);
}

void ULabPlayerComponent::ServerToggleMask_Implementation()
{
	if (!Owns(WareMask))
	{
		ClientNotice(FLabSettings::Both(TEXT("You have no balaclava. The fence sells them"), TEXT("Je hebt geen bivakmuts. De heler verkoopt ze")));
		return;
	}
	bMasked = !bMasked;
	OnRep_Masked();
	const ALabHeistState* HS = ALabHeistState::Get(GetWorld());
	ClientNotice(!bMasked ? FLabSettings::Both(TEXT("Balaclava off"), TEXT("Bivakmuts af"))
		: HS && !HS->bMuseumClosed ? FLabSettings::Both(TEXT("Balaclava on: guards find that suspicious by day"), TEXT("Bivakmuts op: overdag vinden bewakers dat verdacht"))
		: FLabSettings::Both(TEXT("Balaclava on"), TEXT("Bivakmuts op")));
}

void ULabPlayerComponent::OnRep_BodyClass()
{
	if (!Body || !BodyClass || Body->GetClass() == BodyClass)
	{
		return;                       // before BeginPlay: SpawnBody comes there
	}
	// everything of his own that hangs on the body (gear, belt, straps, the bag he carries) moves to the same bone of the new one
	struct FHung { USceneComponent* C; FName Bone; FTransform At; };
	TArray<FHung> Hung;
	for (USceneComponent* On : TInlineComponentArray<USceneComponent*>(Body))
	{
		for (USceneComponent* Kid : TArray<USceneComponent*>(On->GetAttachChildren()))
		{
			if (Kid && Kid->GetOwner() != Body)
			{
				Hung.Add({Kid, Kid->GetAttachSocketName(), Kid->GetRelativeTransform()});
				Kid->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
			}
		}
	}
	AActor* Old = Body;
	Body = nullptr;
	Mask = nullptr;                   // part of the old body
	HeadParts.Reset();
	OwnGroom = nullptr;
	Old->Destroy();
	SpawnBody();
	OnRep_Arriving();
	if (FPArms)                       // the sleeves in first person are copies of the clothes
	{
		FPArms->DestroyComponent();
		FPArms = nullptr;
		if (FPSleeves)
		{
			FPSleeves->DestroyComponent();
			FPSleeves = nullptr;
		}
		BuildFirstPersonArms();
	}
	for (const FHung& H : Hung)
	{
		H.C->AttachToComponent(Visible, FAttachmentTransformRules::KeepRelativeTransform, H.Bone);
		H.C->SetRelativeTransform(H.At);
	}
	PlaceGear();
	OnRep_Aiming();
	OnRep_Haircut();
	OnRep_Masked();
	UE_LOG(LogTemp, Warning, TEXT("[lab] %s changed into %s, %d parts moved over"), *GetOwner()->GetName(), *BodyClass->GetName(), Hung.Num());
}

void ULabPlayerComponent::Arrive()
{
	const APawn* P = Owner();
	ULabSaves* Saves = GetOwnerRole() == ROLE_Authority && !WorldId.IsValid() && P && Cast<APlayerController>(P->GetController()) ? ULabSaves::Get(this) : nullptr;
	if (Saves)
	{
		const ULabSave* World = Saves->HostWorld();
		WorldId = World->World;
		WorldTitle = World->Title;
		bArriving = !bSaldoIn;
		OnRep_Arriving();
	}
}

void ULabPlayerComponent::OnRep_Arriving()
{
	if (Body)
	{
		Body->SetActorHiddenInGame(bArriving);
	}
	if (GetOwnerRole() == ROLE_Authority)
	{
		GetOwner()->SetActorHiddenInGame(bArriving);
	}
}

void ULabPlayerComponent::OnRep_Haircut() { ShowHair(Haircut, HairColour); }

void ULabPlayerComponent::ShowHair(int32 Cut, int32 Colour)
{
	if (!Body)
	{
		return;
	}
	UGroomComponent* G = nullptr;
	for (UGroomComponent* On : TInlineComponentArray<UGroomComponent*>(Body))
	{
		G = On->GetName() == TEXT("Hair") ? On : G;
	}
	if (Cut != 1 && BodyClass && BodyClass->GetName().Contains(TEXT("_Missie")))
	{
		Cut = 2;                      // long hair sticks through the helmet: millimetres under it
	}
	ShownCut = Cut;
	if (!G)
	{
		HideBody();
		return;
	}
	if (!OwnGroom)
	{
		OwnGroom = G->GroomAsset;
		OwnBinding = G->BindingAsset;
		OwnHair.Reset();
		for (int32 i = 0; i < G->GetNumMaterials(); ++i)
		{
			OwnHair.Add(G->GetMaterial(i));
		}
	}
	UGroomAsset* Groom = OwnGroom;
	UGroomBindingAsset* Binding = OwnBinding;
	if (Cut > 1 && ALabShop::Cuts().IsValidIndex(Cut))
	{
		FString Man = BodyClass ? BodyClass->GetName() : FString();      // BP_<name>_<outfit>_C
		Man.RemoveFromStart(TEXT("BP_"));
		const FString N = FString(ALabShop::Cuts()[Cut].Key) + TEXT("_") + Man.Left(Man.Find(TEXT("_")));
		// shortcut: loaded when first shown (a short hitch); stream it in if that bothers anyone
		if (UGroomBindingAsset* B = LoadObject<UGroomBindingAsset>(nullptr, *FString::Printf(TEXT("/Game/MetaHumans/Kapsels/%s.%s"), *N, *N)); B && B->GetGroom())
		{
			Binding = B;
			Groom = B->GetGroom();
		}
		else
		{
			UE_LOG(LogTemp, Warning, TEXT("[shop] no haircut %s"), *N);
		}
	}
	G->EmptyOverrideMaterials();
	if (G->GroomAsset != Groom || G->BindingAsset != Binding)
	{
		G->SetGroomAsset(Groom, Binding);
	}
	const bool bOwnCut = Groom == OwnGroom;
	for (int32 i = 0; bOwnCut && i < OwnHair.Num(); ++i)
	{
		G->SetMaterial(i, OwnHair[i]);
	}
	if ((Colour > 0 || !bOwnCut) && OwnHair.Num() && OwnHair[0])
	{
		// another cut comes in the colour of the person it was made for: give it his own, or the dye
		const TCHAR* Names[3] = {TEXT("hairMelanin"), TEXT("hairRedness"), TEXT("whiteAmount")};
		for (int32 i = 0; i < G->GetNumMaterials(); ++i)
		{
			UMaterialInstanceDynamic* M = G->CreateDynamicMaterialInstance(i);
			for (int32 k = 0; M && k < 3; ++k)
			{
				float V = 0.f;
				if (Colour > 0 && ALabShop::Colours().IsValidIndex(Colour))
				{
					M->SetScalarParameterValue(Names[k], float(ALabShop::Colours()[Colour].Tint[k]));
				}
				else if (OwnHair[0]->GetScalarParameterValue(FMaterialParameterInfo(Names[k]), V))
				{
					M->SetScalarParameterValue(Names[k], V);
				}
			}
		}
	}
	HideBody();
}

void ULabPlayerComponent::TryLook(int32 Cut, int32 Colour, int32 NewOutfit)
{
	if (const TSubclassOf<AActor> Clothes = ALabShop::OutfitClass(this, NewOutfit); Clothes && Clothes != BodyClass)
	{
		BodyClass = Clothes;
		OnRep_BodyClass();
	}
	ShowHair(Cut, Colour);
}

void ULabPlayerComponent::SetLook(int32 Cut, int32 Colour, int32 NewOutfit)
{
	// it may come from a player's own ini file
	Haircut = ALabShop::Cuts().IsValidIndex(Cut) ? (uint8)Cut : 0;
	HairColour = ALabShop::Colours().IsValidIndex(Colour) ? (uint8)Colour : 0;
	const bool bHelmetOff = bMirror && NewOutfit == Outfit;      // the host at the barber: his helmet comes back when the list closes
	if (const TSubclassOf<AActor> Clothes = ALabShop::OutfitClass(this, NewOutfit); Clothes && !bHelmetOff)
	{
		Outfit = (uint8)NewOutfit;
		BodyClass = Clothes;
		OnRep_BodyClass();
	}
	OnRep_Haircut();
}

void ULabPlayerComponent::ServerBuyLook_Implementation(uint8 Cut, uint8 Colour, uint8 NewOutfit) { ALabShop::SellLook(this, Cut, Colour, NewOutfit); }

void ULabPlayerComponent::ClientSaveLook_Implementation(uint8 Cut, uint8 Colour, uint8 NewOutfit)
{
	if (ULabSave* S = ULabSaves::Get(this)->GetCurrent())
	{
		S->Cut = Cut;
		S->Colour = Colour;
		S->Outfit = NewOutfit;
		ULabSaves::Get(this)->Write();
	}
}

static TAutoConsoleVariable<float> CVarMirrorLight(TEXT("lab.MirrorLight"), 700.f, TEXT("Light on yourself at the barber and in the clothes shop (lux)"));

void ULabPlayerComponent::Mirror(bool bOn)
{
	if (bOn == bMirror || !ShoulderCam || !Visible)
	{
		return;
	}
	bMirror = bOn;
	if (!MirrorLight)
	{
		// his face is against the light of the shop window: a soft lamp above the camera, as at the mirror
		MirrorLight = NewObject<UPointLightComponent>(ShoulderCam);
		MirrorLight->SetIntensityUnits(ELightUnits::Candelas);
		MirrorLight->SetAttenuationRadius(500.f);
		MirrorLight->SetSourceRadius(15.f);
		MirrorLight->SetCastShadows(false);
		MirrorLight->SetupAttachment(ShoulderCam->GetRootComponent());
		MirrorLight->SetRelativeLocation(FVector(0.f, 25.f, 30.f));
		MirrorLight->RegisterComponent();
	}
	MirrorLight->SetVisibility(bOn);
	if (bOn)
	{
		bMirrorFirst = bFirstPerson;
		bFirstPerson = false;         // his whole body in the picture
		ApplyView();
		// the way his chest points (the sample turns the skeleton inside the actor)
		const FVector Right = (Visible->GetSocketLocation(TEXT("upperarm_r")) - Visible->GetSocketLocation(TEXT("upperarm_l"))).GetSafeNormal2D();
		MirrorYaw = (Right ^ FVector::UpVector).Rotation().Yaw;
		if (APlayerController* PC = Cast<APlayerController>(Owner()->GetController()))
		{
			ShoulderCam->SetActorLocation(Owner()->GetPawnViewLocation());   // not from its last spot, see ApplyView
			PC->SetViewTarget(ShoulderCam);
		}
		return;
	}
	ShoulderCam->GetCameraComponent()->SetFieldOfView(FLabSettings::Get(TEXT("fov")) - 10.f);
	bFirstPerson = bMirrorFirst;
	ApplyView();
}

void ULabPlayerComponent::PlaceMirror(bool bFace, float Turn)
{
	if (!bMirror || !ShoulderCam || !Visible)
	{
		return;
	}
	const ACharacter* C = Owner();
	const FVector At = bFace ? Visible->GetSocketLocation(TEXT("head")) + FVector(0.f, 0.f, 6.f) : C->GetActorLocation();
	const float Dist = bFace ? 120.f : 330.f, Fov = bFace ? 40.f : 60.f;
	FCollisionQueryParams Q(TEXT("LabMirror"), false, C);
	Q.AddIgnoredActor(Body);
	Q.AddIgnoredActor(Carried);
	// a counter or the cashier may stand in front of him: the freest of five directions
	FVector Best = At;
	float BestFree = -1.f, BestYaw = MirrorYaw;
	for (const float Off : {0.f, 30.f, -30.f, 60.f, -60.f})
	{
		const FRotator Out(0.f, MirrorYaw + Turn + Off, 0.f);
		// he stands right of the middle, the list is on the left
		const FVector Want = At + Out.Vector() * Dist + FRotationMatrix(Out).GetUnitAxis(EAxis::Y) * Dist * FMath::Tan(FMath::DegreesToRadians(Fov * 0.5f)) * 0.38f;
		FHitResult H;
		const bool bHit = GetWorld()->SweepSingleByChannel(H, At, Want, FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(8.f), Q);
		const float Free = bHit ? H.Time : 1.f;
		if (Free > BestFree + 0.05f)
		{
			BestFree = Free;
			Best = bHit ? H.Location : Want;
			BestYaw = Out.Yaw;
		}
	}
	ShoulderCam->GetCameraComponent()->SetFieldOfView(Fov);
	MirrorLight->SetIntensity(CVarMirrorLight.GetValueOnGameThread() * FMath::Square(FVector::Dist(At, Best) / 100.f));      // as bright on him from any distance
	ShoulderCam->SetActorLocationAndRotation(Best, FRotator(0.f, BestYaw + 180.f, 0.f));
}

void ULabPlayerComponent::OnRep_Masked()
{
	FString Man = BodyClass ? BodyClass->GetName() : FString();      // BP_<name>_C
	if (!Body || !Visible || !Man.RemoveFromStart(TEXT("BP_")) || !Man.RemoveFromEnd(TEXT("_C")))
	{
		return;
	}
	if (!Mask && bMasked)
	{
		// fitted to this head in the reference pose (tools/props/heler_spullen.py), so it sits right when it undoes the
		// head's reference transform, like the police cap
		const FString N = TEXT("SM_Bivakmuts_") + Man.Left(Man.Find(TEXT("_"))) + TEXT("_Heist");      // one per head, whatever he wears
		UStaticMesh* SM = LoadObject<UStaticMesh>(nullptr, *(TEXT("/Game/Heist/Props/bivakmuts/") + N + TEXT(".") + N));
		const FReferenceSkeleton& Ref = Visible->GetSkeletalMeshAsset()->GetRefSkeleton();
		const int32 Bone = Ref.FindBoneIndex(TEXT("head"));
		if (!SM || Bone == INDEX_NONE)
		{
			UE_LOG(LogTemp, Warning, TEXT("[heist] no balaclava for %s"), *Man);
			return;
		}
		Mask = NewObject<UStaticMeshComponent>(Body);
		Mask->SetStaticMesh(SM);
		Mask->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mask->SetupAttachment(Visible, TEXT("head"));
		Mask->SetRelativeTransform(FAnimationRuntime::GetComponentSpaceTransformRefPose(Ref, Bone).Inverse());
		Mask->RegisterComponent();
		Mask->SetVisibility(!bFirstPerson);
		HeadParts.Add(Mask);
	}
	HideBody();
}

void ULabPlayerComponent::HideBody()
{
	const bool bArms = bFirstPerson && FPArms;
	for (UPrimitiveComponent* P : TInlineComponentArray<UPrimitiveComponent*>(Body))
	{
		// hidden-in-game, not visibility: the passer-by budget switches hair on and off by distance with visibility
		// (Rafi 30-11: the hair came back in first person)
		// under the balaclava: what would stick through the knit; brows and lashes show in the opening and stay
		const FString N = P->GetName();
		const bool bGone = P == Mask ? !bMasked : (ShownCut == 1 && N == TEXT("Hair")) || bMasked && (N == TEXT("Hair") || N == TEXT("Beard") || N == TEXT("Mustache"));
		P->SetCastHiddenShadow(!bGone);
		P->SetHiddenInGame(bArms || bGone);
	}
}

FString ULabPlayerComponent::GetInteractPrompt() const
{
	const ACharacter* C = Cast<ACharacter>(GetOwner());
	if (!C)
	{
		return FString();
	}
	// Rafi 2-12 (settings): the interact key as bound, the words in the chosen language
	auto E = [](const TCHAR* En, const TCHAR* Nl) { return FLabSettings::KeyText(FLabSettings::Key(TEXT("k_use"))) + TEXT(": ") + FLabSettings::L(En, Nl); };
	constexpr float Reach = 250.f;       // as ServerInteract
	const ULabCombatComponent* Mine = C->FindComponentByClass<ULabCombatComponent>();
	if (Mine && Mine->IsDown())
	{
		return FString();
	}
	if (const ALabCar* Car = Cast<ALabCar>(C->GetAttachParentActor()); Car && Car->HasRider(C))
	{
		return E(TEXT("get out"), TEXT("uitstappen"));
	}
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		const ULabCombatComponent* K = It->FindComponentByClass<ULabCombatComponent>();
		if (*It != C && It->IsPlayerControlled() && K && K->IsDown() && FVector::Dist(K->GetDownLocation(), C->GetActorLocation()) < Reach)
		{
			return E(TEXT("help up"), TEXT("helpen"));
		}
	}
	if (Mine && Mine->GetHauled())
	{
		return E(TEXT("let go"), TEXT("loslaten"));
	}
	if (BoardInView())
	{
		return E(BoardEn, BoardNl);
	}
	const auto F = [](const TCHAR* En, const TCHAR* Nl) { return TEXT("    ") + FLabSettings::KeyText(FLabSettings::Key(TEXT("k_carry"))) + TEXT(": ") + FLabSettings::L(En, Nl); };
	const ALabHeistState* HSa = ALabHeistState::Get(GetWorld());
	// heist: a guard right in front of you with his back turned, or out on the floor with his pass still on him
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		if (!It->Tags.Contains(FName("lab_guard")))
		{
			continue;
		}
		const ULabCombatComponent* GK = It->FindComponentByClass<ULabCombatComponent>();
		const ULabPlayerComponent* GL = It->FindComponentByClass<ULabPlayerComponent>();
		if (GK && GK->IsDown() && FVector::Dist(GK->GetDownLocation(), C->GetActorLocation()) < Reach && !GK->IsHauledBySomeone()
			&& !(GL && GL->CardLevel == 0 && RecorderFirst(GetWorld(), C->GetActorLocation(), CardLevel)))
		{
			return (GL && GL->CardLevel > 0 ? E(TEXT("take pass"), TEXT("pasje pakken")) : E(TEXT("drag"), TEXT("slepen"))) + F(TEXT("carry"), TEXT("optillen"));
		}
		const FVector To = It->GetActorLocation() - C->GetActorLocation();
		// (not once the alarm is on: then he is fighting you, not walking his round)
		if (GK && !GK->IsDown() && !(HSa && HSa->IsAlarm()) && To.Size2D() < 160.f && FVector::DotProduct(C->GetBaseAimRotation().Vector().GetSafeNormal2D(), To.GetSafeNormal2D()) > 0.35f
			&& FVector::DotProduct(It->GetActorForwardVector().GetSafeNormal2D(), To.GetSafeNormal2D()) > 0.35f)
		{
			return E(TEXT("take down"), TEXT("uitschakelen"));
		}
	}
	if (ActionProgress >= 0.f)
	{
		return FString();       // busy: the progress bar shows instead
	}
	if (const ALabHeistState* HS = ALabHeistState::Get(GetWorld()); HS && !(HS->bCamerasOff && HS->bAlarmOff))
	{
		for (TActorIterator<ALabCameraRecorder> It(GetWorld()); It; ++It)
		{
			if (FVector::Dist(It->GetActorLocation(), C->GetActorLocation()) < It->Reach)
			{
				if (!HS->bCamerasOff)
				{
					return E(TEXT("switch cameras off"), TEXT("camera's uitzetten"));
				}
				return CardLevel >= 2 ? E(TEXT("switch alarm off"), TEXT("alarm uitschakelen"))
				                      : FLabSettings::L(TEXT("Alarm panel: keycard level 2 needed"), TEXT("Alarmpaneel: pasje niveau 2 nodig"));
			}
		}
	}
	for (TActorIterator<ALabCar> It(GetWorld()); It; ++It)
	{
		if (!It->GetDriver() && !It->IsFlooded() && It->GetComponentsBoundingBox().ComputeSquaredDistanceToPoint(C->GetActorLocation()) < FMath::Square(120.f))
		{
			const ALabHeistState* H = ALabHeistState::Get(GetWorld());
			if (H && H->CanMark(*It))
			{
				return E(TEXT("mark as getaway car"), TEXT("markeer als vluchtauto"));
			}
			return E(TEXT("get in"), TEXT("instappen"));
		}
		if (It->HasSeat() && It->GetComponentsBoundingBox().ComputeSquaredDistanceToPoint(C->GetActorLocation()) < FMath::Square(120.f))
		{
			return E(TEXT("ride along"), TEXT("meerijden"));
		}
	}
	if (ALabCar::SceneryNear(GetWorld(), C->GetActorLocation(), 120.f, C->GetActorForwardVector()))
	{
		return E(TEXT("get in"), TEXT("instappen"));
	}
	for (TActorIterator<ALabLoot> It(GetWorld()); It; ++It)
	{
		if (!It->IsTaken() && FVector::Dist(It->GetActorLocation(), C->GetActorLocation()) < It->Reach)
		{
			return IsBagFull() ? FLabSettings::L(TEXT("The bag is full"), TEXT("De tas is vol")) : Carried ? E(*FString::Printf(TEXT("take %s"), *It->NameEn), *FString::Printf(TEXT("%s pakken"), *It->NameNl))
			               : FLabSettings::L(TEXT("You need a bag for this"), TEXT("Hier heb je een tas voor nodig"));
		}
	}
	for (TActorIterator<AMuseumDoor> It(GetWorld()); It; ++It)
	{
		const AMuseumDoor* D = *It;
		if (FVector::Dist(C->GetActorLocation(), D->UsePoint->GetComponentLocation()) > D->Reach)
		{
			continue;
		}
		if (!D->IsOpen() && D->NeedsLockpick())
		{
			return E(TEXT("pick the lock"), TEXT("slot openbreken"));
		}
		if (D->NeedsCutter())
		{
			return Owns(WareCutter) ? E(TEXT("cut the chain"), TEXT("ketting doorknippen"))
			                        : FLabSettings::L(TEXT("You need bolt cutters"), TEXT("Je hebt een betonschaar nodig"));
		}
		if (D->IsA<AMuseumGate>())
		{
			return D->IsOpen() ? E(TEXT("close gate"), TEXT("poort dichtdoen")) : E(TEXT("open gate"), TEXT("poort openen"));
		}
		if (D->IsOpen())
		{
			return D->Kind == EMuseumDoorKind::Roller ? E(TEXT("close shutter"), TEXT("rolluik dicht")) : E(TEXT("close door"), TEXT("deur dichtdoen"));
		}
		if (D->GetCardLevel() > CardLevel)
		{
			return FLabSettings::L(TEXT("Keycard needed (level %d)"), TEXT("Pasje nodig (niveau %d)")).Replace(TEXT("%d"), *FString::FromInt(D->GetCardLevel()));
		}
		if (D->NeedsCode())
		{
			return CardLevel > 0 ? E(TEXT("scan card"), TEXT("pas scannen")) : E(TEXT("enter code"), TEXT("code intypen"));
		}
		if (D->GetCardLevel() > 0)
		{
			return E(TEXT("scan card"), TEXT("pas scannen"));
		}
		return D->Kind == EMuseumDoorKind::Roller ? E(TEXT("open shutter"), TEXT("rolluik open")) : E(TEXT("open door"), TEXT("deur openen"));
	}
	if (Carried && GetBagValue() > 0)
	{
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		{
			if (It->Tags.Contains(FName("lab_heler")) && FVector::Dist(It->GetActorLocation(), C->GetActorLocation()) < Reach
				&& NoWallTo(*It, It->GetComponentsBoundingBox().GetCenter(), 60.f))
			{
				const ALabHeistState* HS = ALabHeistState::Get(GetWorld());
				return HS && HS->IsAlarm() ? FLabSettings::L(NoSaleEn, NoSaleNl) : E(TEXT("sell the loot"), TEXT("buit verkopen"));
			}
		}
	}
	if (const FString S = ALabShop::Prompt(this); !S.IsEmpty())
	{
		return S;
	}
	if (BookInView())
	{
		return E(BookEn, BookNl);
	}
	if (BedInView())
	{
		return E(BedEn, BedNl);
	}
	if (const int32 W = WareInView(); W != INDEX_NONE)
	{
		const FLabWare& Ware = LabWares[W];
		if (Owns(W))
		{
			return E(TEXT("take your big bag"), TEXT("je grote tas pakken"));
		}
		return Saldo >= Ware.Price ? E(*FString::Printf(TEXT("buy %s (%s)"), Ware.En, *Euros(Ware.Price)), *FString::Printf(TEXT("%s kopen (%s)"), Ware.Nl, *Euros(Ware.Price)))
			: FString::Printf(TEXT("%s: %s (%s %s)"), *FLabSettings::L(Ware.En, Ware.Nl), *Euros(Ware.Price), *FLabSettings::L(TEXT("you have"), TEXT("je hebt")), *Euros(Saldo));
	}
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (It->IsHidden() || FVector::Dist(It->GetActorLocation(), C->GetActorLocation()) > Reach)
		{
			continue;
		}
		if (It->Tags.Contains(FName("lab_note")))
		{
			return E(TEXT("read note"), TEXT("briefje lezen"));
		}
		if (It->Tags.Contains(FName("lab_card")))
		{
			return E(TEXT("pick up card"), TEXT("pasje oppakken"));
		}
		if (!Carried && It->Tags.Contains(FName("lab_pickup")) && !It->GetAttachParentActor())
		{
			return E(TEXT("pick up bag"), TEXT("tas oppakken"));
		}
	}
	// only the first seconds (Rafi 16-12: it stayed on screen for as long as you carried the bag), and while you hold the key
	return Carried && (HoldSince >= 0.f || GetWorld()->GetTimeSeconds() - CarriedAt < 4.f) ? PutDownPrompt() : FString();
}

void ULabPlayerComponent::ServerEnterCode_Implementation(AMuseumDoor* Door, const FString& Typed)
{
	const ACharacter* C = Owner();
	// only at the door's keypad: no codes from across the street
	const bool bOk = Door && C && FVector::Dist(C->GetActorLocation(), Door->UsePoint->GetComponentLocation()) <= Door->Reach + 100.f
		&& Door->EnterCode(Typed);
	ClientCodeResult(bOk);
}

void ULabPlayerComponent::ClientOpenKeypad_Implementation(AMuseumDoor* Door)
{
	const APlayerController* PC = Owner() ? Cast<APlayerController>(Owner()->GetController()) : nullptr;
	if (ALabHUD* H = PC ? Cast<ALabHUD>(PC->GetHUD()) : nullptr)
	{
		H->OpenKeypad(Door);
	}
}

void ULabPlayerComponent::ClientCodeResult_Implementation(bool bOk)
{
	const APlayerController* PC = Owner() ? Cast<APlayerController>(Owner()->GetController()) : nullptr;
	if (ALabHUD* H = PC ? Cast<ALabHUD>(PC->GetHUD()) : nullptr)
	{
		H->KeypadResult(bOk);
		if (bOk)
		{
			H->ShowNotice(FLabSettings::L(TEXT("Code correct - the door opens"), TEXT("Code goed - de deur gaat open")));
		}
	}
}

void ULabPlayerComponent::ClientNotice_Implementation(const FString& Text)
{
	const APlayerController* PC = Owner() ? Cast<APlayerController>(Owner()->GetController()) : nullptr;
	if (ALabHUD* H = PC ? Cast<ALabHUD>(PC->GetHUD()) : nullptr)
	{
		const FString T = FLabSettings::Local(Text);
		H->ShowNotice(T, T.Len() * 0.12f);      // time to read it: what the fence pays was gone after 4 s
	}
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
	// 21-12 co-op: riding along, E gets you out (the driver's E is the car's own key)
	if (ALabCar* Car = Cast<ALabCar>(C->GetAttachParentActor()); Car && Car->HasRider(C))
	{
		Car->Exit(C);
		return;
	}
	// Rafi 13-12: dragging a body: E lets go of it
	if (Mine && Mine->GetHauled())
	{
		Mine->StopHaul();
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
	// heist: take a guard down from behind, or take the pass off one who is out (Rafi: pass opens pin doors too)
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		if (!It->Tags.Contains(FName("lab_guard")))
		{
			continue;
		}
		ULabCombatComponent* GK = It->FindComponentByClass<ULabCombatComponent>();
		ULabPlayerComponent* GL = It->FindComponentByClass<ULabPlayerComponent>();
		if (GK && GK->IsDown() && GL && GL->CardLevel > 0 && FVector::Dist(GK->GetDownLocation(), C->GetActorLocation()) < Reach)
		{
			CardLevel = FMath::Max(CardLevel, GL->CardLevel);
			ClientNotice(FString::Printf(TEXT("%s (%d)"), *FLabSettings::Both(TEXT("Guard's pass taken, level"), TEXT("Pasje van de bewaker gepakt, niveau")), GL->CardLevel));
			GL->CardLevel = 0;
			return;
		}
		// pass gone: E drags him off by the collar (F carries him, ULabCombatComponent::ServerCarry)
		if (GK && GK->IsDown() && Mine && !GK->IsHauledBySomeone() && FVector::Dist(GK->GetDownLocation(), C->GetActorLocation()) < Reach
			&& !RecorderFirst(GetWorld(), C->GetActorLocation(), CardLevel))
		{
			Mine->StartHaul(*It, false);
			return;
		}
		ALabGuardController* G = Cast<ALabGuardController>(It->GetController());
		if (G && G->CanTakeDown(C))
		{
			G->TakeDown(C);
			return;
		}
	}
	if (ActionLoot.IsValid() || ActionDoor.IsValid())
	{
		return;     // busy taking something / picking a lock
	}
	// step 2: the recorder in the security room: the cameras go blind; step 3: then the alarm panel (pass level 2)
	if (ALabHeistState* HS = ALabHeistState::Get(GetWorld()); HS && !(HS->bCamerasOff && HS->bAlarmOff))
	{
		for (TActorIterator<ALabCameraRecorder> It(GetWorld()); It; ++It)
		{
			if (FVector::Dist(It->GetActorLocation(), C->GetActorLocation()) >= It->Reach)
			{
				continue;
			}
			if (!HS->bCamerasOff)
			{
				HS->bCamerasOff = true;
				ClientNotice(FLabSettings::Both(TEXT("Cameras switched off - the monitors go black"), TEXT("Camera's uit - de monitoren gaan op zwart")));
				UE_LOG(LogTemp, Warning, TEXT("[heist] %s switched the cameras off"), *C->GetName());
			}
			else if (CardLevel >= 2)
			{
				HS->bAlarmOff = true;
				ClientNotice(FLabSettings::Both(TEXT("Alarm switched off - the case sensors are dead"), TEXT("Alarm uit - de sensoren van de vitrines zijn dood")));
				UE_LOG(LogTemp, Warning, TEXT("[heist] %s switched the alarm off"), *C->GetName());
			}
			else
			{
				ClientNotice(FLabSettings::Both(TEXT("Alarm panel: keycard level 2 needed"), TEXT("Alarmpaneel: pasje niveau 2 nodig")));
			}
			return;
		}
	}
	// Rafi 15-12: every car can be taken: right next to one, E gets in behind the wheel
	for (TActorIterator<ALabCar> It(GetWorld()); It; ++It)
	{
		if ((It->GetDriver() && !It->HasSeat()) || It->GetComponentsBoundingBox().ComputeSquaredDistanceToPoint(C->GetActorLocation()) >= FMath::Square(120.f))
		{
			continue;
		}
		// one you drove to the base: the first E makes it the getaway car, the next one gets in
		if (ALabHeistState* H = ALabHeistState::Get(GetWorld()); H && H->CanMark(*It))
		{
			H->MarkGetaway(*It);
			ClientNotice(FLabSettings::Both(TEXT("This is the getaway car - it is on the plan board"), TEXT("Dit is de vluchtauto - hij staat op het planbord")));
			return;
		}
		if (It->Enter(C))
		{
			return;
		}
	}
	// a parked car or one of the traffic: scenery until someone wants it
	if (AActor* Scenery = ALabCar::SceneryNear(GetWorld(), C->GetActorLocation(), 120.f, C->GetActorForwardVector()))
	{
		ALabCar* Car = ALabCar::Take(Scenery);
		if (Car && Car->Enter(C))
		{
			return;
		}
	}
	// step 3: loot within reach: hold still while you work on it, with a bag on your back
	for (TActorIterator<ALabLoot> It(GetWorld()); It; ++It)
	{
		if (It->IsTaken() || FVector::Dist(It->GetActorLocation(), C->GetActorLocation()) >= It->Reach)
		{
			continue;
		}
		if (!Carried)
		{
			ClientNotice(FLabSettings::Both(TEXT("You need a bag for this"), TEXT("Hier heb je een tas voor nodig")));
			return;
		}
		if (IsBagFull())
		{
			ClientNotice(FLabSettings::Both(TEXT("The bag is full"), TEXT("De tas is vol")));
			return;
		}
		ActionLoot = *It;
		ActionStart = GetWorld()->GetTimeSeconds();
		ActionProgress = 0.f;
		ALabHeistState* HS = ALabHeistState::Get(GetWorld());
		if (HS && It->bAlarmed && HS->bMuseumClosed && !HS->bAlarmOff)
		{
			HS->RaiseAlarm(FLabSettings::Both(TEXT("A case sensor went off"), TEXT("Het alarm van een vitrine gaat af")));
		}
		return;
	}
	// museum doors (stad thread): a button, keypad or card reader within reach is used before anything is picked up.
	// Rafi 1-12: a keypad door opens the keypad on screen; a card door wants a card of its level
	for (TActorIterator<AMuseumDoor> It(GetWorld()); It; ++It)
	{
		AMuseumDoor* D = *It;
		if (FVector::Dist(C->GetActorLocation(), D->UsePoint->GetComponentLocation()) > D->Reach)
		{
			continue;
		}
		if (D->NeedsCutter() && !Owns(WareCutter))
		{
			ClientNotice(FLabSettings::Both(TEXT("You need bolt cutters"), TEXT("Je hebt een betonschaar nodig")));
			return;
		}
		if (!D->IsOpen() && (D->NeedsLockpick() || D->NeedsCutter()))
		{
			// Rafi 13-12: after closing time the public doors only open with a lockpick set (kneel at the lock, hold still)
			if (!ActionDoor.IsValid())
			{
				ActionDoor = D;
				ActionStart = GetWorld()->GetTimeSeconds();
				ActionProgress = 0.f;
				if (ULabCombatComponent* K = C->FindComponentByClass<ULabCombatComponent>())
				{
					K->MulticastSound((uint8)(D->NeedsCutter() ? ELabMeleeSound::ChainGrip : ELabMeleeSound::Lockpick), D->UsePoint->GetComponentLocation());
				}
			}
			return;
		}
		if (!D->IsOpen() && D->GetCardLevel() > CardLevel)
		{
			ClientNotice(FLabSettings::Both(TEXT("Keycard needed (level %d)"), TEXT("Pasje nodig (niveau %d)")).Replace(TEXT("%d"), *FString::FromInt(D->GetCardLevel())));
			return;
		}
		if (!D->IsOpen() && D->NeedsCode())
		{
			// Rafi 1-12: a guard's card opens the keypad doors too (swiped over the reader); otherwise type the code
			if (CardLevel > 0 && D->EnterCode(D->Code))
			{
				ClientNotice(FLabSettings::Both(TEXT("Card scanned - the door opens"), TEXT("Pas gescand - de deur gaat open")));
				return;
			}
			ClientOpenKeypad(D);
			return;
		}
		if (D->TryUse(C))
		{
			return;
		}
	}
	// a note with the staff code (tag lab_note): the code of the keypad door nearest its first place (lab_note_0), wherever it lies
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (!It->Tags.Contains(FName("lab_note")) || It->IsHidden() || FVector::Dist(It->GetActorLocation(), C->GetActorLocation()) > Reach)
		{
			continue;
		}
		TArray<AActor*> First;
		UGameplayStatics::GetAllActorsWithTag(this, TEXT("lab_note_0"), First);
		const FVector From = First.Num() ? First[0]->GetActorLocation() : It->GetActorLocation();
		const AMuseumDoor* Near = nullptr;
		for (TActorIterator<AMuseumDoor> D(GetWorld()); D; ++D)
		{
			// on this floor only: a keypad door upstairs lay nearer than the staff door (20-12)
			if (D->NeedsCode() && FMath::Abs(D->GetActorLocation().Z - From.Z) < 350.f && (!Near || FVector::Dist(D->GetActorLocation(), From) < FVector::Dist(Near->GetActorLocation(), From)))
			{
				Near = *D;
			}
		}
		ClientNotice(Near ? FLabSettings::Both(TEXT("The note says: "), TEXT("Op het briefje staat: ")) + Near->Code : FLabSettings::Both(TEXT("An empty note"), TEXT("Een leeg briefje")));
		if (ALabHeistState* HS = ALabHeistState::Get(GetWorld()))
		{
			HS->AddNote(*It);      // the notice above stays: it has the code
		}
		return;
	}
	// an access card lying somewhere (tag lab_card, its level in a tag lab_card_level_N, else 1): taken at once
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (!It->Tags.Contains(FName("lab_card")) || It->IsHidden() || FVector::Dist(It->GetActorLocation(), C->GetActorLocation()) > Reach)
		{
			continue;
		}
		int32 Level = 1;
		for (const FName& T : It->Tags)
		{
			const FString S = T.ToString();
			if (S.StartsWith(TEXT("lab_card_level_")))
			{
				Level = FCString::Atoi(*S.RightChop(15));
			}
		}
		CardLevel = FMath::Max(CardLevel, Level);
		It->bAlwaysRelevant = true;   // else a hidden actor without collision is never sent
		It->SetReplicates(true);      // a placed mesh does not: the other players kept seeing the card (20-12)
		It->SetActorHiddenInGame(true);
		It->SetActorEnableCollision(false);
		ClientNotice(FString::Printf(TEXT("%s (%d)"), *FLabSettings::Both(TEXT("Keycard picked up, level"), TEXT("Pasje opgepakt, niveau")), Level));
		UE_LOG(LogTemp, Warning, TEXT("[lab] %s took access card %s (level %d)"), *C->GetName(), *It->GetName(), Level);
		return;
	}
	// step 4 payout: the bag on the fence's table in the base (tag lab_heler): he pays FenceShare of what is in it
	if (Carried)
	{
		ALabHeistState* HS = ALabHeistState::Get(GetWorld());
		int32* V = HS ? HS->BagValue.Find(TObjectKey<AActor>(Carried)) : nullptr;
		for (TActorIterator<AActor> It(GetWorld()); It && V && *V > 0; ++It)
		{
			if (It->Tags.Contains(FName("lab_heler")) && FVector::Dist(It->GetActorLocation(), C->GetActorLocation()) < Reach
				&& NoWallTo(*It, It->GetComponentsBoundingBox().GetCenter(), 60.f))
			{
				if (HS->IsAlarm())      // Rafi 20-12: lose the police first (the alarm ends when they give up)
				{
					ClientNotice(FLabSettings::Both(NoSaleEn, NoSaleNl));
					return;
				}
				// everyone who was in on it gets the same part, wherever he is now (Rafi 20-12)
				TArray<ULabPlayerComponent*> Sharers = {this};
				for (const APlayerState* PS : GetWorld()->GetGameState()->PlayerArray)
				{
					ULabPlayerComponent* L = PS->GetPawn() ? PS->GetPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr;
					if (L && HS->Crew.Contains(PS->GetPlayerName()))
					{
						Sharers.AddUnique(L);
					}
				}
				const int32 Paid = FMath::RoundToInt(*V * HS->FenceShare), Part = Paid / Sharers.Num();
				for (ULabPlayerComponent* L : Sharers)
				{
					L->Earn(Part);
					L->ClientNotice(Sharers.Num() > 1
						? FString::Printf(TEXT("%s: %s %s.  %s %s"), *FLabSettings::Both(TEXT("Loot shared"), TEXT("Buit verdeeld")), *Euros(Part),
							*FLabSettings::Both(TEXT("each"), TEXT("per persoon")), *FLabSettings::Both(TEXT("Balance"), TEXT("Saldo")), *Euros(L->Saldo))
						: FString::Printf(TEXT("%s %s (%d%% %s %s).  %s %s"), *FLabSettings::Both(TEXT("The fence pays"), TEXT("De heler betaalt")), *Euros(Paid),
							FMath::RoundToInt(HS->FenceShare * 100.f), *FLabSettings::Both(TEXT("of"), TEXT("van")), *Euros(*V), *FLabSettings::Both(TEXT("Balance"), TEXT("Saldo")), *Euros(Saldo)));
				}
				UE_LOG(LogTemp, Warning, TEXT("[heist] %s sold loot worth EUR %d for EUR %d: %d players, EUR %d each"), *C->GetName(), *V, Paid, Sharers.Num(), Part);
				*V = 0;               // the bag stays with you, empty
				HS->BagPieces.Remove(TObjectKey<AActor>(Carried));
				if (HS->BagPieces.IsEmpty())
				{
					HS->Crew.Reset();      // all sold: the next heist has its own crew
				}
				return;
			}
		}
	}
	if (ALabShop::Use(this))
	{
		return;
	}
	if (const int32 W = WareInView(); W != INDEX_NONE)
	{
		Buy(W);
		return;
	}
	if (Carried)
	{
		return;      // putting it down is holding the key (ServerPutDown)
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
		Carried = Best;
		Best->AttachToComponent(M, FAttachmentTransformRules::KeepWorldTransform, TEXT("spine_03"));
		Best->SetActorRelativeTransform(BagOnBack(M));
		ShowBag(Best);
		SlingRifle();
	}
	UE_LOG(LogTemp, Warning, TEXT("[lab] interact: carrying %s"), Carried ? *Carried->GetName() : TEXT("nothing"));
}

void ULabPlayerComponent::ToggleView()
{
	if (Owner() && Cast<ALabCar>(Owner()->GetAttachParentActor()))
	{
		return;      // Rafi 26-12: V in the car gave his own eyes back, under the roof: the car has its own camera
	}
	bFirstPerson = !bFirstPerson;
	ApplyView();
	UpdateStrafe();
	ACharacter* C = Owner();
	// (Rafi 30-11 evening: after turning in first person, third person turned the view back a quarter: the view now
	// stays where you looked; the body follows with the sample's own turn)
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
	// (not on the first-person arms: there the gun tips over for a reload and both hands stay on it; Rafi 30-11)
}

void ULabPlayerComponent::NoteShot()
{
	// Rafi 30-11: firing from the hip the gun stayed in its rest pose
	ShotUntil = GetWorld()->GetTimeSeconds() + 0.8;
	if (ULabBodyAnimInstance* A = Visible ? Cast<ULabBodyAnimInstance>(Visible->GetAnimInstance()) : nullptr)
	{
		A->SetAiming(true);              // third person: the body brings it up (the tick lets it down again)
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

void ULabPlayerComponent::ShowBag(AActor* Bag)
{
	if (!Bag)
	{
		return;
	}
	// on his back the bag must not block anything: the sample's foot and body traces hit it, and he stood bent over and
	// beside his own capsule for as long as he carried it (Rafi 19-12)
	Bag->SetActorEnableCollision(Bag != Carried);
	const ACharacter* C = Owner();
	const bool bHide = Bag == Carried && ((bFirstPerson && FPArms) || bCamInBag) && C && C->IsLocallyControlled();
	if (Straps)
	{
		Straps->SetHiddenInGame(!Carried || bHide);
		Straps->SetCastHiddenShadow(Carried != nullptr);
	}
	for (UPrimitiveComponent* P : TInlineComponentArray<UPrimitiveComponent*>(Bag))
	{
		P->SetCastHiddenShadow(true);
		P->SetHiddenInGame(bHide);
	}
}

void ULabPlayerComponent::OnRep_Carried(AActor* Before)
{
	ShowBag(Before);
	ShowBag(Carried);
	SlingRifle();
}

void ULabPlayerComponent::ApplyView()
{
	ShowBag(Carried);
	for (FLabGear& G : Gear)
	{
		G.Mesh->SetVisibility(true);
	}
	if (FirstCam)
	{
		FirstCam->GetCameraComponent()->SetFieldOfView(FLabSettings::Get(TEXT("fov")));
	}
	ACharacter* C = Owner();
	// third person is the sample's own camera rig (never switched off); first person views through FirstCam
	if (APlayerController* PC = Cast<APlayerController>(C->GetController()))
	{
		if (bFirstPerson && FirstCam)
		{
			// it still stands where he last looked through it: one frame from there and the street around him unloads
			FirstCam->SetActorLocationAndRotation(C->GetPawnViewLocation(), PC->GetControlRotation());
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
	// first person: the whole body hidden from the own camera (it casts its shadow still), the camera's own arms shown
	const bool bArms = bFirstPerson && FPArms;
	if (Body)
	{
		HideBody();
	}
	for (UPrimitiveComponent* P : HeadParts)
	{
		P->SetVisibility(!bFirstPerson);
	}
	for (int32 i = 0; i < Gear.Num(); ++i)
	{
		if (i != InHand)
		{
			Gear[i].Mesh->SetVisibility(!bArms, true);       // holstered gear is on the hidden body; its sight and suppressor too
		}
	}
	if (Belt)
	{
		Belt->SetVisibility(!bArms);
	}
	if (FPArms)
	{
		FPArms->SetVisibility(bArms);
		if (FPSleeves)
		{
			FPSleeves->SetVisibility(bArms);
		}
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
	MapAction = NewAction(TEXT("IA_LabMap"));
	MaskAction = NewAction(TEXT("IA_LabMask"));
	EatAction = NewAction(TEXT("IA_LabEat"));
	CarsAction = NewAction(TEXT("IA_LabCars"));
	for (int32 i = 0; i < Gear.Num() && i < 3; ++i)
	{
		UInputAction* A = NewAction(*FString::Printf(TEXT("IA_LabGear%d"), i + 1));
		GearActions.Add(A);
		In->BindAction(A, ETriggerEvent::Started, this, &ULabPlayerComponent::ToggleGear, i);
	}
	In->BindAction(ViewAction, ETriggerEvent::Started, this, &ULabPlayerComponent::ToggleView);
	In->BindAction(HolsterAction, ETriggerEvent::Started, this, &ULabPlayerComponent::Holster);
	In->BindAction(InteractAction, ETriggerEvent::Started, this, &ULabPlayerComponent::Interact);
	In->BindAction(PauseAction, ETriggerEvent::Started, this, &ULabPlayerComponent::Pause);
	In->BindAction(MapAction, ETriggerEvent::Started, this, &ULabPlayerComponent::ToggleMap);
	In->BindAction(MaskAction, ETriggerEvent::Started, this, &ULabPlayerComponent::ToggleMask);
	In->BindAction(EatAction, ETriggerEvent::Started, this, &ULabPlayerComponent::Eat);
	In->BindAction(CarsAction, ETriggerEvent::Started, this, &ULabPlayerComponent::ToggleCars);
	if (UEnhancedInputLocalPlayerSubsystem* S = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
	{
		S->AddMappingContext(Context, 1);    // above the sample's IMC_Sandbox
	}
	MapKeys();
	FLabSettings::OnChanged.AddWeakLambda(this, [this]() { MapKeys(); });
}

void ULabPlayerComponent::MapKeys()
{
	// Rafi 2-12: the keys of the settings menu (rebindable there); Esc stays the pause menu
	Context->UnmapAll();
	Context->MapKey(MapAction, FLabSettings::Key(TEXT("k_map")));
	Context->MapKey(MaskAction, FLabSettings::Key(TEXT("k_mask")));
	Context->MapKey(EatAction, FLabSettings::Key(TEXT("k_eat")));
	Context->MapKey(CarsAction, FLabSettings::Key(TEXT("k_cars")));
	Context->MapKey(InteractAction, FLabSettings::Key(TEXT("k_use")));
	Context->MapKey(PauseAction, EKeys::Escape);
	Context->MapKey(ViewAction, FLabSettings::Key(TEXT("k_view")));
	Context->MapKey(HolsterAction, FLabSettings::Key(TEXT("k_hol")));
	static const TCHAR* GearKeys[] = {TEXT("k_gear1"), TEXT("k_gear2"), TEXT("k_gear3")};
	for (int32 i = 0; i < GearActions.Num(); ++i)
	{
		Context->MapKey(GearActions[i], FLabSettings::Key(GearKeys[i]));
	}
	const APlayerController* PC = Owner() ? Cast<APlayerController>(Owner()->GetController()) : nullptr;
	if (UEnhancedInputLocalPlayerSubsystem* S = PC ? ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()) : nullptr)
	{
		S->RequestRebuildControlMappings();
	}
}

void ULabPlayerComponent::ToggleMap()
{
	APlayerController* PC = Owner() ? Cast<APlayerController>(Owner()->GetController()) : nullptr;
	if (ALabHUD* H = PC ? Cast<ALabHUD>(PC->GetHUD()) : nullptr)
	{
		H->ToggleMap();
	}
}

void ULabPlayerComponent::ToggleCars()
{
	APlayerController* PC = Owner() ? Cast<APlayerController>(Owner()->GetController()) : nullptr;
	if (ALabHUD* H = PC ? Cast<ALabHUD>(PC->GetHUD()) : nullptr)
	{
		H->ToggleCars();
	}
}

void ULabPlayerComponent::ServerCar_Implementation(FName Model, AActor* InPlaceOf)
{
	const ACharacter* C = Owner();
	const ULabCombatComponent* K = C ? C->FindComponentByClass<ULabCombatComponent>() : nullptr;
	const FLabCarSpec* S = ALabCar::Spec(Model.ToString());
	if (!C || !S || (K && K->IsDown()) || Cast<ALabCar>(C->GetAttachParentActor()))
	{
		return;
	}
	// only what he can really face from where the server has him
	const bool bSwap = InPlaceOf && InPlaceOf == ALabCar::InFront(C);
	const ALabCar* Car = InPlaceOf ? (bSwap ? ALabCar::Swap(InPlaceOf, S->Name) : nullptr) : ALabCar::PutAhead(C, S->Name);
	ClientNotice(Car ? FLabSettings::Both(S->En, S->Nl)
		: InPlaceOf ? FLabSettings::Both(TEXT("That car cannot be swapped now"), TEXT("Die auto kan nu niet gewisseld worden"))
		: FLabSettings::Both(TEXT("No room for this car here: turn to an open spot"), TEXT("Hier is geen plek voor deze auto: draai naar een open stuk")));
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
	if (FParse::Param(FCommandLine::Get(), TEXT("LabFirst")) || FLabSettings::GetInt(TEXT("view")) == 0) ToggleView();    // settings: start view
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
	// -LabTurn=150: test shots from the side/front in third person: the camera turned round the body after 60 s
	float Turn = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabTurn="), Turn))
	{
		TWeakObjectPtr<ULabPlayerComponent> Self(this);
		float TurnPitch = 0.f;    // -LabTurnPitch=-80: and look that far down (the pitch limits clamp it)
		FParse::Value(FCommandLine::Get(), TEXT("LabTurnPitch="), TurnPitch);
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self, Turn, TurnPitch](float)
		{
			if (Self.IsValid() && Self->Owner())
			{
				if (AController* K = Self->Owner()->GetController())
				{
					K->SetControlRotation(K->GetControlRotation() + FRotator(TurnPitch, Turn, 0.f));   // the camera goes round, the body stays
				}
			}
			return false;
		}), 60.f);
	}
	int32 TestCard = 0;     // -LabCard=1: start with an access card of that level (tests)
	if (FParse::Value(FCommandLine::Get(), TEXT("LabCard="), TestCard) && Owner() && Owner()->HasAuthority())
	{
		CardLevel = TestCard;
	}
	FString To;      // -LabTeleport=x,y,z (cm) after 20 s: like walking there, falling included (BugItGo leaves you flying)
	if (FParse::Value(FCommandLine::Get(), TEXT("LabTeleport="), To))
	{
		TArray<FString> Parts;
		To.ParseIntoArray(Parts, TEXT("_"));       // FParse::Value stops at a comma: -LabTeleport=0_-80000_100
		if (Parts.Num() == 3 || Parts.Num() == 4)
		{
			const FVector At(FCString::Atof(*Parts[0]), FCString::Atof(*Parts[1]), FCString::Atof(*Parts[2]));
			const float Yaw = Parts.Num() == 4 ? FCString::Atof(*Parts[3]) : 1000.f;     // optional 4th: look that way (test shots)
			TWeakObjectPtr<ULabPlayerComponent> Self(this);
			FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self, At, Yaw](float)
			{
				if (Self.IsValid() && Self->Owner())
				{
					Self->Owner()->SetActorLocation(At, false, nullptr, ETeleportType::TeleportPhysics);
					if (Yaw < 999.f && Self->Owner()->GetController())
					{
						Self->Owner()->GetController()->SetControlRotation(FRotator(0.f, Yaw, 0.f));
					}
					Self->Owner()->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
				}
				return false;
			}), 20.f);
		}
	}
	if (FParse::Param(FCommandLine::Get(), TEXT("LabDebugScale")))
	{
		TWeakObjectPtr<ULabPlayerComponent> Self(this);
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self](float)
		{
			if (Self.IsValid() && Self->Visible && Self->Owner())
			{
				const ACharacter* Ch = Self->Owner();
				const float Feet = Ch->GetActorLocation().Z - Ch->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
				UE_LOG(LogTemp, Warning, TEXT("[scale] standing: head top ~%.0f cm, eyes %.0f cm, pelvis %.0f cm above the floor; driver head %.0f cm"),
					Self->Visible->GetSocketLocation(TEXT("head")).Z - Feet + 12.f, Self->Visible->GetSocketLocation(TEXT("FACIAL_L_Eye")).Z - Feet,
					Self->Visible->GetSocketLocation(TEXT("pelvis")).Z - Feet, Ch->GetMesh()->GetSocketLocation(TEXT("head")).Z - Feet + 12.f);
			}
			return false;
		}), 25.f);
	}
	// -LabNear=Lotte: test shots of one kind of passer-by (before a -LabShot=75): after 72 s the player stands 3 m from the nearest BP_Lotte who stands still, looking at her
	FString Near;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabNear="), Near))
	{
		TWeakObjectPtr<ULabPlayerComponent> Self(this);
		float NearCm = 300.f;     // -LabNearDist=1200: from further away (the body's lower LODs)
		FParse::Value(FCommandLine::Get(), TEXT("LabNearDist="), NearCm);
		// at 70 s note where everyone of that kind is, at 72 s go to the nearest one who stood still (a walker walks off)
		TSharedRef<int32> Tick = MakeShared<int32>(0);
		TSharedRef<TMap<TWeakObjectPtr<AActor>, FVector>> Was = MakeShared<TMap<TWeakObjectPtr<AActor>, FVector>>();
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self, Near, NearCm, Tick, Was](float)
		{
			APawn* Me = Self.IsValid() ? Self->Owner() : nullptr;
			if (!Me || !Me->GetController())
			{
				return true;
			}
			if (++*Tick < 70)
			{
				return true;
			}
			auto Pelvis = [](AActor* A)
			{
				for (USkeletalMeshComponent* S : TInlineComponentArray<USkeletalMeshComponent*>(A))
				{
					if (S->GetName() == TEXT("Body"))
					{
						return S->GetSocketLocation(TEXT("pelvis"));    // the sequence moves the Body, not always the actor
					}
				}
				return A->GetActorLocation();
			};
			const FString Prefix = FString::Printf(TEXT("BP_%s_C"), *Near);
			AActor* Best = nullptr;
			float BestD = 1e12f;
			for (TActorIterator<AActor> It(Me->GetWorld()); It; ++It)
			{
				if (It->GetClass()->GetName() != Prefix)
				{
					continue;
				}
				const FVector P = Pelvis(*It);
				if (*Tick == 70)
				{
					Was->Add(*It, P);
					continue;
				}
				const FVector* Before = Was->Find(*It);
				const float D = FVector::Dist(P, Me->GetActorLocation());
				if (Before && FVector::Dist2D(*Before, P) < 30.f && D < BestD)
				{
					Best = *It;
					BestD = D;
				}
			}
			if (*Tick < 72)
			{
				return true;
			}
			if (Best)
			{
				const FVector Fwd = Best->GetActorForwardVector().GetSafeNormal2D();
				Me->SetActorLocation(Pelvis(Best) + Fwd * NearCm + FVector(0.f, 0.f, 20.f), false, nullptr, ETeleportType::TeleportPhysics);
				Me->GetController()->SetControlRotation((-Fwd).Rotation());
				UE_LOG(LogTemp, Warning, TEXT("[lab] near %s"), *Best->GetName());
			}
			return false;
		}), 1.f);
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

void ULabPlayerComponent::TickHeist()
{
	// server: the loot being worked on, and what is in the bag on the back (for the HUD)
	ALabHeistState* HS = ALabHeistState::Get(GetWorld());
	const int32* V = HS && Carried ? HS->BagValue.Find(TObjectKey<AActor>(Carried)) : nullptr;
	BagValue = V ? *V : 0;
	const int32* N = HS && Carried ? HS->BagPieces.Find(TObjectKey<AActor>(Carried)) : nullptr;
	BagPieces = N ? *N : 0;
	if (AMuseumDoor* D = ActionDoor.Get())
	{
		const ACharacter* PC = Owner();
		ULabCombatComponent* PK = PC ? PC->FindComponentByClass<ULabCombatComponent>() : nullptr;
		if (!PC || D->IsOpen() || !(D->NeedsLockpick() || D->NeedsCutter()) || (PK && PK->IsDown()) || PC->GetVelocity().Size2D() > 60.f
			|| FVector::Dist(PC->GetActorLocation(), D->UsePoint->GetComponentLocation()) > D->Reach + 40.f)
		{
			ActionDoor = nullptr;       // walked off: the pins drop, start again
			ActionProgress = -1.f;
			return;
		}
		ActionProgress = FMath::Clamp((GetWorld()->GetTimeSeconds() - ActionStart) / (D->NeedsCutter() ? 3.f : Owns(WareLockpick) ? 4.f : D->LockpickTime), 0.f, 1.f);
		if (D->NeedsCutter())
		{
			LastCutting = GetWorld()->GetTimeSeconds();
		}
		if (ActionProgress >= 1.f)
		{
			AMuseumGate* Gate = Cast<AMuseumGate>(D);
			if (Gate)
			{
				Gate->SetCut(true);
				if (PK)
				{
					PK->MulticastSound((uint8)ELabMeleeSound::ChainCut, D->UsePoint->GetComponentLocation());
				}
			}
			else
			{
				D->Unlock();
			}
			D->TryUse(const_cast<ACharacter*>(PC));
			ClientNotice(Gate ? FLabSettings::Both(TEXT("Chain cut"), TEXT("Ketting doorgeknipt")) : FLabSettings::Both(TEXT("Lock picked"), TEXT("Slot opengemaakt")));
			UE_LOG(LogTemp, Warning, TEXT("[heist] %s %s %s"), *PC->GetName(), Gate ? TEXT("cut the chain of") : TEXT("picked the lock of"), *D->GetName());
			ActionDoor = nullptr;
			ActionProgress = -1.f;
		}
		return;
	}
	ALabLoot* Loot = ActionLoot.Get();
	if (!Loot)
	{
		ActionProgress = -1.f;
		return;
	}
	const ACharacter* C = Owner();
	const ULabCombatComponent* K = C ? C->FindComponentByClass<ULabCombatComponent>() : nullptr;
	if (!C || !Carried || Loot->IsTaken() || (K && K->IsDown()) || FVector::Dist(Loot->GetActorLocation(), C->GetActorLocation()) > Loot->Reach + 40.f
		|| C->GetVelocity().Size2D() > 120.f)
	{
		ActionLoot = nullptr;       // walked off, shot, or someone else got it first: start again
		ActionProgress = -1.f;
		return;
	}
	ActionProgress = FMath::Clamp((GetWorld()->GetTimeSeconds() - ActionStart) / FMath::Max(0.5f, Loot->TakeTime), 0.f, 1.f);
	if (ActionProgress >= 1.f)
	{
		Loot->Take(const_cast<ACharacter*>(C), Carried);
		ClientNotice(FString::Printf(TEXT("%s: %s"), *FLabSettings::Both(TEXT("In the bag"), TEXT("In de tas")), *FLabSettings::Both(*Loot->NameEn, *Loot->NameNl)));
		ActionLoot = nullptr;
		ActionProgress = -1.f;
	}
}

void ULabPlayerComponent::SendSaldo()
{
	// what this player has in this world (ULabSaves); shortcut: trusted from his machine (co-op with friends)
	NextSaldoSend = GetWorld()->GetTimeSeconds() + 1.0;
	ULabSaves* Saves = ULabSaves::Get(this);
	if (!Saves || !WorldId.IsValid())      // not replicated yet
	{
		return;
	}
	ULabSave* S = GetOwner()->HasAuthority() ? Saves->HostWorld() : Saves->Enter(WorldId, WorldTitle);
	if (S->Character.IsEmpty())
	{
		const APlayerController* PC = Cast<APlayerController>(Owner()->GetController());
		if (ALabHUD* HUD = PC ? Cast<ALabHUD>(PC->GetHUD()) : nullptr)
		{
			HUD->ChooseCharacter(S);
		}
		return;
	}
	FString TestBody;
	const bool bTestBody = FParse::Value(FCommandLine::Get(), TEXT("LabBody="), TestBody);      // a test that names the body keeps it
	ServerSetSaldo(S->Character, S->Saldo, S->Owned, (uint8)S->Cut, (uint8)S->Colour, bTestBody ? Outfit : (uint8)S->Outfit);
}

void ULabPlayerComponent::ServerSetSaldo_Implementation(const FString& Character, int32 Saved, int32 SavedOwned, uint8 Cut, uint8 Colour, uint8 NewOutfit)
{
	if (bSaldoIn)       // a repeat that crossed the reply: the server's balance may already hold new earnings
	{
		return;
	}
	UE_LOG(LogTemp, Warning, TEXT("[heist] %s balance in: EUR %d"), *GetNameSafe(GetOwner()), Saved);
	Saldo = FMath::Max(0, Saved);
	bSaldoIn = true;
	Owned = SavedOwned & ((1 << UE_ARRAY_COUNT(LabWares)) - 1);
	// trust boundary: the name becomes a path; only somebody from our list
	const FLabCharacter* Who = ULabSaves::Find(Character);
	if (Who && !(BodyClass && BodyClass->GetName().StartsWith(FString::Printf(TEXT("BP_%s_"), Who->Key))))
	{
		const FString Name = FString(Who->Key) + TEXT("_Heist");
		if (UClass* Of = LoadClass<AActor>(nullptr, *FString::Printf(TEXT("/Game/MetaHumans/%s/BP_%s.BP_%s_C"), *Name, *Name, *Name)))
		{
			BodyClass = Of;
			Outfit = 0;
		}
	}
	SetLook(Cut, Colour, NewOutfit);
	OnRep_BodyClass();            // when he has no such clothes
	bArriving = false;
	OnRep_Arriving();
	if (Owed > 0)
	{
		Earn(Owed);
		Owed = 0;
	}
}

void ULabPlayerComponent::Earn(int32 Amount)
{
	if (!bSaldoIn)
	{
		Owed += Amount;
		return;
	}
	Saldo += Amount;
	ClientSaveSaldo(Saldo, Owned);
}

void ULabPlayerComponent::ClientSaveSaldo_Implementation(int32 NewSaldo, int32 NewOwned)
{
	if (ULabSave* S = ULabSaves::Get(this)->GetCurrent())
	{
		S->Saldo = NewSaldo;
		S->Owned = NewOwned;
		ULabSaves::Get(this)->Write();
	}
}
