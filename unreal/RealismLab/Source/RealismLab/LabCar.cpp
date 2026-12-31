#include "LabCar.h"

#include "Algo/AnyOf.h"
#include "Algo/Count.h"
#include "AudioMixerBlueprintLibrary.h"
#include "Camera/CameraComponent.h"
#include "Components/DecalComponent.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EnhancedInputComponent.h"
#include "Engine/Level.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMeshActor.h"
#include "EnhancedInputSubsystems.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Net/UnrealNetwork.h"
#include "GameFramework/SpringArmComponent.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "Kismet/GameplayStatics.h"
#include "InputModifiers.h"
#include "LabCombatComponent.h"
#include "LabHeist.h"
#include "LabPlayerComponent.h"
#include "LabSwimComponent.h"
#include "PasserbySubsystem.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Components/CapsuleComponent.h"
#include "LabSettings.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

static TAutoConsoleVariable<float> CVarLampNight(TEXT("lab.CarLampNight"), 0.08f, TEXT("How bright the lamps of the cars look at night, against by day (get in again to see a change)"));
static TAutoConsoleVariable<float> CVarBeam(TEXT("lab.CarBeam"), 3.f, TEXT("How visible the headlight beams are in the night haze (get in again to see a change)"));

static TAutoConsoleVariable<int32> CVarLabWalkersMeet(TEXT("lab.walkersmeet"), 1, TEXT("Test: 0 = cars ignore the passers-by (fps with and without)"));

namespace
{
	constexpr float Gravity = 980.f;        // cm/s2
	constexpr float Travel = 18.f;          // suspension travel above the wheel's rest position (cm)
	constexpr float Sag = 8.f;              // how far the springs sink under the car's own weight (cm)

	const FLabCarSpec Specs[] = {
		// name, axles front, rear, third, half track front, rear, radius front, rear, kg, kW, km/h, g, drive, diesel, pitch, names
		{TEXT("gezinsbus"), 152.f, -147.6f, 0.f, 78.3f, 78.3f, 35.9f, 35.9f, 1900.f, 110.f, 190.f, 0.4f, 0, true, 0.95f, TEXT("People carrier"), TEXT("Gezinsbus")},
		{TEXT("gezinsauto"), 137.2f, -143.9f, 0.f, 78.4f, 83.7f, 35.7f, 35.7f, 1750.f, 125.f, 200.f, 0.42f, 0, false, 1.f, TEXT("Family car"), TEXT("Gezinsauto")},
		{TEXT("sedan_groot"), 152.f, -145.5f, 0.f, 77.6f, 84.2f, 33.6f, 33.6f, 1850.f, 170.f, 200.f, 0.42f, 1, false, 0.85f, TEXT("Large saloon"), TEXT("Grote sedan")},
		{TEXT("pickup"), 162.2f, -180.8f, 0.f, 79.6f, 79.6f, 39.6f, 39.6f, 2300.f, 200.f, 180.f, 0.4f, 2, false, 0.8f, TEXT("Pick-up truck"), TEXT("Pick-up")},
		{TEXT("suv"), 149.7f, -131.7f, 0.f, 70.9f, 67.7f, 35.5f, 35.5f, 2050.f, 150.f, 205.f, 0.42f, 2, true, 0.95f, TEXT("SUV"), TEXT("SUV")},
		{TEXT("sportauto"), 123.3f, -115.3f, 0.f, 73.2f, 76.6f, 33.6f, 33.6f, 1400.f, 260.f, 290.f, 0.75f, 1, false, 1.15f, TEXT("Sports car"), TEXT("Sportauto")},
		{TEXT("sedan"), 136.9f, -135.6f, 0.f, 73.3f, 73.3f, 31.7f, 31.7f, 1450.f, 110.f, 210.f, 0.45f, 0, false, 1.05f, TEXT("Saloon"), TEXT("Sedan")},
		{TEXT("politie"), 136.9f, -135.6f, 0.f, 73.3f, 73.3f, 31.7f, 31.7f, 1600.f, 160.f, 225.f, 0.55f, 0, false, 1.f, TEXT("Police car"), TEXT("Politieauto")},
		{TEXT("taxi"), 152.f, -145.4f, 0.f, 77.6f, 84.1f, 33.6f, 33.6f, 1850.f, 130.f, 190.f, 0.4f, 1, true, 0.9f, TEXT("Taxi"), TEXT("Taxi")},
		{TEXT("bezorgbus"), 232.2f, -138.4f, 0.f, 96.f, 96.f, 37.8f, 37.8f, 3500.f, 110.f, 130.f, 0.3f, 1, true, 0.85f, TEXT("Delivery van"), TEXT("Bezorgbus")},
		{TEXT("trekker"), 231.4f, -95.5f, -226.8f, 105.5f, 96.2f, 54.4f, 49.8f, 8500.f, 320.f, 110.f, 0.22f, 1, true, 0.6f, TEXT("Lorry"), TEXT("Vrachtwagen")},
		{TEXT("stadsbus"), 334.1f, -337.5f, 0.f, 123.5f, 101.f, 46.9f, 46.9f, 12000.f, 210.f, 85.f, 0.18f, 1, true, 0.62f, TEXT("City bus"), TEXT("Stadsbus")},
		{TEXT("vuilniswagen"), 354.3f, -117.1f, -292.f, 105.1f, 128.2f, 62.4f, 65.6f, 14000.f, 240.f, 90.f, 0.17f, 1, true, 0.58f, TEXT("Bin lorry"), TEXT("Vuilniswagen")},
		// Rafi's own cars (tools/drissi)
		{TEXT("dw_x1"), 153.f, -153.f, 0.f, 84.5f, 84.5f, 34.5f, 34.5f, 1420.f, 560.f, 345.f, 0.95f, 1, false, 1.2f, TEXT("Drissi Works X1"), TEXT("Drissi Works X1")},
		{TEXT("dw_x1r"), 153.f, -153.f, 0.f, 84.5f, 84.5f, 34.5f, 34.5f, 1250.f, 610.f, 335.f, 1.1f, 1, false, 1.25f, TEXT("Drissi Works X1 Racing"), TEXT("Drissi Works X1 Racing")},
		{TEXT("dw_ottocento"), 133.f, -146.f, 0.f, 84.f, 84.f, 36.2f, 36.2f, 1480.f, 520.f, 330.f, 0.9f, 1, false, 1.15f, TEXT("Drissi Works Ottocento"), TEXT("Drissi Works Ottocento")},
		{TEXT("dw_orizzonte"), 153.f, -153.f, 0.f, 85.f, 85.f, 35.2f, 35.2f, 1950.f, 430.f, 290.f, 0.7f, 1, false, 0.9f, TEXT("Drissi Works Orizzonte"), TEXT("Drissi Works Orizzonte")},
		{TEXT("dw_ala"), 145.f, -145.f, 0.f, 84.5f, 84.5f, 34.7f, 34.7f, 1390.f, 540.f, 340.f, 0.95f, 1, false, 1.2f, TEXT("Drissi Works Ala"), TEXT("Drissi Works Ala")},
		{TEXT("dw_anima"), 148.5f, -148.5f, 0.f, 84.5f, 84.5f, 34.5f, 34.5f, 1450.f, 550.f, 335.f, 0.95f, 2, false, 1.1f, TEXT("Drissi Works Anima"), TEXT("Drissi Works Anima")},
		{TEXT("dw_terra"), 150.8f, -150.8f, 0.f, 86.5f, 86.5f, 42.5f, 42.5f, 2250.f, 400.f, 240.f, 0.6f, 2, false, 0.8f, TEXT("Drissi Works Terra"), TEXT("Drissi Works Terra")},
		{TEXT("dw_ritmo"), 144.7f, -144.7f, 0.f, 84.f, 84.f, 34.7f, 34.7f, 1700.f, 380.f, 295.f, 0.7f, 1, false, 1.f, TEXT("Drissi Works Ritmo"), TEXT("Drissi Works Ritmo")},
		{TEXT("dw_rossa"), 144.5f, -144.5f, 0.f, 84.5f, 84.5f, 34.7f, 34.7f, 1400.f, 500.f, 325.f, 0.9f, 1, false, 1.18f, TEXT("Drissi Works Rossa"), TEXT("Drissi Works Rossa")},
	};

	/** SM_<model>_<part> -> <model>, empty when it is not that part of a car. */
	FString ModelOf(const UStaticMesh* M, const TCHAR* Part)
	{
		FString N = GetNameSafe(M);
		return N.RemoveFromStart(TEXT("SM_")) && N.RemoveFromEnd(Part) ? N : FString();
	}

	UStaticMesh* ModelMesh(const FString& N, const TCHAR* Part)
	{
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Life/CarsLean/%s/SM_%s_%s.SM_%s_%s"), *N, *N, Part, *N, Part), nullptr, LOAD_NoWarn | LOAD_Quiet);
	}
}

// what keeps a body of box B from standing at T (over the kerb, without its mirrors), or none; bPawns: people and other cars count too
static const AActor* InTheWay(const UWorld* World, const FBox& B, const FTransform& T, const FCollisionQueryParams& Q, bool bPawns)
{
	const FVector Low(B.Min.X + 3.f, B.Min.Y + 12.f, B.Min.Z + 45.f), High(B.Max.X - 3.f, B.Max.Y - 12.f, B.Max.Z - 3.f);
	TArray<FOverlapResult> Hits;
	World->OverlapMultiByProfile(Hits, T.TransformPosition((Low + High) * 0.5f), T.GetRotation(), TEXT("Vehicle"), FCollisionShape::MakeBox((High - Low) * 0.5f), Q);
	const FOverlapResult* H = Hits.FindByPredicate([bPawns](const FOverlapResult& O) { return O.bBlockingHit && O.GetActor() && (bPawns || !O.GetActor()->IsA<APawn>()); });
	return H ? H->GetActor() : nullptr;
}

TConstArrayView<FLabCarSpec> ALabCar::Models() { return Specs; }

const FLabCarSpec* ALabCar::Spec(const FString& Model)
{
	return Algo::FindBy(Specs, Model, [](const FLabCarSpec& S) { return FString(S.Name); });
}

ALabCar::ALabCar()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;     // forces go in before the physics step
	bReplicates = true;
	SetReplicatingMovement(true);
	GetReplicatedMovement_Mutable().LocationQuantizationLevel = EVectorQuantization::RoundTwoDecimals;      // whole cm / 1.4 degrees would judder
	GetReplicatedMovement_Mutable().RotationQuantizationLevel = ERotatorQuantization::ShortComponents;
	SetNetCullDistanceSquared(FMath::Square(40000.f));      // seen (and its siren heard) from 400 m, not the default 150
	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	RootComponent = Body;
	Body->SetCollisionProfileName(TEXT("Vehicle"));
	Body->SetSimulatePhysics(true);
	Body->BodyInstance.SetMaxDepenetrationVelocity(100.f);      // a parked van touching a lamp post was shot 5 m up when you got in (29-12)
	Body->SetLinearDamping(0.05f);
	Body->SetAngularDamping(0.8f);           // no endless spinning after a knock
	Arm = CreateDefaultSubobject<USpringArmComponent>(TEXT("Arm"));
	Arm->SetupAttachment(Body);
	Arm->TargetArmLength = 650.f;
	// Rafi 26-12, black flashes while driving: the arm began on the road (the body's origin), so at a kerb or a bridge its
	// collision test started inside the ground and the camera jumped under the car. It now begins above the roof.
	Arm->TargetOffset = FVector(0.f, 0.f, 170.f);
	Arm->SocketOffset = FVector(0.f, 0.f, 10.f);
	Arm->bEnableCameraLag = true;
	Arm->CameraLagSpeed = 8.f;
	Arm->SetUsingAbsoluteRotation(true);      // mouse look stays put when the car turns under it
	Cam = CreateDefaultSubobject<UCameraComponent>(TEXT("Cam"));
	Cam->SetupAttachment(Arm);
	AutoPossessAI = EAutoPossessAI::Disabled;
}

void ALabCar::OnConstruction(const FTransform& T)
{
	Super::OnConstruction(T);
	Build();
}

void ALabCar::Build()
{
	if (BodyMesh)
	{
		Body->SetStaticMesh(BodyMesh);
	}
	Own = Spec(GetModel().ToString());
	if (Own)
	{
		MassKg = Own->MassKg;
		TopSpeedKmh = Own->TopKmh;
	}
	for (int32 i = 0; Paint && BodyMesh && i < BodyMesh->GetStaticMaterials().Num(); ++i)
	{
		if (BodyMesh->GetStaticMaterials()[i].MaterialSlotName.ToString().Contains(TEXT("paint")))
		{
			Body->SetMaterial(i, Paint);
		}
	}
	for (int32 i = 0; i < Look.Num(); ++i)
	{
		Body->SetCustomPrimitiveDataFloat(i, Look[i]);
	}
	Body->SetMassOverrideInKg(NAME_None, MassKg, true);
	// sheet metal slides: with the default 0.7 a car between a house and a lamp post held itself fast, also in reverse (20-12)
	UPhysicalMaterial* Metal = NewObject<UPhysicalMaterial>(this);
	Metal->Friction = Metal->StaticFriction = 0.15f;
	Metal->bOverrideFrictionCombineMode = true;
	Metal->FrictionCombineMode = EFrictionCombineMode::Min;
	Body->SetPhysMaterialOverride(Metal);
	// low centre of mass: a real car does not roll over in every corner
	const FBox Box = BodyMesh ? BodyMesh->GetBoundingBox() : FBox(FVector(-230.f, -90.f, 0.f), FVector(230.f, 90.f, 150.f));
	Body->SetCenterOfMass(FVector(0.f, 0.f, -FMath::Max(25.f, Box.GetCenter().Z - 90.f)));      // a bus or lorry: 90 cm over the road
	// behind and above the long and the tall ones too
	Arm->TargetArmLength = FMath::Max(650.f, Box.GetExtent().X * 2.2f + 130.f);
	Arm->TargetOffset.Z = FMath::Max(170.f, Box.Max.Z + 15.f);
	for (UStaticMeshComponent* W : Wheels)
	{
		if (W)
		{
			W->DestroyComponent();
		}
	}
	Wheels.Reset();
	LastCompress.Init(0.f, WheelAt.Num());
	const FString N = GetModel().ToString();
	// the Drissi cars: see-through windows, apart from the body because Nanite cannot draw them
	if (Glass)
	{
		Glass->DestroyComponent();
		Glass = nullptr;
	}
	if (UStaticMesh* Panes = ModelMesh(N, TEXT("glass")))
	{
		Glass = NewObject<UStaticMeshComponent>(this);
		Glass->SetStaticMesh(Panes);
		Glass->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Glass->SetCastShadow(false);
		Glass->SetupAttachment(Body);
		Glass->RegisterComponent();
	}
	for (int32 i = 0; i < WheelAt.Num(); ++i)
	{
		UStaticMeshComponent* W = NewObject<UStaticMeshComponent>(this);
		UStaticMesh* Twin = i > 1 ? ModelMesh(N, i % 2 ? TEXT("rear_r") : TEXT("rear_l")) : nullptr;
		W->SetStaticMesh(Twin ? Twin : (i % 2 == 1 && WheelMeshR) ? WheelMeshR.Get() : WheelMesh.Get());
		W->SetCollisionEnabled(ECollisionEnabled::NoCollision);   // the raycasts carry the car, not the wheel meshes
		W->SetupAttachment(Body);
		W->SetRelativeLocation(WheelAt[i]);
		W->RegisterComponent();
		Wheels.Add(W);
	}
	// a soft dark patch under the car: the street lamps and the blue light cast no shadow of it
	if (UMaterialInterface* Dark = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Lab/Fx/M_AutoVlek.M_AutoVlek")))
	{
		if (!Blob)
		{
			Blob = NewObject<UDecalComponent>(this);
			Blob->SetupAttachment(Body);
			Blob->SetDecalMaterial(Dark);
			Blob->RegisterComponent();
		}
		Blob->SetRelativeTransform(FitBlob(Blob, Box, 0.f));
	}
	// 15-12 test: at night outside the city it was black behind the wheel. Two headlights at the front corners of the
	// body (its local bounds), dipped a little; on while someone drives
	for (USpotLightComponent* L : Lamps)
	{
		if (L)
		{
			L->DestroyComponent();
		}
	}
	Lamps.Reset();
	// Rafi 28-12 (GTA V next to ours): its lamps stayed dull plastic while it drove. The lenses are plain colours of
	// M_CarFlat (assets/life/cars/<car>/car.json): clear red at the back, pale and polished in front
	Lenses.Reset();
	Tails.Reset();
	CityLamps.Reset();
	for (int32 i = 0; BodyMesh && i < Body->GetNumMaterials(); ++i)
	{
		FLinearColor C;
		float Emit = 0.f, Rough = 1.f, Metallic = 1.f;
		UMaterialInterface* M = BodyMesh->GetMaterial(i);
		// by material, not by slot: car 02 of the pack has its lamps in the slot veh_windshield
		for (const UMaterialInstance* P = Cast<UMaterialInstance>(M); P; P = Cast<UMaterialInstance>(P->Parent))
		{
			if (P->GetName().Contains(TEXT("veh_light")) || P->GetName().Contains(TEXT("veh_bulb")))
			{
				UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(M, this);
				Body->SetMaterial(i, D);
				CityLamps.Add(D);
				break;
			}
		}
		if (M && M->GetVectorParameterValue(FHashedMaterialParameterInfo(TEXT("Color")), C) && M->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("Emit")), Emit) && Emit == 0.f
			&& M->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("Rough")), Rough) && M->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("Metal")), Metallic) && Metallic < 0.5f)
		{
			const bool bTail = C.R > 0.25f && C.G < 0.05f && C.B < 0.05f && Rough < 0.9f;      // rougher red = a reflector in the bumper
			if (bTail || (C.GetMin() > 0.55f && Rough < 0.15f))
			{
				UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(M, this);
				Body->SetMaterial(i, D);
				D->SetScalarParameterValue(TEXT("Lens"), bTail ? 0.f : 1.f);      // clear glass at the back glows red (mooier.py)
				if (bTail)
				{
					Tails.Add(D);
				}
				else
				{
					D->SetVectorParameterValue(TEXT("Color"), C * 0.25f);      // by day clear glass over a dark housing, not a white plate
				}
				Lenses.Add(D, bTail ? 0.9f / C.R : 4.8f);      // the night camera is fixed at EV 2: more is a flat white lamp
			}
		}
	}
	if (BodyMesh)
	{
		const FBox B = BodyMesh->GetBoundingBox();
		for (const float Side : {-1.f, 1.f})
		{
			USpotLightComponent* L = NewObject<USpotLightComponent>(this);
			L->SetupAttachment(Body);
			L->SetRelativeLocationAndRotation(FVector(B.Max.X - 5.f, Side * B.GetExtent().Y * 0.7f, B.Min.Z + 70.f), FRotator(-1.5f, 0.f, 0.f));    // dipped: the beam meets the road ~40 m ahead
			// a real dipped beam puts much less light on the road close by than far off, so the road looks evenly lit; a plain
			// cone with inverse-square falloff burnt out the first metres (15-12). Hence no inverse square: lux in the beam
			L->bUseInverseSquaredFalloff = false;
			L->SetLightFalloffExponent(2.f);
			L->SetIntensity(8.f);           // was 14: walls 30 m on burnt out white (28-12)
			L->SetAttenuationRadius(6000.f);
			L->SetInnerConeAngle(8.f);
			L->SetOuterConeAngle(24.f);
			L->SetLightColor(FLinearColor(1.f, 0.93f, 0.82f));
			L->SetCastShadows(false);           // two moving shadow-casting spots per car cost too much
			L->SetVisibility(Driver != nullptr);
			L->RegisterComponent();
			Lamps.Add(L);
		}
	}
}

void ALabCar::ShowLights()
{
	const bool bOn = !bFlooded && (Driver || bSelfDriving);
	for (USpotLightComponent* L : Lamps)
	{
		if (L)
		{
			L->SetVisibility(bOn);
			L->SetVolumetricScatteringIntensity(CVarBeam.GetValueOnGameThread());
		}
	}
	for (const auto& L : Lenses)
	{
		L.Key->SetScalarParameterValue(TEXT("Emit"), bOn ? L.Value * (bBraking && Tails.Contains(L.Key) ? 3.f : 1.f) : 0.f);
	}
	// the pack's lamps are 350-1000 bright, for a day camera: at our night exposure (EV 2) a light bar lit the whole road red
	const ALabHeistState* H = ALabHeistState::Get(GetWorld());
	const float On = !bOn ? 0.f : H && H->IsNight() ? CVarLampNight.GetValueOnGameThread() : 1.f;
	for (UMaterialInstanceDynamic* D : CityLamps)
	{
		D->SetScalarParameterValue(TEXT("Run Amt LE"), On);
		D->SetScalarParameterValue(TEXT("Headlight Amt LE"), On);
		D->SetScalarParameterValue(TEXT("Brake Amt LE"), bBraking ? On : 0.f);
	}
}

bool ALabCar::Enter(APawn* Who)
{
	APlayerController* PC = Who ? Cast<APlayerController>(Who->GetController()) : nullptr;
	if (!HasAuthority() || !PC || bFlooded || AutoWay.Num() > 0 || Who == Driver || HasRider(Who))      // not out of a car with its crew still driving
	{
		return false;
	}
	if (Driver)
	{
		// 21-12 co-op: a team mate rides along (no keys of his own, E gets him out again)
		if (!HasSeat())
		{
			return false;
		}
		Riders.Add(Who);
		Who->SetActorHiddenInGame(true);
		OnRep_Driver();
		Who->AttachToComponent(Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		UE_LOG(LogTemp, Warning, TEXT("[lab] %s rides along in %s"), *Who->GetName(), *GetName());
		return true;
	}
	Driver = Who;
	bWasDriven = true;
	SetOwner(PC);                   // his machine may now send the car its keys (ServerDrive)
	// he rides along hidden, his bag on his back with him
	Who->SetActorHiddenInGame(true);
	OnRep_Driver();                 // his collision and walking go off before he is attached
	Who->AttachToComponent(Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	bHandbrake = false;
	SetBlueLights(false);
	UE_LOG(LogTemp, Warning, TEXT("[lab] %s gets into %s"), *Who->GetName(), *GetName());
	return true;
}

FName ALabCar::GetModel() const
{
	FString N = GetNameSafe(BodyMesh);
	N.RemoveFromStart(TEXT("SM_"));
	N.RemoveFromEnd(TEXT("_body"));
	return *N;
}

void ALabCar::Exit(APawn* Who)
{
	const bool bRider = Who && Who != Driver;
	Who = bRider ? Who : Driver.Get();
	if (!HasAuthority() || !Who || (bRider && Riders.Remove(Who) == 0))
	{
		return;
	}
	if (!bRider)
	{
		Driver = nullptr;
		Throttle = Steer = 0.f;
		bHandbrake = true;
	}
	Who->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	// out on the driver's side (left in the Netherlands), a passenger on the other, a little away from the door
	const FBox B = Body->Bounds.GetBox();
	FVector At = GetActorLocation() - GetActorRightVector() * (B.GetExtent().Size2D() * 0.45f + 70.f) * (bRider ? -1.f : 1.f);
	At.Z = B.Min.Z + 100.f;
	if (bFlooded)
	{
		// in the canal: at the water line on a side with room (not inside the quay); ULabSwimComponent takes over from there
		const FVector Mid(GetActorLocation().X, GetActorLocation().Y, WaterLine - 10.f), E = BodyMesh->GetBoundingBox().GetExtent();
		const ACharacter* C = Cast<ACharacter>(Who);
		const float R = C ? C->GetCapsuleComponent()->GetScaledCapsuleRadius() : 35.f, Half = C ? C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 90.f;
		FCollisionQueryParams Q(TEXT("LabCarSwimOut"), false, this);
		Q.AddIgnoredActor(Who);
		At = Mid + FVector(0.f, 0.f, 150.f);      // boxed in on all sides: off the roof
		const FVector Side = GetActorRightVector().GetSafeNormal2D() * (E.Y + 80.f), Ahead = GetActorForwardVector().GetSafeNormal2D() * (E.X + 80.f);
		for (const FVector& Off : {-Side, Side, Ahead, -Ahead})
		{
			FHitResult H;
			if (!GetWorld()->LineTraceSingleByChannel(H, Mid, Mid + Off, ECC_Pawn, Q)
				&& !GetWorld()->OverlapBlockingTestByChannel(Mid + Off, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(R, Half), Q))
			{
				At = Mid + Off;
				break;
			}
		}
	}
	Who->SetActorLocationAndRotation(At, FRotator(0.f, GetActorRotation().Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	Who->SetActorHiddenInGame(false);
	OnRep_Driver();
	if (!bRider)
	{
		SetOwner(nullptr);
	}
	UE_LOG(LogTemp, Warning, TEXT("[lab] %s gets out of %s"), *Who->GetName(), *GetName());
}

void ALabCar::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALabCar, Driver);
	DOREPLIFETIME(ALabCar, Riders);
	DOREPLIFETIME(ALabCar, bBlue);
	DOREPLIFETIME(ALabCar, bWasDriven);
	DOREPLIFETIME(ALabCar, bSelfDriving);
	DOREPLIFETIME(ALabCar, bFlooded);
	DOREPLIFETIME(ALabCar, bBraking);
	DOREPLIFETIME(ALabCar, Skid);
	DOREPLIFETIME_CONDITION(ALabCar, Was, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALabCar, Paint, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALabCar, Look, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALabCar, Steer, COND_SkipOwner);
	DOREPLIFETIME_CONDITION(ALabCar, BodyMesh, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALabCar, WheelMesh, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALabCar, WheelMeshR, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALabCar, WheelAt, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALabCar, WheelRadius, COND_InitialOnly);
}

void ALabCar::OnRep_Model()
{
	Build();
	OnRep_Lights();
	UE_LOG(LogTemp, Warning, TEXT("[lab] client: car %s is a %s, %d wheels, driver %s, blue %d, self-driving %d"), *GetName(), *GetNameSafe(BodyMesh), Wheels.Num(),
		*GetNameSafe(Driver), bBlue ? 1 : 0, bSelfDriving ? 1 : 0);
}

void ALabCar::OnRep_ReplicatedMovement()
{
	// not Super: that would switch the physics on here too, and a car without springs drags over the road
	const FRepMovement& M = GetReplicatedMovement();
	NetAt = M.Location;
	NetRot = M.Rotation.Quaternion();
	NetVel = M.LinearVelocity;
	if (NetTime == 0.0 || FVector::Dist(NetAt, GetActorLocation()) > 500.f)
	{
		SetActorLocationAndRotation(NetAt, NetRot, false, nullptr, ETeleportType::TeleportPhysics);
	}
	NetTime = GetWorld()->GetTimeSeconds();
}

void ALabCar::SetBlueLights(bool bOn)
{
	bBlue = bOn;
	OnRep_Lights();
}

void ALabCar::OnRep_Lights()
{
	if (bFlooded && !bSplashed && !IsHidden())      // hidden: it sank long before this player joined
	{
		bSplashed = true;
		// the splash, then ~10 s of air bubbling out (tools/props/real_fx.py), from where it went in
		USoundBase* S = LoadObject<USoundBase>(nullptr, TEXT("/Game/Lab/Fx/S_CarSplash.S_CarSplash"));
		USoundAttenuation* A = NewObject<USoundAttenuation>(this);
		A->Attenuation.AttenuationShapeExtents = FVector(600.f);
		A->Attenuation.FalloffDistance = 6000.f;
		UAudioComponent* C = UGameplayStatics::SpawnSoundAtLocation(this, S, GetActorLocation(), FRotator::ZeroRotator, 1.f, 1.f, 0.f, A);
		UE_LOG(LogTemp, Warning, TEXT("[lab] %s splash (%s, %s)"), *GetName(), S ? TEXT("sound ok") : TEXT("NO SOUND"), C && C->IsPlaying() ? TEXT("playing") : TEXT("not playing"));
	}
	ShowLights();
	if (bBlue && Blue.Num() == 0)
	{
		for (int32 i = 0; i < Body->GetNumMaterials(); ++i)
		{
			if (Body->GetMaterialSlotNames()[i] == TEXT("politie_light"))
			{
				BlueBar = Body->CreateDynamicMaterialInstance(i);      // the hoods flash by themselves: M_Zwaailicht in autos_ombouwen.py
			}
		}
		for (const float Side : {-1.f, 1.f})
		{
			UPointLightComponent* L = NewObject<UPointLightComponent>(this);
			L->SetupAttachment(Body);
			L->SetRelativeLocation(FVector(24.f, Side * 60.f, 250.f));      // well above the bar, else it lights the dark side of the bar too
			L->SetIntensityUnits(ELightUnits::Lumens);
			L->SetIntensity(1000.f);
			L->SetAttenuationRadius(1800.f);
			L->SetLightColor(FLinearColor(0.02f, 0.12f, 1.f));
			L->SetCastShadows(false);       // a shadow cost some 20 fps (98 -> 78); Blob keeps the street under the car dark
			L->RegisterComponent();
			Blue.Add(L);
		}
	}
	for (int32 i = 0; i < Blue.Num(); ++i)
	{
		Blue[i]->SetVisibility(bBlue && i == 0);        // Tick swaps them
	}
	if (BlueBar)
	{
		BlueBar->SetScalarParameterValue(TEXT("PoliceLight Amt"), bBlue ? 1.f : 0.f);
	}
	const bool bSiren = bBlue && bSelfDriving;
	if (bSiren && !Siren)
	{
		Siren = NewObject<UAudioComponent>(this);
		Siren->SetupAttachment(Body);
		Siren->SetSound(LoadObject<USoundBase>(nullptr, TEXT("/Game/Lab/Fx/S_Siren.S_Siren")));
		Siren->bOverrideAttenuation = true;
		Siren->AttenuationOverrides.bAttenuate = Siren->AttenuationOverrides.bSpatialize = true;
		Siren->AttenuationOverrides.AttenuationShapeExtents = FVector(800.f);
		Siren->AttenuationOverrides.FalloffDistance = 20000.f;
		Siren->SetVolumeMultiplier(0.6f);
		Siren->RegisterComponent();
		Siren->Play();
		UE_LOG(LogTemp, Warning, TEXT("[lab] %s siren on (%s)"), *GetName(), Siren->Sound ? TEXT("sound ok") : TEXT("NO SOUND"));
	}
	else if (!bSiren && Siren)
	{
		Siren->FadeOut(0.3f, 0.f);
		Siren = nullptr;
	}
}

void ALabCar::Play(const TCHAR* Sound, float Delay)
{
	FTimerHandle T;
	GetWorldTimerManager().SetTimer(T, FTimerDelegate::CreateWeakLambda(this, [this, Name = FString(Sound)]()
	{
		USoundAttenuation* A = NewObject<USoundAttenuation>(this);
		A->Attenuation.AttenuationShapeExtents = FVector(300.f);
		A->Attenuation.FalloffDistance = 2500.f;
		UGameplayStatics::SpawnSoundAttached(LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Lab/Fx/%s.%s"), *Name, *Name)), Body, NAME_None,
			FVector(0.f, 0.f, 100.f), EAttachLocation::KeepRelativeOffset, true, 0.7f, 1.f, 0.f, A);
	}), FMath::Max(0.01f, Delay), false);
}

void ALabCar::OnRep_Driver()
{
	// every machine: the MetaHuman bodies (their own actors) of the driver and passengers hidden while they sit in the car
	TArray<APawn*> Now;
	for (APawn* P : Riders)
	{
		Now.Add(P);
	}
	Now.Add(Driver);
	auto Show = [](APawn* P, bool bIn)
	{
		P->SetActorEnableCollision(!bIn);
		if (ACharacter* C = Cast<ACharacter>(P))
		{
			bIn ? C->GetCharacterMovement()->DisableMovement() : C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
		}
		if (ULabPlayerComponent* L = P->FindComponentByClass<ULabPlayerComponent>(); L && L->GetBody())
		{
			L->GetBody()->SetActorHiddenInGame(bIn);
			if (AActor* Bag = L->GetCarried())
			{
				Bag->SetActorHiddenInGame(bIn);       // the big bag stuck out through the floor of the car (20-12)
			}
		}
	};
	const bool bHad = Seated.ContainsByPredicate([](const TWeakObjectPtr<APawn>& P) { return P.IsValid(); });
	for (const TWeakObjectPtr<APawn>& P : Seated)
	{
		if (P.IsValid() && !Now.Contains(P.Get()))
		{
			Show(P.Get(), false);
			if (!bFlooded)
			{
				Play(TEXT("S_AutoDeurOpen"), 0.f);
				Play(TEXT("S_AutoDeurDicht"), 0.7f);
			}
		}
	}
	const TArray<TWeakObjectPtr<APawn>> Before = MoveTemp(Seated);
	Seated.Reset();
	for (APawn* P : Now)
	{
		if (P)
		{
			if (!Before.Contains(P))
			{
				Play(TEXT("S_AutoDeurDicht"), 0.f);
				if (P == Driver && !bHad)
				{
					Play(TEXT("S_AutoStart"), 0.25f);
					EngineFrom = GetWorld()->GetTimeSeconds() + 1.2;
				}
			}
			Show(P, true);
			Seated.Add(P);
		}
	}
	// this machine's player riding along: the car's camera; out again: his own view (as the driver's below)
	APawn* Mine = nullptr;
	for (APawn* P : Riders)
	{
		Mine = P && P->IsLocallyControlled() ? P : Mine;
	}
	if (Mine && !RiderPC.IsValid())
	{
		RiderPC = Cast<APlayerController>(Mine->GetController());
		if (RiderPC.IsValid())
		{
			RiderPC->SetViewTargetWithBlend(this, 0.4f);
		}
	}
	else if (!Mine && RiderPC.IsValid())
	{
		APlayerController* Old = RiderPC.Get();
		RiderPC = nullptr;
		ULabPlayerComponent* L = Old->GetPawn() ? Old->GetPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr;
		L && L->IsFirstPerson() ? L->ApplyView() : Old->SetViewTargetWithBlend(Old->GetPawn(), 0.3f);
	}
	ShowLights();
	// the driver's own machine: the car's keys over his walking keys (a higher priority eats W/A/S/D/E), its camera
	APlayerController* PC = Driver && Driver->IsLocallyControlled() ? Cast<APlayerController>(Driver->GetController()) : nullptr;
	if (PC && !LocalPC.IsValid())
	{
		LocalPC = PC;
		AActor::EnableInput(PC);       // APawn refuses it for a player who does not possess the car
		BindKeys();
		if (UEnhancedInputLocalPlayerSubsystem* S = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(PC->GetLocalPlayer()))
		{
			S->AddMappingContext(Context, 10);
		}
		PC->SetViewTargetWithBlend(this, 0.4f);
	}
	else if (!PC && LocalPC.IsValid())
	{
		APlayerController* Old = LocalPC.Get();
		LocalPC = nullptr;
		Throttle = Steer = 0.f;
		if (UEnhancedInputLocalPlayerSubsystem* S = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(Old->GetLocalPlayer()))
		{
			S->RemoveMappingContext(Context);
		}
		AActor::DisableInput(Old);
		// first person looks through its own camera, not the pawn's (15-12: after getting out it looked from the pawn, under water)
		ULabPlayerComponent* L = Old->GetPawn() ? Old->GetPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr;
		if (L && L->IsFirstPerson())
		{
			L->ApplyView();
		}
		else
		{
			Old->SetViewTargetWithBlend(Old->GetPawn(), 0.3f);
		}
	}
}

void ALabCar::BindKeys()
{
	UEnhancedInputComponent* EI = Cast<UEnhancedInputComponent>(InputComponent);
	if (!EI || Context)
	{
		return;                       // bound once: EnableInput keeps the same component on the next drive
	}
	Context = NewObject<UInputMappingContext>(this, TEXT("IMC_LabCar"));
	ThrottleAction = NewObject<UInputAction>(this, TEXT("IA_LabCarThrottle"));
	SteerAction = NewObject<UInputAction>(this, TEXT("IA_LabCarSteer"));
	BrakeAction = NewObject<UInputAction>(this, TEXT("IA_LabCarBrake"));
	ExitAction = NewObject<UInputAction>(this, TEXT("IA_LabCarExit"));
	ThrottleAction->ValueType = SteerAction->ValueType = EInputActionValueType::Axis1D;
	// the walking keys drive (W A S D, fixed in the settings menu): W gas, S brake/reverse, A/D steer
	auto Neg = [this](FEnhancedActionKeyMapping& M) { M.Modifiers.Add(NewObject<UInputModifierNegate>(this)); };
	Context->MapKey(ThrottleAction, EKeys::W);
	Neg(Context->MapKey(ThrottleAction, EKeys::S));
	Context->MapKey(SteerAction, EKeys::D);
	Neg(Context->MapKey(SteerAction, EKeys::A));
	Context->MapKey(BrakeAction, EKeys::SpaceBar);
	Context->MapKey(ExitAction, FLabSettings::Key(TEXT("k_use")));
	EI->BindAction(ThrottleAction, ETriggerEvent::Triggered, this, &ALabCar::OnThrottle);
	EI->BindAction(ThrottleAction, ETriggerEvent::Completed, this, &ALabCar::OnThrottle);
	EI->BindAction(SteerAction, ETriggerEvent::Triggered, this, &ALabCar::OnSteer);
	EI->BindAction(SteerAction, ETriggerEvent::Completed, this, &ALabCar::OnSteer);
	EI->BindAction(BrakeAction, ETriggerEvent::Triggered, this, &ALabCar::OnBrake);
	EI->BindAction(BrakeAction, ETriggerEvent::Completed, this, &ALabCar::OnBrake);
	EI->BindAction(ExitAction, ETriggerEvent::Started, this, &ALabCar::OnExit);
}

void ALabCar::OnThrottle(const FInputActionValue& V) { Throttle = V.Get<float>(); }       // Tick sends them
void ALabCar::OnSteer(const FInputActionValue& V) { Steer = V.Get<float>(); }
void ALabCar::OnBrake(const FInputActionValue& V) { bHandbrake = V.Get<bool>(); }
void ALabCar::OnExit() { ServerExit(); }

void ALabCar::ServerDrive_Implementation(float InThrottle, float InSteer, bool bInHandbrake)
{
	Throttle = FMath::Clamp(InThrottle, -1.f, 1.f);
	Steer = FMath::Clamp(InSteer, -1.f, 1.f);
	bHandbrake = bInHandbrake;
}

void ALabCar::ServerExit_Implementation()
{
	Exit();
}

void ALabCar::Tick(float Dt)
{
	Super::Tick(Dt);
	if (Wheels.Num() != WheelAt.Num() || Dt <= 0.f)
	{
		return;
	}
	if (LocalPC.IsValid())
	{
		FRotator View = LocalPC->GetControlRotation();            // mouse look: the player's own look input turns it
		View.Pitch = FMath::Clamp(FRotator::NormalizeAxis(View.Pitch), -70.f, 8.f);      // higher and the camera lies under the car
		// Rafi 27-12, "rijden is nog steeds niet soepel": the camera stayed where the mouse had left it, so every corner had to be
		// steered twice. After a second without mouse it swings back behind the car (not in reverse)
		const float Ahead = FVector::DotProduct(HasAuthority() ? Body->GetPhysicsLinearVelocity() : NetVel, Body->GetForwardVector());
		LookIdle = View.Equals(LookWas, 0.01f) ? LookIdle + Dt : 0.f;
		if (LookIdle > 1.f && Ahead > 200.f)
		{
			const float Ease = FMath::GetMappedRangeValueClamped(FVector2D(200.f, 1200.f), FVector2D(0.8f, 3.f), Ahead) * FMath::Min(1.f, LookIdle - 1.f);
			View = FMath::RInterpTo(View, FRotator(-8.f, Body->GetForwardVector().Rotation().Yaw, 0.f), Dt, Ease);
		}
		LocalPC->SetControlRotation(View);
		LookWas = LocalPC->GetControlRotation();
		LookWas.Pitch = FMath::Clamp(FRotator::NormalizeAxis(LookWas.Pitch), -70.f, 8.f);
		Arm->SetWorldRotation(View);
		if (!HasAuthority())
		{
			ServerDrive(Throttle, Steer, bHandbrake);              // every frame: a lost packet must not leave the gas stuck
		}
	}
	if (bBlue && Blue.Num() == 2)
	{
		// left, right, twice a second each: calm enough for photosensitive players (under 3 flashes a second)
		const int32 On = FMath::FloorToInt(GetWorld()->GetTimeSeconds() * 4.f) % 2;
		for (int32 i = 0; i < 2; ++i)
		{
			Blue[i]->SetVisibility(i == On);
		}
	}
	if (!HasAuthority())
	{
		if (Body->IsSimulatingPhysics())
		{
			Body->SetSimulatePhysics(false);
		}
		if (NetTime > 0.0)
		{
			const FVector Want = NetAt + NetVel * FMath::Min(GetWorld()->GetTimeSeconds() - NetTime, 0.25);
			SetActorLocationAndRotation(FMath::VInterpTo(GetActorLocation() + NetVel * Dt, Want, Dt, 10.f), FMath::QInterpTo(GetActorQuat(), NetRot, Dt, 12.f));
		}
	}
	else if (!bFlooded)
	{
		// an empty car far from every player: its street may be streamed out, and it would fall through the world. Hold it until
		// someone is near and there is ground under it again
		const FVector At = Body->GetComponentLocation();
		bool bHold = !Driver && AutoWay.Num() == 0;
		for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); bHold && It; ++It)
		{
			const APawn* P = It->IsValid() ? (*It)->GetPawn() : nullptr;
			bHold = !P || FVector::DistSquared(P->GetActorLocation(), At) > FMath::Square(15000.f);
		}
		FHitResult Ground;
		if (!bHold && !Driver && !Body->IsSimulatingPhysics())
		{
			bHold = !GetWorld()->LineTraceSingleByChannel(Ground, At + FVector(0, 0, 50), At - FVector(0, 0, 100), ECC_Visibility, FCollisionQueryParams(TEXT("LabCarGround"), false, this));
		}
		if (bHold == Body->IsSimulatingPhysics())
		{
			Body->SetSimulatePhysics(!bHold);
		}
	}
	const FTransform X = Body->GetComponentTransform();
	const FVector Up = X.GetUnitAxis(EAxis::Z), Fwd = X.GetUnitAxis(EAxis::X), Right = X.GetUnitAxis(EAxis::Y);
	const float Speed = FVector::DotProduct(HasAuthority() ? Body->GetPhysicsLinearVelocity() : NetVel, Fwd);       // cm/s, + forward
	// only the driver's machine and the server know the gas
	Engine.Update(Body, GetModel().ToString(), (Driver || bSelfDriving) && !bFlooded && GetWorld()->GetTimeSeconds() >= EngineFrom, Speed,
		(HasAuthority() || LocalPC.IsValid()) && Throttle * Speed > -50.f ? FMath::Abs(Throttle) : 0.f, Dt);
	if (Skid > 0.05f && !Tyres)
	{
		Tyres = NewObject<UAudioComponent>(this);
		Tyres->SetupAttachment(Body);
		Tyres->SetSound(LoadObject<USoundBase>(nullptr, TEXT("/Game/Lab/Fx/S_Banden.S_Banden")));      // loops
		Tyres->bAutoDestroy = false;
		Tyres->bOverrideAttenuation = true;
		Tyres->AttenuationOverrides.bAttenuate = Tyres->AttenuationOverrides.bSpatialize = true;
		Tyres->AttenuationOverrides.AttenuationShapeExtents = FVector(400.f);
		Tyres->AttenuationOverrides.FalloffDistance = 6000.f;
		Tyres->RegisterComponent();
		Tyres->Play();
	}
	if (Tyres)
	{
		TyreLoud = FMath::FInterpTo(TyreLoud, Skid, Dt, 10.f);
		Tyres->SetVolumeMultiplier(FMath::Max(0.001f, 0.6f * TyreLoud));
		Tyres->SetPitchMultiplier(0.85f + 0.3f * TyreLoud);
	}
	if (HasAuthority())
	{
		MeetPeople(Dt, X);
	}
	// the passers-by have no collision (there are hundreds): the car looks for them itself. Stepping aside every machine does
	// for itself (they are scenery there), going down the server decides
	if (UPasserbySubsystem* PS = BodyMesh && !bFlooded && FMath::Abs(Speed) > 20.f && CVarLabWalkersMeet.GetValueOnGameThread() ? GetWorld()->GetSubsystem<UPasserbySubsystem>() : nullptr)
	{
		TArray<AActor*> Hit;
		const double T0 = FPlatformTime::Seconds();
		PS->MeetCar(X, BodyMesh->GetBoundingBox(), Speed, Dt, bSelfDriving, Hit);
		MeetMs = float(FPlatformTime::Seconds() - T0) * 1000.f;
		if (HasAuthority())
		{
			for (AActor* Person : Hit)
			{
				MulticastKnock(Person, Body->GetPhysicsLinearVelocity());
				Body->AddImpulse(-Body->GetPhysicsLinearVelocity() * 120.f);      // as in MeetPeople
			}
		}
	}
	if (const bool bNow = Driver && Speed > 30.f && (Throttle < 0.f || bHandbrake); HasAuthority() && bNow != bBraking)
	{
		bBraking = bNow;
		ShowLights();
	}
	// steering: slower at speed (a real car turns the wheel less on the motorway), eased in
	if (HasAuthority() && !Driver && AutoWay.Num() > 0)
	{
		AutoDrive(Speed);
	}
	const float SteerMax = MaxSteerDeg * FMath::GetMappedRangeValueClamped(FVector2D(500.f, 3000.f), FVector2D(1.f, 0.35f), FMath::Abs(Speed));
	SteerNow = FMath::FInterpTo(SteerNow, Steer * SteerMax, Dt, 6.f);
	Spin = FMath::Fmod(Spin + FMath::RadiansToDegrees(Speed / WheelRadius) * Dt, 360.f);
	// parked: an empty car that stood still for half a second sleeps, else it creeps down the slightest slope (a hit wakes it)
	// on its springs it shakes on the spot at 6-9 cm/s and 6-8 deg/s (30-12), so what counts is that it stays within 2 cm
	const bool bStill = !Driver && AutoWay.Num() == 0 && Algo::CountIf(LastCompress, [](float C) { return C > 0.f; }) >= 3      // one wheel may hang over a kerb
		&& FVector::DistSquared(Body->GetComponentLocation(), StillAt) < 4.f
		&& Body->GetPhysicsLinearVelocity().SizeSquared() < 400.f && Body->GetPhysicsAngularVelocityInDegrees().SizeSquared() < 225.f;
	StillFor = bStill ? StillFor + Dt : 0.f;
	StillAt = bStill ? StillAt : Body->GetComponentLocation();
	const bool bParked = StillFor > 0.5f;
	if (bParked && HasAuthority() && Body->RigidBodyIsAwake())
	{
		Body->PutRigidBodyToSleep();
	}
	const bool bAuth = HasAuthority() && Body->IsSimulatingPhysics() && !bParked;
	const float Load = MassKg * Gravity / FMath::Max(1, WheelAt.Num());     // per wheel, at rest
	const float K = Load / Sag;
	const float Damp = 2.f * FMath::Sqrt(K * MassKg / WheelAt.Num()) * 0.35f;
	const float TopSpeed = TopSpeedKmh / 0.036f;
	// the engine: as hard as it may pull away, further on no more than its power gives, and against the wind until its top speed
	const float Mps = FMath::Max(1.f, FMath::Abs(Speed) * 0.01f), Watt = (Own ? Own->PowerKw : 100.f) * 850.f;      // 15 % lost on the way to the wheels
	const float Pull = FMath::Min(MassKg * Gravity * (Own ? Own->MaxG : 0.46f), Watt / Mps * 100.f);      // kg cm/s2
	const float Wind = Watt * FMath::Square(Mps) / FMath::Cube(TopSpeed * 0.01f) * 100.f;
	const int32 Drive = Own ? Own->Drive : 0;
	const bool bLocked = bHandbrake && !Driver && AutoWay.Num() == 0;       // parked: all four wheels hold (15-12: an officer walked one away)
	FCollisionQueryParams Q(TEXT("LabCarWheel"), false, this);
	if (Driver)
	{
		Q.AddIgnoredActor(Driver);
	}
	float Slide = 0.f;      // cm/s, the worst wheel
	for (int32 i = 0; i < WheelAt.Num(); ++i)
	{
		const bool bFront = i < 2, bLeft = (i % 2) == 0;
		const float Radius = WheelAt[i].Z;
		const FVector Hub = X.TransformPosition(WheelAt[i]);
		const FVector Top = Hub + Up * Travel;
		FHitResult H;
		bool bHit = GetWorld()->LineTraceSingleByChannel(H, Top, Hub - Up * (Radius + Travel), ECC_Visibility, Q);
		// water (ULabSwimComponent::BeginPlay opened it for pawns and cars, but bullets still hit it) carries no wheel
		const bool bWet = bHit && H.GetComponent() && H.GetComponent()->GetCollisionResponseToChannel(ECC_Vehicle) == ECR_Ignore;
		bOverWater = bHit ? bWet : bOverWater;
		bHit = bHit && !bWet;
		float Compress = 0.f;
		if (bHit)
		{
			Compress = FMath::Max(0.f, (Travel + Radius) - H.Distance + Sag);   // 0 = wheel hanging free
		}
		// the wheel mesh on its spring: from Sag under the body to Travel above
		const float Drop = bHit ? (H.Distance - Radius - Travel) : Travel;
		Wheels[i]->SetRelativeLocation(WheelAt[i] - FVector(0.f, 0.f, FMath::Clamp(Drop, -Travel, Travel)));
		// a right wheel without its own mesh is the left one turned round (yaw 180), so it spins the other way
		const bool bTurned = !bLeft && !WheelMeshR;
		Wheels[i]->SetRelativeRotation(FRotator(bTurned ? Spin : -Spin, (bFront ? SteerNow : 0.f) + (bTurned ? 180.f : 0.f), 0.f));
		if (!bAuth || !bHit || Compress <= 0.f)
		{
			LastCompress[i] = Compress;
			continue;
		}
		const float CompressVel = (Compress - LastCompress[i]) / Dt;
		LastCompress[i] = Compress;
		const float Normal = FMath::Max(0.f, K * Compress + Damp * CompressVel);
		Body->AddForceAtLocation(Up * Normal, Hub);
		// tyre: the wheel's own forward and side on the road
		const FQuat SteerQ(Up, FMath::DegreesToRadians(bFront ? SteerNow : 0.f));
		const FVector WFwd = FVector::VectorPlaneProject(SteerQ.RotateVector(Fwd), H.ImpactNormal).GetSafeNormal();
		const FVector WSide = FVector::CrossProduct(H.ImpactNormal, WFwd);
		const FVector V = Body->GetPhysicsLinearVelocityAtPoint(H.ImpactPoint);
		const float Grip = Normal * ((bHandbrake && !bFront && !bLocked) ? 0.35f : 1.05f);     // dry asphalt ~1.0
		// sideways: stop the slide (as much as the grip allows): this is what makes the car turn
		float Side = -FVector::DotProduct(V, WSide) * (MassKg / WheelAt.Num()) / Dt;
		// along: front-wheel drive (Touran, Octavia), brakes on all four; gas against the motion = brake
		float Along = 0.f;
		const float VAlong = FVector::DotProduct(V, WFwd);
		if (bLocked)
		{
			Along = -VAlong * (MassKg / WheelAt.Num()) / Dt;
		}
		else if (bHandbrake && !bFront)
		{
			Along = FMath::Clamp(-VAlong * MassKg * 0.5f / Dt, -Grip * 0.8f, Grip * 0.8f);   // two rear wheels: stop, not swing
		}
		else if (Throttle * VAlong < -50.f)
		{
			Along = -FMath::Sign(VAlong) * Grip * 0.9f;                            // braking
		}
		else if (FMath::Abs(Throttle) > 0.f && (Drive == 2 || bFront == (Drive == 0)))
		{
			const float Slow = Throttle > 0.f ? 1.f : FMath::Clamp(1.f - FMath::Abs(Speed) / 1000.f, 0.f, 1.f);      // reverse up to ~35 km/h
			Along = Throttle * Pull * Slow / (Drive == 2 ? WheelAt.Num() : Drive == 1 ? WheelAt.Num() - 2 : 2);
		}
		else if (Throttle == 0.f && FMath::Abs(VAlong) < 60.f)
		{
			Along = FMath::Clamp(-VAlong * (MassKg / WheelAt.Num()) / Dt, -Grip * 0.3f, Grip * 0.3f);   // standing: it crept backwards for ever (26-12)
		}
		else
		{
			Along = -VAlong * MassKg * 0.02f;                                      // rolling and engine drag
		}
		Slide = FMath::Max(Slide, FMath::Max(FMath::Abs(FVector::DotProduct(V, WSide)), bHandbrake && !bFront && !bLocked ? FMath::Abs(VAlong) : 0.f));
		// the friction circle: grip shared between sideways and along
		const FVector2D F = FVector2D(Along, Side).GetClampedToMaxSize(Grip);
		Body->AddForceAtLocation(WFwd * F.X + WSide * F.Y, H.ImpactPoint);
	}
	if (HasAuthority())
	{
		// shortcut: squeals on grass too, look at the surface under the wheel when that bothers
		Skid = FMath::GetMappedRangeValueClamped(FVector2D(120.f, 500.f), FVector2D(0.f, 1.f), Slide);
	}
	if (bAuth)
	{
		Body->AddForce(-Fwd * FMath::Sign(Speed) * Wind);
	}
	if (HasAuthority() && Body->IsSimulatingPhysics())
	{
		InWater(Dt);
	}
	static const bool bTrace = FParse::Param(FCommandLine::Get(), TEXT("LabCarTrace"));      // tests: every frame, to measure judder
	if (bTrace && LocalPC.IsValid())
	{
		const FVector L = GetActorLocation(), C = Cam->GetComponentLocation();
		UE_LOG(LogTemp, Warning, TEXT("[trace] %.4f %.5f %.1f %.1f %.2f %.1f %.1f %.2f %.2f %.2f %.2f %.1f"), GetWorld()->GetTimeSeconds(), Dt, L.X, L.Y, L.Z,
			C.X, C.Y, C.Z, GetActorRotation().Yaw, GetActorRotation().Pitch, Cam->GetComponentRotation().Yaw, Speed);
	}
	static const bool bLog = FParse::Param(FCommandLine::Get(), TEXT("LabCarLog"));      // tests: once a second in the log
	if (bLog && FMath::FloorToInt(GetWorld()->GetTimeSeconds()) != FMath::FloorToInt(GetWorld()->GetTimeSeconds() - Dt))
	{
		int32 Ground = 0;
		for (const float C : LastCompress)
		{
			Ground += C > 0.f;
		}
		const FVector L = GetActorLocation();
		const FRotator R = GetActorRotation();
		UE_LOG(LogTemp, Warning, TEXT("[car] %s km/h %.1f pos %.0f %.0f %.1f yaw %.1f pitch %.1f roll %.1f wheels %d gas %.1f steer %.1f hand %d people %.3f ms"), *GetName(), Speed * 0.036f, L.X, L.Y, L.Z,
			R.Yaw, R.Pitch, R.Roll, Ground, Throttle, SteerNow, bHandbrake ? 1 : 0, MeetMs);
	}
}

void ALabCar::InWater(float Dt)
{
	const FVector At = GetActorLocation();
	if (!bFlooded && !bOverWater && At.Z > 0.f)
	{
		return;                 // the street: nothing to ask
	}
	if (!Water.IsValid())
	{
		for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It && !Water.IsValid(); ++It)
		{
			const APawn* P = It->Get()->GetPawn();
			Water = P ? P->FindComponentByClass<ULabSwimComponent>() : nullptr;
		}
		if (!Water.IsValid())
		{
			return;
		}
	}
	// the same water line as the swimmer's; like him: in the canal only with nothing under the wheels, in the sea once it is deep
	bool bOcean = false;
	WaterLine = Water->SurfaceAt(At, bOcean);
	const float Depth = WaterLine - At.Z;           // of the car's underside
	if (Depth <= 0.f || !(bFlooded || bOverWater || bOcean))
	{
		return;
	}
	if (!bFlooded && Depth > 60.f)
	{
		bFlooded = true;        // the engine drowns
		UE_LOG(LogTemp, Warning, TEXT("[lab] %s is in the water at %s"), *GetName(), *At.ToString());
		AutoWay.Reset();        // the crew of a self-driving police car goes down with it
		bSelfDriving = false;
		while (Riders.Num() > 0)
		{
			Exit(Riders.Last());
		}
		Exit();
		SetBlueLights(false);
	}
	if (Depth > 500.f)
	{
		// out of sight in the murk (there is no canal bed): leave it there
		Body->SetSimulatePhysics(false);
		Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		SetActorHiddenInGame(true);
		return;
	}
	// it holds its air for a while (floats with the water at the doors), then fills up in ~6 s and sinks, the heavy nose first
	WetFor += Dt;
	const float Lift = FMath::GetMappedRangeValueClamped(FVector2D(1.f, 7.f), FVector2D(1.6f, 0.85f), WetFor);
	const FVector V = Body->GetPhysicsLinearVelocity();
	Body->AddForceAtLocation(FVector(0.f, 0.f, MassKg * Gravity * Lift * FMath::Min(1.f, Depth / 90.f)), At + GetActorUpVector() * 75.f - GetActorForwardVector() * 12.f);
	Body->AddForce(-V * MassKg * 1.8f);
	Body->AddTorqueInDegrees(-Body->GetPhysicsAngularVelocityInDegrees() * 2.f, NAME_None, true);
}

void ALabCar::MulticastKnock_Implementation(AActor* Person, FVector_NetQuantize Velocity)
{
	if (UPasserbySubsystem* PS = GetWorld()->GetSubsystem<UPasserbySubsystem>())
	{
		PS->KnockDown(Person, Velocity);
	}
}

void ALabCar::MeetPeople(float Dt, const FTransform& X)
{
	// people do not stop a car (their capsules are query only, ULabPlayerComponent::BeginPlay): slowly driven at they step
	// aside, at 20 km/h or more they go down
	const FVector Fwd = X.GetUnitAxis(EAxis::X), Right = X.GetUnitAxis(EAxis::Y), V = Body->GetPhysicsLinearVelocity();
	const float Speed = FVector::DotProduct(V, Fwd), Dir = FMath::Sign(Speed);
	if (!BodyMesh || FMath::Abs(Speed) < 20.f)
	{
		return;
	}
	const FBox B = BodyMesh->GetBoundingBox();
	const float Bumper = Dir > 0.f ? B.Max.X : -B.Min.X;
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		ULabCombatComponent* K = It->FindComponentByClass<ULabCombatComponent>();
		const FVector L = X.InverseTransformPosition(It->GetActorLocation());
		const float Gap = L.X * Dir - Bumper - 35.f;         // from the bumper to his capsule
		const float Closing = FMath::Abs(Speed) - FVector::DotProduct(It->GetVelocity(), Fwd) * Dir;
		if (!K || K->IsDown() || !It->GetActorEnableCollision() || FMath::Abs(L.Z - 90.f) > 90.f || FMath::Abs(L.Y) > B.Max.Y + 15.f
			|| Gap < -B.GetSize().X || Gap > 60.f + FMath::Abs(Speed) || Closing <= 0.f)
		{
			continue;
		}
		const bool bTouch = Gap < FMath::Abs(Speed) * Dt * 2.f + 5.f;
		if (FMath::Min(Closing, FMath::Abs(Speed)) * 0.036f >= 20.f)
		{
			if (bTouch)
			{
				K->HitByVehicle(V, this, 20.f);
				Body->AddImpulse(-V * 120.f);       // carrying him along costs the car about a twelfth of its speed
			}
			continue;
		}
		// to his own side of the car, unless there is no street there (a quay edge)
		const float Feet = It->GetActorLocation().Z - It->GetSimpleCollisionHalfHeight();
		auto Street = [&](float Side)
		{
			const FVector At = It->GetActorLocation() + Right * Side * 150.f;
			FCollisionQueryParams Q(TEXT("LabCarAside"), false, this);
			Q.AddIgnoredActor(*It);
			FHitResult H;
			return GetWorld()->LineTraceSingleByChannel(H, At, FVector(At.X, At.Y, Feet - 60.f), ECC_Visibility, Q);
		};
		float Side = L.Y < 0.f ? -1.f : 1.f;
		Side = !Street(Side) && Street(-Side) ? -Side : Side;
		if (!It->IsPlayerControlled())
		{
			It->AddMovementInput(Right * Side, 3.f);         // more than his controller's own wish to walk on
		}
		if (bTouch && !It->GetCharacterMovement()->IsFalling())
		{
			It->LaunchCharacter(Right * Side * 300.f + V * 1.1f + FVector(0.f, 0.f, 80.f), true, true);
		}
	}
}

void ALabCar::DriveAlong(const TArray<FVector>& Way, TFunction<void()> Arrived)
{
	if (!HasAuthority() || Driver || Way.Num() == 0)
	{
		return;
	}
	AutoWay = Way;
	OnArrived = MoveTemp(Arrived);
	AutoMoved = GetWorld()->GetTimeSeconds();
	AutoUntil = AutoMoved + 40.f;
	bHandbrake = false;
	bSelfDriving = true;
	OnRep_Lights();
}

void ALabCar::AutoDrive(float Speed)
{
	// steer at the next point, ~50 km/h, slowing to a stop at the last one; no traffic sense (empty streets at night)
	const FVector At = GetActorLocation();
	const FVector To = AutoWay[0] - At;
	const float Dist = To.Size2D();
	const bool bLast = AutoWay.Num() == 1;
	if (!bLast && Dist < 600.f)
	{
		AutoWay.RemoveAt(0);
		return;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	AutoMoved = FMath::Abs(Speed) > 50.f ? Now : AutoMoved;
	const bool bDone = Now > AutoUntil || Now > AutoMoved + 4.f || To.Z > 400.f || (bLast && (Dist < 150.f || (Dist < 500.f && FMath::Abs(Speed) < 30.f)));
	if (bDone)
	{
		AutoWay.Reset();
		Throttle = Steer = 0.f;
		bHandbrake = true;
		bSelfDriving = false;
		OnRep_Lights();
		UE_LOG(LogTemp, Warning, TEXT("[lab] %s parked %.0f cm from its stop"), *GetName(), Dist);
		if (TFunction<void()> F = MoveTemp(OnArrived))
		{
			F();
		}
		return;
	}
	const FVector Dir = To.GetSafeNormal2D();
	const float Angle = FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(Dir, GetActorRightVector()), FVector::DotProduct(Dir, GetActorForwardVector())));
	Steer = FMath::Clamp(Angle / MaxSteerDeg, -1.f, 1.f);
	// braking distance at ~4 m/s2 plus 3 m to spare: v = sqrt(2 a d)
	const float Want = FMath::Min(1400.f, bLast ? FMath::Sqrt(2.f * 400.f * FMath::Max(0.f, Dist - 300.f)) : 1400.f) * (FMath::Abs(Angle) > 45.f ? 0.4f : 1.f);
	// never over a player who stands in the way: stop (and after 4 s the crew gets out there)
	const FTransform X = GetActorTransform();
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		const ULabCombatComponent* K = It->FindComponentByClass<ULabCombatComponent>();
		const FVector L = X.InverseTransformPosition(It->GetActorLocation());
		if (K && L.X > 0.f && L.X < 700.f + Speed * Speed / 1000.f && FMath::Abs(L.Y) < 160.f && FMath::Abs(L.Z) < 250.f)
		{
			Throttle = Speed > 100.f ? -1.f : 0.f;
			bHandbrake = Speed < 300.f;
			return;
		}
	}
	Throttle = Speed > Want + 150.f ? -1.f : FMath::Clamp((Want - Speed) / 300.f, 0.f, 1.f);
	bHandbrake = bLast && Dist < 300.f && Speed < 300.f;
}

FTransform ALabCar::FitBlob(UDecalComponent* Patch, const FBox& Box, float Ground)
{
	Patch->DecalSize = FVector(20.f, Box.GetExtent().Y * 1.15f, Box.GetExtent().X * 1.08f);
	Patch->MarkRenderStateDirty();
	return FTransform(FRotator(-90.f, 0.f, 0.f), FVector(Box.GetCenter().X, Box.GetCenter().Y, Ground));
}

AActor* ALabCar::SceneryNear(const UWorld* World, const FVector& At, float Reach, const FVector& Facing)
{
	TArray<FOverlapResult> Hits;
	World->OverlapMultiByObjectType(Hits, At, FQuat::Identity, FCollisionObjectQueryParams(FCollisionObjectQueryParams::AllObjects), FCollisionShape::MakeSphere(Reach));
	AActor* Best = nullptr;      // in the narrow gap between two parked cars: the one he faces, not the first in the list
	double BestDist = TNumericLimits<double>::Max();
	for (const FOverlapResult& H : Hits)
	{
		const AStaticMeshActor* A = Cast<AStaticMeshActor>(H.GetActor());
		const UStaticMesh* M = A && !A->IsHidden() ? A->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
		// the wheels of the traffic are actors of their own, attached to the body
		if (const AStaticMeshActor* Up = A ? Cast<AStaticMeshActor>(A->GetAttachParentActor()) : nullptr)
		{
			A = Up;
			M = Up->GetStaticMeshComponent()->GetStaticMesh();
		}
		if (M && (Spec(ModelOf(M, TEXT("_full"))) || Spec(ModelOf(M, TEXT("_body")))))
		{
			// in the car's own frame: the world box of a car parked at an angle reaches over its neighbour
			const FTransform T = A->GetStaticMeshComponent()->GetComponentTransform();
			const double Dist = M->GetBoundingBox().ComputeSquaredDistanceToPoint(T.InverseTransformPosition(At + Facing * 60.f));
			if (Dist < BestDist)
			{
				BestDist = Dist;
				Best = const_cast<AStaticMeshActor*>(A);
			}
		}
	}
	return Best;
}

ALabCar* ALabCar::Take(AActor* Scenery)
{
	const AStaticMeshActor* A = Cast<AStaticMeshActor>(Scenery);
	const UStaticMesh* M = A ? A->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
	const FString Full = ModelOf(M, TEXT("_full"));
	return M ? SpawnModel(A->GetWorld(), Full.IsEmpty() ? ModelOf(M, TEXT("_body")) : Full, FTransform(A->GetActorRotation(), A->GetActorLocation()), Scenery) : nullptr;
}

void ALabCar::HideWas(ULevel* Only)
{
	for (ULevel* L : GetWorld()->GetLevels())
	{
		AActor* A = !Was.IsNone() && L && (!Only || L == Only) ? FindObjectFast<AActor>(L, Was) : nullptr;
		if (!A)
		{
			continue;
		}
		TArray<AActor*> All;
		A->GetAttachedActors(All);
		All.Add(A);
		for (AActor* X : All)
		{
			X->SetActorHiddenInGame(true);
			X->SetActorEnableCollision(false);
		}
	}
}

void ALabCar::OnLevelAdded(ULevel* Level, UWorld* World)
{
	if (World == GetWorld())
	{
		HideWas(Level);
	}
}

void ALabCar::BeginPlay()
{
	Super::BeginPlay();
	LevelHandle = FWorldDelegates::LevelAddedToWorld.AddUObject(this, &ALabCar::OnLevelAdded);
	HideWas(nullptr);
}

void ALabCar::EndPlay(const EEndPlayReason::Type Reason)
{
	FWorldDelegates::LevelAddedToWorld.Remove(LevelHandle);
	Super::EndPlay(Reason);
}

ALabCar* ALabCar::SpawnModel(UWorld* World, const FString& N, const FTransform& T, AActor* InPlaceOf)
{
	const FLabCarSpec* S = Spec(N);
	if (!S)
	{
		UE_LOG(LogTemp, Warning, TEXT("[lab] no car model %s"), *N);
		return nullptr;
	}
	ALabCar* Car = World ? World->SpawnActorDeferred<ALabCar>(ALabCar::StaticClass(), T, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn) : nullptr;
	if (!Car)
	{
		return nullptr;
	}
	Car->BodyMesh = ModelMesh(N, TEXT("body"));
	Car->WheelMesh = ModelMesh(N, TEXT("wheel_l"));
	Car->WheelMeshR = ModelMesh(N, TEXT("wheel_r"));
	Car->WheelRadius = S->Radius;
	// hubs at wheel height over the body origin (on the ground under the middle): FL, FR, RL, RR (left = -Y), and the third axle
	Car->WheelAt = {FVector(S->Front, -S->Half, S->Radius), FVector(S->Front, S->Half, S->Radius), FVector(S->Rear, -S->HalfRear, S->RadiusRear), FVector(S->Rear, S->HalfRear, S->RadiusRear)};
	if (S->Third != 0.f)
	{
		Car->WheelAt.Append({FVector(S->Third, -S->HalfRear, S->RadiusRear), FVector(S->Third, S->HalfRear, S->RadiusRear)});
	}
	Car->Look.Init(0.f, 9);
	Car->Look[0] = N == TEXT("politie") ? 0.035f : N == TEXT("gezinsauto") ? 0.64f : 0.2f;      // white, grey (the crew's own car), else silver
	Car->Look[8] = N == TEXT("taxi") ? 28.f + FMath::RandHelper(4) : FMath::RandHelper(28);      // blue plates for taxis
	if (const ALabCar* Old = Cast<ALabCar>(InPlaceOf))
	{
		Car->Was = Old->Was;            // the scenery that one replaced stays hidden
	}
	if (const AStaticMeshActor* A = Cast<AStaticMeshActor>(InPlaceOf))
	{
		Car->Was = A->GetFName();
		Car->HideWas(nullptr);      // before it lands: the two would push each other away
	}
	const UStaticMeshComponent* C = InPlaceOf ? InPlaceOf->FindComponentByClass<UStaticMeshComponent>() : nullptr;
	if (C && InPlaceOf->IsA<AStaticMeshActor>() && (ModelOf(C->GetStaticMesh(), TEXT("_full")) == N || ModelOf(C->GetStaticMesh(), TEXT("_body")) == N))
	{
		if (const TArray<float>& Same = C->GetCustomPrimitiveData().Data; Same.Num() > 8)
		{
			Car->Look = Same;      // the car you get into is the one that stood there: same paint, same plate
		}
		for (const FName Slot : C->GetMaterialSlotNames())
		{
			if (Slot.ToString().Contains(TEXT("paint")))
			{
				Car->Paint = C->GetMaterialByName(Slot);
			}
		}
	}
	FTransform Place = T;
	if (InPlaceOf && Car->BodyMesh)
	{
		// a parked van that touched a lamp post fell on its side once it became a real car (29-12): start on the nearest free spot of its bay
		const FBox B = Car->BodyMesh->GetBoundingBox();
		FCollisionQueryParams Q(SCENE_QUERY_STAT(LabCarPlace), false, Car);
		Q.AddIgnoredActor(InPlaceOf);
		auto Blocked = [&](const FVector& Shift) { return InTheWay(World, B, FTransform(T.GetRotation(), T.TransformPosition(Shift)), Q, false); };
		if (const AActor* What = Blocked(FVector::ZeroVector))
		{
			TArray<FVector> Steps;
			for (int32 X = -10; X <= 10; ++X)
			{
				for (int32 Y = -2; Y <= 2; ++Y)
				{
					Steps.Add(FVector(X * 15.f, Y * 15.f, 0.f));
				}
			}
			Steps.Sort([](const FVector& P, const FVector& O) { return P.SizeSquared() < O.SizeSquared(); });
			const FVector* Free = Steps.FindByPredicate([&](const FVector& P) { return !Blocked(P); });
			UE_LOG(LogTemp, Warning, TEXT("[lab] %s stands in %s: %s"), *InPlaceOf->GetName(), *What->GetName(), Free ? *FString::Printf(TEXT("moved %.0f along, %.0f across"), Free->X, Free->Y) : TEXT("no free spot"));
			Place.SetLocation(T.TransformPosition(Free ? *Free : FVector::ZeroVector));
		}
	}
	Car->FinishSpawning(Place);
	UE_LOG(LogTemp, Warning, TEXT("[lab] car %s (%s) at %s"), *Car->GetName(), Car->BodyMesh ? *Car->BodyMesh->GetName() : TEXT("no body mesh"), *Car->GetActorLocation().ToString());
	return Car;
}

AActor* ALabCar::InFront(const APawn* P)
{
	constexpr float Reach = 400.f;
	const FVector Fwd = FRotator(0.f, P->GetBaseAimRotation().Yaw, 0.f).Vector(), At = P->GetActorLocation() + Fwd * 250.f;
	ALabCar* Best = nullptr;
	double BestDist = FMath::Square(Reach);
	for (TActorIterator<ALabCar> It(P->GetWorld()); It; ++It)
	{
		const double Dist = It->BodyMesh ? It->BodyMesh->GetBoundingBox().ComputeSquaredDistanceToPoint(It->GetActorTransform().InverseTransformPosition(At)) : BestDist;
		if (Dist < BestDist && It->IsIdle())
		{
			BestDist = Dist;
			Best = *It;
		}
	}
	return Best ? Best : SceneryNear(P->GetWorld(), At, Reach, Fwd);
}

ALabCar* ALabCar::Swap(AActor* Old, const FString& N)
{
	ALabCar* Car = Cast<ALabCar>(Old);
	if (!Old || !Spec(N) || (Car && !Car->IsIdle()))
	{
		return nullptr;
	}
	if (Car)
	{
		Car->SetActorEnableCollision(false);
	}
	ALabCar* New = SpawnModel(Old->GetWorld(), N, FTransform(Old->GetActorRotation(), Old->GetActorLocation()), Old);
	if (Car && New)
	{
		Car->Destroy();
	}
	return New;
}

ALabCar* ALabCar::PutAhead(const APawn* P, const FString& N)
{
	UWorld* World = P->GetWorld();
	const UStaticMesh* M = Spec(N) ? ModelMesh(N, TEXT("body")) : nullptr;
	if (!M)
	{
		return nullptr;
	}
	const FBox B = M->GetBoundingBox();
	const FRotator Aim(0.f, P->GetBaseAimRotation().Yaw, 0.f);
	const FVector Feet = P->GetActorLocation() - FVector(0.f, 0.f, P->GetSimpleCollisionHalfHeight());
	FCollisionQueryParams Q(SCENE_QUERY_STAT(LabCarAhead), false, P);
	if (const ULabPlayerComponent* L = P->FindComponentByClass<ULabPlayerComponent>())
	{
		Q.AddIgnoredActor(L->GetBody());
	}
	for (float Gap = 200.f; Gap <= 1400.f; Gap += 100.f)
	{
		for (const float Turn : {0.f, 90.f})           // nose away from him, or across his way
		{
			const FVector Mid = Feet + Aim.Vector() * (Gap + (Turn == 0.f ? -B.Min.X : B.GetExtent().Y));
			FHitResult Ground, Wall;
			if (!World->LineTraceSingleByChannel(Ground, Mid + FVector(0.f, 0.f, 200.f), Mid - FVector(0.f, 0.f, 200.f), ECC_Visibility, Q)
				|| Ground.ImpactNormal.Z < 0.9f || World->LineTraceSingleByChannel(Wall, P->GetPawnViewLocation(), Ground.ImpactPoint + FVector(0.f, 0.f, 100.f), ECC_Visibility, Q))
			{
				continue;                               // a canal, a slope, or behind a wall
			}
			const FTransform T(Aim + FRotator(0.f, Turn, 0.f), Ground.ImpactPoint + FVector(0.f, 0.f, 5.f));
			// all four corners on the ground: not with its nose over the quay
			const bool bFlat = !Algo::AnyOf(TArray<FVector2D>{{B.Min.X, B.Min.Y}, {B.Min.X, B.Max.Y}, {B.Max.X, B.Min.Y}, {B.Max.X, B.Max.Y}}, [&](const FVector2D& C)
			{
				FHitResult H;
				const FVector W = T.TransformPosition(FVector(C.X * 0.9, C.Y * 0.9, 0.));
				return !World->LineTraceSingleByChannel(H, W + FVector(0.f, 0.f, 60.f), W - FVector(0.f, 0.f, 60.f), ECC_Visibility, Q);
			});
			if (bFlat && !InTheWay(World, B, T, Q, true))
			{
				return SpawnModel(World, N, T);
			}
		}
	}
	return nullptr;
}

// lab.car <name>: a drivable car 8 m ahead (the models: Specs above), e.g. lab.car sedan; without a name: the list
static FAutoConsoleCommandWithWorldAndArgs GLabCar(
	TEXT("lab.car"), TEXT("Spawn a drivable car ahead: lab.car <name>"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		APawn* P = PC ? PC->GetPawn() : nullptr;
		if (Args.Num() < 1)
		{
			for (const FLabCarSpec& S : Specs)
			{
				UE_LOG(LogTemp, Display, TEXT("lab.car %s  = %s"), S.Name, *FLabSettings::L(S.En, S.Nl));
			}
			return;
		}
		if (!P || World->GetNetMode() == NM_Client)
		{
			return;
		}
		const FTransform T(FRotator(0.f, P->GetActorRotation().Yaw, 0.f), P->GetActorLocation() + P->GetActorForwardVector() * 800.f + FVector(0.f, 0.f, 80.f));
		ALabCar::SpawnModel(World, Args[0], T);
	}));

// test of running people over: lab.officers <cm> puts the two nearest guards or officers that far ahead of the last car
static FAutoConsoleCommandWithWorldAndArgs GLabOfficers(
	TEXT("lab.officers"), TEXT("Put the two nearest officers ahead of the last car: lab.officers <cm>"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		ALabCar* Car = nullptr;
		for (TActorIterator<ALabCar> It(World); It; ++It)
		{
			Car = *It;
		}
		if (!Car || World->GetNetMode() == NM_Client)
		{
			return;
		}
		TArray<ACharacter*> Men;
		for (TActorIterator<ACharacter> It(World); It; ++It)
		{
			const ULabCombatComponent* K = It->FindComponentByClass<ULabCombatComponent>();
			if (K && !K->IsDown() && !It->IsPlayerControlled())
			{
				Men.Add(*It);
			}
		}
		Men.Sort([Car](const ACharacter& A, const ACharacter& B) { return A.GetSquaredDistanceTo(Car) < B.GetSquaredDistanceTo(Car); });
		const float Ahead = Args.Num() > 0 ? FCString::Atof(*Args[0]) : 2500.f;
		for (int32 i = 0; i < FMath::Min(2, Men.Num()); ++i)
		{
			Men[i]->TeleportTo(Car->GetActorLocation() + Car->GetActorForwardVector() * Ahead + Car->GetActorRightVector() * (i ? 45.f : -45.f) + FVector(0.f, 0.f, 100.f),
				(-Car->GetActorForwardVector()).Rotation(), false, true);
		}
	}));

// lab.walkers <cm>: six passers-by in front of the last car
static FAutoConsoleCommandWithWorldAndArgs GLabWalkers(
	TEXT("lab.walkers"), TEXT("Test: put six passers-by in front of the last car: lab.walkers <cm>"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		ALabCar* Car = nullptr;
		for (TActorIterator<ALabCar> It(World); It; ++It)
		{
			Car = *It;
		}
		if (UPasserbySubsystem* PS = Car ? World->GetSubsystem<UPasserbySubsystem>() : nullptr)
		{
			PS->PlaceAhead(Car->GetActorTransform(), Args.Num() > 0 ? FCString::Atof(*Args[0]) : 1500.f);
		}
	}));

// BugItGo does not work on a listen server (no cheats there), so tests of playing together move the host with this
static FAutoConsoleCommandWithWorldAndArgs GLabGoto(
	TEXT("lab.goto"), TEXT("Host: move yourself: lab.goto <X> <Y> <Z> <yaw>"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		APlayerController* PC = World && World->GetNetMode() != NM_Client ? World->GetFirstPlayerController() : nullptr;
		if (PC && PC->GetPawn() && Args.Num() >= 4)
		{
			const FRotator Rot(0.f, FCString::Atof(*Args[3]), 0.f);
			PC->GetPawn()->TeleportTo(FVector(FCString::Atof(*Args[0]), FCString::Atof(*Args[1]), FCString::Atof(*Args[2])), Rot, false, true);
			PC->SetControlRotation(Rot);
		}
	}));

// lab.record <name>: record the game's sound, again without a name: stop and write Saved/BouncedWavFiles/<name>.wav
static FAutoConsoleCommandWithWorldAndArgs GLabRecord(
	TEXT("lab.record"), TEXT("Record the game's sound: lab.record <name> starts, lab.record stops and writes the wav"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		static FString Name;
		if (Args.Num() > 0 && Name.IsEmpty())
		{
			Name = Args[0];
			UAudioMixerBlueprintLibrary::StartRecordingOutput(World, 30.f);
		}
		else if (Args.Num() == 0 && !Name.IsEmpty())
		{
			UAudioMixerBlueprintLibrary::StopRecordingOutput(World, EAudioRecordingExportType::WavFile, Name, FString());
			Name.Reset();
		}
	}));

// tests of playing together: lab.gather puts the other players beside the host, lab.gather car beside the last car
static FAutoConsoleCommandWithWorldAndArgs GLabGather(
	TEXT("lab.gather"), TEXT("Host: bring the other players here (lab.gather car: to the driver's door of the last car)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		APlayerController* Host = World && World->GetNetMode() != NM_Client ? World->GetFirstPlayerController() : nullptr;
		const AActor* To = Host ? Host->GetPawn() : nullptr;
		for (TActorIterator<ALabCar> It(World); It && Args.Num() > 0; ++It)
		{
			To = *It;
		}
		int32 N = 0;
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It && To; ++It)
		{
			if (APawn* P = It->Get() != Host ? It->Get()->GetPawn() : nullptr)
			{
				const float Side = Args.Num() > 0 ? -190.f : 120.f * ++N;
				P->TeleportTo(To->GetActorLocation() + To->GetActorRightVector() * Side + FVector(0.f, 0.f, Args.Num() > 0 ? 100.f : 0.f), To->GetActorRotation(), false, true);
				It->Get()->ClientSetRotation(To->GetActorRotation());
			}
		}
	}));
