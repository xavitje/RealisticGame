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

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	UPROPERTY(Replicated) bool bOpen = false;
	UPROPERTY(Replicated) bool bUnlocked = false;
	float T = 0.f;              // 0 closed .. 1 open (each machine animates it locally)
	FVector LeafClosed = FVector::ZeroVector;
	FRotator LeafClosedRot = FRotator::ZeroRotator;
};
