#include "LabEnemyController.h"

#include "EngineUtils.h"
#include "Engine/OverlapResult.h"
#include "Components/StaticMeshComponent.h"
#include "PhysicsEngine/BodySetup.h"
#include "GameFramework/Character.h"
#include "LabCombatComponent.h"
#include "LabPlayerComponent.h"
#include "Components/CapsuleComponent.h"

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
		L->ToggleGear(Weapon);  // the gun in the hands from the start (set before possession: police the pistol)
	}
	if (ACharacter* C = Cast<ACharacter>(InPawn))
	{
		// far away the hidden mannequin (motion matching) may update less often; the body copies it
		C->GetMesh()->bEnableUpdateRateOptimizations = true;
	}
}

void ALabEnemyController::SearchAlong(const TArray<FVector>& Points)
{
	SearchPath = Points;
	bHasLastSeen = false;            // the next tick without a target takes the first point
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

bool ALabEnemyController::SafeToWalk(const FVector& Dir) const
{
	// Rafi 30-11: enemies followed a player into the canal. Look 80 cm ahead: is there ground no more than ~45 cm below
	// the feet (a kerb, a step)? A quay edge drops 1-2 m to the water.
	const ACharacter* Me = Cast<ACharacter>(GetPawn());
	if (!Me)
	{
		return false;
	}
	const float Feet = Me->GetActorLocation().Z - Me->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Ahead = Me->GetActorLocation() + Dir.GetSafeNormal2D() * 80.f;
	FCollisionQueryParams Q(TEXT("LabEnemyStep"), false, Me);
	FHitResult H;
	return GetWorld()->LineTraceSingleByChannel(H, Ahead + FVector(0.f, 0.f, 50.f), FVector(Ahead.X, Ahead.Y, Feet - 120.f), ECC_Visibility, Q)
		&& H.ImpactPoint.Z > Feet - 45.f;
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
	// Rafi 30-11: "vijanden schoten je neer voordat de game was ingeladen": they wait 15 s after the game began
	if (Now < 15.f)
	{
		return;
	}
	FVector Aim;
	APawn* T = nullptr;
	if (Now >= NextLook)
	{
		NextLook = Now + 0.25f;          // looking around 4x a second is plenty
		T = FindTarget(Aim);
		if (!T && bInCover && Target.IsValid() && Now - LastSight < 6.f)
		{
			T = Target.Get();         // crouched behind cover he cannot see him, but knows he is still there
			Aim = T->GetActorLocation() + FVector(0.f, 0.f, 30.f);
		}
		else if (T)
		{
			LastSight = Now;
		}
		Target = T;
		if (T)
		{
			LastSeen = Aim;
			bHasLastSeen = true;
			if (SeenSince < 0.f)
			{
				SeenSince = Now;
				SearchPath.Reset();      // found him: the search is over
				if (!Shout.IsEmpty())
				{
					if (ULabPlayerComponent* TL = T->FindComponentByClass<ULabPlayerComponent>())
					{
						TL->ClientNotice(Shout);
					}
				}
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
				if (SafeToWalk(To))
				{
					Me->AddMovementInput(FVector(To.X, To.Y, 0.f).GetSafeNormal(), 0.5f);
				}
				else
				{
					bHasLastSeen = false;     // he went where we cannot follow (the canal): wait at the edge
				}
			}
			else
			{
				bHasLastSeen = false;
			}
		}
		if (!bHasLastSeen && SearchPath.Num() > 0)
		{
			LastSeen = SearchPath[0];      // on to the next point of the search
			SearchPath.RemoveAt(0);
			bHasLastSeen = true;
		}
		return;
	}
	SetFocus(T);
	const FVector Chest = T->GetActorLocation() + FVector(0.f, 0.f, 30.f);
	const float Dist = FVector::Dist(Me->GetActorLocation(), Chest);
	// cover: once shot at (or after 2 s in a fight), look for something to hide behind, and again when it no longer hides him
	const bool bHit = LastHealth >= 0.f && K->GetHealth() < LastHealth;
	LastHealth = K->GetHealth();
	if (Now >= NextCoverLook && (bHit || Now - SeenSince > 2.f) && (!bHasCover || !IsCovered(CoverAt, Chest)))
	{
		NextCoverLook = Now + 3.f;
		bHasCover = FindCover(Chest, CoverAt);
		bInCover = false;
	}
	if (bHasCover && !bInCover)
	{
		const FVector To = CoverAt - Me->GetActorLocation();
		if (To.Size2D() > 60.f)
		{
			SetCrouched(false);
			if (!SafeToWalk(To))
			{
				bHasCover = false;     // the way there goes over an edge
				return;
			}
			Me->AddMovementInput(FVector(To.X, To.Y, 0.f).GetSafeNormal(), 1.f);    // run for it, no shooting
			return;
		}
		bInCover = true;
		bPeeking = false;
		PhaseUntil = Now + FMath::FRandRange(1.f, 2.f);
	}
	if (bInCover)
	{
		// down a while (reload there), then up to fire a burst or two
		if (Now >= PhaseUntil)
		{
			bPeeking = !bPeeking;
			PhaseUntil = Now + (bPeeking ? FMath::FRandRange(1.5f, 2.5f) : FMath::FRandRange(1.5f, 3.f));
		}
		SetCrouched(!bPeeking);
		if (!bPeeking)
		{
			if (K->GetMag() < 10)
			{
				K->Reload();
			}
			return;
		}
	}
	else if (Dist > HoldRange)
	{
		if (SafeToWalk(Chest - Me->GetActorLocation()))
		{
			Me->AddMovementInput((Chest - Me->GetActorLocation()).GetSafeNormal2D(), 0.4f);    // closing in at a walk
		}
	}
	if (K->GetMag() == 0)
	{
		K->Reload();
		return;
	}
	if (Now < NextShot || Now - SeenSince < ReactTime || K->IsReloading())       // ~1.3 s to react after spotting someone
	{
		return;
	}
	// bursts of 3-5 rounds, a pause between; the miss grows with distance and shrinks the longer he has you in sight
	// (first burst ~2.4 m off at 40 m, after 4 s ~0.8 m; 30-11: three hits in one burst felt unfair)
	if (BurstLeft <= 0)
	{
		BurstLeft = Weapon == 1 ? FMath::RandRange(1, 2) : FMath::RandRange(3, 5);   // a pistol: one or two aimed shots
	}
	const FVector Eye = Me->GetPawnViewLocation();
	const float Settle = FMath::Clamp((Now - SeenSince) / 4.f, 0.f, 1.f);
	const FVector Miss = FMath::VRand() * FMath::FRandRange(0.f, FMath::Lerp(0.06f, 0.02f, Settle) * Dist);
	K->Fire(Weapon, Eye, (Chest + Miss - Eye).GetSafeNormal());
	--BurstLeft;
	NextShot = Now + (BurstLeft > 0 ? (Weapon == 1 ? 0.4f : 0.12f) : FMath::FRandRange(0.8f, 1.6f));
}

bool ALabEnemyController::IsCovered(const FVector& At, const FVector& Threat) const
{
	// crouched chest height (~70 cm above the feet): something solid between it and the threat, close to the spot
	const APawn* Me = GetPawn();
	const float Feet = At.Z - Cast<ACharacter>(Me)->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Low(At.X, At.Y, Feet + 70.f);
	FCollisionQueryParams Q(TEXT("LabEnemyCover"), false, Me);
	if (const ULabPlayerComponent* L = Me->FindComponentByClass<ULabPlayerComponent>(); L && L->GetBody())
	{
		Q.AddIgnoredActor(L->GetBody());
	}
	// what stops bullets (ULabCombatComponent::Fire traces by object type) is what gives cover; the visibility
	// channel went through the parked cars (30-11: no cover was ever found)
	FCollisionObjectQueryParams Obj;
	Obj.AddObjectTypesToQuery(ECC_WorldStatic);
	Obj.AddObjectTypesToQuery(ECC_WorldDynamic);
	Obj.AddObjectTypesToQuery(ECC_PhysicsBody);
	Obj.AddObjectTypesToQuery(ECC_Vehicle);
	FHitResult H;
	return GetWorld()->LineTraceSingleByObjectType(H, Low, Threat, Obj, Q) && H.Distance < 250.f && !Cast<APawn>(H.GetActor());
}

bool ALabEnemyController::FindCover(const FVector& Threat, FVector& Out) const
{
	// the things near him that stop bullets and are man-sized to car-sized (cars, trees, bins, steps): the spot just
	// behind each one, seen from the threat (30-11: sampling directions never landed exactly behind a car or a tree)
	const APawn* Me = GetPawn();
	const FVector Pos = Me->GetActorLocation();
	FCollisionQueryParams Q(TEXT("LabEnemyCover"), false, Me);
	if (const ULabPlayerComponent* L = Me->FindComponentByClass<ULabPlayerComponent>(); L && L->GetBody())
	{
		Q.AddIgnoredActor(L->GetBody());
	}
	FCollisionObjectQueryParams Obj;
	Obj.AddObjectTypesToQuery(ECC_WorldStatic);
	Obj.AddObjectTypesToQuery(ECC_WorldDynamic);
	TArray<FOverlapResult> Near;
	GetWorld()->OverlapMultiByObjectType(Near, Pos, FQuat::Identity, Obj, FCollisionShape::MakeSphere(1500.f), Q);
	const float Feet = Pos.Z - Cast<ACharacter>(Me)->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	float Best = 1e9f;
	int32 NObst = 0, NFree = 0;
	for (const FOverlapResult& O : Near)
	{
		const UPrimitiveComponent* P = O.GetComponent();
		if (!P || Cast<APawn>(O.GetActor()))
		{
			continue;
		}
		// the collision shape, not the drawn one (a tree's crown is 10 m wide, its trunk capsule 50 cm)
		FBoxSphereBounds B = P->Bounds;
		if (UStaticMeshComponent* SM = const_cast<UStaticMeshComponent*>(Cast<UStaticMeshComponent>(P)); SM && SM->GetBodySetup() && SM->GetBodySetup()->AggGeom.GetElementCount() > 0)
		{
			B = FBoxSphereBounds(SM->GetBodySetup()->AggGeom.CalcAABB(SM->GetComponentTransform()));
		}
		const float Size = FMath::Max(B.BoxExtent.X, B.BoxExtent.Y);
		if (Size < 15.f || Size > 400.f || B.BoxExtent.Z < 40.f || B.Origin.Z + B.BoxExtent.Z < Feet + 90.f)
		{
			continue;               // a kerb, a whole house, or something lower than a crouching man (a boat in the canal)
		}
		++NObst;
		const FVector C(B.Origin.X, B.Origin.Y, Pos.Z);
		const FVector Away = (C - Threat).GetSafeNormal2D();
		const float R = FMath::Abs(Away.X) * B.BoxExtent.X + FMath::Abs(Away.Y) * B.BoxExtent.Y;
		const FVector Spot = C + Away * (R + 55.f);
		const float D = FVector::Dist2D(Spot, Pos);
		if (D >= Best || D > 1500.f || FVector::Dist2D(Spot, Threat) < 800.f)
		{
			continue;
		}
		// room to stand there, ground under it, and really hidden
		FHitResult G;
		const bool bBlocked = GetWorld()->OverlapAnyTestByChannel(Spot + FVector(0.f, 0.f, 25.f), FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(30.f, 60.f), Q);
		const bool bGround = GetWorld()->LineTraceSingleByChannel(G, Spot + FVector(0.f, 0.f, 50.f), Spot - FVector(0.f, 0.f, 250.f), ECC_Visibility, Q);
		if (bBlocked || !bGround || FMath::Abs(G.ImpactPoint.Z - Feet) > 40.f)
		{
			static int32 Why = 0;
			if (Why++ < 8)
			{
				UE_LOG(LogTemp, Warning, TEXT("[lab] cover spot behind %s rejected: blocked %d, ground %d (%.0f cm from the feet, hit %s)"),
				       *O.GetActor()->GetName(), bBlocked, bGround, bGround ? G.ImpactPoint.Z - Feet : 0.f, bGround && G.GetActor() ? *G.GetActor()->GetName() : TEXT("-"));
			}
			continue;               // no room, or not on the same street level (the canal)
		}
		++NFree;
		{
			static int32 Dbg = 0;
			if (Dbg++ < 6)
			{
				FHitResult H2;
				FCollisionObjectQueryParams O2;
				O2.AddObjectTypesToQuery(ECC_WorldStatic);
				O2.AddObjectTypesToQuery(ECC_WorldDynamic);
				const bool bH = GetWorld()->LineTraceSingleByObjectType(H2, Spot, Threat, O2, Q);
				UE_LOG(LogTemp, Warning, TEXT("[lab] cover spot behind %s (size %.0f): line to threat hits %s at %.0f cm"), *O.GetActor()->GetName(), Size,
				       bH && H2.GetActor() ? *H2.GetActor()->GetName() : TEXT("nothing"), bH ? H2.Distance : -1.f);
			}
		}
		if (IsCovered(Spot, Threat))
		{
			Best = D;
			Out = Spot;
		}
	}
	UE_LOG(LogTemp, Warning, TEXT("[lab] %s cover search: %d obstacles, %d free spots -> %s"), *Me->GetName(), NObst, NFree,
	       Best < 1e9f ? *FString::Printf(TEXT("%.0f m"), Best / 100.f) : TEXT("none"));
	return Best < 1e9f;
}

void ALabEnemyController::SetCrouched(bool bOn)
{
	ACharacter* C = Cast<ACharacter>(GetPawn());
	if (!C || bOn == bCrouched)
	{
		return;
	}
	bCrouched = bOn;
	if (ULabPlayerComponent* L = C->FindComponentByClass<ULabPlayerComponent>())
	{
		L->SetSampleFlag(TEXT("WantsToCrouch"), bOn);
	}
	bOn ? C->Crouch() : C->UnCrouch();
}
