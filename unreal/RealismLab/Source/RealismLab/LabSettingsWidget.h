#pragma once

#include "Blueprint/UserWidget.h"
#include "LabSettings.h"
#include "LabSettingsWidget.generated.h"

class SBox;

/**
 * Rafi 2-12: the settings menu (design canvas "Settings menu - The Long Way Out"): tabs General .. Accessibility,
 * categories per tab, a description panel with the cost of each graphics setting, quality presets, English/Dutch.
 * Opened from the start and the pause menu (which waits hidden behind it). Built in Slate in code, like the other menus.
 * Changes show at once; Apply saves them, Back without Apply puts the old ones back. A new resolution or window mode
 * asks to be kept within 15 seconds, else it goes back by itself.
 */
UCLASS()
class REALISMLAB_API ULabSettingsWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	void OpenFrom(UUserWidget* Menu);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnPreviewMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual void ReleaseSlateResources(bool bReleaseChildren) override;

private:
	void Fill();                 // (re)builds the page: on open, a tab or the language changing
	TSharedRef<SWidget> Row(const FLabSetting& S);
	void Step(const FLabSetting& S, int32 Dir);
	void Back();
	void Apply();
	void ResetTab();
	void EndConfirm(bool bKeep);
	void Close();
	const FLabSetting& Focused() const;

	TSharedPtr<SBox> Page;
	TWeakObjectPtr<UUserWidget> ReturnTo;
	int32 Tab = 0;
	FName Focus;
	FName Waiting;               // a key row waiting for its new key
	FString Note;
	FLabSettings::FSnapshot Saved;          // as at opening / the last Apply
	double ConfirmUntil = 0.0;
	TMap<FName, float> DisplayBefore;       // res, win, hdr before the Apply that changed them
	FDelegateHandle ChangedHandle;
};
