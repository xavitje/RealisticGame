#include "LabTrafficSubsystem.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "LabCombatComponent.h"

TStatId ULabTrafficSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(ULabTrafficSubsystem, STATGROUP_Tickables);
}

void ULabTrafficSubsystem::Tick(float DeltaTime)
{
	UWorld* W = GetWorld();
	if (!W || W->GetNetMode() == NM_Client || DeltaTime <= 0.f)
	{
		return;
	}
	if (!bGathered)
	{
		// the cars are in the map from the start (always loaded, M0); gather them once the game has begun
		if (W->GetTimeSeconds() < 1.f)
		{
			return;
		}
		bGathered = true;
		for (TActorIterator<AStaticMeshActor> It(W); It; ++It)
		{
			const UStaticMesh* M = It->GetStaticMeshComponent()->GetStaticMesh();
			if (It->Tags.Contains(FName("leven")) && M && M->GetName().EndsWith(TEXT("_body")))
			{
				FCar C;
				C.Actor = *It;
				C.LocalBox = M->GetBoundingBox().ExpandBy(FVector(30.f, 30.f, 0.f));    // + a person's radius
				C.LastPos = It->GetActorLocation();
				Cars.Add(C);
			}
		}
		UE_LOG(LogTemp, Warning, TEXT("[lab] traffic: %d driving cars"), Cars.Num());
	}
	TArray<TPair<APawn*, ULabCombatComponent*>> People;
	for (TActorIterator<APawn> It(W); It; ++It)
	{
		if (ULabCombatComponent* K = It->FindComponentByClass<ULabCombatComponent>(); K && !K->IsDown())
		{
			People.Emplace(*It, K);
		}
	}
	const double Now = W->GetTimeSeconds();
	// test: -LabCarTest=S puts the first player 15 m in front of a driving car after S seconds (real time)
	static float CarTest = -1.f;
	if (CarTest < 0.f && !FParse::Value(FCommandLine::Get(), TEXT("LabCarTest="), CarTest))
	{
		CarTest = 1e9f;
	}
	if (FPlatformTime::Seconds() - GStartTime > CarTest && Cars.Num() && People.Num() && !Cars[0].LastPos.Equals(Cars[0].Actor->GetActorLocation(), 1.f))
	{
		CarTest = 1e9f;
		for (const TPair<APawn*, ULabCombatComponent*>& P : People)
		{
			if (P.Key->IsPlayerControlled() && Cars[0].Actor.IsValid())
			{
				const AActor* A = Cars[0].Actor.Get();
				const FVector Fwd = (A->GetActorLocation() - Cars[0].LastPos).GetSafeNormal2D();
				P.Key->SetActorLocation(A->GetActorLocation() + Fwd * 1500.f + FVector(0.f, 0.f, 100.f), false, nullptr, ETeleportType::TeleportPhysics);
				if (P.Key->GetController())
				{
					P.Key->GetController()->SetControlRotation((-Fwd).Rotation());   // facing the car
				}
				UE_LOG(LogTemp, Warning, TEXT("[lab] car test: %s placed in front of %s"), *P.Key->GetName(), *A->GetName());
				break;
			}
		}
	}
	for (FCar& C : Cars)
	{
		AStaticMeshActor* A = C.Actor.Get();
		if (!A)
		{
			continue;
		}
		const FVector Pos = A->GetActorLocation();
		const FVector Vel = (Pos - C.LastPos) / DeltaTime;
		C.LastPos = Pos;
		// the sequence jumps back to the start of its lap now and then: ignore teleports
		if (Vel.Size() < 100.f || Vel.Size() > 3000.f)
		{
			continue;
		}
		const FTransform T = A->GetActorTransform();
		for (const TPair<APawn*, ULabCombatComponent*>& P : People)
		{
			const FVector Local = T.InverseTransformPosition(P.Key->GetActorLocation());
			if (!C.LocalBox.ExpandBy(FVector(0.f, 0.f, 90.f)).IsInside(Local))
			{
				continue;
			}
			double& Until = Cooldown.FindOrAdd(P.Key);
			if (Now < Until)
			{
				continue;
			}
			Until = Now + 1.5;
			UE_LOG(LogTemp, Warning, TEXT("[lab] car %s box %s, person at %s (local)"), *A->GetName(), *C.LocalBox.GetExtent().ToString(), *Local.ToString());
			P.Value->HitByVehicle(Vel, A);
		}
	}
}
