#pragma once

#include "Subsystems/WorldSubsystem.h"
#include "LabEngineSound.h"
#include "LabTrafficSubsystem.generated.h"

class AStaticMeshActor;
class UMovieScene3DTransformSection;

/**
 * Game M2 (Rafi 29-11: "die moet me gewoon kunnen aanrijden"): the driving cars of the Wijk follow a Level Sequence
 * and simply pass through people. On the server this watches every driving car (StaticMeshActor tagged "leven" with an
 * SM_*_body mesh) and every person with a ULabCombatComponent: a car that reaches someone knocks him over (ragdoll,
 * flung along) above ~12 km/h, or shoves him aside when it creeps.
 * Rafi 1-12 ("reageren op npc's (stoppen)"): every driving car runs on its own clock through the sequence's keys
 * (evaluated here, set after the sequence), and that clock slows to a stop when someone stands in the lane ahead,
 * so it brakes for passers-by and players alike; jumping in front of it at the last moment still gets you hit.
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
		// own clock through the sequence (seconds) and how fast it runs (0 = standing, 1 = driving)
		TWeakObjectPtr<UMovieScene3DTransformSection> Track;
		TArray<TPair<TWeakObjectPtr<AActor>, TWeakObjectPtr<UMovieScene3DTransformSection>>> Wheels;
		double Clock = 0.0;
		float Rate = 1.f;
		bool bWasBlocked = false;
		FLabEngineSound Engine;
	};
	void GatherTracks(class UWorld* W);
	void Place(FCar& C);
	void PostActorTick(UWorld* W, ELevelTick TickType, float DeltaSeconds);
	virtual void Deinitialize() override { FWorldDelegates::OnWorldPostActorTick.Remove(PostTickHandle); Super::Deinitialize(); }
	FDelegateHandle PostTickHandle;
	double TickResolution = 0.0;
	TArray<FCar> Cars;
	bool bGathered = false;
	TMap<TWeakObjectPtr<AActor>, double> Cooldown;     // one knock per person per car pass
};
