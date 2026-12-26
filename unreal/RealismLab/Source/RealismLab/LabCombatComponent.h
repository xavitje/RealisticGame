#pragma once

#include "Components/ActorComponent.h"
#include "LabCombatComponent.generated.h"

class UInputAction;
class UInputMappingContext;
class USoundBase;
class USoundAttenuation;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UAnimSequenceBase;
class APawn;

/** Whole-body clips of the heist melee (LabMelee.cpp loads /Game/Anim/Melee/<name>_Pieter). */
enum class ELabBodyClip : uint8 { PunchL, PunchR, HitFace, Dodge, Takedown, TakenDown, Whistle, Carry, Drag, Count };
enum class ELabMeleeSound : uint8 { Punch1, Punch2, Swish, BodyFall, Whistle, Lockpick, ChainGrip, ChainCut, Till, Scanner, Eat, Count };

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
	/** Server: food, or a night's sleep. Not for someone who is down. */
	void Heal(float Amount) { Health = Health > 0.f ? FMath::Min(100.f, Health + Amount) : Health; }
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
	/** Server: a car at Velocity (cm/s) ran into him: knocked over from DownKmh on, else shoved aside. Guards and police get
	 *  up again by themselves after 8 s and go on. */
	void HitByVehicle(const FVector& Velocity, AActor* Car, float DownKmh = 12.f);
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

	// ---- heist (Rafi 13-12): fists, dodge, the takedown from behind, carrying / dragging a body, whistling (LabMelee.cpp)
	/** Left mouse with empty hands: a punch (server: who is hit in front of him). Guards use it too. */
	void Punch();
	/** Dodge key (DodgeLocal): a quick step sideways / back (the move keys pick the side); a punch misses meanwhile. */
	bool IsDodging() const;
	/** Whistle key: a short whistle; guards that hear it come and look where it came from. */
	void Whistle();
	/** Server: a melee / stealth sound (ELabMeleeSound) at At on every machine. */
	UFUNCTION(NetMulticast, Unreliable) void MulticastSound(uint8 Sound, FVector_NetQuantize At);
	/** Server: play a whole-body melee clip on every machine (punch, dodge, takedown, being taken down). */
	UFUNCTION(NetMulticast, Reliable) void MulticastBodyClip(uint8 Clip);
	/** Server: this pawn takes Victim down from behind (both clips, he goes limp at the end). */
	void StartTakedown(APawn* Victim);
	bool IsBusy() const;
	/** A whole-body clip (punch, dodge, takedown ...) plays on this machine: the hand IK lets go of the item. */
	bool IsPlayingBodyClip() const { return GetWorld() && GetWorld()->GetTimeSeconds() < BodyClipUntil; }       // in a takedown or a punch: no walking, no other action
	/** Server: start / stop hauling a knocked-out body: drag by the collar, or over the shoulder (bCarry). */
	void StartHaul(APawn* Body, bool bCarry);
	void StopHaul();
	APawn* GetHauled() const { return Hauled; }
	/** Server: this player shot or hit someone less than Secs ago. */
	bool HurtSomeone(float Secs) const { return LastHurt >= 0.f && GetWorld()->GetTimeSeconds() - LastHurt < Secs; }
	bool IsCarrying() const { return Hauled && bHaulCarry; }
	/** A body being hauled by someone (so nobody else grabs it, and its pass prompt still works). */
	bool IsHauledBySomeone() const;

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
	// stap 19 (Rafi 14-12): per surface, tools/props/impact_fx.py
	UPROPERTY() TObjectPtr<USoundBase> BrickSound;
	UPROPERTY() TObjectPtr<USoundBase> PlasterSound;
	UPROPERTY() TObjectPtr<USoundBase> GlassSound;
	UPROPERTY() TObjectPtr<UMaterialInterface> GlassMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> DustMaterial;
	/** Surface code of a hit by its material's name: 1 stone, 3 brick, 4 plaster, 5 glass. */
	static uint8 SurfaceOf(const FHitResult& H, const FVector& Path);
	void SpawnDust(const FVector& At, const FVector& Normal, const FLinearColor& Color);
	UPROPERTY() TObjectPtr<USoundAttenuation> ShotAttenuation;
	UPROPERTY() TObjectPtr<USoundAttenuation> SuppressedAttenuation;
	UPROPERTY() TObjectPtr<UMaterialInterface> HoleMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> FlashMaterial;
	UPROPERTY() TObjectPtr<UStaticMesh> FlashMesh;
	// one muzzle light and star and a ring of dust puffs, reused shot after shot (no new components per shot at 11 shots/s)
	UPROPERTY() TObjectPtr<UPointLightComponent> FlashLight;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> FlashStar;
	FTimerHandle FlashTimer;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> DustPuffs;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> DustMids;
	TArray<uint32> DustUse;          // per puff: which spawn owns it now (an older ticker lets go of a reused puff)
	int32 DustNext = 0;
	UPROPERTY() TArray<TObjectPtr<UAnimSequenceBase>> FireClips;      // per weapon
	UPROPERTY() TArray<TObjectPtr<UAnimSequenceBase>> ReloadClips;
	UPROPERTY() TArray<TObjectPtr<UAnimSequenceBase>> FrontHits;
	UPROPERTY() TObjectPtr<UAnimSequenceBase> BackHit;

	bool bBound = false;
	bool bTrigger = false;
	bool bFiredThisPress = false;
	float NextShot = 0.f;          // world time
	float ServerNextShot = 0.f;
	float LastHurt = -1.f;
	float Hurt = 0.f;
	FTimerHandle ReloadTimer;
	// cover (Q): against a wall or behind something low (crouched; standing up to aim over it)
	bool bInCover = false;
	bool bLowCover = false;
	bool bCoverCrouched = false;
	FVector CoverNormal = FVector::ZeroVector;
	FVector LastCoverPos = FVector::ZeroVector;
	FTimerHandle ReviveTimer;
	/** Up again after a car knocked him over (guards, police). */
	void BackUpAfterCar(float NewHealth, TWeakObjectPtr<APawn> By);
	TWeakObjectPtr<AActor> Reviver;
	FVector MeshRelLoc = FVector::ZeroVector;      // the mannequin's place in the capsule, back after getting up
	FRotator MeshRelRot = FRotator::ZeroRotator;
	FName MeshProfile;
	void FinishRevive();
	void GoDown();

	// ---- melee (LabMelee.cpp)
	void LoadMelee();
	void PlayBodyClipLocal(uint8 Clip);
	void TickMelee(float DeltaTime);
	void DodgeLocal();
	void WhistleLocal() { Whistle(); }
	void LampLocal();
	void LandPunch();
	UFUNCTION(Server, Reliable) void ServerPunch();
	UFUNCTION(Server, Reliable) void ServerDodge(FVector_NetQuantizeNormal Dir);
	UFUNCTION(Server, Reliable) void ServerWhistle();
	UPROPERTY() TArray<TObjectPtr<UAnimSequenceBase>> BodyClips;      // ELabBodyClip order
	UPROPERTY() TArray<TObjectPtr<USoundBase>> MeleeSounds;           // ELabMeleeSound order
	UPROPERTY() TObjectPtr<UInputAction> DodgeAction;
	UPROPERTY() TObjectPtr<UInputAction> WhistleAction;
	UPROPERTY() TObjectPtr<UInputAction> CarryAction;
	UPROPERTY() TObjectPtr<UInputAction> LampAction;
	void CarryLocal() { ServerCarry(); }
	UFUNCTION(Server, Reliable) void ServerCarry();
	UPROPERTY() TObjectPtr<class UPhysicsHandleComponent> Handle;
	UPROPERTY(Replicated) TObjectPtr<APawn> Hauled;
	UPROPERTY(Replicated) bool bHaulCarry = false;
	UPROPERTY(Replicated) float DodgeUntil = 0.f;      // server world time
	UPROPERTY(Replicated) float BusyUntil = 0.f;
	float NextPunch = 0.f;
	float BodyClipUntil = 0.f;      // this machine: when the whole-body clip blends back to the walk
	bool bFrozeBusy = false;        // this machine stopped his movement for a takedown
	int32 PunchSide = 0;
	TWeakObjectPtr<APawn> TakedownVictim;
	TWeakObjectPtr<APawn> HandleBody;          // the body the local physics handle holds (each machine its own ragdoll)
	friend class ALabGuardController;
};
