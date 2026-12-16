#pragma once

#include "Blueprint/UserWidget.h"
#include "LabKeypadInput.generated.h"

class ALabKeypadView;

/** An invisible full-screen widget that takes the mouse clicks and keys while ALabKeypadView is up. */
UCLASS()
class REALISMLAB_API ULabKeypadInput : public UUserWidget
{
	GENERATED_BODY()

public:
	TWeakObjectPtr<ALabKeypadView> View;
	TWeakObjectPtr<class ALabPlanBoard> Board;      // or the plan board (LabPlanBoard.h)

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
};
