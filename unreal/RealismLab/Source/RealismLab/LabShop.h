// Rafi 25-12: shops you can walk into. Food from the shelves goes into a basket, the cashier takes the money, eating it heals;
// walk out without paying and you stole it. Aim a gun at the cashier and the till is emptied for you, but the police come.
// Placed by tools/unreal/wereld_winkel.py from "winkel" in unreal/export/<name>/<name>.json.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "LabShop.generated.h"

/** One kind of food: Mesh is the filled shelf metre it is taken from (tools/props/winkelvakken.py: vak_<Mesh>). */
struct FLabFood
{
	const TCHAR* Mesh;
	const TCHAR* En;
	const TCHAR* Nl;
	int32 Price;
	float Heal;
};

UENUM()
enum class ELabTill : uint8
{
	Open,
	HandsUp,        // a gun is pointed at the cashier
	Emptying,       // taking the money out
	Robbed          // the till is empty until tomorrow
};

UCLASS()
class REALISMLAB_API ALabShop : public AActor
{
	GENERATED_BODY()

public:
	ALabShop();
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	static const FLabFood& Food(int32 Index);
	static constexpr int32 MaxFood = 6;              // basket and pockets together

	/** The actor stands in the middle of the floor, its X along the front; Size is width x depth (cm). */
	UPROPERTY(EditAnywhere, Category = "Shop") FVector2D Size = FVector2D(3000.f, 2200.f);
	UPROPERTY(EditAnywhere, Category = "Shop") FString NameEn;
	UPROPERTY(EditAnywhere, Category = "Shop") FString NameNl;
	/** MetaHuman under /Game/MetaHumans. */
	UPROPERTY(EditAnywhere, Category = "Shop") FString Body = TEXT("Ineke");
	/** World points on the floor: where the cashier stands, where the customer stands, the entrance; and the till itself. */
	UPROPERTY(EditAnywhere, Category = "Shop") FVector ClerkAt = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, Category = "Shop") FVector CustomerAt = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, Category = "Shop") FVector DoorAt = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, Category = "Shop") FVector TillAt = FVector::ZeroVector;
	/** The shelf metres with something to eat, and what is on them (FLabFood::Mesh). */
	UPROPERTY(EditAnywhere, Category = "Shop") TArray<FVector> ShelfAt;
	UPROPERTY(EditAnywhere, Category = "Shop") TArray<FName> ShelfFood;
	/** What the counter sells besides food: "hair" (barber) or "clothes": another look, so that the police lose you. */
	UPROPERTY(EditAnywhere, Category = "Shop") FName Service;

	bool Inside(const FVector& At, float Margin = 0.f) const;
	/** The food this player looks at within arm's reach, or INDEX_NONE. */
	int32 FoodInView(const class ULabPlayerComponent* L) const;
	bool AtCounter(const APawn* P) const;
	/** A second staffed checkout of one supermarket is an actor of its own, without shelves (wereld_own.py). */
	bool SameShop(const ALabShop* O) const { return FVector::Dist2D(O->GetActorLocation(), GetActorLocation()) < 100.f; }
	/** What E does here for him; empty = nothing. */
	static FString Prompt(const ULabPlayerComponent* L);
	/** Server: E pressed. True: it was for the shop. */
	static bool Use(ULabPlayerComponent* L);
	/** Out of the shop, straight from the door. */
	FVector Out() const { return -GetActorRightVector(); }

private:
	void SpawnClerk();
	bool FloorAt(FHitResult& Hit) const;    // under the cashier; false while that part of the world is not there
	bool SellLook(ULabPlayerComponent* L);  // server: the next haircut or outfit, paid at the counter
	bool Serves() const;                    // someone behind the till who is on his feet and not being robbed
	void TickRobbery(float DeltaSeconds, const TArray<APawn*>& Players);
	void TickThieves(const TArray<APawn*>& Players);
	void Tell(const TArray<APawn*>& Players, const FString& Text) const;
	void SetTill(ELabTill To);
	bool ClerkSees(const APawn* P, const TArray<APawn*>& Players) const;

	UPROPERTY(Replicated) ELabTill Till = ELabTill::Open;
	UPROPERTY(Replicated) TObjectPtr<APawn> Clerk;
	TWeakObjectPtr<APawn> Robber;
	TSet<TObjectKey<APawn>> WasIn;
	float Since = 0.f, AimedAt = -100.f, Next = 0.f, RefillAt = 0.f, Emptied = 0.f, CallAt = -1.f;
	bool bClerkDown = false;
};
