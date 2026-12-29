#pragma once

#include "GameFramework/Actor.h"
#include "LabPlanBoard.generated.h"

class UCameraComponent;
class UStaticMeshComponent;

/**
 * The crew's plan board in the base's living room (tools/props/planbord.py, Rafi 16-12): E glides the view to it like
 * the keypad, a click looks closer at that spot (again: back), E / Esc steps away. What the players found out
 * (ALabHeistState::Notes) hangs on the plan as a push pin with a sticky note; a guard's round is a string.
 * The mesh: x right, z up, +y out of the wall, origin in the middle of the cork. Placed by tools/unreal/wereld_planbord.py.
 */
UCLASS()
class REALISMLAB_API ALabPlanBoard : public AActor
{
	GENERATED_BODY()

public:
	ALabPlanBoard();
	void Begin(APlayerController* PC);
	void End();
	bool IsViewing() const { return Player.IsValid(); }
	/** Mouse click at a screen position: look closer there, or back to the whole board. */
	void ClickAt(const FVector2D& Screen);
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Board") TObjectPtr<UStaticMeshComponent> Mesh;
	/** Sticky notes by ALabHeistState's sheet name ("camera", "ronde_henk", ...); origin in the middle, +y out. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Board") TMap<FName, TObjectPtr<UStaticMesh>> Sheets;
	/** Push pin, origin where it goes into the board. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Board") TObjectPtr<UStaticMesh> Pin;
	/** A piece of string 1 cm long along x. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Board") TObjectPtr<UStaticMesh> String;
	/** Lower left corner of the print from the middle of the cork (cm), and planbord.json's cm_per_m and origin_cm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Board") FVector2D Print = FVector2D::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Board") float CmPerM = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Board") FVector2D GroundFloor = FVector2D::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Board") FVector2D FirstFloor = FVector2D::ZeroVector;
	/** The museum's corner in the world (cm) and its x axis (museum_heist.to_city); the upper floor starts above FloorZ. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Board") FVector2D Museum = FVector2D::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Board") FVector2D MuseumX = FVector2D(1.f, 0.f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Board") float FloorZ = 700.f;

	/** A place in the museum (world, cm) as a place on the board: cm from the middle of the cork, right and up. */
	UFUNCTION(BlueprintCallable, Category = "Board") FVector2D OnBoard(const FVector& World) const;

private:
	void Hang(const struct FLabNote& N);
	/** The card "getaway car" on the cork under the plan: make, colour and where it stands, drawn again when that changes. */
	void DrawGetaway(const class ALabHeistState* HS);
	UPROPERTY() TObjectPtr<UStaticMesh> Plane;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Card;
	UPROPERTY() TObjectPtr<class UTextureRenderTarget2D> CardPaper;
	FString CardText;
	float NextCard = 0.f;
	UStaticMeshComponent* Put(UStaticMesh* M, const FVector& At, const FRotator& Rot, const FVector& Scale = FVector::OneVector);
	UPROPERTY() TObjectPtr<UCameraComponent> Cam;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Hung;
	UPROPERTY() TObjectPtr<class ULabKeypadInput> Input;
	UPROPERTY() TArray<TObjectPtr<AActor>> Hidden;
	TWeakObjectPtr<APlayerController> Player;
	TWeakObjectPtr<AActor> Before;   // what the player looked through: the pawn, or the first person camera
	TArray<FVector2D> Taken;         // middles of the notes that hang, to keep the next one clear of them
	TArray<FVector2D> Pins;
	int32 Shown = 0;
	FVector CamWant = FVector::ZeroVector;
	bool bClose = false;
};
