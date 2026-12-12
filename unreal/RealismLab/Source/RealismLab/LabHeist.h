// Museum heist, step 1 (Rafi 12-12 "ga door": museum + the full heist): night guards who walk fixed rounds with a torch,
// a suspicion meter per player (distance, crouching, torch, running), and the alarm. Placed in the Wereld by
// tools/unreal/wereld_heist.py from the routes in tools/buildings/museum_heist.py.
#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "GameFramework/Actor.h"
#include "LabHeist.generated.h"

/** One per world (the game mode spawns it): the alarm, replicated so every player's HUD shows it. */
UCLASS()
class REALISMLAB_API ALabHeistState : public AActor
{
	GENERATED_BODY()

public:
	ALabHeistState();
	static ALabHeistState* Get(const UWorld* World);

	/** Server: the alarm goes off (once); Why is shown to everyone. */
	void RaiseAlarm(const FString& Why);
	bool IsAlarm() const { return bAlarm; }
	/** Seconds until the police are at the museum (0 when no alarm or already there). */
	float PoliceIn() const;
	const FString& GetAlarmWhy() const { return AlarmWhy; }

	/** Rafi 12-12 plan: night (museum closed) = everyone in it is trespassing. Day visiting comes in step 5. */
	UPROPERTY(EditAnywhere, Replicated, Category = "Heist") bool bMuseumClosed = true;
	UPROPERTY(EditAnywhere, Category = "Heist") float PoliceDelay = 150.f;     // ~2.5 min, as a city police car

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Tick(float DeltaSeconds) override;

private:
	UPROPERTY(Replicated) bool bAlarm = false;
	UPROPERTY(Replicated) float AlarmAt = 0.f;      // server world time
	UPROPERTY(Replicated) FString AlarmWhy;
};

/** Where a guard starts and the round he walks (world points, cm, floor height). Spawns the guard on the server. */
UCLASS()
class REALISMLAB_API ALabGuardPost : public AActor
{
	GENERATED_BODY()

public:
	ALabGuardPost();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") TArray<FVector> Route;
	/** Seconds he stands still at each point (same length as Route, missing = 0): looks round a room. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") TArray<float> Wait;
	/** MetaHuman under /Game/MetaHumans/<Body>/BP_<Body> (Jan in uniform once he is in this project). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") FString Body = TEXT("Henk");
	/** Pass level he carries (taken from him when he is out): 2 = depot / security doors. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") int32 PassLevel = 2;

protected:
	virtual void BeginPlay() override;

private:
	/** World Partition: the museum floor streams in later than this actor; spawn once it is there. */
	void TrySpawn();
	FTimerHandle Retry;
};

UENUM()
enum class ELabGuardState : uint8
{
	Patrol,
	Suspicious,     // stops and looks at what he half saw
	Search,         // walks to where he last saw it
	Alarm,          // saw you: radios it in and keeps watching
	Out             // knocked out or shot
};

/** Server only: the guard's brain. The pawn is BP_LabPlayer with a MetaHuman body, like the enemies. */
UCLASS()
class REALISMLAB_API ALabGuardController : public AAIController
{
	GENERATED_BODY()

public:
	ALabGuardController();
	virtual void Tick(float DeltaSeconds) override;

	void Setup(const ALabGuardPost* Post);
	ELabGuardState GetState() const { return State; }
	/** 0..1 how sure he is about this player (the highest over all guards goes to that player's HUD). */
	float SuspicionOf(const APawn* Player) const;
	/** Player behind him and he has not seen him: E knocks him out. */
	bool CanTakeDown(const APawn* Player) const;
	void TakeDown(APawn* By);

	/** How fast one viewer fills its meter on this player (per second, 0 = not seen). Shared with the cameras. */
	static float SeeRate(const UWorld* World, const FVector& Eye, const FVector& Fwd, float HalfAngleDeg, float Range,
	                     const APawn* Player, const TArray<const AActor*>& Ignore, bool bTorch);

protected:
	virtual void OnPossess(APawn* InPawn) override;

private:
	void Walk(const FVector& To, float Speed);
	void FaceTowards(const FVector& At, float DeltaSeconds);
	void HandleDoors();
	bool InTrespass(const APawn* Player) const;

	TArray<FVector> Route;
	TArray<float> Wait;
	int32 Next = 0;
	float WaitUntil = 0.f;
	float StuckSince = -1.f;
	FVector LastPos = FVector::ZeroVector;
	ELabGuardState State = ELabGuardState::Patrol;
	TMap<TObjectKey<APawn>, float> Suspicion;
	TWeakObjectPtr<const APawn> FocusPawn;
	FVector FocusAt = FVector::ZeroVector;
	float SearchUntil = 0.f;
	float NextLook = 0.f;
	TWeakObjectPtr<class AMuseumDoor> Opened;
	FVector LastGround = FVector::ZeroVector;      // last spot with floor under him (the museum cell may unload)
	bool bFrozen = false;      // a door he opened on his round, closed again behind him
};
