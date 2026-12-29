// Museum heist, step 1 (Rafi 12-12 "ga door": museum + the full heist): night guards who walk fixed rounds with a torch,
// a suspicion meter per player (distance, crouching, torch, running), and the alarm. Placed in the Wereld by
// tools/unreal/wereld_heist.py from the routes in tools/buildings/museum_heist.py.
#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "Engine/StaticMeshActor.h"
#include "GameFramework/Actor.h"
#include "LabHeist.generated.h"

/** Something a player found out about the museum: it hangs on the plan board in the base (ALabPlanBoard). */
USTRUCT()
struct FLabNote
{
	GENERATED_BODY()

	/** The sticky note: camera, code, pas, beveiliging, briefje, bewaker or ronde_<guard>. */
	UPROPERTY() FName Sheet;
	UPROPERTY() TObjectPtr<AActor> What;
	UPROPERTY() FVector At = FVector::ZeroVector;
	/** A guard's round. */
	UPROPERTY() TArray<FVector> Route;
};

/** The car the crew flees in (any car a player drove to the base): its model, where it stands, replicated for the plan board. */
USTRUCT()
struct FLabGetaway
{
	GENERATED_BODY()

	/** The car's model (assets/life/cars), None = no car marked. */
	UPROPERTY() FName Model;
	UPROPERTY() FVector_NetQuantize At = FVector::ZeroVector;
	/** In the canal: useless now. */
	UPROPERTY() bool bLost = false;
};

/** One per world (the game mode spawns it): the alarm, replicated so every player's HUD shows it. */
UCLASS()
class REALISMLAB_API ALabHeistState : public AActor
{
	GENERATED_BODY()

public:
	ALabHeistState();
	static ALabHeistState* Get(const UWorld* World);

	/** Server: the alarm goes off (once); Why is shown to everyone. */
	void RaiseAlarm(const FString& Why, const class ALabShop* Shop = nullptr);
	bool IsAlarm() const { return bAlarm; }
	/** Server: the alarm is in the museum, not in a shop (LabShop.h): only then its guards and cameras join in. */
	bool IsMuseumAlarm() const { return bAlarm && Scene.IsZero(); }
	/** Server: a guard, camera or officer saw him for the alarm or during it; only these must get away (Rafi 25-12). */
	void MarkSeen(const APawn* P);
	/** Another look from the barber or the clothing shop: works once no officer saw anyone for 10 s; true: they had been after him. */
	bool CanDisguise() const;
	bool Disguise(APawn* P);
	/** Seconds until the police are at the museum (0 when no alarm or already there). */
	float PoliceIn() const;
	FString GetAlarmWhy() const;

	/** Rafi 12-12 plan: night (museum closed) = everyone in it is trespassing. Day visiting comes in step 5. */
	UPROPERTY(EditAnywhere, Replicated, Category = "Heist") bool bMuseumClosed = true;
	/** Rafi 13-12: the game clock (hours 0..24) and the opening hours: the public doors open at OpenAt and lock at
	 *  CloseAt. Starts at -LabHour=, else 22:00; console heist.hour 14. */
	UPROPERTY(EditAnywhere, Replicated, Category = "Heist") float Hour = 22.f;
	UPROPERTY(EditAnywhere, Category = "Heist") float MinutesPerSecond = 1.f;       // one game hour = one real minute
	UPROPERTY(EditAnywhere, Category = "Heist") float OpenAt = 10.f;
	UPROPERTY(EditAnywhere, Category = "Heist") float CloseAt = 17.f;
	UPROPERTY(EditAnywhere, Category = "Heist") float PoliceDelay = 150.f;     // ~2.5 min, as a city police car (-LabPoliceDelay=)
	/** Step 2: the recorder in the security room switched off: the cameras film nothing any more. */
	UPROPERTY(Replicated) bool bCamerasOff = false;
	/** Step 3: the alarm panel (same desk, needs a level 2 pass) switched off: cutting a case no longer rings. */
	UPROPERTY(Replicated) bool bAlarmOff = false;
	/** Scouting (Rafi 16-12): what the players found out, shared with everyone. */
	UPROPERTY(Replicated) TArray<FLabNote> Notes;
	bool HasNote(const AActor* What) const { return Notes.ContainsByPredicate([What](const FLabNote& N) { return N.What == What; }); }
	/** Server: note it. None when it is nothing to note or already known. */
	FName AddNote(AActor* What);
	/** Rafi 15-12 "elke auto moet dus vluchtauto kunnen zijn": E at a car you drove to within GetawayReach of the plan board. */
	UPROPERTY(Replicated) FLabGetaway Getaway;
	UPROPERTY(Replicated) TObjectPtr<class ALabCar> GetawayCar;
	/** This car can be marked now (driven by a player, parked near the base, not the one already marked). */
	bool CanMark(const class ALabCar* Car) const;
	/** Server. */
	void MarkGetaway(class ALabCar* Car);
	/** Step 4: the fence's share of the loot's value (plan 15-12: ~40%, a real fence pays well under the price). */
	UPROPERTY(EditAnywhere, Category = "Heist") float FenceShare = 0.4f;
	/** Server: what is in each loot bag (the bag actor travels between players, its contents with it). */
	TMap<TObjectKey<AActor>, int32> BagValue;
	/** Server: how many pieces are in it (a normal bag holds 4, the big one 8). */
	TMap<TObjectKey<AActor>, int32> BagPieces;
	/** Server: who was in the game when loot was taken (by name: someone who drops out and rejoins still counts). They share equally (Rafi 20-12). */
	TSet<FString> Crew;
	/** The handbook on the table in the base's living room: each machine puts its own there. */
	TWeakObjectPtr<AActor> Handbook;
	/** After dark: the night lights are on. */
	bool IsNight() const { return bNightLights; }
	/** Someone watches the monitors (a guard at the desk who is not out, and the feed is on). */
	bool CamerasWatched() const;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void BeginPlay() override;

private:
	// step 4 (plan 15-12): the police. At 0:00 two cars' worth of officers at the public doors (two go in, two keep the
	// street), another car every 2 min while someone stays within 300 m (max 4 cars). Everyone down = caught (the loot
	// is gone); everyone 300 m away and unseen for 2 min = escaped. Both end the alarm.
	void PoliceTick();
	/** heist.DarkRooms: after closing the lamps of half the painting rooms are out, only the exit signs glow there. */
	void DarkRooms(bool bDark);
	UPROPERTY() TObjectPtr<UStaticMesh> SignPlane;
	UPROPERTY() TObjectPtr<UMaterialInterface> SignGlow;
	UPROPERTY() TObjectPtr<AActor> ExitSigns;      // and the lamps that shine down only
	TMap<TWeakObjectPtr<class UPointLightComponent>, float> DarkReach;      // lamps with a shorter reach, and what it was
	TSet<FIntVector> DarkDown;                     // lamps that have a replacement shining down
	bool bRoomsDark = false;
	void GetawayTick();
	void SleepTick();
	float NextBedNotice = 0.f, NextBookScan = 0.f;
	float NightAt = -1.f, NightTo = 0.f;      // real time the picture is black at, and the hour they wake
	float NextGetaway = 0.f;
	void SpawnPolice(const FVector& Door, const FVector& Out, const TArray<FVector>& Search, bool bStreet);
	void SpawnOfficers(const FVector& Door, const FVector& Out, const TArray<FVector>& Search, bool bStreet);
	void EndPolice(bool bCaught);
	FVector MuseumCentre();
	TArray<TWeakObjectPtr<APawn>> Police;
	int32 PoliceCars = 0;
	TArray<TWeakObjectPtr<class ALabCar>> PoliceVehicles;
	TSharedPtr<struct FStreamableHandle> PoliceAssets;      // loaded from the alarm on, see Tick
	float PoliceHereAt = -1.f, NextCar = 0.f;
	TSet<TObjectKey<APawn>> Wanted;                 // players the police saw this alarm (server)
	FVector Scene = FVector::ZeroVector, SceneOut = FVector::ForwardVector;      // the door of the robbed shop, zero = the museum
	FVector AlarmWhere = FVector::ZeroVector, Museum = FVector::ZeroVector;
	bool bHoursApplied = false;
	bool bSunLooked = false;
	TWeakObjectPtr<class ADirectionalLight> Sun;
	TWeakObjectPtr<class APostProcessVolume> Night;
	TWeakObjectPtr<class ASkyLight> Sky;
	TWeakObjectPtr<class USkyAtmosphereComponent> Air;
	// round 2 (27-12): clouds, stars and moon, mist. Made here, so nothing of it is saved in the Wereld
	void SkyTick(float Elev, float Dark);
	bool bSkyMade = false;
	TWeakObjectPtr<class UVolumetricCloudComponent> Clouds;
	TWeakObjectPtr<class UExponentialHeightFogComponent> Fog;
	TWeakObjectPtr<class AStaticMeshActor> Dome;       // night only: stars and moon
	UPROPERTY(Transient) TObjectPtr<class UMaterialInstanceDynamic> DomeMat;
	UPROPERTY(Transient) TObjectPtr<class UMaterialInstanceDynamic> CloudMat;
	// round 3 (28-12): rain and wet streets, the same for every player. The materials read Nat and Regen from MPC_Weer
	void RainTick(float DeltaSeconds);
	UPROPERTY(Replicated) float RainGoal = 0.f;
	float Rain = 0.f, Wet = 0.f, RolledRain = 0.f;      // each machine eases to RainGoal
	int32 RainPart = -1;
	bool bRainMade = false;
	TWeakObjectPtr<AActor> Drizzle;
	UPROPERTY(Transient) TObjectPtr<class UAudioComponent> RainSound;
	UPROPERTY(Transient) TObjectPtr<class UMaterialParameterCollection> Weer;
	float SunLux = 10.f, SkyIntensity = 1.f, NextLightScan = 0.f;
	FLinearColor SunColor = FLinearColor::White;
	// at night a soft dark patch under the parked cars nearest to the player: the street lamps cast no shadow of them
	void LayBlobs();
	UPROPERTY() TArray<TObjectPtr<class UDecalComponent>> Blobs;
	TArray<TWeakObjectPtr<class AStaticMeshActor>> BlobOn;      // the car each one lies under
	TArray<TWeakObjectPtr<class AStaticMeshActor>> Parked;      // every parked car streamed in, from the night light scan
	float NextBlobs = 0.f;
	bool bNightLights = false;
	TMap<TWeakObjectPtr<AActor>, FVector2f> DayLevels;      // lamps (lumens) and exposure rooms (min, max) as saved
	UPROPERTY(Transient) TObjectPtr<class UMaterialParameterCollection> Tijd;   // MPC_Tijd.Nacht: lit windows, lamp glass
	UPROPERTY(Replicated) int32 NoteSpot = -1;      // which place the note with the code lies in (modulo their number)
	bool bNotePlaced = false;
	bool bCrewCar = false;           // the crew's car is parked (server)
	float NextNoteScan = 0.f;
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
	/** The guard at the desk in the security room: while he is up, a camera that films you raises the alarm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") bool bWatchesMonitors = false;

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
	bool WatchesMonitors() const { return bMonitors; }
	const TArray<FVector>& GetRoute() const { return Route; }
	const FString& GetGuardName() const { return GuardName; }
	/** 0..1 how sure he is about this player (the highest over all guards goes to that player's HUD). */
	float SuspicionOf(const APawn* Player) const;
	/** Player behind him and he has not seen him: E knocks him out. */
	bool CanTakeDown(const APawn* Player) const;
	void TakeDown(APawn* By);
	/** A player hit him: he fights back (alarm). */
	void Attacked(APawn* By);
	/** Tests: stands at At from now on, looking round the direction of LookAt. */
	void PostAt(const FVector& At, const FVector& LookAt);
	/** The alarm is over: forgets what he saw and goes back to his round. */
	void CalmDown();
	/** Standing again after a car knocked him over. */
	void BackUp(APawn* By);
	/** A whistle (or another noise) at At: he comes to look, unless he is already after someone. True: he heard it. */
	bool HearNoise(const FVector& At);

	/** Where the guard's visible head looks, level. */
	static FVector Gaze(const APawn* Me, const class ULabPlayerComponent* L);
	/** Lux on the player from the lamps that reach him and the sun or moon. */
	static float LuxOn(const UWorld* World, const APawn* Player);
	/** 1 in a lit place, down to 0.35 in a dark room at night: how well the player can be seen there (server, kept 0.5 s). */
	static float LightOn(const UWorld* World, const APawn* Player);
	/** How fast one viewer fills its meter on this player (per second, 0 = not seen). Shared with the cameras. */
	static float SeeRate(const UWorld* World, const FVector& Eye, const FVector& Fwd, float HalfAngleDeg, float Range,
	                     const APawn* Player, const TArray<const AActor*>& Ignore, bool bTorch);

protected:
	virtual void OnPossess(APawn* InPawn) override;

private:
	void Walk(const FVector& To, float Speed);
	void FaceTowards(const FVector& At, float DeltaSeconds);
	bool HandleDoors(const FVector& To);     // true: wait, a door on the way is still swinging open
	bool InTrespass(const APawn* Player) const;
	/** By day too, and without a warning first: a loot bag, a body, or someone hurt just now. */
	static bool IsOffender(const APawn* Player);

	TArray<FVector> Route;
	FString GuardName;          // "Henk" (post body Henk_Bewaker)
	TArray<float> Wait;
	int32 Next = 0;
	float WaitUntil = 0.f;
	float StuckSince = -1.f;
	FVector LastPos = FVector::ZeroVector;
	ELabGuardState State = ELabGuardState::Patrol;
	TMap<TObjectKey<APawn>, float> Suspicion;
	TMap<TObjectKey<APawn>, float> SeenAt;          // when this guard last really had him in sight
	TMap<TObjectKey<APawn>, float> GunWarnedAt;     // by day: when this guard told him to put his gun away
	TWeakObjectPtr<const APawn> FocusPawn;
	FVector FocusAt = FVector::ZeroVector;
	float SearchUntil = 0.f;
	float NextLook = 0.f;
	TWeakObjectPtr<class AMuseumDoor> Opened;
	FVector LastGround = FVector::ZeroVector;      // last spot with floor under him (the museum cell may unload)
	bool bFrozen = false;
	bool bMonitors = false;      // a door he opened on his round, closed again behind him
};

/** Step 2: a museum security camera (the dome / bullet camera props stand at the same spot): invisible logic that
 *  pans its view slowly left and right round its target, with a small red LED. Films you -> the man at the monitors
 *  sees it -> alarm, unless he is out or the recorder is off. Placed from museum.json "cctv" by wereld_heist.py. */
UCLASS()
class REALISMLAB_API ALabSecurityCamera : public AActor
{
	GENERATED_BODY()

public:
	ALabSecurityCamera();
	virtual void Tick(float DeltaSeconds) override;
	float SuspicionOf(const APawn* Player) const;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") FVector Target = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") float Pan = 35.f;         // degrees each side
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") float PanPeriod = 14.f;   // seconds, there and back
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") float Range = 2600.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") float HalfAngle = 28.f;

private:
	UPROPERTY() TObjectPtr<class UPointLightComponent> Led;
	TMap<TObjectKey<APawn>, float> Suspicion;
	float NextLook = 0.f;
	float Phase = 0.f;
};

/** Step 2: the recorder / monitor desk in the security room: E switches the camera feed off. */
UCLASS()
class REALISMLAB_API ALabCameraRecorder : public AActor
{
	GENERATED_BODY()

public:
	ALabCameraRecorder();
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") float Reach = 220.f;
};

/** The big sports bag from the fence (Rafi 19-12): holds 8 pieces, a normal loot bag 4. Its own class: tags do not replicate,
 *  so every machine knows it can be picked up. */
UCLASS()
class REALISMLAB_API ALabBigBag : public AStaticMeshActor
{
	GENERATED_BODY()

public:
	ALabBigBag();
	virtual void BeginPlay() override;
};

/** Step 3: something worth stealing (a jewellery case, the crown, a painting). Hold still E for TakeTime seconds
 *  with a bag on your back; it goes into the bag. Placed by wereld_heist.py from museum_heist.py LOOT. */
UCLASS()
class REALISMLAB_API ALabLoot : public AActor
{
	GENERATED_BODY()

public:
	ALabLoot();
	/** Server: the work is done, it vanishes into By's bag. */
	void Take(APawn* By, AActor* Bag);
	bool IsTaken() const { return bTaken; }

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Heist") TObjectPtr<UStaticMeshComponent> Mesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Replicated, Category = "Heist") FString NameEn;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Replicated, Category = "Heist") FString NameNl;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") int32 Value = 100000;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Replicated, Category = "Heist") float TakeTime = 6.f;
	/** Behind glass with a sensor: starting on it rings the alarm unless the panel is off. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") bool bAlarmed = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Heist") float Reach = 170.f;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	UPROPERTY(ReplicatedUsing = OnRep_Taken) bool bTaken = false;
	UFUNCTION() void OnRep_Taken();
};
