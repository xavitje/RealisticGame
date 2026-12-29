#include "LabEngineSound.h"

#include "Components/AudioComponent.h"
#include "LabCar.h"
#include "Sound/SoundBase.h"

float FLabEngineSound::RpmAt(float Kmh, float Load)
{
	// five gears; under load a gear is held to higher revs. Reversing is first gear
	static const float Tops[] = {28.f, 52.f, 82.f, 118.f, 200.f};
	const float V = FMath::Abs(Kmh), Hold = FMath::Lerp(0.6f, 1.f, FMath::Clamp(Load, 0.f, 1.f));
	int32 G = 0;
	while (G < 4 && V > Tops[G] * Hold)
	{
		++G;
	}
	return FMath::Clamp(5200.f * V / Tops[G], 850.f, 5200.f);
}

void FLabEngineSound::Update(USceneComponent* On, const FString& Model, bool bRuns, float Speed, float Gas, float Dt)
{
	if (!bRuns)
	{
		for (UAudioComponent* A : {Low.Get(), High.Get()})
		{
			if (A)
			{
				A->bAutoDestroy = true;       // only now: out of earshot the loops are virtual, not finished
				A->FadeOut(0.4f, 0.f);
			}
		}
		Low = High = nullptr;
		Rpm = Load = 0.f;
		LastSpeed = Speed;
		return;
	}
	if (!Low.IsValid())
	{
		FString N = Model;
		N.RemoveFromStart(TEXT("SM_"));      // the traffic gives its mesh
		N.RemoveFromEnd(TEXT("_body"));
		const FLabCarSpec* S = ALabCar::Spec(N);
		bDiesel = S && S->bDiesel;
		Pitch = S ? S->Pitch : 1.f;
		auto Make = [&](const TCHAR* Part)
		{
			const FString N = FString::Printf(TEXT("S_Motor%s_%s"), bDiesel ? TEXT("Diesel") : TEXT("Benzine"), Part);
			UAudioComponent* A = NewObject<UAudioComponent>(On->GetOwner());
			A->SetupAttachment(On);
			A->SetSound(LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Lab/Fx/%s.%s"), *N, *N)));      // loops (tools/props/real_fx.py)
			A->bOverrideAttenuation = true;
			A->AttenuationOverrides.bAttenuate = A->AttenuationOverrides.bSpatialize = true;
			A->AttenuationOverrides.AttenuationShapeExtents = FVector(500.f);
			A->AttenuationOverrides.FalloffDistance = 6000.f;
			A->RegisterComponent();
			A->FadeIn(0.4f, 1.f);
			UE_LOG(LogTemp, Warning, TEXT("[car] engine of %s: %s %s"), *On->GetOwner()->GetName(), *N, A->Sound ? TEXT("ok") : TEXT("NO SOUND"));
			return A;
		};
		Low = Make(TEXT("Laag"));
		High = Make(TEXT("Hoog"));
		Rpm = 850.f;
	}
	// other machines do not know the gas: they hear it from how the car speeds up
	const float Accel = (FMath::Abs(Speed) - FMath::Abs(LastSpeed)) / Dt;
	LastSpeed = Speed;
	Gas = FMath::Max(Gas, FMath::Clamp(Accel / 300.f, 0.f, 1.f));
	Load = FMath::FInterpTo(Load, Gas, Dt, 5.f);
	Rpm = FMath::FInterpTo(Rpm, RpmAt(Speed * 0.036f, Load), Dt, 7.f);
	// the revs the recordings run at (measured in real_fx.py)
	const float LowRpm = bDiesel ? 820.f : 1515.f, HighRpm = bDiesel ? 3970.f : 2440.f;
	const float Mix = FMath::SmoothStep(1000.f, 2000.f, Rpm);
	const float Loud = FMath::Lerp(0.55f, 1.f, Load);
	Low->SetVolumeMultiplier(FMath::Max(0.001f, FMath::Sqrt(1.f - Mix) * Loud));
	Low->SetPitchMultiplier(FMath::Clamp(Rpm / LowRpm, 0.5f, 2.f) * Pitch);
	High->SetVolumeMultiplier(FMath::Max(0.001f, FMath::Sqrt(Mix) * Loud));
	High->SetPitchMultiplier(FMath::Clamp(Rpm / HighRpm, 0.4f, 2.f) * Pitch);
}
