#pragma once

#include "AIController.h"
#include "LabEnemyController.generated.h"

/**
 * Game M2: a simple armed enemy (server only). Looks for the nearest standing player it can see within 45 m, turns to
 * him, aims and fires short bursts that get less accurate with distance; reloads when empty; walks towards the
 * last place it saw a player when it loses sight; stands still when there is nobody. The pawn is BP_LabPlayer with
 * another MetaHuman as body (ALabGameMode, -LabEnemies=N).
 */
UCLASS()
class REALISMLAB_API ALabEnemyController : public AAIController
{
	GENERATED_BODY()

public:
	ALabEnemyController();
	virtual void Tick(float DeltaSeconds) override;

protected:
	virtual void OnPossess(APawn* InPawn) override;

private:
	APawn* FindTarget(FVector& OutAimPoint) const;

	TWeakObjectPtr<APawn> Target;
	FVector LastSeen = FVector::ZeroVector;
	bool bHasLastSeen = false;
	int32 BurstLeft = 0;
	float NextShot = 0.f;
	float NextLook = 0.f;
	float SeenSince = -1.f;      // reaction time: no shot in the first ~0.6 s after spotting someone
};
