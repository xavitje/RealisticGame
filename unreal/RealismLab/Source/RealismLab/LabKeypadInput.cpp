#include "LabKeypadInput.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "LabKeypadView.h"
#include "LabHUD.h"
#include "LabPlanBoard.h"
#include "LabSettings.h"

TSharedRef<SWidget> ULabKeypadInput::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		// fully transparent: only there to receive the mouse and the keyboard
		UBorder* B = WidgetTree->ConstructWidget<UBorder>();
		B->SetBrushColor(FLinearColor(0.f, 0.f, 0.f, 0.f));
		WidgetTree->RootWidget = B;
	}
	SetIsFocusable(true);
	return Super::RebuildWidget();
}

// the mouse in viewport pixels (the widget fills the viewport; DPI scale removed)
static FVector2D ViewportPixel(const FGeometry& Geo, const FPointerEvent& E)
{
	const FVector2D Local = Geo.AbsoluteToLocal(E.GetScreenSpacePosition()), Size = Geo.GetLocalSize();
	FVector2D VP(1.f);
	if (GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->GetViewportSize(VP);
	}
	return FVector2D(Local.X / Size.X * VP.X, Local.Y / Size.Y * VP.Y);
}

FReply ULabKeypadInput::NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (Map.IsValid())
	{
		Map->MapMouse(ViewportPixel(InGeometry, InMouseEvent), bDragging);
		return FReply::Handled();
	}
	return Super::NativeOnMouseMove(InGeometry, InMouseEvent);
}

FReply ULabKeypadInput::NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	const FVector2D At = ViewportPixel(InGeometry, InMouseEvent);
	if (bDragging && Map.IsValid() && FVector2D::Distance(At, PressAt) < 6.)
	{
		Map->MapPin(At, false);
	}
	bDragging = false;
	return Map.IsValid() ? FReply::Handled().ReleaseMouseCapture() : Super::NativeOnMouseButtonUp(InGeometry, InMouseEvent);
}

FReply ULabKeypadInput::NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (Map.IsValid())
	{
		Map->MapWheel(InMouseEvent.GetWheelDelta());
		return FReply::Handled();
	}
	return Super::NativeOnMouseWheel(InGeometry, InMouseEvent);
}

FReply ULabKeypadInput::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (Map.IsValid())
	{
		PressAt = ViewportPixel(InGeometry, InMouseEvent);
		if (InMouseEvent.GetEffectingButton() == EKeys::RightMouseButton)
		{
			Map->MapPin(PressAt, true);
			return FReply::Handled();
		}
		bDragging = true;
		Map->MapClick(PressAt);
		return FReply::Handled().CaptureMouse(TakeWidget());
	}
	if ((View.IsValid() || Board.IsValid()) && InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton)
	{
		const FVector2D At = ViewportPixel(InGeometry, InMouseEvent);
		if (Board.IsValid())
		{
			Board->ClickAt(At);
			return FReply::Handled();
		}
		View->ClickAt(At);
		return FReply::Handled();
	}
	return Super::NativeOnMouseButtonDown(InGeometry, InMouseEvent);
}

FReply ULabKeypadInput::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (Map.IsValid())
	{
		Map->PanelKey(InKeyEvent.GetKey());
		return FReply::Handled();
	}
	if (Board.IsValid())
	{
		if (InKeyEvent.GetKey() == EKeys::Escape || InKeyEvent.GetKey() == FLabSettings::Key(TEXT("k_use")))
		{
			Board->End();
		}
		return FReply::Handled();
	}
	if (!View.IsValid())
	{
		return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
	}
	const FKey K = InKeyEvent.GetKey();
	static const FKey Digits[10] = {EKeys::Zero, EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine};
	static const FKey Pad[10] = {EKeys::NumPadZero, EKeys::NumPadOne, EKeys::NumPadTwo, EKeys::NumPadThree, EKeys::NumPadFour, EKeys::NumPadFive, EKeys::NumPadSix, EKeys::NumPadSeven, EKeys::NumPadEight, EKeys::NumPadNine};
	for (int32 i = 0; i < 10; ++i)
	{
		if (K == Digits[i] || K == Pad[i])
		{
			View->PressKey(i == 0 ? 10 : i - 1);      // key index: 1..9 are 0..8, 0 is 10
			return FReply::Handled();
		}
	}
	if (K == EKeys::BackSpace || K == EKeys::Delete)
	{
		View->PressKey(9);       // *
		return FReply::Handled();
	}
	if (K == EKeys::Enter)
	{
		View->PressKey(11);      // #
		return FReply::Handled();
	}
	if (K == EKeys::Escape || K == EKeys::E)
	{
		View->End();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}
