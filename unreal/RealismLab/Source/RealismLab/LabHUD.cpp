#include "LabHUD.h"

#include "Engine/Canvas.h"
#include "Blueprint/UserWidget.h"
#include "LabMenuWidget.h"
#include "LabSettings.h"
#include "LabKeypadWidget.h"
#include "LabKeypadView.h"
#include "LabPlanBoard.h"
#include "MuseumDoor.h"
#include "LabHeist.h"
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
	bMapOpen = FParse::Param(FCommandLine::Get(), TEXT("LabMap"));      // test: screenshot of the whole map
	FParse::Value(FCommandLine::Get(), TEXT("LabMapZoom="), MapZoom);  // test: 0-2
}

void ALabHUD::TogglePause()
{
	if (!PauseMenu || (StartMenu && StartMenu->IsOpen()))
	{
		return;
	}
	bMapOpen = false;     // Rafi 13-12 (and 14-12 again): Esc over the map closes the map and opens the menu; Continue leaves it closed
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
		Item.EnableShadow(FLinearColor(0.f, 0.f, 0.f, 0.6f));
		Canvas->DrawItem(Item);
	};
	Text(TEXT("THE LONG WAY OUT"), LabStyle::Condensed, 64.f, LabStyle::Text, SH - 265.f * S);
	Text(FLabSettings::L(TEXT("Loading the district"), TEXT("De wijk laden")) + (bStreamed ? TEXT("") : TEXT(" ...")),
	     LabStyle::Medium, 22.f, LabStyle::Dim, SH - 170.f * S);
	static const TCHAR* const TipsEn[] = {
		TEXT("V switches between first and third person."),
		TEXT("M opens the map; Esc closes it and pauses."),
		TEXT("By day a drawn weapon gets you a warning first. Put it away within 8 seconds."),
		TEXT("1 rifle, 2 pistol, 3 torch, X puts it away. T turns the torch on or off."),
		TEXT("Right mouse aims. With the torch it points the beam ahead."),
		TEXT("Guards notice you faster in the light. Stay in the shadows at night."),
		TEXT("Come up behind a guard unseen to take him down."),
		TEXT("F lifts a body. Hide them: a guard who finds a colleague raises the alarm."), TEXT("Q takes cover, G whistles to lure a guard.")};
	static const TCHAR* const TipsNl[] = {
		TEXT("V wisselt tussen first en third person."),
		TEXT("M opent de kaart; Esc sluit hem en pauzeert."),
		TEXT("Overdag krijg je met een getrokken wapen eerst een waarschuwing. Stop het binnen 8 seconden weg."),
		TEXT("1 geweer, 2 pistool, 3 zaklamp, X stopt het weg. T zet de zaklamp aan of uit."),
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
	const ULabCombatComponent* K = P ? P->FindComponentByClass<ULabCombatComponent>() : nullptr;
	// Rafi 2-12 settings: HUD Full / Minimal / Off, fps and ping top right
	const int32 Hud = FLabSettings::GetInt(TEXT("hud"));
	{
		FString Top;
		if (FLabSettings::GetInt(TEXT("fpsshow")) == 1)
		{
			extern ENGINE_API float GAverageFPS;
			Top += FString::Printf(TEXT("%d fps"), FMath::RoundToInt(GAverageFPS));
		}
		const APlayerState* MyPS = GetOwningPlayerController() ? GetOwningPlayerController()->PlayerState : nullptr;
		if (FLabSettings::GetInt(TEXT("ping")) == 1 && MyPS && GetWorld()->GetNetMode() == NM_Client)
		{
			Top += FString::Printf(TEXT("%s%d ms"), Top.IsEmpty() ? TEXT("") : TEXT("   "), FMath::RoundToInt(MyPS->GetPingInMilliseconds()));
		}
		if (!Top.IsEmpty())
		{
			float W, H;
			const float TS = Canvas->ClipY / 1080.f;
			GetTextSize(Top, W, H, GEngine->GetSmallFont(), 1.2f * TS);
			DrawText(Top, FLinearColor(1.f, 1.f, 1.f, 0.75f), Canvas->ClipX - W - 20.f * TS, 16.f * TS, GEngine->GetSmallFont(), 1.2f * TS);
		}
	}
	if (K && K->GetHurt() > 0.f)
	{
		// hit: a red edge that fades in about a second
		const FLinearColor Red(0.6f, 0.f, 0.f, 0.35f * K->GetHurt());
		const float E = Canvas->ClipY * 0.06f;
		DrawRect(Red, 0, 0, Canvas->ClipX, E);
		DrawRect(Red, 0, Canvas->ClipY - E, Canvas->ClipX, E);
		DrawRect(Red, 0, E, E, Canvas->ClipY - 2 * E);
		DrawRect(Red, Canvas->ClipX - E, E, E, Canvas->ClipY - 2 * E);
	}
	const bool bNotice = !Notice.IsEmpty() && GetWorld()->GetRealTimeSeconds() < NoticeUntil;
	if (K && K->IsDown())
	{
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.45f), 0, 0, Canvas->ClipX, Canvas->ClipY);
		float W, H;
		const FString T = bNotice ? Notice : K->IsBeingRevived() ? FLabSettings::L(TEXT("being helped up..."), TEXT("je wordt geholpen..."))      // "caught by the police" also shows while down
		                                      : FLabSettings::L(TEXT("DOWN - wait for help, or Enter: start over"), TEXT("NEERGESCHOTEN - wacht op hulp, of Enter: opnieuw beginnen"));
		GetTextSize(T, W, H, GEngine->GetLargeFont(), 2.f);
		DrawText(T, FLinearColor(0.85f, 0.1f, 0.1f), (Canvas->ClipX - W) * 0.5f, Canvas->ClipY * 0.4f, GEngine->GetLargeFont(), 2.f);
		return;
	}
	// what E does here, just under the crosshair's height (Rafi 1-12); a notice takes its place while it shows
	if (const ULabPlayerComponent* LPP = GetOwningPawn() ? GetOwningPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr; LPP && !bNotice
		&& !(GetOwningPlayerController() && GetOwningPlayerController()->GetViewTarget() && GetOwningPlayerController()->GetViewTarget()->IsA<ALabPlanBoard>())
		&& !(KeypadView && !KeypadView->IsActorBeingDestroyed() && GetOwningPlayerController() && GetOwningPlayerController()->GetViewTarget() == KeypadView))
	{
		// five times a second is plenty (it looks through every actor near you)
		if (GetWorld()->GetRealTimeSeconds() >= NextPromptAt)
		{
			NextPromptAt = GetWorld()->GetRealTimeSeconds() + 0.2;
			CachedPrompt = LPP->GetInteractPrompt();
		}
		const FString& Prompt = CachedPrompt;
		if (!Prompt.IsEmpty())
		{
			float W, H;
			const float PS = Canvas->ClipY / 1080.f * 1.15f;
			GetTextSize(Prompt, W, H, GEngine->GetMediumFont(), PS);
			const float X = (Canvas->ClipX - W) * 0.5f, Y = Canvas->ClipY * 0.62f;
			DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.45f), X - 12.f, Y - 6.f, W + 24.f, H + 12.f);
			DrawText(Prompt, FLinearColor(1.f, 1.f, 1.f, 0.92f), X, Y, GEngine->GetMediumFont(), PS);
		}
	}
	// heist: how close a guard is to spotting you (a thin bar that fills white -> amber -> red at the top), and once
	// the alarm is on the countdown to the police
	if (Hud != 2 && L)
	{
		const float TS = Canvas->ClipY / 1080.f;
		const float S = L->GetSeen();
		if (S > 0.02f)
		{
			const float W = 220.f * TS, Hh = 6.f * TS, X = (Canvas->ClipX - W) * 0.5f, Y = 64.f * TS;
			const FLinearColor Col = S < 0.5f ? FMath::Lerp(FLinearColor(1.f, 1.f, 1.f, 0.8f), FLinearColor(1.f, 0.7f, 0.15f, 0.9f), S * 2.f)
			                                  : FMath::Lerp(FLinearColor(1.f, 0.7f, 0.15f, 0.9f), FLinearColor(1.f, 0.1f, 0.05f, 1.f), (S - 0.5f) * 2.f);
			DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.4f), X - 2.f, Y - 2.f, W + 4.f, Hh + 4.f);
			DrawRect(Col, X + W * (1.f - S) * 0.5f, Y, W * S, Hh);         // grows from the middle out
			const ALabHeistState* HS = ALabHeistState::Get(GetWorld());
			const bool bDay = HS && !HS->bMuseumClosed;      // by day being seen is fine: say what is wrong
			const FString T = bDay && L->GetCarried() ? FLabSettings::L(TEXT("a guard sees your bag"), TEXT("een bewaker ziet je tas"))
			                  : bDay && (L->GetGearInHand() == 0 || L->GetGearInHand() == 1) ? FLabSettings::L(TEXT("a guard sees your weapon"), TEXT("een bewaker ziet je wapen"))
			                  : L->IsSeenByCamera() ? FLabSettings::L(TEXT("a camera is filming you"), TEXT("een camera filmt je"))
			                  : S < 0.6f ? FLabSettings::L(TEXT("a guard noticed something"), TEXT("een bewaker merkt iets"))
			                             : FLabSettings::L(TEXT("a guard sees you"), TEXT("een bewaker ziet je"));
			float TW, TH;
			GetTextSize(T, TW, TH, GEngine->GetSmallFont(), 1.1f * TS);
			DrawText(T, Col, (Canvas->ClipX - TW) * 0.5f, Y + Hh + 6.f * TS, GEngine->GetSmallFont(), 1.1f * TS);
		}
		// taking loot: a bar where the E line stands
		if (L->GetActionProgress() >= 0.f)
		{
			const float W = 260.f * TS, Hh = 8.f * TS, X = (Canvas->ClipX - W) * 0.5f, Y = Canvas->ClipY * 0.62f;
			DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.5f), X - 3.f, Y - 3.f, W + 6.f, Hh + 6.f);
			DrawRect(FLinearColor(0.95f, 0.92f, 0.85f, 0.95f), X, Y, W * L->GetActionProgress(), Hh);
		}
		// what the bag on your back is worth
		if (L->GetBagValue() > 0)
		{
			FString Num = FString::FromInt(L->GetBagValue());
			for (int32 i = Num.Len() - 3; i > 0; i -= 3)
			{
				Num.InsertAt(i, TEXT("."));
			}
			const FString T = FString::Printf(TEXT("%s  \u20AC %s"), *FLabSettings::L(TEXT("Loot"), TEXT("Buit")), *Num);
			float TW, TH;
			GetTextSize(T, TW, TH, GEngine->GetMediumFont(), 1.0f * TS);
			DrawText(T, FLinearColor(0.95f, 0.85f, 0.55f, 0.95f), Canvas->ClipX - TW - 24.f * TS, Canvas->ClipY - TH - 110.f * TS, GEngine->GetMediumFont(), 1.0f * TS);
		}
		const ALabHeistState* HS = ALabHeistState::Get(GetWorld());
		if (HS)
		{
			// the game clock, top right (Rafi 13-12: open by day, locked after closing time)
			const FString T = FString::Printf(TEXT("%02d:%02d   %s"), (int32)HS->Hour, (int32)(FMath::Frac(HS->Hour) * 60.f),
				HS->bMuseumClosed ? *FLabSettings::L(TEXT("museum closed"), TEXT("museum dicht")) : *FLabSettings::L(TEXT("museum open"), TEXT("museum open")));
			float TW, TH;
			GetTextSize(T, TW, TH, GEngine->GetSmallFont(), 1.2f * TS);
			DrawText(T, FLinearColor(1.f, 1.f, 1.f, 0.8f), Canvas->ClipX - TW - 20.f * TS, 44.f * TS, GEngine->GetSmallFont(), 1.2f * TS);   // under the fps line
		}
		if (HS && HS->IsAlarm())
		{
			const int32 Sec = FMath::CeilToInt(HS->PoliceIn());
			const FString T = Sec > 0
				? FString::Printf(TEXT("ALARM  -  %s %d:%02d"), *FLabSettings::L(TEXT("police in"), TEXT("politie over")), Sec / 60, Sec % 60)
				: FLabSettings::L(TEXT("ALARM  -  the police are here"), TEXT("ALARM  -  de politie is er"));
			const float Blink = 0.65f + 0.35f * FMath::Abs(FMath::Sin(GetWorld()->GetRealTimeSeconds() * 3.0));
			float TW, TH;
			GetTextSize(T, TW, TH, GEngine->GetMediumFont(), 1.2f * TS);
			DrawText(T, FLinearColor(1.f, 0.12f, 0.08f, Blink), (Canvas->ClipX - TW) * 0.5f, 22.f * TS, GEngine->GetMediumFont(), 1.2f * TS);
		}
	}
	if (bNotice)
	{
		float W, H;
		const float NS = Canvas->ClipY / 1080.f * 1.3f;
		GetTextSize(Notice, W, H, GEngine->GetMediumFont(), NS);
		const float X = (Canvas->ClipX - W) * 0.5f, Y = Canvas->ClipY * 0.72f;
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.55f), X - 14.f, Y - 8.f, W + 28.f, H + 16.f);
		DrawText(Notice, FLinearColor(1.f, 1.f, 1.f, 0.95f), X, Y, GEngine->GetMediumFont(), NS);
	}
	if (const ULabPlayerComponent* LP = GetOwningPawn() ? GetOwningPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr; LP && LP->GetSaldo() > 0 && Hud == 0)
	{
		// step 4: what you earned (bottom left, over the keycard line)
		const float CS = Canvas->ClipY / 1080.f;
		DrawText(FString::Printf(TEXT("%s: EUR %d"), *FLabSettings::L(TEXT("Balance"), TEXT("Saldo")), LP->GetSaldo()), FLinearColor(0.85f, 1.f, 0.8f, 0.85f), 28.f * CS, Canvas->ClipY - 80.f * CS, GEngine->GetSmallFont(), 1.2f * CS);
	}
	if (const ULabPlayerComponent* LP = GetOwningPawn() ? GetOwningPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr; LP && LP->GetCardLevel() > 0 && Hud == 0)
	{
		const float CS = Canvas->ClipY / 1080.f;
		DrawText(FLabSettings::L(TEXT("Keycard: level %d"), TEXT("Pasje: niveau %d")).Replace(TEXT("%d"), *FString::FromInt(LP->GetCardLevel())), FLinearColor(0.75f, 0.9f, 1.f, 0.85f), 28.f * CS, Canvas->ClipY - 50.f * CS, GEngine->GetSmallFont(), 1.2f * CS);
	}
	if (bMapOpen || (Hud == 0 && FLabSettings::GetInt(TEXT("minimap")) == 1))
	{
		if (!GetOwningPlayerController() || !Cast<ALabPlanBoard>(GetOwningPlayerController()->GetViewTarget()))      // not over the plan board
		{
			DrawMap(bMapOpen);
		}
	}
	if (bMapOpen)
	{
		return;       // no crosshair over the map
	}
	if (!L || L->GetGearInHand() == INDEX_NONE)
	{
		return;
	}
	if (K && K->IsInCover())
	{
		const float Sc = Canvas->ClipY / 1080.f * 1.1f;
		DrawText(FLabSettings::L(TEXT("in cover (%s: let go)"), TEXT("dekking (%s: los)")).Replace(TEXT("%s"), *FLabSettings::KeyText(FLabSettings::Key(TEXT("k_cover")))), FLinearColor(1.f, 1.f, 1.f, 0.7f), 40.f * Sc, Canvas->ClipY - 60.f * Sc, GEngine->GetMediumFont(), Sc);
	}
	if (K && K->GetMag() >= 0 && Hud < 2)
	{
		// ammo, bottom right: magazine / reserve (small, like a real HUD-less game would allow)
		const float Sc = Canvas->ClipY / 1080.f * 1.4f;
		// Rafi 30-11: also how many magazines are left: rounds in the gun, then one small bar per spare magazine
		const FString T = K->IsReloading() ? FLabSettings::L(TEXT("reloading..."), TEXT("herladen...")) : FString::Printf(TEXT("%d"), K->GetMag());
		float W, H;
		GetTextSize(T, W, H, GEngine->GetMediumFont(), Sc);
		const int32 Size = FMath::Max(1, K->GetMagSize());
		const int32 Mags = (K->GetReserve() + Size - 1) / Size;          // a part-full last one counts as a magazine
		const float BarW = 6.f * Sc, BarH = 16.f * Sc, Gap = 4.f * Sc;
		const float BarsW = Mags * (BarW + Gap);
		const float X = Canvas->ClipX - W - BarsW - 52.f * Sc, Y = Canvas->ClipY - H - 30.f * Sc;
		DrawText(T, FLinearColor(0.f, 0.f, 0.f, 0.6f), X + 2, Y + 2, GEngine->GetMediumFont(), Sc);
		DrawText(T, K->GetMag() == 0 ? FLinearColor(1.f, 0.3f, 0.2f) : FLinearColor(1.f, 1.f, 1.f, 0.9f), X, Y, GEngine->GetMediumFont(), Sc);
		for (int32 i = 0; i < Mags; ++i)
		{
			const float BX = X + W + 12.f * Sc + i * (BarW + Gap), BY = Y + (H - BarH) * 0.5f;
			DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.5f), BX + 1, BY + 1, BarW, BarH);
			DrawRect(Mags == 1 ? FLinearColor(1.f, 0.6f, 0.2f, 0.9f) : FLinearColor(1.f, 1.f, 1.f, 0.85f), BX, BY, BarW, BarH);
		}
		if (Mags == 0 && K->GetMag() >= 0)
		{
			DrawText(FLabSettings::L(TEXT("no magazines left"), TEXT("geen magazijnen meer")), FLinearColor(1.f, 0.3f, 0.2f, 0.9f), X + W + 12.f * Sc, Y + H * 0.2f, GEngine->GetSmallFont(), Sc);
		}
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
	const float Dot = 3.f * S;
	Box(C.X - Dot * 0.5f, C.Y - Dot * 0.5f, Dot, Dot);
	if (!L->IsAiming())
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
		DrawRect(FLinearColor(0.01f, 0.012f, 0.016f, 0.88f), 0, 0, Canvas->ClipX, Canvas->ClipY);
		Size = Canvas->ClipY * 0.88f;
		X = (Canvas->ClipX - Size) * 0.5f - 120.f * S;
		Y = (Canvas->ClipY - Size) * 0.5f;
		// stap 19: the Wereld is 6 km across: the mouse wheel zooms (whole world, the city, the streets with names readable)
		static const float Zooms[] = {1.f, 2.5f, 6.f};
		if (APlayerController* PC = GetOwningPlayerController(); PC && MapSizeM > 2000.f)
		{
			MapZoom = FMath::Clamp(MapZoom + (PC->WasInputKeyJustPressed(EKeys::MouseScrollUp) ? 1 : 0) - (PC->WasInputKeyJustPressed(EKeys::MouseScrollDown) ? 1 : 0), 0, 2);
		}
		UL = MapSizeM > 2000.f ? 1.f / Zooms[MapZoom] : 1.f;
		U0 = FMath::Clamp(Mine.X - UL * 0.5f, 0.f, 1.f - UL);
		V0 = FMath::Clamp(Mine.Y - UL * 0.5f, 0.f, 1.f - UL);
	}
	else
	{
		// minimap: 150 m across, north up, following you (held inside the picture at its edges)
		Size = 260.f * S;
		X = Y = 24.f * S;
		UL = FMath::Min(1.f, (MapSizeM > 2000.f ? 200.f : 150.f) / MapSizeM);   // the Wereld picture has fewer px per m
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
	OnScreen(Mine, At);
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
	DrawText(TEXT("N"), Cyan, X + Size * 0.5f - 5.f * S, Y + 4.f * S, GEngine->GetMediumFont(), (bFull ? 1.2f : 0.8f) * S);
	if (!bFull)
	{
		DrawText(FLabSettings::KeyText(FLabSettings::Key(TEXT("k_map"))) + FLabSettings::L(TEXT(": map"), TEXT(": kaart")), FLinearColor(1.f, 1.f, 1.f, 0.7f), X, Y + Size + 6.f * S, Font, S);
		return;
	}
	// legend, right of the map
	const float LX = X + Size + 30.f * S;
	float LY = Y + 10.f * S;
	DrawText(FLabSettings::L(TEXT("MAP"), TEXT("KAART")), Cyan, LX, LY, GEngine->GetLargeFont(), S);
	LY += 50.f * S;
	auto Row = [&](const FLinearColor& Col, const TCHAR* Text, bool bDot)
	{
		const float Q = 18.f * S;
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.8f), LX - 1.f, LY - 1.f, Q + 2.f, Q + 2.f);
		DrawRect(Col, LX + (bDot ? Q * 0.2f : 0.f), LY + (bDot ? Q * 0.2f : 0.f), bDot ? Q * 0.6f : Q, bDot ? Q * 0.6f : Q);
		DrawText(Text, FLinearColor(1.f, 1.f, 1.f, 0.95f), LX + Q + 12.f * S, LY - 2.f * S, Font, 1.3f * S);
		LY += 34.f * S;
	};
	Row(FLinearColor(1.f, 1.f, 1.f), *FLabSettings::L(TEXT("You (arrow: facing)"), TEXT("Jij (pijl: kijkrichting)")), false);
	Row(Others, *FLabSettings::L(TEXT("Other players"), TEXT("Andere spelers")), true);
	// the picture's own colours (tools/life/map_styles.py tactisch)
	auto C8 = [](int32 R8, int32 G8, int32 B8) { return FLinearColor(FColor(R8, G8, B8)); };
	Row(C8(52, 58, 66), *FLabSettings::L(TEXT("Buildings"), TEXT("Gebouwen")), false);
	Row(C8(78, 86, 94), *FLabSettings::L(TEXT("Streets"), TEXT("Straten")), false);
	Row(C8(44, 50, 56), *FLabSettings::L(TEXT("Pavements and quays"), TEXT("Stoepen en kades")), false);
	Row(C8(18, 44, 58), *FLabSettings::L(TEXT("Water"), TEXT("Water")), false);
	Row(C8(46, 74, 52), *FLabSettings::L(TEXT("Trees"), TEXT("Bomen")), true);
	LY += 20.f * S;
	DrawText(FLabSettings::KeyText(FLabSettings::Key(TEXT("k_map"))) + FLabSettings::L(TEXT(": close"), TEXT(": sluiten")), FLinearColor(1.f, 1.f, 1.f, 0.7f), LX, LY, Font, 1.2f * S);
	if (MapSizeM > 2000.f)
	{
		DrawText(FLabSettings::L(TEXT("Mouse wheel: zoom"), TEXT("Muiswiel: zoomen")), FLinearColor(1.f, 1.f, 1.f, 0.7f), LX, LY + 30.f * S, Font, 1.2f * S);
	}
}

void ALabHUD::ShowNotice(const FString& Text, float Seconds)
{
	Notice = Text;
	NoticeUntil = GetWorld()->GetRealTimeSeconds() + Seconds;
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
