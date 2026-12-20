// Doors of the museum (tools/buildings/museum.py): roller doors at the loading dock, opened with a button inside, and a
// staff door with a number code (to be found or hacked later in the game). Placed by tools/unreal/build_grey_city.py.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MuseumDoor.generated.h"

UENUM(BlueprintType)
enum class EMuseumDoorKind : uint8
{
	Roller,     // the leaf slides up OpenHeight cm (into the wall above the opening)
	Hinged      // the leaf turns OpenAngle degrees round the actor origin (the hinge)
};

UCLASS()
class REALISMLAB_API AMuseumDoor : public AActor
{
	GENERATED_BODY()

public:
	AMuseumDoor();

	/** E from a player (server): if the pawn is within Reach of UsePoint, act and return true. Roller: toggle.
	 *  Hinged with a code: open only after the right code (EnterCode), close always. */
	UFUNCTION(BlueprintCallable, Category = "Museum") bool TryUse(APawn* User);
	/** Server: the code typed on the keypad; true and the door unlocks (and opens) when it matches. */
	UFUNCTION(BlueprintCallable, Category = "Museum") bool EnterCode(const FString& Typed);
	UFUNCTION(BlueprintPure, Category = "Museum") bool IsOpen() const { return bOpen; }
	bool IsFullyOpen() const { return bOpen && T >= 0.98f; }
	/** Server: a guard with his own key/pass opens or closes it without code (heist step 1). Closing locks it. */
	void ForceOpen(bool bOn) { if (HasAuthority()) { bOpen = bOn; bUnlocked = bOn; } }
	UFUNCTION(BlueprintPure, Category = "Museum") bool NeedsCode() const { return bNeedsCode; }
	/** Rafi 13-12: a public door (main entrance, shop exit) after closing time: shut and locked, only a lockpick opens it. */
	bool NeedsLockpick() const { return bPublic && !bUnlocked && !bOpen; }
	/** Chained shut (AMuseumGate): only the bolt cutters open it, also for the guards. */
	virtual bool NeedsCutter() const { return false; }
	/** Server: the lock is picked (or the morning staff unlock it). */
	void Unlock();
	/** Server, ALabHeistState: opening hours start (open, unlocked) or end (shut, locked). */
	void SetOpenHours(bool bOpenHours) { if (HasAuthority() && bPublic) { bOpen = bOpenHours; bUnlocked = bOpenHours; } }
	/** 0 = no card needed. */
	UFUNCTION(BlueprintPure, Category = "Museum") int32 GetCardLevel() const { return bCardRequired ? CardLevel : 0; }

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Museum") TObjectPtr<UStaticMeshComponent> Leaf;
	/** Where the player must stand near: the button inside (roller) or the keypad (hinged). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Museum") TObjectPtr<USceneComponent> UsePoint;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum") EMuseumDoorKind Kind = EMuseumDoorKind::Roller;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum") float OpenHeight = 380.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum") float OpenAngle = 95.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum") float Speed = 0.25f;   // fraction of the travel per second
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum") float Reach = 200.f;
	/** Hinged doors only. Empty: a random 4-digit code is made on the server at BeginPlay. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum") bool bNeedsCode = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum") FString Code;
	/** A pass opens it (museum.json "card"): the check on the player's card is in TryUse (M1). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Replicated, Category = "Museum") bool bCardRequired = false;
	/** The pass level needed, 0 = no pass (1 staff, 2 depot / security, 3 vault). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Replicated, Category = "Museum") int32 CardLevel = 0;
	/** Visitors' door: open in opening hours, locked after closing (museum.json "public"). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Replicated, Category = "Museum") bool bPublic = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum") float LockpickTime = 9.f;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	/** The other leaf of a double public door (within 4 m): opened, closed and unlocked together. */
	void ForPartners(TFunctionRef<void(AMuseumDoor*)> Do);
	UPROPERTY(Replicated) bool bOpen = false;
	UPROPERTY(Replicated) bool bUnlocked = false;
	float T = 0.f;              // 0 closed .. 1 open (each machine animates it locally)
	FVector LeafClosed = FVector::ZeroVector;
	FRotator LeafClosedRot = FRotator::ZeroRotator;
};

/**
 * Rafi 20-12: a double gate in the fence round the yard behind the museum, chained day and night. Cut the chain with the
 * bolt cutters (ULabPlayerComponent): it falls, the gate opens, and stays cut until the staff hang a new one at opening time.
 * Actor origin: the middle of the gate on the ground; -Y the yard, +Y the street.
 */
UCLASS()
class REALISMLAB_API AMuseumGate : public AMuseumDoor
{
	GENERATED_BODY()

public:
	AMuseumGate();
	virtual bool NeedsCutter() const override { return !bCut; }
	/** Server: the chain is cut / a new chain hangs on the closed gate. */
	void SetCut(bool bOn);

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Museum") TObjectPtr<UStaticMeshComponent> Leaf2;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Museum") TObjectPtr<UStaticMeshComponent> Chain;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Museum") TObjectPtr<UStaticMeshComponent> ChainFloor;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	UPROPERTY(Replicated) bool bCut = false;
	float Fall = 0.f;           // s since the chain was cut (each machine lets it fall locally)
	FVector ChainAt = FVector::ZeroVector;
};
