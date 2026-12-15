#pragma once

#include "AIController.h"
#include "LabEnemyController.generated.h"

/**
 * Game M2: a simple armed enemy (server only). Looks for the nearest standing player it can see within 45 m, turns to
 * him, aims and fires short bursts that get less accurate with distance; reloads when empty; walks towards the
 * last place it saw a player when it loses sight; stands still when there is nobody. Under fire it looks for cover
 * (something within 9 m that hides it, crouched, from the player), runs there, crouches, and comes up now and then to
 * fire a burst. The pawn is BP_LabPlayer with
 * another MetaHuman as body (ALabGameMode, -LabEnemies=N).
 */
UCLASS()
class REALISMLAB_API ALabEnemyController : public AAIController
{
	GENERATED_BODY()

public:
	ALabEnemyController();
	virtual void Tick(float DeltaSeconds) override;

	/** Heist step 4, police: 1 = the pistol (Dutch police carry a 9 mm, not a rifle); 0 = rifle (M2 test enemies). */
	int32 Weapon = 0;
	/** Seconds from spotting someone to the first shot (police: they shout first). */
	float ReactTime = 1.3f;
	/** Shown to the player he spots (once per sighting), e.g. "Politie! Staan blijven!"; empty: none. */
	FString Shout;
	/** Walk these points in order while nobody is in sight (police: the front door, then where the alarm went off). */
	void SearchAlong(const TArray<FVector>& Points);
	/** Last time he really had a player in sight (world seconds; -100 = never). */
	float LastSightTime() const { return LastSight; }

protected:
	virtual void OnPossess(APawn* InPawn) override;

private:
	APawn* FindTarget(FVector& OutAimPoint) const;
	/** A spot within reach where something stands between Threat and a crouched man; false: none. */
	bool FindCover(const FVector& Threat, FVector& Out) const;
	bool IsCovered(const FVector& At, const FVector& Threat) const;
	void SetCrouched(bool bOn);
	bool SafeToWalk(const FVector& Dir) const;

	TWeakObjectPtr<APawn> Target;
	FVector LastSeen = FVector::ZeroVector;
	bool bHasLastSeen = false;
	TArray<FVector> SearchPath;     // next points after LastSeen
	int32 BurstLeft = 0;
	float NextShot = 0.f;
	float NextLook = 0.f;
	float SeenSince = -1.f;      // reaction time: no shot in the first ~0.6 s after spotting someone
	float LastSight = -100.f;    // last time the target was really in sight
	// cover
	bool bHasCover = false;
	bool bInCover = false;
	bool bCrouched = false;
	FVector CoverAt = FVector::ZeroVector;
	float NextCoverLook = 0.f;
	float PhaseUntil = 0.f;      // in cover: down until, or up (peeking, shooting) until
	bool bPeeking = false;
	float LastHealth = -1.f;
};
