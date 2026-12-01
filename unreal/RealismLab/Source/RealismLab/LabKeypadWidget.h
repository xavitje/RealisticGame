#pragma once

#include "Blueprint/UserWidget.h"
#include "LabKeypadWidget.generated.h"

class UTextBlock;
class AMuseumDoor;

/**
 * Rafi 1-12 ("sommige deuren alleen met pin of pasje"): the keypad of a museum door on screen, built in code like the
 * menus. Click the keys or type 0-9, Backspace erases, Enter = OK, Esc closes. The code goes to the server
 * (ULabPlayerComponent::ServerEnterCode); a wrong code flashes "FOUT" and clears.
 */
UCLASS()
class REALISMLAB_API ULabKeypadWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	void Open(AMuseumDoor* InDoor);
	void Close();
	bool IsOpen() const { return IsInViewport(); }
	/** From the server: the code was right (close) or wrong (show it, start again). */
	void Result(bool bOk);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

private:
	void Press(const FString& Key);
	void Refresh();
	UFUNCTION() void On0();
	UFUNCTION() void On1();
	UFUNCTION() void On2();
	UFUNCTION() void On3();
	UFUNCTION() void On4();
	UFUNCTION() void On5();
	UFUNCTION() void On6();
	UFUNCTION() void On7();
	UFUNCTION() void On8();
	UFUNCTION() void On9();
	UFUNCTION() void OnErase();
	UFUNCTION() void OnOk();
	UPROPERTY() TObjectPtr<UTextBlock> Display;
	UPROPERTY() TObjectPtr<UTextBlock> Status;
	TWeakObjectPtr<AMuseumDoor> Door;
	FString Typed;
};
