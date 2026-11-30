#include "LabMenuWidget.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/EditableTextBox.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Misc/ConfigCacheIni.h"
#include "GameFramework/Pawn.h"
#include "LabPlayerComponent.h"
#include "LabCombatComponent.h"

namespace
{
	UTextBlock* Label(UWidgetTree* T, const FText& Text, int32 Size, const FLinearColor& Color)
	{
		UTextBlock* L = T->ConstructWidget<UTextBlock>();
		L->SetText(Text);
		FSlateFontInfo F = L->GetFont();
		F.Size = Size;
		L->SetFont(F);
		L->SetColorAndOpacity(FSlateColor(Color));
		return L;
	}
}

TSharedRef<SWidget> ULabMenuWidget::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		UOverlay* Root = WidgetTree->ConstructWidget<UOverlay>();
		WidgetTree->RootWidget = Root;
		// the Wijk stays visible behind the menu, dimmed
		UBorder* Dim = WidgetTree->ConstructWidget<UBorder>();
		Dim->SetBrushColor(FLinearColor(0.f, 0.f, 0.f, Mode == ELabMenu::Start ? 0.55f : 0.45f));
		UOverlaySlot* DS = Root->AddChildToOverlay(Dim);
		DS->SetHorizontalAlignment(HAlign_Fill);
		DS->SetVerticalAlignment(VAlign_Fill);
		// one column on the left, like a film title over the street
		UVerticalBox* Col = WidgetTree->ConstructWidget<UVerticalBox>();
		UOverlaySlot* CS = Root->AddChildToOverlay(Col);
		CS->SetHorizontalAlignment(HAlign_Left);
		CS->SetVerticalAlignment(VAlign_Center);
		CS->SetPadding(FMargin(140.f, 0.f, 0.f, 0.f));
		const FLinearColor White(0.95f, 0.95f, 0.93f), Grey(0.7f, 0.7f, 0.68f);
		if (Mode == ELabMenu::Start)
		{
			Col->AddChildToVerticalBox(Label(WidgetTree, FText::FromString(TEXT("THE LONG WAY OUT")), 54, White));
			UVerticalBoxSlot* S = Col->AddChildToVerticalBox(Label(WidgetTree, FText::FromString(TEXT("Amsterdam  -  Grachtengordel-Oost")), 18, Grey));
			S->SetPadding(FMargin(4.f, 0.f, 0.f, 48.f));
			const ENetMode Net = GetWorld() ? GetWorld()->GetNetMode() : NM_Standalone;
			AddButton(Col, FText::FromString(Net == NM_ListenServer ? TEXT("Spelen  (vrienden kunnen meedoen)") : TEXT("Spelen")), TEXT("OnPlay"));
			if (Net == NM_Standalone)
			{
				AddButton(Col, FText::FromString(TEXT("Online hosten")), TEXT("OnHost"));
			}
			AddButton(Col, FText::FromString(TEXT("Meedoen met een vriend")), TEXT("OnJoin"));
			// the address row, shown after "Meedoen"
			JoinRow = WidgetTree->ConstructWidget<UVerticalBox>();
			JoinRow->SetVisibility(ESlateVisibility::Collapsed);
			Address = WidgetTree->ConstructWidget<UEditableTextBox>();
			FString Last = TEXT("127.0.0.1");
			GConfig->GetString(TEXT("LabMenu"), TEXT("LastAddress"), Last, GGameUserSettingsIni);
			Address->SetText(FText::FromString(Last));
			Address->SetHintText(FText::FromString(TEXT("IP-adres van de host")));
			UVerticalBoxSlot* AS = JoinRow->AddChildToVerticalBox(Address);
			AS->SetPadding(FMargin(0.f, 4.f, 0.f, 4.f));
			AddButton(JoinRow, FText::FromString(TEXT("Verbinden")), TEXT("OnConnect"));
			UVerticalBoxSlot* JS = Col->AddChildToVerticalBox(JoinRow);
			JS->SetPadding(FMargin(24.f, 0.f, 0.f, 8.f));
			AddButton(Col, FText::FromString(TEXT("Afsluiten")), TEXT("OnQuit"));
			Note = Label(WidgetTree, FText::GetEmpty(), 14, Grey);
			UVerticalBoxSlot* NS = Col->AddChildToVerticalBox(Note);
			NS->SetPadding(FMargin(4.f, 24.f, 0.f, 0.f));
		}
		else
		{
			UVerticalBoxSlot* S = Col->AddChildToVerticalBox(Label(WidgetTree, FText::FromString(TEXT("PAUZE")), 44, White));
			S->SetPadding(FMargin(0.f, 0.f, 0.f, 36.f));
			AddButton(Col, FText::FromString(TEXT("Verder")), TEXT("OnPlay"));
			// Rafi 30-11: choose the rifle's sight and a suppressor
			UVerticalBoxSlot* U = Col->AddChildToVerticalBox(Label(WidgetTree, FText::FromString(TEXT("Uitrusting")), 18, Grey));
			U->SetPadding(FMargin(4.f, 18.f, 0.f, 2.f));
			SightLabel = AddButton(Col, FText::GetEmpty(), TEXT("OnSight"));
			SuppressorLabel = AddButton(Col, FText::GetEmpty(), TEXT("OnSuppressor"));
			RefreshLoadout();
			UVerticalBoxSlot* G = Col->AddChildToVerticalBox(Label(WidgetTree, FText::GetEmpty(), 8, Grey));
			G->SetPadding(FMargin(0.f, 10.f, 0.f, 0.f));
			AddButton(Col, FText::FromString(TEXT("Vijanden oproepen (4, verderop in de straat)")), TEXT("OnEnemies"));
			AddButton(Col, FText::FromString(TEXT("Opnieuw beginnen (terug naar de start)")), TEXT("OnRespawn"));
			AddButton(Col, FText::FromString(TEXT("Naar het startmenu")), TEXT("OnToStart"));
			AddButton(Col, FText::FromString(TEXT("Afsluiten")), TEXT("OnQuit"));
			UVerticalBoxSlot* K = Col->AddChildToVerticalBox(Label(WidgetTree, FText::FromString(
				TEXT("WASD lopen  -  V eerste/derde persoon  -  1 2 3 geweer/pistool/lamp  -  X wegstoppen\n"
				     "Rechtermuis richten  -  Linkermuis schieten  -  R herladen  -  Q dekking  -  E oppakken / helpen")), 13, Grey));
			K->SetPadding(FMargin(4.f, 40.f, 0.f, 0.f));
		}
	}
	return Super::RebuildWidget();
}

UTextBlock* ULabMenuWidget::AddButton(UVerticalBox* Box, const FText& Text, FName Handler)
{
	UButton* B = WidgetTree->ConstructWidget<UButton>();
	B->SetBackgroundColor(FLinearColor(0.08f, 0.08f, 0.08f, 0.8f));
	UTextBlock* T = Label(WidgetTree, Text, 22, FLinearColor(0.95f, 0.95f, 0.93f));
	if (UButtonSlot* BS = Cast<UButtonSlot>(B->AddChild(T)))
	{
		BS->SetPadding(FMargin(22.f, 10.f));
		BS->SetHorizontalAlignment(HAlign_Left);
	}
	FScriptDelegate D;
	D.BindUFunction(this, Handler);
	B->OnClicked.Add(D);
	UVerticalBoxSlot* S = Box->AddChildToVerticalBox(B);
	S->SetPadding(FMargin(0.f, 4.f, 0.f, 4.f));
	S->SetHorizontalAlignment(HAlign_Fill);      // all buttons as wide as the widest
	return T;
}

void ULabMenuWidget::Open()
{
	APlayerController* PC = GetOwningPlayer();
	if (!PC || IsInViewport())
	{
		return;
	}
	AddToViewport(10);
	RefreshLoadout();
	FInputModeUIOnly M;
	M.SetWidgetToFocus(TakeWidget());
	PC->SetInputMode(M);
	PC->SetShowMouseCursor(true);
	if (Mode == ELabMenu::Pause && GetWorld()->GetNetMode() == NM_Standalone)
	{
		// alone: the world waits; online it goes on (the others keep playing). Not for the start menu: paused at
		// launch the eye adaptation never ran and the street behind the menu stayed black (30-11)
		PC->SetPause(true);
	}
}

void ULabMenuWidget::Close()
{
	APlayerController* PC = GetOwningPlayer();
	RemoveFromParent();
	if (PC)
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
		PC->SetPause(false);
	}
}

FReply ULabMenuWidget::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape && Mode == ELabMenu::Pause)
	{
		Close();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void ULabMenuWidget::OnPlay()
{
	Close();
}

void ULabMenuWidget::OnHost()
{
	// the same street again, now open for others (port 7777); no start menu the second time
	if (APlayerController* PC = GetOwningPlayer())
	{
		Note->SetText(FText::FromString(TEXT("De wijk wordt opnieuw geladen als server...")));
		PC->ConsoleCommand(TEXT("open /Game/Maps/Wijk?listen?LabNoMenu"));
	}
}

void ULabMenuWidget::OnJoin()
{
	JoinRow->SetVisibility(JoinRow->GetVisibility() == ESlateVisibility::Collapsed ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
}

void ULabMenuWidget::OnConnect()
{
	// trust boundary: the address goes into a console command; only host-name characters pass
	FString In = Address->GetText().ToString().TrimStartAndEnd(), Clean;
	for (const TCHAR Ch : In)
	{
		if (FChar::IsAlnum(Ch) || Ch == TEXT('.') || Ch == TEXT(':') || Ch == TEXT('-'))
		{
			Clean.AppendChar(Ch);
		}
	}
	if (Clean.IsEmpty() || Clean != In)
	{
		Note->SetText(FText::FromString(TEXT("Dat is geen geldig adres (bijvoorbeeld 192.168.1.20)")));
		return;
	}
	GConfig->SetString(TEXT("LabMenu"), TEXT("LastAddress"), *Clean, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
	Note->SetText(FText::FromString(FString::Printf(TEXT("Verbinden met %s..."), *Clean)));
	if (APlayerController* PC = GetOwningPlayer())
	{
		PC->ConsoleCommand(FString::Printf(TEXT("open %s"), *Clean));
	}
}

void ULabMenuWidget::OnToStart()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		Close();
		PC->ConsoleCommand(GetWorld()->GetNetMode() == NM_Client ? TEXT("disconnect") : TEXT("open /Game/Maps/Wijk"));
	}
}

void ULabMenuWidget::OnQuit()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		PC->ConsoleCommand(TEXT("quit"));
	}
}

ULabPlayerComponent* ULabMenuWidget::Player() const
{
	const APlayerController* PC = GetOwningPlayer();
	return PC && PC->GetPawn() ? PC->GetPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr;
}

void ULabMenuWidget::RefreshLoadout()
{
	const ULabPlayerComponent* L = Player();
	if (!L || !SightLabel)
	{
		return;
	}
	static const TCHAR* Names[] = {TEXT("Geweer-vizier: ijzeren vizier"), TEXT("Geweer-vizier: holografisch"), TEXT("Geweer-vizier: kijker (3,5x)")};
	SightLabel->SetText(FText::FromString(Names[uint8(L->GetLoadout().RifleSight)]));
	SuppressorLabel->SetText(FText::FromString(L->GetLoadout().bSuppressor ? TEXT("Geweer-demper: erop") : TEXT("Geweer-demper: eraf")));
}

void ULabMenuWidget::OnSight()
{
	if (ULabPlayerComponent* L = Player())
	{
		L->CycleSight();
		RefreshLoadout();
	}
}

void ULabMenuWidget::OnSuppressor()
{
	if (ULabPlayerComponent* L = Player())
	{
		L->ToggleSuppressor();
		RefreshLoadout();
	}
}

void ULabMenuWidget::OnRespawn()
{
	const APlayerController* PC = GetOwningPlayer();
	if (ULabCombatComponent* K = PC && PC->GetPawn() ? PC->GetPawn()->FindComponentByClass<ULabCombatComponent>() : nullptr)
	{
		K->RequestRespawn();
	}
	Close();
}

void ULabMenuWidget::OnEnemies()
{
	const APlayerController* PC = GetOwningPlayer();
	if (ULabCombatComponent* K = PC && PC->GetPawn() ? PC->GetPawn()->FindComponentByClass<ULabCombatComponent>() : nullptr)
	{
		K->RequestEnemies();
	}
	Close();
}
