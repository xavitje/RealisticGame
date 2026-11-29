#include "LabCharacter.h"

#include "Animation/AnimSequenceBase.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Misc/CommandLine.h"
#include "TimerManager.h"
#include "UnrealClient.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
	// third-person: over the right shoulder (cm)
	constexpr float BoomLength = 220.f;
	// m/s x 100: jog, sprint and crouch-walk speeds of an adult
	constexpr float JogSpeed = 450.f;
	constexpr float SprintSpeed = 700.f;
	constexpr float CrouchSpeed = 200.f;
	const FVector ShoulderOffset(0.f, 55.f, 65.f);
}

ALabCharacter::ALabCharacter()
{
	GetCapsuleComponent()->InitCapsuleSize(35.f, 90.f);
	// shooter-style: the body turns with the view in both cameras, so aiming works the same in first and third person
	bUseControllerRotationYaw = true;
	GetCharacterMovement()->bOrientRotationToMovement = false;
	GetCharacterMovement()->MaxWalkSpeed = JogSpeed;
	GetCharacterMovement()->MaxWalkSpeedCrouched = CrouchSpeed;
	GetCharacterMovement()->GetNavAgentPropertiesRef().bCanCrouch = true;

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> Manny(TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple"));
	static ConstructorHelpers::FClassFinder<UAnimInstance> Anim(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed"));
	if (Manny.Succeeded())
	{
		GetMesh()->SetSkeletalMesh(Manny.Object);
		GetMesh()->SetRelativeLocationAndRotation(FVector(0, 0, -90.f), FRotator(0, -90.f, 0));
	}
	if (Anim.Succeeded())
	{
		GetMesh()->SetAnimInstanceClass(Anim.Class);
		StandAnim = Anim.Class;
	}
	const TCHAR* CrouchPaths[] = {
		TEXT("/Game/Characters/UEFN_Mannequin/Animations/Idle/M_Neutral_Crouch_Idle_Loop.M_Neutral_Crouch_Idle_Loop"),
		TEXT("/Game/Characters/UEFN_Mannequin/Animations/Crouch/M_Neutral_Crouch_Loop_F.M_Neutral_Crouch_Loop_F"),
		TEXT("/Game/Characters/UEFN_Mannequin/Animations/Crouch/M_Neutral_Crouch_Loop_B.M_Neutral_Crouch_Loop_B"),
		TEXT("/Game/Characters/UEFN_Mannequin/Animations/Crouch/M_Neutral_Crouch_Loop_LL.M_Neutral_Crouch_Loop_LL"),
		TEXT("/Game/Characters/UEFN_Mannequin/Animations/Crouch/M_Neutral_Crouch_Loop_RR.M_Neutral_Crouch_Loop_RR")};
	for (const TCHAR* P : CrouchPaths)
	{
		ConstructorHelpers::FObjectFinder<UAnimSequenceBase> A(P);
		CrouchAnims.Add(A.Object);       // null if missing: then crouching keeps the standing animation
	}

	Boom = CreateDefaultSubobject<USpringArmComponent>(TEXT("Boom"));
	Boom->SetupAttachment(RootComponent);
	Boom->TargetArmLength = BoomLength;
	Boom->SocketOffset = ShoulderOffset;
	Boom->bUsePawnControlRotation = true;
	Boom->bEnableCameraLag = true;
	Boom->CameraLagSpeed = 18.f;

	ThirdCam = CreateDefaultSubobject<UCameraComponent>(TEXT("ThirdCam"));
	ThirdCam->SetupAttachment(Boom, USpringArmComponent::SocketName);

	FirstCam = CreateDefaultSubobject<UCameraComponent>(TEXT("FirstCam"));
	FirstCam->SetupAttachment(GetMesh(), TEXT("head"));
	FirstCam->SetRelativeLocationAndRotation(FVector(0.f, 12.f, 0.f), FRotator(0.f, 90.f, -90.f));   // eyes, looking forward
	FirstCam->bUsePawnControlRotation = true;
	FirstCam->SetAutoActivate(false);

	// Rafi's Fab props (tools/props/gear.py, X = barrel/beam forward). A place is an offset from its bone's position in
	// actor axes (X forward, Y right, Z up; cm) and a rotation in actor axes; at BeginPlay the item is pinned to that
	// bone, so it follows the body from there on. (Rafi 29-11: offsets from the capsule centre left them floating.)
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Rifle(TEXT("/Game/Lab/Gear/rifle/rifle/StaticMeshes/rifle.rifle"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Pistol(TEXT("/Game/Lab/Gear/pistol/pistol/StaticMeshes/pistol.pistol"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Lamp(TEXT("/Game/Lab/Gear/flashlight/flashlight/StaticMeshes/flashlight.flashlight"));
	auto AddGear = [this](const TCHAR* Name, UStaticMesh* M, FName Bone, FTransform Holster, FTransform Hand)
	{
		FLabGear G;
		G.Mesh = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		G.Mesh->SetStaticMesh(M);
		G.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		G.Mesh->SetupAttachment(GetMesh(), Bone);
		G.HolsterBone = Bone;
		G.HolsterOffset = Holster;
		G.HandOffset = Hand;
		Gear.Add(G);
	};
	// rifle slung across the back, muzzle up over the right shoulder; held: muzzle forward at the right hand
	AddGear(TEXT("Gear_Rifle"), Rifle.Object, TEXT("spine_04"),
	        FTransform(FRotator(35.f, 90.f, 0.f), FVector(-24.f, -4.f, -4.f)), FTransform(FRotator(0.f, 0.f, 0.f), FVector(18.f, 0.f, 3.f)));
	// pistol in a holster on the outside of the right thigh, muzzle down, grip to the back
	AddGear(TEXT("Gear_Pistol"), Pistol.Object, TEXT("thigh_r"),
	        FTransform(FRotator(-90.f, 0.f, 0.f), FVector(0.f, 9.f, -20.f)), FTransform(FRotator(0.f, 0.f, 0.f), FVector(4.f, 0.f, 4.f)));
	// flashlight in a loop on the left of the belt, beam down
	AddGear(TEXT("Gear_Lamp"), Lamp.Object, TEXT("pelvis"),
	        FTransform(FRotator(-90.f, 0.f, 0.f), FVector(5.f, -17.f, -2.f)), FTransform(FRotator(0.f, 0.f, 0.f), FVector(5.f, 0.f, 0.f)));
	// the black duty belt of the museum heist props (/Game/Heist); worn, not taken in the hand
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BeltMesh(TEXT("/Game/Heist/Props/duty_belt/duty_belt/StaticMeshes/duty_belt.duty_belt"));
	Belt = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Belt"));
	Belt->SetStaticMesh(BeltMesh.Object);
	Belt->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Belt->SetupAttachment(GetMesh(), TEXT("pelvis"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Leather(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	LeatherBase = Leather.Object;

	static ConstructorHelpers::FClassFinder<AActor> Pieter(TEXT("/Game/MetaHumans/Pieter_Heist/BP_Pieter_Heist"));
	if (Pieter.Succeeded())
	{
		BodyClass = Pieter.Class;
	}
}

void ALabCharacter::BeginPlay()
{
	Super::BeginPlay();
	if (const APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (UEnhancedInputLocalPlayerSubsystem* S = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
		{
			S->AddMappingContext(Context, 0);
		}
	}
	SpawnBody();
	for (int32 i = 0; i < Gear.Num(); ++i)
	{
		InHand = i;
		Holster();
	}
	Belt->SetWorldLocationAndRotation(GetMesh()->GetSocketLocation(TEXT("pelvis")) + GetActorQuat().RotateVector(BeltOffset),
	                                  GetActorQuat() * BeltTurn.Quaternion());
	Belt->SetWorldScale3D(FVector(BeltScale));
	Belt->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepWorldTransform, TEXT("pelvis"));
	// its glTF materials came in white here: black leather (shortcut: flat colour, until the belt textures are fixed)
	for (int32 i = 0; i < Belt->GetNumMaterials(); ++i)
	{
		if (UMaterialInstanceDynamic* M = Belt->CreateDynamicMaterialInstance(i, LeatherBase))
		{
			M->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.012f, 0.012f, 0.013f));
		}
	}
	ApplyView();
	// tests (tools/unreal/game_peek.py): -LabTurn=150 -LabGear=2 -LabFirst; -ExecCmds runs before the pawn exists
	float Turn = 0.f;
	int32 GearNo = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabTurn="), Turn)) LabTurn(Turn);
	if (FParse::Value(FCommandLine::Get(), TEXT("LabGear="), GearNo)) LabGear(GearNo);
	if (FParse::Param(FCommandLine::Get(), TEXT("LabFirst"))) ToggleView();
	if (FParse::Param(FCommandLine::Get(), TEXT("LabCrouch"))) Crouch();
	float BoomCm = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabBoom="), BoomCm)) { Boom->TargetArmLength = BoomCm; Boom->SocketOffset = FVector(0.f, 0.f, 20.f); }
	// -LabShot=60: a screenshot from inside the game after that many seconds (a screen grab caught other windows)
	float ShotAfter = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabShot="), ShotAfter))
	{
		FTimerHandle T;
		FString ShotFile = TEXT("LabShot.png");
		FParse::Value(FCommandLine::Get(), TEXT("LabShotFile="), ShotFile);
		GetWorldTimerManager().SetTimer(T, [ShotFile]()
		{
			FScreenshotRequest::RequestScreenshot(ShotFile, false, false);
			UE_LOG(LogTemp, Warning, TEXT("[lab] screenshot %s"), *ShotFile);
		}, ShotAfter, false);
	}
}

void ALabCharacter::SpawnBody()
{
	if (!BodyClass)
	{
		return;        // keep the mannequin visible
	}
	FActorSpawnParameters P;
	P.Owner = this;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	// The MetaHuman's own Body component already turns -90 inside its actor, like the mannequin mesh does inside the
	// character: so the actor gets the character's facing (snapping it to the mesh added the turn twice: Rafi 29-11,
	// "he runs sideways"). Attached to the mesh, so it also follows the mesh down when crouching.
	const FTransform At(GetActorRotation(), GetMesh()->GetComponentLocation());
	Body = GetWorld()->SpawnActor<AActor>(BodyClass, At, P);
	if (!Body)
	{
		return;
	}
	Body->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepWorldTransform);
	// the mannequin keeps animating (movement, jump, crouch) but is not drawn; every MetaHuman part follows its bones
	GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	GetMesh()->SetHiddenInGame(true);
	for (USkeletalMeshComponent* C : TInlineComponentArray<USkeletalMeshComponent*>(Body))
	{
		// leader pose copies bone transforms in component space: a follower must sit exactly where the mannequin mesh
		// sits, or the body is drawn turned (Rafi 29-11: running sideways, twice, with two different attachments)
		C->SetWorldLocationAndRotation(GetMesh()->GetComponentLocation(), GetMesh()->GetComponentQuat());
		C->SetLeaderPoseComponent(GetMesh(), true);
		if (C->GetName() == TEXT("Face"))
		{
			HeadParts.Add(C);
		}
	}
	for (UPrimitiveComponent* C : TInlineComponentArray<UPrimitiveComponent*>(Body))
	{
		if (C->IsA<USkeletalMeshComponent>() == false && C->GetClass()->GetName().Contains(TEXT("Groom")))
		{
			HeadParts.Add(C);       // hair, brows, lashes: not in front of the first-person eyes
		}
	}
}

void ALabCharacter::LabTurn(float Degrees)
{
	if (AController* C = GetController())
	{
		C->SetControlRotation(C->GetControlRotation() + FRotator(0.f, Degrees, 0.f));
	}
	SetActorRotation(GetActorRotation() - FRotator(0.f, Degrees, 0.f));   // the body keeps facing the same way
	bUseControllerRotationYaw = Degrees == 0.f;
}

void ALabCharacter::LabGear(int32 Number)
{
	ToggleGear(Number - 1);
}

void ALabCharacter::BuildInput()
{
	auto NewAction = [this](const TCHAR* Name, EInputActionValueType Type)
	{
		UInputAction* A = NewObject<UInputAction>(this, Name);
		A->ValueType = Type;
		return A;
	};
	Context = NewObject<UInputMappingContext>(this, TEXT("IMC_Lab"));
	MoveAction = NewAction(TEXT("IA_Move"), EInputActionValueType::Axis2D);
	LookAction = NewAction(TEXT("IA_Look"), EInputActionValueType::Axis2D);
	JumpAction = NewAction(TEXT("IA_Jump"), EInputActionValueType::Boolean);
	ViewAction = NewAction(TEXT("IA_View"), EInputActionValueType::Boolean);
	ShoulderAction = NewAction(TEXT("IA_Shoulder"), EInputActionValueType::Boolean);
	HolsterAction = NewAction(TEXT("IA_Holster"), EInputActionValueType::Boolean);
	SprintAction = NewAction(TEXT("IA_Sprint"), EInputActionValueType::Boolean);
	CrouchAction = NewAction(TEXT("IA_Crouch"), EInputActionValueType::Boolean);

	// WASD -> one 2D axis: W = +Y, S = -Y, D = +X, A = -X
	auto Swizzle = [this](FEnhancedActionKeyMapping& M) { M.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(this)); };
	auto Negate = [this](FEnhancedActionKeyMapping& M) { M.Modifiers.Add(NewObject<UInputModifierNegate>(this)); };
	Swizzle(Context->MapKey(MoveAction, EKeys::W));
	{ FEnhancedActionKeyMapping& M = Context->MapKey(MoveAction, EKeys::S); Swizzle(M); Negate(M); }
	Context->MapKey(MoveAction, EKeys::D);
	Negate(Context->MapKey(MoveAction, EKeys::A));
	Context->MapKey(MoveAction, EKeys::Gamepad_Left2D);
	Context->MapKey(LookAction, EKeys::Mouse2D);
	Context->MapKey(LookAction, EKeys::Gamepad_Right2D);
	Context->MapKey(JumpAction, EKeys::SpaceBar);
	Context->MapKey(ViewAction, EKeys::V);
	Context->MapKey(ShoulderAction, EKeys::Q);
	Context->MapKey(HolsterAction, EKeys::X);
	Context->MapKey(SprintAction, EKeys::LeftShift);
	Context->MapKey(CrouchAction, EKeys::C);
	const FKey Keys[] = {EKeys::One, EKeys::Two, EKeys::Three};
	for (int32 i = 0; i < Gear.Num() && i < 3; ++i)
	{
		UInputAction* A = NewAction(*FString::Printf(TEXT("IA_Gear%d"), i + 1), EInputActionValueType::Boolean);
		Context->MapKey(A, Keys[i]);
		GearActions.Add(A);
	}
}

void ALabCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	BuildInput();
	UEnhancedInputComponent* In = CastChecked<UEnhancedInputComponent>(PlayerInputComponent);
	In->BindAction(MoveAction, ETriggerEvent::Triggered, this, &ALabCharacter::Move);
	In->BindAction(LookAction, ETriggerEvent::Triggered, this, &ALabCharacter::Look);
	In->BindAction(JumpAction, ETriggerEvent::Started, this, &ACharacter::Jump);
	In->BindAction(JumpAction, ETriggerEvent::Completed, this, &ACharacter::StopJumping);
	In->BindAction(ViewAction, ETriggerEvent::Started, this, &ALabCharacter::ToggleView);
	In->BindAction(ShoulderAction, ETriggerEvent::Started, this, &ALabCharacter::SwapShoulder);
	In->BindAction(HolsterAction, ETriggerEvent::Started, this, &ALabCharacter::Holster);
	In->BindAction(SprintAction, ETriggerEvent::Started, this, &ALabCharacter::SprintOn);
	In->BindAction(SprintAction, ETriggerEvent::Completed, this, &ALabCharacter::SprintOff);
	In->BindAction(CrouchAction, ETriggerEvent::Started, this, &ALabCharacter::ToggleCrouch);
	for (int32 i = 0; i < GearActions.Num(); ++i)
	{
		In->BindAction(GearActions[i], ETriggerEvent::Started, this, &ALabCharacter::ToggleGear, i);
	}
}

void ALabCharacter::Move(const FInputActionValue& V)
{
	const FVector2D In = V.Get<FVector2D>();
	const FRotator Yaw(0.f, GetControlRotation().Yaw, 0.f);
	AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::X), In.Y);
	AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::Y), In.X);
}

void ALabCharacter::Look(const FInputActionValue& V)
{
	const FVector2D In = V.Get<FVector2D>();
	AddControllerYawInput(In.X);
	AddControllerPitchInput(-In.Y);
}

void ALabCharacter::ToggleView()
{
	bFirstPerson = !bFirstPerson;
	ApplyView();
}

void ALabCharacter::SwapShoulder()
{
	Shoulder = -Shoulder;
	Boom->SocketOffset = FVector(ShoulderOffset.X, ShoulderOffset.Y * Shoulder, ShoulderOffset.Z);
}

void ALabCharacter::ApplyView()
{
	FirstCam->SetActive(bFirstPerson);
	ThirdCam->SetActive(!bFirstPerson);
	// first person: no head in front of the eyes; the rest of the body stays (you see your arms, legs and gear)
	if (bFirstPerson)
	{
		GetMesh()->HideBoneByName(TEXT("head"), PBO_None);
	}
	else
	{
		GetMesh()->UnHideBoneByName(TEXT("head"));
	}
	for (UPrimitiveComponent* C : HeadParts)
	{
		C->SetVisibility(!bFirstPerson);
	}
}

void ALabCharacter::ToggleGear(int32 Index)
{
	if (!Gear.IsValidIndex(Index))
	{
		return;
	}
	const bool bTake = InHand != Index;
	Holster();
	if (bTake)
	{
		FLabGear& G = Gear[Index];
		// held in the right hand, pointing where the player looks (actor forward)
		const FVector Hand = GetMesh()->GetSocketLocation(TEXT("hand_r"));
		const FQuat Rot = GetActorQuat() * G.HandOffset.GetRotation();
		G.Mesh->SetWorldLocationAndRotation(Hand + GetActorQuat().RotateVector(G.HandOffset.GetLocation()), Rot);
		G.Mesh->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepWorldTransform, TEXT("hand_r"));
		InHand = Index;
	}
}

void ALabCharacter::Holster()
{
	if (!Gear.IsValidIndex(InHand))
	{
		return;
	}
	FLabGear& G = Gear[InHand];
	const FVector At = GetMesh()->GetSocketLocation(G.HolsterBone) + GetActorQuat().RotateVector(G.HolsterOffset.GetLocation());
	G.Mesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	G.Mesh->SetWorldLocationAndRotation(At, GetActorQuat() * G.HolsterOffset.GetRotation());
	G.Mesh->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepWorldTransform, G.HolsterBone);
	InHand = INDEX_NONE;
}

void ALabCharacter::OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnStartCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	CrouchPlaying = INDEX_NONE;        // Tick picks the loop
}

void ALabCharacter::OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnEndCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	if (CrouchPlaying != INDEX_NONE && StandAnim)
	{
		GetMesh()->SetAnimInstanceClass(StandAnim);
	}
	CrouchPlaying = INDEX_NONE;
}

void ALabCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bIsCrouched || CrouchAnims.Num() < 5)
	{
		return;
	}
	// which loop: idle when (nearly) still, else the direction of travel relative to where the body faces
	const FVector V = GetActorQuat().UnrotateVector(GetVelocity());
	int32 Want = 0;
	if (V.Size2D() > 20.f)
	{
		Want = FMath::Abs(V.X) >= FMath::Abs(V.Y) ? (V.X > 0.f ? 1 : 2) : (V.Y > 0.f ? 4 : 3);
	}
	if (Want != CrouchPlaying && CrouchAnims[Want])
	{
		GetMesh()->PlayAnimation(CrouchAnims[Want], true);
		CrouchPlaying = Want;
	}
}

void ALabCharacter::SprintOn()
{
	if (bIsCrouched)
	{
		UnCrouch();     // sprinting stands you up
	}
	GetCharacterMovement()->MaxWalkSpeed = SprintSpeed;
}

void ALabCharacter::SprintOff()
{
	GetCharacterMovement()->MaxWalkSpeed = JogSpeed;
}

void ALabCharacter::ToggleCrouch()
{
	if (bIsCrouched)
	{
		UnCrouch();
	}
	else
	{
		SprintOff();
		Crouch();
	}
}
