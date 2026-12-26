#include "LabMenuWidget.h"

#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateColorBrush.h"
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
#include "LabSettings.h"
#include "LabSettingsWidget.h"

void ULabMenuWidget::NativeConstruct()
{
	Super::NativeConstruct();
	ChangedHandle = FLabSettings::OnChanged.AddUObject(this, &ULabMenuWidget::RefreshTexts);
}

void ULabMenuWidget::NativeDestruct()
{
	FLabSettings::OnChanged.Remove(ChangedHandle);
	Super::NativeDestruct();
}

UTextBlock* ULabMenuWidget::AddLabel(UVerticalBox* Box, const TCHAR* En, const TCHAR* Nl, float Size, bool bTitle, const FLinearColor& Color, const FMargin& Pad)
{
	UTextBlock* L = WidgetTree->ConstructWidget<UTextBlock>();
	L->SetFont(LabStyle::Font(bTitle ? LabStyle::Condensed : LabStyle::Regular, Size));
	L->SetColorAndOpacity(FSlateColor(Color));
	Texts.Add({L, En, Nl});
	L->SetText(FText::FromString(FLabSettings::L(En, Nl)));
	Box->AddChildToVerticalBox(L)->SetPadding(Pad);
	return L;
}

void ULabMenuWidget::RefreshTexts()
{
	for (const FText2& X : Texts)
	{
		if (UTextBlock* T = X.T.Get())
		{
			T->SetText(FText::FromString(FLabSettings::L(*X.En, *X.Nl)));
		}
	}
	RefreshLoadout();
}

TSharedRef<SWidget> ULabMenuWidget::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		UOverlay* Root = WidgetTree->ConstructWidget<UOverlay>();
		WidgetTree->RootWidget = Root;
		// the Wijk stays visible behind the menu, dimmed
		UBorder* Dim = WidgetTree->ConstructWidget<UBorder>();
		Dim->SetBrushColor(FLinearColor(0.f, 0.f, 0.f, Mode == ELabMenu::Start ? 0.55f : 0.6f));
		UOverlaySlot* DS = Root->AddChildToOverlay(Dim);
		DS->SetHorizontalAlignment(HAlign_Fill);
		DS->SetVerticalAlignment(VAlign_Fill);
		// one column on the left, like a film title over the street
		UVerticalBox* Col = WidgetTree->ConstructWidget<UVerticalBox>();
		UOverlaySlot* CS = Root->AddChildToOverlay(Col);
		CS->SetHorizontalAlignment(HAlign_Left);
		CS->SetVerticalAlignment(VAlign_Center);
		CS->SetPadding(FMargin(140.f, 0.f, 0.f, 0.f));
		const FLinearColor White = LabStyle::Text, Grey = LabStyle::Dim;
		if (Mode == ELabMenu::Start)
		{
			AddLabel(Col, TEXT("THE LONG WAY OUT"), TEXT("THE LONG WAY OUT"), 64, true, White, FMargin(0));
			AddLabel(Col, TEXT("Amsterdam  -  Grachtengordel-Oost"), TEXT("Amsterdam  -  Grachtengordel-Oost"), 18, false, Grey, FMargin(4.f, 0.f, 0.f, 48.f));
			const ENetMode Net = GetWorld() ? GetWorld()->GetNetMode() : NM_Standalone;
			if (Net == NM_ListenServer)
			{
				AddButton(Col, TEXT("Play  (friends can join)"), TEXT("Spelen  (vrienden kunnen meedoen)"), TEXT("OnPlay"));
			}
			else
			{
				AddButton(Col, TEXT("Play"), TEXT("Spelen"), TEXT("OnPlay"));
				if (Net == NM_Standalone)
				{
					AddButton(Col, TEXT("Host online"), TEXT("Online hosten"), TEXT("OnHost"));
				}
			}
			AddButton(Col, TEXT("Join a friend"), TEXT("Meedoen met een vriend"), TEXT("OnJoin"));
			// the address row, shown after "Meedoen"
			JoinRow = WidgetTree->ConstructWidget<UVerticalBox>();
			JoinRow->SetVisibility(ESlateVisibility::Collapsed);
			Address = WidgetTree->ConstructWidget<UEditableTextBox>();
			FString Last = TEXT("127.0.0.1");
			GConfig->GetString(TEXT("LabMenu"), TEXT("LastAddress"), Last, GGameUserSettingsIni);
			Address->SetText(FText::FromString(Last));
			Address->SetHintText(FText::FromString(FLabSettings::L(TEXT("Host's IP address"), TEXT("IP-adres van de host"))));
			UVerticalBoxSlot* AS = JoinRow->AddChildToVerticalBox(Address);
			AS->SetPadding(FMargin(0.f, 4.f, 0.f, 4.f));
			AddButton(JoinRow, TEXT("Connect"), TEXT("Verbinden"), TEXT("OnConnect"));
			UVerticalBoxSlot* JS = Col->AddChildToVerticalBox(JoinRow);
			JS->SetPadding(FMargin(24.f, 0.f, 0.f, 8.f));
			AddButton(Col, TEXT("Settings"), TEXT("Instellingen"), TEXT("OnSettings"));
			AddButton(Col, TEXT("Quit"), TEXT("Afsluiten"), TEXT("OnQuit"));
			Note = AddLabel(Col, TEXT(""), TEXT(""), 15, false, Grey, FMargin(4.f, 24.f, 0.f, 0.f));
		}
		else
		{
			AddLabel(Col, TEXT("PAUSED"), TEXT("PAUZE"), 52, true, White, FMargin(0.f, 0.f, 0.f, 36.f));
			AddButton(Col, TEXT("Continue"), TEXT("Verder"), TEXT("OnPlay"));
			// Rafi 30-11: choose the rifle's sight and a suppressor
			AddLabel(Col, TEXT("Loadout"), TEXT("Uitrusting"), 15, false, LabStyle::Accent, FMargin(4.f, 22.f, 0.f, 4.f));
			SightLabel = AddButton(Col, TEXT(""), TEXT(""), TEXT("OnSight"));
			SuppressorLabel = AddButton(Col, TEXT(""), TEXT(""), TEXT("OnSuppressor"));
			RefreshLoadout();
			Col->AddChildToVerticalBox(WidgetTree->ConstructWidget<UBorder>())->SetPadding(FMargin(0.f, 10.f, 0.f, 0.f));
			AddButton(Col, TEXT("Call enemies (4, down the street)"), TEXT("Vijanden oproepen (4, verderop in de straat)"), TEXT("OnEnemies"));
			AddButton(Col, TEXT("Start over (back to the start)"), TEXT("Opnieuw beginnen (terug naar de start)"), TEXT("OnRespawn"));
			AddButton(Col, TEXT("Settings"), TEXT("Instellingen"), TEXT("OnSettings"));
			AddButton(Col, TEXT("To the start menu"), TEXT("Naar het startmenu"), TEXT("OnToStart"));
			AddButton(Col, TEXT("Quit"), TEXT("Afsluiten"), TEXT("OnQuit"));
		}
	}
	return Super::RebuildWidget();
}

UTextBlock* ULabMenuWidget::AddButton(UVerticalBox* Box, const TCHAR* En, const TCHAR* Nl, FName Handler)
{
	UButton* B = WidgetTree->ConstructWidget<UButton>();
	// Rafi 2-12: the look of the settings menu: no box, a faint band when the mouse is on it, amber words when pressed
	FButtonStyle Style;
	Style.SetNormal(FSlateColorBrush(FLinearColor::Transparent))
		.SetHovered(FSlateColorBrush(FLinearColor(1.f, 1.f, 1.f, 0.07f)))
		.SetPressed(FSlateColorBrush(FLinearColor(1.f, 1.f, 1.f, 0.1f)))
		.SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
	B->SetStyle(Style);
	UTextBlock* T = WidgetTree->ConstructWidget<UTextBlock>();
	T->SetFont(LabStyle::Font(LabStyle::Medium, 24));
	T->SetColorAndOpacity(FSlateColor(LabStyle::Text));
	Texts.Add({T, En, Nl});
	T->SetText(FText::FromString(FLabSettings::L(En, Nl)));
	if (UButtonSlot* BS = Cast<UButtonSlot>(B->AddChild(T)))
	{
		BS->SetPadding(FMargin(4.f, 9.f, 22.f, 9.f));
		BS->SetHorizontalAlignment(HAlign_Left);
	}
	FScriptDelegate D;
	D.BindUFunction(this, Handler);
	B->OnClicked.Add(D);
	UVerticalBoxSlot* S = Box->AddChildToVerticalBox(B);
	S->SetPadding(FMargin(0.f, 1.f, 0.f, 1.f));
	S->SetHorizontalAlignment(HAlign_Fill);      // all buttons as wide as the widest
	return T;
}

void ULabMenuWidget::OnSettings()
{
	if (!Settings)
	{
		Settings = CreateWidget<ULabSettingsWidget>(GetOwningPlayer(), ULabSettingsWidget::StaticClass());
	}
	Settings->OpenFrom(this);
}

void ULabMenuWidget::Open()
{
	APlayerController* PC = GetOwningPlayer();
	if (!PC || IsInViewport())
	{
		return;
	}
	SetIsFocusable(true);     // Rafi 13-12: without keyboard focus the menu never saw Esc and stayed open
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
		Note->SetText(FText::FromString(FLabSettings::L(TEXT("Loading the street again as a server..."), TEXT("De wijk wordt opnieuw geladen als server..."))));
		PC->ConsoleCommand(TEXT("open /Game/Maps/Wereld?listen?LabNoMenu"));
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
		Note->SetText(FText::FromString(FLabSettings::L(TEXT("That is not a valid address (for example 192.168.1.20)"), TEXT("Dat is geen geldig adres (bijvoorbeeld 192.168.1.20)"))));
		return;
	}
	GConfig->SetString(TEXT("LabMenu"), TEXT("LastAddress"), *Clean, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
	Note->SetText(FText::FromString(FLabSettings::L(TEXT("Connecting to %s..."), TEXT("Verbinden met %s...")).Replace(TEXT("%s"), *Clean)));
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
		PC->ConsoleCommand(GetWorld()->GetNetMode() == NM_Client ? TEXT("disconnect") : TEXT("open /Game/Maps/Wereld"));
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
	static const TCHAR* Names[3][2] = {{TEXT("Rifle sight: iron sights"), TEXT("Geweer-vizier: ijzeren vizier")}, {TEXT("Rifle sight: holographic"), TEXT("Geweer-vizier: holografisch")}, {TEXT("Rifle sight: scope (3.5x)"), TEXT("Geweer-vizier: kijker (3,5x)")}};
	SightLabel->SetText(FText::FromString(Names[uint8(L->GetLoadout().RifleSight)][FLabSettings::Lang()]));
	SuppressorLabel->SetText(FText::FromString(L->GetLoadout().bSuppressor ? FLabSettings::L(TEXT("Rifle suppressor: on"), TEXT("Geweer-demper: erop")) : FLabSettings::L(TEXT("Rifle suppressor: off"), TEXT("Geweer-demper: eraf"))));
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
