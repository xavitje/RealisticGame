#pragma once

#include "CoreMinimal.h"

/** Rafi 25-12: the cars were silent. Two loops of a real engine (idling, held at high revs; tools/props/real_fx.py), mixed and
 *  pitched by the revs. Used by the cars you can drive (ALabCar) and the traffic (ULabTrafficSubsystem), on every machine. */
struct FLabEngineSound
{
	/** Every frame. Speed in cm/s along the car; Gas 0..1 where it is known, else the speeding up tells. */
	void Update(class USceneComponent* On, const FString& Model, bool bRuns, float Speed, float Gas, float Dt);

private:
	static float RpmAt(float Kmh, float Load);
	TWeakObjectPtr<class UAudioComponent> Low, High;      // the car's actor owns them
	float Rpm = 0.f, Load = 0.f, LastSpeed = 0.f;
	bool bDiesel = false;
	float Pitch = 1.f;
};
