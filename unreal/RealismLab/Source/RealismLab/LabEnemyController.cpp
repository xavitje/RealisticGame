#include "LabEnemyController.h"

#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "LabCombatComponent.h"
#include "LabPlayerComponent.h"

namespace
{
	constexpr float SightRange = 4500.f;     // 45 m
	constexpr float HoldRange = 1500.f;      // walks no closer than 15 m
}

ALabEnemyController::ALabEnemyController()
{
	PrimaryActorTick.bCanEverTick = true;
	bWantsPlayerState = false;
}

void ALabEnemyController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);
	if (ULabPlayerComponent* L = InPawn->FindComponentByClass<ULabPlayerComponent>())
	{
		L->ToggleGear(0);       // rifle in the hands from the start
	}
	if (ACharacter* C = Cast<ACharacter>(InPawn))
	{
		// far away the hidden mannequin (motion matching) may update less often; the body copies it
		C->GetMesh()->bEnableUpdateRateOptimizations = true;
	}
}

APawn* ALabEnemyController::FindTarget(FVector& OutAimPoint) const
{
	const APawn* Me = GetPawn();
	const FVector Eye = Me->GetPawnViewLocation();
	APawn* Best = nullptr;
	float BestD = SightRange;
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		APawn* P = *It;
		const ULabCombatComponent* K = P->FindComponentByClass<ULabCombatComponent>();
		if (P == Me || !P->IsPlayerControlled() || !K || K->IsDown())
		{
			continue;
		}
		const FVector Chest = P->GetActorLocation() + FVector(0.f, 0.f, 30.f);
		const float D = FVector::Dist(Eye, Chest);
		if (D >= BestD)
		{
			continue;
		}
		// in sight: nothing between the eyes and his chest (people's MetaHuman bodies do not block)
		FCollisionQueryParams Q(TEXT("LabEnemySight"), false, Me);
		Q.AddIgnoredActor(P);
		if (const ULabPlayerComponent* L = Me->FindComponentByClass<ULabPlayerComponent>(); L && L->GetBody())
		{
			Q.AddIgnoredActor(L->GetBody());
		}
		if (const ULabPlayerComponent* L = P->FindComponentByClass<ULabPlayerComponent>(); L && L->GetBody())
		{
			Q.AddIgnoredActor(L->GetBody());
		}
		if (!GetWorld()->LineTraceTestByChannel(Eye, Chest, ECC_Visibility, Q))
		{
			Best = P;
			BestD = D;
			OutAimPoint = Chest;
		}
	}
	return Best;
}

void ALabEnemyController::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	ACharacter* Me = Cast<ACharacter>(GetPawn());
	ULabCombatComponent* K = Me ? Me->FindComponentByClass<ULabCombatComponent>() : nullptr;
	ULabPlayerComponent* L = Me ? Me->FindComponentByClass<ULabPlayerComponent>() : nullptr;
	if (!K || !L || K->IsDown())
	{
		return;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	FVector Aim;
	APawn* T = nullptr;
	if (Now >= NextLook)
	{
		NextLook = Now + 0.25f;          // looking around 4x a second is plenty
		T = FindTarget(Aim);
		Target = T;
		if (T)
		{
			LastSeen = Aim;
			bHasLastSeen = true;
			if (SeenSince < 0.f)
			{
				SeenSince = Now;
			}
		}
		else
		{
			SeenSince = -1.f;
		}
	}
	T = Target.Get();
	L->SetAimingAI(T != nullptr);
	if (!T)
	{
		ClearFocus(EAIFocusPriority::Gameplay);
		if (bHasLastSeen)
		{
			// lost him: walk to where he was last seen, then wait there
			const FVector To = LastSeen - Me->GetActorLocation();
			if (To.Size2D() > 150.f)
			{
				Me->AddMovementInput(FVector(To.X, To.Y, 0.f).GetSafeNormal(), 0.5f);
			}
			else
			{
				bHasLastSeen = false;
			}
		}
		return;
	}
	SetFocus(T);
	const FVector Chest = T->GetActorLocation() + FVector(0.f, 0.f, 30.f);
	const float Dist = FVector::Dist(Me->GetActorLocation(), Chest);
	if (Dist > HoldRange)
	{
		Me->AddMovementInput((Chest - Me->GetActorLocation()).GetSafeNormal2D(), 0.4f);    // closing in at a walk
	}
	if (K->GetMag() == 0)
	{
		K->Reload();
		return;
	}
	if (Now < NextShot || Now - SeenSince < 0.6f || K->IsReloading())
	{
		return;
	}
	// bursts of 3-5 rounds, a pause between; the miss grows with distance and shrinks the longer he has you in sight
	// (first burst ~2.4 m off at 40 m, after 4 s ~0.8 m; 30-11: three hits in one burst felt unfair)
	if (BurstLeft <= 0)
	{
		BurstLeft = FMath::RandRange(3, 5);
	}
	const FVector Eye = Me->GetPawnViewLocation();
	const float Settle = FMath::Clamp((Now - SeenSince) / 4.f, 0.f, 1.f);
	const FVector Miss = FMath::VRand() * FMath::FRandRange(0.f, FMath::Lerp(0.06f, 0.02f, Settle) * Dist);
	K->Fire(0, Eye, (Chest + Miss - Eye).GetSafeNormal());
	--BurstLeft;
	NextShot = Now + (BurstLeft > 0 ? 0.12f : FMath::FRandRange(0.8f, 1.6f));
}
