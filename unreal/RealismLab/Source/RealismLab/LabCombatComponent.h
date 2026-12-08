#pragma once

#include "Components/ActorComponent.h"
#include "LabCombatComponent.generated.h"

class UInputAction;
class UInputMappingContext;
class USoundBase;
class USoundAttenuation;
class UMaterialInterface;
class UStaticMesh;
class UAnimSequenceBase;

/**
 * Game M2 "Vuurgevechten": health and shooting for a player (and later the enemies). Left mouse fires the gun in the
 * hand (rifle automatic, pistol per click), R reloads. The server traces every shot (from the view, then from the
 * muzzle to that point), deals the damage and tells everyone where it hit; the shooter sees the flash, hears the
 * shot and feels the recoil at once. Damage: rifle 35, pistol 25, head x3. At 0 health the player goes down.
 */
UCLASS(ClassGroup = (Lab), meta = (BlueprintSpawnableComponent))
class REALISMLAB_API ULabCombatComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	ULabCombatComponent();

	UFUNCTION(BlueprintPure, Category = "Lab") float GetHealth() const { return Health; }
	UFUNCTION(BlueprintPure, Category = "Lab") bool IsDown() const { return bDown; }
	UFUNCTION(BlueprintPure, Category = "Lab") bool IsReloading() const { return bReloading; }
	UFUNCTION(BlueprintPure, Category = "Lab") bool IsInCover() const { return bInCover; }
	/** Rounds in the magazine / in reserve of the gun in the hand (-1: no gun in the hand). */
	int32 GetMag() const;
	int32 GetReserve() const;
	/** Full magazine size of the gun in the hand (-1: none). */
	int32 GetMagSize() const;
	/** 0..1, how recently we were hit (for the HUD's red edge). */
	float GetHurt() const { return Hurt; }

	/** Server: a bullet hit this actor (Bone: "head" for a head shot). */
	void ApplyHit(float Damage, bool bHead, const FVector& Dir, AActor* By);
	/** Server: fire weapon 0 (rifle) or 1 (pistol) from Start along Dir (players: the view; enemies: their eyes). */
	void Fire(int32 Weapon, const FVector& Start, const FVector& Dir);
	/** Server: a car at Velocity (cm/s) ran into him: knocked over above ~12 km/h, else shoved aside. */
	void HitByVehicle(const FVector& Velocity, AActor* Car);
	/** Rafi 30-11: start again at the start point (down with nobody to help, or stuck): full health and ammo. */
	void RequestRespawn();
	/** Pause menu: four enemies down the street ahead (server). */
	void RequestEnemies();
	/** R (players) or an empty magazine (enemies). */
	void Reload();
	/** Server: someone (By) starts helping this downed player up; done after ReviveTime if he stays close. */
	void StartRevive(AActor* By);
	UFUNCTION(BlueprintPure, Category = "Lab") bool IsBeingRevived() const { return bReviving; }
	/** Where the downed body lies (the ragdoll's pelvis). */
	FVector GetDownLocation() const;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
	int32 WeaponInHand() const;          // 0 rifle, 1 pistol, else INDEX_NONE
	FVector Muzzle(int32 Weapon) const;
	void BindInput();
	void MapKeys();
	void TriggerDown();
	void TriggerUp() { bTrigger = false; }
	void FireLocal();
	void ToggleCover();
	void LeaveCover();
	void KeepCover();                     // every tick in cover: stay at the wall, stop at its end, crouch/stand
	UFUNCTION(Server, Reliable) void ServerSetCover(bool bOn, FVector_NetQuantize At, FVector_NetQuantizeNormal Normal, bool bLow);
	void PlayShotFx(int32 Weapon, const FVector& From, const FVector& To, const FVector& Normal, uint8 Surface, bool bMuzzle);
	void FinishReload();
	void PlayReloadSounds(int32 Weapon);

	UFUNCTION(Server, Reliable) void ServerFire(int32 Weapon, FVector_NetQuantize Start, FVector_NetQuantizeNormal Dir);
	UFUNCTION(Server, Reliable) void ServerReload();
	UFUNCTION(Server, Reliable) void ServerRespawn();
	UFUNCTION(Server, Reliable) void ServerEnemies();
	UFUNCTION(NetMulticast, Reliable) void MulticastPasserbyHit(AActor* Person, FVector_NetQuantize At, FVector_NetQuantizeNormal Dir);
	UFUNCTION(NetMulticast, Unreliable) void MulticastShot(int32 Weapon, FVector_NetQuantize From, FVector_NetQuantize To, FVector_NetQuantizeNormal Normal, uint8 Surface);
	UFUNCTION(Client, Unreliable) void ClientHurt(FVector_NetQuantizeNormal Dir);
	UFUNCTION() void OnRep_Down();
	UFUNCTION() void OnRep_Reloading();
	UFUNCTION(NetMulticast, Unreliable) void MulticastFlinch(FVector_NetQuantizeNormal Dir);
	void PlayAction(UAnimSequenceBase* Clip, float Weight) const;

	UPROPERTY(Replicated) float Health = 100.f;
	UPROPERTY(ReplicatedUsing = OnRep_Down) bool bDown = false;
	/** The push the body gets as it goes down (velocity change, cm/s): a bullet's nudge or a car's blow. */
	UPROPERTY(Replicated) FVector_NetQuantize10 DownPush = FVector::ZeroVector;
	UPROPERTY(ReplicatedUsing = OnRep_Reloading) bool bReloading = false;
	UPROPERTY(Replicated) bool bReviving = false;
	UPROPERTY(Replicated) TArray<int32> Mag;        // per weapon (0 rifle, 1 pistol)
	UPROPERTY(Replicated) TArray<int32> Reserve;

	UPROPERTY() TObjectPtr<UInputMappingContext> Context;
	UPROPERTY() TObjectPtr<UInputAction> FireAction;
	UPROPERTY() TObjectPtr<UInputAction> ReloadAction;
	UPROPERTY() TObjectPtr<UInputAction> CoverAction;
	UPROPERTY() TObjectPtr<UInputAction> RespawnAction;
	UPROPERTY() TArray<TObjectPtr<USoundBase>> ShotSounds;           // per weapon (fallback: our own synthesized ones)
	// Rafi 30-11: real recordings (Fab "Free Weapon Sound Effects", SoundLab1, Standard License): per weapon three shot
	// variations, two tails (the street's echo), and the reload steps
	UPROPERTY() TArray<TObjectPtr<USoundBase>> RifleShots;
	UPROPERTY() TArray<TObjectPtr<USoundBase>> PistolShots;
	UPROPERTY() TArray<TObjectPtr<USoundBase>> RifleTails;
	UPROPERTY() TArray<TObjectPtr<USoundBase>> PistolTails;
	UPROPERTY() TArray<TObjectPtr<USoundBase>> RifleReloadSteps;
	UPROPERTY() TArray<TObjectPtr<USoundBase>> PistolReloadSteps;
	UPROPERTY() TArray<TObjectPtr<USoundBase>> ReloadSounds;
	UPROPERTY() TObjectPtr<USoundBase> DrySound;
	UPROPERTY() TObjectPtr<USoundBase> StoneSound;
	UPROPERTY() TObjectPtr<USoundBase> FleshSound;
	UPROPERTY() TObjectPtr<USoundAttenuation> ShotAttenuation;
	UPROPERTY() TObjectPtr<USoundAttenuation> SuppressedAttenuation;
	UPROPERTY() TObjectPtr<UMaterialInterface> HoleMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> FlashMaterial;
	UPROPERTY() TObjectPtr<UStaticMesh> FlashMesh;
	UPROPERTY() TArray<TObjectPtr<UAnimSequenceBase>> FireClips;      // per weapon
	UPROPERTY() TArray<TObjectPtr<UAnimSequenceBase>> ReloadClips;
	UPROPERTY() TArray<TObjectPtr<UAnimSequenceBase>> FrontHits;
	UPROPERTY() TObjectPtr<UAnimSequenceBase> BackHit;

	bool bBound = false;
	bool bTrigger = false;
	bool bFiredThisPress = false;
	float NextShot = 0.f;          // world time
	float ServerNextShot = 0.f;
	float Hurt = 0.f;
	FTimerHandle ReloadTimer;
	// cover (Q): against a wall or behind something low (crouched; standing up to aim over it)
	bool bInCover = false;
	bool bLowCover = false;
	bool bCoverCrouched = false;
	FVector CoverNormal = FVector::ZeroVector;
	FVector LastCoverPos = FVector::ZeroVector;
	FTimerHandle ReviveTimer;
	TWeakObjectPtr<AActor> Reviver;
	FVector MeshRelLoc = FVector::ZeroVector;      // the mannequin's place in the capsule, back after getting up
	FRotator MeshRelRot = FRotator::ZeroRotator;
	FName MeshProfile;
	void FinishRevive();
	void GoDown();
};
