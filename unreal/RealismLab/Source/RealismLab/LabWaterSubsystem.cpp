#include "LabWaterSubsystem.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"

TStatId ULabWaterSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(ULabWaterSubsystem, STATGROUP_Tickables);
}

void ULabWaterSubsystem::Tick(float DeltaTime)
{
	UWorld* W = GetWorld();
	if (!W || W->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	Time += DeltaTime;
	if (!bGathered)
	{
		if (Time < 1.f)
		{
			return;
		}
		bGathered = true;
		for (TActorIterator<AStaticMeshActor> It(W); It; ++It)
		{
			UStaticMeshComponent* C = It->GetStaticMeshComponent();
			const UStaticMesh* M = C ? C->GetStaticMesh() : nullptr;
			if (!It->Tags.Contains(FName("leven")) || !M || !M->GetPathName().Contains(TEXT("/Life/Boats/")))
			{
				continue;
			}
			C->SetMobility(EComponentMobility::Movable);
			FBoat B;
			B.Actor = *It;
			B.Rest = It->GetActorTransform();
			B.Phase = FMath::FRandRange(0.f, 2.f * PI);
			B.Size = FMath::Max(1.f, C->Bounds.BoxExtent.X / 250.f);       // ~5 m boats as the reference
			Boats.Add(B);
		}
		UE_LOG(LogTemp, Warning, TEXT("[lab] water: %d moored boats rocking"), Boats.Num());
	}
	for (const FBoat& B : Boats)
	{
		AStaticMeshActor* A = B.Actor.Get();
		if (!A)
		{
			continue;
		}
		// swell of ~5 s, 2-3 cm up and down; roll ~1.5 degrees, pitch less, slower
		const float T = Time + B.Phase;
		const float Rise = 2.5f / B.Size * FMath::Sin(T * 1.25f);
		const float Roll = 1.5f / B.Size * FMath::Sin(T * 0.9f + 1.3f);
		const float Pitch = 0.6f / B.Size * FMath::Sin(T * 0.7f + 0.4f);
		const FQuat Q = B.Rest.GetRotation() * FRotator(Pitch, 0.f, Roll).Quaternion();
		A->SetActorLocationAndRotation(B.Rest.GetLocation() + FVector(0.f, 0.f, Rise), Q);
	}
}
