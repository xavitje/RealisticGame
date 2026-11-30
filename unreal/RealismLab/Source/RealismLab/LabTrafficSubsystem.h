#pragma once

#include "Subsystems/WorldSubsystem.h"
#include "LabTrafficSubsystem.generated.h"

class AStaticMeshActor;

/**
 * Game M2 (Rafi 29-11: "die moet me gewoon kunnen aanrijden"): the driving cars of the Wijk follow a Level Sequence
 * and simply pass through people. On the server this watches every driving car (StaticMeshActor tagged "leven" with an
 * SM_*_body mesh) and every person with a ULabCombatComponent: a car that reaches someone knocks him over (ragdoll,
 * flung along) above ~12 km/h, or shoves him aside when it creeps.
 */
UCLASS()
class REALISMLAB_API ULabTrafficSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }

private:
	struct FCar
	{
		TWeakObjectPtr<AStaticMeshActor> Actor;
		FBox LocalBox;
		FVector LastPos;
		bool bValid = false;
	};
	TArray<FCar> Cars;
	bool bGathered = false;
	TMap<TWeakObjectPtr<AActor>, double> Cooldown;     // one knock per person per car pass
};
