#include "Modules/ModuleManager.h"

#include "HAL/PlatformTime.h"
#include "MoviePlayer.h"
#include "UObject/UObjectGlobals.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

/**
 * Rafi 30-11: "een splash screen van Lowland Games ... loading screen bij starten": while the Wijk loads (and every
 * later map load) a black screen: first the studio's name, then the game's name and "laden...". After the map is in,
 * ALabHUD keeps a dark "laden" cover up until the meshes and textures have streamed in (cars and people looked broken
 * in the first seconds).
 */
class FRealismLabModule : public FDefaultGameModuleImpl
{
public:
	virtual void StartupModule() override
	{
		if (IsRunningDedicatedServer() || IsRunningCommandlet())
		{
			return;
		}
		Start = FPlatformTime::Seconds();
		FCoreUObjectDelegates::PreLoadMap.AddRaw(this, &FRealismLabModule::BeginLoad);
	}

private:
	double Start = 0.0;

	void BeginLoad(const FString& MapName)
	{
		if (!IsMoviePlayerEnabled() || GIsEditor)
		{
			return;
		}
		const double S = Start;
		FLoadingScreenAttributes A;
		A.bAutoCompleteWhenLoadingCompletes = true;
		A.MinimumLoadingScreenDisplayTime = 4.f;      // the studio name stays up long enough to read
		A.bAllowEngineTick = false;
		auto Splash = [S]() { return FPlatformTime::Seconds() - S < 6.0; };      // the studio name the first seconds after launch
		A.WidgetLoadingScreen =
			SNew(SBorder)
			.BorderBackgroundColor(FLinearColor::Black)
			.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
			.HAlign(HAlign_Center)
			.VAlign(VAlign_Center)
			[
				SNew(SOverlay)
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
				[
					SNew(STextBlock)
					.Text(FText::FromString(TEXT("LOWLAND GAMES")))
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 54))
					.ColorAndOpacity(FLinearColor(0.92f, 0.9f, 0.86f))
					.Visibility_Lambda([Splash]() { return Splash() ? EVisibility::Visible : EVisibility::Collapsed; })
				]
				+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)
				[
					SNew(STextBlock)
					.Text(FText::FromString(TEXT("THE LONG WAY OUT\n\n               laden...")))
					.Font(FCoreStyle::GetDefaultFontStyle("Regular", 30))
					.ColorAndOpacity(FLinearColor(0.75f, 0.73f, 0.7f))
					.Visibility_Lambda([Splash]() { return Splash() ? EVisibility::Collapsed : EVisibility::Visible; })
				]
			];
		GetMoviePlayer()->SetupLoadingScreen(A);
	}
};

IMPLEMENT_PRIMARY_GAME_MODULE(FRealismLabModule, RealismLab, "RealismLab");
