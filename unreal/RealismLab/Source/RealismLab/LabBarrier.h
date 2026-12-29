// Rafi 29-12 ("de slagboom werkt niet, je kan de garage niet eens in"): the barriers of the car park. The arm goes up for a car with
// a driver in front of or behind it and comes down when that is through. Placed by tools/unreal/build_grey_city.py ("barriers").
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "LabBarrier.generated.h"

/** Actor origin: the axle; the closed arm lies along +Y, cars pass along X. Under the low ceiling the end past the joint stays level. */
UCLASS()
class REALISMLAB_API ALabBarrier : public AActor
{
	GENERATED_BODY()

public:
	ALabBarrier();
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Barrier") TObjectPtr<UStaticMeshComponent> Arm;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Barrier") TObjectPtr<UStaticMeshComponent> Tip;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	UPROPERTY(Replicated) bool bOpen = false;
	float T = 0.f;              // 0 down .. 1 up (each machine moves it itself)
	float Joint = 0.f;          // cm from the axle
	float NextLook = 0.f, CloseAt = 0.f;
};
