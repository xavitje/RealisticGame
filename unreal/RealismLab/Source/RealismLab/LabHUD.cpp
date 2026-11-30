#include "LabHUD.h"

#include "Engine/Canvas.h"
#include "Blueprint/UserWidget.h"
#include "LabMenuWidget.h"
#include "GameFramework/Pawn.h"
#include "LabCombatComponent.h"
#include "LabPlayerComponent.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"

void ALabHUD::BeginPlay()
{
	Super::BeginPlay();
	APlayerController* PC = GetOwningPlayerController();
	if (!PC || !PC->IsLocalController())
	{
		return;
	}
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
	}
}

void ALabHUD::TogglePause()
{
	if (!PauseMenu || (StartMenu && StartMenu->IsOpen()))
	{
		return;
	}
	PauseMenu->IsOpen() ? PauseMenu->Close() : PauseMenu->Open();
}

void ALabHUD::DrawHUD()
{
	Super::DrawHUD();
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
	if (K && K->IsDown())
	{
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.45f), 0, 0, Canvas->ClipX, Canvas->ClipY);
		float W, H;
		const FString T = K->IsBeingRevived() ? TEXT("je wordt geholpen...") : TEXT("NEERGESCHOTEN - wacht op hulp (E)");
		GetTextSize(T, W, H, GEngine->GetLargeFont(), 2.f);
		DrawText(T, FLinearColor(0.85f, 0.1f, 0.1f), (Canvas->ClipX - W) * 0.5f, Canvas->ClipY * 0.4f, GEngine->GetLargeFont(), 2.f);
		return;
	}
	if (!L || L->GetGearInHand() == INDEX_NONE)
	{
		return;
	}
	if (K && K->IsInCover())
	{
		const float Sc = Canvas->ClipY / 1080.f * 1.1f;
		DrawText(TEXT("dekking (Q: los)"), FLinearColor(1.f, 1.f, 1.f, 0.7f), 40.f * Sc, Canvas->ClipY - 60.f * Sc, GEngine->GetMediumFont(), Sc);
	}
	if (K && K->GetMag() >= 0)
	{
		// ammo, bottom right: magazine / reserve (small, like a real HUD-less game would allow)
		const float Sc = Canvas->ClipY / 1080.f * 1.4f;
		const FString T = K->IsReloading() ? TEXT("herladen...") : FString::Printf(TEXT("%d / %d"), K->GetMag(), K->GetReserve());
		float W, H;
		GetTextSize(T, W, H, GEngine->GetMediumFont(), Sc);
		const float X = Canvas->ClipX - W - 40.f * Sc, Y = Canvas->ClipY - H - 30.f * Sc;
		DrawText(T, FLinearColor(0.f, 0.f, 0.f, 0.6f), X + 2, Y + 2, GEngine->GetMediumFont(), Sc);
		DrawText(T, K->GetMag() == 0 ? FLinearColor(1.f, 0.3f, 0.2f) : FLinearColor(1.f, 1.f, 1.f, 0.9f), X, Y, GEngine->GetMediumFont(), Sc);
	}
	const float S = Canvas->ClipY / 1080.f;           // same size on every screen height
	if (L->GetScopeAlpha() > 0.9f)
	{
		// Rafi 30-11: a red dot, not a sniper scope: the world stays visible around a small reflex window with a dark
		// housing (thick at the bottom) and a red dot in the middle
		const float Cx = Canvas->ClipX * 0.5f, Cy = Canvas->ClipY * 0.5f;
		const float W = Canvas->ClipY * 0.30f, H = Canvas->ClipY * 0.22f;     // the glass
		const FLinearColor Frame(0.03f, 0.03f, 0.03f, 1.f);
		const float T = 10.f * S;
		DrawRect(FLinearColor(0.35f, 0.5f, 0.6f, 0.06f), Cx - W * 0.5f, Cy - H * 0.5f, W, H);       // a hint of coated glass
		DrawRect(Frame, Cx - W * 0.5f - T, Cy - H * 0.5f - T, W + 2 * T, T);                       // top
		DrawRect(Frame, Cx - W * 0.5f - T, Cy - H * 0.5f, T, H);                                     // left
		DrawRect(Frame, Cx + W * 0.5f, Cy - H * 0.5f, T, H);                                         // right
		DrawRect(Frame, Cx - W * 0.5f - T * 2.f, Cy + H * 0.5f, W + 4 * T, Canvas->ClipY * 0.5f);   // body and mount below
		const float D = 4.f * S;
		DrawRect(FLinearColor(1.f, 0.15f, 0.05f, 0.35f), Cx - D, Cy - D, 2 * D, 2 * D);               // glow
		DrawRect(FLinearColor(1.f, 0.2f, 0.05f, 1.f), Cx - D * 0.5f, Cy - D * 0.5f, D, D);            // dot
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
