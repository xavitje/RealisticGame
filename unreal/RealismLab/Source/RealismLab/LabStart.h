#pragma once

#include "Blueprint/UserWidget.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "Widgets/SCompoundWidget.h"
#include "LabStart.generated.h"

class SBox;
class ULabSave;
struct FSlateBrush;

/** Rafi 31-12: one loading screen for the whole wait, first by the movie player (RealismLab.cpp), then over the world (ALabHUD):
 *  a picture from the game, the world's name, the place, a tip and a bar. */
namespace LabLoading
{
	/** A picture file in Content/Splash; null when it is not there. Files, not textures: the movie player draws them while a map loads. */
	const FSlateBrush* Picture(const FString& File);
	/** The next loading screen: the name of the world, another picture, the bar at nothing. */
	void Next(const FString& World);
	/** The world stands: the next bar is timed by this one. */
	void Done();
}

class SLabLoading : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SLabLoading) {}
	SLATE_END_ARGS()
	void Construct(const FArguments&);
};

/** The start screen's own empty world (/Engine/Maps/Entry, DefaultEngine.ini): the city only loads when you play. */
UCLASS()
class REALISMLAB_API ALabStartMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ALabStartMode();
};

UCLASS()
class REALISMLAB_API ALabStartHUD : public AHUD
{
	GENERATED_BODY()

protected:
	virtual void BeginPlay() override;

private:
	UPROPERTY() TObjectPtr<class ULabStartWidget> Menu;
};

/**
 * Rafi 31-12: "een mooi startscherm met opties zoals continue game, load game (daarin optie voor new game te starten), join game,
 * settings en quit game", and choosing one of the characters, once per world. The choice also comes up over the loading screen
 * the first time you are in a friend's world (Choose). Built in Slate like the settings; mouse, or arrows, Enter and Esc.
 */
UCLASS()
class REALISMLAB_API ULabStartWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	void Open();
	/** In a friend's world: only the choice. */
	void Choose(ULabSave* InWorld);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual void ReleaseSlateResources(bool bReleaseChildren) override;

private:
	enum class EPage : uint8 { Main, Load, Join, Choose };
	void Show(EPage To);
	void Fill();
	void Focus();
	void Back();
	void Move(int32 By);
	void Press();
	void Play(ULabSave* S);
	void Chosen();
	void DeleteWorld();
	void SearchAgain();

	TSharedRef<SWidget> MainPage();
	TSharedRef<SWidget> LoadPage();
	TSharedRef<SWidget> JoinPage();
	TSharedRef<SWidget> ChoosePage();
	/** A line you can choose; hover and the arrows light it, a click or Enter does it. */
	TSharedRef<SWidget> Line(const TSharedRef<SWidget>& Inside, TFunction<void()> Do);
	TSharedRef<SWidget> WorldLine(const FString& Who, const FString& Title, const FString& Under, const FString& Right, const FString& RightUnder, TFunction<void()> Do);

	EPage Page = EPage::Main;
	int32 At = 0;
	TArray<TFunction<void()>> Lines;
	TArray<TWeakPtr<SWidget>> LineWidgets;
	TSharedPtr<SBox> Body;
	TSharedPtr<class SScrollBox> Scroll;
	bool bInWorld = false;
	int32 AskDelete = INDEX_NONE;            // DEL once: asks; twice: gone
	FTimerHandle SearchTimer;
	FDelegateHandle OnlineHandle, TextHandle;
	UPROPERTY() TObjectPtr<ULabSave> For;    // whose character is being chosen
	UPROPERTY() TArray<TObjectPtr<ULabSave>> Worlds;
	UPROPERTY() TObjectPtr<class ULabSettingsWidget> Settings;
};
