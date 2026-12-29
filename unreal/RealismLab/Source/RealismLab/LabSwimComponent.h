#pragma once

#include "Components/ActorComponent.h"
#include "LabSwimComponent.generated.h"

/**
 * Rafi 1-12: "echt water waar je niet op kan lopen maar in moet zwemmen". The canals and the harbour: the water planes
 * (Plane meshes with a water material, z = -107 cm, tools/unreal/build_district.py) no longer carry a pawn, you drop
 * in and float with the head above the surface (flying movement held at the water line, slow), the gun goes away,
 * and you climb out where a quay, a step or a boat is within reach: push against it and you are pulled up onto it.
 * Runs on the server and the owning client alike (same rules on both, so movement prediction agrees).
 */
UCLASS()
class REALISMLAB_API ULabSwimComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	ULabSwimComponent();
	bool IsSwimming() const { return bSwimming; }
	float GetSurface() const { return Surface; }
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	/** The water line of the canals and other plain water planes (cm); -LabWaterZ= overrides it. */
	float WaterZ = -106.7f;

	/** The water surface at P (cm): the sea's real height with waves and tide where P is in the ocean (the Water plugin's
	 *  ocean fills what lies outside its spline loop), else WaterZ. bOcean says which. */
	float SurfaceAt(const FVector& P, bool& bOcean) const;

protected:
	virtual void BeginPlay() override;

private:
	void Enter();
	void Leave();
	void HoldCamera();             // own shoulder camera above the water line while in the water
	bool bSwimming = false;
	float PushTime = 0.f;          // how long the swimmer has pushed against a wall he can climb
	// climbing out: from where to where, and how far along
	bool bClimbing = false;
	FVector ClimbFrom = FVector::ZeroVector, ClimbTo = FVector::ZeroVector;
	float ClimbT = 0.f;
	float SavedWalkSpeed = 0.f;
	float Drop = 0.f;              // how much lower (cm) the body hangs in the capsule: keeps the head above the water
	void SetClip(const TCHAR* Name, bool bLoop = true);    // /Game/Anim/Swim/<Name>_Pieter on the body, nullptr = none
	FString Playing;
	void Strokes(bool bOn);                                // the sound of swimming, while he moves through the water
	UPROPERTY() TObjectPtr<class UAudioComponent> StrokeSound;
	float Surface = 0.f;                       // this tick's water surface under the swimmer (SurfaceAt)
	TWeakObjectPtr<class AWaterBody> Ocean;    // the world's ocean, if any
	TArray<FVector2D> Land;                    // its spline loop (world xy): inside it is land, not sea
};
