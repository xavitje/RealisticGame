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
 *   Start: Spelen | Online hosten (others can join) | Meedoen (IP address) | Afsluiten
 *   Pause: Verder | Naar het startmenu | Afsluiten       (pauses the game only when playing alone)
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

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

private:
	UTextBlock* AddButton(UVerticalBox* Box, const FText& Label, FName Handler);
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
