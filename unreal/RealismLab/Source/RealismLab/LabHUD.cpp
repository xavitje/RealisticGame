#include "LabHUD.h"

#include "Engine/Canvas.h"
#include "Blueprint/UserWidget.h"
#include "LabMenuWidget.h"
#include "LabSettings.h"
#include "LabShop.h"
#include "LabKeypadWidget.h"
#include "LabKeypadView.h"
#include "LabKeypadInput.h"
#include "LabPlanBoard.h"
#include "MuseumDoor.h"
#include "LabHeist.h"
#include "LabCar.h"
#include "GameFramework/Character.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/SlateRenderer.h"
#include "Fonts/FontMeasure.h"
#include "ContentStreaming.h"
#include "GameFramework/Pawn.h"
#include "LabCombatComponent.h"
#include "LabPlayerComponent.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "CanvasItem.h"
#include "Engine/Texture2D.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "WorldPartition/WorldPartitionSubsystem.h"
#include "EngineUtils.h"

namespace
{
	// the HUD's colours: the menus' (LabStyle) plus red for danger and blue for the crew and the police; linear values
	const FLinearColor HudText = LabStyle::Text, HudDim = LabStyle::Dim, HudAmber = LabStyle::Accent;
	const FLinearColor HudRed(0.78f, 0.065f, 0.028f);            // #E5482F
	const FLinearColor HudBlue(0.078f, 0.275f, 0.807f);          // #4F8FE8
	const FLinearColor HudPanel(0.004f, 0.005f, 0.004f, 0.80f);

	// FCanvasTextItem draws nothing without a UFont, and LabStyle's fonts are loose .ttf files: an empty runtime font gets it
	// past that check, the glyphs still come from the FSlateFontInfo
	const UFont* CanvasFont()
	{
		static UFont* F = nullptr;
		if (!F)
		{
			F = NewObject<UFont>(GetTransientPackage());
			F->FontCacheType = EFontCacheType::Runtime;
			F->AddToRoot();
		}
		return F;
	}
}

// sizes are in pixels on a 1080 high screen (as in the mockups); a Slate font size is in points (x 0.75)
FVector2D ALabHUD::TextSize(const FString& T, int32 Weight, float Size) const
{
	const FVector2D R(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(T, LabStyle::Font((LabStyle::EWeight)Weight, Size * 0.75f * Px)));
	return R;
}

void ALabHUD::Txt(const FString& T, float X, float Y, int32 Weight, float Size, const FLinearColor& C, bool bShadow)
{
	FCanvasTextItem Item(FVector2D(X, Y), FText::FromString(T), LabStyle::Font((LabStyle::EWeight)Weight, Size * 0.75f * Px), C);
	Item.Font = CanvasFont();
	if (bShadow)
	{
		Item.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.7f));
	}
	Canvas->DrawItem(Item);
}

float ALabHUD::KeyCapWidth(const FString& Key, float H) const
{
	return FMath::Max(H, TextSize(Key.ToUpper(), LabStyle::Condensed, H / Px * 0.56f).X + H * 0.5f);
}

float ALabHUD::KeyCap(const FString& Key, float X, float Y, float H, const FLinearColor& C, bool bBox)
{
	const FString T = Key.ToUpper();
	const float FS = H / Px * 0.56f, W = KeyCapWidth(Key, H), B = FMath::Max(1.f, 2.f * Px);
	const FVector2D TS = TextSize(T, LabStyle::Condensed, FS);
	if (bBox)
	{
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.55f), X, Y, W, H);
		DrawRect(C, X, Y, W, B);
		DrawRect(C, X, Y + H - B, W, B);
		DrawRect(C, X, Y, B, H);
		DrawRect(C, X + W - B, Y, B, H);
	}
	Txt(T, X + (W - TS.X) * 0.5f, Y + (H - TS.Y) * 0.5f, LabStyle::Condensed, FS, C);
	return W;
}

void ALabHUD::Arc(const FVector2D& C, float R, float A0, float A1, float Thick, const FLinearColor& Col)
{
	// degrees, 0 = up, clockwise; short straight pieces
	const int32 N = FMath::Max(1, FMath::CeilToInt((A1 - A0) / 4.f));
	auto At = [&](float A) { const float Rad = FMath::DegreesToRadians(A); return C + FVector2D(FMath::Sin(Rad), -FMath::Cos(Rad)) * R; };
	for (int32 i = 0; i < N; ++i)
	{
		FCanvasLineItem Line(At(A0 + (A1 - A0) * i / N), At(A0 + (A1 - A0) * (i + 1) / N));
		Line.LineThickness = Thick;
		Line.SetColor(Col);
		Canvas->DrawItem(Line);
	}
}

void ALabHUD::Icon(int32 Kind, float X, float Y, float S, const FLinearColor& C)
{
	if (Kind == 0)          // padlock
	{
		DrawRect(C, X + 0.2f * S, Y + 0.45f * S, 0.6f * S, 0.47f * S);
		Arc(FVector2D(X + 0.5f * S, Y + 0.45f * S), 0.2f * S, -90.f, 90.f, 0.1f * S, C);
	}
	else if (Kind == 1)     // bag
	{
		DrawRect(C, X + 0.1f * S, Y + 0.38f * S, 0.8f * S, 0.5f * S);
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.6f), X + 0.1f * S, Y + 0.56f * S, 0.8f * S, 0.06f * S);
		Arc(FVector2D(X + 0.5f * S, Y + 0.38f * S), 0.2f * S, -90.f, 90.f, 0.09f * S, C);
	}
	else                    // microphone
	{
		DrawRect(C, X + 0.38f * S, Y + 0.08f * S, 0.24f * S, 0.5f * S);
		Arc(FVector2D(X + 0.5f * S, Y + 0.45f * S), 0.3f * S, 90.f, 270.f, 0.08f * S, C);
		DrawRect(C, X + 0.46f * S, Y + 0.75f * S, 0.08f * S, 0.17f * S);
	}
}

void ALabHUD::PromptRow(const TArray<FString>& Segs, float CX, float Y, float Progress, const FString& KeyHint)
{
	// one dark row of actions: "E: open door" becomes the key in a box and the words; a line without a key is something
	// you cannot do now ("Keycard needed (level 2)"): a padlock and red. Progress 0..1: a ring round the first key fills
	struct FSeg { FString Key, Label; float W; };
	TArray<FSeg> Row;
	const float H = 56.f * Px, KH = 38.f * Px;
	float Total = 0.f;
	for (const FString& Raw : Segs)
	{
		FSeg S;
		FString Pre, Post;
		if (Raw.TrimStart().Split(TEXT(": "), &Pre, &Post) && (Pre == KeyHint || (Pre.Len() <= 6 && !Pre.Contains(TEXT(" ")))))
		{
			S.Key = Pre;
			S.Label = Post;
		}
		else
		{
			S.Label = Raw.TrimStart();
		}
		S.W = (S.Key.IsEmpty() ? 26.f * Px : KeyCapWidth(S.Key, KH)) + TextSize(S.Label, LabStyle::Medium, 25.f).X + 44.f * Px;
		Total += S.W + (Row.Num() ? 8.f * Px : 0.f);
		Row.Add(S);
	}
	float X = CX - Total * 0.5f;
	for (int32 i = 0; i < Row.Num(); ++i)
	{
		const FSeg& S = Row[i];
		const bool bNo = S.Key.IsEmpty();
		DrawRect(HudPanel, X, Y, S.W, H);
		DrawRect(bNo ? HudRed : HudAmber, X, Y, 3.f * Px, H);
		float TX = X + 14.f * Px;
		if (bNo)
		{
			Icon(0, TX, Y + (H - 26.f * Px) * 0.5f, 26.f * Px, HudRed);
			TX += 26.f * Px;
		}
		else
		{
			const float KW = KeyCapWidth(S.Key, KH);
			const bool bHold = i == 0 && Progress >= 0.f, bRing = bHold && KW <= KH + 1.f;      // "Enter" does not fit in the ring
			KeyCap(S.Key, TX, Y + (H - KH) * 0.5f, KH, HudText, !bRing);
			if (bRing)
			{
				const FVector2D Mid(TX + KW * 0.5f, Y + H * 0.5f);
				Arc(Mid, 23.f * Px, 0.f, 360.f, 3.f * Px, FLinearColor(0.84f, 0.83f, 0.79f, 0.25f));
				Arc(Mid, 23.f * Px, 0.f, 360.f * FMath::Clamp(Progress, 0.f, 1.f), 4.f * Px, HudAmber);
			}
			else if (bHold)
			{
				DrawRect(HudAmber, X, Y + H - 4.f * Px, S.W * FMath::Clamp(Progress, 0.f, 1.f), 4.f * Px);
			}
			TX += KW;
		}
		const FVector2D LS = TextSize(S.Label, LabStyle::Medium, 25.f);
		Txt(S.Label, TX + 14.f * Px, Y + (H - LS.Y) * 0.5f, LabStyle::Medium, 25.f, bNo ? FLinearColor(0.88f, 0.45f, 0.38f) : HudText);
		X += S.W + 8.f * Px;
	}
}

void ALabHUD::BeginPlay()
{
	Super::BeginPlay();
	APlayerController* PC = GetOwningPlayerController();
	if (!PC || !PC->IsLocalController())
	{
		return;
	}
	FLabSettings::ApplyLive();        // the saved settings (graphics, sound, colour, ...) from the start
	StartMenu = CreateWidget<ULabMenuWidget>(PC, ULabMenuWidget::StaticClass());
	StartMenu->Setup(ELabMenu::Start);
	PauseMenu = CreateWidget<ULabMenuWidget>(PC, ULabMenuWidget::StaticClass());
	PauseMenu->Setup(ELabMenu::Pause);
	// the start menu at launch; not after "Online hosten" (?LabNoMenu), not for a joining player, not in test runs
	const bool bTest = FParse::Param(FCommandLine::Get(), TEXT("LabNoMenu")) || FCommandLine::Get() && FCString::Strifind(FCommandLine::Get(), TEXT("-LabShot="));
	if (GetWorld()->GetNetMode() != NM_Client && !GetWorld()->URL.HasOption(TEXT("LabNoMenu")) && (!bTest || FParse::Param(FCommandLine::Get(), TEXT("LabMenu"))))
	{
		StartMenu->Open();
	}
	if (FParse::Param(FCommandLine::Get(), TEXT("LabPauseMenu")))
	{
		PauseMenu->Open();        // test: screenshot of the pause menu
		if (FParse::Param(FCommandLine::Get(), TEXT("LabSettings")))
		{
			PauseMenu->OpenSettings();      // test: -LabSettingsTab=<0..5>
		}
	}
	OpenPanel(FParse::Param(FCommandLine::Get(), TEXT("LabMap")) ? EPanel::Map : EPanel::None);         // test: screenshot of the whole map
	FParse::Value(FCommandLine::Get(), TEXT("LabMapZoom="), MapScale);  // test: 1-12
}

void ALabHUD::TogglePause()
{
	if (!PauseMenu || (StartMenu && StartMenu->IsOpen()))
	{
		return;
	}
	OpenPanel(EPanel::None);
	PauseMenu->IsOpen() ? PauseMenu->Close() : PauseMenu->Open();
}

bool ALabHUD::WorldReady(const UWorld* World)
{
	if (!World)
	{
		return false;
	}
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		const APlayerController* PC = It->Get();
		if (PC && PC->IsLocalController())
		{
			if (const ALabHUD* H = Cast<ALabHUD>(PC->GetHUD()))
			{
				return H->bWorldReady;
			}
		}
	}
	const UWorldPartitionSubsystem* WP = World->GetSubsystem<UWorldPartitionSubsystem>();
	return !WP || WP->IsStreamingCompleted();
}

void ALabHUD::DrawLoading(int32 Wanting, bool bStreamed, double Now)
{
	// Rafi 14-12, after GTA V / RDR2: a picture from the game over the whole screen, the title, a thin progress bar and
	// changing tips about the controls. Shortcut: the bar is an estimate (time, then what is still wanted), not a byte count
	if (!LoadTex)
	{
		LoadTex = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Lab/UI/T_Laadscherm.T_Laadscherm"));
	}
	const float SW = Canvas->ClipX, SH = Canvas->ClipY;
	DrawRect(FLinearColor(0.f, 0.f, 0.f, 1.f), 0, 0, SW, SH);
	if (LoadTex)
	{
		// cover the screen, keep the picture's aspect (crop what sticks out)
		const float TA = float(LoadTex->GetSizeX()) / FMath::Max(1, LoadTex->GetSizeY()), SA = SW / FMath::Max(1.f, SH);
		float U0 = 0.f, V0 = 0.f, UL = 1.f, VL = 1.f;
		if (SA > TA) { VL = TA / SA; V0 = (1.f - VL) * 0.5f; } else { UL = SA / TA; U0 = (1.f - UL) * 0.5f; }
		DrawTexture(LoadTex, 0, 0, SW, SH, U0, V0, UL, VL, FLinearColor(1.f, 1.f, 1.f, 1.f), BLEND_Opaque);
	}
	// a dark band at the bottom for the text (a few steps of rising alpha)
	for (int32 i = 0; i < 32; ++i)
	{
		const float Y0 = SH * (0.58f + 0.0125f * i);
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.028f), 0, Y0, SW, SH - Y0);
	}
	const float S = SH / 1080.f;
	const float X = 90.f * S;
	// the menus' own fonts (LabStyle), sharp at any size, instead of the engine's scaled bitmap font
	auto Text = [&](const FString& T, LabStyle::EWeight Wt, float Size, const FLinearColor& Col, float Y)
	{
		FCanvasTextItem Item(FVector2D(X, Y), FText::FromString(T), LabStyle::Font(Wt, Size * S), Col);
		Item.Font = CanvasFont();
		Item.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.6f));
		Canvas->DrawItem(Item);
	};
	Text(TEXT("THE LONG WAY OUT"), LabStyle::Condensed, 64.f, LabStyle::Text, SH - 265.f * S);
	Text(FLabSettings::L(TEXT("Loading the district"), TEXT("De wijk laden")) + (bStreamed ? TEXT("") : TEXT(" ...")),
	     LabStyle::Medium, 22.f, LabStyle::Dim, SH - 170.f * S);
	static const TCHAR* const TipsEn[] = {
		TEXT("V switches between first and third person."),
		TEXT("M opens the map. Click a place and the route shows on the small map."),
		TEXT("By day a drawn weapon gets you a warning first. Put it away within 8 seconds."),
		TEXT("1 rifle, 2 pistol, 3 torch, X puts it away. Left mouse turns the torch on or off."),
		TEXT("Right mouse aims. With the torch it points the beam ahead."),
		TEXT("Guards notice you faster in the light. Stay in the shadows at night."),
		TEXT("Come up behind a guard unseen to take him down."),
		TEXT("F lifts a body. Hide them: a guard who finds a colleague raises the alarm."), TEXT("Q takes cover, G whistles to lure a guard.")};
	static const TCHAR* const TipsNl[] = {
		TEXT("V wisselt tussen first en third person."),
		TEXT("M opent de kaart. Klik een plek aan en de route staat op de kleine kaart."),
		TEXT("Overdag krijg je met een getrokken wapen eerst een waarschuwing. Stop het binnen 8 seconden weg."),
		TEXT("1 geweer, 2 pistool, 3 zaklamp, X stopt het weg. Linkermuis zet de zaklamp aan of uit."),
		TEXT("Rechtermuis richt. Met de zaklamp schijn je dan recht vooruit."),
		TEXT("Bewakers zien je sneller in het licht. Blijf 's nachts in de schaduw."),
		TEXT("Kom ongezien achter een bewaker om hem uit te schakelen."),
		TEXT("F tilt een lichaam op. Verstop ze: een bewaker die een collega vindt, slaat alarm."), TEXT("Q zoekt dekking, G fluit om een bewaker te lokken.")};
	const int32 Tip = int32(Now / 7.0) % UE_ARRAY_COUNT(TipsEn);
	Text(FLabSettings::L(TipsEn[Tip], TipsNl[Tip]), LabStyle::Regular, 24.f, LabStyle::Text, SH - 125.f * S);
	// the bar: half by time (a slow approach), the rest once streaming is quiet; never full before the world is
	const float P = FMath::Min(0.9f, 0.85f * float(1.0 - FMath::Exp(-Now / 30.0)) + (bStreamed && Wanting == 0 ? 0.05f : 0.f));
	const float BW = SW - 2.f * X, BY = SH - 70.f * S, BH = FMath::Max(2.f, 4.f * S);
	DrawRect(FLinearColor(1.f, 1.f, 1.f, 0.18f), X, BY, BW, BH);
	DrawRect(LabStyle::Accent, X, BY, BW * P, BH);
}

void ALabHUD::DrawHUD()
{
	Super::DrawHUD();
	if (Canvas && !bWorldReady)
	{
		// Rafi 30-11: "ik heb het idee dat soms niet alles goed inlaadt": a dark cover until the meshes and textures of
		// what the camera sees have streamed in (nothing wanted for 2 s), at most 45 s
		// Rafi 14-12: the cover also waits for World Partition round the player (he sank through a street that was not
		// there yet), and for a -LabTeleport (20 s) to have happened; at most 120 s
		const double Now = GetWorld()->GetRealTimeSeconds();
		const int32 Wanting = IStreamingManager::Get().GetNumWantingResources();
		const UWorldPartitionSubsystem* WP = GetWorld()->GetSubsystem<UWorldPartitionSubsystem>();
		const bool bStreamed = !WP || WP->IsStreamingCompleted();
		if (Wanting > 0 || !bStreamed)
		{
			QuietSince = Now;
		}
		const double MinTime = FParse::Param(FCommandLine::Get(), TEXT("LabTeleport")) || FCString::Strifind(FCommandLine::Get(), TEXT("LabTeleport=")) ? 24.0 : 6.0;
		bWorldReady = (Now - QuietSince > 2.0 && Now > MinTime) || Now > 120.0;
		DrawLoading(Wanting, bStreamed, Now);
		return;
	}
	if ((StartMenu && StartMenu->IsOpen()) || (PauseMenu && PauseMenu->IsOpen()))
	{
		return;       // no crosshair over a menu
	}
	const APawn* P = GetOwningPawn();
	const ULabPlayerComponent* L = P ? P->FindComponentByClass<ULabPlayerComponent>() : nullptr;
	static bool bLogged = false;
	if (!bLogged)
	{
		bLogged = true;
		UE_LOG(LogTemp, Warning, TEXT("[lab] HUD drawing (pawn %s, player component %d)"), P ? *P->GetName() : TEXT("-"), L != nullptr);
	}
	if (!Canvas)
	{
		return;
	}
	// ---- Rafi 16-12: the whole ingame HUD redrawn in the menus' own look (Barlow, dark panels, amber, keys in a box);
	// nothing stays on screen that does not matter right now. Mockups: project files ui_redesign/hud_01..10.
	Px = Canvas->ClipY / 1080.f;
	const float SW = Canvas->ClipX, SH = Canvas->ClipY;
	const double Now = GetWorld()->GetRealTimeSeconds();
	APlayerController* PC = GetOwningPlayerController();
	const ALabCar* Car = Cast<ALabCar>(P ? P->GetAttachParentActor() : nullptr);      // the driver stays the pawn, riding along hidden
	const APawn* Me = P;
	const ULabCombatComponent* K = Me ? Me->FindComponentByClass<ULabCombatComponent>() : nullptr;
	const ALabHeistState* HS = ALabHeistState::Get(GetWorld());
	// Rafi 2-12 settings: HUD Full (0) / Minimal (1) / Off (2)
	const int32 Hud = FLabSettings::GetInt(TEXT("hud"));
	auto Fade = [](const FLinearColor& C, float A) { return FLinearColor(C.R, C.G, C.B, C.A * A); };
	auto Upper = [](const FString& S) { return FText::FromString(S).ToUpper().ToString(); };      // FString::ToUpper leaves é alone
	auto Euro = [](int32 V)
	{
		FString Num = FString::FromInt(V);
		for (int32 i = Num.Len() - 3; i > 0; i -= 3)
		{
			Num.InsertAt(i, TEXT("."));
		}
		return FString(TEXT("€ ")) + Num;
	};
	while (Toasts.Num() && Toasts[0].Until < Now)
	{
		Toasts.RemoveAt(0);
	}
	if (K && K->GetHurt() > 0.f)
	{
		// hit: a red edge that fades in about a second
		const FLinearColor Red(0.6f, 0.f, 0.f, 0.35f * K->GetHurt());
		const float E = SH * 0.06f;
		DrawRect(Red, 0, 0, SW, E);
		DrawRect(Red, 0, SH - E, SW, E);
		DrawRect(Red, 0, E, E, SH - 2 * E);
		DrawRect(Red, SW - E, E, E, SH - 2 * E);
	}
	// the crew: the other players by their game name (Rafi 16-12: not the character's name), red when down
	auto DrawTeam = [&]()
	{
		const AGameStateBase* GS = GetWorld()->GetGameState();
		const APlayerState* MyPS = PC ? PC->PlayerState : nullptr;
		TArray<const APlayerState*> Others;
		for (const APlayerState* PS : GS ? GS->PlayerArray : TArray<TObjectPtr<APlayerState>>())
		{
			if (PS && PS != MyPS && !PS->IsABot())
			{
				Others.Add(PS);
			}
		}
		if (!Others.Num())
		{
			return;
		}
		const float RowH = 29.f * Px, X = 18.f * Px, H = Others.Num() * RowH + 16.f * Px, Y = SH - 18.f * Px - H;
		float W = 0.f;
		TArray<FString> Notes;
		for (const APlayerState* PS : Others)
		{
			const APawn* Pawn = PS->GetPawn();
			const ULabCombatComponent* OC = Pawn ? Pawn->FindComponentByClass<ULabCombatComponent>() : nullptr;
			Notes.Add(OC && OC->IsDown() && Me ? FString::Printf(TEXT("%s · %d m"), *FLabSettings::L(TEXT("down"), TEXT("neer")), FMath::RoundToInt(FVector::Dist(OC->GetDownLocation(), Me->GetActorLocation()) / 100.f)) : FString());
			W = FMath::Max(W, TextSize(PS->GetPlayerName(), LabStyle::Medium, 19.f).X + (Notes.Last().IsEmpty() ? 0.f : TextSize(Notes.Last(), LabStyle::Regular, 16.f).X + 10.f * Px) + 62.f * Px);
		}
		DrawRect(FLinearColor(0.004f, 0.005f, 0.004f, 0.6f), X, Y, W + 28.f * Px, H);
		for (int32 i = 0; i < Others.Num(); ++i)
		{
			const APawn* Pawn = Others[i]->GetPawn();
			const ULabPlayerComponent* OL = Pawn ? Pawn->FindComponentByClass<ULabPlayerComponent>() : nullptr;
			const bool bDown = !Notes[i].IsEmpty();
			const float RY = Y + 8.f * Px + i * RowH;
			const float D = 10.f * Px;
			DrawRect(bDown ? HudRed : HudBlue, X + 12.f * Px, RY + (RowH - D) * 0.5f, D, D);
			const FString Name = Others[i]->GetPlayerName();
			float TX = X + 32.f * Px;
			Txt(Name, TX, RY + 2.f * Px, LabStyle::Medium, 19.f, bDown ? FLinearColor(0.88f, 0.45f, 0.38f) : HudText);
			TX += TextSize(Name, LabStyle::Medium, 19.f).X + 8.f * Px;
			// shortcut: no voice chat in the game yet (settings: "voice" is marked later); set this from the talker state when it is there
			const bool bTalking = false;
			if (bTalking)
			{
				Icon(2, TX, RY + 4.f * Px, 20.f * Px, HudAmber);
				TX += 24.f * Px;
			}
			if (OL && OL->GetCarried())
			{
				Icon(1, TX, RY + 4.f * Px, 20.f * Px, HudAmber);
				TX += 24.f * Px;
			}
			if (bDown)
			{
				Txt(Notes[i], TX, RY + 5.f * Px, LabStyle::Regular, 16.f, HudDim);
			}
		}
	};
	// short messages top right, newest on top (4 s each), and what somebody says as a subtitle
	auto DrawMessages = [&]()
	{
		float Y = 126.f * Px;       // under the clock and the money
		for (int32 i = Toasts.Num() - 1, Row = 0; i >= 0 && Row < 4; --i, ++Row)
		{
			const FLabToast& T = Toasts[i];
			const float A = FMath::Clamp(float(T.Until - Now) / 0.4f, 0.f, 1.f) * (Row == 0 ? 1.f : 0.55f);
			const bool bHead = !T.Head.IsEmpty();
			const FVector2D BS = TextSize(T.Body, LabStyle::Medium, 22.f);
			const float W = FMath::Max(330.f * Px, FMath::Max(BS.X, bHead ? TextSize(Upper(T.Head), LabStyle::Medium, 14.f).X : 0.f) + 40.f * Px);
			const float H = (bHead ? 62.f : 46.f) * Px, X = SW - 24.f * Px - W;
			const FLinearColor Acc = T.bAlert ? HudRed : HudAmber;
			DrawRect(Fade(HudPanel, A), X, Y, W, H);
			DrawRect(Fade(Acc, A), X + W - 3.f * Px, Y, 3.f * Px, H);
			if (bHead)
			{
				Txt(Upper(T.Head), X + 18.f * Px, Y + 9.f * Px, LabStyle::Medium, 14.f, Fade(Acc, A));
			}
			Txt(T.Body, X + 18.f * Px, Y + (bHead ? 28.f : 9.f) * Px, LabStyle::Medium, 22.f, Fade(HudText, A));
			Y += H + 8.f * Px;
		}
		if (Now < SubUntil && !SubLine.IsEmpty())
		{
			const FString Who = Upper(SubSpeaker);
			const FVector2D WS = TextSize(Who, LabStyle::SemiBold, 16.f), LS = TextSize(SubLine, LabStyle::Regular, 26.f);
			const float W = WS.X + LS.X + 56.f * Px, H = 52.f * Px, X = (SW - W) * 0.5f, SY = SH - 172.f * Px;
			DrawRect(FLinearColor(0.002f, 0.002f, 0.002f, 0.72f), X, SY, W, H);
			Txt(Who, X + 22.f * Px, SY + (H - WS.Y) * 0.5f + 2.f * Px, LabStyle::SemiBold, 16.f, HudAmber);
			Txt(SubLine, X + 34.f * Px + WS.X, SY + (H - LS.Y) * 0.5f, LabStyle::Regular, 26.f, HudText);
		}
	};
	if (K && K->IsDown())
	{
		OpenPanel(EPanel::None);      // it takes the keyboard, and Enter starts over
		// down: who of the crew is nearest, and Enter held for a second starts over (so never by accident)
		DrawRect(FLinearColor(0.02f, 0.f, 0.f, 0.62f), 0, 0, SW, SH);
		const FString Title = bCaught ? FLabSettings::L(TEXT("CAUGHT BY THE POLICE"), TEXT("GEPAKT DOOR DE POLITIE")) : K->IsBeingRevived() ? FLabSettings::L(TEXT("BEING HELPED UP"), TEXT("JE WORDT GEHOLPEN")) : FLabSettings::L(TEXT("DOWN"), TEXT("NEERGESCHOTEN"));
		const float TSz = bCaught ? 84.f : 110.f;
		const FVector2D TS = TextSize(Title, LabStyle::Condensed, TSz);
		Txt(Title, (SW - TS.X) * 0.5f, SH * 0.37f, LabStyle::Condensed, TSz, bCaught ? HudBlue : HudRed, true);
		FString Closest;
		float Best = 1.e9f;
		for (TActorIterator<APawn> It(GetWorld()); It; ++It)
		{
			const ULabCombatComponent* OC = It->FindComponentByClass<ULabCombatComponent>();
			const float D = FVector::Dist(It->GetActorLocation(), K->GetDownLocation());
			if (*It != Me && It->IsPlayerControlled() && It->GetPlayerState() && OC && !OC->IsDown() && D < Best)
			{
				Best = D;
				Closest = FString::Printf(TEXT("%s %s · %d m"), *It->GetPlayerState()->GetPlayerName(), *FLabSettings::L(TEXT("can help you up"), TEXT("kan je helpen")), FMath::RoundToInt(D / 100.f));
			}
		}
		if (!Closest.IsEmpty())
		{
			const FVector2D NS = TextSize(Closest, LabStyle::Regular, 28.f);
			Txt(Closest, (SW - NS.X) * 0.5f, SH * 0.37f + TS.Y + 14.f * Px, LabStyle::Regular, 28.f, HudText, true);
		}
		const float Held = PC ? PC->GetInputKeyTimeDown(EKeys::Enter) : 0.f;
		PromptRow({TEXT("Enter: ") + FLabSettings::L(TEXT("start over"), TEXT("opnieuw beginnen")) + TEXT("  (") + FLabSettings::L(TEXT("hold"), TEXT("ingedrukt houden")) + TEXT(")")}, SW * 0.5f, SH * 0.37f + TS.Y + 78.f * Px, FMath::Clamp(Held, 0.f, 1.f), TEXT("Enter"));
		DrawTeam();
		return;
	}
	bCaught = false;
	const AActor* View = PC ? PC->GetViewTarget() : nullptr;
	if (KeypadView && !KeypadView->IsActorBeingDestroyed() && View == KeypadView)
	{
		// at a keypad the rest of the HUD is off: what you typed so far, the code from a note you read, and the keys
		const FString& Typed = KeypadView->GetShown();
		const int32 Ans = KeypadView->GetAnswer();
		const float W = 470.f * Px, H = (NotedCode.IsEmpty() ? 250.f : 318.f) * Px, X = SW - 120.f * Px - W, Y = SH * 0.5f - H * 0.5f;
		DrawRect(HudPanel, X, Y, W, H);
		Txt(FLabSettings::L(TEXT("DOOR"), TEXT("DEUR")), X + 34.f * Px, Y + 30.f * Px, LabStyle::Medium, 15.f, HudAmber);
		Txt(FLabSettings::L(TEXT("Code lock"), TEXT("Cijferslot")), X + 34.f * Px, Y + 50.f * Px, LabStyle::Condensed, 44.f, HudText);
		const FLinearColor Good(0.21f, 0.57f, 0.19f);
		for (int32 i = 0; i < 4; ++i)
		{
			const float BX = X + 34.f * Px + i * 86.f * Px, BY = Y + 122.f * Px, BW = 74.f * Px, BH = 92.f * Px, B = 2.f * Px;
			const FLinearColor C = Ans > 0 ? Good : Ans < 0 ? HudRed : i == Typed.Len() ? HudAmber : FLinearColor(0.84f, 0.83f, 0.79f, 0.25f);
			DrawRect(C, BX, BY, BW, B); DrawRect(C, BX, BY + BH - B, BW, B); DrawRect(C, BX, BY, B, BH); DrawRect(C, BX + BW - B, BY, B, BH);
			if (i < Typed.Len())
			{
				const FString Dg = Typed.Mid(i, 1);
				const FVector2D DS = TextSize(Dg, LabStyle::Condensed, 64.f);
				Txt(Dg, BX + (BW - DS.X) * 0.5f, BY + (BH - DS.Y) * 0.5f, LabStyle::Condensed, 64.f, Ans > 0 ? Good : Ans < 0 ? HudRed : HudText);
			}
		}
		if (!NotedCode.IsEmpty())
		{
			DrawRect(FLinearColor(0.84f, 0.83f, 0.79f, 0.16f), X + 34.f * Px, Y + 238.f * Px, W - 68.f * Px, 1.f);
			const FString Lbl = FLabSettings::L(TEXT("From the note:"), TEXT("Van het briefje:"));
			Txt(Lbl, X + 34.f * Px, Y + 262.f * Px, LabStyle::Regular, 19.f, HudDim);
			Txt(NotedCode, X + 46.f * Px + TextSize(Lbl, LabStyle::Regular, 19.f).X, Y + 257.f * Px, LabStyle::Condensed, 28.f, HudText);
		}
		PromptRow({TEXT("0-9: ") + FLabSettings::L(TEXT("type"), TEXT("typen")), TEXT("*: ") + FLabSettings::L(TEXT("clear"), TEXT("wissen")), TEXT("#: ") + FLabSettings::L(TEXT("send"), TEXT("bevestigen")), TEXT("Esc: ") + FLabSettings::L(TEXT("back"), TEXT("terug"))},
			SW * 0.5f, SH - 92.f * Px, -1.f, FString());
		DrawMessages();
		return;
	}
	const bool bBoard = View && View->IsA<ALabPlanBoard>();
	// what E does here, just under the crosshair's height (Rafi 1-12): the key in a box, as in the menus
	if (L && !Car && !bBoard && Panel == EPanel::None)
	{
		// five times a second is plenty (it looks through every actor near you)
		if (Now >= NextPromptAt)
		{
			NextPromptAt = Now + 0.2;
			CachedPrompt = L->GetInteractPrompt();
		}
		const bool bCarried = L->GetCarried() != nullptr;
		if (bCarried != bWasCarried)
		{
			bWasCarried = bCarried;
			CarriedSince = Now;
		}
		const FString UseKey = FLabSettings::KeyText(FLabSettings::Key(TEXT("k_use")));
		FString Prompt = CachedPrompt;
		// Rafi 16-12: "E: put bag down" stayed on screen for as long as you carried the bag: now only the first 4 seconds
		if (Prompt == UseKey + TEXT(": ") + FLabSettings::L(TEXT("put bag down"), TEXT("tas neerzetten")) && Now - CarriedSince > 4.0)
		{
			Prompt.Empty();
		}
		const float Prog = L->GetActionProgress();
		if (Prog >= 0.f)
		{
			Prompt = HoldLabel;       // busy (taking loot, picking a lock): the same line, the ring round the key fills
		}
		else
		{
			HoldLabel = Prompt.IsEmpty() ? UseKey + TEXT(": ...") : Prompt;
		}
		if (!Prompt.IsEmpty())
		{
			TArray<FString> Segs;
			Prompt.ParseIntoArray(Segs, TEXT("    "));
			PromptRow(Segs, SW * 0.5f, SH * 0.62f, Prog, UseKey);
		}
	}
	if (Hud != 2 && L)
	{
		// how close a guard or camera is to spotting you: an arc round the middle of the screen, towards who it is,
		// filling white -> amber -> red
		const float S = L->GetSeen();
		if (S > 0.02f && Me)
		{
			// shortcut: the server only sends how much, not who; the nearest guard on his feet within 60 m is taken as the one
			// looking (else a camera: the arc sits at the top). Send the watcher along when that is wrong too often
			const APawn* Who = nullptr;
			float Best = 6000.f;
			for (TActorIterator<APawn> It(GetWorld()); It; ++It)
			{
				const ULabCombatComponent* GK = It->FindComponentByClass<ULabCombatComponent>();
				const float D = FVector::Dist(It->GetActorLocation(), Me->GetActorLocation());
				if (It->Tags.Contains(FName("lab_guard")) && GK && !GK->IsDown() && D < Best)
				{
					Best = D;
					Who = *It;
				}
			}
			float Ang = 0.f;
			if (Who && PC && !L->IsSeenByCamera())
			{
				const FVector Rel = FRotator(0.f, PC->GetControlRotation().Yaw, 0.f).UnrotateVector(Who->GetActorLocation() - Me->GetActorLocation());
				Ang = FMath::RadiansToDegrees(FMath::Atan2(Rel.Y, Rel.X));
			}
			const FLinearColor Col = S < 0.5f ? FMath::Lerp(HudText, HudAmber, S * 2.f) : FMath::Lerp(HudAmber, HudRed, (S - 0.5f) * 2.f);
			const FVector2D Mid(SW * 0.5f, SH * 0.5f);
			Arc(Mid, 120.f * Px, Ang - 32.f, Ang + 32.f, 11.f * Px, FLinearColor(0.f, 0.f, 0.f, 0.5f));
			Arc(Mid, 120.f * Px, Ang - 32.f, Ang + 32.f, 5.f * Px, FLinearColor(0.84f, 0.83f, 0.79f, 0.3f));
			Arc(Mid, 120.f * Px, Ang - 32.f * S, Ang + 32.f * S, 7.f * Px, Col);
			const bool bDay = HS && !HS->bMuseumClosed;      // by day being seen is fine: say what is wrong (heist thread, 16-12)
			const FString T = Upper(bDay && L->GetCarried() ? FLabSettings::L(TEXT("a guard sees your bag"), TEXT("een bewaker ziet je tas"))
				: bDay && (L->GetGearInHand() == 0 || L->GetGearInHand() == 1) ? FLabSettings::L(TEXT("a guard sees your weapon"), TEXT("een bewaker ziet je wapen"))
				: L->IsSeenByCamera() ? FLabSettings::L(TEXT("a camera is filming you"), TEXT("een camera filmt je"))
				: S < 0.6f ? FLabSettings::L(TEXT("a guard noticed something"), TEXT("een bewaker merkt iets"))
				: FLabSettings::L(TEXT("a guard sees you"), TEXT("een bewaker ziet je")));
			const FVector2D TS = TextSize(T, LabStyle::SemiBold, 17.f);
			DrawRect(FLinearColor(0.002f, 0.002f, 0.002f, 0.7f), (SW - TS.X) * 0.5f - 14.f * Px, SH * 0.5f - 184.f * Px, TS.X + 28.f * Px, TS.Y + 12.f * Px);
			Txt(T, (SW - TS.X) * 0.5f, SH * 0.5f - 178.f * Px, LabStyle::SemiBold, 17.f, HudText);      // the arc has the colour
		}
	}
	if (Hud != 2)
	{
		// top right: the game clock and whether the museum is open (Rafi 13-12), fps and ping small under it
		const float Right = SW - 24.f * Px;
		float ChipLeft = Right;
		if (HS)
		{
			const FString Clock = FString::Printf(TEXT("%02d:%02d"), (int32)HS->Hour, (int32)(FMath::Frac(HS->Hour) * 60.f));
			const FString State = Upper(HS->bMuseumClosed ? FLabSettings::L(TEXT("museum closed"), TEXT("museum dicht")) : FLabSettings::L(TEXT("museum open"), TEXT("museum open")));
			const FVector2D CS = TextSize(Clock, LabStyle::Condensed, 30.f), StS = TextSize(State, LabStyle::Medium, 17.f);
			const float W = CS.X + StS.X + 64.f * Px, H = 48.f * Px, X = Right - W, Y = 22.f * Px;
			ChipLeft = X;
			DrawRect(HudPanel, X, Y, W, H);
			Txt(Clock, X + 16.f * Px, Y + (H - CS.Y) * 0.5f, LabStyle::Condensed, 30.f, HudText);
			DrawRect(HS->bMuseumClosed ? HudRed : FLinearColor(0.21f, 0.57f, 0.19f), X + 28.f * Px + CS.X, Y + H * 0.5f - 4.f * Px, 8.f * Px, 8.f * Px);
			Txt(State, X + 48.f * Px + CS.X, Y + (H - StS.Y) * 0.5f, LabStyle::Medium, 17.f, HudDim);
		}
		// Rafi 26-12: how much money you have, always under the clock
		if (L)
		{
			const FString M = Euro(L->GetSaldo());
			const FVector2D MS = TextSize(M, LabStyle::Condensed, 26.f);
			const float W = MS.X + 58.f * Px, H = 40.f * Px, X = Right - W, Y = 76.f * Px;
			DrawRect(HudPanel, X, Y, W, H);
			MapIcon(33, X + 24.f * Px, Y + H * 0.5f, 26.f * Px, HudAmber);
			Txt(M, X + 44.f * Px, Y + (H - MS.Y) * 0.5f, LabStyle::Condensed, 26.f, HudText);
		}
		FString Top;
		if (FLabSettings::GetInt(TEXT("fpsshow")) == 1)
		{
			extern ENGINE_API float GAverageFPS;
			Top += FString::Printf(TEXT("%d fps"), FMath::RoundToInt(GAverageFPS));
		}
		const APlayerState* MyPS = PC ? PC->PlayerState : nullptr;
		if (FLabSettings::GetInt(TEXT("ping")) == 1 && MyPS && GetWorld()->GetNetMode() == NM_Client)
		{
			Top += FString::Printf(TEXT("%s%d ms"), Top.IsEmpty() ? TEXT("") : TEXT("   "), FMath::RoundToInt(MyPS->GetPingInMilliseconds()));
		}
		if (!Top.IsEmpty())
		{
			// left of the clock, so the messages keep their place under it
			const FVector2D TS = TextSize(Top, LabStyle::Medium, 16.f);
			Txt(Top, ChipLeft - TS.X - 16.f * Px, 36.f * Px, LabStyle::Medium, 16.f, Fade(HudText, 0.75f), true);
		}
		// the alarm: one block top centre with the time until the police are there and a line that runs out
		if (HS && HS->IsAlarm())
		{
			const float Secs = HS->PoliceIn();
			AlarmTotal = FMath::Max(AlarmTotal, Secs);
			const bool bHere = Secs <= 0.f;
			const FString Tag = bHere ? FLabSettings::L(TEXT("POLICE"), TEXT("POLITIE")) : TEXT("ALARM");
			const FString Msg = bHere ? (Car ? FLabSettings::L(TEXT("On the scene · drive 500 m away"), TEXT("Ter plaatse · rij 500 m weg"))
				: FLabSettings::L(TEXT("On the scene · 300 m away, 2 min unseen"), TEXT("Ter plaatse · 300 m weg, 2 min uit het zicht"))) : FLabSettings::L(TEXT("Police in"), TEXT("Politie over"));
			const int32 Sec = FMath::CeilToInt(Secs);
			const FString Time = bHere ? FString() : FString::Printf(TEXT("%d:%02d"), Sec / 60, Sec % 60);
			const FVector2D TgS = TextSize(Tag, LabStyle::Condensed, 30.f), MS = TextSize(Msg, LabStyle::Medium, 22.f), TiS = bHere ? FVector2D::ZeroVector : TextSize(Time, LabStyle::Condensed, 32.f);
			const float H = 52.f * Px, TagW = TgS.X + 40.f * Px, BodyW = MS.X + TiS.X + (bHere ? 40.f : 54.f) * Px, X = (SW - TagW - BodyW) * 0.5f, Y = 22.f * Px;
			if (bHere)
			{
				DrawRect(HudBlue, X, Y, TagW * 0.5f, H);
				DrawRect(HudRed, X + TagW * 0.5f, Y, TagW * 0.5f, H);
			}
			else
			{
				DrawRect(HudRed, X, Y, TagW, H);
			}
			Txt(Tag, X + 20.f * Px, Y + (H - TgS.Y) * 0.5f, LabStyle::Condensed, 30.f, FLinearColor::White);
			DrawRect(HudPanel, X + TagW, Y, BodyW, H);
			Txt(Msg, X + TagW + 20.f * Px, Y + (H - MS.Y) * 0.5f, LabStyle::Medium, 22.f, HudText);
			if (!bHere)
			{
				Txt(Time, X + TagW + 34.f * Px + MS.X, Y + (H - TiS.Y) * 0.5f, LabStyle::Condensed, 32.f, HudText);
				DrawRect(HudRed, X + TagW, Y + H - 3.f * Px, BodyW * FMath::Clamp(Secs / FMath::Max(1.f, AlarmTotal), 0.f, 1.f), 3.f * Px);
			}
			if (!bWasAlarm && !HS->GetAlarmWhy().IsEmpty())
			{
				ShowNotice(TEXT("ALARM: ") + HS->GetAlarmWhy());
			}
			bWasAlarm = true;
		}
		else
		{
			AlarmTotal = 0.f;
			bWasAlarm = false;
		}
	}
	DrawMessages();
	if (Panel == EPanel::Book || Panel == EPanel::Alarm || Panel == EPanel::Cars || Panel == EPanel::Look)
	{
		Panel == EPanel::Look ? DrawLook() : Panel == EPanel::Book ? DrawBook() : Panel == EPanel::Cars ? DrawCars() : DrawAlarm();
		return;
	}
	DrawTutorial(L, bBoard);
	if (Hud == 0 && !bMapOpen && !bBoard)
	{
		// what to do now, under the minimap: read off the state of the heist (no mission script behind it)
		if (HS && TutStep == 99 && FLabSettings::GetInt(TEXT("minimap")) == 1)      // the first game's lessons stand in its place
		{
			const bool bHere = HS->IsAlarm() && HS->PoliceIn() <= 0.f;
			// loot counts when anyone in the crew carries it: a passenger without the bag kept seeing "scout the museum" (25-12)
			// shortcut: a bag lying in a car or on the ground does not count, add a replicated crew total to the heist state if that matters
			bool bLoot = L && L->GetBagValue() > 0;
			if (const AGameStateBase* GSB = GetWorld()->GetGameState(); GSB && !bLoot)
			{
				for (const APlayerState* PS : GSB->PlayerArray)
				{
					const ULabPlayerComponent* OL = PS && PS->GetPawn() ? PS->GetPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr;
					bLoot |= OL && OL->GetBagValue() > 0;
				}
			}
			const FString Goal = bHere ? FLabSettings::L(TEXT("Shake off the police"), TEXT("Schud de politie af"))
				: HS->IsAlarm() ? FLabSettings::L(TEXT("Get away before the police arrive"), TEXT("Maak dat je wegkomt voor de politie er is"))
				: bLoot && Car ? FLabSettings::L(TEXT("Drive the loot to the fence"), TEXT("Rijd de buit naar de heler"))
				: bLoot ? FLabSettings::L(TEXT("Take the loot to the fence"), TEXT("Breng de buit naar de heler"))
				: HS->bMuseumClosed ? FLabSettings::L(TEXT("Get into the museum and take the loot"), TEXT("Kom het museum in en pak de buit"))
				: FLabSettings::L(TEXT("Scout the museum: doors, cameras, guards"), TEXT("Verken het museum: deuren, camera's, bewakers"));
			const FVector2D GS = TextSize(Goal, LabStyle::Medium, 20.f);
			const float X = 18.f * Px, Y = 350.f * Px, W = GS.X + 34.f * Px, H = 62.f * Px;
			DrawRect(HudPanel, X, Y, W, H);
			DrawRect(HudAmber, X, Y, 3.f * Px, H);
			Txt(FLabSettings::L(TEXT("GOAL"), TEXT("DOEL")), X + 18.f * Px, Y + 9.f * Px, LabStyle::Medium, 13.f, HudAmber);
			Txt(Goal, X + 18.f * Px, Y + 28.f * Px, LabStyle::Medium, 20.f, HudText);
		}
		// how you move, when it matters to a guard (LabHeist sight: crouched 0.45x as fast noticed, running 1.6x)
		if (const ACharacter* Ch = Cast<ACharacter>(Me); Ch && !Car && HS && ((L && L->GetSeen() > 0.02f)
			// Rafi 26-12: not when you just run through the city; at the closed museum (its middle at -657, 178) or when a guard notices you
			|| (HS->bMuseumClosed && FVector::Dist2D(Ch->GetActorLocation(), FVector(-65700.f, -17800.f, 0.f)) < 9000.f)))
		{
			const bool bRun = Ch->GetVelocity().Size2D() > 350.f;
			if (bRun || Ch->bIsCrouched)
			{
				Txt(Upper(bRun ? FLabSettings::L(TEXT("running · easy to spot"), TEXT("rennen · valt op")) : FLabSettings::L(TEXT("sneaking · harder to spot"), TEXT("sluipen · valt minder op"))),
					24.f * Px, SH - 150.f * Px, LabStyle::Medium, 15.f, bRun ? HudAmber : HudDim, true);
			}
		}
		DrawTeam();
	}
	if (bMapOpen || (Hud == 0 && FLabSettings::GetInt(TEXT("minimap")) == 1))
	{
		if (!bBoard)      // not over the plan board
		{
			DrawMap(bMapOpen);
		}
	}
	if (bMapOpen)
	{
		return;       // no crosshair over the map
	}
	float Bottom = SH - 24.f * Px;       // the bottom right column grows upwards: speed or ammo, then the bag
	if (Car && Hud < 2)
	{
		// at the wheel: the speed where the ammo would be; "get out" only the first seconds
		if (!bWasCar)
		{
			CarSince = Now;
		}
		// a passenger on a client has no physics velocity: the replicated one carries it
		const FString Kmh = FString::FromInt(FMath::RoundToInt(FMath::Max(Car->GetVelocity().Size(), Car->GetReplicatedMovement().LinearVelocity.Size()) * 0.036f));
		const FString Unit = FLabSettings::L(TEXT("km/h"), TEXT("km/u"));
		const FVector2D KS = TextSize(Kmh, LabStyle::Condensed, 84.f), US = TextSize(Unit, LabStyle::Condensed, 34.f);
		const float H = 88.f * Px, W = FMath::Max(190.f * Px, KS.X + US.X + 44.f * Px), Y = Bottom - H, R = SW - 42.f * Px;
		DrawRect(HudPanel, SW - 24.f * Px - W, Y, W, H);
		Txt(Kmh, R - US.X - 8.f * Px - KS.X, Y - 11.f * Px, LabStyle::Condensed, 84.f, HudText);      // -11: the empty space above the digits
		Txt(Unit, R - US.X, Y + 39.f * Px, LabStyle::Condensed, 34.f, HudDim);
		Bottom -= H + 8.f * Px;
		if (Now - CarSince < 4.0)
		{
			const FString UseKey = FLabSettings::KeyText(FLabSettings::Key(TEXT("k_use")));
			PromptRow({UseKey + TEXT(": ") + FLabSettings::L(TEXT("get out"), TEXT("uitstappen"))}, SW * 0.5f, SH - 116.f * Px, -1.f, UseKey);
		}
	}
	bWasCar = Car != nullptr;
	const int32 Gear = L && !Car ? L->GetGearInHand() : INDEX_NONE;
	if (Gear != LastGear)
	{
		LastGear = Gear;
		GearSince = Now;
	}
	// Rafi 16-12: the weapon's own name, not "rifle"
	static const TCHAR* const GearName[3] = {TEXT("AR-15"), TEXT("Glock 17"), nullptr};
	if (K && !Car && Gear != INDEX_NONE && K->GetMag() >= 0 && Hud < 2)
	{
		// ammo, bottom right: the rounds in the gun large, the magazine's size beside it, one bar per spare magazine
		const int32 Size = FMath::Max(1, K->GetMagSize()), Mag = K->GetMag();
		const int32 Mags = (K->GetReserve() + Size - 1) / Size;          // a part-full last one counts as a magazine
		const FLinearColor NumCol = Mag == 0 ? HudRed : Mag * 5 <= Size ? HudAmber : HudText;
		const FString Name = K->IsReloading() ? Upper(FLabSettings::L(TEXT("reloading"), TEXT("herladen"))) : FString(GearName[FMath::Clamp(Gear, 0, 1)]).ToUpper();
		const FString Of = FString::Printf(TEXT("/ %d"), Size), Num = FString::FromInt(Mag);
		const FString None = Upper(FLabSettings::L(TEXT("no magazines left"), TEXT("geen magazijnen meer")));
		const FVector2D OS = TextSize(Of, LabStyle::Condensed, 34.f), NS = TextSize(Num, LabStyle::Condensed, 84.f);
		const FVector2D NmS = TextSize(Name, LabStyle::SemiBold, 20.f), NoS = TextSize(None, LabStyle::Medium, 15.f);
		const float BarW = 9.f * Px, BarH = 22.f * Px, Gap = 5.f * Px;
		const float H = 146.f * Px, Y = Bottom - H, R = SW - 42.f * Px;
		const float W = FMath::Max(FMath::Max(176.f * Px, NS.X + OS.X + 44.f * Px), FMath::Max3<float>(NmS.X, Mags == 0 ? NoS.X : 0.f, Mags * (BarW + Gap)) + 36.f * Px);
		DrawRect(HudPanel, SW - 24.f * Px - W, Y, W, H);
		Txt(Name, R - NmS.X, Y + 9.f * Px, LabStyle::SemiBold, 20.f, K->IsReloading() ? HudAmber : HudText);
		Txt(Num, R - OS.X - 8.f * Px - NS.X, Y + 18.f * Px, LabStyle::Condensed, 84.f, NumCol);
		Txt(Of, R - OS.X, Y + 68.f * Px, LabStyle::Condensed, 34.f, HudDim);
		for (int32 i = 0; i < Mags; ++i)
		{
			DrawRect(Mags == 1 ? HudAmber : HudText, R - (i + 1) * (BarW + Gap) + Gap, Y + 112.f * Px, BarW, BarH);
		}
		if (Mags == 0)
		{
			Txt(None, R - NoS.X, Y + 114.f * Px, LabStyle::Medium, 15.f, HudRed);
		}
		Bottom -= H + 8.f * Px;
		if (Mag == 0 && Mags > 0 && !K->IsReloading())
		{
			const FString RKey = FLabSettings::KeyText(FLabSettings::Key(TEXT("k_reload")));
			PromptRow({RKey + TEXT(": ") + FLabSettings::L(TEXT("reload"), TEXT("herladen"))}, SW * 0.5f, SH * 0.62f + 64.f * Px, -1.f, RKey);      // under the action line
		}
	}
	if (L && L->GetBagValue() > 0 && Hud < 2)
	{
		// the bag on your back: what is in it (this is all that stays on screen while you carry it)
		const FString V = Euro(L->GetBagValue()), Sub = Upper(FLabSettings::L(TEXT("in the bag"), TEXT("in de tas")));
		const FVector2D VS = TextSize(V, LabStyle::Condensed, 30.f), SS = TextSize(Sub, LabStyle::Medium, 15.f);
		const float W = FMath::Max(VS.X, SS.X) + 70.f * Px, H = 64.f * Px, X = SW - 24.f * Px - W, Y = Bottom - H;
		DrawRect(HudPanel, X, Y, W, H);
		Icon(1, X + 14.f * Px, Y + 17.f * Px, 30.f * Px, HudAmber);
		Txt(V, X + 56.f * Px, Y + 7.f * Px, LabStyle::Condensed, 30.f, HudText);
		Txt(Sub, X + 56.f * Px, Y + 40.f * Px, LabStyle::Medium, 15.f, HudDim);
	}
	if (L && Hud < 2 && L->Basket.Num() + L->Pocket.Num() > 0)
	{
		// food: your own, and what is not paid yet (in amber)
		FString V = FString::Printf(TEXT("%s: %s %d"), *FLabSettings::KeyText(FLabSettings::Key(TEXT("k_eat"))), *FLabSettings::L(TEXT("eat"), TEXT("eten")), L->Pocket.Num());
		if (L->Basket.Num() > 0)
		{
			V += FString::Printf(TEXT("    %s %d"), *FLabSettings::L(TEXT("not paid"), TEXT("niet betaald")), L->Basket.Num());
		}
		const FVector2D VS = TextSize(V, LabStyle::Medium, 17.f);
		const float W = VS.X + 28.f * Px, H = 36.f * Px, X = SW - 24.f * Px - W, Y = Bottom - (L->GetBagValue() > 0 ? 74.f : 0.f) * Px - H;
		DrawRect(HudPanel, X, Y, W, H);
		Txt(V, X + 14.f * Px, Y + 8.f * Px, LabStyle::Medium, 17.f, L->Basket.Num() > 0 ? HudAmber : HudText);
	}
	if (L && !Car && Hud < 2 && Now - GearSince < 2.0 && GearSince > 0.0)
	{
		// Rafi 16-12: what is on 1, 2 and 3 bottom centre, for two seconds after you switch
		const FString Names[3] = {GearName[0], GearName[1], FLabSettings::L(TEXT("Torch"), TEXT("Zaklamp"))};
		const TCHAR* const Keys[3] = {TEXT("k_gear1"), TEXT("k_gear2"), TEXT("k_gear3")};
		float W = 0.f, Ws[3];
		for (int32 i = 0; i < 3; ++i)
		{
			Ws[i] = KeyCapWidth(FLabSettings::KeyText(FLabSettings::Key(Keys[i])), 28.f * Px) + TextSize(Names[i], LabStyle::Medium, 17.f).X + 32.f * Px;
			W += Ws[i] + (i ? 6.f * Px : 0.f);
		}
		float X = (SW - W) * 0.5f;
		const float H = 44.f * Px, Y = SH - 28.f * Px - H;
		for (int32 i = 0; i < 3; ++i)
		{
			const bool bOn = i == Gear;
			DrawRect(HudPanel, X, Y, Ws[i], H);
			if (bOn)
			{
				DrawRect(HudAmber, X, Y + H - 2.f * Px, Ws[i], 2.f * Px);
			}
			const float KW = KeyCap(FLabSettings::KeyText(FLabSettings::Key(Keys[i])), X + 12.f * Px, Y + 8.f * Px, 28.f * Px, bOn ? HudText : HudDim);
			Txt(Names[i], X + 20.f * Px + KW, Y + (H - TextSize(Names[i], LabStyle::Medium, 17.f).Y) * 0.5f, LabStyle::Medium, 17.f, bOn ? HudText : HudDim);
			X += Ws[i] + 6.f * Px;
		}
	}
	if (K && !Car)
	{
		// "in cover (Q: let go)" stayed for as long as you were in cover: now the first 4 seconds
		if (K->IsInCover() != bWasCover)
		{
			bWasCover = K->IsInCover();
			CoverSince = Now;
		}
		if (bWasCover && Now - CoverSince < 4.0)
		{
			const FString CKey = FLabSettings::KeyText(FLabSettings::Key(TEXT("k_cover")));
			PromptRow({CKey + TEXT(": ") + FLabSettings::L(TEXT("leave cover"), TEXT("uit dekking"))}, SW * 0.5f, SH - 236.f * Px, -1.f, CKey);      // above a subtitle
		}
	}
	if (!L || Car || bBoard)
	{
		return;
	}
	const float S = Canvas->ClipY / 1080.f;           // same size on every screen height
	if (L->GetScopeAlpha() > 0.9f)
	{
		// looking through the magnifying scope: black around a round view, a dark rim, a red chevron reticle
		const float Rad = Canvas->ClipY * 0.42f, Cx = Canvas->ClipX * 0.5f, Cy = Canvas->ClipY * 0.5f;
		const FLinearColor Black(0.f, 0.f, 0.f, 1.f);
		DrawRect(Black, 0, 0, Canvas->ClipX, Cy - Rad);
		DrawRect(Black, 0, Cy + Rad, Canvas->ClipX, Canvas->ClipY - Cy - Rad);
		for (float Y = Cy - Rad; Y < Cy + Rad; Y += 2.f)
		{
			const float Dy = Y + 1.f - Cy;
			const float Half = FMath::Sqrt(FMath::Max(0.f, Rad * Rad - Dy * Dy));
			const float Inner = FMath::Sqrt(FMath::Max(0.f, (Rad * 0.9f) * (Rad * 0.9f) - Dy * Dy));
			DrawRect(Black, 0, Y, Cx - Half, 2.f);
			DrawRect(Black, Cx + Half, Y, Canvas->ClipX - Cx - Half, 2.f);
			if (Half > Inner)
			{
				DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.6f), Cx - Half, Y, Half - Inner, 2.f);
				DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.6f), Cx + Inner, Y, Half - Inner, 2.f);
			}
		}
		// chevron: two short strokes meeting at the aim point, and a thin post below
		const FLinearColor Red(1.f, 0.15f, 0.05f, 0.95f);
		for (int32 i = 0; i < 14; ++i)
		{
			const float D = i * S;
			DrawRect(Red, Cx - D - 1.5f * S, Cy + D, 3.f * S, 2.f * S);
			DrawRect(Red, Cx + D - 1.5f * S, Cy + D, 3.f * S, 2.f * S);
		}
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.9f), Cx - 0.75f * S, Cy + 16.f * S, 1.5f * S, Rad * 0.8f);
		return;
	}
	const FVector2D C(Canvas->ClipX * 0.5f, Canvas->ClipY * 0.5f);
	const FLinearColor White(1.f, 1.f, 1.f, 0.85f);
	const FLinearColor Shadow(0.f, 0.f, 0.f, 0.5f);
	auto Box = [&](float X, float Y, float W, float H)
	{
		DrawRect(Shadow, X - 1.f, Y - 1.f, W + 2.f, H + 2.f);
		DrawRect(White, X, Y, W, H);
	};
	if (FLabSettings::GetInt(TEXT("cross")) == 1)
	{
		return;
	}
	const float Dot = 5.f * S;        // 26-12: 3 was hardly visible
	Box(C.X - Dot * 0.5f, C.Y - Dot * 0.5f, Dot, Dot);
	if (!L->IsAiming() && K && K->GetMag() >= 0)      // Rafi 26-12: empty hands or the torch, only the dot
	{
		// hip: four short ticks around the dot, the spread you would have without aiming
		const float Gap = 14.f * S, Len = 8.f * S, T = 2.f * S;
		Box(C.X - T * 0.5f, C.Y - Gap - Len, T, Len);
		Box(C.X - T * 0.5f, C.Y + Gap, T, Len);
		Box(C.X - Gap - Len, C.Y - T * 0.5f, Len, T);
		Box(C.X + Gap, C.Y - T * 0.5f, Len, T);
	}
}

namespace
{
	// the picture's square in scene metres (tools/life/make_map.py -> assets/props/map/wijk_map.json); scene x east, y north,
	// Unreal X = x * 100, Y = -y * 100
	// stap 19: in the Wereld the whole world (tools/life/make_world_map.py -> wereld_map.json), elsewhere the old Wijk
	float MapLeftM = -544.702f, MapTopM = 577.386f, MapSizeM = 1047.769f;
	FVector2D MapUV(const FVector& L)
	{
		return FVector2D((L.X / 100.f - MapLeftM) / MapSizeM, (MapTopM + L.Y / 100.f) / MapSizeM);
	}
}

namespace
{
	// the legend: what is worth finding, at its place in assets/city/stadsplan_v2.json (metres, x east, y north)
	struct FMapPlace { int32 Kind, Icon; float X, Y; const TCHAR* En; const TCHAR* Nl; };      // kind: 0 heist, 1 police, 2 shops, 3 landmarks; icon: CELLS in tools/life/make_map_icons.py
	const FMapPlace MapPlaces[] = {
		{0, 0, -640, 59, TEXT("Crew base (and the fence)"), TEXT("Basis (en de heler)")},
		{0, 1, -657, 178, TEXT("Museum"), TEXT("Museum")},
		{1, 2, -867, 448, TEXT("Police headquarters"), TEXT("Hoofdbureau politie")},
		{1, 2, 252, -598, TEXT("Police post"), TEXT("Politiepost Gordel")},
		{2, 3, 755, 273, TEXT("Supermarket"), TEXT("Supermarkt")},
		{2, 3, -1335, -477, TEXT("Supermarket, new district"), TEXT("Supermarkt nieuwbouw")},
		{2, 4, 907, 299, TEXT("Petrol station, city"), TEXT("Tankstation stad")},
		{2, 4, 842, -722, TEXT("Petrol station, motorway"), TEXT("Tankstation snelweg")},
		{2, 5, -51, 586, TEXT("Clothes shop"), TEXT("Kledingwinkel")},
		{2, 6, -116, -745, TEXT("Barber"), TEXT("Kapper")},
		{2, 7, -302, -678, TEXT("Tool shop"), TEXT("Gereedschapszaak")},
		{2, 8, 825, -503, TEXT("DIY store"), TEXT("Bouwmarkt")},
		{2, 9, -205, 508, TEXT("Phone shop"), TEXT("Telefoonwinkel")},
		{2, 10, 189, -736, TEXT("Pawnshop"), TEXT("Pandjeshuis")},
		{2, 11, -782, 293, TEXT("Restaurant"), TEXT("Restaurant")},
		{2, 12, 41, -660, TEXT("Snack bar"), TEXT("Snackbar")},
		{2, 13, -420, -744, TEXT("Pub"), TEXT("Bruin café")},
		{3, 14, -891, -39, TEXT("Car park"), TEXT("Parkeergarage")},
		{3, 14, 383, -60, TEXT("Quay car park"), TEXT("Parkeerterrein kade")},
		{3, 15, -117, 600, TEXT("Department store"), TEXT("Warenhuis")},
		{3, 16, -877, 363, TEXT("Hotel"), TEXT("Hotel")},
		{3, 17, 629, -866, TEXT("Scrapyard"), TEXT("Autosloop")},
		{3, 18, -162, -870, TEXT("Church"), TEXT("Kerk")},
		{3, 19, 635, 515, TEXT("School"), TEXT("School")},
		{3, 20, -715, -568, TEXT("Tea house"), TEXT("Theehuis")},
		{3, 21, -279, 817, TEXT("Harbour office"), TEXT("Havenkantoor")},
		{3, 22, 676, 946, TEXT("Marina"), TEXT("Jachthaven")},
		{3, 23, -300, 1555, TEXT("Lighthouse"), TEXT("Vuurtoren")},
	};

#include "LabRoads.inl"

	double EdgeDist(int32 E, const FVector2D& P, FVector2D& On)
	{
		const FVector2D A(RoadNodes[RoadEdges[E][0]][0], RoadNodes[RoadEdges[E][0]][1]), B(RoadNodes[RoadEdges[E][1]][0], RoadNodes[RoadEdges[E][1]][1]);
		On = FMath::ClosestPointOnSegment2D(P, A, B);
		return FVector2D::Distance(P, On);
	}

	/** The quickest way along the streets (Dijkstra; main roads count as faster), scene metres; ends at the street nearest to To. */
	TArray<FVector2D> FindRoute(const FVector2D& From, const FVector2D& To)
	{
		constexpr int32 N = UE_ARRAY_COUNT(RoadNodes), NumE = UE_ARRAY_COUNT(RoadEdges);
		static TArray<TArray<TPair<int32, float>>> Near;
		auto At = [](int32 i) { return FVector2D(RoadNodes[i][0], RoadNodes[i][1]); };
		if (!Near.Num())
		{
			Near.SetNum(N);
			for (const auto& E : RoadEdges)
			{
				const float Cost = FVector2D::Distance(At(E[0]), At(E[1])) * (E[2] ? 0.7f : 1.f);
				Near[E[0]].Emplace(E[1], Cost);
				Near[E[1]].Emplace(E[0], Cost);
			}
		}
		int32 EA = 0, EB = 0;
		FVector2D OnA = From, OnB = To, On;
		double DA = 1.e9, DB = 1.e9;
		for (int32 e = 0; e < NumE; ++e)
		{
			if (const double D = EdgeDist(e, From, On); D < DA) { DA = D; EA = e; OnA = On; }
			if (const double D = EdgeDist(e, To, On); D < DB) { DB = D; EB = e; OnB = On; }
		}
		if (EA == EB)
		{
			return {From, OnA, OnB};
		}
		TArray<float> Cost;
		TArray<int32> Prev;
		Cost.Init(1.e9f, N);
		Prev.Init(INDEX_NONE, N);
		using FItem = TPair<float, int32>;
		auto Less = [](const FItem& A, const FItem& B) { return A.Key < B.Key; };
		TArray<FItem> Heap;
		for (int32 k = 0; k < 2; ++k)
		{
			const int32 n = RoadEdges[EB][k];       // from the end backwards, so Prev reads forwards from you
			Cost[n] = FVector2D::Distance(OnB, At(n));
			Heap.HeapPush(FItem(Cost[n], n), Less);
		}
		while (Heap.Num())
		{
			FItem I;
			Heap.HeapPop(I, Less);
			if (I.Key > Cost[I.Value])
			{
				continue;
			}
			for (const TPair<int32, float>& M : Near[I.Value])
			{
				if (const float C = I.Key + M.Value; C < Cost[M.Key])
				{
					Cost[M.Key] = C;
					Prev[M.Key] = I.Value;
					Heap.HeapPush(FItem(C, M.Key), Less);
				}
			}
		}
		const int32 A0 = RoadEdges[EA][0], A1 = RoadEdges[EA][1];
		TArray<FVector2D> Out = {From, OnA};
		for (int32 n = Cost[A0] + FVector2D::Distance(OnA, At(A0)) < Cost[A1] + FVector2D::Distance(OnA, At(A1)) ? A0 : A1; n != INDEX_NONE; n = Prev[n])
		{
			Out.Add(At(n));
		}
		Out.Add(OnB);
		return Out;
	}

	/** Cuts the line A-B to the box; false when nothing is left. */
	bool ClipLine(FVector2D& A, FVector2D& B, const FBox2D& Box)
	{
		double T0 = 0., T1 = 1.;
		const FVector2D D = B - A;
		for (int32 k = 0; k < 2; ++k)
		{
			if (FMath::Abs(D[k]) < 1.e-6)
			{
				if (A[k] < Box.Min[k] || A[k] > Box.Max[k]) { return false; }
				continue;
			}
			const double Ta = (Box.Min[k] - A[k]) / D[k], Tb = (Box.Max[k] - A[k]) / D[k];
			T0 = FMath::Max(T0, FMath::Min(Ta, Tb));
			T1 = FMath::Min(T1, FMath::Max(Ta, Tb));
		}
		if (T0 >= T1) { return false; }
		B = A + D * T1;
		A = A + D * T0;
		return true;
	}
}

void ALabHUD::DrawMap(bool bFull)
{
	if (!MapTex)
	{
		const bool bWereld = GetWorld()->GetMapName().EndsWith(TEXT("Wereld"));
		MapTex = bWereld ? LoadObject<UTexture2D>(nullptr, TEXT("/Game/Lab/Map/T_WereldMap.T_WereldMap")) : nullptr;
		if (MapTex)
		{
			MapLeftM = -2600.f, MapTopM = 3050.f, MapSizeM = 6200.f;
		}
		else
		{
			MapTex = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Lab/Map/T_WijkMap.T_WijkMap"));
		}
		if (!MapTex)
		{
			return;
		}
	}
	const APawn* Me = GetOwningPawn();
	if (!Me)
	{
		return;
	}
	const float S = Canvas->ClipY / 1080.f;
	// the square on screen and the part of the picture in it
	float X, Y, Size, U0, V0, UL;
	const FVector2D Mine = MapUV(Me->GetActorLocation());
	if (bFull)
	{
		DrawRect(FLinearColor(0.004f, 0.005f, 0.004f, 0.92f), 0, 0, Canvas->ClipX, Canvas->ClipY);
		// the square on the left, the legend beside it (on a narrow screen the square gives way)
		Size = FMath::Min(Canvas->ClipY * 0.88f, Canvas->ClipX - 760.f * S);
		X = (Canvas->ClipX - Size - 700.f * S) * 0.5f;
		Y = (Canvas->ClipY - Size) * 0.5f;
		MapAt = FVector2D(X, Y);
		MapSq = FVector2D(Size, Size);
		if (bMapToMe)
		{
			bMapToMe = false;
			MapMid = Mine;
		}
		UL = 1.f / MapScale;
		MapMid.X = FMath::Clamp(MapMid.X, UL * 0.5, 1. - UL * 0.5);
		MapMid.Y = FMath::Clamp(MapMid.Y, UL * 0.5, 1. - UL * 0.5);
		U0 = MapMid.X - UL * 0.5f;
		V0 = MapMid.Y - UL * 0.5f;
	}
	else
	{
		// minimap: 200 m across (Rafi 26-12: 320 m at the wheel, to see the next turns), north up, following you
		Size = 260.f * S;
		X = Y = 24.f * S;
		UL = FMath::Min(1.f, (MapSizeM > 2000.f ? (Me->GetAttachParentActor() && Me->GetAttachParentActor()->IsA<ALabCar>() ? 320.f : 200.f) : 150.f) / MapSizeM);   // the Wereld picture has fewer px per m
		U0 = FMath::Clamp(Mine.X - UL * 0.5f, 0.f, 1.f - UL);
		V0 = FMath::Clamp(Mine.Y - UL * 0.5f, 0.f, 1.f - UL);
	}
	// design B "tactisch" (Rafi 1-12): a thin cyan frame round a dark map
	const FLinearColor Cyan = FLinearColor(FColor(60, 130, 160));
	const float Fr = 2.f * S;
	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.7f), X - Fr - 2.f * S, Y - Fr - 2.f * S, Size + 2.f * Fr + 4.f * S, Size + 2.f * Fr + 4.f * S);
	DrawRect(Cyan, X - Fr, Y - Fr, Size + 2.f * Fr, Size + 2.f * Fr);
	DrawTexture(MapTex, X, Y, Size, Size, U0, V0, UL, UL, FLinearColor(1.f, 1.f, 1.f, 1.f), BLEND_Opaque);
	auto OnScreen = [&](const FVector2D& UV, FVector2D& Out)
	{
		Out = FVector2D(X + (UV.X - U0) / UL * Size, Y + (UV.Y - V0) / UL * Size);
		return Out.X >= X && Out.X <= X + Size && Out.Y >= Y && Out.Y <= Y + Size;
	};
	// the route to the waypoint, under everything else; worked out again every second from where you are
	const FVector2D MyM(Me->GetActorLocation().X / 100.f, -Me->GetActorLocation().Y / 100.f);
	auto SceneUV = [](const FVector2D& M) { return MapUV(FVector(M.X * 100.f, -M.Y * 100.f, 0.f)); };
	Px = S;
	if (bPin && MapSizeM > 2000.f)
	{
		const double Now = GetWorld()->GetRealTimeSeconds();
		if (Now >= NextRoute)
		{
			NextRoute = Now + 1.0;
			Route = FindRoute(MyM, Pin);
			RouteM = 0.f;
			for (int32 i = 1; i < Route.Num(); ++i)
			{
				RouteM += FVector2D::Distance(Route[i - 1], Route[i]);
			}
			// there: close to the point itself, or at the end of the street nearest to it
			if (!bFull && (FVector2D::Distance(MyM, Pin) < 15.f || (RouteM < 12.f && FVector2D::Distance(MyM, Pin) < 60.f)))
			{
				bPin = false;
				Route.Reset();
				ShowNotice(FLabSettings::L(TEXT("Route: you have arrived"), TEXT("Route: je bent er")));
			}
		}
		const FBox2D Box(FVector2D(X, Y), FVector2D(X + Size, Y + Size));
		for (int32 Pass = 0; Pass < 2; ++Pass)      // a dark edge, then the line
		{
			for (int32 i = 1; i < Route.Num(); ++i)
			{
				FVector2D PA, PB;
				OnScreen(SceneUV(Route[i - 1]), PA);
				OnScreen(SceneUV(Route[i]), PB);
				if (ClipLine(PA, PB, Box))
				{
					FCanvasLineItem Line(PA, PB);
					Line.LineThickness = (Pass ? 5.f : 9.f) * S;
					Line.SetColor(Pass ? HudAmber : FLinearColor(0.f, 0.f, 0.f, 1.f));
					Canvas->DrawItem(Line);
				}
			}
		}
	}
	UFont* Font = GEngine->GetSmallFont();
	const float TextScale = (bFull ? 1.3f : 1.0f) * S;
	auto Label = [&](const FString& Name, const FVector2D& At, const FLinearColor& Col)
	{
		float W, H;
		GetTextSize(Name, W, H, Font, TextScale);
		DrawText(Name, FLinearColor(0.f, 0.f, 0.f, 0.8f), At.X - W * 0.5f + 1.f, At.Y - H - 9.f * S + 1.f, Font, TextScale);
		DrawText(Name, Col, At.X - W * 0.5f, At.Y - H - 9.f * S, Font, TextScale);
	};
	const FLinearColor Others(1.f, 0.82f, 0.15f, 1.f);
	const bool bWorld = MapSizeM > 2000.f, bPlaces = bFull && bWorld;      // the places are the Wereld's
	int32 Hover = INDEX_NONE;
	const float Mk = 26.f * S;
	auto PlaceAt = [&](int32 i, FVector2D& Out) { return OnScreen(MapUV(FVector(MapPlaces[i].X * 100.f, -MapPlaces[i].Y * 100.f, 0.f)), Out); };
	if (bWorld && !bFull)
	{
		// Rafi 26-12: the legend's places on the small map too: in sight at their place, up to 450 m away small at the edge
		for (int32 i = 0; i < UE_ARRAY_COUNT(MapPlaces); ++i)
		{
			FVector2D P;
			const float Away = FVector2D::Distance(MyM, FVector2D(MapPlaces[i].X, MapPlaces[i].Y));
			const bool bIn = PlaceAt(i, P);
			if (bIn || Away < 450.f)
			{
				const float D = (bIn ? 24.f : 18.f) * S;
				P.X = FMath::Clamp(P.X, X + D * 0.5f, X + Size - D * 0.5f);
				P.Y = FMath::Clamp(P.Y, Y + D * 0.5f, Y + Size - D * 0.5f);
				MapMarker(i, P.X - D * 0.5f, P.Y - D * 0.5f, D, false);
			}
		}
	}
	if (bPlaces)
	{
		PlaceSeen.Reset();
		Hover = PlaceUnder(MouseAt);
		for (int32 k = 0; k <= UE_ARRAY_COUNT(MapPlaces); ++k)
		{
			const int32 i = k < UE_ARRAY_COUNT(MapPlaces) ? k : Hover;      // the one under the mouse once more, on top
			FVector2D P;
			if (i == INDEX_NONE || !PlaceAt(i, P))
			{
				continue;
			}
			PlaceSeen.Add(i, P);
			MapMarker(i, P.X - Mk * 0.5f, P.Y - Mk * 0.5f, Mk, i == Hover);
			if (i == Hover || MapScale >= 4.f)
			{
				const FString Name = FLabSettings::L(MapPlaces[i].En, MapPlaces[i].Nl);
				const FVector2D NS = TextSize(Name, LabStyle::Medium, 17.f);
				const float NX = FMath::Clamp(P.X - NS.X * 0.5f, X + 4.f * S, X + Size - NS.X - 4.f * S), NY = FMath::Min(P.Y + Mk * 0.5f + 3.f * S, Y + Size - NS.Y);
				DrawRect(FLinearColor(0.004f, 0.005f, 0.004f, 0.75f), NX - 5.f * S, NY, NS.X + 10.f * S, NS.Y);
				Txt(Name, NX, NY, LabStyle::Medium, 17.f, i == Hover ? HudAmber : HudText);
			}
		}
	}
	if (bPin && bWorld)
	{
		// the waypoint: the pin's tip on the point; out of sight it waits at the edge
		FVector2D P;
		OnScreen(SceneUV(Pin), P);
		const float D = 34.f * S;
		P.X = FMath::Clamp(P.X, X + D * 0.4f, X + Size - D * 0.4f);
		P.Y = FMath::Clamp(P.Y, Y + D, Y + Size);
		MapIcon(25, P.X, P.Y - D * 0.46f, D * 1.18f, FLinearColor(0.f, 0.f, 0.f, 0.9f));
		MapIcon(25, P.X, P.Y - D * 0.46f, D, HudAmber);
	}
	if (const AGameStateBase* GS = GetWorld()->GetGameState())
	{
		for (const APlayerState* PS : GS->PlayerArray)
		{
			const APawn* P = PS ? PS->GetPawn() : nullptr;
			FVector2D At;
			if (!P || P == Me || !OnScreen(MapUV(P->GetActorLocation()), At))
			{
				continue;
			}
			const float R = (bFull ? 6.f : 5.f) * S;
			DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.8f), At.X - R - 1.f, At.Y - R - 1.f, 2.f * R + 2.f, 2.f * R + 2.f);
			DrawRect(Others, At.X - R, At.Y - R, 2.f * R, 2.f * R);
			Label(PS->GetPlayerName(), At, Others);
		}
	}
	// you: an arrow along your heading (Unreal yaw 0 = +X = east = right on the map, +Y = south = down)
	FVector2D At;
	const bool bMeSeen = OnScreen(Mine, At);
	if (bFull && !bMeSeen)      // dragged out of sight: the arrow waits at the edge
	{
		At = FVector2D(FMath::Clamp(At.X, X + 16.f * S, X + Size - 16.f * S), FMath::Clamp(At.Y, Y + 16.f * S, Y + Size - 16.f * S));
	}
	const float Yaw = FMath::DegreesToRadians(Me->GetActorRotation().Yaw);
	const FVector2D F(FMath::Cos(Yaw), FMath::Sin(Yaw)), Side(-F.Y, F.X);
	const float A = (bFull ? 13.f : 11.f) * S;
	const FVector2D Tip = At + F * A, L = At - F * A * 0.6f + Side * A * 0.6f, R = At - F * A * 0.6f - Side * A * 0.6f;
	FCanvasTriangleItem Outline(Tip + F * 2.f * S, L + (L - At).GetSafeNormal() * 2.f * S, R + (R - At).GetSafeNormal() * 2.f * S, GWhiteTexture);
	Outline.SetColor(FLinearColor(0.f, 0.f, 0.f, 0.85f));
	Canvas->DrawItem(Outline);
	FCanvasTriangleItem Arrow(Tip, L, R, GWhiteTexture);
	Arrow.SetColor(FLinearColor(1.f, 1.f, 1.f, 1.f));
	Canvas->DrawItem(Arrow);
	Txt(TEXT("N"), X + (Size - TextSize(TEXT("N"), LabStyle::SemiBold, 18.f).X) * 0.5f, Y + 4.f * S, LabStyle::SemiBold, 18.f, HudText, true);
	if (!bFull)
	{
		Px = Canvas->ClipY / 1080.f;
		DrawRect(HudPanel, X, Y + Size, Size, 32.f * Px);
		const float KW = KeyCap(FLabSettings::KeyText(FLabSettings::Key(TEXT("k_map"))), X + 8.f * Px, Y + Size + 5.f * Px, 22.f * Px, HudDim);
		Txt(FLabSettings::L(TEXT("MAP"), TEXT("KAART")), X + 18.f * Px + KW, Y + Size + 8.f * Px, LabStyle::Medium, 14.f, HudDim);
		if (bPin)
		{
			const FString Far = RouteM < 950.f ? FString::Printf(TEXT("%d m"), FMath::RoundToInt(RouteM / 10.f) * 10) : FString::Printf(TEXT("%.1f km"), RouteM / 1000.f);
			const FVector2D FS = TextSize(Far, LabStyle::SemiBold, 17.f);
			Txt(Far, X + Size - 10.f * Px - FS.X, Y + Size + 5.f * Px, LabStyle::SemiBold, 17.f, HudAmber);
			MapIcon(25, X + Size - 22.f * Px - FS.X, Y + Size + 16.f * Px, 20.f * Px, HudAmber);
		}
		return;
	}
	// legend, right of the map: the places by icon, then the colours and the keys. Hovering a line lights its marker, a click sets the route there
	Px = S;
	const float LX = X + Size + 44.f * S;
	Txt(FLabSettings::L(TEXT("Map"), TEXT("Kaart")), LX, Y - 12.f * S, LabStyle::Condensed, 46.f, HudText);
	float LY = Y + 56.f * S;
	MapRows.Reset();
	if (bPlaces)
	{
		const float RowH = 28.f * S, RowW = 330.f * S;
		int32 Kind = INDEX_NONE;
		for (int32 i = 0; i < UE_ARRAY_COUNT(MapPlaces); ++i)
		{
			if (MapPlaces[i].Kind != Kind)
			{
				Kind = MapPlaces[i].Kind;
				static const TCHAR* const Heads[][2] = {{TEXT("Your heist"), TEXT("Jullie klus")}, {TEXT("Police"), TEXT("Politie")}, {TEXT("Shops and fuel"), TEXT("Winkels en tanken")}, {TEXT("Landmarks"), TEXT("Herkenningspunten")}};
				LY += i ? 6.f * S : 0.f;
				Txt(FLabSettings::L(Heads[Kind][0], Heads[Kind][1]), LX, LY, LabStyle::Medium, 15.f, HudDim);
				LY += 22.f * S;
			}
			const FBox2D Row(FVector2D(LX - 6.f * S, LY), FVector2D(LX + RowW, LY + RowH));
			MapRows.Add(Row);
			if (i == Hover)
			{
				DrawRect(FLinearColor(1.f, 1.f, 1.f, 0.07f), Row.Min.X, Row.Min.Y, Row.Max.X - Row.Min.X, RowH);
			}
			MapMarker(i, LX, LY + (RowH - Mk) * 0.5f, Mk, i == Hover);
			Txt(FLabSettings::L(MapPlaces[i].En, MapPlaces[i].Nl), LX + Mk + 12.f * S, LY + 3.f * S, LabStyle::Medium, 18.f, HudText);
			LY += RowH;
		}
	}
	const float CX = bPlaces ? LX + 370.f * S : LX;
	float CY = Y + 56.f * S;
	auto Row = [&](int32 Cell, const FLinearColor& Col, const TCHAR* En, const TCHAR* Nl)
	{
		MapIcon(24, CX + 14.f * S, CY + 14.f * S, 32.f * S, Col);
		MapIcon(Cell, CX + 14.f * S, CY + 14.f * S, 20.f * S, FLinearColor(0.9f, 0.92f, 0.94f));
		Txt(FLabSettings::L(En, Nl), CX + 42.f * S, CY + 2.f * S, LabStyle::Medium, 18.f, HudText);
		CY += 36.f * S;
	};
	FCanvasTriangleItem You(FVector2D(CX + 14.f * S, CY + 3.f * S), FVector2D(CX + 5.f * S, CY + 25.f * S), FVector2D(CX + 23.f * S, CY + 25.f * S), GWhiteTexture);
	You.SetColor(FLinearColor::White);
	Canvas->DrawItem(You);
	Txt(FLabSettings::L(TEXT("You (arrow: facing)"), TEXT("Jij (pijl: kijkrichting)")), CX + 42.f * S, CY + 2.f * S, LabStyle::Medium, 18.f, HudText);
	CY += 36.f * S;
	Row(32, FLinearColor(0.55f, 0.4f, 0.02f), TEXT("Other players"), TEXT("Andere spelers"));
	MapIcon(25, CX + 14.f * S, CY + 14.f * S, 30.f * S, HudAmber);
	Txt(FLabSettings::L(TEXT("Your waypoint and route"), TEXT("Jouw punt en route")), CX + 42.f * S, CY + 2.f * S, LabStyle::Medium, 18.f, HudText);
	CY += 50.f * S;
	// the picture's own colours (tools/life/map_styles.py tactisch), lighter where they would vanish on the dark panel
	auto C8 = [](int32 R8, int32 G8, int32 B8) { return FLinearColor(FColor(R8, G8, B8)); };
	Row(26, C8(84, 92, 102), TEXT("Buildings"), TEXT("Gebouwen"));
	Row(27, C8(96, 104, 112), TEXT("Streets"), TEXT("Straten"));
	Row(28, C8(66, 74, 82), TEXT("Pavements and quays"), TEXT("Stoepen en kades"));
	Row(29, C8(30, 92, 124), TEXT("Water"), TEXT("Water"));
	Row(30, C8(48, 92, 62), TEXT("Parks"), TEXT("Parken"));
	Row(31, C8(60, 112, 70), TEXT("Trees"), TEXT("Bomen"));
	CY += 24.f * S;
	auto Help = [&](const FString& Key, const TCHAR* En, const TCHAR* Nl)
	{
		const float KW = KeyCap(Key, CX, CY, 28.f * S, HudDim);
		Txt(FLabSettings::L(En, Nl), CX + KW + 12.f * S, CY + 3.f * S, LabStyle::Medium, 18.f, HudText);
		CY += 38.f * S;
	};
	Help(FLabSettings::L(TEXT("Drag"), TEXT("Slepen")), TEXT("move the map"), TEXT("kaart verschuiven"));
	Help(FLabSettings::L(TEXT("Wheel"), TEXT("Wiel")), TEXT("zoom"), TEXT("in- en uitzoomen"));
	Help(FLabSettings::L(TEXT("Click"), TEXT("Klik")), TEXT("a place or street: route there"), TEXT("op een plek of straat: route erheen"));
	Help(FLabSettings::L(TEXT("Right mouse"), TEXT("Rechtermuis")), TEXT("clear the route"), TEXT("route wissen"));
	Help(FLabSettings::KeyText(FLabSettings::Key(TEXT("k_map"))), TEXT("close"), TEXT("sluiten"));
}

void ALabHUD::MapMarker(int32 Place, float X, float Y, float Size, bool bLit)
{
	static const FLinearColor Cols[] = {HudAmber, HudBlue, FLinearColor(0.25f, 0.62f, 0.42f), FLinearColor(0.55f, 0.54f, 0.5f)};
	const float CX = X + Size * 0.5f, CY = Y + Size * 0.5f;
	MapIcon(24, CX, CY, Size + 7.f * Px, bLit ? FLinearColor::White : FLinearColor(0.f, 0.f, 0.f, 0.9f));
	MapIcon(24, CX, CY, Size + 2.f * Px, Cols[MapPlaces[Place].Kind]);
	MapIcon(MapPlaces[Place].Icon, CX, CY, Size * 0.72f, MapPlaces[Place].Kind == 1 ? FLinearColor::White : FLinearColor(0.005f, 0.005f, 0.005f));
}

void ALabHUD::MapIcon(int32 Cell, float X, float Y, float Size, const FLinearColor& C)
{
	if (!IconTex)
	{
		IconTex = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Lab/Map/T_KaartIconen.T_KaartIconen"));
	}
	if (IconTex)
	{
		DrawTexture(IconTex, X - Size * 0.5f, Y - Size * 0.5f, Size, Size, (Cell % 8) / 8.f, (Cell / 8) / 8.f, 0.125f, 0.125f, C, BLEND_Translucent);
	}
}

int32 ALabHUD::PlaceUnder(const FVector2D& At) const
{
	const int32 Line = MapRows.IndexOfByPredicate([&](const FBox2D& B) { return B.IsInside(At); });
	int32 Best = Line;
	double Near = 15. * Px;
	for (const TPair<int32, FVector2D>& P : PlaceSeen)
	{
		if (const double D = FVector2D::Distance(P.Value, At); Line == INDEX_NONE && D < Near)
		{
			Near = D;
			Best = P.Key;
		}
	}
	return Best;
}

void ALabHUD::MapPin(const FVector2D& At, bool bRemove)
{
	const bool bOnMap = FBox2D(MapAt, MapAt + MapSq).IsInside(At);
	const int32 Place = PlaceUnder(At);
	if (!bMapOpen || MapSizeM < 2000.f || (!bRemove && !bOnMap && Place == INDEX_NONE))
	{
		return;
	}
	Route.Reset();
	NextRoute = 0.0;
	bPin = !bRemove;
	const FVector2D UV = MapMid + ((At - MapAt) / MapSq.X - 0.5) / MapScale;
	Pin = Place != INDEX_NONE ? FVector2D(MapPlaces[Place].X, MapPlaces[Place].Y) : FVector2D(MapLeftM + UV.X * MapSizeM, MapTopM - UV.Y * MapSizeM);
}

void ALabHUD::OpenPanel(EPanel Which)
{
	APlayerController* PC = GetOwningPlayerController();
	if (Which == Panel || !PC)
	{
		return;
	}
	const APawn* Me = GetOwningPawn();
	if (ULabPlayerComponent* L = Me ? Me->FindComponentByClass<ULabPlayerComponent>() : nullptr; L && (Which == EPanel::Look || Panel == EPanel::Look))
	{
		Look[0] = L->Haircut;
		Look[1] = L->HairColour;
		Look[2] = L->Outfit;
		LookGroup = Which == EPanel::Look && ALabShop::LookService(L) == TEXT("clothes") ? 2 : 0;
		LookTurn = 0.f;
		L->TryLook(Look[0], Look[1], Which == EPanel::Look ? WornInShop() : Look[2]);      // closing: whatever was not paid for goes back
		L->Mirror(Which == EPanel::Look);
	}
	Panel = Which;
	bMapOpen = Which == EPanel::Map;
	bTutBook |= Which == EPanel::Book;
	Buttons.Reset();
	MapRows.Reset();
	MouseAt = FVector2D(-1.);
	bMapToMe |= bMapOpen;
	if (MapInput)
	{
		MapInput->RemoveFromParent();
		MapInput = nullptr;
	}
	if (Which != EPanel::None)
	{
		MapInput = CreateWidget<ULabKeypadInput>(PC, ULabKeypadInput::StaticClass());
		MapInput->Map = this;
		MapInput->AddToViewport(20);
		FInputModeUIOnly M;
		M.SetWidgetToFocus(MapInput->TakeWidget());
		PC->SetInputMode(M);
	}
	else
	{
		PC->SetInputMode(FInputModeGameOnly());
	}
	PC->SetShowMouseCursor(Which != EPanel::None);
}

void ALabHUD::MapMouse(const FVector2D& At, bool bDrag)
{
	if (bDrag && bMapOpen && MouseAt.X >= 0. && MapSq.X > 0.)
	{
		MapMid -= (At - MouseAt) / MapSq.X / MapScale;       // DrawMap keeps it inside the picture
	}
	MouseAt = At;
}

void ALabHUD::MapWheel(float Delta)
{
	if (Panel == EPanel::Alarm)
	{
		WakeAt = FMath::Fmod(WakeAt + (Delta > 0.f ? 0.5f : 23.5f), 24.f);
		return;
	}
	if (Panel == EPanel::Look)
	{
		LookTurn += Delta * 15.f;
		return;
	}
	if (Panel == EPanel::Book || Panel == EPanel::Cars)
	{
		PanelKey(Delta > 0.f ? EKeys::Up : EKeys::Down);
		return;
	}
	// the point under the cursor stays under the cursor
	const FVector2D Off = MapSq.X > 0. && FBox2D(MapAt, MapAt + MapSq).IsInside(MouseAt) ? (MouseAt - MapAt) / MapSq.X - 0.5 : FVector2D::ZeroVector;
	const FVector2D Under = MapMid + Off / MapScale;
	MapScale = FMath::Clamp(MapScale * FMath::Pow(1.3f, Delta), 1.f, 12.f);
	MapMid = Under - Off / MapScale;
}

void ALabHUD::MapClick(const FVector2D& At)
{
	MouseAt = At;
	for (int32 i = 0; i < Buttons.Num(); ++i)
	{
		if (Buttons[i].IsInside(At))
		{
			PanelButton(i);
			return;
		}
	}
	for (int32 i = 0; i < MapRows.Num(); ++i)
	{
		if (MapRows[i].IsInside(At))
		{
			MapMid = MapUV(FVector(MapPlaces[i].X * 100.f, -MapPlaces[i].Y * 100.f, 0.f));
			MapScale = FMath::Max(MapScale, 5.f);
			return;
		}
	}
}

void ALabHUD::ShowNotice(const FString& Text, float Seconds)
{
	const double Until = GetWorld()->GetRealTimeSeconds() + FMath::Max(Seconds, 4.f);
	FString Head, Body;
	// the end of a heist: the down screen says it large (the text comes from the server, so in the host's language)
	if (Text.StartsWith(TEXT("Caught by the police")) || Text.StartsWith(TEXT("Gepakt door de politie")))
	{
		bCaught = true;
		return;
	}
	// what somebody says (Guard: "Put that weapon away, please!", the police's shout) is a subtitle with the speaker
	if (Text.Split(TEXT(": \""), &Head, &Body) && Body.EndsWith(TEXT("\"")))
	{
		SubSpeaker = Head;
		SubLine = Body.LeftChop(1);
		SubUntil = Until;
		return;
	}
	if (Text.StartsWith(TEXT("POLI")))
	{
		SubSpeaker = FLabSettings::L(TEXT("Officer"), TEXT("Agent"));
		SubLine = Text;
		SubUntil = Until;
		return;
	}
	// the rest: a short message top right; "In the bag: golden chalice" gets its part before the colon as a small heading
	FLabToast T;
	T.Until = Until;
	if (!Text.Split(TEXT(": "), &T.Head, &T.Body))
	{
		T.Body = Text;
	}
	T.bAlert = T.Head == TEXT("ALARM");
	if (Text.StartsWith(FLabSettings::L(TEXT("The note says: "), TEXT("Op het briefje staat: "))))
	{
		NotedCode = T.Body;       // shown again at the keypad
	}
	if (Toasts.Num() && Toasts.Last().Body == T.Body)
	{
		Toasts.Last().Until = Until;      // the same thing again (E pressed twice): no second line
		return;
	}
	Toasts.Add(T);
}

void ALabHUD::OpenKeypad(AMuseumDoor* Door)
{
	APlayerController* PC = GetOwningPlayerController();
	if (!PC)
	{
		return;
	}
	// Rafi 1-12: no popup: the view goes to the real keypad on the wall and you press its keys there
	if (!KeypadView || KeypadView->IsActorBeingDestroyed())
	{
		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		KeypadView = GetWorld()->SpawnActor<ALabKeypadView>(SP);
	}
	if (KeypadView && KeypadView->Begin(PC, Door))
	{
		return;
	}
	if (KeypadView)
	{
		KeypadView->Destroy();
		KeypadView = nullptr;
	}
	if (!Keypad)        // no keypad prop at this door: the keypad on screen
	{
		Keypad = CreateWidget<ULabKeypadWidget>(PC, ULabKeypadWidget::StaticClass());
	}
	Keypad->Open(Door);
}

void ALabHUD::KeypadResult(bool bOk)
{
	if (KeypadView && !KeypadView->IsActorBeingDestroyed())
	{
		KeypadView->Result(bOk);
	}
	if (Keypad && Keypad->IsOpen())
	{
		Keypad->Result(bOk);
	}
}
