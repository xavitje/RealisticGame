#pragma once

#include "Components/ActorComponent.h"
#include "InputActionValue.h"
#include "LabPlayerComponent.generated.h"

class ACharacter;
class UCameraComponent;
class UStaticMeshComponent;
class UInputAction;
class UInputMappingContext;
class UMaterialInterface;
class UAnimSequenceBase;

/** Rafi 30-11: the player chooses the rifle's sight and a suppressor (pause menu, "Uitrusting"); replicated. */
UENUM()
enum class ELabSight : uint8
{
	Iron,      // the rifle's own front sight post
	Holo,      // holographic sight (Rafi's Fab model), default
	Scope,     // ACOG-style magnifying scope (~3.5x)
};

USTRUCT()
struct FLabLoadout
{
	GENERATED_BODY()

	UPROPERTY() ELabSight RifleSight = ELabSight::Holo;
	UPROPERTY() bool bSuppressor = false;
};

/** One piece of gear the player carries visibly on the body (plan: GTA-style, no inventory grid). */
USTRUCT()
struct FLabGear
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<UStaticMeshComponent> Mesh;
	FName HolsterBone;
	FTransform HolsterOffset;   // from the bone's position, in actor axes (X forward, Y right, Z up; cm)
	FTransform HandOffset;      // from the right hand, in actor axes
};

/**
 * Game M1: everything that makes a Game Animation Sample character (motion matching, crouch, sprint, traversal,
 * replication) into our player, added to BP_LabPlayer (child of SandboxCharacter_CMC):
 * - Pieter (MetaHuman) as the visible body, following the sample's mannequin skeleton (leader pose);
 * - first person on V (third person stays the sample's own camera);
 * - gear on the body (rifle, pistol, flashlight, belt); 1-3 takes an item in the right hand, again or X puts it back.
 *   Which item is in the hand is replicated, so other players see it.
 */
UCLASS(ClassGroup = (Lab), meta = (BlueprintSpawnableComponent))
class REALISMLAB_API ULabPlayerComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	ULabPlayerComponent();

	UFUNCTION(BlueprintCallable, Category = "Lab") void ToggleView();
	UFUNCTION(BlueprintCallable, Category = "Lab") void ToggleGear(int32 Index);
	UFUNCTION(BlueprintPure, Category = "Lab") bool IsFirstPerson() const { return bFirstPerson; }
	UFUNCTION(BlueprintPure, Category = "Lab") int32 GetGearInHand() const { return InHand; }
	UFUNCTION(BlueprintPure, Category = "Lab") bool IsAiming() const { return bAiming; }
	/** First person with the rifle: 0 .. 1 how far into the red dot sight (the HUD draws it). */
	float GetScopeAlpha() const;
	const FLabLoadout& GetLoadout() const { return Loadout; }
	/** Pause menu: next sight (iron -> holo -> scope), suppressor on/off. Saved for the next game too. */
	void CycleSight();
	void ToggleSuppressor();
	/** The torch (item 3): left mouse switches it on/off while in the hand; the others see the beam too. */
	void SetLamp(bool bOn);
	bool IsLampOn() const { return bLampOn; }
	/** A shot: the first-person gun kicks back and up (pistol harder). */
	void Kick(float Strength) { KickAlpha = FMath::Min(1.f, KickAlpha + Strength); }
	/** A shot without aiming (every client): the gun comes up from rest, points ahead for a moment, then sinks back. */
	void NoteShot();
	/** The gun/lamp in the right hand (null: empty hands), and the MetaHuman body actor (for shot traces). */
	UStaticMeshComponent* GetHandMesh() const { return Gear.IsValidIndex(InHand) ? Gear[InHand].Mesh.Get() : nullptr; }
	AActor* GetBody() const { return Body; }
	AActor* GetCarried() const { return Carried; }
	/** Heist: 0..1 how close a guard or camera is to spotting him (server sets it, ALabHeistState). */
	float GetSeen() const { return Seen; }
	void SetSeen(float V, bool bCamera) { Seen = V; bSeenByCamera = bCamera; }
	bool IsSeenByCamera() const { return bSeenByCamera; }
	void SetCardLevel(int32 V) { CardLevel = V; }
	USkeletalMeshComponent* GetVisible() const { return Visible; }
	/** The bag straps on spine_03: Offset in "upright, X ahead" axes, its scale X across, Y front to back, Z up (lab.straps). */
	void FitStraps(const FTransform& Offset);
	void TestBody(const FString& Name, bool bGeared);      // lab.body
	/** Server, enemies: raise the gun (aim pose, faces its focus). */
	void SetAimingAI(bool bOn);
	/** CharacterInputState.<Prefix>... of the Game Animation Sample (WantsToCrouch, WantsToAim, ...). */
	void SetSampleFlag(const TCHAR* Prefix, bool bOn);
	/** One-shot upper-body clip on the visible body (fire kick, reload, hit reaction). */
	void PlayAction(UAnimSequenceBase* Clip, float Weight = 1.f);
	/** E: pick up the nearest loose item (actor tagged "lab_pickup") within reach, or put down what is on the back. */
	UFUNCTION(BlueprintCallable, Category = "Lab") void Interact();

	/** The visible body: a MetaHuman actor whose parts follow the owner's (hidden) mannequin skeleton. */
	UPROPERTY(EditAnywhere, ReplicatedUsing = OnRep_BodyClass, Category = "Lab") TSubclassOf<AActor> BodyClass;
	UFUNCTION() void OnRep_BodyClass();        // other clothes from the shop: the body is built again, the gear moves over
	/** What he paid for at the barber and the clothing shop: indices into ALabShop::Cuts, Colours and Outfits. */
	UPROPERTY(ReplicatedUsing = OnRep_Haircut) uint8 Haircut = 0;
	UPROPERTY(ReplicatedUsing = OnRep_Haircut) uint8 HairColour = 0;
	UPROPERTY(Replicated) uint8 Outfit = 0;
	UFUNCTION() void OnRep_Haircut();
	/** This machine: how he would look in it, before paying (Haircut, HairColour, Outfit: back to his own). Shortcut: clothes
	 *  tried on by the host are seen by the others as well, BodyClass being replicated. */
	void TryLook(int32 Cut, int32 Colour, int32 NewOutfit);
	/** This machine: a camera in front of him while he chooses; Turn: degrees further round him. */
	void Mirror(bool bOn);
	void PlaceMirror(bool bFace, float Turn);
	UFUNCTION(Server, Reliable) void ServerBuyLook(uint8 Cut, uint8 Colour, uint8 NewOutfit);

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	ACharacter* Owner() const;
	void BuildGear();
	void SpawnBody();
	void BindInput();
	void MapKeys();
	void ApplyView();
	void HideBody();             // hides the body in first person, and the hair under the balaclava
	/** Eye = null: first person, held by the camera; else third person, held in front of the body's eyes (world). */
	void PlaceViewModel(FLabGear& G, const FTransform* Eye = nullptr);
	void BuildFirstPersonArms();
	void HoldPistol(FLabGear& G);
	void PlaceHands(FLabGear& G, bool bViewModel);
	void PlaceShoulderCam();
	void PlaceGear();                      // every item at its holster, the one in the hand at the hand
	FTransform BagOnBack(const USkeletalMeshComponent* M) const;      // where the carried bag hangs, from spine_03
	TWeakObjectPtr<AActor> Worn;           // what WornAt was worked out for
	TWeakObjectPtr<const USkeletalMeshComponent> WornOn;
	FTransform WornAt;
	void SlingRifle();                     // the rifle on the back (beside the bag when he carries one)
	void Holster() { ToggleGear(INDEX_NONE); }
	friend class ULabSwimComponent;      // puts the gun away when you land in the water
	friend class ALabCar;
	friend class ALabShop;               // pays, sells and tells (LabShop.h)
	friend class ALabGuardController;    // a guard tells you to put your gun away (ClientNotice)
	friend class ALabEnemyController;    // the police shout "staan blijven" (ClientNotice)
	friend class ALabHeistState;         // caught / escaped (ClientNotice)
	void Pause();
	void ToggleMap();
	UFUNCTION(Server, Reliable) void ServerSetInHand(int32 Index);
	UFUNCTION(Server, Reliable) void ServerInteract();
	UFUNCTION(Server, Reliable) void ServerPutDown();
	static FString PutDownPrompt();
	float HoldSince = -1.f, CarriedAt = -100.f;      // this machine only: the use key held to put the bag down
	TWeakObjectPtr<AActor> SeenCarried;
public:
	/** Rafi 1-12: the code typed on a museum door's keypad (ULabKeypadWidget). */
	UFUNCTION(Server, Reliable) void ServerEnterCode(class AMuseumDoor* Door, const FString& Typed);
	/** The highest access card the player carries (0 = none); museum staff doors want a level. */
	int32 GetCardLevel() const { return CardLevel; }
	/** Heist step 3: 0..1 while taking loot (E held still), -1 otherwise; euros in the bag on his back. */
	float GetActionProgress() const;
	/** Server: at the chain of the back gate with his bolt cutters now, or less than Secs ago (an offence by day too). */
	bool CutChain(float Secs) const { return LastCutting >= 0.f && GetWorld()->GetTimeSeconds() - LastCutting < Secs; }
	int32 GetBagValue() const { return BagValue; }
	/** Step 4 payout: euros earned (the fence's share of sold loot), saved per player on his own machine. */
	int32 GetSaldo() const { return Saldo; }
	bool IsArriving() const { return bArriving; }
	int32 WareInView() const;
	/** Rafi 25-12: food (indices for ALabShop::Food): taken from a shelf but not paid yet, and his own. */
	UPROPERTY(Replicated) TArray<uint8> Basket;
	UPROPERTY(Replicated) TArray<uint8> Pocket;
	/** Server, a cashier: 1 = hands up, 2 = a hand in the till at At, 0 = at ease. */
	void SetClerkPose(uint8 Pose, const FVector& At) { ClerkPose = Pose; ClerkTill = At; }
	/** In bed with the alarm clock at this hour, < 0: awake. The clock jumps once every player on his feet is in bed. */
	float GetWakeAt() const { return WakeAt; }
	UFUNCTION(Server, Reliable) void ServerSleep(float Hour);
	/** Rafi 29-12, the list of cars (K): this model ahead of him, or in the place of the car he faces (InPlaceOf). */
	UFUNCTION(Server, Reliable) void ServerCar(FName Model, AActor* InPlaceOf);
	void ToggleCars();
	/** Server: the night is over (or the alarm broke it off). */
	void WakeUp(bool bRested);
	/** The picture goes black (true) or comes back, with the alarm clock's sound. */
	UFUNCTION(Client, Reliable) void ClientSleep(bool bAsleep, bool bRing);
	/** Bought at the fence (bit = index in LabWares, LabPlayerComponent.cpp), saved with the balance. */
	bool Owns(int32 Ware) const { return (Owned & (1 << Ware)) != 0; }
	/** The balaclava is on: cameras take twice as long; by day it is an offence. */
	bool IsMasked() const { return bMasked; }
	/** Rafi 1-12 ("je moet E spammen tot de deur opengaat"): what E would do right now, for the line on screen
	 *  ("E: deur openen", "E: code intypen", "E: pas scannen", ...); empty when nothing is within reach. */
	FString GetInteractPrompt() const;
private:
	UFUNCTION(Client, Reliable) void ClientOpenKeypad(class AMuseumDoor* Door);
	UFUNCTION(Client, Reliable) void ClientCodeResult(bool bOk);
	UFUNCTION(Client, Reliable) void ClientNotice(const FString& Text);
	/** Scouting: two seconds of looking at a camera, a keypad, a guard or the security desk notes it (this machine looks, the server notes). */
	void Scout(const APlayerController* PC);
	UFUNCTION(Server, Reliable) void ServerNote(AActor* What);
	UFUNCTION(Client, Reliable) void ClientNoted(FName Sheet);
	TWeakObjectPtr<AActor> ScoutAt;
	double ScoutSince = 0.0;
	double NextScout = 0.0;
	/** The plan board, when you stand in front of it and look at it. */
	class ALabPlanBoard* BoardInView() const;
	/** No wall between the eyes and At (a hit on A itself or within Slack cm of At is fine). */
	bool NoWallTo(const AActor* A, const FVector& At, float Slack) const;
	UFUNCTION(Server, Reliable) void ServerSetAiming(bool bOn);
	UFUNCTION() void OnRep_Aiming();
	bool GetSampleFlag(const TCHAR* Prefix) const;
	UFUNCTION() void OnRep_InHand() { PlaceGear(); }
	UFUNCTION() void OnRestarted(APawn* Pawn);   // possessed by a local player: camera and input
	void TestArgs();
	void UpdateStrafe();                       // -LabGear=2 -LabFirst -LabShot=30 -LabShotFile=... (tools/unreal/game_shots.sh)

	UPROPERTY() TArray<FLabGear> Gear;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Belt;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Straps;
	UPROPERTY() TObjectPtr<UMaterialInterface> LeatherBase;
	UPROPERTY() TObjectPtr<AActor> Body;
	UPROPERTY() TArray<TObjectPtr<UPrimitiveComponent>> HeadParts;
	/** First person: a camera actor at Pieter's eyes, made the view target (the sample's own camera stays on). */
	UPROPERTY() TObjectPtr<class ACameraActor> FirstCam;
	/** Third person while aiming: over the right shoulder (PlaceShoulderCam every tick). */
	UPROPERTY() TObjectPtr<class ACameraActor> ShoulderCam;
	/** First person (Rafi 30-11, like fps shooters): own arms + sleeves hanging from the camera, holding the gun that
	 *  hangs from the camera too; the full body is hidden from the own camera (its shadow stays). */
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> FPArms;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> FPSleeves;
	/** What the player sees: the MetaHuman's Body (runs ULabBodyAnimInstance), or the driver if there is no body. */
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Visible;
	/** Upper-body pose per gear item while it is in the hand (null: none). */
	UPROPERTY() TArray<TObjectPtr<UAnimSequenceBase>> HoldPoses;     // aim pose per item
	UPROPERTY() TArray<TObjectPtr<UAnimSequenceBase>> LowPoses;      // low-ready pose per item

	UPROPERTY() TObjectPtr<UInputMappingContext> Context;
	UPROPERTY() TObjectPtr<UInputAction> ViewAction;
	UPROPERTY() TObjectPtr<UInputAction> HolsterAction;
	UPROPERTY() TObjectPtr<UInputAction> InteractAction;
	UPROPERTY() TObjectPtr<UInputAction> PauseAction;
	UPROPERTY() TObjectPtr<UInputAction> MapAction;
	UPROPERTY() TObjectPtr<UInputAction> MaskAction;
	UPROPERTY() TObjectPtr<UInputAction> EatAction;
	UPROPERTY() TObjectPtr<UInputAction> CarsAction;
	UPROPERTY() TArray<TObjectPtr<UInputAction>> GearActions;

	UPROPERTY(ReplicatedUsing = OnRep_InHand) int32 InHand = INDEX_NONE;
	/** Right mouse with an item in the hand: aim pose and the small crosshair (replicated for the other players). */
	UPROPERTY(ReplicatedUsing = OnRep_Aiming) bool bAiming = false;
	/** The item on the back (server sets it; the item actor replicates its own attachment). */
	UPROPERTY(ReplicatedUsing = OnRep_Carried) TObjectPtr<AActor> Carried;
	bool bCamInBag = false;      // this machine only: the camera stands in the bag on his back
	UFUNCTION() void OnRep_Carried(AActor* Before);
	/** The bag on the back: not in the own first-person view (the body is hidden there too), its shadow stays. */
	void ShowBag(AActor* Bag);
	UPROPERTY(Replicated) int32 CardLevel = 0;
	UPROPERTY(Replicated) float Seen = 0.f;
	UPROPERTY(Replicated) bool bSeenByCamera = false;
	UPROPERTY(Replicated) float ActionProgress = -1.f;
	UPROPERTY(Replicated) int32 BagValue = 0;
	UPROPERTY(Replicated) int32 Saldo = 0;
	UPROPERTY(Replicated) int32 Owned = 0;
	UPROPERTY(Replicated) float WakeAt = -1.f;
	FVector SleptAt = FVector::ZeroVector;      // server: walked away from here = out of bed
	UPROPERTY(ReplicatedUsing = OnRep_Masked) bool bMasked = false;
	UFUNCTION() void OnRep_Masked();       // puts it on his head, hair away
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Mask;
	UPROPERTY(Replicated) int32 BagPieces = 0;
	/** His own big bag, once it is out this game (one at a time). */
	UPROPERTY(Replicated) TObjectPtr<AActor> BigBag;
	UFUNCTION(Server, Reliable) void ServerSetSaldo(const FString& Character, int32 Saved, int32 SavedOwned, uint8 Cut, uint8 Colour, uint8 NewOutfit);
	void SetLook(int32 Cut, int32 Colour, int32 NewOutfit);      // server
	UFUNCTION(Client, Reliable) void ClientSaveLook(uint8 Cut, uint8 Colour, uint8 NewOutfit);
	void ShowHair(int32 Cut, int32 Colour);
	int32 ShownCut = 0;
	UPROPERTY() TObjectPtr<class UGroomAsset> OwnGroom;      // the hair his body came with
	UPROPERTY() TObjectPtr<class UGroomBindingAsset> OwnBinding;
	UPROPERTY() TArray<TObjectPtr<UMaterialInterface>> OwnHair;
	bool bMirror = false, bMirrorFirst = false;
	UPROPERTY()
	TObjectPtr<class UPointLightComponent> MirrorLight;
	float MirrorYaw = 0.f;
	UFUNCTION(Client, Reliable) void ClientSaveSaldo(int32 NewSaldo, int32 NewOwned);
	/** Server: his share of the loot. Before his own balance has come in it waits, or it would overwrite his savings. */
	void Earn(int32 Amount);
	/** Replicated to the owner: the client sends his balance until the server has it (20-12: sent once from OnRestarted,
	 *  before the server knew whose pawn it was, the RPC was dropped and a client player stayed at EUR 0). */
	UPROPERTY(Replicated) bool bSaldoIn = false;
	UPROPERTY(Replicated) FGuid WorldId;                  // whose world this is: his character and money here (ULabSaves)
	UPROPERTY(Replicated) FString WorldTitle;
	UPROPERTY(ReplicatedUsing = OnRep_Arriving) bool bArriving = false;      // not to be seen before the character he plays is known
	UFUNCTION() void OnRep_Arriving();
	void Arrive();                                        // server: tells him the world and waits for his character
	double NextSaldoSend = 0.0;
	void SendSaldo();
	int32 Owed = 0;
	UFUNCTION(Server, Reliable) void ServerToggleMask();
	void ToggleMask() { ServerToggleMask(); }
	UFUNCTION(Server, Reliable) void ServerEat();
	void Eat() { ServerEat(); }
	/** Server: takes Amount off the balance, false when he has not got it. */
	bool Spend(int32 Amount);
	UPROPERTY(Replicated) uint8 ClerkPose = 0;
	UPROPERTY(Replicated) FVector_NetQuantize ClerkTill = FVector::ZeroVector;
	UPROPERTY(Replicated) bool bCivilian = false;      // a cashier: no gear on the body
	float HandsUp = 0.f, HandInTill = 0.f;             // 0..1, moving there
	void PlaceClerkHands(class ULabBodyAnimInstance* A, float Dt);
	/** What lies on the fence's table where he looks (actors tagged lab_koop_<ware>), or INDEX_NONE. */
	/** A bed or the handbook in the base that he stands at and looks at. */
	bool BedInView() const;
	bool BookInView() const;
	void Buy(int32 Ware);
	bool IsBagFull() const;
	TWeakObjectPtr<class ALabLoot> ActionLoot;
	TWeakObjectPtr<class AMuseumDoor> ActionDoor;      // the lock he is picking (Rafi 13-12) or the chain he is cutting
	float LastCutting = -1.f;
	float ActionStart = 0.f;
	void TickHeist();
	UPROPERTY(ReplicatedUsing = OnRep_Loadout) FLabLoadout Loadout;
	UPROPERTY(ReplicatedUsing = OnRep_Lamp) bool bLampOn = false;
	UPROPERTY() TObjectPtr<class USpotLightComponent> Beam;
	UFUNCTION() void OnRep_Lamp();
	UFUNCTION(Server, Reliable) void ServerSetLamp(bool bOn);
	UPROPERTY() TObjectPtr<UStaticMeshComponent> SightPart;      // on the rifle, at the identity: the parts share its frame
	UPROPERTY() TObjectPtr<UStaticMeshComponent> MuzzlePart;
	UFUNCTION() void OnRep_Loadout() { ApplyLoadout(); }
	UFUNCTION(Server, Reliable) void ServerSetLoadout(FLabLoadout L);
	void ApplyLoadout();
	void SetLoadout(const FLabLoadout& L);
	bool bFirstPerson = false;
	bool bAimLatch = false;          // settings "Aim: toggle"
	bool bLocalSetup = false;
	float EyeZ = 0.f;           // first-person eye height, smoothed
	bool bDownView = false;     // first person but down: watching from third person
	float SightAlpha = 0.f;
	float ReloadAlpha = 0.f;
	float KickAlpha = 0.f;
	// a player is held in place while the floor under him is not (yet) streamed in (Rafi 14-12: sank through the street)
	FVector SafeGround = FVector::ZeroVector;
	bool bHeldNoFloor = false;
	double NextFloorCheck = 0.0;
	void HoldOnFloor(ACharacter* C);
	float ReadyAlpha = 0.f;     // first person: 0 at rest .. 1 held up ahead (after a shot without aiming)
	double ShotUntil = 0.0;     // world time: held up and ahead until then      // first person: recoil of the last shots, dies away in ~0.15 s    // first person: 0 .. 1 how far the gun is tipped over for a reload     // first person: 0 eyes .. 1 looking through the gun's sights (while aiming)
};
