#pragma once

#include "Blueprint/UserWidget.h"
#include "LabMenuWidget.generated.h"

class UVerticalBox;
class UTextBlock;

/**
 * Game M2 (Rafi 29-11: "voor M2 wil ik ook een startmenu en pauzemenu"): the pause menu, built in code (no widget blueprint): a
 * dimmed view of the street with a column of plain buttons. It stops the world only when nobody else is in it.
 * The start screen is ULabStartWidget (LabStart.h).
 */
UCLASS()
class REALISMLAB_API ULabMenuWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	/** Show/hide with the right input mode, cursor and pause. */
	void Open();
	void Close();
	bool IsOpen() const { return IsInViewport(); }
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
};
