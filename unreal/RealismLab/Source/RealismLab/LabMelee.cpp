// Heist (Rafi 13-12): fists and stealth on top of ULabCombatComponent: a punch with empty hands (left mouse), a dodge,
// the takedown from behind (both bodies play their clip, the guard goes limp at the end), dragging or carrying a
// knocked-out body (a physics handle on the ragdoll, each machine on its own ragdoll), and a whistle that guards come
// to look at. The clips are Mixamo exports retargeted onto Pieter by tools/unreal/import_melee.py.
#include "Animation/AnimSequenceBase.h"
#include "Components/CapsuleComponent.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "LabBodyAnimInstance.h"
#include "LabCombatComponent.h"
#include "LabHeist.h"
#include "LabPlayerComponent.h"
#include "PhysicsEngine/PhysicsHandleComponent.h"
#include "Sound/SoundBase.h"

namespace
{
	// /Game/Anim/Melee/<file>_Anim_Pieter (tools/unreal/import_melee.py), in ELabBodyClip order
	const TCHAR* ClipNames[] = {TEXT("punch_l"), TEXT("punch_r"), TEXT("hit_face"), TEXT("dodge"), TEXT("takedown"),
	                            TEXT("taken_down"), TEXT("whistle"), TEXT("carry"), TEXT("drag")};
	const TCHAR* SoundNames[] = {TEXT("S_Punch1"), TEXT("S_Punch2"), TEXT("S_Swish"), TEXT("S_BodyFall"), TEXT("S_Whistle"), TEXT("S_Lockpick"),
	                             TEXT("S_ChainGrip"), TEXT("S_ChainCut"), TEXT("S_Kassalade"), TEXT("S_Scanner"), TEXT("S_Eten")};
	static_assert(UE_ARRAY_COUNT(ClipNames) == (int32)ELabBodyClip::Count, "clip names");
	static_assert(UE_ARRAY_COUNT(SoundNames) == (int32)ELabMeleeSound::Count, "sound names");
	constexpr float PunchReach = 140.f;       // fist to chest, capsule centre to centre
	constexpr float PunchDamage = 34.f;       // three hits and a guard is out
	constexpr float PunchImpact = 0.25f;      // s from the start of the swing to the hit
	constexpr float DodgeTime = 0.45f;
	constexpr float DodgeSpeed = 650.f;
	constexpr float TakedownTime = 2.6f;      // the choke hold, then he goes limp
	constexpr float WhistleRange = 1800.f;    // 18 m, through doors and round corners

	float ServerNow(const UWorld* W)
	{
		const AGameStateBase* GS = W->GetGameState();
		return GS ? GS->GetServerWorldTimeSeconds() : W->GetTimeSeconds();
	}
}

void ULabCombatComponent::LoadMelee()
{
	BodyClips.Reset();
	FString Missing;
	for (const TCHAR* N : ClipNames)
	{
		// Interchange names an imported clip <file>_Anim; the retarget adds _Pieter (as /Game/Anim/Swim)
		UAnimSequenceBase* A = LoadObject<UAnimSequenceBase>(nullptr, *FString::Printf(TEXT("/Game/Anim/Melee/%s_Anim_Pieter.%s_Anim_Pieter"), N, N));
		A = A ? A : LoadObject<UAnimSequenceBase>(nullptr, *FString::Printf(TEXT("/Game/Anim/Melee/%s_Pieter.%s_Pieter"), N, N));
		// Rafi 13-12 test: the punch stepped forward (through the guard): every melee clip plays on the spot, the
		// capsule moves the body (dodge: LaunchCharacter)
		if (UAnimSequence* Seq = Cast<UAnimSequence>(A))
		{
			Seq->bForceRootLock = true;
		}
		BodyClips.Add(A);
		if (!A)
		{
			Missing += FString(N) + TEXT(" ");
		}
	}
	MeleeSounds.Reset();
	for (const TCHAR* N : SoundNames)
	{
		MeleeSounds.Add(LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Lab/Fx/%s.%s"), N, N)));
	}
	// pawns must not walk into each other (Rafi 13-12: "zorg dat je niet in een bewaker kan staan")
	if (const ACharacter* C = Cast<ACharacter>(GetOwner()))
	{
		UCapsuleComponent* Cap = C->GetCapsuleComponent();
		UE_LOG(LogTemp, Warning, TEXT("[melee] %s capsule %s, pawn response was %d; clips missing: %s"), *C->GetName(),
			*Cap->GetCollisionProfileName().ToString(), (int32)Cap->GetCollisionResponseToChannel(ECC_Pawn), Missing.IsEmpty() ? TEXT("none") : *Missing);
		Cap->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	}
}

void ULabCombatComponent::MulticastBodyClip_Implementation(uint8 Clip)
{
	if (GetWorld()->GetNetMode() != NM_DedicatedServer)
	{
		PlayBodyClipLocal(Clip);
	}
}

void ULabCombatComponent::PlayBodyClipLocal(uint8 Clip)
{
	const ULabPlayerComponent* L = GetOwner()->FindComponentByClass<ULabPlayerComponent>();
	ULabBodyAnimInstance* A = L && L->GetVisible() ? Cast<ULabBodyAnimInstance>(L->GetVisible()->GetAnimInstance()) : nullptr;
	UAnimSequenceBase* S = BodyClips.IsValidIndex(Clip) ? BodyClips[Clip].Get() : nullptr;
	if (!A || !S)
	{
		return;
	}
	A->PlayBody(S, false);
	const float Len = Clip == (uint8)ELabBodyClip::Takedown || Clip == (uint8)ELabBodyClip::TakenDown ? TakedownTime : S->GetPlayLength();
	BodyClipUntil = GetWorld()->GetTimeSeconds() + FMath::Max(0.2f, Len - 0.15f);
}

void ULabCombatComponent::MulticastSound_Implementation(uint8 Sound, FVector_NetQuantize At)
{
	if (GetWorld()->GetNetMode() != NM_DedicatedServer && MeleeSounds.IsValidIndex(Sound) && MeleeSounds[Sound])
	{
		UGameplayStatics::PlaySoundAtLocation(this, MeleeSounds[Sound], At, Sound == (uint8)ELabMeleeSound::Swish ? 0.35f : 1.f, FMath::FRandRange(0.94f, 1.06f));
	}
}

bool ULabCombatComponent::IsDodging() const
{
	return ServerNow(GetWorld()) < DodgeUntil;
}

bool ULabCombatComponent::IsBusy() const
{
	return ServerNow(GetWorld()) < BusyUntil;
}

// ------------------------------------------------------------------------------------------------------------ punch

void ULabCombatComponent::Punch()
{
	if (bDown || IsBusy() || Hauled)
	{
		return;
	}
	if (GetOwner()->HasAuthority())
	{
		ServerPunch_Implementation();
	}
	else
	{
		ServerPunch();
	}
}

void ULabCombatComponent::ServerPunch_Implementation()
{
	const float Now = GetWorld()->GetTimeSeconds();
	const APawn* Me = Cast<APawn>(GetOwner());
	if (!Me || bDown || IsBusy() || Hauled || Now < NextPunch)
	{
		return;
	}
	NextPunch = Now + (Me->IsPlayerControlled() ? 0.6f : 1.2f);       // a guard swings slower than you
	PunchSide = 1 - PunchSide;
	MulticastBodyClip(PunchSide ? (uint8)ELabBodyClip::PunchR : (uint8)ELabBodyClip::PunchL);
	MulticastSound((uint8)ELabMeleeSound::Swish, Me->GetActorLocation() + FVector(0.f, 0.f, 50.f));
	FTimerHandle T;
	GetWorld()->GetTimerManager().SetTimer(T, this, &ULabCombatComponent::LandPunch, PunchImpact, false);
}

void ULabCombatComponent::LandPunch()
{
	APawn* Me = Cast<APawn>(GetOwner());
	if (!Me || bDown)
	{
		return;
	}
	const FVector P = Me->GetActorLocation();
	const FVector Fwd = Me->GetActorForwardVector().GetSafeNormal2D();
	APawn* Best = nullptr;
	float BestD = PunchReach;
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		const ULabCombatComponent* K = *It != Me ? It->FindComponentByClass<ULabCombatComponent>() : nullptr;
		const FVector To = It->GetActorLocation() - P;
		if (K && !K->IsDown() && To.Size2D() < BestD && FMath::Abs(To.Z) < 100.f && FVector::DotProduct(To.GetSafeNormal2D(), Fwd) > 0.5f)
		{
			Best = *It;
			BestD = To.Size2D();
		}
	}
	ULabCombatComponent* K = Best ? Best->FindComponentByClass<ULabCombatComponent>() : nullptr;
	if (!K)
	{
		return;
	}
	if (K->IsDodging())
	{
		UE_LOG(LogTemp, Warning, TEXT("[melee] %s dodged %s"), *Best->GetName(), *Me->GetName());
		return;
	}
	MulticastSound(PunchSide ? (uint8)ELabMeleeSound::Punch1 : (uint8)ELabMeleeSound::Punch2, Best->GetActorLocation() + FVector(0.f, 0.f, 60.f));
	K->ApplyHit(PunchDamage, false, (Best->GetActorLocation() - P).GetSafeNormal2D(), Me);
	if (ALabGuardController* G = Cast<ALabGuardController>(Best->GetController()))
	{
		G->Attacked(Me);
	}
	if (K->IsDown())
	{
		MulticastSound((uint8)ELabMeleeSound::BodyFall, Best->GetActorLocation());
	}
}

// ------------------------------------------------------------------------------------------------------------ dodge

void ULabCombatComponent::DodgeLocal()
{
	const ACharacter* C = Cast<ACharacter>(GetOwner());
	if (!C || bDown || IsBusy() || Hauled)
	{
		return;
	}
	// the side you steer to, or a step back
	const FVector In = C->GetLastMovementInputVector().GetSafeNormal2D();
	ServerDodge(In.IsNearlyZero() ? -C->GetActorForwardVector().GetSafeNormal2D() : In);
}

void ULabCombatComponent::ServerDodge_Implementation(FVector_NetQuantizeNormal Dir)
{
	ACharacter* C = Cast<ACharacter>(GetOwner());
	const float Now = ServerNow(GetWorld());
	if (!C || bDown || IsBusy() || Hauled || Now < DodgeUntil + 0.3f || !C->GetCharacterMovement()->IsMovingOnGround())
	{
		return;
	}
	DodgeUntil = Now + DodgeTime;
	C->LaunchCharacter(FVector(Dir).GetSafeNormal2D() * DodgeSpeed + FVector(0.f, 0.f, 60.f), true, false);
	MulticastBodyClip((uint8)ELabBodyClip::Dodge);
	MulticastSound((uint8)ELabMeleeSound::Swish, C->GetActorLocation());
}

// ---------------------------------------------------------------------------------------------------------- whistle

void ULabCombatComponent::Whistle()
{
	if (!bDown && !IsBusy())
	{
		ServerWhistle();
	}
}

void ULabCombatComponent::ServerWhistle_Implementation()
{
	const APawn* Me = Cast<APawn>(GetOwner());
	const float Now = GetWorld()->GetTimeSeconds();
	if (!Me || bDown || Now < NextPunch)
	{
		return;
	}
	NextPunch = Now + 2.f;
	const FVector At = Me->GetActorLocation();
	MulticastSound((uint8)ELabMeleeSound::Whistle, At + FVector(0.f, 0.f, 70.f));
	MulticastBodyClip((uint8)ELabBodyClip::Whistle);
	int32 Heard = 0;
	for (TActorIterator<ALabGuardController> G(GetWorld()); G; ++G)
	{
		if (G->GetPawn() && FVector::Dist(G->GetPawn()->GetActorLocation(), At) < WhistleRange)
		{
			Heard += G->HearNoise(At) ? 1 : 0;
		}
	}
	UE_LOG(LogTemp, Warning, TEXT("[melee] %s whistles: %d guard(s) come to look"), *Me->GetName(), Heard);
}

// --------------------------------------------------------------------------------------------------------- takedown

void ULabCombatComponent::StartTakedown(APawn* Victim)
{
	ACharacter* Me = Cast<ACharacter>(GetOwner());
	ULabCombatComponent* VK = Victim ? Victim->FindComponentByClass<ULabCombatComponent>() : nullptr;
	if (!Me || !VK || !Me->HasAuthority() || bDown || IsBusy())
	{
		return;
	}
	const float Now = ServerNow(GetWorld());
	BusyUntil = VK->BusyUntil = Now + TakedownTime;
	TakedownVictim = Victim;
	// he steps in right behind the guard, facing the same way: the arm round the neck
	const FRotator Yaw(0.f, Victim->GetActorRotation().Yaw, 0.f);
	Me->SetActorLocationAndRotation(Victim->GetActorLocation() - Yaw.Vector() * 45.f + FVector(0.f, 0.f, Me->GetActorLocation().Z - Victim->GetActorLocation().Z), Yaw,
	                                false, nullptr, ETeleportType::TeleportPhysics);
	if (APlayerController* PC = Cast<APlayerController>(Me->GetController()))
	{
		PC->ClientSetRotation(Yaw);
	}
	MulticastBodyClip((uint8)ELabBodyClip::Takedown);
	VK->MulticastBodyClip((uint8)ELabBodyClip::TakenDown);
	UE_LOG(LogTemp, Warning, TEXT("[melee] %s takes %s down from behind"), *Me->GetName(), *Victim->GetName());
}

// ------------------------------------------------------------------------------------------------------------- haul

bool ULabCombatComponent::IsHauledBySomeone() const
{
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		const ULabCombatComponent* K = It->FindComponentByClass<ULabCombatComponent>();
		if (K && K->Hauled == GetOwner())
		{
			return true;
		}
	}
	return false;
}

void ULabCombatComponent::StartHaul(APawn* Body, bool bCarry)
{
	ULabCombatComponent* BK = Body ? Body->FindComponentByClass<ULabCombatComponent>() : nullptr;
	if (!GetOwner()->HasAuthority() || bDown || IsBusy() || !BK || !BK->IsDown() || BK->IsHauledBySomeone())
	{
		return;
	}
	Hauled = Body;
	bHaulCarry = bCarry;
	if (ULabPlayerComponent* L = GetOwner()->FindComponentByClass<ULabPlayerComponent>())
	{
		L->ToggleGear(INDEX_NONE);                       // both hands on him
		L->SetSampleFlag(TEXT("WantsToWalk"), true);     // no running with a body
	}
	UE_LOG(LogTemp, Warning, TEXT("[melee] %s %s %s"), *GetOwner()->GetName(), bCarry ? TEXT("carries") : TEXT("drags"), *Body->GetName());
}

void ULabCombatComponent::StopHaul()
{
	if (!Hauled || !GetOwner()->HasAuthority())
	{
		return;
	}
	UE_LOG(LogTemp, Warning, TEXT("[melee] %s lets go of %s"), *GetOwner()->GetName(), *Hauled->GetName());
	MulticastSound((uint8)ELabMeleeSound::BodyFall, Hauled->GetActorLocation());
	Hauled = nullptr;
	if (ULabPlayerComponent* L = GetOwner()->FindComponentByClass<ULabPlayerComponent>())
	{
		L->SetSampleFlag(TEXT("WantsToWalk"), false);
	}
}

void ULabCombatComponent::ServerCarry_Implementation()
{
	// F: over the shoulder (or put him down again); E drags (ULabPlayerComponent::ServerInteract)
	if (Hauled)
	{
		StopHaul();
		return;
	}
	const APawn* Me = Cast<APawn>(GetOwner());
	APawn* Best = nullptr;
	float BestD = 220.f;
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		const ULabCombatComponent* K = *It != Me && !It->IsPlayerControlled() ? It->FindComponentByClass<ULabCombatComponent>() : nullptr;
		if (K && K->IsDown() && FVector::Dist(K->GetDownLocation(), Me->GetActorLocation()) < BestD)
		{
			Best = *It;
			BestD = FVector::Dist(K->GetDownLocation(), Me->GetActorLocation());
		}
	}
	StartHaul(Best, true);
}

// ------------------------------------------------------------------------------------------------------------- tick

void ULabCombatComponent::TickMelee(float DeltaTime)
{
	ACharacter* C = Cast<ACharacter>(GetOwner());
	if (!C)
	{
		return;
	}
	const ULabPlayerComponent* L = C->FindComponentByClass<ULabPlayerComponent>();
	ULabBodyAnimInstance* A = L && L->GetVisible() ? Cast<ULabBodyAnimInstance>(L->GetVisible()->GetAnimInstance()) : nullptr;
	const float Local = GetWorld()->GetTimeSeconds();
	if (BodyClipUntil > 0.f && (Local > BodyClipUntil || bDown) && A)
	{
		A->PlayBody(nullptr);         // back to the walk (or into the ragdoll)
		BodyClipUntil = 0.f;
	}
	// a takedown: both stand still for its length (server and the owning client; BusyUntil is replicated)
	UCharacterMovementComponent* M = C->GetCharacterMovement();
	const bool bBusy = IsBusy() && !bDown;
	if (bBusy && !bFrozeBusy)
	{
		M->DisableMovement();
		bFrozeBusy = true;
	}
	else if (!bBusy && bFrozeBusy)
	{
		bFrozeBusy = false;
		if (!bDown)
		{
			M->SetMovementMode(MOVE_Walking);
		}
	}
	if (C->HasAuthority() && TakedownVictim.IsValid() && !IsBusy())
	{
		APawn* V = TakedownVictim.Get();
		TakedownVictim = nullptr;
		if (ULabCombatComponent* VK = V->FindComponentByClass<ULabCombatComponent>())
		{
			VK->BusyUntil = 0.f;
			VK->ApplyHit(1000.f, false, V->GetActorForwardVector(), C);
			MulticastSound((uint8)ELabMeleeSound::BodyFall, V->GetActorLocation());
		}
	}
	// hauling a body: the handle on this machine pulls its own ragdoll to the hands / shoulder
	ACharacter* B = Cast<ACharacter>(Hauled.Get());
	const ULabCombatComponent* BK = B ? B->FindComponentByClass<ULabCombatComponent>() : nullptr;
	if (C->HasAuthority() && Hauled && (!BK || !BK->IsDown() || bDown))
	{
		StopHaul();
		B = nullptr;
	}
	if (A)
	{
		A->SetUpperLoop(B && BodyClips.IsValidIndex((int32)ELabBodyClip::Drag)
			? BodyClips[bHaulCarry ? (int32)ELabBodyClip::Carry : (int32)ELabBodyClip::Drag].Get() : nullptr);
	}
	if (!B)
	{
		if (Handle && HandleBody.IsValid())
		{
			Handle->ReleaseComponent();
		}
		HandleBody = nullptr;
		return;
	}
	USkeletalMeshComponent* Mesh = B->GetMesh();
	if (!Handle)
	{
		Handle = NewObject<UPhysicsHandleComponent>(C, TEXT("LabHaulHandle"));
		Handle->RegisterComponent();
		Handle->SetLinearStiffness(1500.f);
		Handle->SetLinearDamping(120.f);
		Handle->SetAngularStiffness(1500.f);
		Handle->SetAngularDamping(200.f);
	}
	const FName Bone = bHaulCarry ? FName(TEXT("pelvis")) : FName(TEXT("spine_05"));
	if (HandleBody.Get() != B || Handle->GetGrabbedComponent() != Mesh)
	{
		Handle->ReleaseComponent();
		Mesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);      // he does not shove the one carrying him
		Handle->GrabComponentAtLocationWithRotation(Mesh, Bone, Mesh->GetBoneLocation(Bone), C->GetActorRotation());
		HandleBody = B;
	}
	// carry: his hips on the right shoulder, head down the back; drag: by the collar, behind and low
	const FVector Fwd = C->GetActorForwardVector().GetSafeNormal2D();
	const FVector Right = C->GetActorRightVector().GetSafeNormal2D();
	const FVector Target = bHaulCarry ? C->GetActorLocation() + FVector(0.f, 0.f, 62.f) + Right * 12.f + Fwd * 5.f
	                                  : C->GetActorLocation() - Fwd * 75.f + FVector(0.f, 0.f, -35.f);
	const FRotator Rot = bHaulCarry ? FRotator(0.f, C->GetActorRotation().Yaw + 90.f, 90.f) : C->GetActorRotation();
	Handle->SetTargetLocationAndRotation(Target, Rot);
	if (C->HasAuthority() || C->IsLocallyControlled())
	{
		M->MaxWalkSpeed = FMath::Min(M->MaxWalkSpeed, bHaulCarry ? 170.f : 120.f);
	}
}
