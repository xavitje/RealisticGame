#pragma once

#include "Subsystems/WorldSubsystem.h"
#include "PasserbySubsystem.generated.h"

class USkeletalMeshComponent;
class UGroomComponent;

/**
 * Game M0: makes the MetaHuman passers-by (actors tagged "leven") cheap enough for 60 fps on an 8 GB card.
 * - The face follows the body's bones (leader pose) instead of running its own face rig. Leader pose is runtime-only,
 *   so setting it in the editor was lost with the saved map (Play 29-11: 12.6 ms animation on the game thread).
 * - Grooms (hair, brows, beard) only near the camera: with all grooms the frame took 23 ms, without 16.7 ms.
 */
UCLASS()
class REALISMLAB_API UPasserbySubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	/** M2: a MetaHuman spawned during play (an enemy's or another player's body): its grooms by distance too. */
	void AddPerson(AActor* Actor);
	/** M2 (Rafi 30-11: "ik kan de npc's niet neerschieten"): their bodies have no collision (hundreds of them), so a
	 *  bullet asks here: the passer-by whose head, chest or hips lie within ~22 cm of the segment, nearest to From. */
	AActor* RayHitPerson(const FVector& From, const FVector& To, FVector& OutAt) const;
	/** Rafi 1-12 (cars stop for people): where the passers-by within R of At stand (actor locations). */
	void PeopleNear(const FVector& At, float R, TArray<FVector>& Out) const;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

	/** Hair is shown up to this distance (m), brows/beard/lashes up to SmallGroomM. */
	static constexpr float HairM = 35.f;
	static constexpr float SmallGroomM = 12.f;
	/** Beyond this distance (m), or out of view and further than NearM, a passer-by is parked (see FPerson). */
	static constexpr float LiveM = 150.f;
	static constexpr float NearM = 15.f;

private:
	struct FPerson
	{
		TWeakObjectPtr<AActor> Actor;
		TArray<TWeakObjectPtr<UGroomComponent>> Hair;
		TArray<TWeakObjectPtr<UGroomComponent>> Small;
		bool bFace = false;
		// stap 22 (Rafi 14-12, perf): out of sight or far away the person is parked: hidden, the body no longer follows the
		// sequence-driven root (no transform updates for body, face and clothes) and no skeletal mesh ticks
		TWeakObjectPtr<USkeletalMeshComponent> Body;
		TWeakObjectPtr<USceneComponent> Parent;
		FName Socket;
		FTransform BodyRel;
		bool bParked = false;
	};
	void Park(FPerson& P, bool bPark);
	TArray<FPerson> People;
	float Accum = 0.f;
};
