#include "LabPlanBoard.h"

#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "CanvasItem.h"
#include "EngineUtils.h"
#include "Engine/Canvas.h"
#include "Engine/Font.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "LabHeist.h"
#include "LabKeypadInput.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "LabPlayerComponent.h"
#include "LabSettings.h"
#include "LabStreets.inl"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float Fov = 60.f;
	constexpr float Far = 148.f, Near = 46.f;     // cm off the wall: the whole board (120 x 90), and a 53 cm wide part of it
	constexpr float Paper = 1.9f;                 // the print's highest bulge above the wall
	constexpr float NoteSize = 4.f;
	constexpr float CardW = 26.f, CardH = 16.f, CardPx = 40.f;     // cm, and pixels per cm

	/** The street this place is in (the nearest one within 60 m), or nothing. */
	FString StreetAt(const FVector& At)
	{
		const FVector2D P = FVector2D(At) / 100.f;
		float Best = FMath::Square(60.f);
		int32 Name = INDEX_NONE;
		for (const int16 (&S)[5] : LabStreetPieces)
		{
			const float D = FVector2D::DistSquared(P, FMath::ClosestPointOnSegment2D(P, FVector2D(S[1], S[2]), FVector2D(S[3], S[4])));
			if (D < Best)
			{
				Best = D;
				Name = S[0];
			}
		}
		return Name == INDEX_NONE ? FString() : FString(LabStreetNames[Name]);
	}

	/** Make and colour of a car model (assets/life/cars). */
	FString CarName(FName Model)
	{
		struct FCar { const TCHAR* Model; const TCHAR* En; const TCHAR* Nl; };
		static const FCar Cars[] = {
			{TEXT("vlucht_octavia"), TEXT("Skoda Octavia, dark grey"), TEXT("Skoda Octavia, donkergrijs")},
			{TEXT("politie_touran"), TEXT("Volkswagen Touran, police"), TEXT("Volkswagen Touran, politie")},
			{TEXT("volvo_s90"), TEXT("Volvo S90"), TEXT("Volvo S90")},
			{TEXT("audi_q8"), TEXT("Audi RS Q8"), TEXT("Audi RS Q8")},
			{TEXT("kever"), TEXT("Volkswagen Beetle"), TEXT("Volkswagen Kever")},
			{TEXT("vwbus"), TEXT("Volkswagen camper van"), TEXT("Volkswagenbusje")},
			{TEXT("busje"), TEXT("Delivery van"), TEXT("Bestelbus")},
		};
		for (const FCar& C : Cars)
		{
			if (Model == C.Model)
			{
				return FLabSettings::L(C.En, C.Nl);
			}
		}
		return Model.ToString().Replace(TEXT("_"), TEXT(" "));      // a new model: its own name until it is in the list
	}
}

ALabPlanBoard::ALabPlanBoard()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.25f;
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	SetRootComponent(Mesh);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Flat(TEXT("/Engine/BasicShapes/Plane.Plane"));
	Plane = Flat.Object;
	Cam = CreateDefaultSubobject<UCameraComponent>(TEXT("Cam"));
	Cam->SetupAttachment(Mesh);
	Cam->SetFieldOfView(Fov);
	Cam->SetRelativeLocationAndRotation(FVector(0.f, Far, 0.f), FRotator(0.f, -90.f, 0.f));
	// white paper under a warm bulb: exposed for itself, and the eye gets used to the 2700 K light
	FPostProcessSettings& PP = Cam->PostProcessSettings;
	PP.bOverride_AutoExposureMethod = PP.bOverride_AutoExposureMinBrightness = PP.bOverride_AutoExposureMaxBrightness = true;
	PP.bOverride_AutoExposureBias = PP.bOverride_AutoExposureApplyPhysicalCameraExposure = PP.bOverride_WhiteTemp = true;
	PP.AutoExposureMethod = AEM_Histogram;
	PP.AutoExposureApplyPhysicalCameraExposure = false;
	PP.AutoExposureBias = 1.2f;
	PP.AutoExposureMinBrightness = 0.125f * FMath::Pow(2.f, 2.f);
	PP.AutoExposureMaxBrightness = 0.125f * FMath::Pow(2.f, 10.f);
	PP.WhiteTemp = 3400.f;
	Cam->PostProcessBlendWeight = 1.f;
	bReplicates = false;           // what hangs on it comes from ALabHeistState, which is replicated
}

FVector2D ALabPlanBoard::OnBoard(const FVector& World) const
{
	const FVector2D D = (FVector2D(World) - Museum) / 100.f;
	// the museum's y runs to the left of its x in the city, which is right-handed; Unreal's y is mirrored
	const FVector2D Local(D.X * MuseumX.X + D.Y * MuseumX.Y, D.X * MuseumX.Y - D.Y * MuseumX.X);
	return Print + (World.Z > FloorZ ? FirstFloor : GroundFloor) + Local * CmPerM;
}

UStaticMeshComponent* ALabPlanBoard::Put(UStaticMesh* M, const FVector& At, const FRotator& Rot, const FVector& Scale)
{
	if (!M)
	{
		return nullptr;
	}
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetupAttachment(Mesh);
	C->SetRelativeTransform(FTransform(Rot, At, Scale));
	C->RegisterComponent();
	Hung.Add(C);
	return C;
}

void ALabPlanBoard::Hang(const FLabNote& N)
{
	auto Line = [this](const FVector2D& A, const FVector2D& B)
	{
		const FVector2D D = B - A;
		if (D.Size() > 0.2f)
		{
			Put(String, FVector(A.X, Paper + 0.35f, A.Y), FRotator(FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)), 0.f, 0.f), FVector(D.Size(), 1.f, 1.f));
		}
	};
	const FVector2D At = OnBoard(N.At);
	// the round: string from stop to stop (not between the floors)
	for (int32 i = 1; i < N.Route.Num(); ++i)
	{
		if ((N.Route[i].Z > FloorZ) == (N.Route[i - 1].Z > FloorZ))
		{
			Line(OnBoard(N.Route[i - 1]), OnBoard(N.Route[i]));
		}
	}
	Put(Pin, FVector(At.X, Paper - 0.3f, At.Y), FRotator::ZeroRotator);
	Pins.Add(At);
	// the note beside its pin where it covers the least; further off, a string ties it to the pin
	FVector2D Best = At;
	float BestCost = MAX_flt;
	for (const float R : {2.9f, 5.f, 7.5f})
	{
		for (int32 a = 0; a < 12; ++a)
		{
			const float T = FMath::DegreesToRadians(a * 30.f - 60.f);
			const FVector2D P = At + FVector2D(FMath::Cos(T), FMath::Sin(T)) * R;
			float Cost = R * 0.4f;
			for (const FVector2D& Q : Taken)
			{
				Cost += 4.f * FMath::Max(0.f, NoteSize + 0.2f - FMath::Abs(P.X - Q.X)) * FMath::Max(0.f, NoteSize + 0.2f - FMath::Abs(P.Y - Q.Y));
			}
			for (const FVector2D& Q : Pins)
			{
				Cost += FMath::Abs(P.X - Q.X) < NoteSize * 0.5f + 0.3f && FMath::Abs(P.Y - Q.Y) < NoteSize * 0.5f + 0.3f ? 12.f : 0.f;
			}
			if (Cost < BestCost)
			{
				BestCost = Cost;
				Best = P;
			}
		}
	}
	Taken.Add(Best);
	if (FVector2D::Distance(At, Best) > 3.5f)
	{
		Line(At, Best);
	}
	const TObjectPtr<UStaticMesh>* S = Sheets.Find(N.Sheet);
	const float Tilt = ((Taken.Num() * 37) % 11) - 5.f;       // stuck on by hand: never quite straight, the same for everyone
	Put(S ? S->Get() : nullptr, FVector(Best.X, Paper + 0.5f + 0.02f * Taken.Num(), Best.Y), FRotator(Tilt, 0.f, 0.f));
	UE_LOG(LogTemp, Display, TEXT("[planbord] %s at %.1f, %.1f; note at %.1f, %.1f%s"), *N.Sheet.ToString(), At.X, At.Y, Best.X, Best.Y, S ? TEXT("") : TEXT(" (no sheet mesh)"));
}

void ALabPlanBoard::DrawGetaway(const ALabHeistState* HS)
{
	const FLabGetaway& G = HS->Getaway;
	TArray<FString> Lines;      // the car, where, how far
	if (G.Model.IsNone())
	{
		const FString Key = FLabSettings::KeyText(FLabSettings::Key(TEXT("k_use")));
		Lines = {FLabSettings::L(TEXT("None yet"), TEXT("Nog geen")), FLabSettings::L(TEXT("Drive a car to the base"), TEXT("Rijd een auto naar de basis")),
			FString::Printf(TEXT("%s %s"), *FLabSettings::L(TEXT("and mark it with"), TEXT("en markeer hem met")), *Key)};
	}
	else if (G.bLost)
	{
		Lines = {CarName(G.Model), FLabSettings::L(TEXT("Gone - find another one"), TEXT("Weg - zoek een andere")), FString()};
	}
	else
	{
		const FVector2D D = (FVector2D(FVector(G.At)) - Museum) / 100.f;      // x east, y south
		static const TCHAR* En[] = {TEXT("east"), TEXT("south-east"), TEXT("south"), TEXT("south-west"), TEXT("west"), TEXT("north-west"), TEXT("north"), TEXT("north-east")};
		static const TCHAR* Nl[] = {TEXT("oosten"), TEXT("zuidoosten"), TEXT("zuiden"), TEXT("zuidwesten"), TEXT("westen"), TEXT("noordwesten"), TEXT("noorden"), TEXT("noordoosten")};
		const int32 Dir = (FMath::RoundToInt(FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)) / 45.f) + 8) % 8;
		Lines = {CarName(G.Model), StreetAt(G.At), FString::Printf(TEXT("%d m %s %s %s"), FMath::RoundToInt(D.Size() / 10.f) * 10,
			*FLabSettings::L(TEXT(""), TEXT("ten")), *FLabSettings::L(En[Dir], Nl[Dir]), *FLabSettings::L(TEXT("of the museum"), TEXT("van het museum"))).Replace(TEXT("  "), TEXT(" "))};
	}
	const FString Head = FLabSettings::L(TEXT("GETAWAY CAR"), TEXT("VLUCHTAUTO"));
	const FString All = Head + FString::Join(Lines, TEXT("|"));
	if (All == CardText)
	{
		return;
	}
	if (!Card)
	{
		// the paper of the sticky notes with a drawing of our own on it, on the free cork under the plan
		const TObjectPtr<UStaticMesh>* Note = Sheets.Find(TEXT("camera"));
		UMaterialInterface* Paint = Note && *Note ? (*Note)->GetMaterial(0) : nullptr;
		if (!Paint || !Plane)
		{
			return;
		}
		CardPaper = NewObject<UTextureRenderTarget2D>(this);
		CardPaper->RenderTargetFormat = RTF_RGBA8_SRGB;
		CardPaper->bAutoGenerateMips = true;
		CardPaper->MipsSamplerFilter = TF_Trilinear;
		CardPaper->ClearColor = FLinearColor::White;
		CardPaper->InitAutoFormat(FMath::RoundToInt(CardW * CardPx), FMath::RoundToInt(CardH * CardPx));
		CardPaper->UpdateResourceImmediate(true);
		UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(Paint, this);
		TArray<FMaterialParameterInfo> Params;
		TArray<FGuid> Ids;
		Paint->GetAllTextureParameterInfo(Params, Ids);
		for (const FMaterialParameterInfo& I : Params)
		{
			if (I.Name.ToString().Contains(TEXT("BaseColor")))
			{
				M->SetTextureParameterValueByInfo(I, CardPaper);
			}
		}
		// the plane's texture runs right and down: right is the board's x, down its -z, its face the board's +y
		const FRotator Face = FRotationMatrix::MakeFromXZ(FVector::XAxisVector, FVector::YAxisVector).Rotator();
		Card = Put(Plane, FVector(22.f, Paper + 0.05f, -31.5f), Face, FVector(CardW / 100.f, CardH / 100.f, 1.f));
		Card->SetMaterial(0, M);
		UStaticMeshComponent* P = Put(Pin, FVector(22.f, Paper - 0.3f, -31.5f + CardH * 0.5f - 0.9f), FRotator::ZeroRotator);
		Hung.Remove(Card);          // they stay when the notes are hung again
		Hung.Remove(P);
	}
	static UFont* Font = nullptr;      // a canvas wants one beside the Slate font
	if (!Font)
	{
		Font = NewObject<UFont>(GetTransientPackage());
		Font->FontCacheType = EFontCacheType::Runtime;
		Font->AddToRoot();
	}
	UCanvas* C = nullptr;
	FVector2D Size;
	FDrawToRenderTargetContext X;
	UKismetRenderingLibrary::ClearRenderTarget2D(this, CardPaper, FLinearColor(0.85f, 0.83f, 0.76f));
	UKismetRenderingLibrary::BeginDrawCanvasToRenderTarget(this, CardPaper, C, Size, X);
	if (C)
	{
		const FLinearColor Ink(0.02f, 0.02f, 0.025f), Red(0.45f, 0.02f, 0.02f);
		auto Write = [&](const FString& T, float Y, LabStyle::EWeight W, float Px, const FLinearColor& Col)
		{
			FCanvasTextItem I(FVector2D(1.2f * CardPx, Y * CardPx), FText::FromString(T), LabStyle::Font(W, Px * 0.75f), Col);
			I.Font = Font;
			C->DrawItem(I);
		};
		Write(Head, 1.2f, LabStyle::Condensed, 120.f, Red);
		FCanvasTileItem Rule(FVector2D(1.2f, 4.7f) * CardPx, FVector2D(CardW - 2.4f, 0.12f) * CardPx, Red);
		C->DrawItem(Rule);
		Write(Lines[0], 5.4f, LabStyle::SemiBold, 78.f, Ink);
		Write(Lines[1], 8.9f, LabStyle::Medium, 72.f, Ink);
		Write(Lines[2], 12.2f, LabStyle::Medium, 54.f, Ink);
	}
	UKismetRenderingLibrary::EndDrawCanvasToRenderTarget(this, X);
	CardPaper->UpdateResourceImmediate(false);      // the smaller sizes of the drawing: without them the card is white from a step away
	CardText = All;
	UE_LOG(LogTemp, Display, TEXT("[planbord] getaway card: %s"), *All);
}

void ALabPlanBoard::Begin(APlayerController* PC)
{
	if (!PC || IsViewing())
	{
		return;
	}
	Player = PC;
	SetActorTickInterval(0.f);
	bClose = false;
	CamWant = FVector(0.f, Far, 0.f);
	Cam->SetRelativeLocation(CamWant);
	// you or another player may stand between the camera and the board: not drawn while you look at it
	Hidden.Reset();
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		APawn* P = *It;
		if (P != PC->GetPawn() && !P->IsPlayerControlled())
		{
			continue;
		}
		TArray<AActor*> On;
		P->GetAttachedActors(On, true, true);
		On.Add(P);
		if (const ULabPlayerComponent* L = P->FindComponentByClass<ULabPlayerComponent>(); L && L->GetBody())
		{
			On.Add(L->GetBody());
		}
		for (AActor* A : On)
		{
			Hidden.AddUnique(A);
			PC->HiddenActors.AddUnique(A);
		}
	}
	Before = PC->GetViewTarget();
	PC->SetViewTargetWithBlend(this, 0.45f, VTBlend_EaseInOut, 2.f);
	Input = CreateWidget<ULabKeypadInput>(PC, ULabKeypadInput::StaticClass());
	Input->Board = this;
	Input->AddToViewport(20);
	FInputModeUIOnly M;
	M.SetWidgetToFocus(Input->TakeWidget());
	PC->SetInputMode(M);
	PC->SetShowMouseCursor(true);
}

void ALabPlanBoard::End()
{
	if (Input)
	{
		Input->RemoveFromParent();
		Input = nullptr;
	}
	if (APlayerController* PC = Player.Get())
	{
		for (AActor* A : Hidden)
		{
			PC->HiddenActors.Remove(A);
		}
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
		if (PC->GetPawn() && PC->GetViewTarget() == this)
		{
			PC->SetViewTargetWithBlend(Before.IsValid() ? Before.Get() : PC->GetPawn(), 0.4f, VTBlend_EaseInOut, 2.f);
		}
	}
	Hidden.Reset();
	Player = nullptr;
	SetActorTickInterval(0.25f);
}

void ALabPlanBoard::EndPlay(const EEndPlayReason::Type Reason)
{
	End();
	Super::EndPlay(Reason);
}

void ALabPlanBoard::ClickAt(const FVector2D& Screen)
{
	FVector O, D;
	APlayerController* PC = Player.Get();
	if (!PC || !PC->DeprojectScreenPositionToWorld(Screen.X, Screen.Y, O, D))
	{
		return;
	}
	bClose = !bClose;
	CamWant = FVector(0.f, Far, 0.f);
	if (bClose)
	{
		const FTransform T = Mesh->GetComponentTransform();
		O = T.InverseTransformPosition(O);
		D = T.InverseTransformVector(D);
		if (D.Y < -0.01f)
		{
			const FVector Hit = O - D * (O.Y / D.Y);
			CamWant = FVector(FMath::Clamp(Hit.X, -34.f, 34.f), Near, FMath::Clamp(Hit.Z, -31.f, 31.f));
		}
	}
}

void ALabPlanBoard::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (IsViewing())
	{
		Cam->SetRelativeLocation(FMath::VInterpTo(Cam->GetRelativeLocation(), CamWant, DeltaSeconds, 7.f));
		const APawn* P = Player->GetPawn();
		// knocked down or moved away while looking: back to yourself
		if (!P || FVector::Dist(P->GetActorLocation(), GetActorLocation()) > 500.f)
		{
			End();
		}
	}
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const ALabHeistState* HS = ALabHeistState::Get(GetWorld());
	const int32 Num = HS ? HS->Notes.Num() : 0;
	if (Num < Shown)
	{
		for (UStaticMeshComponent* C : Hung)
		{
			C->DestroyComponent();
		}
		Hung.Reset();
		Taken.Reset();
		Pins.Reset();
		Shown = 0;
	}
	for (; Shown < Num; ++Shown)
	{
		Hang(HS->Notes[Shown]);
	}
	if (HS && GetWorld()->GetTimeSeconds() > NextCard)
	{
		NextCard = GetWorld()->GetTimeSeconds() + 0.5f;
		DrawGetaway(HS);
	}
}
