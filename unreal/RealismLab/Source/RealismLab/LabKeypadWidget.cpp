#include "LabKeypadWidget.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "LabPlayerComponent.h"
#include "MuseumDoor.h"

namespace
{
	UTextBlock* KeyLabel(UWidgetTree* T, const FString& Text, int32 Size, const FLinearColor& Color)
	{
		UTextBlock* L = T->ConstructWidget<UTextBlock>();
		L->SetText(FText::FromString(Text));
		FSlateFontInfo F = L->GetFont();
		F.Size = Size;
		L->SetFont(F);
		L->SetColorAndOpacity(FSlateColor(Color));
		L->SetJustification(ETextJustify::Center);
		return L;
	}
}

TSharedRef<SWidget> ULabKeypadWidget::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		UOverlay* Root = WidgetTree->ConstructWidget<UOverlay>();
		WidgetTree->RootWidget = Root;
		// a steel keypad in the middle of the screen, the street dimmed behind it
		UBorder* Dim = WidgetTree->ConstructWidget<UBorder>();
		Dim->SetBrushColor(FLinearColor(0.f, 0.f, 0.f, 0.35f));
		UOverlaySlot* DS = Root->AddChildToOverlay(Dim);
		DS->SetHorizontalAlignment(HAlign_Fill);
		DS->SetVerticalAlignment(VAlign_Fill);
		UBorder* Pad = WidgetTree->ConstructWidget<UBorder>();
		Pad->SetBrushColor(FLinearColor(0.11f, 0.12f, 0.13f, 0.97f));
		Pad->SetPadding(FMargin(26.f));
		UOverlaySlot* PS = Root->AddChildToOverlay(Pad);
		PS->SetHorizontalAlignment(HAlign_Center);
		PS->SetVerticalAlignment(VAlign_Center);
		UVerticalBox* Col = WidgetTree->ConstructWidget<UVerticalBox>();
		Pad->SetContent(Col);
		Col->AddChildToVerticalBox(KeyLabel(WidgetTree, TEXT("CODESLOT"), 14, FLinearColor(0.6f, 0.62f, 0.64f)));
		// the little display: green digits on black
		UBorder* Screen = WidgetTree->ConstructWidget<UBorder>();
		Screen->SetBrushColor(FLinearColor(0.01f, 0.02f, 0.015f, 1.f));
		Screen->SetPadding(FMargin(18.f, 8.f));
		Display = KeyLabel(WidgetTree, TEXT(""), 30, FLinearColor(0.35f, 1.f, 0.45f));
		Screen->SetContent(Display);
		UVerticalBoxSlot* SS = Col->AddChildToVerticalBox(Screen);
		SS->SetPadding(FMargin(0.f, 8.f, 0.f, 14.f));
		const TCHAR* Rows[4][3] = {{TEXT("1"), TEXT("2"), TEXT("3")}, {TEXT("4"), TEXT("5"), TEXT("6")},
		                           {TEXT("7"), TEXT("8"), TEXT("9")}, {TEXT("C"), TEXT("0"), TEXT("OK")}};
		const FName Handlers[4][3] = {{TEXT("On1"), TEXT("On2"), TEXT("On3")}, {TEXT("On4"), TEXT("On5"), TEXT("On6")},
		                              {TEXT("On7"), TEXT("On8"), TEXT("On9")}, {TEXT("OnErase"), TEXT("On0"), TEXT("OnOk")}};
		for (int32 r = 0; r < 4; ++r)
		{
			UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>();
			for (int32 c = 0; c < 3; ++c)
			{
				UButton* B = WidgetTree->ConstructWidget<UButton>();
				const bool bOk = r == 3 && c == 2, bErase = r == 3 && c == 0;
				B->SetBackgroundColor(bOk ? FLinearColor(0.05f, 0.25f, 0.08f) : bErase ? FLinearColor(0.3f, 0.06f, 0.05f) : FLinearColor(0.22f, 0.23f, 0.24f));
				if (UButtonSlot* BS = Cast<UButtonSlot>(B->AddChild(KeyLabel(WidgetTree, Rows[r][c], 24, FLinearColor(0.95f, 0.95f, 0.93f)))))
				{
					BS->SetPadding(FMargin(24.f, 12.f));
				}
				FScriptDelegate D;
				D.BindUFunction(this, Handlers[r][c]);
				B->OnClicked.Add(D);
				UHorizontalBoxSlot* HS = Row->AddChildToHorizontalBox(B);
				HS->SetPadding(FMargin(4.f));
				HS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			}
			Col->AddChildToVerticalBox(Row);
		}
		Status = KeyLabel(WidgetTree, TEXT("Esc: weg"), 13, FLinearColor(0.6f, 0.62f, 0.64f));
		UVerticalBoxSlot* TS = Col->AddChildToVerticalBox(Status);
		TS->SetPadding(FMargin(0.f, 12.f, 0.f, 0.f));
	}
	return Super::RebuildWidget();
}

void ULabKeypadWidget::Open(AMuseumDoor* InDoor)
{
	APlayerController* PC = GetOwningPlayer();
	if (!PC)
	{
		return;
	}
	Door = InDoor;
	Typed.Empty();
	if (!IsInViewport())
	{
		AddToViewport(20);
	}
	Refresh();
	if (Status)
	{
		Status->SetText(FText::FromString(TEXT("Esc: weg")));
	}
	FInputModeUIOnly M;
	M.SetWidgetToFocus(TakeWidget());
	PC->SetInputMode(M);
	PC->SetShowMouseCursor(true);
}

void ULabKeypadWidget::Close()
{
	RemoveFromParent();
	if (APlayerController* PC = GetOwningPlayer())
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}
}

void ULabKeypadWidget::Result(bool bOk)
{
	if (bOk)
	{
		Close();
		return;
	}
	Typed.Empty();
	Refresh();
	if (Status)
	{
		Status->SetText(FText::FromString(TEXT("FOUT - probeer opnieuw")));
		Status->SetColorAndOpacity(FSlateColor(FLinearColor(1.f, 0.25f, 0.2f)));
	}
}

void ULabKeypadWidget::Refresh()
{
	if (Display)
	{
		// the digits as stars, like a real keypad; dashes for the places still empty (4-digit codes)
		FString S;
		for (int32 i = 0; i < FMath::Max(4, Typed.Len()); ++i)
		{
			S += i < Typed.Len() ? TEXT("*") : TEXT("-");
			S += TEXT(" ");
		}
		Display->SetText(FText::FromString(S.TrimEnd()));
	}
}

void ULabKeypadWidget::Press(const FString& Key)
{
	if (Typed.Len() < 8)
	{
		Typed += Key;
		Refresh();
	}
}

void ULabKeypadWidget::On0() { Press(TEXT("0")); }
void ULabKeypadWidget::On1() { Press(TEXT("1")); }
void ULabKeypadWidget::On2() { Press(TEXT("2")); }
void ULabKeypadWidget::On3() { Press(TEXT("3")); }
void ULabKeypadWidget::On4() { Press(TEXT("4")); }
void ULabKeypadWidget::On5() { Press(TEXT("5")); }
void ULabKeypadWidget::On6() { Press(TEXT("6")); }
void ULabKeypadWidget::On7() { Press(TEXT("7")); }
void ULabKeypadWidget::On8() { Press(TEXT("8")); }
void ULabKeypadWidget::On9() { Press(TEXT("9")); }

void ULabKeypadWidget::OnErase()
{
	Typed.Empty();
	Refresh();
}

void ULabKeypadWidget::OnOk()
{
	const APlayerController* PC = GetOwningPlayer();
	ULabPlayerComponent* L = PC && PC->GetPawn() ? PC->GetPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr;
	if (L && Door.IsValid() && !Typed.IsEmpty())
	{
		L->ServerEnterCode(Door.Get(), Typed);
	}
}

FReply ULabKeypadWidget::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey K = InKeyEvent.GetKey();
	static const FKey Digits[10] = {EKeys::Zero, EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight, EKeys::Nine};
	static const FKey Pad[10] = {EKeys::NumPadZero, EKeys::NumPadOne, EKeys::NumPadTwo, EKeys::NumPadThree, EKeys::NumPadFour, EKeys::NumPadFive, EKeys::NumPadSix, EKeys::NumPadSeven, EKeys::NumPadEight, EKeys::NumPadNine};
	for (int32 i = 0; i < 10; ++i)
	{
		if (K == Digits[i] || K == Pad[i])
		{
			Press(FString::FromInt(i));
			return FReply::Handled();
		}
	}
	if (K == EKeys::BackSpace || K == EKeys::Delete)
	{
		Typed.LeftChopInline(1);
		Refresh();
		return FReply::Handled();
	}
	if (K == EKeys::Enter)
	{
		OnOk();
		return FReply::Handled();
	}
	if (K == EKeys::Escape || K == EKeys::E)
	{
		Close();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}
