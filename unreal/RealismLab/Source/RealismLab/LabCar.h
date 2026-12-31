// Rafi 15-12: every car in the game must be stealable (as in GTA) and any car can be the getaway car. One drivable car
// for every model: a physics body (the car's own static mesh) on four raycast wheels (spring, damper, grip), so a model
// only needs its body and its wheels as separate meshes, no rig. E next to it: get in (the player stays the pawn his
// controller has, hidden in the car; the car's keys and camera go over his own); E again: out on the driver's side. Placed by scripts or the console (lab.car).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "LabEngineSound.h"
#include "LabCar.generated.h"

/** What differs per model (cm, kg, kW). One table, LabCar.cpp; a model without a row cannot be driven. */
struct FLabCarSpec
{
	const TCHAR* Name;                      // /Game/Life/CarsLean/<Name>/SM_<Name>_body, _wheel_l, _wheel_r (where they differ: _rear_l, _rear_r) and, parked, _full
	float Front, Rear, Third;               // the axles from the middle (assets/life/cars/<Name>/car.json, city_sample_maten.json); Third 0 = two axles
	float Half, HalfRear, Radius, RadiusRear;      // half the track and the wheel, in front and behind
	float MassKg, PowerKw, TopKmh, MaxG;    // MaxG: the hardest it pulls away, in g
	int32 Drive;                            // 0 front wheels, 1 rear, 2 all four
	bool bDiesel;
	float Pitch;                            // of the engine sound: a small engine sounds higher, a big one lower
	const TCHAR* En;
	const TCHAR* Nl;
};

UCLASS()
class REALISMLAB_API ALabCar : public APawn
{
	GENERATED_BODY()

public:
	ALabCar();

	/** Body and the left wheel; the right wheel its own mesh, or (none) the left one turned round. */
	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "Car") TObjectPtr<UStaticMesh> BodyMesh;
	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "Car") TObjectPtr<UStaticMesh> WheelMesh;
	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "Car") TObjectPtr<UStaticMesh> WheelMeshR;
	/** Wheel centres relative to the body (cm): front left, front right, rear left, rear right (and the third axle). Their height is the wheel's radius. */
	UPROPERTY(ReplicatedUsing = OnRep_Model, EditAnywhere, BlueprintReadWrite, Category = "Car") TArray<FVector> WheelAt;
	UPROPERTY(Replicated, EditAnywhere, Category = "Car") float WheelRadius = 32.f;
	UPROPERTY(EditAnywhere, Category = "Car") float MassKg = 1450.f;
	UPROPERTY(EditAnywhere, Category = "Car") float TopSpeedKmh = 170.f;
	UPROPERTY(EditAnywhere, Category = "Car") float MaxSteerDeg = 32.f;

	/** Server: Who gets in, behind the wheel or (a driver in, a seat free) as a passenger. True when it happened. */
	bool Enter(APawn* Who);
	/** Server: Who (none: the driver) gets out, a passenger on the other side. */
	void Exit(APawn* Who = nullptr);
	APawn* GetDriver() const { return Driver; }
	bool HasRider(const APawn* Who) const { return Who && Riders.Contains(Who); }
	bool HasSeat() const { return Driver && !bFlooded && Riders.Num() < 3; }
	/** A player has driven it (it can become the getaway car). */
	bool WasDriven() const { return bWasDriven; }
	/** sedan, politie ...: from the name of its body mesh (SM_<model>_body). */
	FName GetModel() const;
	/** It went into the water: engine, lights and siren dead, nobody gets in any more. */
	bool IsFlooded() const { return bFlooded; }
	/** Builds the components from BodyMesh/WheelMesh/WheelAt (call after setting them on a spawned car). */
	void Build();
	static const FLabCarSpec* Spec(const FString& Model);
	/** Server: a car of one of the models; InPlaceOf = the parked or driving scenery it takes over (see Take). */
	static ALabCar* SpawnModel(UWorld* World, const FString& Name, const FTransform& T, AActor* InPlaceOf = nullptr);
	/** Rafi 28-12, "elke auto in de game rijdbaar": the parked cars and the traffic are plain meshes. The one within reach of At
	 *  (cm from its box), and, on the server, the real car that takes its place: same model, same paint. */
	// fits the soft dark patch to a car's box; returns where it lies, in the car's own frame
	static FTransform FitBlob(class UDecalComponent* Patch, const FBox& Box, float Ground);
	static AActor* SceneryNear(const UWorld* World, const FVector& At, float Reach, const FVector& Facing);
	static ALabCar* Take(AActor* Scenery);
	/** Rafi 29-12, the list of cars (K, LabPanels.cpp): the rows of the table; the empty car or parked scenery he faces, within a few
	 *  metres; server: another model in the place of that one, or a new one on free ground ahead of him (none: no room). */
	static TConstArrayView<FLabCarSpec> Models();
	static AActor* InFront(const APawn* P);
	static ALabCar* Swap(AActor* Old, const FString& Name);
	static ALabCar* PutAhead(const APawn* P, const FString& Name);
	/** Nobody in it and not driving itself: it can be swapped for another. */
	bool IsIdle() const { return !Driver && Riders.Num() == 0 && AutoWay.Num() == 0; }
	/** Server, empty car: drives itself through Way and stops at the last point, then calls Arrived (also after 40 s). */
	void DriveAlong(const TArray<FVector>& Way, TFunction<void()> Arrived);
	/** Server: the blue lights of a police car; the siren sounds with them while it drives itself (until a player gets in). */
	void ShowLights();
	void SetBlueLights(bool bOn);

	virtual void Tick(float DeltaSeconds) override;
	virtual void OnConstruction(const FTransform& T) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void OnRep_ReplicatedMovement() override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class USpringArmComponent> Arm;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class UCameraComponent> Cam;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Wheels;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Glass;      // SM_<model>_glass, if the model has one
	UPROPERTY() TObjectPtr<class UDecalComponent> Blob;      // soft dark patch on the street under the car
	UPROPERTY() TArray<TObjectPtr<class USpotLightComponent>> Lamps;
	UPROPERTY() TMap<TObjectPtr<class UMaterialInstanceDynamic>, float> Lenses;      // and how bright each glows
	UPROPERTY() TArray<TObjectPtr<class UPointLightComponent>> Blue;      // light bar: left, right
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> BlueBar;
	UPROPERTY() TObjectPtr<class UAudioComponent> Siren;
	FLabEngineSound Engine;
	UPROPERTY() TObjectPtr<class UAudioComponent> Tyres;
	UPROPERTY(Replicated) float Skid = 0.f;       // 0..1: how much the tyres slide, for their squeal
	float TyreLoud = 0.f;
	double EngineFrom = 0.0;                      // it turns over first
	void Play(const TCHAR* Sound, float Delay);
	UPROPERTY(Replicated) bool bWasDriven = false;
	/** The scenery it replaced, by name: that stays hidden on every machine, also when its part of the world streams in again. */
	UPROPERTY(ReplicatedUsing = OnRep_Was) FName Was;
	UPROPERTY(ReplicatedUsing = OnRep_Model) TObjectPtr<class UMaterialInterface> Paint;      // none: the model's own
	UPROPERTY(ReplicatedUsing = OnRep_Model) TArray<float> Look;      // custom primitive data of the City Sample cars: 0 = paint, 8 = number plate (autos_ombouwen.py)
	UFUNCTION() void OnRep_Was() { HideWas(nullptr); }
	void HideWas(class ULevel* Only);
	void OnLevelAdded(class ULevel* Level, UWorld* World);
	FDelegateHandle LevelHandle;
	const FLabCarSpec* Own = nullptr;             // its row in the table
	UPROPERTY() TArray<TObjectPtr<class UMaterialInstanceDynamic>> Tails;      // those of Lenses that are brake lights too
	UPROPERTY() TArray<TObjectPtr<class UMaterialInstanceDynamic>> CityLamps;      // the lamps of the City Sample cars: one material, a switch per kind
	UPROPERTY(ReplicatedUsing = OnRep_Braking) bool bBraking = false;
	UFUNCTION() void OnRep_Braking() { ShowLights(); }
	UPROPERTY(ReplicatedUsing = OnRep_Lights) bool bBlue = false;
	UPROPERTY(ReplicatedUsing = OnRep_Lights) bool bSelfDriving = false;
	UPROPERTY(ReplicatedUsing = OnRep_Lights) bool bFlooded = false;
	UFUNCTION() void OnRep_Lights();
	UPROPERTY() TObjectPtr<class UInputMappingContext> Context;
	UPROPERTY() TObjectPtr<class UInputAction> ThrottleAction;
	UPROPERTY() TObjectPtr<class UInputAction> SteerAction;
	UPROPERTY() TObjectPtr<class UInputAction> BrakeAction;
	UPROPERTY() TObjectPtr<class UInputAction> ExitAction;
	UPROPERTY(ReplicatedUsing = OnRep_Driver) TObjectPtr<APawn> Driver;
	TWeakObjectPtr<APlayerController> LocalPC;      // the driver's, on his own machine: the car's keys and camera are on
	UPROPERTY(ReplicatedUsing = OnRep_Driver) TArray<TObjectPtr<APawn>> Riders;      // co-op passengers, hidden like the driver
	TArray<TWeakObjectPtr<APawn>> Seated;           // whom this machine has hidden in the car
	TWeakObjectPtr<APlayerController> RiderPC;      // this machine's player riding along: he looks through the car's camera
	UFUNCTION() void OnRep_Driver();
	UFUNCTION() void OnRep_Model();
	// clients do not simulate the car (its springs run on the server): it glides along the last received movement
	FVector NetAt = FVector::ZeroVector, NetVel = FVector::ZeroVector;
	FQuat NetRot = FQuat::Identity;
	double NetTime = 0.0;         // when that came in; 0 = nothing yet
	/** Server: people at the bumper step aside (slow) or are knocked over (20 km/h or more). */
	void MeetPeople(float DeltaSeconds, const FTransform& X);
	UFUNCTION(NetMulticast, Reliable) void MulticastKnock(AActor* Person, FVector_NetQuantize Velocity);      // a passer-by run over
	/** Server: floats for a moment, then sinks; the driver swims. */
	void InWater(float DeltaSeconds);
	float MeetMs = 0.f;           // what the last look for passers-by cost (-LabCarLog)
	bool bOverWater = false;      // the last thing under a wheel was water
	bool bSplashed = false;       // its splash has sounded on this machine
	float WaterLine = 0.f, WetFor = 0.f;      // cm; s since it went in
	TWeakObjectPtr<class ULabSwimComponent> Water;      // whoever knows the water height (a player's)
	TArray<FVector> AutoWay;      // DriveAlong: points still to go
	TFunction<void()> OnArrived;
	float AutoUntil = 0.f, AutoMoved = 0.f;      // give up at; last time it was rolling
	void AutoDrive(float Speed);
	void BindKeys();
	// the driver's input (local), sent to the server which runs the physics
	float Throttle = 0.f;
	UPROPERTY(Replicated) float Steer = 0.f;      // the others see the front wheels turn
	bool bHandbrake = true;      // parked until someone gets in
	FRotator LookWas = FRotator::ZeroRotator;      // the view as we left it: anything else is the mouse
	float LookIdle = 1.f;         // s since the driver last moved the mouse
	float StillFor = 0.f;         // s without a driver and without moving
	FVector StillAt = FVector::ZeroVector;      // where it stood when StillFor began
	float Spin = 0.f, SteerNow = 0.f;
	TArray<float> LastCompress;
	void OnThrottle(const struct FInputActionValue& V);
	void OnSteer(const struct FInputActionValue& V);
	void OnBrake(const struct FInputActionValue& V);
	void OnExit();
	UFUNCTION(Server, Unreliable) void ServerDrive(float InThrottle, float InSteer, bool bInHandbrake);
	UFUNCTION(Server, Reliable) void ServerExit();
};
