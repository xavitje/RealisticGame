#include "Modules/ModuleManager.h"

#include "LabSettings.h"
#include "LabStart.h"
#include "Misc/Paths.h"
#include "MoviePlayer.h"
#include "UObject/UObjectGlobals.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Text/STextBlock.h"

/**
 * Rafi 30-11: "een splash screen van Lowland Games ... loading screen bij starten": the studio's name while the start screen
 * loads, SLabLoading (LabStart.h) while the city loads. After the map is in, ALabHUD keeps the same loading screen up until the
 * meshes and textures have streamed in (cars and people looked broken in the first seconds).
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
		FCoreUObjectDelegates::PreLoadMap.AddRaw(this, &FRealismLabModule::BeginLoad);
	}

private:
	void BeginLoad(const FString& MapName)
	{
		if (!IsMoviePlayerEnabled() || GIsEditor)
		{
			return;
		}
		const bool bStart = FPaths::GetBaseFilename(MapName) == TEXT("Entry");
		static bool bStudio = false;
		FLoadingScreenAttributes A;
		A.bAutoCompleteWhenLoadingCompletes = true;
		A.bAllowEngineTick = false;
		if (!bStart)
		{
			A.WidgetLoadingScreen = SNew(SLabLoading);
		}
		else
		{
			A.MinimumLoadingScreenDisplayTime = bStudio ? 0.f : 4.f;      // the studio name stays up long enough to read, once
			A.WidgetLoadingScreen =
				SNew(SBorder)
				.BorderBackgroundColor(FLinearColor::Black)
				.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
				.HAlign(HAlign_Center)
				.VAlign(VAlign_Center)
				[
					SNew(STextBlock)
					.Text(FText::FromString(bStudio ? TEXT("") : TEXT("LOWLAND GAMES")))
					.Font(LabStyle::Font(LabStyle::Condensed, 54.f))
					.ColorAndOpacity(LabStyle::Text)
				];
			bStudio = true;
		}
		GetMoviePlayer()->SetupLoadingScreen(A);
	}
};

IMPLEMENT_PRIMARY_GAME_MODULE(FRealismLabModule, RealismLab, "RealismLab");
