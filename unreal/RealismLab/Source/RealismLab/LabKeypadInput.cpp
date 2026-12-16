#include "LabKeypadInput.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "LabKeypadView.h"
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

FReply ULabKeypadInput::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if ((View.IsValid() || Board.IsValid()) && InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton)
	{
		// the click in viewport pixels (the widget fills the viewport; DPI scale removed)
		const FVector2D Local = InGeometry.AbsoluteToLocal(InMouseEvent.GetScreenSpacePosition());
		const FVector2D Size = InGeometry.GetLocalSize();
		FVector2D VP(1.f);
		if (GEngine && GEngine->GameViewport)
		{
			GEngine->GameViewport->GetViewportSize(VP);
		}
		const FVector2D At(Local.X / Size.X * VP.X, Local.Y / Size.Y * VP.Y);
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
