#include "LabCombatComponent.h"
#include "InputTriggers.h"

#include "Components/CapsuleComponent.h"
#include "Components/DecalComponent.h"
#include "Containers/Ticker.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "GameFramework/Volume.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EnhancedInputComponent.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "EnhancedInputSubsystems.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "Kismet/GameplayStatics.h"
#include "LabCar.h"
#include "LabHeist.h"
#include "LabPlayerComponent.h"
#include "LabSettings.h"
#include "PasserbySubsystem.h"
#include "LabGameMode.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

static TAutoConsoleVariable<bool> CVarGod(TEXT("lab.god"), false, TEXT("Test: players feel hits but do not go down (also -LabGod)"));

namespace
{
	struct FGun
	{
		float Interval;      // s between shots
		bool bAuto;
		float Damage;
		int32 MagSize;
		int32 Spare;         // rounds in reserve at the start
		float ReloadTime;
		float Recoil;        // degrees up per shot
		float HipSpread;     // degrees (cone half angle)
		float AimSpread;
	};
	const FGun Guns[] = {
		{0.09f, true, 35.f, 30, 90, 2.2f, 0.55f, 2.5f, 0.25f},     // rifle (AR-15)
		{0.15f, false, 25.f, 15, 45, 1.6f, 0.9f, 2.0f, 0.4f},      // pistol (9 mm)
	};
	constexpr float Range = 30000.f;                                // 300 m
	const TCHAR* Fx = TEXT("/Game/Lab/Fx/");

	template <class T>
	T* LoadFx(const TCHAR* Name)
	{
		return LoadObject<T>(nullptr, *FString::Printf(TEXT("%s%s.%s"), Fx, Name, Name));
	}
}

ULabCombatComponent::ULabCombatComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	SetIsReplicatedByDefault(true);
	for (const FGun& G : Guns)
	{
		Mag.Add(G.MagSize);
		Reserve.Add(G.Spare);
	}
}

void ULabCombatComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ULabCombatComponent, Health);
	DOREPLIFETIME(ULabCombatComponent, bDown);
	DOREPLIFETIME(ULabCombatComponent, DownPush);
	DOREPLIFETIME(ULabCombatComponent, Hauled);
	DOREPLIFETIME(ULabCombatComponent, bHaulCarry);
	DOREPLIFETIME(ULabCombatComponent, DodgeUntil);
	DOREPLIFETIME(ULabCombatComponent, BusyUntil);
	DOREPLIFETIME(ULabCombatComponent, bReloading);
	DOREPLIFETIME(ULabCombatComponent, bReviving);
	DOREPLIFETIME(ULabCombatComponent, Mag);
	DOREPLIFETIME(ULabCombatComponent, Reserve);
}

void ULabCombatComponent::BeginPlay()
{
	Super::BeginPlay();
	if (ACharacter* C = Cast<ACharacter>(GetOwner()))
	{
		// the hidden mannequin needs no physics bodies while standing (bullets hit the capsule): its 20-odd kinematic
		// bodies per person cost ~0.1 ms each frame (M2 fps); they come back as a ragdoll when he goes down
		MeshProfile = C->GetMesh()->GetCollisionProfileName();
		C->GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	ShotSounds = {LoadFx<USoundBase>(TEXT("S_RifleShot")), LoadFx<USoundBase>(TEXT("S_PistolShot"))};
	ReloadSounds = {LoadFx<USoundBase>(TEXT("S_RifleReload")), LoadFx<USoundBase>(TEXT("S_PistolReload"))};
	DrySound = LoadFx<USoundBase>(TEXT("S_DryFire"));
	LoadMelee();
	auto Wav = [](const FString& Path) -> USoundBase*
	{
		const FString Name = FPaths::GetBaseFilename(Path);
		return LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/FreeWeaponSFX/Wav/%s.%s"), *Path, *Name));
	};
	for (int32 i = 1; i <= 3; ++i)
	{
		RifleShots.Add(Wav(FString::Printf(TEXT("AssaultRifle/Gunshots/sfx_wpn_ar_gunshot_%02d"), i)));
		PistolShots.Add(Wav(FString::Printf(TEXT("Handgun/Gunshots/sfx_wpn_hgn_gunshot_%02d"), i)));
	}
	for (int32 i = 1; i <= 2; ++i)
	{
		RifleTails.Add(Wav(FString::Printf(TEXT("AssaultRifle/Gunshots/sfx_wpn_ar_tail_%02d"), i)));
		PistolTails.Add(Wav(FString::Printf(TEXT("Handgun/Gunshots/sfx_wpn_hgn_tail_%02d"), i)));
	}
	for (const TCHAR* N : {TEXT("01_magOut"), TEXT("02_magDraw"), TEXT("03_magIn"), TEXT("04_charge")})
	{
		RifleReloadSteps.Add(Wav(FString::Printf(TEXT("AssaultRifle/Reload/sfx_wpn_ar_reload_%s"), N)));
	}
	for (const TCHAR* N : {TEXT("01_slideLock"), TEXT("02_magOut"), TEXT("03_magDraw"), TEXT("04_magIn"), TEXT("05_charge")})
	{
		PistolReloadSteps.Add(Wav(FString::Printf(TEXT("Handgun/Reload/sfx_wpn_hgn_reload_%s"), N)));
	}
	RifleShots.RemoveAll([](const TObjectPtr<USoundBase>& S) { return !S; });
	PistolShots.RemoveAll([](const TObjectPtr<USoundBase>& S) { return !S; });
	UE_LOG(LogTemp, Warning, TEXT("[lab] weapon sounds: rifle %d shots %d tails %d reload steps, pistol %d/%d/%d"), RifleShots.Num(),
	       RifleTails.Num(), RifleReloadSteps.Num(), PistolShots.Num(), PistolTails.Num(), PistolReloadSteps.Num());
	StoneSound = LoadFx<USoundBase>(TEXT("S_ImpactStone"));
	FleshSound = LoadFx<USoundBase>(TEXT("S_ImpactFlesh"));
	BrickSound = LoadFx<USoundBase>(TEXT("S_ImpactBrick"));
	PlasterSound = LoadFx<USoundBase>(TEXT("S_ImpactPlaster"));
	GlassSound = LoadFx<USoundBase>(TEXT("S_ImpactGlass"));
	GlassMaterial = LoadFx<UMaterialInterface>(TEXT("M_GlassCrack"));
	DustMaterial = LoadFx<UMaterialInterface>(TEXT("M_ImpactDust"));
	HoleMaterial = LoadFx<UMaterialInterface>(TEXT("M_BulletHole"));
	FlashMaterial = LoadFx<UMaterialInterface>(TEXT("M_MuzzleFlash"));
	FlashMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	auto Clip = [](const TCHAR* N) -> UAnimSequenceBase*
	{
		UAnimSequenceBase* A = LoadObject<UAnimSequenceBase>(nullptr, *FString::Printf(TEXT("/Game/Anim/Pieter/Action/%s_Pieter.%s_Pieter"), N, N));
		return A;      // additive ones (fire, hit reactions) go on top via ApplyAdditive (ULabBodyAnimInstance::PlayAction)
	};
	FireClips = {Clip(TEXT("MM_Rifle_Fire")), Clip(TEXT("MM_Pistol_Fire"))};
	ReloadClips = {Clip(TEXT("MM_Rifle_Reload")), Clip(TEXT("MM_Pistol_Reload"))};
	FrontHits = {Clip(TEXT("MM_HitReact_Front_Lgt_01")), Clip(TEXT("MM_HitReact_Front_Lgt_02")), Clip(TEXT("MM_HitReact_Front_Med_01"))};
	BackHit = Clip(TEXT("MM_HitReact_Back_Med_01"));
	// a shot carries far through the streets (heard ~150 m away, full loudness within 5 m)
	ShotAttenuation = NewObject<USoundAttenuation>(this);
	ShotAttenuation->Attenuation.bAttenuate = true;
	ShotAttenuation->Attenuation.bSpatialize = true;
	ShotAttenuation->Attenuation.AttenuationShapeExtents = FVector(500.f);
	ShotAttenuation->Attenuation.FalloffDistance = 15000.f;
	SuppressedAttenuation = NewObject<USoundAttenuation>(this);
	SuppressedAttenuation->Attenuation = ShotAttenuation->Attenuation;
	SuppressedAttenuation->Attenuation.FalloffDistance = 5000.f;
	UE_LOG(LogTemp, Warning, TEXT("[lab] combat on %s: sounds %d, decal %d, flash %d"), *GetOwner()->GetName(),
		ShotSounds[0] != nullptr, HoleMaterial != nullptr, FlashMaterial != nullptr);
}

int32 ULabCombatComponent::WeaponInHand() const
{
	const ULabPlayerComponent* L = GetOwner()->FindComponentByClass<ULabPlayerComponent>();
	const int32 I = L ? L->GetGearInHand() : INDEX_NONE;
	return I == 0 || I == 1 ? I : INDEX_NONE;
}

int32 ULabCombatComponent::GetMag() const
{
	const int32 W = WeaponInHand();
	return W == INDEX_NONE || !Mag.IsValidIndex(W) ? -1 : Mag[W];
}

int32 ULabCombatComponent::GetReserve() const
{
	const int32 W = WeaponInHand();
	return W == INDEX_NONE || !Reserve.IsValidIndex(W) ? -1 : Reserve[W];
}

int32 ULabCombatComponent::GetMagSize() const
{
	const int32 W = WeaponInHand();
	return W == INDEX_NONE ? -1 : Guns[W].MagSize;
}

FVector ULabCombatComponent::Muzzle(int32 Weapon) const
{
	// the front end of the gun in the hand: its bounds, pushed out along the way the player looks
	const ULabPlayerComponent* L = GetOwner()->FindComponentByClass<ULabPlayerComponent>();
	const UStaticMeshComponent* M = L ? L->GetHandMesh() : nullptr;
	const APawn* P = Cast<APawn>(GetOwner());
	const FVector Fwd = P ? P->GetBaseAimRotation().Vector() : GetOwner()->GetActorForwardVector();
	if (!M)
	{
		return GetOwner()->GetActorLocation() + Fwd * 50.f + FVector(0, 0, 50.f);
	}
	const FBoxSphereBounds B = M->Bounds;
	const float Reach = FMath::Abs(Fwd.X) * B.BoxExtent.X + FMath::Abs(Fwd.Y) * B.BoxExtent.Y + FMath::Abs(Fwd.Z) * B.BoxExtent.Z;
	const bool bCan = Weapon == 0 && L->GetLoadout().bSuppressor;
	return B.Origin + Fwd * (Reach + (bCan ? 16.f : 0.f));      // a suppressor adds ~16 cm
}

void ULabCombatComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	Hurt = FMath::Max(0.f, Hurt - DeltaTime * 0.8f);
	TickMelee(DeltaTime);
	const APawn* P = Cast<APawn>(GetOwner());
	if (bInCover && P && (P->IsLocallyControlled() || P->HasAuthority()))
	{
		KeepCover();
	}
	if (!P || !P->IsLocallyControlled() || !Cast<APlayerController>(P->GetController()))
	{
		return;
	}
	if (!bBound)
	{
		BindInput();
	}
	const int32 W = WeaponInHand();
	if (bTrigger && W != INDEX_NONE && !bDown && !bReloading && GetWorld()->GetTimeSeconds() >= NextShot && (Guns[W].bAuto || !bFiredThisPress))
	{
		FireLocal();
	}
}

void ULabCombatComponent::MapKeys()
{
	// Rafi 2-12: fire, reload and cover as bound in the settings menu
	Context->UnmapAll();
	Context->MapKey(FireAction, FLabSettings::Key(TEXT("k_fire")));
	Context->MapKey(ReloadAction, FLabSettings::Key(TEXT("k_reload")));
	Context->MapKey(CoverAction, FLabSettings::Key(TEXT("k_cover")));
	// Rafi 16-12 (HUD): starting over is Enter held for a second, never by accident; the HUD draws the ring
	UInputTriggerHold* Hold = NewObject<UInputTriggerHold>(Context);
	Hold->HoldTimeThreshold = 1.f;
	Hold->bIsOneShot = true;
	Context->MapKey(RespawnAction, EKeys::Enter).Triggers.Add(Hold);
	Context->MapKey(DodgeAction, FLabSettings::Key(TEXT("k_dodge")));
	Context->MapKey(WhistleAction, FLabSettings::Key(TEXT("k_whistle")));
	Context->MapKey(CarryAction, FLabSettings::Key(TEXT("k_carry")));
	Context->MapKey(LampAction, FLabSettings::Key(TEXT("k_lamp")));
	const APawn* P = Cast<APawn>(GetOwner());
	const APlayerController* PC = P ? Cast<APlayerController>(P->GetController()) : nullptr;
	if (UEnhancedInputLocalPlayerSubsystem* S = PC ? ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()) : nullptr)
	{
		S->RequestRebuildControlMappings();
	}
}

void ULabCombatComponent::BindInput()
{
	APawn* P = Cast<APawn>(GetOwner());
	APlayerController* PC = P ? Cast<APlayerController>(P->GetController()) : nullptr;
	UEnhancedInputComponent* In = P ? Cast<UEnhancedInputComponent>(P->InputComponent) : nullptr;
	if (!PC || !In)
	{
		return;
	}
	bBound = true;
	Context = NewObject<UInputMappingContext>(this, TEXT("IMC_LabCombat"));
	FireAction = NewObject<UInputAction>(this, TEXT("IA_LabFire"));
	ReloadAction = NewObject<UInputAction>(this, TEXT("IA_LabReload"));
	CoverAction = NewObject<UInputAction>(this, TEXT("IA_LabCover"));
	RespawnAction = NewObject<UInputAction>(this, TEXT("IA_LabRespawn"));
	DodgeAction = NewObject<UInputAction>(this, TEXT("IA_LabDodge"));
	WhistleAction = NewObject<UInputAction>(this, TEXT("IA_LabWhistle"));
	CarryAction = NewObject<UInputAction>(this, TEXT("IA_LabCarry"));
	LampAction = NewObject<UInputAction>(this, TEXT("IA_LabLamp"));
	MapKeys();
	FLabSettings::OnChanged.AddWeakLambda(this, [this]() { MapKeys(); });
	In->BindAction(RespawnAction, ETriggerEvent::Triggered, this, &ULabCombatComponent::RequestRespawn);
	In->BindAction(CoverAction, ETriggerEvent::Started, this, &ULabCombatComponent::ToggleCover);
	In->BindAction(FireAction, ETriggerEvent::Started, this, &ULabCombatComponent::TriggerDown);
	In->BindAction(FireAction, ETriggerEvent::Completed, this, &ULabCombatComponent::TriggerUp);
	In->BindAction(ReloadAction, ETriggerEvent::Started, this, &ULabCombatComponent::Reload);
	In->BindAction(DodgeAction, ETriggerEvent::Started, this, &ULabCombatComponent::DodgeLocal);
	In->BindAction(WhistleAction, ETriggerEvent::Started, this, &ULabCombatComponent::WhistleLocal);
	In->BindAction(CarryAction, ETriggerEvent::Started, this, &ULabCombatComponent::CarryLocal);
	In->BindAction(LampAction, ETriggerEvent::Started, this, &ULabCombatComponent::LampLocal);
	if (UEnhancedInputLocalPlayerSubsystem* S = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
	{
		S->AddMappingContext(Context, 2);
	}
	float CoverAfter = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabCover="), CoverAfter))
	{
		TWeakObjectPtr<ULabCombatComponent> Self(this);
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self](float)
		{
			APawn* P = Self.IsValid() ? Cast<APawn>(Self->GetOwner()) : nullptr;
			if (!P)
			{
				return false;
			}
			// test: first stand 1 m beside the nearest parked car, facing it (a car is the typical cover in the street)
			AActor* Best = nullptr;
			float BestD = 1e12f;
			for (TActorIterator<AStaticMeshActor> It(P->GetWorld()); It; ++It)
			{
				const UStaticMesh* M = It->GetStaticMeshComponent()->GetStaticMesh();
				const float D = FVector::DistSquared(It->GetActorLocation(), P->GetActorLocation());
				if (M && M->GetName().EndsWith(TEXT("_full")) && D < BestD)
				{
					Best = *It;
					BestD = D;
				}
			}
			if (Best)
			{
				const FVector Side = Best->GetActorRightVector() * (FVector::DotProduct(P->GetActorLocation() - Best->GetActorLocation(), Best->GetActorRightVector()) > 0.f ? 1.f : -1.f);
				const FVector At = Best->GetActorLocation() + Side * 200.f;
				P->SetActorLocation(FVector(At.X, At.Y, P->GetActorLocation().Z), false, nullptr, ETeleportType::TeleportPhysics);
				P->GetController()->SetControlRotation((-Side).Rotation() + FRotator(-10.f, 0.f, 0.f));
			}
			FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self](float)
			{
				if (Self.IsValid()) Self->ToggleCover();
				return false;
			}), 1.f);
			return false;
		}), CoverAfter);
	}
	float WalkerAt = 0.f;      // test: -LabShootWalker=S shoots at the nearest passer-by after S seconds
	if (FParse::Value(FCommandLine::Get(), TEXT("LabShootWalker="), WalkerAt))
	{
		TWeakObjectPtr<ULabCombatComponent> Self(this);
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self](float)
		{
			APawn* P = Self.IsValid() ? Cast<APawn>(Self->GetOwner()) : nullptr;
			if (!P)
			{
				return false;
			}
			USkeletalMeshComponent* Best = nullptr;
			float BestD = 8000.f;
			for (TActorIterator<AActor> It(P->GetWorld()); It; ++It)
			{
				if (!It->Tags.Contains(FName("leven")))
				{
					continue;
				}
				for (USkeletalMeshComponent* S : TInlineComponentArray<USkeletalMeshComponent*>(*It))
				{
					const float D = FVector::Dist(S->GetComponentLocation(), P->GetActorLocation());
					if (S->GetName() == TEXT("Body") && D < BestD)
					{
						Best = S;
						BestD = D;
					}
				}
			}
			if (Best)
			{
				const FVector Eye = P->GetPawnViewLocation();
				const FVector Target = Best->GetSocketLocation(TEXT("spine_03"));
				P->GetController()->SetControlRotation((Target - Eye).Rotation());
				UE_LOG(LogTemp, Warning, TEXT("[lab] test: shooting at %s (%.0f m), collision %s"), *Best->GetOwner()->GetName(), BestD / 100.f,
				       *Best->GetCollisionProfileName().ToString());
				Self->Fire(0, Eye, (Target - Eye).GetSafeNormal());
			}
			return false;
		}), WalkerAt);
	}
	// -LabFire=S: hold the trigger for 1.5 s after S seconds (test runs); -LabFire=S -LabReload: reload 3 s later
	float FireAfter = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabFire="), FireAfter))
	{
		TWeakObjectPtr<ULabCombatComponent> Self(this);
		float Pitch = 0.f;     // -LabPitch=-20: look that far down first (to see the bullet holes)
		if (FParse::Value(FCommandLine::Get(), TEXT("LabPitch="), Pitch))
		{
			FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self, Pitch](float)
			{
				APawn* P = Self.IsValid() ? Cast<APawn>(Self->GetOwner()) : nullptr;
				if (P && P->GetController())
				{
					P->GetController()->SetControlRotation(FRotator(Pitch, P->GetControlRotation().Yaw, 0.f));
				}
				return false;
			}), FireAfter - 2.f);
		}
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self](float)
		{
			if (Self.IsValid()) Self->TriggerDown();
			return false;
		}), FireAfter);
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self](float)
		{
			if (Self.IsValid()) Self->TriggerUp();
			return false;
		}), FireAfter + 1.5f);
		if (FParse::Param(FCommandLine::Get(), TEXT("LabReload")))
		{
			FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self](float)
			{
				if (Self.IsValid()) Self->Reload();
				return false;
			}), FireAfter + 3.f);
		}
	}
}

void ULabCombatComponent::LampLocal()
{
	// the torch in the hand: the left mouse button or its own key switches it (Rafi 26-12)
	if (ULabPlayerComponent* L = GetOwner()->FindComponentByClass<ULabPlayerComponent>(); L && L->GetGearInHand() == 2)
	{
		L->SetLamp(!L->IsLampOn());
	}
}

void ULabCombatComponent::TriggerDown()
{
	if (WeaponInHand() == INDEX_NONE)
	{
		const ULabPlayerComponent* L = GetOwner()->FindComponentByClass<ULabPlayerComponent>();
		L && L->GetGearInHand() == 2 ? LampLocal() : Punch();      // Rafi 13-12: empty hands, a fist; 26-12: the torch goes on and off
		return;
	}
	bTrigger = true;
	bFiredThisPress = false;
}

void ULabCombatComponent::FireLocal()
{
	const int32 W = WeaponInHand();
	const FGun& G = Guns[W];
	bFiredThisPress = true;
	NextShot = GetWorld()->GetTimeSeconds() + G.Interval;
	if (Mag[W] <= 0)
	{
		UGameplayStatics::PlaySoundAtLocation(this, DrySound, Muzzle(W), 0.6f);
		NextShot += 0.25f;
		if (Reserve[W] > 0)
		{
			Reload();
		}
		return;
	}
	APawn* P = Cast<APawn>(GetOwner());
	APlayerController* PC = Cast<APlayerController>(P->GetController());
	FVector Eye;
	FRotator View;
	PC->GetPlayerViewPoint(Eye, View);
	const FVector From = Muzzle(W);
	PlayShotFx(W, From, From, FVector::ZeroVector, 0, true);   // flash and bang now; the hit comes from the server
	if (ULabPlayerComponent* LK = GetOwner()->FindComponentByClass<ULabPlayerComponent>())
	{
		LK->Kick(W == 1 ? 1.f : 0.6f);
		LK->NoteShot();
	}
	// recoil: the view kicks up and a little sideways
	PC->SetControlRotation(PC->GetControlRotation() + FRotator(G.Recoil * FMath::FRandRange(0.8f, 1.2f), G.Recoil * FMath::FRandRange(-0.35f, 0.35f), 0.f));
	ServerFire(W, Eye, View.Vector());
	if (GetOwnerRole() < ROLE_Authority)
	{
		--Mag[W];              // shown at once; the server's count replicates back
	}
}

void ULabCombatComponent::ServerFire_Implementation(int32 Weapon, FVector_NetQuantize Start, FVector_NetQuantizeNormal Dir)
{
	// trust boundary: only the gun in the hand, at its own rate, from near the player
	const float Now = GetWorld()->GetTimeSeconds();
	if (Weapon != WeaponInHand() || bDown || bReloading || Now < ServerNextShot
		|| FVector::Dist(Start, GetOwner()->GetActorLocation()) > 800.f)
	{
		return;
	}
	ServerNextShot = Now + Guns[Weapon].Interval * 0.8f;   // a little slack for network jitter
	Fire(Weapon, Start, Dir);
}

void ULabCombatComponent::Fire(int32 Weapon, const FVector& Start, const FVector& InDir)
{
	if (!Mag.IsValidIndex(Weapon) || Mag[Weapon] <= 0)
	{
		return;
	}
	--Mag[Weapon];
	const FGun& G = Guns[Weapon];
	const ULabPlayerComponent* L = GetOwner()->FindComponentByClass<ULabPlayerComponent>();
	const float Spread = L && L->IsAiming() ? G.AimSpread : G.HipSpread;
	const FVector Dir = FMath::VRandCone(InDir.GetSafeNormal(), FMath::DegreesToRadians(Spread));
	FCollisionQueryParams Q(TEXT("LabShot"), false, GetOwner());
	if (L && L->GetBody())
	{
		Q.AddIgnoredActor(L->GetBody());
	}
	// Rafi 14-12 ("schieten op een muur doet niets"): in the Wereld a PCG volume round the streets caught every bullet
	// (invisible, at 0 m when you stand in it); no volume (PCG, post-process, blocking) stops a bullet
	// (no walk over every volume per shot: a trace that lands on one ignores it and goes on)
	// what the view points at, then the bullet's real path from the muzzle to that point
	// by object type: the visibility channel passed straight through the players' capsules (30-11)
	FCollisionObjectQueryParams Obj;
	Obj.AddObjectTypesToQuery(ECC_WorldStatic);
	Obj.AddObjectTypesToQuery(ECC_WorldDynamic);
	Obj.AddObjectTypesToQuery(ECC_Pawn);
	Obj.AddObjectTypesToQuery(ECC_PhysicsBody);
	Obj.AddObjectTypesToQuery(ECC_Vehicle);
	auto Trace = [this, &Obj, &Q](FHitResult& Out, const FVector& A, const FVector& B)
	{
		for (int32 i = 0; i < 4; ++i)
		{
			if (!GetWorld()->LineTraceSingleByObjectType(Out, A, B, Obj, Q))
			{
				return false;
			}
			if (!Cast<AVolume>(Out.GetActor()))
			{
				return true;
			}
			Q.AddIgnoredActor(Out.GetActor());
		}
		return false;
	};
	FHitResult H;
	FVector Target = Start + Dir * Range;
	if (Trace(H, Start, Target))
	{
		Target = H.ImpactPoint;
	}
	const FVector From = Muzzle(Weapon);
	const FVector Path = (Target - From).GetSafeNormal();
	const bool bHit = Trace(H, From, Target + Path * 10.f);
	uint8 Surface = 0;
	static int32 Logged = 0;
	if (Logged++ < 12)
	{
		UE_LOG(LogTemp, Warning, TEXT("[lab] shot %d: hit %s (%s) at %.0f m"), Weapon, bHit && H.GetActor() ? *H.GetActor()->GetName() : TEXT("-"),
			bHit && H.GetComponent() ? *H.GetComponent()->GetName() : TEXT("-"), bHit ? H.Distance / 100.f : 0.f);
	}
	if (bHit)
	{
		AActor* A = H.GetActor();
		ULabCombatComponent* Victim = A ? A->FindComponentByClass<ULabCombatComponent>() : nullptr;
		if (!Victim && A && A->GetOwner())
		{
			Victim = A->GetOwner()->FindComponentByClass<ULabCombatComponent>();   // the MetaHuman body of a player
		}
		Surface = Victim || Cast<USkeletalMeshComponent>(H.GetComponent()) ? 2 : SurfaceOf(H, Path);
		if (Victim && Victim != this)
		{
			// shortcut: head = the top 25 cm of the capsule; per-bone hits once the bodies get hit boxes (M2 step 3)
			const ACharacter* VC = Cast<ACharacter>(Victim->GetOwner());
			const float Top = VC ? VC->GetActorLocation().Z + VC->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 1e9f;
			Victim->ApplyHit(G.Damage, H.ImpactPoint.Z > Top - 25.f, Path, GetOwner());
		}
		if (UPrimitiveComponent* C = H.GetComponent(); C && C->IsSimulatingPhysics())
		{
			C->AddImpulseAtLocation(Path * 4000.f, H.ImpactPoint);
		}
	}
	// passers-by have no collision of their own: test the bullet's path against them up to whatever it hit
	if (UPasserbySubsystem* PS = GetWorld()->GetSubsystem<UPasserbySubsystem>())
	{
		FVector At;
		const FVector End = bHit ? H.ImpactPoint : Target;
		if (AActor* Person = PS->RayHitPerson(From, End, At))
		{
			LastHurt = GetWorld()->GetTimeSeconds();
			MulticastPasserbyHit(Person, At, Path);
			MulticastShot(Weapon, From, At, -Path, 2);
			return;
		}
	}
	MulticastShot(Weapon, From, bHit ? H.ImpactPoint : Target, bHit ? H.ImpactNormal : -Path, Surface);
}

void ULabCombatComponent::MulticastShot_Implementation(int32 Weapon, FVector_NetQuantize From, FVector_NetQuantize To, FVector_NetQuantizeNormal Normal, uint8 Surface)
{
	const APawn* P = Cast<APawn>(GetOwner());
	// the shooter already saw the flash and heard the shot (FireLocal)
	PlayShotFx(Weapon, From, To, Normal, Surface, !(P && P->IsLocallyControlled() && Cast<APlayerController>(P->GetController())));
}

void ULabCombatComponent::PlayShotFx(int32 Weapon, const FVector& From, const FVector& To, const FVector& Normal, uint8 Surface, bool bMuzzle)
{
	UWorld* W = GetWorld();
	if (!W || W->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const ULabPlayerComponent* LP = GetOwner()->FindComponentByClass<ULabPlayerComponent>();
	const bool bCan = Weapon == 0 && LP && LP->GetLoadout().bSuppressor;
	if (bMuzzle)
	{
		PlayAction(FireClips[Weapon], 0.7f);
		if (ULabPlayerComponent* LN = GetOwner()->FindComponentByClass<ULabPlayerComponent>())
		{
			LN->NoteShot();            // the others see him bring the gun up when he fires from the hip
		}
		// suppressed: a sharp, much softer crack that carries a third as far, and hardly any flash
		const TArray<TObjectPtr<USoundBase>>& Shots = Weapon == 0 ? RifleShots : PistolShots;
		const TArray<TObjectPtr<USoundBase>>& Tails = Weapon == 0 ? RifleTails : PistolTails;
		USoundBase* Shot = Shots.Num() ? Shots[FMath::RandRange(0, Shots.Num() - 1)].Get() : ShotSounds[Weapon].Get();
		UGameplayStatics::PlaySoundAtLocation(this, Shot, From, FRotator::ZeroRotator, bCan ? 0.3f : 1.f,
			FMath::FRandRange(0.97f, 1.03f) * (bCan ? 1.35f : 1.f), 0.f, bCan ? SuppressedAttenuation.Get() : ShotAttenuation.Get());
		if (!bCan && Tails.Num() && Tails[0])
		{
			// the echo off the canal houses, carrying further than the crack itself
			UGameplayStatics::PlaySoundAtLocation(this, Tails[FMath::RandRange(0, Tails.Num() - 1)], From, FRotator::ZeroRotator, 0.8f,
				1.f, 0.f, ShotAttenuation);
		}
		// flash: a short orange light and a bright star facing the camera, gone after two or three frames
		AActor* O = GetOwner();
		if (!FlashLight)
		{
			FlashLight = NewObject<UPointLightComponent>(O);
			FlashLight->SetIntensityUnits(ELightUnits::Candelas);
			FlashLight->SetAttenuationRadius(700.f);
			FlashLight->SetLightColor(FLinearColor(1.f, 0.6f, 0.3f));
			FlashLight->SetCastShadows(false);
			FlashLight->SetUsingAbsoluteLocation(true);
			FlashLight->RegisterComponent();
		}
		FlashLight->SetIntensity(bCan ? 60.f : Weapon == 0 ? 800.f : 500.f);
		FlashLight->SetWorldLocation(From);
		FlashLight->SetVisibility(true);
		if (FlashMesh && FlashMaterial && !bCan)
		{
			if (!FlashStar)
			{
				FlashStar = NewObject<UStaticMeshComponent>(O);
				FlashStar->SetStaticMesh(FlashMesh);
				FlashStar->SetMaterial(0, FlashMaterial);
				FlashStar->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				FlashStar->SetCastShadow(false);
				FlashStar->SetUsingAbsoluteLocation(true);
				FlashStar->SetUsingAbsoluteRotation(true);
				FlashStar->SetUsingAbsoluteScale(true);
				FlashStar->RegisterComponent();
			}
			FVector Cam = From + FVector(0, 0, 100.f);
			if (APlayerController* PC = W->GetFirstPlayerController())
			{
				FRotator R;
				PC->GetPlayerViewPoint(Cam, R);
			}
			const FMatrix M = FRotationMatrix::MakeFromZ((Cam - From).GetSafeNormal());
			FlashStar->SetWorldTransform(FTransform(FQuat(M.Rotator()) * FQuat(FVector::UpVector, FMath::FRandRange(0.f, PI)), From,
				FVector(Weapon == 0 ? 0.32f : 0.22f)));
			FlashStar->SetVisibility(true);
		}
		TWeakObjectPtr<ULabCombatComponent> Self(this);
		W->GetTimerManager().SetTimer(FlashTimer, FTimerDelegate::CreateLambda([Self]()
		{
			if (!Self.IsValid()) return;
			if (Self->FlashLight) Self->FlashLight->SetVisibility(false);
			if (Self->FlashStar) Self->FlashStar->SetVisibility(false);
		}), 0.05f, false);
	}
	if (Surface == 1 || Surface >= 3)
	{
		USoundBase* Snd = Surface == 3 ? BrickSound.Get() : Surface == 4 ? PlasterSound.Get() : Surface == 5 ? GlassSound.Get() : StoneSound.Get();
		UGameplayStatics::PlaySoundAtLocation(this, Snd ? Snd : StoneSound.Get(), To, Surface == 5 ? 0.8f : 0.6f, FMath::FRandRange(0.9f, 1.1f));
		// dust as in the reference footage: reddish from brick, pale from plaster, grey from stone; glass gives none
		if (Surface != 5)
		{
			SpawnDust(To, Normal, Surface == 3 ? FLinearColor(0.36f, 0.2f, 0.14f) : Surface == 4 ? FLinearColor(0.5f, 0.48f, 0.45f) : FLinearColor(0.42f, 0.4f, 0.37f));
		}
		UMaterialInterface* Mark = Surface == 5 && GlassMaterial ? GlassMaterial.Get() : HoleMaterial.Get();
		const FVector MarkSize = Surface == 5 ? FVector(4.f, 16.f, 16.f) : FVector(5.f, 7.f, 7.f);
		if (Mark)
		{
			// a bullet hole with its chipped ring, ~14 cm across with the chips, for a minute (5 cm was invisible beyond a few metres)
			// Rafi 1-12 "kogelschoten visueel" on cars: on something that moves (a driving car) the hole rides along with it
			FHitResult On;
			FCollisionQueryParams OQ(TEXT("LabHoleOn"), false);
			USceneComponent* Moving = nullptr;
			if (GetWorld()->LineTraceSingleByChannel(On, To + Normal * 5.f, To - Normal * 5.f, ECC_Visibility, OQ) && On.GetComponent()
				&& On.GetComponent()->Mobility == EComponentMobility::Movable)
			{
				Moving = On.GetComponent();
			}
			const FRotator HoleRot = (-Normal).Rotation() + FRotator(0.f, 0.f, FMath::FRandRange(0.f, 360.f));
			UDecalComponent* D = Moving
				? UGameplayStatics::SpawnDecalAttached(Mark, MarkSize, Moving, NAME_None, To, HoleRot, EAttachLocation::KeepWorldPosition, 120.f)
				: UGameplayStatics::SpawnDecalAtLocation(this, Mark, MarkSize, To, HoleRot, 60.f);
			if (D)
			{
				D->SetFadeScreenSize(0.f);
				if (FParse::Param(FCommandLine::Get(), TEXT("LabBigHoles")))
				{
					D->DecalSize = FVector(10.f, 40.f, 40.f);     // test: are decals drawn at all?
				}
			}
			static int32 Logged = 0;
			if (Logged++ < 2)
			{
				UE_LOG(LogTemp, Warning, TEXT("[lab] bullet hole %s at %s normal %s"), D ? TEXT("spawned") : TEXT("FAILED"), *To.ToString(), *Normal.ToString());
			}
		}
	}
	else if (Surface == 2)
	{
		UGameplayStatics::PlaySoundAtLocation(this, FleshSound, To, 0.7f);
	}
}

uint8 ULabCombatComponent::SurfaceOf(const FHitResult& H, const FVector& Path)
{
	UPrimitiveComponent* C = H.GetComponent();
	if (!C)
	{
		return 1;
	}
	// the material under the bullet: a complex trace on just that component gives the face, the face its section
	UMaterialInterface* M = nullptr;
	FHitResult F;
	FCollisionQueryParams CQ(TEXT("LabShotSurface"), true);
	CQ.bReturnFaceIndex = true;
	if (C->LineTraceComponent(F, H.ImpactPoint - Path * 20.f, H.ImpactPoint + Path * 20.f, CQ) && F.FaceIndex >= 0)
	{
		int32 Section = 0;
		M = C->GetMaterialFromCollisionFaceIndex(F.FaceIndex, Section);
	}
	if (!M)
	{
		M = C->GetMaterial(0);
	}
	FString N = M ? M->GetName() + TEXT(" ") + (M->GetMaterial() ? M->GetMaterial()->GetName() : FString()) : FString();
	N += TEXT(" ") + C->GetName();
	N.ToLowerInline();
	auto Has = [&N](std::initializer_list<const TCHAR*> Words)
	{
		for (const TCHAR* Wd : Words)
		{
			if (N.Contains(Wd)) return true;
		}
		return false;
	};
	static int32 Logged = 0;
	if (Logged++ < 12)
	{
		UE_LOG(LogTemp, Warning, TEXT("[lab] surface of %s: %s"), *C->GetName(), *N);
	}
	if (Has({TEXT("glass"), TEXT("glas"), TEXT("window"), TEXT("raam"), TEXT("ruit")}))
	{
		return 5;
	}
	if (Has({TEXT("stucco"), TEXT("plaster"), TEXT("pleister"), TEXT("paint"), TEXT("verf"), TEXT("render")}))
	{
		return 4;
	}
	if (Has({TEXT("brick"), TEXT("baksteen"), TEXT("klinker"), TEXT("gevel"), TEXT("facade")}))
	{
		return 3;
	}
	return 1;
}

void ULabCombatComponent::SpawnDust(const FVector& At, const FVector& Normal, const FLinearColor& Color)
{
	UWorld* W = GetWorld();
	AActor* O = GetOwner();
	if (!W || !O || !DustMaterial || !FlashMesh)
	{
		return;
	}
	FVector Cam = At + Normal * 300.f;
	if (APlayerController* PC = W->GetFirstPlayerController())
	{
		FRotator R;
		PC->GetPlayerViewPoint(Cam, R);
	}
	// a few soft puffs blown out of the hole, growing and fading in about a second
	struct FPuff
	{
		TWeakObjectPtr<UStaticMeshComponent> C;
		TWeakObjectPtr<UMaterialInstanceDynamic> M;
		FVector Vel;
		float Size, Life;
	};
	struct FPuffUse
	{
		FPuff P;
		int32 Slot;
		uint32 Use;
	};
	static constexpr int32 PoolSize = 16;   // 4 puffs a hit, a puff lives <= 1.8 s: 4 hits in flight, older ones are taken over
	static uint32 Uses = 0;
	TArray<FPuffUse> Puffs;
	for (int32 i = 0; i < 4; ++i)
	{
		if (DustPuffs.Num() < PoolSize)
		{
			UStaticMeshComponent* NC = NewObject<UStaticMeshComponent>(O);
			NC->SetStaticMesh(FlashMesh);
			UMaterialInstanceDynamic* NM = UMaterialInstanceDynamic::Create(DustMaterial, NC);
			NC->SetMaterial(0, NM);
			NC->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			NC->SetCastShadow(false);
			NC->SetUsingAbsoluteLocation(true);
			NC->SetUsingAbsoluteRotation(true);
			NC->SetUsingAbsoluteScale(true);
			NC->RegisterComponent();
			DustPuffs.Add(NC);
			DustMids.Add(NM);
			DustUse.Add(0);
		}
		const int32 Slot = DustNext;
		DustNext = (DustNext + 1) % PoolSize;
		UStaticMeshComponent* C = DustPuffs[Slot];
		UMaterialInstanceDynamic* M = DustMids[Slot];
		if (!C || !M)
		{
			continue;
		}
		M->SetVectorParameterValue(TEXT("Color"), Color * FMath::FRandRange(0.85f, 1.1f));
		M->SetScalarParameterValue(TEXT("Opacity"), 0.f);
		C->SetVisibility(true);
		DustUse[Slot] = ++Uses;
		const FVector V = (Normal + FMath::VRand() * 0.45f).GetSafeNormal() * FMath::FRandRange(40.f, 130.f);
		Puffs.Add({{C, M, V, FMath::FRandRange(0.35f, 0.6f), FMath::FRandRange(1.0f, 1.8f)}, Slot, DustUse[Slot]});
	}
	TWeakObjectPtr<ULabCombatComponent> Self(this);
	const FVector Face = (Cam - At).GetSafeNormal();
	auto Age = MakeShared<float>(0.f);
	FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Self, Puffs, At, Face, Age](float Dt)
	{
		*Age += Dt;
		bool bAny = false;
		for (const FPuffUse& U : Puffs)
		{
			const FPuff& P = U.P;
			UStaticMeshComponent* C = P.C.Get();
			if (!C || !Self.IsValid() || !Self->DustUse.IsValidIndex(U.Slot) || Self->DustUse[U.Slot] != U.Use)
			{
				continue;          // gone, or a newer hit took this puff over
			}
			const float T = *Age / P.Life;
			if (T >= 1.f)
			{
				C->SetVisibility(false);
				continue;
			}
			bAny = true;
			const float Slow = (1.f - FMath::Exp(-3.f * *Age)) / 3.f;      // the puff brakes in the air, then sinks a little
			C->SetWorldLocationAndRotation(At + P.Vel * Slow - FVector(0.f, 0.f, 12.f * *Age * *Age), FRotationMatrix::MakeFromZ(Face).Rotator());
			C->SetWorldScale3D(FVector(0.06f + P.Size * FMath::Sqrt(T)));
			if (UMaterialInstanceDynamic* M = P.M.Get())
			{
				M->SetScalarParameterValue(TEXT("Opacity"), 0.9f * FMath::Pow(1.f - T, 1.3f));
			}
		}
		return bAny;
	}));
}

void ULabCombatComponent::Reload()
{
	const int32 W = WeaponInHand();
	if (W == INDEX_NONE || bReloading || bDown || Mag[W] >= Guns[W].MagSize || Reserve[W] <= 0)
	{
		return;
	}
	PlayReloadSounds(W);
	PlayAction(ReloadClips[W], 1.f);
	ServerReload();
}

void ULabCombatComponent::ServerReload_Implementation()
{
	const int32 W = WeaponInHand();
	if (W == INDEX_NONE || bReloading || bDown || Mag[W] >= Guns[W].MagSize || Reserve[W] <= 0)
	{
		return;
	}
	bReloading = true;
	OnRep_Reloading();      // the host sees others reload too (OnRep runs on clients only)
	GetWorld()->GetTimerManager().SetTimer(ReloadTimer, this, &ULabCombatComponent::FinishReload, Guns[W].ReloadTime, false);
}

void ULabCombatComponent::FinishReload()
{
	bReloading = false;
	const int32 W = WeaponInHand();
	if (W == INDEX_NONE)
	{
		return;     // put away during the reload: nothing changes
	}
	const int32 Take = FMath::Min(Guns[W].MagSize - Mag[W], Reserve[W]);
	Mag[W] += Take;
	Reserve[W] -= Take;
}

void ULabCombatComponent::ApplyHit(float Damage, bool bHead, const FVector& Dir, AActor* By)
{
	if (bDown || !GetOwner()->HasAuthority())
	{
		return;
	}
	// guards and police are on one side: their stray shots do not hurt each other (15-12: officers shot their own)
	const APawn* Me = Cast<APawn>(GetOwner());
	const APawn* Shooter = Cast<APawn>(By);
	if (Me && Shooter && !Me->IsPlayerControlled() && !Shooter->IsPlayerControlled())
	{
		return;
	}
	if ((CVarGod.GetValueOnGameThread() || FParse::Param(FCommandLine::Get(), TEXT("LabGod"))) && Cast<APawn>(GetOwner())->IsPlayerControlled())
	{
		ClientHurt(-Dir);       // test: players feel the hit but do not go down (watch the enemies at work)
		return;
	}
	Health = FMath::Max(0.f, Health - Damage * (bHead ? 3.f : 1.f));
	if (ULabCombatComponent* BK = By ? By->FindComponentByClass<ULabCombatComponent>() : nullptr)
	{
		BK->LastHurt = GetWorld()->GetTimeSeconds();
	}
	if (ALabGuardController* G = Me && Health > 0.f ? Cast<ALabGuardController>(Me->GetController()) : nullptr)
	{
		G->Attacked(Cast<APawn>(By));      // shot but still standing: he knows
	}
	UE_LOG(LogTemp, Warning, TEXT("[lab] %s hit by %s for %.0f%s, health %.0f"), *GetOwner()->GetName(), By ? *By->GetName() : TEXT("-"),
		Damage, bHead ? TEXT(" (head)") : TEXT(""), Health);
	ClientHurt(-Dir);
	MulticastFlinch(Dir);
	if (Health <= 0.f)
	{
		DownPush = Dir.GetSafeNormal() * 150.f;
		GoDown();
	}
}

void ULabCombatComponent::HitByVehicle(const FVector& Velocity, AActor* Car, float DownKmh)
{
	if (bDown || !GetOwner()->HasAuthority())
	{
		return;
	}
	const float Kmh = Velocity.Size() * 0.036f;
	UE_LOG(LogTemp, Warning, TEXT("[lab] %s hit by %s at %.0f km/h"), *GetOwner()->GetName(), Car ? *Car->GetName() : TEXT("a car"), Kmh);
	ClientHurt(-Velocity.GetSafeNormal());
	if (Kmh < DownKmh)      // a car at 15-20 km/h knocks an adult over (the Wijk's cars drive about that)
	{
		// creeping: a shove out of the way and a bruise
		Health = FMath::Max(1.f, Health - Kmh);
		if (ACharacter* C = Cast<ACharacter>(GetOwner()))
		{
			C->LaunchCharacter(Velocity * 1.2f + FVector(0.f, 0.f, 150.f), true, true);
		}
		MulticastFlinch(Velocity);
		return;
	}
	// faster: thrown over the bonnet, down at once (badly hurt; a team mate can still help him up)
	const float Left = FMath::Max(30.f, Health - Kmh);
	Health = 0.f;
	DownPush = Velocity * 1.1f + FVector(0.f, 0.f, 250.f + Velocity.Size() * 0.2f);
	GoDown();
	if (!Cast<APawn>(GetOwner())->IsPlayerControlled())
	{
		const ALabCar* C = Cast<ALabCar>(Car);
		GetWorld()->GetTimerManager().SetTimer(ReviveTimer, FTimerDelegate::CreateUObject(this, &ULabCombatComponent::BackUpAfterCar, Left,
			TWeakObjectPtr<APawn>(C ? C->GetDriver() : nullptr)), 8.f, true);
	}
}

void ULabCombatComponent::BackUpAfterCar(float NewHealth, TWeakObjectPtr<APawn> By)
{
	if (bDown && IsHauledBySomeone())
	{
		return;              // the timer comes back
	}
	GetWorld()->GetTimerManager().ClearTimer(ReviveTimer);
	if (!bDown)
	{
		return;
	}
	Health = NewHealth;
	bDown = false;
	OnRep_Down();
	UE_LOG(LogTemp, Warning, TEXT("[lab] %s gets up after the car (health %.0f)"), *GetOwner()->GetName(), Health);
	if (ALabGuardController* G = Cast<ALabGuardController>(Cast<APawn>(GetOwner())->GetController()))
	{
		G->BackUp(By.Get());
	}
}

void ULabCombatComponent::GoDown()
{
	bDown = true;
	bTrigger = false;
	OnRep_Down();
	float After = 0.f;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabReviveAfter="), After) && Cast<APawn>(GetOwner())->IsPlayerControlled())
	{
		FTimerHandle T;     // test: as if a team mate helps him up
		GetWorld()->GetTimerManager().SetTimer(T, FTimerDelegate::CreateWeakLambda(this, [this]() { StartRevive(nullptr); }), After, false);
	}
	if (FParse::Value(FCommandLine::Get(), TEXT("LabRespawnAfter="), After) && Cast<APawn>(GetOwner())->IsPlayerControlled())
	{
		FTimerHandle T;     // test: Enter ("opnieuw beginnen") after a while
		GetWorld()->GetTimerManager().SetTimer(T, FTimerDelegate::CreateWeakLambda(this, [this]() { ServerRespawn(); }), After, false);
	}
}

void ULabCombatComponent::ClientHurt_Implementation(FVector_NetQuantizeNormal Dir)
{
	Hurt = 1.f;
}

FVector ULabCombatComponent::GetDownLocation() const
{
	const ACharacter* C = Cast<ACharacter>(GetOwner());
	return C && bDown ? C->GetMesh()->GetSocketLocation(TEXT("pelvis")) : GetOwner()->GetActorLocation();
}

void ULabCombatComponent::StartRevive(AActor* By)
{
	if (!bDown || bReviving || !GetOwner()->HasAuthority())
	{
		return;
	}
	bReviving = true;
	Reviver = By;
	UE_LOG(LogTemp, Warning, TEXT("[lab] %s is helping %s up"), By ? *By->GetName() : TEXT("-"), *GetOwner()->GetName());
	GetWorld()->GetTimerManager().SetTimer(ReviveTimer, this, &ULabCombatComponent::FinishRevive, 4.f, false);
}

void ULabCombatComponent::FinishRevive()
{
	bReviving = false;
	const AActor* By = Reviver.Get();
	const ULabCombatComponent* K = By ? By->FindComponentByClass<ULabCombatComponent>() : nullptr;
	// the helper must still be there and standing (shot while helping: no luck)
	if (!bDown || (By && (FVector::Dist(By->GetActorLocation(), GetDownLocation()) > 300.f || (K && K->IsDown()))))
	{
		return;
	}
	Health = 30.f;
	bDown = false;
	OnRep_Down();
	UE_LOG(LogTemp, Warning, TEXT("[lab] %s is back up (health %.0f)"), *GetOwner()->GetName(), Health);
}

void ULabCombatComponent::OnRep_Down()
{
	ACharacter* C = Cast<ACharacter>(GetOwner());
	if (!C)
	{
		return;
	}
	USkeletalMeshComponent* M = C->GetMesh();
	if (!bDown)
	{
		if (M->GetAttachParent() == C->GetCapsuleComponent() && !M->IsSimulatingPhysics())
		{
			return;          // standing already
		}
		// back up: the capsule goes to where the body lies, the mannequin back into it, animation takes over again
		const FVector Pelvis = M->GetSocketLocation(TEXT("pelvis"));
		M->SetAllBodiesSimulatePhysics(false);
		M->SetSimulatePhysics(false);
		M->SetCollisionProfileName(MeshProfile.IsNone() ? FName(TEXT("CharacterMesh")) : MeshProfile);
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);     // as in ULabPlayerComponent::BeginPlay
		// stand up ON the ground under the body: trace down from above the pelvis to the street, capsule on top of it
		const float Half = C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		FVector Stand = Pelvis + FVector(0.f, 0.f, Half);
		FHitResult G;
		FCollisionQueryParams GQ(TEXT("LabStandUp"), false, C);
		if (const ULabPlayerComponent* LP = C->FindComponentByClass<ULabPlayerComponent>(); LP && LP->GetBody())
		{
			GQ.AddIgnoredActor(LP->GetBody());
		}
		if (GetWorld()->LineTraceSingleByChannel(G, Pelvis + FVector(0.f, 0.f, 100.f), Pelvis - FVector(0.f, 0.f, 300.f), ECC_Visibility, GQ))
		{
			Stand.Z = G.ImpactPoint.Z + Half + 2.f;
		}
		C->SetActorLocation(Stand, false, nullptr, ETeleportType::TeleportPhysics);
		M->AttachToComponent(C->GetCapsuleComponent(), FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		M->SetRelativeLocationAndRotation(MeshRelLoc, MeshRelRot);
		// Rafi 1-12 "mn charachter resette niet echt, ik lig een soort half": with physics off the bones kept the ragdoll's
		// last pose (the animation never wrote them again); no physics blend, and the animation starts over
		M->SetPhysicsBlendWeight(0.f);
		M->bBlendPhysics = false;
		M->InitAnim(true);
		C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
		return;
	}
	if (M->IsSimulatingPhysics())
	{
		return;
	}
	// down: the (hidden) mannequin goes limp and Pieter, who copies its bones, falls with it
	MeshRelLoc = M->GetRelativeLocation();
	MeshRelRot = M->GetRelativeRotation();
	MeshProfile = M->GetCollisionProfileName();
	C->GetCharacterMovement()->DisableMovement();
	C->GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	M->SetCollisionProfileName(TEXT("Ragdoll"));
	M->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	M->SetAllBodiesSimulatePhysics(true);
	M->SetSimulatePhysics(true);
	M->WakeAllRigidBodies();
	if (!DownPush.IsNearlyZero())
	{
		M->AddImpulseToAllBodiesBelow(DownPush, NAME_None, true);    // velocity change: same for light and heavy bones
	}
	UE_LOG(LogTemp, Warning, TEXT("[lab] %s is down"), *C->GetName());
}

void ULabCombatComponent::PlayAction(UAnimSequenceBase* Clip, float Weight) const
{
	if (ULabPlayerComponent* L = GetOwner()->FindComponentByClass<ULabPlayerComponent>())
	{
		L->PlayAction(Clip, Weight);
	}
}

void ULabCombatComponent::PlayReloadSounds(int32 Weapon)
{
	// the recorded steps at their moments in the reload (rifle 2.2 s, pistol 1.6 s), from the hands
	const TArray<TObjectPtr<USoundBase>>& Steps = Weapon == 0 ? RifleReloadSteps : PistolReloadSteps;
	static const float RifleAt[] = {0.15f, 0.55f, 1.15f, 1.75f};
	static const float PistolAt[] = {0.05f, 0.2f, 0.5f, 0.95f, 1.3f};
	const float* At = Weapon == 0 ? RifleAt : PistolAt;
	if (!Steps.Num() || !Steps[0])
	{
		UGameplayStatics::PlaySoundAtLocation(this, ReloadSounds[Weapon], GetOwner()->GetActorLocation(), 0.8f);
		return;
	}
	for (int32 i = 0; i < Steps.Num(); ++i)
	{
		TWeakObjectPtr<ULabCombatComponent> Self(this);
		TWeakObjectPtr<USoundBase> S(Steps[i]);
		FTimerHandle T;
		GetWorld()->GetTimerManager().SetTimer(T, FTimerDelegate::CreateLambda([Self, S]()
		{
			if (Self.IsValid() && S.IsValid())
			{
				UGameplayStatics::PlaySoundAtLocation(Self.Get(), S.Get(), Self->GetOwner()->GetActorLocation() + FVector(0.f, 0.f, 40.f), 0.9f);
			}
		}), At[i], false);
	}
}

void ULabCombatComponent::OnRep_Reloading()
{
	// the other players see the reload (the reloading player started it himself already)
	const APawn* P = Cast<APawn>(GetOwner());
	const int32 W = WeaponInHand();
	if (bReloading && W != INDEX_NONE && !(P && P->IsLocallyControlled() && Cast<APlayerController>(P->GetController())))
	{
		PlayAction(ReloadClips[W], 1.f);
		PlayReloadSounds(W);
	}
}

void ULabCombatComponent::MulticastFlinch_Implementation(FVector_NetQuantizeNormal Dir)
{
	if (bDown || GetWorld()->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	// hit from the front (bullet travelling against his facing) or from behind
	const bool bFromBehind = FVector::DotProduct(Dir, GetOwner()->GetActorForwardVector()) > 0.f;
	PlayAction(bFromBehind ? BackHit.Get() : FrontHits[FMath::RandRange(0, FrontHits.Num() - 1)].Get(), 0.9f);
}

void ULabCombatComponent::ToggleCover()
{
	ACharacter* C = Cast<ACharacter>(GetOwner());
	if (!C || bDown)
	{
		return;
	}
	if (bInCover)
	{
		LeaveCover();
		return;
	}
	// something upright within 1.5 m where the player looks, at waist height
	const FVector Look = FRotator(0.f, C->GetControlRotation().Yaw, 0.f).Vector();
	const FVector From = C->GetActorLocation();
	FCollisionQueryParams Q(TEXT("LabCover"), false, C);
	if (const ULabPlayerComponent* L = C->FindComponentByClass<ULabPlayerComponent>(); L && L->GetBody())
	{
		Q.AddIgnoredActor(L->GetBody());
	}
	FHitResult H;
	if (!GetWorld()->LineTraceSingleByChannel(H, From, From + Look * 150.f, ECC_Visibility, Q) || FMath::Abs(H.ImpactNormal.Z) > 0.3f)
	{
		UE_LOG(LogTemp, Warning, TEXT("[lab] cover: nothing to hide behind"));
		return;
	}
	const FVector N = FVector(H.ImpactNormal.X, H.ImpactNormal.Y, 0.f).GetSafeNormal();
	// how high is it: from above, down onto it, just behind its face
	const float Feet = From.Z - C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	FHitResult Top;
	const FVector Over = H.ImpactPoint - N * 15.f;
	const float Height = GetWorld()->LineTraceSingleByChannel(Top, FVector(Over.X, Over.Y, Feet + 220.f), FVector(Over.X, Over.Y, Feet), ECC_Visibility, Q)
		? Top.ImpactPoint.Z - Feet : 220.f;
	if (Height < 60.f)
	{
		UE_LOG(LogTemp, Warning, TEXT("[lab] cover: too low (%.0f cm)"), Height);
		return;
	}
	bInCover = true;
	bLowCover = Height < 150.f;      // a car (~145 cm) is low cover: crouch behind it
	CoverNormal = N;
	const FVector At(H.ImpactPoint.X + N.X * 45.f, H.ImpactPoint.Y + N.Y * 45.f, From.Z);
	C->SetActorLocation(At, true);
	LastCoverPos = C->GetActorLocation();
	if (GetOwnerRole() < ROLE_Authority)
	{
		ServerSetCover(true, LastCoverPos, N, bLowCover);
	}
	UE_LOG(LogTemp, Warning, TEXT("[lab] cover: %s, %.0f cm high"), bLowCover ? TEXT("low, crouched") : TEXT("wall"), Height);
}

void ULabCombatComponent::ServerSetCover_Implementation(bool bOn, FVector_NetQuantize At, FVector_NetQuantizeNormal Normal, bool bLow)
{
	bInCover = bOn;
	CoverNormal = Normal;
	bLowCover = bLow;
	if (bOn && FVector::Dist(At, GetOwner()->GetActorLocation()) < 200.f)     // trust boundary: only a short snap
	{
		GetOwner()->SetActorLocation(At, true);
		LastCoverPos = GetOwner()->GetActorLocation();
	}
}

void ULabCombatComponent::LeaveCover()
{
	bInCover = false;
	ULabPlayerComponent* L = GetOwner()->FindComponentByClass<ULabPlayerComponent>();
	if (bCoverCrouched && L)
	{
		L->SetSampleFlag(TEXT("WantsToCrouch"), false);
		Cast<ACharacter>(GetOwner())->UnCrouch();
	}
	bCoverCrouched = false;
	if (GetOwnerRole() < ROLE_Authority)
	{
		ServerSetCover(false, FVector::ZeroVector, FVector::ZeroVector, false);
	}
}

void ULabCombatComponent::KeepCover()
{
	ACharacter* C = Cast<ACharacter>(GetOwner());
	if (!C || bDown)
	{
		bInCover = false;
		return;
	}
	const bool bLocal = C->IsLocallyControlled();
	// walking away from the wall leaves cover
	if (bLocal && FVector::DotProduct(C->GetLastMovementInputVector().GetSafeNormal2D(), CoverNormal) > 0.6f)
	{
		LeaveCover();
		return;
	}
	// along the wall only as far as it goes: past its end, back to the last spot that still had cover
	FCollisionQueryParams Q(TEXT("LabCoverKeep"), false, C);
	if (const ULabPlayerComponent* L = C->FindComponentByClass<ULabPlayerComponent>(); L && L->GetBody())
	{
		Q.AddIgnoredActor(L->GetBody());
	}
	const FVector Pos = C->GetActorLocation();
	const FVector Low = Pos - FVector(0.f, 0.f, C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() * 0.4f);
	if (GetWorld()->LineTraceTestByChannel(Low, Low - CoverNormal * 100.f, ECC_Visibility, Q))
	{
		LastCoverPos = Pos;
	}
	else
	{
		C->SetActorLocation(FVector(LastCoverPos.X, LastCoverPos.Y, Pos.Z));
	}
	// behind something low: crouched, up while aiming over it
	if (bLocal && bLowCover)
	{
		ULabPlayerComponent* L = C->FindComponentByClass<ULabPlayerComponent>();
		const bool bWant = !(L && L->IsAiming());
		if (L && bWant != bCoverCrouched)
		{
			bCoverCrouched = bWant;
			L->SetSampleFlag(TEXT("WantsToCrouch"), bWant);   // the sample's animation state...
			bWant ? C->Crouch() : C->UnCrouch();              // ...and the capsule (its crouch key does both)
		}
	}
}

void ULabCombatComponent::MulticastPasserbyHit_Implementation(AActor* Person, FVector_NetQuantize At, FVector_NetQuantizeNormal Dir)
{
	if (!Person)
	{
		return;
	}
	// the body goes limp (clothes, face and hair follow it through their leader pose) and stops walking: the walk is
	// a Level Sequence moving the actor, the body leaves it by simulating
	for (USkeletalMeshComponent* S : TInlineComponentArray<USkeletalMeshComponent*>(Person))
	{
		if (S->GetName() == TEXT("Body") && !S->IsSimulatingPhysics() && S->GetPhysicsAsset())    // (Ragdoll profile gives it collision)
		{
			S->SetCollisionProfileName(TEXT("Ragdoll"));
			S->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			S->SetAllBodiesSimulatePhysics(true);
			S->SetSimulatePhysics(true);
			S->WakeAllRigidBodies();
			S->AddImpulseAtLocation(Dir * 3000.f, At);
		}
	}
	UE_LOG(LogTemp, Warning, TEXT("[lab] passer-by %s shot"), *Person->GetName());
}

void ULabCombatComponent::RequestRespawn()
{
	// Enter while down, or "Opnieuw beginnen" in the pause menu
	ServerRespawn();
}

void ULabCombatComponent::ServerRespawn_Implementation()
{
	ACharacter* C = Cast<ACharacter>(GetOwner());
	if (!C)
	{
		return;
	}
	GetWorld()->GetTimerManager().ClearTimer(ReviveTimer);
	bReviving = false;
	Health = 100.f;
	for (int32 W = 0; W < Mag.Num(); ++W)
	{
		Mag[W] = Guns[W].MagSize;
		Reserve[W] = Guns[W].Spare;
	}
	if (bDown)
	{
		bDown = false;
		OnRep_Down();                    // stand up (the mannequin back in the capsule)
	}
	// back at the start point (the first PlayerStart; a little to the side per player like at the start of the game)
	FVector At = C->GetActorLocation();
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (It->GetClass()->GetName() == TEXT("PlayerStart"))
		{
			// a free spot beside it: the start in the base is right by a wall, and inside it you hang in the air
			At = It->GetActorLocation();
			for (int32 Try = 0; Try < 8; ++Try)
			{
				const FVector Side = At + It->GetActorRightVector() * FMath::FRandRange(-150.f, 150.f);
				FHitResult Wall;
				FCollisionQueryParams Q(TEXT("LabRespawn"), false, C);
				if (!GetWorld()->EncroachingBlockingGeometry(C, Side, C->GetActorRotation()) && !GetWorld()->LineTraceSingleByChannel(Wall, At, Side, ECC_Visibility, Q))
				{
					At = Side;
					break;
				}
			}
			break;
		}
	}
	C->SetActorLocation(At, false, nullptr, ETeleportType::TeleportPhysics);
	UE_LOG(LogTemp, Warning, TEXT("[lab] %s starts again at %s"), *C->GetName(), *At.ToString());
	if (FParse::Param(FCommandLine::Get(), TEXT("LabDebugDown")))
	{
		FTimerHandle T;
		GetWorld()->GetTimerManager().SetTimer(T, FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			const ACharacter* Ch = Cast<ACharacter>(GetOwner());
			const USkeletalMeshComponent* M = Ch->GetMesh();
			const ULabPlayerComponent* LP = Ch->FindComponentByClass<ULabPlayerComponent>();
			const USkeletalMeshComponent* V = LP ? LP->GetVisible() : nullptr;
			UE_LOG(LogTemp, Warning, TEXT("[down] driver sim %d blend %.2f parent %s pelvis %s | visible %s sim %d pelvis %s | actor %s"),
				M->IsSimulatingPhysics(), M->Bodies.Num() ? M->Bodies[0]->PhysicsBlendWeight : -1.f, M->GetAttachParent() ? *M->GetAttachParent()->GetName() : TEXT("-"),
				*M->GetSocketLocation(TEXT("pelvis")).ToString(), V ? *V->GetName() : TEXT("-"), V ? V->IsSimulatingPhysics() : -1,
				V ? *V->GetSocketLocation(TEXT("pelvis")).ToString() : TEXT("-"), *Ch->GetActorLocation().ToString());
		}), 3.f, false);
	}
}

void ULabCombatComponent::RequestEnemies()
{
	ServerEnemies();
}

void ULabCombatComponent::ServerEnemies_Implementation()
{
	if (ALabGameMode* GM = GetWorld()->GetAuthGameMode<ALabGameMode>())
	{
		const APawn* P = Cast<APawn>(GetOwner());
		// ahead of where he looks, on his level (the spawn adjusts if something stands there)
		// not straight ahead in the open: 45-60 m away, 35 degrees to one side (Rafi 30-11: "je maakt geen kans")
		const FRotator Yaw(0.f, P->GetControlRotation().Yaw + (FMath::RandBool() ? 35.f : -35.f), 0.f);
		GM->SpawnEnemies(FTransform(Yaw, P->GetActorLocation() + Yaw.Vector() * 2000.f + FVector(0.f, 0.f, 10.f)), 4);
	}
}
