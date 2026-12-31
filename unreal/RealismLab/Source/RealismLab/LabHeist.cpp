#include "LabHeist.h"
#include "Algo/Sort.h"
#include "Components/DecalComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "LabShop.h"
#include "LabHUD.h"
#include "LabSave.h"

#include "Components/CapsuleComponent.h"
#include "Components/LightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkyLight.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/StaticMeshActor.h"
#include "Components/PointLightComponent.h"
#include "Components/RectLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "EngineUtils.h"
#include "Algo/Reverse.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "LabCar.h"
#include "LabCombatComponent.h"
#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/PointLight.h"
#include "Engine/TextureRenderTarget2D.h"
#include "HAL/FileManager.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"
#include "Misc/FileHelper.h"
#include "LabEnemyController.h"
#include "LabGameMode.h"
#include "LabPlanBoard.h"
#include "LabPlayerComponent.h"
#include "Engine/StaticMesh.h"
#include "LabSettings.h"
#include "MuseumDoor.h"
#include "Net/UnrealNetwork.h"

// ---------------------------------------------------------------------------------------------------------------- state

ALabHeistState::ALabHeistState()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicatingMovement(false);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.2f;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Flat(TEXT("/Engine/BasicShapes/Plane.Plane"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Glow(TEXT("/Engine/EngineMaterials/Widget3DPassThrough_Opaque_OneSided.Widget3DPassThrough_Opaque_OneSided"));
	SignPlane = Flat.Object;
	SignGlow = Glow.Object;
}

// Rafi 19-12: part of the painting rooms dark at night
static TAutoConsoleVariable<bool> CVarDarkRooms(TEXT("heist.DarkRooms"), true, TEXT("After closing the lamps in half the painting rooms are out"));
// Look round 1 (Rafi 26-12, target renders: project folder grafisch-advies/doel_nacht.jpg). The warm night light and its
// saturation stay as they are: Rafi rejected a cooler white balance as grey and unreal
static TAutoConsoleVariable<float> CVarNightSky(TEXT("lab.NightSky"), 6.f, TEXT("How much brighter the moonlit sky is than the real one, so the roofs stand out against it (1 = real, black)"));
static TAutoConsoleVariable<float> CVarNightBloom(TEXT("lab.NightBloom"), 1.f, TEXT("Glow around the lamps at night (engine default 0.675)"));
static TAutoConsoleVariable<float> CVarDayShadows(TEXT("lab.DayShadows"), 0.6f, TEXT("Local exposure by day: shadow contrast, lower = lighter shadows (1 = off)"));
static TAutoConsoleVariable<float> CVarDayHighlights(TEXT("lab.DayHighlights"), 0.85f, TEXT("Local exposure by day: highlight contrast, lower = softer sunlit walls (1 = off)"));
// round 2 (Rafi 27-12: clouds, stars and mist)
static TAutoConsoleVariable<float> CVarStars(TEXT("lab.Stars"), 2.f, TEXT("Brightness of the stars"));
static TAutoConsoleVariable<float> CVarMoon(TEXT("lab.Moon"), 0.6f, TEXT("Brightness of the moon"));
static TAutoConsoleVariable<float> CVarNightClouds(TEXT("lab.NightClouds"), 2.f, TEXT("How much brighter moonlit clouds are than real ones, like lab.NightSky"));
static TAutoConsoleVariable<float> CVarCloudCover(TEXT("lab.CloudCover"), -0.1f, TEXT("Cloud_GlobalCoverage of the engine's cloud material, higher = more cloud (99 = the material's own)"));
static TAutoConsoleVariable<float> CVarNightHaze(TEXT("lab.NightHaze"), 1.5f, TEXT("Haze near the camera at night, times the day's: the glow around lamps and torches (0 = off)"));
static TAutoConsoleVariable<float> CVarMorningMist(TEXT("lab.MorningMist"), 0.05f, TEXT("Density of the low mist over canal and polder in the early morning (0 = off)"));
// round 3 (Rafi 28-12: a better evening sky, like GTA V and Red Dead Redemption 2; rain and wet streets)
static TAutoConsoleVariable<float> CVarDayExposure(TEXT("lab.DayExposure"), -0.5f, TEXT("Exposure bias by day (-0.5 = the level's own)"));
static TAutoConsoleVariable<float> CVarDayMin(TEXT("lab.DayMin"), 2048.f, TEXT("How dark a view by day may open up the camera, cd/m2 (1024 = the level's own: a street in the sun is nearly white)"));
static TAutoConsoleVariable<float> CVarDusk(TEXT("lab.Dusk"), 1.f, TEXT("Brightness of the afterglow after sunset and before sunrise (0 = off)"));
static TAutoConsoleVariable<float> CVarDuskFill(TEXT("lab.DuskFill"), 20.f, TEXT("How much extra light the twilight sky gives the ground, times the night's (3: facades stayed black)"));
static TAutoConsoleVariable<float> CVarMoonGlow(TEXT("lab.MoonGlow"), 0.4f, TEXT("How strongly clouds light up round the moon, times the day's (1 = a big grey glow)"));
static TAutoConsoleVariable<float> CVarRain(TEXT("lab.Rain"), -1.f, TEXT("Rain: 0 = never, 1 = pouring, -1 = the weather decides (set on the server)"));
static TAutoConsoleVariable<float> CVarRainCover(TEXT("lab.RainCover"), 0.4f, TEXT("lab.CloudCover while it pours"));
static TAutoConsoleVariable<float> CVarWet(TEXT("lab.Wet"), -1.f, TEXT("How wet the streets are, 0..1 (-1 = follows the rain)"));
static TAutoConsoleVariable<int32> CVarWetSsr(TEXT("lab.WetReflections"), 2, TEXT("r.SSR.Quality on wet streets while the menu's Reflections are Low (0 = none)"));

/** Where the moon stands: high in the south-west. The light shines this way. */
static const FRotator MoonLight(-40.f, 135.f, 0.f);
/** The sun is this far under the horizon when its light becomes the moon's: both are out then, so nobody sees it turn. */
static constexpr float MoonFrom = -4.5f;

namespace
{
	// the museum in the Wereld (tools/buildings/museum_heist.py to_city): its corner and its x and y axis, cm
	const FVector2D MuseumO(-69062.0, -12200.0), MuseumX(0.991658, 0.128898), MuseumY(0.128898, -0.991658);
	// the dark rooms on the first floor (museum.py rooms_y, metres): two next to each other in either wing, so there is a
	// dark way through; the masterpieces and the top piece stay lit
	const FBox2D DarkRoom[] = {
		FBox2D(FVector2D(0.45, 30.5), FVector2D(13.55, 50.0)),        // paintings 1700
		FBox2D(FVector2D(0.45, 50.0), FVector2D(13.55, 69.5)),        // paintings 1800
		FBox2D(FVector2D(53.05, 50.0), FVector2D(63.55, 69.5)),       // portraits
		FBox2D(FVector2D(53.05, 69.5), FVector2D(63.55, 86.45)),      // landscapes
	};

	/** The green exit sign: a man running to a door, and the way on. */
	void DrawExitSign(UObject* World, UTextureRenderTarget2D* To)
	{
		UCanvas* C = nullptr;
		FVector2D Size;
		FDrawToRenderTargetContext X;
		UKismetRenderingLibrary::BeginDrawCanvasToRenderTarget(World, To, C, Size, X);
		if (C)
		{
			auto Line = [C](float X0, float Y0, float X1, float Y1, float W)
			{
				FCanvasLineItem L(FVector2D(X0, Y0), FVector2D(X1, Y1));
				L.LineThickness = W;
				L.SetColor(FLinearColor::White);
				C->DrawItem(L);
			};
			FCanvasNGonItem Head(FVector2D(262.f, 62.f), FVector2D(24.f, 24.f), 24, FLinearColor::White);
			C->DrawItem(Head);
			Line(250.f, 92.f, 220.f, 170.f, 40.f);      // body
			Line(248.f, 100.f, 300.f, 135.f, 18.f);     // arms
			Line(300.f, 135.f, 335.f, 115.f, 18.f);
			Line(240.f, 100.f, 185.f, 105.f, 18.f);
			Line(185.f, 105.f, 165.f, 145.f, 18.f);
			Line(222.f, 165.f, 278.f, 200.f, 22.f);     // legs
			Line(278.f, 200.f, 262.f, 262.f, 22.f);
			Line(218.f, 165.f, 190.f, 222.f, 22.f);
			Line(190.f, 222.f, 125.f, 228.f, 22.f);
			Line(395.f, 30.f, 395.f, 270.f, 16.f);      // door
			Line(387.f, 38.f, 500.f, 38.f, 16.f);
			Line(492.f, 30.f, 492.f, 270.f, 16.f);
			Line(720.f, 250.f, 720.f, 70.f, 34.f);      // straight on
			Line(708.f, 62.f, 790.f, 144.f, 34.f);
			Line(732.f, 62.f, 650.f, 144.f, 34.f);
		}
		UKismetRenderingLibrary::EndDrawCanvasToRenderTarget(World, X);
		To->UpdateResourceImmediate(false);             // its mips
	}
}

void ALabHeistState::DarkRooms(bool bDark)
{
	if (!bDark && !bRoomsDark)
	{
		return;
	}
	bRoomsDark = bDark;
	if (!ExitSigns && bDark && SignPlane && SignGlow)
	{
		FActorSpawnParameters Par;
		Par.ObjectFlags |= RF_Transient;
		ExitSigns = GetWorld()->SpawnActor<AActor>(Par);
		USceneComponent* Root = NewObject<USceneComponent>(ExitSigns);
		ExitSigns->SetRootComponent(Root);
		Root->RegisterComponent();
		UTextureRenderTarget2D* Face = NewObject<UTextureRenderTarget2D>(ExitSigns);
		Face->RenderTargetFormat = RTF_RGBA8_SRGB;
		Face->bAutoGenerateMips = true;
		Face->MipsSamplerFilter = TF_Trilinear;
		Face->ClearColor = FLinearColor(0.f, 0.25f, 0.085f);
		Face->InitAutoFormat(900, 300);
		Face->UpdateResourceImmediate(true);
		DrawExitSign(this, Face);
		UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(SignGlow, ExitSigns);
		M->SetTextureParameterValue(TEXT("SlateUI"), Face);
		M->SetVectorParameterValue(TEXT("TintColorAndOpacity"), FLinearColor(12.f, 12.f, 12.f, 1.f));
		const FVector Out(MuseumY, 0.f);                // every sign hangs over the doorway towards the front stairs, facing back
		const FRotator Rot = FRotationMatrix::MakeFromXZ(FVector(Out.Y, -Out.X, 0.f), Out).Rotator();
		for (const FBox2D& R : DarkRoom)
		{
			const FVector2D L = FVector2D(R.GetCenter().X, R.Min.Y + 0.13);       // the wall is 20 cm
			const FVector At(MuseumO + (MuseumX * L.X + MuseumY * L.Y) * 100.0, R.Min.X < 30.0 ? 1205.0 : 1168.0);
			UStaticMeshComponent* S = NewObject<UStaticMeshComponent>(ExitSigns);
			S->SetStaticMesh(SignPlane);
			S->SetMaterial(0, M);
			S->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			S->SetCastShadow(false);
			S->SetupAttachment(Root);
			S->SetWorldTransform(FTransform(Rot, At, FVector(0.6f, 0.2f, 1.f)));
			S->RegisterComponent();
			UPointLightComponent* G = NewObject<UPointLightComponent>(ExitSigns);
			G->SetMobility(EComponentMobility::Movable);
			G->IntensityUnits = ELightUnits::Lumens;
			G->Intensity = 60.f;
			G->LightColor = FLinearColor(0.1f, 1.f, 0.35f).ToFColor(true);
			G->AttenuationRadius = 1000.f;
			G->CastShadows = false;
			G->SetupAttachment(Root);
			G->SetWorldLocation(At + Out * 30.f - FVector(0.f, 0.f, 15.f));
			G->RegisterComponent();
		}
	}
	// the museum's lamps have no shadows: left alone the neighbours light a dark room through its walls and floor. Point
	// lights with shadows cost 0.7 ms each and 90 of them crashed the renderer (19-12), so the lamps beside and below a
	// dark room shine down only, as under a shade (one shadow map, not six), and only those beside it get shadows
	int32 Off = 0;
	for (TActorIterator<APointLight> It(GetWorld()); It; ++It)      // again every scan: World Partition brings them in later
	{
		UPointLightComponent* L = It->PointLightComponent;
		const FVector At = It->GetActorLocation();
		const FVector2D D = FVector2D(At) - MuseumO, P = FVector2D(FVector2D::DotProduct(D, MuseumX), FVector2D::DotProduct(D, MuseumY)) / 100.f;
		if (!L || P.X < 0.f || P.X > 64.f || P.Y < 0.f || P.Y > 100.f)
		{
			continue;
		}
		float Away = 1e9f;          // cm to the nearest dark room
		for (const FBox2D& R : DarkRoom)
		{
			Away = FMath::Min(Away, FMath::Sqrt(FMath::Square(FMath::Max(760.f - (float)At.Z, 0.f)) + (float)R.ComputeSquaredDistanceToPoint(P) * 10000.f));
		}
		if (Away < 1.f)
		{
			L->SetVisibility(!bDark);
			++Off;
		}
		else if (At.Z < 760.f || Away < 600.f)
		{
			const FIntVector Key(At);
			if (bDark && Away < L->AttenuationRadius && ExitSigns && !DarkDown.Contains(Key))
			{
				DarkDown.Add(Key);
				USpotLightComponent* S = NewObject<USpotLightComponent>(ExitSigns);
				S->SetMobility(EComponentMobility::Movable);
				S->IntensityUnits = ELightUnits::Candelas;
				S->Intensity = L->ComputeLightBrightness() / 10000.f;
				S->bUseTemperature = L->bUseTemperature;
				S->Temperature = L->Temperature;
				S->LightColor = L->LightColor;
				S->AttenuationRadius = At.Z < 760.f ? L->AttenuationRadius : FMath::Min(L->AttenuationRadius, 1000.f);
				S->OuterConeAngle = 80.f;
				S->InnerConeAngle = 65.f;
				S->CastShadows = At.Z > 760.f;
				S->ShadowResolutionScale = 0.5f;
				S->SetupAttachment(ExitSigns->GetRootComponent());
				S->SetWorldLocationAndRotation(At, FRotator(-90.f, 0.f, 0.f));
				S->RegisterComponent();
			}
			if (DarkDown.Contains(Key))
			{
				L->SetVisibility(!bDark);
			}
		}
		else if (bDark && Away < L->AttenuationRadius)
		{
			DarkReach.Add(L, L->AttenuationRadius);
			L->SetAttenuationRadius(Away);
		}
	}
	if (!bDark)
	{
		for (const TPair<TWeakObjectPtr<UPointLightComponent>, float>& R : DarkReach)
		{
			if (R.Key.IsValid())
			{
				R.Key->SetAttenuationRadius(R.Value);
			}
		}
		DarkReach.Reset();
	}
	if (ExitSigns)
	{
		ExitSigns->SetActorHiddenInGame(!bDark);
	}
	UE_LOG(LogTemp, Display, TEXT("[heist] painting rooms %s: %d lamps, %d shorter, %d down only"), bDark ? TEXT("dark") : TEXT("lit"),
		Off, DarkReach.Num(), DarkDown.Num());
}

void ALabHeistState::BeginPlay()
{
	Super::BeginPlay();
	float H = 0.f;
	if (HasAuthority() && FParse::Value(FCommandLine::Get(), TEXT("LabHour="), H))
	{
		Hour = FMath::Fmod(H, 24.f);
	}
	else if (ULabSaves* Saves = HasAuthority() ? ULabSaves::Get(this) : nullptr)
	{
		Hour = FMath::Fmod(FMath::Max(0.f, Saves->HostWorld()->Hour), 24.f);      // where this world was left
	}
	if (HasAuthority() && !FParse::Value(FCommandLine::Get(), TEXT("LabNote="), NoteSpot))      // tests: -LabNote=2
	{
		NoteSpot = FMath::RandRange(0, 255);
	}
	FParse::Value(FCommandLine::Get(), TEXT("LabPoliceDelay="), PoliceDelay);   // tests: -LabPoliceDelay=10
}

// <Name>_Politie: MetaHuman in the approved police uniform (tools/people/make_police_uniform.py)
static const TCHAR* const PoliceNames[] = {TEXT("Bram"), TEXT("Daan"), TEXT("Sem"), TEXT("Youssef")};

void ALabHeistState::SkyTick(float Elev, float Dark)
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	UDirectionalLightComponent* Light = Sun.IsValid() ? Cast<UDirectionalLightComponent>(Sun->GetLightComponent()) : nullptr;
	if (!bSkyMade)
	{
		bSkyMade = true;
		FActorSpawnParameters P;
		P.ObjectFlags |= RF_Transient;
		if (AVolumetricCloud* C = GetWorld()->SpawnActor<AVolumetricCloud>(P))
		{
			Clouds = C->FindComponentByClass<UVolumetricCloudComponent>();
			if (Clouds.IsValid())
			{
				Clouds->SetLayerBottomAltitude(1.5f);      // km: Dutch fair-weather cumulus
				Clouds->SetLayerHeight(3.f);
				Clouds->SetViewSampleCountScale(0.5f);         // half the samples: 28-12 the full number cost 2 to 3 ms
				Clouds->SetShadowViewSampleCountScale(0.5f);
				if (UMaterialInterface* CloudBase = Clouds->Material.LoadSynchronous())
				{
					CloudMat = UMaterialInstanceDynamic::Create(CloudBase, this);
					Clouds->SetMaterial(CloudMat);
				}
			}
		}
		if (Light)
		{
			Light->CloudShadowMapResolutionScale = 0.5f;
			Light->CloudShadowRaySampleCountScale = 0.5f;
		}
		TActorIterator<AExponentialHeightFog> F(GetWorld());
		Fog = F ? F->GetComponent() : nullptr;
		if (Fog.IsValid())
		{
			Fog->SetVolumetricFogScatteringDistribution(0.5f);
			Fog->SetVolumetricFogDistance(6000.f);
			Fog->SetSecondFogHeightFalloff(4.f);           // half as thick every 2.5 m up
			Fog->SetSecondFogHeightOffset(0.f);
		}
		UStaticMesh* Ball = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
		UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Lab/Sky/M_Nachthemel.M_Nachthemel"));
		if (Ball && M)
		{
			P.CustomPreSpawnInitialization = [](AActor* A) { CastChecked<AStaticMeshActor>(A)->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable); };
			if (AStaticMeshActor* D = GetWorld()->SpawnActor<AStaticMeshActor>(P))
			{
				UStaticMeshComponent* C = D->GetStaticMeshComponent();
				DomeMat = UMaterialInstanceDynamic::Create(M, this);
				D->SetActorEnableCollision(false);      // on the actor: a static mesh actor takes the collision of its mesh back, and the ball threw the player into the sky
				C->SetCastShadow(false);
				C->bAffectDynamicIndirectLighting = false;
				C->bAffectDistanceFieldLighting = false;
				C->SetStaticMesh(Ball);
				C->SetMaterial(0, DomeMat);
				D->SetActorScale3D(FVector(800000.f));     // 400 km: behind the clouds down to the horizon
				Dome = D;
			}
		}
		UE_LOG(LogTemp, Warning, TEXT("[heist] sky: clouds %s, fog %s, stars %s"), Clouds.IsValid() ? TEXT("made") : TEXT("missing"), Fog.IsValid() ? TEXT("found") : TEXT("missing"), Dome.IsValid() ? TEXT("made") : TEXT("missing"));
	}
	if (Light)
	{
		// the clouds do not follow the atmosphere's lab.NightSky factor: without this black holes in a blue sky
		FLinearColor Glow = FMath::Lerp(FLinearColor::White, FLinearColor::White * CVarNightClouds.GetValueOnGameThread(), 1.f - FMath::SmoothStep(-2.f, 3.f, Elev));
		if (Elev > MoonFrom)
		{
			// a low sun lights them pure red (28-12: dirty red clouds); blue sky light makes real ones salmon and violet
			Glow *= FMath::Lerp(FLinearColor::White, FLinearColor(0.8f, 1.5f, 3.5f), 1.f - FMath::SmoothStep(0.f, 8.f, Elev));
		}
		const bool bCloudShadow = Elev > 0.f;      // nobody sees them by moonlight, and they cost 2 ms
		if (!Light->CloudScatteredLuminanceScale.Equals(Glow) || Light->bCastCloudShadows != bCloudShadow)
		{
			Light->bCastCloudShadows = bCloudShadow;
			Light->CloudScatteredLuminanceScale = Glow;
			Light->MarkRenderStateDirty();
		}
	}
	if (Light)
	{
		// under the horizon this light is deep red: the morning mist glowed like fire. The moon may light it again
		Light->SetVolumetricScatteringIntensity(Elev < MoonFrom ? 1.f : FMath::SmoothStep(-1.f, 4.f, Elev));
	}
	if (CloudMat && CVarCloudCover.GetValueOnGameThread() < 99.f)
	{
		CloudMat->SetScalarParameterValue(TEXT("Cloud_GlobalCoverage"), FMath::Lerp(CVarCloudCover.GetValueOnGameThread(), CVarRainCover.GetValueOnGameThread(), Rain));
		// moonlight straight through a cloud: the day's forward scattering made one big grey glow of it (28-12)
		FLinearColor Phase;
		if (CloudMat->Parent && CloudMat->Parent->GetVectorParameterValue(FHashedMaterialParameterInfo(TEXT("Phase_Controls")), Phase))
		{
			const float Less = Elev < MoonFrom ? CVarMoonGlow.GetValueOnGameThread() : 1.f;
			CloudMat->SetVectorParameterValue(TEXT("Phase_Controls"), FLinearColor(Phase.R * Less, Phase.G * Less, Phase.B, Phase.A));
		}
	}
	if (Dome.IsValid())
	{
		// from a low sun on: the night's exposure and sky factor fade the real sky from 4 deg already, and at 19:00 it was
		// black (28-12). The afterglow takes over as it fades, and is gone when the sun is 16 deg under
		const bool bSunset = Elev < 4.5f;
		Dome->SetActorHiddenInGame(!bSunset);
		if (bSunset && Night.IsValid())
		{
			const float In = 1.f - FMath::SmoothStep(-8.f, -2.f, Elev);
			const float Glow = (1.f - FMath::SmoothStep(-0.5f, 4.5f, Elev)) * FMath::SmoothStep(-16.f, -5.f, Elev) * FMath::Lerp(1.f, 0.35f, Rain);
			const float Warm = FMath::SmoothStep(-9.f, -1.f, Elev);
			const float Show = 0.12f + 0.6f * FMath::Pow(1.f - Warm, 4.f);      // measured (28-12): darker every minute, no pale pink at 19:00 and no dip at 19:18
			DomeMat->SetVectorParameterValue(TEXT("MoonDir"), FLinearColor(-MoonLight.Vector()));
			DomeMat->SetVectorParameterValue(TEXT("SunDir"), FLinearColor(-FRotator(0.f, 15.f * Hour - 105.f, 0.f).Vector()));
			DomeMat->SetScalarParameterValue(TEXT("Stars"), In * (1.f - Rain) * CVarStars.GetValueOnGameThread());
			DomeMat->SetScalarParameterValue(TEXT("Moon"), In * (1.f - Rain) * CVarMoon.GetValueOnGameThread());
			// its colours are as seen on the screen: over 0.18 (middle grey) times what the camera makes middle grey now
			DomeMat->SetScalarParameterValue(TEXT("Dusk"), CVarDusk.GetValueOnGameThread() * Show * Glow * 0.125f * FMath::Pow(2.f, FMath::Lerp(13.3f, 2.f, Dark)) / 0.18f);
			DomeMat->SetScalarParameterValue(TEXT("Warm"), Warm);
		}
	}
	if (Fog.IsValid())
	{
		// mist gathers over cold water and grass before sunrise and burns off by ten; a trace of it all night
		const float Mist = FMath::Max3(0.15f * Dark, 0.3f * Rain, FMath::SmoothStep(4.f, 6.f, Hour) * (1.f - FMath::SmoothStep(8.f, 10.f, Hour)));
		const float Haze = FMath::Max(1.f, CVarNightHaze.GetValueOnGameThread() * FMath::Max(Dark, Mist));
		const bool bVolumetric = CVarNightHaze.GetValueOnGameThread() > 0.f && (Dark > 0.f || Mist > 0.f);      // by day it only costs time
		Fog->SetSecondFogDensity(Mist * CVarMorningMist.GetValueOnGameThread());
		Fog->SetVolumetricFogExtinctionScale(Haze);
		if (Fog->bEnableVolumetricFog != bVolumetric)
		{
			Fog->SetVolumetricFog(bVolumetric);
		}
	}
}

void ALabHeistState::RainTick(float DeltaSeconds)
{
	const float Forced = CVarRain.GetValueOnGameThread();
	if (HasAuthority())
	{
		// every three game hours the weather may turn: about one in three is wet, as in a Dutch autumn
		if (const int32 Part = FMath::FloorToInt32(Hour / 3.f); Part != RainPart)
		{
			RolledRain = RainPart >= 0 && FMath::FRand() < 0.35f ? FMath::FRandRange(0.4f, 1.f) : 0.f;      // a game starts dry
			RainPart = Part;
		}
		RainGoal = Forced >= 0.f ? FMath::Min(Forced, 1.f) : RolledRain;
	}
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	Rain = FMath::FInterpConstantTo(Rain, RainGoal, DeltaSeconds, 1.f / 15.f);
	// wet within a minute, dry again after four game hours
	Wet = FMath::Clamp(Wet + DeltaSeconds * (Rain > 0.05f ? Rain / 45.f : -1.f / 240.f), 0.f, 1.f);
	if (!bRainMade)
	{
		bRainMade = true;
		Weer = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Lab/Sky/MPC_Weer.MPC_Weer"));
		UStaticMesh* Card = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
		UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Lab/Sky/M_Regen.M_Regen"));
		FActorSpawnParameters P;
		P.ObjectFlags |= RF_Transient;
		if (AActor* A = Card && M ? GetWorld()->SpawnActor<AActor>(P) : nullptr)
		{
			// the material puts each card on its own falling drop round the camera; 40 m large here only so none is culled
			UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(A);
			C->SetMobility(EComponentMobility::Movable);
			C->SetStaticMesh(Card);
			C->SetMaterial(0, M);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCastShadow(false);
			C->bAffectDynamicIndirectLighting = false;
			C->bAffectDistanceFieldLighting = false;
			C->NumCustomDataFloats = 1;
			A->SetRootComponent(C);
			C->RegisterComponent();
			constexpr int32 Drops = 4000;
			TArray<FTransform> T;
			T.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector(40.f)), Drops);
			C->AddInstances(T, false);
			for (int32 i = 0; i < Drops; ++i)
			{
				C->SetCustomDataValue(i, 0, float(i), i == Drops - 1);
			}
			if (USoundBase* S = LoadObject<USoundBase>(nullptr, TEXT("/Game/Lab/Fx/S_Regen.S_Regen"), nullptr, LOAD_NoWarn | LOAD_Quiet))
			{
				RainSound = NewObject<UAudioComponent>(A);
				RainSound->SetSound(S);
				RainSound->bAllowSpatialization = false;
				RainSound->SetVolumeMultiplier(0.f);
				RainSound->RegisterComponent();
				RainSound->Play();
			}
			Drizzle = A;
		}
		UE_LOG(LogTemp, Warning, TEXT("[heist] rain: collection %s, drops %s, sound %s"), Weer ? TEXT("found") : TEXT("missing"), Drizzle.IsValid() ? TEXT("made") : TEXT("missing"), RainSound ? TEXT("found") : TEXT("missing"));
	}
	if (Weer)
	{
		const float ForcedWet = CVarWet.GetValueOnGameThread();
		UKismetMaterialLibrary::SetScalarParameterValue(this, Weer, TEXT("Nat"), ForcedWet >= 0.f ? ForcedWet : Wet);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Weer, TEXT("Regen"), Rain);
		UKismetMaterialLibrary::SetScalarParameterValue(this, Weer, TEXT("Dag"), FMath::SmoothStep(-8.f, 12.f, 60.f * FMath::Sin(PI * (Hour - 7.f) / 12.f)));      // 1 - Dark in Tick
	}
	// wet streets need reflections: with the menu's Reflections at Low there are none at all, so the cheap ones of what is on
	// the screen come on while it is wet. Medium has them always (28-12: this switched them off when dry, the canal went dull);
	// from High on Lumen does it
	static IConsoleVariable* Menu = IConsoleManager::Get().FindConsoleVariable(TEXT("sg.ReflectionQuality"));
	static IConsoleVariable* Ssr = IConsoleManager::Get().FindConsoleVariable(TEXT("r.SSR.Quality"));
	if (Menu && Ssr && Menu->GetInt() <= 1)
	{
		const int32 Want = Menu->GetInt() == 1 ? 2 : Wet > 0.05f || CVarWet.GetValueOnGameThread() > 0.f ? CVarWetSsr.GetValueOnGameThread() : 0;
		if (Ssr->GetInt() != Want)
		{
			Ssr->Set(Want, ECVF_SetByScalability);
		}
	}
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (Drizzle.IsValid() && Cam)
	{
		// shortcut: under a roof no drop is drawn at all, also not outside the window; a height map of the roofs when that shows
		const FVector Eye = Cam->GetCameraLocation();
		FHitResult Roof;
		const FCollisionQueryParams Not(NAME_None, false, UGameplayStatics::GetPlayerPawn(this, 0));
		bool bRoof = Rain > 0.f;
		for (const FVector2D D : {FVector2D(150.f, 0.f), FVector2D(-150.f, 0.f), FVector2D(0.f, 150.f), FVector2D(0.f, -150.f)})      // all four: a branch or a lamp post is no roof
		{
			bRoof = bRoof && GetWorld()->LineTraceSingleByChannel(Roof, Eye, Eye + FVector(D, 3000.f), ECC_Visibility, Not);
		}
		Drizzle->SetActorLocation(Eye);
		Drizzle->SetActorHiddenInGame(Rain <= 0.f || bRoof);
		if (RainSound)
		{
			RainSound->SetVolumeMultiplier(FMath::FInterpTo(RainSound->VolumeMultiplier, Rain * (bRoof ? 0.25f : 1.f), DeltaSeconds, 3.f));
		}
	}
}

static TAutoConsoleVariable<int32> CVarParkedBlobs(TEXT("lab.ParkedBlobs"), 24, TEXT("How many parked cars near the player get a soft dark patch under them at night"));

void ALabHeistState::LayBlobs()
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const int32 Max = bNightLights && PC && PC->PlayerCameraManager ? CVarParkedBlobs.GetValueOnGameThread() : 0;
	const FVector Eye = Max > 0 ? PC->PlayerCameraManager->GetCameraLocation() : FVector::ZeroVector;
	TArray<AStaticMeshActor*> Near;
	for (const TWeakObjectPtr<AStaticMeshActor>& P : Parked)
	{
		// hidden: someone drives it, and then its ALabCar has a patch of its own
		if (Max > 0 && P.IsValid() && !P->IsHidden() && FVector::DistSquared(P->GetActorLocation(), Eye) < FMath::Square(6000.f))
		{
			Near.Add(P.Get());
		}
	}
	Algo::SortBy(Near, [&](const AStaticMeshActor* A) { return FVector::DistSquared(A->GetActorLocation(), Eye); });
	Near.SetNum(FMath::Min(Near.Num(), Max));
	for (int32 i = 0; i < Blobs.Num(); ++i)
	{
		// what lies right stays: only the rest moves
		if (!BlobOn[i].IsValid() || Near.RemoveSingle(BlobOn[i].Get()) == 0)
		{
			BlobOn[i] = nullptr;
			Blobs[i]->SetVisibility(false);
		}
	}
	UMaterialInterface* Dark = Near.Num() ? LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Lab/Fx/M_AutoVlek.M_AutoVlek")) : nullptr;
	for (int32 i = 0; Dark && i < Near.Num(); ++i)
	{
		int32 Free = BlobOn.IndexOfByPredicate([](const TWeakObjectPtr<AStaticMeshActor>& B) { return !B.IsValid(); });
		if (Free == INDEX_NONE)
		{
			UDecalComponent* D = NewObject<UDecalComponent>(this);
			D->SetDecalMaterial(Dark);
			D->SetUsingAbsoluteLocation(true);
			D->SetUsingAbsoluteRotation(true);
			D->RegisterComponent();
			Free = Blobs.Add(D);
			BlobOn.AddDefaulted();
		}
		const UStaticMeshComponent* C = Near[i]->GetStaticMeshComponent();
		const FBox Box = C->GetStaticMesh()->GetBoundingBox();
		Blobs[Free]->SetWorldTransform(ALabCar::FitBlob(Blobs[Free], Box, Box.Min.Z) * C->GetComponentTransform());
		Blobs[Free]->SetVisibility(true);
		BlobOn[Free] = Near[i];
	}
}

void ALabHeistState::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	RainTick(DeltaSeconds);
#if !UE_BUILD_SHIPPING
	// tests: -LabCmdFile=<file>: run the console commands written there, one per line, then delete it (no window focus needed)
	static FString CmdFile;
	static const bool bCmdFile = FParse::Value(FCommandLine::Get(), TEXT("LabCmdFile="), CmdFile);
	TArray<FString> Cmds;
	if (bCmdFile && IFileManager::Get().FileExists(*CmdFile) && FFileHelper::LoadFileToStringArray(Cmds, *CmdFile) && IFileManager::Get().Delete(*CmdFile))
	{
		if (APlayerController* PC = GetWorld()->GetFirstPlayerController())
		{
			for (const FString& Cmd : Cmds)
			{
				PC->ConsoleCommand(Cmd);
				UE_LOG(LogTemp, Warning, TEXT("[lab] cmd %s"), *Cmd);
			}
		}
	}
#endif
	// 25-12 play test: no drivable car stood anywhere (traffic cars are not ALabCar), so the plan board's "drive a car to the
	// base" could not be done. The crew's own car: parked on the quay in front of the base, once its ground has streamed in.
	if (!bCrewCar && HasAuthority() && ALabHUD::WorldReady(GetWorld()))
	{
		bCrewCar = true;
		const FRotator Along(0.f, 11.f, 0.f);       // as the road along the quay runs
		// all four wheels on the road, none on the kerb
		const auto bLevel = [&](const FVector& P)
		{
			for (const FVector2D W : {FVector2D(150.f, 90.f), FVector2D(150.f, -90.f), FVector2D(-150.f, 90.f), FVector2D(-150.f, -90.f)})
			{
				FHitResult H;
				const FVector Q = P + Along.RotateVector(FVector(W, 0.f));
				if (!GetWorld()->LineTraceSingleByChannel(H, Q + FVector(0.f, 0.f, 100.f), Q - FVector(0.f, 0.f, 100.f), ECC_Visibility) || FMath::Abs(H.ImpactPoint.Z - P.Z) > 4.f)
				{
					return false;
				}
			}
			return true;
		};
		// the nearest place along the quay without a tree or a post in it (26-12: it stood on a trunk and could not move)
		for (int32 i = 0; i < 90; ++i)
		{
			const FVector At = FVector(-63476.f, -7200.f, 0.f) + Along.Vector() * (((i / 3 + 1) / 2) * (i / 3 % 2 ? 150.f : -150.f)) + Along.RotateVector(FVector(0.f, i % 3 == 0 ? 0.f : i % 3 == 1 ? -100.f : 100.f, 0.f));
			FHitResult Hit;
			if (!GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0.f, 0.f, 300.f), At - FVector(0.f, 0.f, 300.f), ECC_Visibility)
				|| !bLevel(Hit.ImpactPoint)
				|| GetWorld()->OverlapBlockingTestByChannel(Hit.ImpactPoint + Along.Vector() * 365.f + FVector(0.f, 0.f, 90.f), Along.Quaternion(), ECC_Pawn, FCollisionShape::MakeBox(FVector(635.f, 115.f, 60.f))))
			{
				continue;
			}
			const ALabCar* Car = ALabCar::SpawnModel(GetWorld(), TEXT("gezinsauto"), FTransform(Along, Hit.ImpactPoint + FVector(0.f, 0.f, 80.f)));
			UE_LOG(LogTemp, Warning, TEXT("[heist] crew car %s at %s (place %d)"), *GetNameSafe(Car), *Hit.ImpactPoint.ToString(), i);
			break;
		}
	}
	// the handbook on the fence's table (Rafi 25-12), on every machine by itself: nothing about it changes
	if (!Handbook.IsValid() && GetWorld()->GetTimeSeconds() >= NextBookScan)
	{
		NextBookScan = GetWorld()->GetTimeSeconds() + 1.f;
		TArray<AActor*> Tables;
		UGameplayStatics::GetAllActorsWithTag(this, TEXT("lab_heler"), Tables);
		UStaticMesh* M = Tables.Num() ? LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Stad/Props/binder_notebook/binder_notebook/StaticMeshes/binder_notebook.binder_notebook")) : nullptr;
		if (M)
		{
			FVector O, E;
			Tables[0]->GetActorBounds(false, O, E);
			const bool bLongX = E.X > E.Y;
			const float Along = FMath::Max(E.X, E.Y) - 12.f, Across = 0.f;      // binder and notebook: 58 x 20 cm, across the table's end
			AStaticMeshActor* A = GetWorld()->SpawnActor<AStaticMeshActor>(O + FVector(bLongX ? Along : Across, bLongX ? Across : Along, E.Z), FRotator(0.f, bLongX ? 90.f : 0.f, 0.f));
			A->SetMobility(EComponentMobility::Movable);
			A->GetStaticMeshComponent()->SetStaticMesh(M);
			A->GetStaticMeshComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			A->SetActorScale3D(FVector(0.025f));      // the props are exported 1 m tall; this one is 2.5 cm
			Handbook = A;
			UE_LOG(LogTemp, Warning, TEXT("[heist] handbook at %s on a table of %s"), *A->GetActorLocation().ToString(), *(E * 2.f).ToString());
		}
	}
	// the note with the door code lies in one of its places (Museum_briefje_0..3), another one each game: every machine hides
	// the others. Once a second until they are there (the cell that is always loaded can come after this actor).
	if (!bNotePlaced && NoteSpot >= 0 && GetWorld()->GetTimeSeconds() >= NextNoteScan)
	{
		NextNoteScan = GetWorld()->GetTimeSeconds() + 1.f;
		TArray<AActor*> Places;
		UGameplayStatics::GetAllActorsWithTag(this, TEXT("lab_note"), Places);
		for (AActor* A : Places)
		{
			const bool bHere = A->Tags.Contains(FName(*FString::Printf(TEXT("lab_note_%d"), NoteSpot % Places.Num())));
			A->SetActorHiddenInGame(!bHere);
			A->SetActorEnableCollision(bHere);
			if (bHere)
			{
				bNotePlaced = true;
				UE_LOG(LogTemp, Warning, TEXT("[heist] the note lies at place %d of %d: %s"), NoteSpot % Places.Num(), Places.Num(), *A->GetActorLocation().ToString());
			}
		}
	}
	// the officers load in the background from the alarm on, on every machine: loaded at their arrival the game stood
	// still for 2.5 s (15-12)
	if (bAlarm && !PoliceAssets)
	{
		TArray<FSoftObjectPath> Paths;
		for (const TCHAR* N : PoliceNames)
		{
			Paths.Add(FSoftObjectPath(FString::Printf(TEXT("/Game/MetaHumans/%s_Politie/BP_%s_Politie.BP_%s_Politie_C"), N, N, N)));
			for (const TCHAR* Part : {TEXT("SM_%s_Pet"), TEXT("SM_%s_Haar"), TEXT("SM_%s_SchouderL"), TEXT("SM_%s_SchouderR"),
				TEXT("SKM_%s_Koppel"), TEXT("SKM_%s_Mic"), TEXT("MI_Overhemd_%s"), TEXT("MI_Broek_%s")})
			{
				const FString A = FString(Part).Replace(TEXT("%s"), N);
				Paths.Add(FSoftObjectPath(FString::Printf(TEXT("/Game/Outfits/Politie/%s.%s"), *A, *A)));
			}
		}
		for (const TCHAR* Part : {TEXT("body"), TEXT("glass"), TEXT("wheel_l"), TEXT("wheel_r"), TEXT("rear_l"), TEXT("rear_r")})      // their car (SpawnPolice)
		{
			Paths.Add(FSoftObjectPath(FString::Printf(TEXT("/Game/Life/CarsLean/politie/SM_politie_%s.SM_politie_%s"), Part, Part)));
		}
		Paths.Add(FSoftObjectPath(TEXT("/Game/Lab/Fx/S_Siren.S_Siren")));
		const double T0 = FPlatformTime::Seconds();
		PoliceAssets = UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths, FStreamableDelegate::CreateLambda([T0]
		{
			UE_LOG(LogTemp, Warning, TEXT("[heist] police loaded in %.1f s"), FPlatformTime::Seconds() - T0);
		}));
	}
	// the sun follows the clock on every machine (13-12 test: bright daylight at 23:40). Highest (60 deg) at 13:00,
	// under the horizon from about 19:00 to 7:00. Night as tools/unreal/nacht_setup.py (Rafi 13-12: "totale darkness"
	// at night, the level exposes like a sunny street): moonlight, a dim sky, the exposure opened to a night street and
	// the saved street/shop lights (tag Nachtlicht) on. The rooms' own exposure volumes (priority 1+) still win inside.
	if (!bSunLooked)
	{
		bSunLooked = true;
		TActorIterator<ADirectionalLight> L(GetWorld());
		Sun = L ? *L : nullptr;
		TActorIterator<ASkyLight> K(GetWorld());
		Sky = K ? *K : nullptr;
		if (Sun.IsValid())
		{
			Sun->GetLightComponent()->SetMobility(EComponentMobility::Movable);
			SunLux = Sun->GetLightComponent()->Intensity;
			SunColor = Sun->GetLightComponent()->GetLightColor();
		}
		TActorIterator<ASkyAtmosphere> A(GetWorld());
		Air = A ? A->GetComponent() : nullptr;
		SkyIntensity = Sky.IsValid() ? Sky->GetLightComponent()->Intensity : 1.f;
		Tijd = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Lab/Materials/MPC_Tijd.MPC_Tijd"));
		FActorSpawnParameters P;
		P.ObjectFlags |= RF_Transient;
		Night = GetWorld()->SpawnActor<APostProcessVolume>(P);
		if (Night.IsValid())
		{
			Night->bUnbound = true;
			Night->Priority = 0.9f;        // over the level's own unbound volume (0), under the rooms (1+)
			FPostProcessSettings& S = Night->Settings;
			S.AutoExposureMethod = AEM_Histogram;
			S.AutoExposureApplyPhysicalCameraExposure = false;
			S.AutoExposureBias = 0.f;
			S.bOverride_BloomIntensity = S.bOverride_LocalExposureShadowContrastScale = S.bOverride_LocalExposureHighlightContrastScale = true;
			// strengths for the camera effects in the settings menu: without them its switches did nothing
			S.bOverride_MotionBlurAmount = S.bOverride_LensFlareIntensity = S.bOverride_FilmGrainIntensity = S.bOverride_SceneFringeIntensity = true;
			S.MotionBlurAmount = 0.5f;
			S.LensFlareIntensity = 0.1f;
			S.FilmGrainIntensity = 0.12f;
			S.SceneFringeIntensity = 0.2f;
		}
		UE_LOG(LogTemp, Warning, TEXT("[heist] sun follows the clock: %s, sky %s, air %s, MPC_Tijd %s"), Sun.IsValid() ? *Sun->GetName() : TEXT("no directional light"),
			Sky.IsValid() ? *Sky->GetName() : TEXT("none"), Air.IsValid() ? TEXT("found") : TEXT("missing"), Tijd ? TEXT("found") : TEXT("missing"));
	}
	const float Elev = 60.f * FMath::Sin(PI * (Hour - 7.f) / 12.f);
	// Rafi 14-12: round sunset a white picture, then quickly black. Twilight from a low sun (12 deg, ~18:15) to 8 deg under (~19:30) (was 2 to -4 deg), and the
	// lights dimmed in log space like the exposure (a linear dim halfway left half the sun under an exposure opened
	// ~6 EV: white): now the picture goes from the day look to the night look without overshooting
	const float Dark = 1.f - FMath::SmoothStep(-8.f, 12.f, Elev);            // 0 day .. 1 night (from a low sun on: its light fades already)
	auto LogLerp = [Dark](float Day, float NightValue) { return Day > 0.f ? Day * FMath::Pow(NightValue / Day, Dark) : NightValue; };
	if (Sun.IsValid())
	{
		ULightComponent* C = Sun->GetLightComponent();
		// under the horizon the same light is the moon. It turns while both are out: 28-12 it rose from where the sun had
		// set, a second, brown sunset after a black moment at 19:04. The afterglow (SkyTick) fills the sky meanwhile
		const bool bMoon = Elev < MoonFrom;
		const float Out = bMoon ? 1.f - FMath::SmoothStep(-10.f, MoonFrom, Elev) : FMath::SmoothStep(MoonFrom, -1.f, Elev);
		Sun->SetActorRotation(bMoon ? MoonLight : FRotator(-Elev, 15.f * Hour - 105.f, 0.f));
		C->SetIntensity(LogLerp(SunLux, 0.08f) * FMath::Max(Out, 0.001f) * FMath::Lerp(1.f, 0.25f, Rain));
		C->SetLightColor(bMoon ? FLinearColor(0.6f, 0.7f, 1.f) : SunColor);
	}
	if (Tijd)
	{
		// the fake rooms (M_Interior) and lamp glass blend day/night here: left at day they glow x600 in the night exposure
		UKismetMaterialLibrary::SetScalarParameterValue(this, Tijd, TEXT("Nacht"), Dark);
	}
	if (Sky.IsValid())
	{
		const float Dusk = FMath::SmoothStep(-16.f, -5.f, Elev) * (1.f - FMath::SmoothStep(-2.f, 3.f, Elev));      // 28-12: the polder was black at 6:45
		Sky->GetLightComponent()->SetIntensity(LogLerp(SkyIntensity, 0.05f) * FMath::Lerp(1.f, CVarDuskFill.GetValueOnGameThread(), Dusk));
	}
	if (Air.IsValid())
	{
		// from sunset on, or the sky first goes black under the night exposure and only then blue
		const float Moonlit = 1.f - FMath::SmoothStep(-2.f, 3.f, Elev);
		Air->SetSkyLuminanceFactor(FMath::Lerp(FLinearColor::White, (Elev < MoonFrom ? FLinearColor(0.87f, 1.23f, 0.92f) : FLinearColor::White) * CVarNightSky.GetValueOnGameThread(), Moonlit));
	}
	SkyTick(Elev, Dark);
	if (Night.IsValid())
	{
		// twilight: the camera adapts (between the night street, EV 2, and a closing upper limit) so the fading light never
		// leaves a black picture (14-12: a fixed exposure halfway went black before the street lights came on); full
		// night fixed at EV 2 (auto exposure would brighten the street until the lit windows clip)
		// K: from the day's own limits to these in a quarter of an hour; at once the street doubled in brightness at 18:14 (28-12)
		const float K = FMath::Min(1.f, Dark / 0.11f), DayMax = 5792.6f;      // the Wereld's own
		// a low sun leaves the street in shadow: at 18:10 it was nearly black with the noon limit, so that opens to 512 by then
		const float DayMin = 512.f * FMath::Pow(FMath::Max(1.f, CVarDayMin.GetValueOnGameThread()) / 512.f, FMath::SmoothStep(12.f, 35.f, Elev));
		Night->Settings.AutoExposureMinBrightness = DayMin * FMath::Pow(0.5f / DayMin, K);
		Night->Settings.AutoExposureMaxBrightness = DayMax * FMath::Pow(0.125f * FMath::Pow(2.f, FMath::Lerp(13.3f, 2.f, Dark)) / DayMax, K);
		// the level's day exposure sits ~2.8 EV under what the histogram aims for (14-12: a white flash as twilight began);
		// back to none at night
		Night->Settings.AutoExposureBias = FMath::Lerp(FMath::Lerp(CVarDayExposure.GetValueOnGameThread(), -2.8f, K), 0.f, Dark);    // 0 at night: the night look as tuned
		FPostProcessSettings& S = Night->Settings;
		S.bOverride_AutoExposureMethod = S.bOverride_AutoExposureApplyPhysicalCameraExposure =
			S.bOverride_AutoExposureMaxBrightness = S.bOverride_AutoExposureBias = S.bOverride_AutoExposureMinBrightness = true;
		S.BloomIntensity = FMath::Lerp(0.675f, CVarNightBloom.GetValueOnGameThread(), Dark);
		S.LocalExposureShadowContrastScale = FMath::Lerp(CVarDayShadows.GetValueOnGameThread(), 1.f, Dark);
		S.LocalExposureHighlightContrastScale = FMath::Lerp(CVarDayHighlights.GetValueOnGameThread(), 1.f, Dark);
	}
	if (GetWorld()->GetTimeSeconds() > NextBlobs)
	{
		NextBlobs = GetWorld()->GetTimeSeconds() + 1.f;
		LayBlobs();
	}
	const bool bNight = Dark > 0.25f;                                          // ~18:40, was 18:52: the street lay black until then
	if (bNight != bNightLights || GetWorld()->GetTimeSeconds() > NextLightScan)
	{
		bNightLights = bNight;
		NextLightScan = GetWorld()->GetTimeSeconds() + 10.f;    // World Partition streams lights in later
		Parked.Reset();
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		{
			AStaticMeshActor* Still = Cast<AStaticMeshActor>(*It);
			const UStaticMesh* M = Still ? Still->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
			if (M && M->GetName().EndsWith(TEXT("_full")) && M->GetPathName().StartsWith(TEXT("/Game/Life/CarsLean/")))
			{
				Parked.Add(Still);
			}
			if (ALabCar* Car = Cast<ALabCar>(*It))
			{
				Car->ShowLights();      // its lamps are softer at night
			}
			if (It->ActorHasTag(TEXT("Nachtlicht")))
			{
				TInlineComponentArray<ULightComponent*> Lights(*It);
				for (ULightComponent* LC : Lights)
				{
					LC->SetVisibility(bNight);
					LC->SetVolumetricScatteringIntensity(1.f);      // saved at 0 from before there was haze to light up
				}
			}
			else if (It->ActorHasTag(TEXT("lab_own_parkeergarage")) || It->ActorHasTag(TEXT("lab_own_supermarkt")) || It->ActorHasTag(TEXT("lab_own_supermarkt_nb")))
			{
				// Rafi 27-12: tubes bright enough to see from a sunny street were a white blaze from a night street (EV 2). The
				// room's own exposure goes down with them, so inside it looks the same by night
				constexpr float Dim = 14.f;
				if (ULightComponent* LC = It->FindComponentByClass<ULightComponent>())
				{
					const float Full = DayLevels.FindOrAdd(*It, FVector2f(LC->Intensity, 0.f)).X;
					LC->SetIntensity(LogLerp(Full, Full / Dim));
				}
				else if (APostProcessVolume* V = Cast<APostProcessVolume>(*It))
				{
					const FVector2f Full = DayLevels.FindOrAdd(V, FVector2f(V->Settings.AutoExposureMinBrightness, V->Settings.AutoExposureMaxBrightness));
					V->Settings.AutoExposureMinBrightness = LogLerp(Full.X, Full.X / Dim);
					V->Settings.AutoExposureMaxBrightness = LogLerp(Full.Y, Full.Y / Dim);
				}
			}
		}
		DarkRooms(bNight && CVarDarkRooms.GetValueOnGameThread());
	}
	if (!HasAuthority())
	{
		return;
	}
	// the clock and the opening hours (Rafi 13-12: by day the public doors open, after closing all locked)
	// not behind the start cover (25-12: the ~4 min load ate 4 game hours: a game begun at 09:30 opened at 14:17)
	const float WasHour = Hour;
	Hour = FMath::Fmod(Hour + (ALabHUD::WorldReady(GetWorld()) ? DeltaSeconds * MinutesPerSecond / 60.f : 0.f), 24.f);
	// 25-12 play test: at 17:00 the doors locked on a visitor still inside, without a word: half an hour's warning (30 s real)
	if (WasHour < CloseAt - 0.5f && Hour >= CloseAt - 0.5f && Hour < CloseAt)
	{
		for (TActorIterator<APawn> It(GetWorld()); It; ++It)
		{
			if (ULabPlayerComponent* L = It->IsPlayerControlled() ? It->FindComponentByClass<ULabPlayerComponent>() : nullptr)
			{
				L->ClientNotice(FLabSettings::Both(TEXT("The museum closes in half an hour"), TEXT("Het museum sluit over een half uur")));
			}
		}
	}
	const bool bClosed = !(Hour >= OpenAt && Hour < CloseAt);
	if (bClosed != bMuseumClosed || !bHoursApplied)
	{
		bMuseumClosed = bClosed;
		bHoursApplied = true;
		int32 N = 0;
		for (TActorIterator<AMuseumDoor> D(GetWorld()); D; ++D)
		{
			if (D->bPublic)
			{
				D->SetOpenHours(!bClosed);
				++N;
			}
			if (AMuseumGate* G = Cast<AMuseumGate>(*D); G && !bClosed)
			{
				G->SetCut(false);        // in the morning the staff hang a new chain on it
			}
		}
		UE_LOG(LogTemp, Warning, TEXT("[heist] %02d:%02d museum %s (%d public doors)"), (int32)Hour, (int32)(FMath::Frac(Hour) * 60.f),
			bClosed ? TEXT("closed, doors locked") : TEXT("open"), N);
	}
	// every player's HUD meter: the most any guard is sure about him
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		ULabPlayerComponent* L = It->IsPlayerControlled() ? It->FindComponentByClass<ULabPlayerComponent>() : nullptr;
		if (!L)
		{
			continue;
		}
		float S = 0.f;
		bool bCamera = false;
		for (TActorIterator<ALabGuardController> G(GetWorld()); G; ++G)
		{
			S = FMath::Max(S, G->SuspicionOf(*It));
		}
		for (TActorIterator<ALabSecurityCamera> Cam(GetWorld()); Cam; ++Cam)
		{
			if (Cam->SuspicionOf(*It) > S)
			{
				S = Cam->SuspicionOf(*It);
				bCamera = true;
			}
		}
		L->SetSeen(S, bCamera);
	}
	PoliceTick();
	GetawayTick();
	SleepTick();
}

void ALabHeistState::SleepTick()
{
	// Rafi 25-12: sleep through the evening with an alarm clock. Everyone on his feet has to be in bed (it is one clock for all);
	// then the picture goes black, the clock jumps to the earliest alarm set, and they wake up rested
	TArray<ULabPlayerComponent*> In, Up;
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		ULabPlayerComponent* L = It->IsPlayerControlled() ? It->FindComponentByClass<ULabPlayerComponent>() : nullptr;
		const ULabCombatComponent* K = It->FindComponentByClass<ULabCombatComponent>();
		if (!L || (K && K->IsDown()))
		{
			continue;
		}
		if (L->WakeAt >= 0.f && (IsAlarm() || (NightAt < 0.f && FVector::Dist(L->SleptAt, It->GetActorLocation()) > 80.f)))
		{
			L->WakeUp(false);
			if (NightAt >= 0.f)
			{
				L->ClientSleep(false, false);
			}
		}
		(L->WakeAt >= 0.f ? In : Up).Add(L);
	}
	const float Now = GetWorld()->GetTimeSeconds();
	if (!In.Num())
	{
		NightAt = -1.f;
		return;
	}
	if (NightAt < 0.f && !Up.Num())
	{
		float Best = 25.f;
		for (ULabPlayerComponent* L : In)
		{
			const float Hours = FMath::Fmod(L->WakeAt - Hour + 24.f, 24.f);
			if (Hours < Best)
			{
				Best = Hours;
				NightTo = L->WakeAt;
			}
			L->ClientSleep(true, false);
		}
		NightAt = Now + 2.f;
	}
	else if (NightAt >= 0.f && Now > NightAt)
	{
		UE_LOG(LogTemp, Warning, TEXT("[heist] slept from %.2f to %.2f"), Hour, NightTo);
		Hour = NightTo;
		NightAt = -1.f;
		for (ULabPlayerComponent* L : In)
		{
			L->WakeUp(true);
			L->ClientSleep(false, true);
		}
	}
	else if (NightAt < 0.f && Now > NextBedNotice)
	{
		NextBedNotice = Now + 15.f;
		for (ULabPlayerComponent* L : In)
		{
			L->ClientNotice(FLabSettings::Both(TEXT("Waiting until everyone is in bed"), TEXT("Wachten tot iedereen in bed ligt")));
		}
		for (ULabPlayerComponent* L : Up)
		{
			L->ClientNotice(FLabSettings::Both(TEXT("Your crew wants to sleep: go to a bed in the base"), TEXT("Je maten willen slapen: ga naar een bed in de basis")));
		}
	}
}

FVector ALabHeistState::MuseumCentre()
{
	// the middle of the guards' rounds (the museum has no actor of its own); found once
	if (Museum.IsZero())
	{
		FVector Sum = FVector::ZeroVector;
		int32 N = 0;
		for (TActorIterator<ALabGuardPost> G(GetWorld()); G; ++G)
		{
			Sum += G->GetActorLocation();
			++N;
		}
		Museum = N > 0 ? Sum / N : FVector::ZeroVector;
	}
	return Museum;
}

void ALabHeistState::SpawnPolice(const FVector& Door, const FVector& Out, const TArray<FVector>& Search, bool bStreet)
{
	// a police car drives up the street to the door, stops, and its crew gets out. The street runs square to the
	// door: walk along it both ways in 5 m steps (ground within 80 cm, no wall) and come from the longer side, up to 100 m
	++PoliceCars;
	const FVector Side = FVector::CrossProduct(Out, FVector::UpVector);
	// room for the whole car, not a thin line (15-12: one tipped off the quay, one hit a post): level ground under both
	// sides at To, and a box as wide as the car plus Margin free all the way from From (moving things do not count)
	const bool bLog = FParse::Param(FCommandLine::Get(), TEXT("LabCarLog"));
	auto Fits = [this, &Out, &Side, bLog](const FVector& From, FVector& To, float Margin)
	{
		const FVector Mid = (From + To) * 0.5f;
		FHitResult Hit;
		float Z = From.Z;
		for (const FVector& P : {Mid, To})
		{
			float Centre = 0.f;
			for (const float W : {0.f, 100.f + Margin, -100.f - Margin})
			{
				const FVector Q = P + Out * W;
				if (!GetWorld()->LineTraceSingleByChannel(Hit, FVector(Q.X, Q.Y, Z + 150.f), FVector(Q.X, Q.Y, Z - 300.f), ECC_Visibility)
					|| Hit.ImpactPoint.Z < -90.f      // the canal: its water plane (-107 cm, LabSwimComponent) is solid for a trace
					|| FMath::Abs(Hit.ImpactPoint.Z - (W == 0.f ? Z : Centre)) > 35.f)
				{
					if (bLog)
					{
						UE_LOG(LogTemp, Warning, TEXT("[car] no lane at %s margin %.0f side %.0f: ground %.0f (%s), was %.0f"), *P.ToString(), Margin, W, Hit.ImpactPoint.Z,
							Hit.GetActor() ? *Hit.GetActor()->GetName() : TEXT("none"), W == 0.f ? Z : Centre);
					}
					return false;
				}
				Centre = W == 0.f ? Hit.ImpactPoint.Z : Centre;
			}
			Z = Centre;
		}
		To.Z = Z;
		const FVector Up(0.f, 0.f, 95.f);
		const FVector Dir = (To - From).GetSafeNormal2D();
		const bool bHit = GetWorld()->SweepSingleByChannel(Hit, From + Up, To + Up + FVector(0.f, 0.f, 1.f), (Dir.IsNearlyZero() ? Side : Dir).ToOrientationQuat(),
			ECC_Vehicle, FCollisionShape::MakeBox(FVector(100.f, 100.f + Margin, 60.f)));
		const bool bFree = !bHit || (Hit.GetComponent() && Hit.GetComponent()->Mobility == EComponentMobility::Movable);
		if (!bFree && bLog)
		{
			UE_LOG(LogTemp, Warning, TEXT("[car] no lane at %s margin %.0f: %s %s in the way"), *To.ToString(), Margin, Hit.GetActor() ? *Hit.GetActor()->GetName() : TEXT("-"),
				Hit.GetComponent() ? *Hit.GetComponent()->GetName() : TEXT("-"));
		}
		return bFree;
	};
	// the stop: the spot 5 to 12 m out from the door with the most room (not the steps, not the canal behind the quay)
	FVector Stop = FVector::ZeroVector;
	bool bRoad = false;
	for (const float Margin : {80.f, 40.f, 15.f})
	{
		for (float D = 1200.f; D >= 500.f && !bRoad; D -= 50.f)
		{
			FHitResult G;
			const FVector Front = Door + Out * D;
			if (GetWorld()->LineTraceSingleByChannel(G, Front + FVector(0.f, 0.f, 150.f), Front - FVector(0.f, 0.f, 500.f), ECC_Visibility))
			{
				Stop = G.ImpactPoint;
				bRoad = Fits(G.ImpactPoint, Stop, Margin);
			}
		}
	}
	if (!bRoad)
	{
		SpawnOfficers(Door, Out, Search, bStreet);
		return;
	}
	TArray<FVector> Best;
	for (const float Sign : {1.f, -1.f})
	{
		TArray<FVector> Points = {Stop};
		for (bool bOn = true; bOn && Points.Num() <= 20;)
		{
			bOn = false;
			for (const float Margin : {80.f, 40.f, 15.f})
			{
				for (const float Shift : {0.f, -50.f, 50.f, -100.f, 100.f})
				{
					FVector To = Points.Last() + Side * Sign * 500.f + Out * Shift;
					if (!bOn && Fits(Points.Last(), To, Margin))
					{
						Points.Add(To);
						bOn = true;
					}
				}
			}
		}
		if (Points.Num() > Best.Num())
		{
			Best = MoveTemp(Points);
		}
	}
	// a later car stops behind the ones that are there
	while (Best.Num() > 0 && PoliceVehicles.ContainsByPredicate([&](const TWeakObjectPtr<ALabCar>& V) { return V.IsValid() && FVector::Dist2D(V->GetActorLocation(), Best[0]) < 800.f; }))
	{
		Best.RemoveAt(0);
	}
	Algo::Reverse(Best);
	const float Run = (Best.Num() - 1) * 500.f;
	ALabCar* Car = Run >= 3000.f ? ALabCar::SpawnModel(GetWorld(), TEXT("politie"),
		FTransform((Best[1] - Best[0]).GetSafeNormal2D().Rotation(), Best[0] + FVector(0.f, 0.f, 60.f))) : nullptr;
	if (!Car)
	{
		SpawnOfficers(Door, Out, Search, bStreet);     // no 30 m of street: they come on foot as before
		return;
	}
	Car->Tags.Add(TEXT("politie"));
	PoliceVehicles.Add(Car);
	TWeakObjectPtr<ALabHeistState> Self(this);
	const int32 Round = PoliceCars;
	Stop = Best.Last();
	Best.RemoveAt(0);
	Car->SetBlueLights(true);
	Car->DriveAlong(Best, [Self, Door, Out, Search, bStreet, Round]()
	{
		// the alarm may be over by then (caught or escaped)
		if (Self.IsValid() && Self->PoliceHereAt >= 0.f && Self->PoliceCars >= Round)
		{
			Self->SpawnOfficers(Door, Out, Search, bStreet);
		}
	});
	UE_LOG(LogTemp, Warning, TEXT("[heist] police car %s drives %.0f m to %s"), *Car->GetName(), Run / 100.f, *Stop.ToString());
}

void ALabHeistState::SpawnOfficers(const FVector& Door, const FVector& Out, const TArray<FVector>& Search, bool bStreet)
{
	// one car's crew: two officers up to 10 m out from the door, side by side, facing it, by their car
	ALabGameMode* GM = GetWorld()->GetAuthGameMode<ALabGameMode>();
	if (!GM)
	{
		return;
	}
	const FVector Side = FVector::CrossProduct(Out, FVector::UpVector);
	TArray<FVector> Way;          // the street crew stays where it got out
	const int32 First = Police.Num();
	for (int32 i = 0; i < 2; ++i)
	{
		// walk out over the ground a metre at a time: down the steps, but not over the quay (15-12: they stood in the
		// canal) nor through a wall; the last good spot, a metre back from the edge
		const FVector From = Door + Side * (i == 0 ? -75.f : 75.f);
		FVector At = From, Ground = From;
		bool bGround = false;
		for (float D = 200.f; D <= 1000.f; D += 100.f)
		{
			const FVector To = From + Out * D;
			FHitResult Hit, Wall;
			if (!GetWorld()->LineTraceSingleByChannel(Hit, FVector(To.X, To.Y, Ground.Z + 150.f), FVector(To.X, To.Y, Ground.Z - 800.f), ECC_Visibility)
				|| (bGround && (FMath::Abs(Hit.ImpactPoint.Z - Ground.Z) > 80.f
					|| GetWorld()->LineTraceSingleByChannel(Wall, Ground + FVector(0.f, 0.f, 100.f), Hit.ImpactPoint + FVector(0.f, 0.f, 100.f), ECC_Visibility))))
			{
				break;
			}
			At = (bGround ? Ground : Hit.ImpactPoint) + FVector(0.f, 0.f, 92.f);      // capsule centre over the pavement
			Ground = Hit.ImpactPoint;
			bGround = true;
		}
		if (i == 0 && !bStreet)
		{
			Way = ALabEnemyController::FindWay(GetWorld(), At, Search.Last());      // one way for both, through the doors that just opened
		}
		const FString Body = FString(PoliceNames[(First + i) % UE_ARRAY_COUNT(PoliceNames)]) + TEXT("_Politie");
		APawn* P = GM->SpawnArmedAI(FTransform((-Out).Rotation(), At), Body, [&](ALabEnemyController* C)
		{
			C->Weapon = 1;                // the 9 mm service pistol
			C->ReactTime = 2.5f;          // plan 15-12: they shout first, then shoot
			C->Shout = FLabSettings::Both(TEXT("POLICE! Stay where you are!"), TEXT("POLITIE! Staan blijven!"));
			C->SearchAlong(Way);
		});
		if (P)
		{
			P->Tags.Add(TEXT("politie"));
			Police.Add(P);
			UE_LOG(LogTemp, Warning, TEXT("[heist] police officer %s (%s, %s) at %s"), *P->GetName(), *Body, bStreet ? TEXT("street") : TEXT("search"), *At.ToString());
		}
	}
}

void ALabHeistState::PoliceTick()
{
	if (!bAlarm || PoliceIn() > 0.f)
	{
		return;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	const FVector C = Scene.IsZero() ? MuseumCentre() : Scene;
	TArray<APawn*> Players;
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		if (It->IsPlayerControlled())
		{
			Players.Add(*It);
		}
	}
	auto Standing = [](const APawn* P) { const ULabCombatComponent* K = P->FindComponentByClass<ULabCombatComponent>(); return K && !K->IsDown(); };
	if (PoliceHereAt < 0.f)
	{
		// they are here: the public doors (main entrance, shop exit), furthest first from where the alarm went off
		PoliceHereAt = Now;
		NextCar = Now + 120.f;
		if (!Scene.IsZero())
		{
			SpawnPolice(Scene, SceneOut, {AlarmWhere}, false);
			UE_LOG(LogTemp, Warning, TEXT("[heist] POLICE at the shop: %d officers"), Police.Num());
			return;
		}
		TArray<AMuseumDoor*> Doors;
		for (TActorIterator<AMuseumDoor> D(GetWorld()); D; ++D)
		{
			if (D->bPublic)
			{
				Doors.Add(*D);
			}
			if (AMuseumGate* G = Cast<AMuseumGate>(*D))
			{
				G->SetCut(true);          // he takes the chain off the back gates
			}
			D->ForceOpen(true);           // the keyholder of the security firm opens up for them (staff doors too)
		}
		Doors.Sort([this](const AMuseumDoor& A, const AMuseumDoor& B) { return FVector::DistSquared(A.GetActorLocation(), AlarmWhere) < FVector::DistSquared(B.GetActorLocation(), AlarmWhere); });
		for (int32 i = 0; i < 2; ++i)
		{
			// the second car takes another entrance: a double door is two doors side by side
			AMuseumDoor* const* Other = i == 0 || Doors.Num() == 0 ? nullptr : Doors.FindByPredicate([&](const AMuseumDoor* D) { return FVector::Dist2D(D->GetActorLocation(), Doors[0]->GetActorLocation()) > 500.f; });
			const FVector Door = Other ? (*Other)->GetActorLocation() : Doors.Num() > 0 ? Doors[0]->GetActorLocation() : C;
			FVector Out = (Door - C).GetSafeNormal2D().IsNearlyZero() ? FVector::ForwardVector : (Door - C).GetSafeNormal2D();
			const AMuseumDoor* Leaf = Other ? *Other : Doors.Num() > 0 ? Doors[0] : nullptr;
			if (Leaf && Leaf->Leaf->GetStaticMesh())
			{
				// square to the door, not away from the middle of the museum (15-12: an officer began inside the facade)
				const FVector Size = Leaf->Leaf->GetStaticMesh()->GetBoundingBox().GetSize();
				const FVector N = (Size.X < Size.Y ? Leaf->GetActorForwardVector() : Leaf->GetActorRightVector()).GetSafeNormal2D();
				Out = FVector::DotProduct(N, Out) < 0.f ? -N : N;
			}
			SpawnPolice(Door, Out, {AlarmWhere}, i == 1);    // the nearest door: in and search; the other: the street
		}
		UE_LOG(LogTemp, Warning, TEXT("[heist] POLICE at the museum: %d officers, %d public doors"), Police.Num(), Doors.Num());
		return;
	}
	Police.RemoveAll([](const TWeakObjectPtr<APawn>& P) { return !P.IsValid(); });
	if (Players.Num() == 0)
	{
		return;
	}
	// caught: nobody standing any more (a teammate can still help you up before the last one goes down)
	if (!Players.ContainsByPredicate(Standing))
	{
		EndPolice(true);
		return;
	}
	// Rafi 25-12 (card): only players the police saw must get away; a mate who stayed home unseen does not hold them.
	// Nobody seen, or none of the seen still standing: everyone counts, as before.
	const auto Counts = [&](const APawn* P) { return Wanted.Contains(TObjectKey<APawn>(P)); };
	const bool bSome = Players.ContainsByPredicate([&](const APawn* P) { return Standing(P) && Counts(P); });
	const auto Counted = [&](const APawn* P) { return Standing(P) && (!bSome || Counts(P)); };
	float Nearest = 1e9f;
	APawn* Near = nullptr;
	for (APawn* P : Players)
	{
		const float D = FVector::Dist2D(P->GetActorLocation(), C);
		if (Counted(P) && D < Nearest)
		{
			Nearest = D;
			Near = P;
		}
	}
	float Seen = PoliceHereAt;
	for (const TWeakObjectPtr<APawn>& P : Police)
	{
		if (const ALabEnemyController* E = Cast<ALabEnemyController>(P->GetController()))
		{
			Seen = FMath::Max(Seen, E->LastSightTime());
			if (E->GetTarget() && E->GetTarget()->IsPlayerControlled())
			{
				MarkSeen(E->GetTarget());
			}
		}
	}
	// escaped: everyone standing over 300 m from the museum and no officer saw anyone for 2 min, or everyone over 500 m
	// away in a car (no chase yet: Rafi's card, later with car theft)
	const bool bAllInCars = !Players.ContainsByPredicate([&](const APawn* P) { return Counted(P) && !Cast<ALabCar>(P->GetAttachParentActor()); });
	if ((Nearest > 30000.f && Now - Seen > 120.f) || (Nearest > 50000.f && bAllInCars))
	{
		EndPolice(false);
		return;
	}
	// another car every 2 min while someone is still within 300 m, sent to where he is
	if (Nearest <= 30000.f && Now >= NextCar && PoliceCars < 4 && Near)
	{
		NextCar = Now + 120.f;
		// through the public door nearest to him, but not right in front of his nose
		FVector Door = C;
		float Best = 1e9f;
		for (TActorIterator<AMuseumDoor> D(GetWorld()); D && Scene.IsZero(); ++D)
		{
			const float Dist = FVector::Dist2D(D->GetActorLocation(), Near->GetActorLocation());
			const float Cost = Dist + (Dist < 1500.f ? 100000.f : 0.f);
			if (D->bPublic && Cost < Best)
			{
				Best = Cost;
				Door = D->GetActorLocation();
			}
		}
		const FVector Out = Scene.IsZero() ? (Door - C).GetSafeNormal2D() : SceneOut;
		SpawnPolice(Door, Out.IsNearlyZero() ? FVector::ForwardVector : Out, {Near->GetActorLocation()}, false);
		UE_LOG(LogTemp, Warning, TEXT("[heist] police reinforcement, car %d"), PoliceCars);
	}
}

bool ALabHeistState::CanDisguise() const
{
	for (const TWeakObjectPtr<APawn>& P : Police)
	{
		const ALabEnemyController* E = P.IsValid() ? Cast<ALabEnemyController>(P->GetController()) : nullptr;
		if (E && GetWorld()->GetTimeSeconds() - E->LastSightTime() < 10.f)
		{
			return false;
		}
	}
	return true;
}

bool ALabHeistState::Disguise(APawn* P)
{
	if (Wanted.Remove(TObjectKey<APawn>(P)) == 0)
	{
		return false;
	}
	if (Wanted.Num() == 0 && Police.Num() > 0)
	{
		EndPolice(false);             // nobody left whom they would recognise
	}
	return true;
}

void ALabHeistState::EndPolice(bool bCaught)
{
	const FString Msg = bCaught
		? FLabSettings::Both(TEXT("Caught by the police. The loot is gone. Enter: start again"), TEXT("Gepakt door de politie. De buit is weg. Enter: opnieuw beginnen"))
		: FLabSettings::Both(TEXT("You got away. The police have stopped searching"), TEXT("Je bent ontkomen. De politie zoekt niet meer"));
	if (bCaught)
	{
		for (TPair<TObjectKey<AActor>, int32>& B : BagValue)
		{
			B.Value = 0;              // shortcut: the bag stays, empty (the police took the loot back)
		}
		BagPieces.Reset();
		Crew.Reset();
	}
	for (const TWeakObjectPtr<APawn>& P : Police)
	{
		if (P.IsValid())
		{
			if (AController* Ctl = P->GetController())
			{
				Ctl->Destroy();
			}
			P->Destroy();
		}
	}
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		if (ULabPlayerComponent* L = It->IsPlayerControlled() ? It->FindComponentByClass<ULabPlayerComponent>() : nullptr)
		{
			L->ClientNotice(Msg);
		}
	}
	UE_LOG(LogTemp, Warning, TEXT("[heist] police done: %s (%d officers, %d cars)"), bCaught ? TEXT("CAUGHT") : TEXT("ESCAPED"), Police.Num(), PoliceCars);
	Police.Reset();
	for (const TWeakObjectPtr<ALabCar>& Car : PoliceVehicles)
	{
		if (Car.IsValid() && !Car->GetDriver())
		{
			Car->Destroy();           // gone with their crew; one a player drives away stays his (any car can be stolen)
		}
	}
	PoliceVehicles.Reset();
	PoliceCars = 0;
	PoliceHereAt = -1.f;
	bAlarm = false;                   // a new alarm can go off again (the HUD banner goes)
	Wanted.Reset();
	for (TActorIterator<ALabGuardController> It(GetWorld()); It; ++It)
	{
		It->CalmDown();               // Rafi 16-12: they stayed angry for ever and kept punching, by day too
	}
}

// ---- the getaway car

bool ALabHeistState::CanMark(const ALabCar* Car) const
{
	constexpr float GetawayReach = 5000.f;
	if (!Car || Car == GetawayCar || !Car->WasDriven() || Car->GetDriver() || Car->IsFlooded())
	{
		return false;
	}
	for (TActorIterator<ALabPlanBoard> It(GetWorld()); It; ++It)      // the base is where the plan board hangs
	{
		if (FVector::Dist2D(It->GetActorLocation(), Car->GetActorLocation()) < GetawayReach)
		{
			return true;
		}
	}
	return false;
}

void ALabHeistState::MarkGetaway(ALabCar* Car)
{
	GetawayCar = Car;
	Getaway = FLabGetaway();
	Getaway.Model = Car->GetModel();
	Getaway.At = Car->GetActorLocation();
	UE_LOG(LogTemp, Warning, TEXT("[heist] getaway car: %s (%s) at %s"), *Car->GetName(), *Getaway.Model.ToString(), *Car->GetActorLocation().ToCompactString());
}

void ALabHeistState::GetawayTick()
{
	// the board follows the car: where it stands, or that it is gone (into the canal)
	if (Getaway.Model.IsNone() || GetWorld()->GetTimeSeconds() < NextGetaway)
	{
		return;
	}
	NextGetaway = GetWorld()->GetTimeSeconds() + 1.f;
	Getaway.bLost = !IsValid(GetawayCar) || GetawayCar->IsFlooded();
	if (IsValid(GetawayCar) && FVector::Dist(GetawayCar->GetActorLocation(), Getaway.At) > 200.f)
	{
		Getaway.At = GetawayCar->GetActorLocation();
	}
}

void ALabHeistState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALabHeistState, bMuseumClosed);
	DOREPLIFETIME(ALabHeistState, Hour);
	DOREPLIFETIME(ALabHeistState, RainGoal);
	DOREPLIFETIME(ALabHeistState, bAlarm);
	DOREPLIFETIME(ALabHeistState, AlarmAt);
	DOREPLIFETIME(ALabHeistState, AlarmWhy);
	DOREPLIFETIME(ALabHeistState, bCamerasOff);
	DOREPLIFETIME(ALabHeistState, bAlarmOff);
	DOREPLIFETIME(ALabHeistState, Notes);
	DOREPLIFETIME(ALabHeistState, Getaway);
	DOREPLIFETIME(ALabHeistState, GetawayCar);
	DOREPLIFETIME(ALabHeistState, NoteSpot);
}

bool ALabHeistState::CamerasWatched() const
{
	if (bCamerasOff)
	{
		return false;
	}
	for (TActorIterator<ALabGuardController> G(GetWorld()); G; ++G)
	{
		if (G->WatchesMonitors() && G->GetState() != ELabGuardState::Out)
		{
			return true;
		}
	}
	return false;
}

FName ALabHeistState::AddNote(AActor* What)
{
	if (!HasAuthority() || !What || HasNote(What))
	{
		return NAME_None;
	}
	FLabNote N;
	N.What = What;
	N.At = What->GetActorLocation();
	if (What->IsA<ALabSecurityCamera>())
	{
		N.Sheet = TEXT("camera");
	}
	else if (What->IsA<ALabCameraRecorder>())
	{
		N.Sheet = TEXT("beveiliging");
	}
	else if (const AMuseumDoor* D = Cast<AMuseumDoor>(What))
	{
		if (!D->NeedsCode() && D->GetCardLevel() == 0)
		{
			return NAME_None;
		}
		N.Sheet = D->NeedsCode() ? TEXT("code") : TEXT("pas");
		N.At = D->UsePoint->GetComponentLocation();
	}
	else if (What->Tags.Contains(FName("lab_note")))
	{
		N.Sheet = TEXT("briefje");
	}
	else if (const APawn* P = Cast<APawn>(What))
	{
		const ALabGuardController* G = Cast<ALabGuardController>(P->GetController());
		if (!G)
		{
			return NAME_None;
		}
		const bool bWalks = G->GetRoute().Num() > 2 && !G->WatchesMonitors();
		N.Sheet = bWalks ? FName(*(TEXT("ronde_") + G->GetGuardName().ToLower())) : FName("bewaker");
		if (bWalks)
		{
			N.Route = G->GetRoute();
			N.At = N.Route[0];
		}
	}
	else
	{
		return NAME_None;
	}
	Notes.Add(N);
	return N.Sheet;
}

ALabHeistState* ALabHeistState::Get(const UWorld* World)
{
	if (!World)
	{
		return nullptr;
	}
	TActorIterator<ALabHeistState> It(const_cast<UWorld*>(World));
	if (It)
	{
		return *It;
	}
	// the server makes the one state actor on first use; clients get it replicated
	if (World->GetNetMode() == NM_Client)
	{
		return nullptr;
	}
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	return const_cast<UWorld*>(World)->SpawnActor<ALabHeistState>(FVector::ZeroVector, FRotator::ZeroRotator, P);
}

FString ALabHeistState::GetAlarmWhy() const
{
	return FLabSettings::Local(AlarmWhy);
}

void ALabHeistState::MarkSeen(const APawn* P)
{
	bool bAlready = false;
	Wanted.Add(TObjectKey<APawn>(P), &bAlready);
	if (!bAlready)
	{
		UE_LOG(LogTemp, Warning, TEXT("[heist] %s was seen: must get away before the police stop"), *GetNameSafe(P));
	}
}

void ALabHeistState::RaiseAlarm(const FString& Why, const ALabShop* Shop)
{
	if (!HasAuthority() || bAlarm)
	{
		return;
	}
	bAlarm = true;
	AlarmAt = GetWorld()->GetTimeSeconds();
	AlarmWhy = Why;
	Scene = Shop ? Shop->DoorAt : FVector::ZeroVector;
	SceneOut = Shop ? Shop->Out() : FVector::ForwardVector;
	// where it happened: the player nearest the museum (the police search there first)
	const FVector C = MuseumCentre();
	float Best = 1e18f;
	AlarmWhere = C;
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		if (It->IsPlayerControlled() && FVector::DistSquared(It->GetActorLocation(), C) < Best)
		{
			Best = FVector::DistSquared(It->GetActorLocation(), C);
			AlarmWhere = It->GetActorLocation();
		}
	}
	if (Shop)
	{
		AlarmWhere = Shop->CustomerAt;
	}
	UE_LOG(LogTemp, Warning, TEXT("[heist] ALARM: %s (police in %.0f s)"), *FLabSettings::Local(Why), PoliceDelay);
}

float ALabHeistState::PoliceIn() const
{
	if (!bAlarm)
	{
		return 0.f;
	}
	// AlarmAt is server time; GetServerWorldTimeSeconds keeps clients in step
	const AGameStateBase* GS = GetWorld()->GetGameState();
	const float Now = GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
	return FMath::Max(0.f, AlarmAt + PoliceDelay - Now);
}

// ----------------------------------------------------------------------------------------------------------------- post

ALabGuardPost::ALabGuardPost()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ALabGuardPost::BeginPlay()
{
	Super::BeginPlay();
	if (!HasAuthority() || Route.Num() < 2 || FParse::Param(FCommandLine::Get(), TEXT("LabNoGuards")))
	{
		return;
	}
	GetWorldTimerManager().SetTimer(Retry, this, &ALabGuardPost::TrySpawn, 1.f, true, 0.5f);
}

void ALabGuardPost::TrySpawn()
{
	FHitResult Hit;
	FCollisionQueryParams Q(TEXT("LabGuardFloor"), true, this);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Route[0] + FVector(0.f, 0.f, 100.f), Route[0] - FVector(0.f, 0.f, 200.f), ECC_Visibility, Q))
	{
		return;     // no floor yet: try again in a second
	}
	GetWorldTimerManager().ClearTimer(Retry);
	const AGameModeBase* GM = GetWorld()->GetAuthGameMode();
	UClass* PawnClass = GM ? GM->DefaultPawnClass.Get() : nullptr;
	if (!PawnClass)
	{
		return;
	}
	// stand on the first point (capsule centre ~90 cm above the floor), facing the second
	const FVector At = Hit.ImpactPoint + FVector(0.f, 0.f, 92.f);
	const FTransform T((Route[1] - Route[0]).GetSafeNormal2D().Rotation(), At);
	APawn* G = GetWorld()->SpawnActorDeferred<APawn>(PawnClass, T, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
	if (!G)
	{
		return;
	}
	if (ULabPlayerComponent* L = G->FindComponentByClass<ULabPlayerComponent>())
	{
		L->BodyClass = LoadClass<AActor>(nullptr, *FString::Printf(TEXT("/Game/MetaHumans/%s/BP_%s.BP_%s_C"), *Body, *Body, *Body));
	}
	G->AIControllerClass = ALabGuardController::StaticClass();
	G->AutoPossessAI = EAutoPossessAI::Spawned;
	G->Tags.Add(FName("lab_guard"));
	// the pawn's Blueprint components only exist after FinishSpawning, so the L->BodyClass above never ran: the body name
	// goes along as a tag and the player component loads it in BeginPlay (all guards were Pieter_Heist until 13-12)
	G->Tags.Add(FName(*(TEXT("lab_body:") + Body)));
	G->FinishSpawning(T);
	if (ALabGuardController* C = Cast<ALabGuardController>(G->GetController()))
	{
		C->Setup(this);
	}
	else
	{
		UE_LOG(LogTemp, Warning, TEXT("[heist] guard %s: no guard controller after spawn"), *GetName());
	}
	UE_LOG(LogTemp, Warning, TEXT("[heist] guard %s (%s) at %s, %d route points"), *GetName(), *Body, *At.ToString(), Route.Num());
}

// ----------------------------------------------------------------------------------------------------------- controller

namespace
{
	constexpr float GuardRange = 2200.f;     // 22 m: a lit museum room end to end
	constexpr float GuardHalfAngle = 55.f;   // 110 degrees field of view
	constexpr float Decay = 0.12f;           // per second when he sees nothing (8 s from full to nothing)
	constexpr float PatrolSpeed = 0.33f;     // input scale: a slow night-round walk
	TAutoConsoleVariable<bool> CVarSightLog(TEXT("heist.sightlog"), false, TEXT("log what every guard sees of the players, 5x a second"));
}

ALabGuardController::ALabGuardController()
{
	PrimaryActorTick.bCanEverTick = true;
	bWantsPlayerState = false;
}

void ALabGuardController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);
	if (ACharacter* C = Cast<ACharacter>(InPawn))
	{
		C->GetMesh()->bEnableUpdateRateOptimizations = true;
	}
	const ALabHeistState* H = ALabHeistState::Get(GetWorld());
	if (ULabPlayerComponent* L = InPawn->FindComponentByClass<ULabPlayerComponent>(); L && H && H->bMuseumClosed)
	{
		L->ToggleGear(2);       // the torch in the hand at night, on
		L->SetLamp(true);
	}
}

void ALabGuardController::Setup(const ALabGuardPost* Post)
{
	Route = Post->Route;
	GuardName = Post->Body.Replace(TEXT("_Bewaker"), TEXT(""));
	Wait = Post->Wait;
	bMonitors = Post->bWatchesMonitors;
	if (ULabPlayerComponent* L = GetPawn() ? GetPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr)
	{
		L->SetCardLevel(Post->PassLevel);      // his pass: replicated, so a player's E prompt knows it is still on him
	}
	Next = 1;
	if (GetPawn())
	{
		LastPos = LastGround = GetPawn()->GetActorLocation();
	}
}

FVector ALabGuardController::Gaze(const APawn* Me, const ULabPlayerComponent* L)
{
	const USkeletalMeshComponent* V = L ? L->GetVisible() : nullptr;
	const USkeletalMesh* Mesh = V ? V->GetSkeletalMeshAsset() : nullptr;
	const int32 Head = Mesh ? Mesh->GetRefSkeleton().FindBoneIndex(TEXT("head")) : INDEX_NONE;
	if (Head == INDEX_NONE)
	{
		return Me->GetActorForwardVector();
	}
	// the reference pose looks along the mesh's +Y: that direction in the head bone's own axes, turned with the bone
	const FReferenceSkeleton& R = Mesh->GetRefSkeleton();
	FQuat Ref = FQuat::Identity;
	for (int32 i = Head; i != INDEX_NONE; i = R.GetParentIndex(i))
	{
		Ref = R.GetRefBonePose()[i].GetRotation() * Ref;
	}
	return V->GetSocketQuaternion(TEXT("head")).RotateVector(Ref.UnrotateVector(FVector::YAxisVector)).GetSafeNormal2D();
}

// 0.35 at LightLow lux on his chest, 1 from LightHigh on (on a log scale, as eyes work)
static TAutoConsoleVariable<float> CVarLightLow(TEXT("heist.LightLow"), 0.1f, TEXT("Lux on the player that counts as a dark room"));
static TAutoConsoleVariable<float> CVarLightHigh(TEXT("heist.LightHigh"), 3.f, TEXT("Lux on the player that counts as a lit room"));

namespace
{
	/** Nothing but glass between two points. */
	bool LightReaches(const UWorld* World, const FVector& From, const FVector& To, FCollisionQueryParams Q)
	{
		for (int32 i = 0; i < 4; ++i)
		{
			FHitResult H;
			if (!World->LineTraceSingleByChannel(H, From, To, ECC_Visibility, Q))
			{
				return true;
			}
			const UMaterialInterface* M = H.GetComponent() ? H.GetComponent()->GetMaterial(0) : nullptr;
			if (!M || !IsTranslucentBlendMode(*M))
			{
				return false;
			}
			Q.AddIgnoredComponent(H.GetComponent());
		}
		return false;
	}

	/** Lux on a point from the lamps that reach it, and the moon. */
	float LuxAt(const UWorld* World, const FVector& At, const FCollisionQueryParams& Q)
	{
		TRACE_CPUPROFILER_EVENT_SCOPE(LabLuxAt);
		float Lux = 0.f;
		for (TObjectIterator<ULightComponent> It; It; ++It)
		{
			const ULightComponent* L = *It;
			if (L->GetWorld() != World || !L->IsRegistered() || !L->IsVisible() || L->bHiddenInGame || !L->GetOwner() || L->GetOwner()->IsHidden() || !L->bAffectsWorld)
			{
				continue;
			}
			if (L->GetLightType() == LightType_Directional)
			{
				const FVector Dir = L->GetForwardVector();
				if (Dir.Z < 0.f && LightReaches(World, At, At - Dir * 20000.f, Q))
				{
					Lux += L->Intensity;
				}
				continue;
			}
			const ULocalLightComponent* P = Cast<ULocalLightComponent>(L);
			const FVector To = At - L->GetComponentLocation();
			const float D = FMath::Max(To.Size(), 50.f);
			if (!P || D > P->AttenuationRadius)
			{
				continue;
			}
			// brightness over distance squared (cm) is lux, faded out to the radius like the renderer does
			float E = P->ComputeLightBrightness() / (D * D) * FMath::Square(FMath::Max(0.f, 1.f - FMath::Pow(D / P->AttenuationRadius, 4.f)));
			const float Cos = FVector::DotProduct(P->GetForwardVector(), To / D);
			if (const USpotLightComponent* S = Cast<USpotLightComponent>(P))
			{
				const float Out = FMath::Cos(FMath::DegreesToRadians(S->OuterConeAngle)), In = FMath::Cos(FMath::DegreesToRadians(FMath::Min(S->InnerConeAngle, S->OuterConeAngle - 0.1f)));
				E *= FMath::Square(FMath::Clamp((Cos - Out) / (In - Out), 0.f, 1.f));
			}
			else if (P->IsA<URectLightComponent>())
			{
				E *= FMath::Max(0.f, Cos);
			}
			// up to 40 cm before the lamp: its own shade is round it (the cameras' lesson); a lamp without shadows shines
			// through walls on screen too, so no trace for it
			if (E > 0.01f && (!P->CastShadows || LightReaches(World, At, At - To * FMath::Max(0.f, 1.f - 40.f / D), Q)))
			{
				Lux += E;
			}
		}
		return Lux;
	}
}

float ALabGuardController::LuxOn(const UWorld* World, const APawn* Player)
{
	FCollisionQueryParams Q(TEXT("LabLightOn"), false, Player);
	const ULabPlayerComponent* L = Player->FindComponentByClass<ULabPlayerComponent>();
	if (L && L->GetBody())
	{
		Q.AddIgnoredActor(L->GetBody());
	}
	TArray<AActor*> On;
	Player->GetAttachedActors(On, true, true);
	Q.AddIgnoredActors(On);
	return LuxAt(World, Player->GetActorLocation() + FVector(0.f, 0.f, 25.f), Q);
}

float ALabGuardController::LightOn(const UWorld* World, const APawn* Player)
{
	const ALabHeistState* H = ALabHeistState::Get(World);
	const ULabPlayerComponent* L = Player->FindComponentByClass<ULabPlayerComponent>();
	if (!H || !H->IsNight() || (L && L->IsLampOn() && L->GetGearInHand() == 2))
	{
		return 1.f;          // by day, and with your own torch on, you are lit
	}
	struct FLit { float At = -1.f, Rate = 1.f; };
	static TMap<TWeakObjectPtr<const APawn>, FLit> Known;
	const float Now = World->GetTimeSeconds();
	FLit& K = Known.FindOrAdd(Player);
	if (K.At >= 0.f && Now >= K.At && Now - K.At < 0.5f)
	{
		return K.Rate;
	}
	const float Lux = LuxOn(World, Player);
	const float Low = FMath::Max(CVarLightLow.GetValueOnGameThread(), 0.001f), High = FMath::Max(CVarLightHigh.GetValueOnGameThread(), Low * 1.01f);
	K.At = Now;
	K.Rate = FMath::Lerp(0.35f, 1.f, FMath::Clamp(FMath::Loge(FMath::Max(Lux, Low) / Low) / FMath::Loge(High / Low), 0.f, 1.f));
	if (CVarSightLog.GetValueOnGameThread())
	{
		UE_LOG(LogTemp, Warning, TEXT("[licht] %s at %s: %.2f lux, seen x%.2f"), *Player->GetName(), *Player->GetActorLocation().ToCompactString(), Lux, K.Rate);
	}
	return K.Rate;
}

float ALabGuardController::SeeRate(const UWorld* World, const FVector& Eye, const FVector& Fwd, float HalfAngleDeg, float Range,
                                   const APawn* Player, const TArray<const AActor*>& Ignore, bool bTorch)
{
	TRACE_CPUPROFILER_EVENT_SCOPE(LabSeeRate);
	const FVector Chest = Player->GetActorLocation() + FVector(0.f, 0.f, 25.f);
	const FVector Head = Player->GetPawnViewLocation();
	const FVector To = Chest - Eye;
	const float D = To.Size();
	if (D > Range || D < 1.f)
	{
		return 0.f;
	}
	const float Cos = FVector::DotProduct(Fwd, To / D);
	if (Cos < FMath::Cos(FMath::DegreesToRadians(HalfAngleDeg)))
	{
		return 0.f;      // Rafi 16-12: only what is really in his field of view (no feeling you behind his back)
	}
	FCollisionQueryParams Q(TEXT("LabHeistSight"), false);
	for (const AActor* A : Ignore)
	{
		Q.AddIgnoredActor(A);
	}
	Q.AddIgnoredActor(Player);
	if (const ULabPlayerComponent* L = Player->FindComponentByClass<ULabPlayerComponent>(); L && L->GetBody())
	{
		Q.AddIgnoredActor(L->GetBody());
		if (L->GetCarried())
		{
			Q.AddIgnoredActor(L->GetCarried());
		}
	}
	if (World->LineTraceTestByChannel(Eye, Chest, ECC_Visibility, Q) && World->LineTraceTestByChannel(Eye, Head, ECC_Visibility, Q))
	{
		return 0.f;     // walls, cases, columns between: nothing seen
	}
	// near: full in ~0.8 s; at the edge of his range ~7 s
	float Rate = FMath::GetMappedRangeValueClamped(FVector2D(300.f, Range), FVector2D(1.25f, 0.15f), D);
	if (Cos < FMath::Cos(FMath::DegreesToRadians(20.f)))
	{
		Rate *= 0.55f;          // the corner of his eye
	}
	if (const ACharacter* C = Cast<ACharacter>(Player); C && C->bIsCrouched)
	{
		Rate *= 0.45f;
	}
	if (Player->GetVelocity().Size2D() > 350.f)
	{
		Rate *= 1.6f;           // running catches the eye
	}
	if (bTorch && Cos > FMath::Cos(FMath::DegreesToRadians(20.f)) && D < 2500.f)
	{
		Rate *= 2.f;            // in the beam of his torch
	}
	else if (D > 300.f)
	{
		Rate *= LightOn(World, Player);      // closer than 3 m he always sees you
	}
	return Rate;
}

bool ALabGuardController::InTrespass(const APawn* Player) const
{
	const ALabHeistState* H = ALabHeistState::Get(GetWorld());
	if (!H || H->bMuseumClosed)
	{
		return true;
	}
	// day (step 5): visitors are fine, but not with a gun in the hand (slung on the back is fine) or a real offence
	const ULabPlayerComponent* L = Player->FindComponentByClass<ULabPlayerComponent>();
	return IsOffender(Player) || (L && (L->GetGearInHand() == 0 || L->GetGearInHand() == 1));
}

bool ALabGuardController::IsOffender(const APawn* Player)
{
	const ULabPlayerComponent* L = Player->FindComponentByClass<ULabPlayerComponent>();
	const ULabCombatComponent* K = Player->FindComponentByClass<ULabCombatComponent>();
	return (L && (L->GetCarried() || L->IsMasked() || L->CutChain(30.f))) || (K && (K->GetHauled() || K->HurtSomeone(30.f)));
}

float ALabGuardController::SuspicionOf(const APawn* Player) const
{
	if (State == ELabGuardState::Out)
	{
		return 0.f;
	}
	// during an alarm the meter stays full; on the HUD that only counts while he really has the player in sight (16-12: the
	// line "a guard sees your bag" stayed up out on the quay)
	const float* Last = SeenAt.Find(TObjectKey<APawn>(Player));
	if (State == ELabGuardState::Alarm && (!Last || GetWorld()->GetTimeSeconds() - *Last > 1.f))
	{
		return 0.f;
	}
	const float* S = Suspicion.Find(TObjectKey<APawn>(Player));
	return S ? *S : 0.f;
}

bool ALabGuardController::CanTakeDown(const APawn* Player) const
{
	const APawn* Me = GetPawn();
	if (!Me || State == ELabGuardState::Out || State == ELabGuardState::Alarm)
	{
		return false;
	}
	const FVector To = Me->GetActorLocation() - Player->GetActorLocation();
	// from behind (within 70 degrees of his back) and close, and you look at him: an arm round the neck
	return To.Size2D() < 160.f && FVector::DotProduct(Player->GetBaseAimRotation().Vector().GetSafeNormal2D(), To.GetSafeNormal2D()) > 0.35f && FVector::DotProduct(Me->GetActorForwardVector().GetSafeNormal2D(), To.GetSafeNormal2D()) > 0.35f;
}

void ALabGuardController::TakeDown(APawn* By)
{
	APawn* Me = GetPawn();
	ULabCombatComponent* BK = By ? By->FindComponentByClass<ULabCombatComponent>() : nullptr;
	if (!Me || !BK || State == ELabGuardState::Out)
	{
		return;
	}
	// Rafi 13-12: the choke hold from behind with its animation; he goes limp at the end (ULabCombatComponent)
	State = ELabGuardState::Out;
	StopMovement();
	ClearFocus(EAIFocusPriority::Gameplay);
	BK->StartTakedown(Me);
	UE_LOG(LogTemp, Warning, TEXT("[heist] %s taken down by %s"), *Me->GetName(), *By->GetName());
}

void ALabGuardController::PostAt(const FVector& At, const FVector& LookAt)
{
	Route = {At, LookAt};
	Next = 1;
	WaitUntil = GetWorld()->GetTimeSeconds() + 1e6f;
	Suspicion.Empty();
	FocusPawn = nullptr;
	State = ELabGuardState::Patrol;
	GetPawn()->SetActorLocationAndRotation(At, (LookAt - At).GetSafeNormal2D().Rotation(), false, nullptr, ETeleportType::TeleportPhysics);
}

void ALabGuardController::CalmDown()
{
	Suspicion.Empty();
	GunWarnedAt.Empty();
	FocusPawn = nullptr;
	if (State == ELabGuardState::Out)
	{
		if (APawn* Me = GetPawn())
		{
			Me->Tags.AddUnique(FName("lab_found"));      // the police saw him lying there: no second alarm for him
		}
		return;
	}
	State = ELabGuardState::Search;
	SearchUntil = 0.f;                // looks round, then the nearest point of his round
}

void ALabGuardController::BackUp(APawn* By)
{
	GetPawn()->Tags.Remove(FName("lab_found"));
	State = ELabGuardState::Patrol;       // a car knocked him over: awake again, and he knows who it was
	Attacked(By);
}

void ALabGuardController::Attacked(APawn* By)
{
	if (State == ELabGuardState::Out || !By || !By->IsPlayerControlled())
	{
		return;
	}
	Suspicion.FindOrAdd(TObjectKey<APawn>(By)) = 1.f;
	FocusPawn = By;
	if (State != ELabGuardState::Alarm)
	{
		State = ELabGuardState::Alarm;
		if (ALabHeistState* H = ALabHeistState::Get(GetWorld()))
		{
			H->RaiseAlarm(FLabSettings::Both(TEXT("A guard was attacked"), TEXT("Een bewaker is aangevallen")));
		}
	}
}

bool ALabGuardController::HearNoise(const FVector& At)
{
	if (State == ELabGuardState::Out || State == ELabGuardState::Alarm || !GetPawn())
	{
		return false;
	}
	// Rafi 13-12 (whistling): he goes to have a look where the sound came from, then back to his round
	State = ELabGuardState::Search;
	FocusAt = At;
	SearchUntil = GetWorld()->GetTimeSeconds() + 25.f;
	SetFocalPoint(At + FVector(0.f, 0.f, 60.f));
	UE_LOG(LogTemp, Warning, TEXT("[heist] %s heard something at %s"), *GetPawn()->GetName(), *At.ToString());
	return true;
}

void ALabGuardController::Walk(const FVector& To, float Speed)
{
	APawn* Me = GetPawn();
	const FVector D = (To - Me->GetActorLocation()) * FVector(1.f, 1.f, 0.f);
	if (!D.IsNearlyZero())
	{
		Me->AddMovementInput(D.GetSafeNormal(), Speed);
	}
	SetFocalPoint(To + FVector(0.f, 0.f, 60.f));
}

void ALabGuardController::FaceTowards(const FVector& At, float DeltaSeconds)
{
	SetFocalPoint(At);
}

bool ALabGuardController::HandleDoors(const FVector& To)
{
	// he opens the doors on his round with his own pass / key, waits until the leaf stands open (clear of its swing)
	// and shuts them again behind him
	const APawn* Me = GetPawn();
	const FVector P = Me->GetActorLocation();
	AMuseumDoor* D = Opened.Get();
	if (D && FVector::Dist2D(D->GetActorLocation(), P) > 350.f)
	{
		D->ForceOpen(false);
		Opened = D = nullptr;
	}
	const FVector Way = (To - P).GetSafeNormal2D();
	for (TActorIterator<AMuseumDoor> It(GetWorld()); It && !D; ++It)
	{
		const FVector ToDoor = It->GetActorLocation() - P;
		if (!It->IsOpen() && !It->NeedsCutter() && ToDoor.Size2D() < 250.f && FVector::DotProduct(ToDoor.GetSafeNormal2D(), Way) > 0.3f
			&& FMath::Abs(It->GetActorLocation().Z - (P.Z - 92.f)) < 150.f)
		{
			It->ForceOpen(true);
			Opened = D = *It;
			UE_LOG(LogTemp, Warning, TEXT("[heist] %s opens %s"), *Me->GetName(), *It->GetName());
		}
	}
	return D && !D->IsFullyOpen() && FVector::Dist2D(D->GetActorLocation(), P) < 250.f;
}

void ALabGuardController::Tick(float DeltaSeconds)
{
	TRACE_CPUPROFILER_EVENT_SCOPE(LabGuardTick);
	Super::Tick(DeltaSeconds);
	ACharacter* Me = Cast<ACharacter>(GetPawn());
	ULabCombatComponent* K = Me ? Me->FindComponentByClass<ULabCombatComponent>() : nullptr;
	ULabPlayerComponent* L = Me ? Me->FindComponentByClass<ULabPlayerComponent>() : nullptr;
	ALabHeistState* H = ALabHeistState::Get(GetWorld());
	if (!K || !L || !H || Route.Num() < 2)
	{
		return;
	}
	if (K->IsDown())
	{
		if (State != ELabGuardState::Out)
		{
			State = ELabGuardState::Out;
			L->SetLamp(false);
			ClearFocus(EAIFocusPriority::Gameplay);
		}
		return;
	}
	if (State == ELabGuardState::Out)
	{
		return;         // in a takedown: the arm is already round his neck
	}
	// World Partition can unload the museum when every player is far away: hold him in place until the floor is back.
	// Before the start cover check: the floor also goes while the cover is up, and five guards ended in the canal (30-12)
	{
		FHitResult Hit;
		FCollisionQueryParams Q(TEXT("LabGuardFloor"), false, Me);
		const bool bGround = GetWorld()->LineTraceSingleByChannel(Hit, Me->GetActorLocation(), Me->GetActorLocation() - FVector(0.f, 0.f, 300.f), ECC_Visibility, Q);
		UCharacterMovementComponent* M = Me->GetCharacterMovement();
		if (!bGround && !bFrozen)
		{
			bFrozen = true;
			M->DisableMovement();
			if (!LastGround.IsZero())
			{
				Me->SetActorLocation(LastGround);
			}
			return;
		}
		if (bGround && bFrozen)
		{
			bFrozen = false;
			M->SetMovementMode(MOVE_Walking);
		}
		if (bFrozen)
		{
			return;
		}
		LastGround = Me->GetActorLocation();
	}
	const float Now = GetWorld()->GetTimeSeconds();
	if (Now < 10.f || !ALabHUD::WorldReady(GetWorld()))     // Rafi 14-12: no alarm while the start cover is up
	{
		return;         // the world is still streaming in
	}

	// ---- eyes, 5x a second
	if (Now >= NextLook)
	{
		const float Dt = Now - (NextLook - 0.2f);
		NextLook = Now + 0.2f;
		if (!L->GetSampleFlag(TEXT("WantsToStrafe")))
		{
			L->SetSampleFlag(TEXT("WantsToStrafe"), true);      // the body turns to what he looks at, standing still too
		}
		const FVector Eye = Me->GetPawnViewLocation();
		const FVector Fwd = Gaze(Me, L);       // where the head you see looks: the focus point turns at once, the body follows
		TArray<const AActor*> Ignore = {Me, L->GetBody()};
		const APawn* Best = nullptr;
		float BestS = 0.f;
		for (TActorIterator<APawn> It(GetWorld()); It; ++It)
		{
			const APawn* P = *It;
			const ULabCombatComponent* PK = P->FindComponentByClass<ULabCombatComponent>();
			if (!P->IsPlayerControlled() || !PK || PK->IsDown())
			{
				continue;
			}
			float& S = Suspicion.FindOrAdd(TObjectKey<APawn>(P));
			const bool bTrespass = InTrespass(P);
			float Rate = bTrespass ? SeeRate(GetWorld(), Eye, Fwd, GuardHalfAngle, GuardRange, P, Ignore, L->IsLampOn()) : 0.f;
			if (CVarSightLog.GetValueOnGameThread() && FVector::Dist(Eye, P->GetActorLocation()) < GuardRange)
			{
				const FVector To = (P->GetActorLocation() - Eye).GetSafeNormal2D();
				UE_LOG(LogTemp, Warning, TEXT("[sight] %s d %.0f angle %.0f rate %.2f meter %.2f (head %.0f actor %.0f focus %.0f) trespass %d"), *GuardName,
					FVector::Dist(Eye, P->GetActorLocation()), FMath::RadiansToDegrees(FMath::Acos(FVector::DotProduct(Fwd, To))), Rate, S,
					Fwd.Rotation().Yaw, Me->GetActorRotation().Yaw, GetControlRotation().Yaw, bTrespass);
			}
			// Rafi 14-12: by day a visitor with a gun out first gets a warning; only if it is still out 8 s later does the meter fill
			ULabPlayerComponent* PL = const_cast<APawn*>(P)->FindComponentByClass<ULabPlayerComponent>();
			if (!H->bMuseumClosed && PL && !IsOffender(P))
			{
				if (!bTrespass)
				{
					GunWarnedAt.Remove(TObjectKey<APawn>(P));
				}
				else if (Rate > 0.f)
				{
					float& W = GunWarnedAt.FindOrAdd(TObjectKey<APawn>(P), -1.f);
					if (W < 0.f)
					{
						W = Now;
						PL->ClientNotice(FLabSettings::Both(TEXT("Guard: \"Put that weapon away, please!\""), TEXT("Bewaker: \"Stop dat wapen weg, alstublieft!\"")));
						UE_LOG(LogTemp, Warning, TEXT("[heist] %s warns %s about his gun"), *Me->GetName(), *P->GetName());
					}
					if (Now - W < 8.f)
					{
						Rate = 0.f;
					}
				}
			}
			if (Rate > 0.f)
			{
				SeenAt.Add(TObjectKey<APawn>(P), Now);
				S = FMath::Min(1.f, S + Rate * Dt);
				if (S >= 1.f || H->IsMuseumAlarm())
				{
					H->MarkSeen(P);
				}
				if (S > BestS || FocusPawn.Get() == P)
				{
					FocusAt = P->GetActorLocation();
				}
			}
			else if (State != ELabGuardState::Alarm)
			{
				S = FMath::Max(0.f, S - Decay * Dt);
			}
			if (S > BestS)
			{
				Best = P;
				BestS = S;
			}
		}
		FocusPawn = Best;
		// a colleague out cold on the floor in sight: the alarm (Rafi 13-12: hide the bodies)
		for (TActorIterator<APawn> It(GetWorld()); It && State != ELabGuardState::Alarm; ++It)
		{
			const ULabCombatComponent* OK = *It != Me && It->Tags.Contains(FName("lab_guard")) ? It->FindComponentByClass<ULabCombatComponent>() : nullptr;
			const FVector At = OK && OK->IsDown() ? OK->GetDownLocation() : FVector::ZeroVector;
			if (!OK || !OK->IsDown() || It->Tags.Contains(FName("lab_found")) || FVector::Dist(At, Eye) > 1500.f || FVector::DotProduct(Fwd, (At - Eye).GetSafeNormal()) < FMath::Cos(FMath::DegreesToRadians(GuardHalfAngle)))
			{
				continue;
			}
			FCollisionQueryParams BQ(TEXT("LabHeistBody"), false, Me);
			BQ.AddIgnoredActor(*It);
			BQ.AddIgnoredActor(L->GetBody());
			if (const ULabPlayerComponent* OL = It->FindComponentByClass<ULabPlayerComponent>())
			{
				BQ.AddIgnoredActor(OL->GetBody());
			}
			if (!GetWorld()->LineTraceTestByChannel(Eye, At + FVector(0.f, 0.f, 15.f), ECC_Visibility, BQ))
			{
				State = ELabGuardState::Alarm;
				FocusAt = At;
				H->RaiseAlarm(FLabSettings::Both(TEXT("A guard found a colleague knocked out"), TEXT("Een bewaker vond een bewusteloze collega")));
				UE_LOG(LogTemp, Warning, TEXT("[heist] %s found %s on the floor"), *Me->GetName(), *It->GetName());
			}
		}
		if (BestS >= 1.f && State != ELabGuardState::Alarm)
		{
			State = ELabGuardState::Alarm;
			H->RaiseAlarm(FLabSettings::Both(TEXT("A guard saw you"), TEXT("Een bewaker heeft je gezien")));
		}
		else if (State == ELabGuardState::Patrol && BestS > 0.3f)
		{
			State = ELabGuardState::Suspicious;
			UE_LOG(LogTemp, Warning, TEXT("[heist] %s: suspicious (%.2f)"), *Me->GetName(), BestS);
		}
		else if (State == ELabGuardState::Suspicious && BestS > 0.6f)
		{
			State = ELabGuardState::Search;
			SearchUntil = Now + 30.f;
		}
		else if (State == ELabGuardState::Suspicious && BestS < 0.1f)
		{
			State = ELabGuardState::Patrol;
		}
	}

	// ---- legs
	const FVector P = Me->GetActorLocation();
	switch (State)
	{
	case ELabGuardState::Patrol:
	{
		if (Now < WaitUntil)
		{
			// standing in a room: looks slowly left and right of the way on
			const float Yaw = (Route[Next] - P).GetSafeNormal2D().Rotation().Yaw + FMath::Sin(Now * 0.5f) * 70.f;
			SetFocalPoint(P + FRotator(0.f, Yaw, 0.f).Vector() * 500.f + FVector(0.f, 0.f, 60.f));
			break;
		}
		const FVector To = Route[Next];
		if (FVector::Dist2D(P, To) < 60.f)
		{
			WaitUntil = Now + (Wait.IsValidIndex(Next) ? Wait[Next] : 0.f);
			Next = (Next + 1) % Route.Num();
			StuckSince = -1.f;
			break;
		}
		if (HandleDoors(To))
		{
			SetFocalPoint(To + FVector(0.f, 0.f, 60.f));
			LastPos = P;
			StuckSince = Now;
			break;
		}
		// after an alarm the round goes at a quick walk, torch up
		Walk(To, H->IsMuseumAlarm() ? 0.6f : PatrolSpeed);
		// stuck against something for 4 s (a bad route point, a prop): skip to the next point and say so in the log
		if (FVector::Dist2D(P, LastPos) > 30.f)
		{
			LastPos = P;
			StuckSince = Now;
		}
		else if (StuckSince > 0.f && Now - StuckSince > 4.f)
		{
			UE_LOG(LogTemp, Warning, TEXT("[heist] %s stuck at %s going to point %d %s: skipped"), *Me->GetName(), *P.ToString(), Next, *To.ToString());
			Next = (Next + 1) % Route.Num();
			StuckSince = Now;
		}
		break;
	}
	case ELabGuardState::Suspicious:
		SetFocalPoint(FocusAt + FVector(0.f, 0.f, 40.f));      // stops and stares
		break;
	case ELabGuardState::Search:
		if (FVector::Dist2D(P, FocusAt) > 150.f && Now < SearchUntil)
		{
			if (!HandleDoors(FocusAt))
			{
				Walk(FocusAt, 0.45f);
			}
		}
		else
		{
			// nothing there: back to the nearest point of his round
			float BestD = TNumericLimits<float>::Max();
			for (int32 i = 0; i < Route.Num(); ++i)
			{
				if (FVector::Dist2D(P, Route[i]) < BestD)
				{
					BestD = FVector::Dist2D(P, Route[i]);
					Next = i;
				}
			}
			WaitUntil = Now + 4.f;     // looks round first
			State = ELabGuardState::Patrol;
		}
		break;
	case ELabGuardState::Alarm:
		// Rafi 13-12: unarmed, he comes at you with his fists (you can punch back and dodge); the police do the rest
		if (const APawn* F = FocusPawn.Get())
		{
			const ULabCombatComponent* FK = F->FindComponentByClass<ULabCombatComponent>();
			const float D = FVector::Dist2D(P, F->GetActorLocation());
			SetFocalPoint(F->GetActorLocation() + FVector(0.f, 0.f, 40.f));
			if (FK && FK->IsDown())
			{
				FocusPawn = nullptr;            // you are down: he stands over you, the police come
			}
			else if (D > 110.f && !HandleDoors(F->GetActorLocation()))
			{
				Walk(F->GetActorLocation(), D > 600.f ? 0.75f : 0.5f);
				SetFocalPoint(F->GetActorLocation() + FVector(0.f, 0.f, 40.f));
			}
			else if (D <= 140.f && FMath::Abs(F->GetActorLocation().Z - P.Z) < 100.f)
			{
				K->Punch();
			}
		}
		break;
	case ELabGuardState::Out:
		break;
	}
}

// --------------------------------------------------------------------------------------------------------------- camera

ALabSecurityCamera::ALabSecurityCamera()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Led = CreateDefaultSubobject<UPointLightComponent>(TEXT("Led"));
	Led->SetupAttachment(RootComponent);
	Led->SetIntensityUnits(ELightUnits::Lumens);
	Led->SetIntensity(0.6f);              // a tiny recording LED, only reads in the dark
	Led->SetAttenuationRadius(25.f);
	Led->SetLightColor(FLinearColor(1.f, 0.05f, 0.02f));
	Led->SetCastShadows(false);
	Led->SetSourceRadius(0.3f);
	bReplicates = false;                  // the same on every machine: the pan is a function of world time
}

float ALabSecurityCamera::SuspicionOf(const APawn* Player) const
{
	const float* S = Suspicion.Find(TObjectKey<APawn>(Player));
	return S ? *S : 0.f;
}

void ALabSecurityCamera::Tick(float DeltaSeconds)
{
	TRACE_CPUPROFILER_EVENT_SCOPE(LabCameraTick);
	Super::Tick(DeltaSeconds);
	ALabHeistState* H = ALabHeistState::Get(GetWorld());
	const bool bOff = H && H->bCamerasOff;
	const float Now = GetWorld()->GetTimeSeconds();
	Led->SetVisibility(!bOff && FMath::Fmod(Now, 2.f) < 1.6f);     // blinks off 0.4 s every 2 s
	if (!HasAuthority() || !H || bOff || Now < NextLook)
	{
		return;
	}
	const float Dt = 0.25f;
	NextLook = Now + Dt;
	// from in front of its lens: this actor sits inside the camera's model, which blocked every look (19-12: no camera ever saw anyone)
	const FVector Eye = GetActorLocation() + (Target - GetActorLocation()).GetSafeNormal() * 40.f;
	const FRotator Base = (Target - Eye).Rotation();
	const FVector Fwd = FRotator(Base.Pitch, Base.Yaw + Pan * FMath::Sin(Now * 2.f * PI / PanPeriod), 0.f).Vector();
	const bool bWatched = H->CamerasWatched();
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		const APawn* P = *It;
		const ULabCombatComponent* PK = P->FindComponentByClass<ULabCombatComponent>();
		if (!P->IsPlayerControlled() || !PK || PK->IsDown())
		{
			continue;
		}
		float& S = Suspicion.FindOrAdd(TObjectKey<APawn>(P));
		// nobody at the monitors: the camera films, but no one reacts (the meter stays empty)
		const ULabPlayerComponent* PL = P->FindComponentByClass<ULabPlayerComponent>();
		const float Face = PL && PL->IsMasked() ? 0.5f : 1.f;       // Rafi 19-12: a balaclava: half as fast
		const float Rate = (bWatched && H->bMuseumClosed) ? 0.6f * Face * ALabGuardController::SeeRate(GetWorld(), Eye, Fwd, HalfAngle, Range, P, {this}, false) : 0.f;
		S = Rate > 0.f ? FMath::Min(1.f, S + Rate * Dt) : FMath::Max(0.f, S - 0.1f * Dt);
		if (Rate > 0.f && (S >= 1.f || H->IsMuseumAlarm()))
		{
			H->MarkSeen(P);
		}
		if (const FVector To = P->GetActorLocation() - Eye; CVarSightLog.GetValueOnGameThread() && To.Size() < 1000.f)
		{
			FHitResult Hit;
			FCollisionQueryParams Q(TEXT("LabCameraLog"), false, this);
			Q.AddIgnoredActor(P);
			GetWorld()->LineTraceSingleByChannel(Hit, Eye, P->GetActorLocation(), ECC_Visibility, Q);
			UE_LOG(LogTemp, Warning, TEXT("[camera] %s d %.0f angle %.0f rate %.2f meter %.2f watched %d, first hit %s %s at %.0f"), *GetName(), To.Size(),
				FMath::RadiansToDegrees(FMath::Acos(FVector::DotProduct(Fwd, To.GetSafeNormal()))), Rate, S, bWatched, *GetNameSafe(Hit.GetActor()),
				Hit.GetActor() ? *GetNameSafe(Hit.GetComponent()) : TEXT(""), Hit.Distance);
		}
		if (S >= 1.f)
		{
			H->RaiseAlarm(FLabSettings::Both(TEXT("A camera filmed you"), TEXT("Een camera heeft je gefilmd")));
		}
	}
}

ALabCameraRecorder::ALabCameraRecorder()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

// ----------------------------------------------------------------------------------------------------------------- loot

ALabLoot::ALabLoot()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = true;
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	RootComponent = Mesh;
	Mesh->SetCollisionProfileName(TEXT("BlockAll"));
}

void ALabLoot::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALabLoot, NameEn);
	DOREPLIFETIME(ALabLoot, NameNl);
	DOREPLIFETIME(ALabLoot, TakeTime);
	DOREPLIFETIME(ALabLoot, bTaken);
}

void ALabLoot::OnRep_Taken()
{
	SetActorHiddenInGame(bTaken);
	SetActorEnableCollision(!bTaken);
}

ALabBigBag::ALabBigBag()
{
	bReplicates = true;
	SetReplicatingMovement(true);
	GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
	GetStaticMeshComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Tags.Add(FName("lab_pickup"));
}

void ALabBigBag::BeginPlay()
{
	Super::BeginPlay();
	// not in the constructor: that runs before the asset may exist (imported after Rafi's OK on the renders)
	GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Heist/Props/sporttas/SM_sporttas.SM_sporttas")));
}

void ALabLoot::Take(APawn* By, AActor* Bag)
{
	if (!HasAuthority() || bTaken)
	{
		return;
	}
	bTaken = true;
	OnRep_Taken();
	if (ALabHeistState* H = ALabHeistState::Get(GetWorld()); H && Bag)
	{
		H->BagValue.FindOrAdd(TObjectKey<AActor>(Bag)) += Value;
		++H->BagPieces.FindOrAdd(TObjectKey<AActor>(Bag));
		for (const APlayerState* PS : GetWorld()->GetGameState()->PlayerArray)
		{
			H->Crew.Add(PS->GetPlayerName());
		}
	}
	UE_LOG(LogTemp, Warning, TEXT("[heist] %s took %s (EUR %d)"), *By->GetName(), *NameEn, Value);
}

// --------------------------------------------------------------------------------------------------------- console test

// heist.hour 14: set the game clock (opening hours 10-17: the public doors open or lock at the next tick)
static FAutoConsoleCommandWithWorldAndArgs GHeistHour(
	TEXT("heist.hour"), TEXT("Set the game clock (hours, e.g. 14 or 22.5)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		if (ALabHeistState* H = ALabHeistState::Get(World); H && Args.Num() > 0)
		{
			H->Hour = FMath::Fmod(FCString::Atof(*Args[0]), 24.f);
		}
	}));

// lab.agent <name> <cm> [react s]: an armed officer that far ahead of the player (tests of how he stands and aims)
static FAutoConsoleCommandWithWorldAndArgs GLabAgent(
	TEXT("lab.agent"), TEXT("Test: an armed officer ahead of the player: lab.agent <name> <cm> [seconds before he shoots]"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		ALabGameMode* GM = World->GetAuthGameMode<ALabGameMode>();
		const APawn* P = UGameplayStatics::GetPlayerPawn(World, 0);
		if (GM && P && Args.Num() > 1)
		{
			const FVector Fwd = P->GetActorForwardVector().GetSafeNormal2D();
			GM->SpawnArmedAI(FTransform((-Fwd).Rotation(), P->GetActorLocation() + Fwd * FCString::Atof(*Args[1])), Args[0] + TEXT("_Politie"), [&](ALabEnemyController* C)
			{
				C->Weapon = 1;
				C->ReactTime = Args.Num() > 2 ? FCString::Atof(*Args[2]) : 999.f;
			});
		}
	}));

// lab.cam <x y z pitch yaw>: look from there (tests: an officer from the side while he aims at the player); no arguments: back
static FAutoConsoleCommandWithWorldAndArgs GLabCam(
	TEXT("lab.cam"), TEXT("Test: view from a fixed spot: lab.cam <x y z pitch yaw>; nothing = the player again"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		static TWeakObjectPtr<ACameraActor> Cam;
		APlayerController* PC = World->GetFirstPlayerController();
		if (PC && Args.Num() == 5)
		{
			if (!Cam.IsValid())
			{
				Cam = World->SpawnActor<ACameraActor>();
			}
			Cam->SetActorLocationAndRotation(FVector(FCString::Atof(*Args[0]), FCString::Atof(*Args[1]), FCString::Atof(*Args[2])),
				FRotator(FCString::Atof(*Args[3]), FCString::Atof(*Args[4]), 0.f));
			Cam->GetCameraComponent()->SetConstraintAspectRatio(false);
			Cam->GetCameraComponent()->SetFieldOfView(50.f);
			PC->SetViewTarget(Cam.Get());
		}
		else if (PC)
		{
			PC->SetViewTarget(PC->GetPawn());
		}
	}));

// heist.alarm: set the alarm off by hand (tests of the HUD and the police timer)
static FAutoConsoleCommandWithWorldAndArgs GHeistAlarm(
	TEXT("heist.alarm"), TEXT("Raise the museum alarm"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		if (ALabHeistState* H = ALabHeistState::Get(World))
		{
			H->RaiseAlarm(TEXT("test"));
		}
	}));

// heist.light: how much light falls on the player and how well that lets him be seen (tests of the dark rooms)
static FAutoConsoleCommandWithWorldAndArgs GHeistLight(
	TEXT("heist.light"), TEXT("Log the light on the player"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		if (const APawn* P = UGameplayStatics::GetPlayerPawn(World, 0))
		{
			UE_LOG(LogTemp, Warning, TEXT("[licht] %s: %.3f lux, seen x%.2f"), *P->GetActorLocation().ToCompactString(),
				ALabGuardController::LuxOn(World, P), ALabGuardController::LightOn(World, P));
		}
	}));

// lab.guard <cm> [torch 0/1]: the nearest museum guard stands that far ahead of the player and looks his way (tests of how fast he sees)
static FAutoConsoleCommandWithWorldAndArgs GLabGuard(
	TEXT("lab.guard"), TEXT("Test: the nearest guard stands ahead of the player and faces him: lab.guard <cm> [torch 0/1]"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		const APawn* P = UGameplayStatics::GetPlayerPawn(World, 0);
		ALabGuardController* Best = nullptr;
		for (TActorIterator<ALabGuardController> It(World); P && It; ++It)
		{
			if (It->GetPawn() && !It->WatchesMonitors() && It->GetState() != ELabGuardState::Out
				&& (!Best || FVector::Dist(It->GetPawn()->GetActorLocation(), P->GetActorLocation()) < FVector::Dist(Best->GetPawn()->GetActorLocation(), P->GetActorLocation())))
			{
				Best = *It;
			}
		}
		if (Best && Args.Num() > 0)
		{
			Best->PostAt(P->GetActorLocation() + P->GetActorForwardVector().GetSafeNormal2D() * FCString::Atof(*Args[0]), P->GetActorLocation());
			if (ULabPlayerComponent* L = Args.Num() > 1 ? Best->GetPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr)
			{
				L->SetLamp(Args[1] == TEXT("1"));
			}
			UE_LOG(LogTemp, Warning, TEXT("[heist] %s stands %s cm ahead"), *Best->GetPawn()->GetName(), *Args[0]);
		}
	}));
