#include "LabHUD.h"

#include "Engine/Canvas.h"
#include "Blueprint/UserWidget.h"
#include "LabMenuWidget.h"
#include "ContentStreaming.h"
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
	if (Canvas && !bWorldReady)
	{
		// Rafi 30-11: "ik heb het idee dat soms niet alles goed inlaadt": a dark cover until the meshes and textures of
		// what the camera sees have streamed in (nothing wanted for 2 s), at most 45 s
		const double Now = GetWorld()->GetRealTimeSeconds();
		const int32 Wanting = IStreamingManager::Get().GetNumWantingResources();
		if (Wanting > 0)
		{
			QuietSince = Now;
		}
		bWorldReady = (Now - QuietSince > 2.0 && Now > 6.0) || Now > 45.0;
		DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.94f), 0, 0, Canvas->ClipX, Canvas->ClipY);
		const FString T = FString::Printf(TEXT("THE LONG WAY OUT\n\nde wijk laden...  (%d)"), Wanting);
		float W, H;
		GetTextSize(T, W, H, GEngine->GetLargeFont(), 1.6f);
		DrawText(T, FLinearColor(0.8f, 0.78f, 0.74f), (Canvas->ClipX - W) * 0.5f, (Canvas->ClipY - H) * 0.5f, GEngine->GetLargeFont(), 1.6f);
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
		const FString T = K->IsBeingRevived() ? TEXT("je wordt geholpen...")
		                                      : TEXT("NEERGESCHOTEN - wacht op hulp, of Enter: opnieuw beginnen");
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
		// Rafi 30-11: also how many magazines are left: rounds in the gun, then one small bar per spare magazine
		const FString T = K->IsReloading() ? TEXT("herladen...") : FString::Printf(TEXT("%d"), K->GetMag());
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
			DrawText(TEXT("geen magazijnen meer"), FLinearColor(1.f, 0.3f, 0.2f, 0.9f), X + W + 12.f * Sc, Y + H * 0.2f, GEngine->GetSmallFont(), Sc);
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
