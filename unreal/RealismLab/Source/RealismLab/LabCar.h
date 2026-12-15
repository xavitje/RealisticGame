// Rafi 15-12: every car in the game must be stealable (as in GTA) and any car can be the getaway car. One drivable car
// for every model: a physics body (the car's own static mesh) on four raycast wheels (spring, damper, grip), so a model
// only needs its body and its wheels as separate meshes, no rig. E next to it: get in (the player stays the pawn his
// controller has, hidden in the car; the car's keys and camera go over his own); E again: out on the driver's side. Placed by scripts or the console (lab.car).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "LabCar.generated.h"

UCLASS()
class REALISMLAB_API ALabCar : public APawn
{
	GENERATED_BODY()

public:
	ALabCar();

	/** Body and the left wheel; the right wheel its own mesh, or (none) the left one turned round. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Car") TObjectPtr<UStaticMesh> BodyMesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Car") TObjectPtr<UStaticMesh> WheelMesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Car") TObjectPtr<UStaticMesh> WheelMeshR;
	/** Wheel centres relative to the body (cm): front left, front right, rear left, rear right. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Car") TArray<FVector> WheelAt;
	UPROPERTY(EditAnywhere, Category = "Car") float WheelRadius = 32.f;
	UPROPERTY(EditAnywhere, Category = "Car") float MassKg = 1450.f;
	UPROPERTY(EditAnywhere, Category = "Car") float TopSpeedKmh = 170.f;
	UPROPERTY(EditAnywhere, Category = "Car") float MaxSteerDeg = 32.f;

	/** Server: Who gets in (driver) or out. True when it happened. */
	bool Enter(APawn* Who);
	void Exit();
	APawn* GetDriver() const { return Driver; }
	/** Builds the components from BodyMesh/WheelMesh/WheelAt (call after setting them on a spawned car). */
	void Build();

	virtual void Tick(float DeltaSeconds) override;
	virtual void OnConstruction(const FTransform& T) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class USpringArmComponent> Arm;
	UPROPERTY(VisibleAnywhere) TObjectPtr<class UCameraComponent> Cam;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Wheels;
	UPROPERTY() TArray<TObjectPtr<class USpotLightComponent>> Lamps;
	UPROPERTY() TObjectPtr<class UInputMappingContext> Context;
	UPROPERTY() TObjectPtr<class UInputAction> ThrottleAction;
	UPROPERTY() TObjectPtr<class UInputAction> SteerAction;
	UPROPERTY() TObjectPtr<class UInputAction> BrakeAction;
	UPROPERTY() TObjectPtr<class UInputAction> ExitAction;
	UPROPERTY(ReplicatedUsing = OnRep_Driver) TObjectPtr<APawn> Driver;
	TWeakObjectPtr<APlayerController> LocalPC;      // the driver's, on his own machine: the car's keys and camera are on
	UFUNCTION() void OnRep_Driver();
	TWeakObjectPtr<APawn> LastDriver;
	void BindKeys();
	// the driver's input (local), sent to the server which runs the physics
	float Throttle = 0.f, Steer = 0.f;
	bool bHandbrake = true;      // parked until someone gets in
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
