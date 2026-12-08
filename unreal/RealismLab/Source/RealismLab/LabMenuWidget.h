#pragma once

#include "Blueprint/UserWidget.h"
#include "LabMenuWidget.generated.h"

class UVerticalBox;
class UEditableTextBox;
class UTextBlock;

UENUM()
enum class ELabMenu : uint8
{
	Start,     // at launch, over the Wijk
	Pause,     // Esc during play
};

/**
 * Game M2 (Rafi 29-11: "voor M2 wil ik ook een startmenu en pauzemenu"): both menus, built in code (no widget
 * blueprint): a dimmed view of the Wijk with a column of plain buttons.
 *   Start: Spelen | Online hosten (others can join) | Meedoen (IP address) | Instellingen | Afsluiten
 *   Pause: Verder | ... | Instellingen | Naar het startmenu | Afsluiten       (pauses the game only when playing alone)
 */
UCLASS()
class REALISMLAB_API ULabMenuWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	void Setup(ELabMenu InMode) { Mode = InMode; }
	/** Show/hide with the right input mode, cursor and pause. */
	void Open();
	void Close();
	bool IsOpen() const { return IsInViewport(); }
	ELabMenu GetMode() const { return Mode; }
	/** Test: -LabSettings opens the settings over the pause menu. */
	void OpenSettings() { OnSettings(); }

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

private:
	/** Rafi 2-12: English or Dutch (settings); each text keeps both so a language switch can redo them. */
	UTextBlock* AddButton(UVerticalBox* Box, const TCHAR* En, const TCHAR* Nl, FName Handler);
	UTextBlock* AddLabel(UVerticalBox* Box, const TCHAR* En, const TCHAR* Nl, float Size, bool bTitle, const FLinearColor& Color, const FMargin& Pad);
	void RefreshTexts();
	struct FText2 { TWeakObjectPtr<UTextBlock> T; FString En, Nl; };
	TArray<FText2> Texts;
	FDelegateHandle ChangedHandle;
	UFUNCTION() void OnSettings();
	UPROPERTY() TObjectPtr<class ULabSettingsWidget> Settings;
	UFUNCTION() void OnPlay();
	UFUNCTION() void OnHost();
	UFUNCTION() void OnJoin();
	UFUNCTION() void OnConnect();
	UFUNCTION() void OnToStart();
	UFUNCTION() void OnQuit();
	UFUNCTION() void OnSight();
	UFUNCTION() void OnRespawn();
	UFUNCTION() void OnEnemies();
	UFUNCTION() void OnSuppressor();
	void RefreshLoadout();
	class ULabPlayerComponent* Player() const;
	UPROPERTY() TObjectPtr<UTextBlock> SightLabel;
	UPROPERTY() TObjectPtr<UTextBlock> SuppressorLabel;

	ELabMenu Mode = ELabMenu::Start;
	UPROPERTY() TObjectPtr<UVerticalBox> JoinRow;
	UPROPERTY() TObjectPtr<UEditableTextBox> Address;
	UPROPERTY() TObjectPtr<UTextBlock> Note;
};
