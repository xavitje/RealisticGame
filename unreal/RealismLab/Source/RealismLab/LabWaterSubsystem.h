#pragma once

#include "Subsystems/WorldSubsystem.h"
#include "LabWaterSubsystem.generated.h"

class AStaticMeshActor;

/**
 * Rafi 30-11: "dat de blaadjes en boten er echt op drijven": the moored boats (StaticMeshActors tagged "leven" with a
 * /Game/Life/Boats mesh) rock gently on the canal: a slow rise and fall, a little roll and pitch, each boat out of step
 * with the next. Shortcut: a sine swell, no real buoyancy or waves (the Water plugin is the later, bigger step).
 */
UCLASS()
class REALISMLAB_API ULabWaterSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type T) const override { return T == EWorldType::Game || T == EWorldType::PIE; }

private:
	struct FBoat
	{
		TWeakObjectPtr<AStaticMeshActor> Actor;
		FTransform Rest;
		float Phase = 0.f;
		float Size = 1.f;      // big boats move less
	};
	TArray<FBoat> Boats;
	TArray<int32> Near;          // only the boats near a camera rock (521 moving every frame cost ~2 ms, 1-12)
	float NextNear = 0.f;
	bool bGathered = false;
	float Time = 0.f;
};
