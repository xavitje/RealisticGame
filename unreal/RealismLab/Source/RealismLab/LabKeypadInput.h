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
	TWeakObjectPtr<class ALabHUD> Map;              // or the big map: drag, wheel, click

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

private:
	bool bDragging = false;
	FVector2D PressAt = FVector2D::ZeroVector;      // a press that hardly moves is a click on the map, not a drag
};
