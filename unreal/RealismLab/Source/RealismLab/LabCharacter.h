#pragma once

#include "GameFramework/Character.h"
#include "InputActionValue.h"
#include "LabCharacter.generated.h"

class UCameraComponent;
class USpringArmComponent;
class UStaticMeshComponent;
class UInputAction;
class UInputMappingContext;

/** One piece of gear the player carries visibly on the body (plan: GTA-style, no inventory grid). */
USTRUCT()
struct FLabGear
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<UStaticMeshComponent> Mesh;
	FName HolsterBone;
	FTransform HolsterOffset;
	FTransform HandOffset;
};

/**
 * Game M0 player (plan "Besturing en camera"): first- and third-person, one key to switch (V); third-person looks
 * over the shoulder, Q swaps the shoulder. Shift sprints (hold), C crouches (toggle). Gear hangs on the body; 1-3 takes an item in the right hand, the same key
 * or X puts it back. Input is built in code (Enhanced Input), so there are no input assets to keep in sync.
 */
UCLASS()
class REALISMLAB_API ALabCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	ALabCharacter();

	UFUNCTION(BlueprintCallable, Category = "Lab") void ToggleView();
	UFUNCTION(BlueprintCallable, Category = "Lab") void SwapShoulder();
	UFUNCTION(BlueprintCallable, Category = "Lab") void ToggleGear(int32 Index);
	UFUNCTION(BlueprintPure, Category = "Lab") bool IsFirstPerson() const { return bFirstPerson; }

	/** Console (tests): LabTurn 180 turns the third-person camera around the player, LabGear 1 takes the rifle. */
	UFUNCTION(Exec) void LabTurn(float Degrees);
	UFUNCTION(Exec) void LabGear(int32 Number);
	UFUNCTION(BlueprintPure, Category = "Lab") int32 GetGearInHand() const { return InHand; }

protected:
	virtual void BeginPlay() override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;
	virtual void OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust) override;

private:
	void Move(const FInputActionValue& V);
	void Look(const FInputActionValue& V);
	void Holster();
	void SprintOn();
	void SprintOff();
	void ToggleCrouch();
	void ApplyView();
	void BuildInput();
	void SpawnBody();

	UPROPERTY(VisibleAnywhere) TObjectPtr<USpringArmComponent> Boom;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UCameraComponent> ThirdCam;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UCameraComponent> FirstCam;
	UPROPERTY() TArray<FLabGear> Gear;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Belt;
	FVector BeltOffset = FVector(0.f, 0.f, -9.f);  // from the pelvis bone, actor axes (cm): on the trousers, below the jumper
	float BeltScale = 1.12f;
	UPROPERTY() TObjectPtr<UMaterialInterface> LeatherBase;

	/** Crouch loops of the Game Animation Sample, played directly (the template anim graph has no crouch); M1 replaces
	 *  this with the sample's motion matching. Index: 0 idle, 1 forward, 2 back, 3 left, 4 right. */
	UPROPERTY() TArray<TObjectPtr<UAnimSequenceBase>> CrouchAnims;
	UPROPERTY() TSubclassOf<UAnimInstance> StandAnim;
	int32 CrouchPlaying = INDEX_NONE;                        // made for the guard (Jan); Pieter is wider
	FRotator BeltTurn = FRotator::ZeroRotator;

	/** The visible body: a MetaHuman actor whose parts follow this character's (hidden) mannequin skeleton. */
	UPROPERTY(EditAnywhere, Category = "Lab") TSubclassOf<AActor> BodyClass;
	UPROPERTY() TObjectPtr<AActor> Body;
	UPROPERTY() TArray<TObjectPtr<UPrimitiveComponent>> HeadParts;

	UPROPERTY() TObjectPtr<UInputMappingContext> Context;
	UPROPERTY() TObjectPtr<UInputAction> MoveAction;
	UPROPERTY() TObjectPtr<UInputAction> LookAction;
	UPROPERTY() TObjectPtr<UInputAction> JumpAction;
	UPROPERTY() TObjectPtr<UInputAction> ViewAction;
	UPROPERTY() TObjectPtr<UInputAction> ShoulderAction;
	UPROPERTY() TObjectPtr<UInputAction> HolsterAction;
	UPROPERTY() TObjectPtr<UInputAction> SprintAction;
	UPROPERTY() TObjectPtr<UInputAction> CrouchAction;
	UPROPERTY() TArray<TObjectPtr<UInputAction>> GearActions;

	bool bFirstPerson = false;
	float Shoulder = 1.f;
	int32 InHand = INDEX_NONE;
};
