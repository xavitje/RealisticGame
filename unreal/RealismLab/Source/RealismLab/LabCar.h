// Rafi 15-12: every car in the game must be stealable (as in GTA) and any car can be the getaway car. One drivable car
// for every model: a physics body (the car's own static mesh) on four raycast wheels (spring, damper, grip), so a model
// only needs its body and its wheels as separate meshes, no rig. E next to it: get in (the player stays the pawn his
// controller has, hidden in the car; the car's keys and camera go over his own); E again: out on the driver's side. Placed by scripts or the console (lab.car).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "LabEngineSound.h"
#include "LabCar.generated.h"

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
	/** Wheel centres relative to the body (cm): front left, front right, rear left, rear right. */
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
	/** vlucht_octavia, kever ...: from the name of its body mesh (SM_<model>_body). */
	FName GetModel() const;
	/** It went into the water: engine, lights and siren dead, nobody gets in any more. */
	bool IsFlooded() const { return bFlooded; }
	/** Builds the components from BodyMesh/WheelMesh/WheelAt (call after setting them on a spawned car). */
	void Build();
	/** Server: a car of model /Game/Life/CarsLean/<Name> (hubs from assets/life/cars/<Name>/car.json). */
	static ALabCar* SpawnModel(UWorld* World, const FString& Name, float FrontX, float RearX, float HalfTrack, float Radius, const FTransform& T);
	/** Server, empty car: drives itself through Way and stops at the last point, then calls Arrived (also after 40 s). */
	void DriveAlong(const TArray<FVector>& Way, TFunction<void()> Arrived);
	/** Server: the blue lights of a police car; the siren sounds with them while it drives itself (until a player gets in). */
	void SetBlueLights(bool bOn);

	virtual void Tick(float DeltaSeconds) override;
	virtual void OnConstruction(const FTransform& T) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void OnRep_ReplicatedMovement() override;

private:
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class USpringArmComponent> Arm;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class UCameraComponent> Cam;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Wheels;
	UPROPERTY() TArray<TObjectPtr<class USpotLightComponent>> Lamps;
	UPROPERTY() TMap<TObjectPtr<class UMaterialInstanceDynamic>, float> Lenses;      // and how bright each glows
	void ShowLights();
	UPROPERTY() TArray<TObjectPtr<class UPointLightComponent>> Blue;      // light bar: left, right
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> BlueGlow;
	UPROPERTY() TObjectPtr<class UAudioComponent> Siren;
	FLabEngineSound Engine;
	UPROPERTY(Replicated) bool bWasDriven = false;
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
	float Spin = 0.f, SteerNow = 0.f;
	TArray<float> LastCompress;
	void OnThrottle(const struct FInputActionValue& V);
	void OnSteer(const struct FInputActionValue& V);
	void OnBrake(const struct FInputActionValue& V);
	void OnExit();
	UFUNCTION(Server, Unreliable) void ServerDrive(float InThrottle, float InSteer, bool bInHandbrake);
	UFUNCTION(Server, Reliable) void ServerExit();
};
