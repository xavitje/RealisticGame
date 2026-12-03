#include "LabSettingsWidget.h"

#include "Brushes/SlateColorBrush.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Styling/SlateTypes.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

using namespace LabStyle;

namespace
{
	const FSlateColorBrush& White() { static const FSlateColorBrush B(FLinearColor::White); return B; }
	const FSlateRoundedBoxBrush& Outline() { static const FSlateRoundedBoxBrush B(FLinearColor::Transparent, 0.f, FLinearColor::White, 1.f); return B; }

	const FButtonStyle& Flat(float HoverAlpha)
	{
		static TMap<int32, FButtonStyle> Styles;
		FButtonStyle& S = Styles.FindOrAdd(FMath::RoundToInt(HoverAlpha * 100.f));
		const FSlateColorBrush None(FLinearColor::Transparent), Hover(FLinearColor(1.f, 1.f, 1.f, HoverAlpha));
		S.SetNormal(None).SetHovered(Hover).SetPressed(Hover).SetDisabled(None).SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
		return S;
	}

	const FProgressBarStyle& Bar()
	{
		static FProgressBarStyle S = FProgressBarStyle()
			.SetBackgroundImage(FSlateColorBrush(FLinearColor(0.027f, 0.026f, 0.023f)))
			.SetFillImage(FSlateColorBrush(Accent))
			.SetMarqueeImage(FSlateColorBrush(Accent));
		return S;
	}

	TSharedRef<STextBlock> Txt(const TAttribute<FText>& T, EWeight W, float Size, const TAttribute<FSlateColor>& C = FSlateColor(Text))
	{
		return SNew(STextBlock).Text(T).Font(Font(W, Size)).ColorAndOpacity(C);
	}

	FText F(const FString& S) { return FText::FromString(S); }
	FText Up(const FString& S) { return FText::FromString(S.ToUpper()); }

	// a footer button: the key it answers to in a small frame, then its words
	TSharedRef<SWidget> FootButton(const TAttribute<FText>& Key, const TAttribute<FText>& Label, FSimpleDelegate OnClick, bool bAccent)
	{
		const FLinearColor Ink = bAccent ? FLinearColor(0.007f, 0.006f, 0.005f) : Text;
		return SNew(SButton).IsFocusable(false).ButtonStyle(&Flat(bAccent ? 0.f : 0.06f)).OnClicked_Lambda([OnClick]() { OnClick.ExecuteIfBound(); return FReply::Handled(); })
			[
				SNew(SBorder).BorderImage(&White()).BorderBackgroundColor(bAccent ? Accent : FLinearColor::Transparent).Padding(0)
				[
					SNew(SBorder).BorderImage(&Outline()).BorderBackgroundColor(bAccent ? Accent : FLinearColor(0.06f, 0.06f, 0.054f)).Padding(FMargin(20.f, 11.f))
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 10, 0)
						[
							SNew(SBorder).BorderImage(&Outline()).BorderBackgroundColor(Ink * 0.7f).Padding(FMargin(6.f, 1.f))
							[ Txt(Key, SemiBold, 11, FSlateColor(Ink)) ]
						]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
						[ Txt(Label, bAccent ? SemiBold : Medium, 16, FSlateColor(Ink)) ]
					]
				]
			];
	}
}

void ULabSettingsWidget::OpenFrom(UUserWidget* Menu)
{
	APlayerController* PC = GetOwningPlayer();
	if (!PC || IsInViewport())
	{
		return;
	}
	ReturnTo = Menu;
	if (Menu)
	{
		Menu->SetVisibility(ESlateVisibility::Collapsed);
	}
	Saved = FLabSettings::Snapshot();
	Tab = 0;
	FParse::Value(FCommandLine::Get(), TEXT("LabSettingsTab="), Tab);     // test shots of one tab
	Tab = FMath::Clamp(Tab, 0, 5);
	Focus = NAME_None;
	Waiting = NAME_None;
	Note.Empty();
	AddToViewport(20);
	Fill();
	FInputModeUIOnly M;
	M.SetWidgetToFocus(TakeWidget());
	PC->SetInputMode(M);
}

void ULabSettingsWidget::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
	ChangedHandle = FLabSettings::OnChanged.AddWeakLambda(this, [this]() { if (Page.IsValid()) Fill(); });
}

void ULabSettingsWidget::NativeDestruct()
{
	FLabSettings::OnChanged.Remove(ChangedHandle);
	Super::NativeDestruct();
}

void ULabSettingsWidget::ReleaseSlateResources(bool bReleaseChildren)
{
	Super::ReleaseSlateResources(bReleaseChildren);
	Page.Reset();
}

TSharedRef<SWidget> ULabSettingsWidget::RebuildWidget()
{
	const FMargin Edge(72.f, 48.f, 72.f, 40.f);
	return SNew(SOverlay)
		+ SOverlay::Slot()
		[
			// the street stays visible behind, much darker than behind the start menu
			SNew(SBorder).BorderImage(&White()).BorderBackgroundColor(FLinearColor(0.f, 0.f, 0.f, 0.86f))
		]
		+ SOverlay::Slot().Padding(Edge)
		[
			SAssignNew(Page, SBox)
		];
}

const FLabSetting& ULabSettingsWidget::Focused() const
{
	for (const FLabSetting& S : FLabSettings::All())
	{
		if (S.Id == Focus && S.Tab == Tab)
		{
			return S;
		}
	}
	return *FLabSettings::All().FindByPredicate([this](const FLabSetting& S) { return S.Tab == Tab; });
}

void ULabSettingsWidget::Fill()
{
	if (!Page.IsValid())
	{
		return;
	}
	const int32 Lg = FLabSettings::Lang();
	TWeakObjectPtr<ULabSettingsWidget> Self(this);

	// tabs
	TSharedRef<SHorizontalBox> Tabs = SNew(SHorizontalBox);
	for (int32 i = 0; i < 6; ++i)
	{
		Tabs->AddSlot().AutoWidth().Padding(0, 0, 36, 0)
		[
			SNew(SButton).IsFocusable(false).ButtonStyle(&Flat(0.f)).OnClicked_Lambda([this, i]() { Tab = i; Focus = NAME_None; Waiting = NAME_None; Fill(); return FReply::Handled(); })
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(2, 0, 2, 12)
				[ Txt(Up(FLabSettings::TabNames[i][Lg]), Condensed, 22, FSlateColor(i == Tab ? Text : Dim)) ]
				+ SVerticalBox::Slot().AutoHeight()
				[ SNew(SBox).HeightOverride(2.f)[ SNew(SBorder).BorderImage(&White()).BorderBackgroundColor(i == Tab ? Accent : FLinearColor::Transparent) ] ]
			]
		];
	}

	// the list of this tab, a heading above each category
	TSharedRef<SScrollBox> List = SNew(SScrollBox).ScrollBarThickness(FVector2D(4.f, 4.f));
	FString LastCat;
	for (const FLabSetting& S : FLabSettings::All())
	{
		if (S.Tab != Tab)
		{
			continue;
		}
		if (S.Cat[0] != LastCat)
		{
			LastCat = S.Cat[0];
			List->AddSlot().Padding(14, 26, 0, 6)[ Txt(Up(S.Cat[Lg]), SemiBold, 13, FSlateColor(Accent)) ];
		}
		List->AddSlot()[ Row(S) ];
	}

	// graphics: the presets above the list
	TSharedRef<SHorizontalBox> Presets = SNew(SHorizontalBox);
	if (Tab == 3)
	{
		static const TCHAR* Names[6][2] = {{TEXT("Low"), TEXT("Laag")}, {TEXT("Medium"), TEXT("Middel")}, {TEXT("High"), TEXT("Hoog")}, {TEXT("Epic"), TEXT("Episch")}, {TEXT("Cinematic"), TEXT("Cinematisch")}, {TEXT("Custom"), TEXT("Eigen")}};
		Presets->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 18, 0)[ Txt(Up(FLabSettings::L(TEXT("Preset"), TEXT("Voorinstelling"))), SemiBold, 13, FSlateColor(Dim)) ];
		for (int32 i = 0; i < 6; ++i)
		{
			auto On = [i]() { return FLabSettings::Preset() == i; };
			Presets->AddSlot().AutoWidth().Padding(0, 0, 10, 0)
			[
				SNew(SButton).IsFocusable(false).ButtonStyle(&Flat(0.f)).IsEnabled(i < 5).OnClicked_Lambda([this, i]() { FLabSettings::SetPreset(i); Note.Empty(); return FReply::Handled(); })
				[
					SNew(SBorder).BorderImage(&White()).Padding(0).BorderBackgroundColor_Lambda([On]() { return On() ? Accent : FLinearColor::Transparent; })
					[
						SNew(SBorder).BorderImage(&Outline()).Padding(FMargin(18.f, 10.f)).BorderBackgroundColor_Lambda([On]() { return On() ? Accent : FLinearColor(0.06f, 0.06f, 0.054f); })
						[ Txt(F(Names[i][Lg]), Condensed, 18, TAttribute<FSlateColor>::CreateLambda([On]() { return FSlateColor(On() ? FLinearColor(0.007f, 0.006f, 0.005f) : Text); })) ]
					]
				]
			];
		}
		Presets->AddSlot().FillWidth(1.f)[ SNew(SSpacer) ];
		Presets->AddSlot().AutoWidth()
		[
			FootButton(F(TEXT("PC")), F(FLabSettings::L(TEXT("Detect for my PC"), TEXT("Bepaal voor mijn pc"))), FSimpleDelegate::CreateWeakLambda(this, [this]()
			{
				FLabSettings::AutoDetect();
				Note = FLabSettings::L(TEXT("Benchmark done: the graphics now fit this PC."), TEXT("Benchmark gedaan: de graphics passen nu bij deze pc."));
			}), false)
		];
	}

	// the description of the focused setting
	auto Info = [this]() -> const FLabSetting& { return Focused(); };
	TSharedRef<SWidget> Side = SNew(SBox).WidthOverride(420.f)
	[
		SNew(SBorder).BorderImage(&White()).BorderBackgroundColor(Panel).Padding(FMargin(30.f, 28.f))
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()
			[ Txt(TAttribute<FText>::CreateLambda([Info]() { return Up(Info().Cat[FLabSettings::Lang()]); }), SemiBold, 13, FSlateColor(Accent)) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 14, 0, 0)
			[ SNew(STextBlock).AutoWrapText(true).Font(Font(Condensed, 34)).ColorAndOpacity(Text).Text_Lambda([Info]() { return F(Info().Name[FLabSettings::Lang()]); }) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 14, 0, 0)
			[ SNew(STextBlock).AutoWrapText(true).LineHeightPercentage(1.15f).Font(Font(Regular, 17)).ColorAndOpacity(FLinearColor(0.58f, 0.56f, 0.51f)).Text_Lambda([Info]() { return F(Info().Desc[FLabSettings::Lang()]); }) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 20, 0, 0)
			[
				SNew(SVerticalBox).Visibility_Lambda([Info]() { return Info().Impact >= 0 ? EVisibility::Visible : EVisibility::Collapsed; })
				+ SVerticalBox::Slot().AutoHeight()[ SNew(SBox).HeightOverride(1.f)[ SNew(SBorder).BorderImage(&White()).BorderBackgroundColor(Line) ] ]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 16, 0, 10)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().FillWidth(1.f)[ Txt(TAttribute<FText>::CreateLambda([]() { return F(FLabSettings::L(TEXT("Performance impact"), TEXT("Invloed op prestaties"))); }), Regular, 15, FSlateColor(Dim)) ]
					+ SHorizontalBox::Slot().AutoWidth()[ Txt(TAttribute<FText>::CreateLambda([Info]()
					{
						static const TCHAR* Imp[4][2] = {{TEXT("None"), TEXT("Geen")}, {TEXT("Low"), TEXT("Laag")}, {TEXT("Medium"), TEXT("Middel")}, {TEXT("High"), TEXT("Hoog")}};
						return F(Imp[FMath::Clamp(Info().Impact, 0, 3)][FLabSettings::Lang()]);
					}), SemiBold, 15) ]
				]
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().FillWidth(1.f).Padding(0, 0, 5, 0)[ SNew(SBox).HeightOverride(6.f)[ SNew(SBorder).BorderImage(&White()).BorderBackgroundColor_Lambda([Info]() { return Info().Impact >= 1 ? Accent : FLinearColor(0.027f, 0.026f, 0.023f); }) ] ]
					+ SHorizontalBox::Slot().FillWidth(1.f).Padding(0, 0, 5, 0)[ SNew(SBox).HeightOverride(6.f)[ SNew(SBorder).BorderImage(&White()).BorderBackgroundColor_Lambda([Info]() { return Info().Impact >= 2 ? Accent : FLinearColor(0.027f, 0.026f, 0.023f); }) ] ]
					+ SHorizontalBox::Slot().FillWidth(1.f)[ SNew(SBox).HeightOverride(6.f)[ SNew(SBorder).BorderImage(&White()).BorderBackgroundColor_Lambda([Info]() { return Info().Impact >= 3 ? Accent : FLinearColor(0.027f, 0.026f, 0.023f); }) ] ]
				]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 20, 0, 0)[ SNew(SBox).HeightOverride(1.f)[ SNew(SBorder).BorderImage(&White()).BorderBackgroundColor(Line) ] ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 16, 0, 0)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f)[ Txt(TAttribute<FText>::CreateLambda([]() { return F(FLabSettings::L(TEXT("Default"), TEXT("Standaard"))); }), Regular, 15, FSlateColor(Dim)) ]
				+ SHorizontalBox::Slot().AutoWidth()[ Txt(TAttribute<FText>::CreateLambda([Info]()
				{
					const FLabSetting& S = Info();
					return F(S.bKey ? (S.Fixed[0].IsEmpty() ? FLabSettings::KeyText(S.DefKey) : S.Fixed[FLabSettings::Lang()]) : S.Id == TEXT("res") ? FString(TEXT("-")) : FLabSettings::ValueText(S, S.Def));
				}), SemiBold, 15) ]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 18, 0, 0)
			[
				SNew(STextBlock).AutoWrapText(true).Font(Font(Regular, 14)).ColorAndOpacity(Dim)
				.Visibility_Lambda([Info]() { return Info().bLater ? EVisibility::Visible : EVisibility::Collapsed; })
				.Text_Lambda([]() { return F(FLabSettings::L(TEXT("Comes later: this needs a system the game does not have yet."), TEXT("Komt later: hier is een systeem voor nodig dat het spel nog niet heeft."))); })
			]
		]
	];

	// footer: a note, Back, Reset tab, Apply (while a new resolution waits: Revert / Keep with the seconds left)
	auto Confirming = [Self]() { return Self.IsValid() && Self->ConfirmUntil > 0.0; };
	TSharedRef<SWidget> Foot = SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
		[ Txt(TAttribute<FText>::CreateLambda([this]() -> FText
		{
			if (ConfirmUntil > 0.0)
			{
				const int32 Left = FMath::CeilToInt(ConfirmUntil - FPlatformTime::Seconds());
				return F(FLabSettings::L(TEXT("Keep this display setting? It goes back by itself in %d s."), TEXT("Dit beeld houden? Over %d s gaat het vanzelf terug.")).Replace(TEXT("%d"), *FString::FromInt(Left)));
			}
			if (!Waiting.IsNone())
			{
				return F(FLabSettings::L(TEXT("Press the new key or mouse button. Esc cancels."), TEXT("Druk de nieuwe toets of muisknop in. Esc annuleert.")));
			}
			return F(!Note.IsEmpty() ? Note : FLabSettings::L(TEXT("Changes show at once and are kept when you press Apply."), TEXT("Wijzigingen zie je meteen en worden bewaard als je op Toepassen drukt.")));
		}), Regular, 15, FSlateColor(Dim)) ]
		+ SHorizontalBox::Slot().AutoWidth().Padding(14, 0, 0, 0)
		[ FootButton(F(TEXT("ESC")), TAttribute<FText>::CreateLambda([Confirming]() { return F(Confirming() ? FLabSettings::L(TEXT("Revert"), TEXT("Terugzetten")) : FLabSettings::L(TEXT("Back"), TEXT("Terug"))); }),
			FSimpleDelegate::CreateWeakLambda(this, [this]() { ConfirmUntil > 0.0 ? EndConfirm(false) : Back(); }), false) ]
		+ SHorizontalBox::Slot().AutoWidth().Padding(14, 0, 0, 0)
		[
			SNew(SBox).Visibility_Lambda([Confirming]() { return Confirming() ? EVisibility::Collapsed : EVisibility::Visible; })
			[ FootButton(F(TEXT("R")), F(FLabSettings::L(TEXT("Reset tab"), TEXT("Tab herstellen"))), FSimpleDelegate::CreateWeakLambda(this, [this]() { ResetTab(); }), false) ]
		]
		+ SHorizontalBox::Slot().AutoWidth().Padding(14, 0, 0, 0)
		[ FootButton(F(TEXT("ENTER")), TAttribute<FText>::CreateLambda([Confirming]() { return F(Confirming() ? FLabSettings::L(TEXT("Keep"), TEXT("Houden")) : FLabSettings::L(TEXT("Apply"), TEXT("Toepassen"))); }),
			FSimpleDelegate::CreateWeakLambda(this, [this]() { ConfirmUntil > 0.0 ? EndConfirm(true) : Apply(); }), true) ];

	Page->SetContent(
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1.f)[ Txt(F(FLabSettings::L(TEXT("SETTINGS"), TEXT("INSTELLINGEN"))), Condensed, 52) ]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom).Padding(0, 0, 0, 10)[ Txt(F(TEXT("T H E   L O N G   W A Y   O U T")), Condensed, 16, FSlateColor(Dim)) ]
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 24, 0, 0)[ Tabs ]
		+ SVerticalBox::Slot().AutoHeight()[ SNew(SBox).HeightOverride(1.f)[ SNew(SBorder).BorderImage(&White()).BorderBackgroundColor(Line) ] ]
		+ SVerticalBox::Slot().FillHeight(1.f).Padding(0, 24, 0, 24)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1.f).Padding(0, 0, 56, 0)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, Tab == 3 ? 8 : 0)[ Presets ]
				+ SVerticalBox::Slot().FillHeight(1.f)[ List ]
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)[ Side ]
		]
		+ SVerticalBox::Slot().AutoHeight()[ SNew(SBox).HeightOverride(1.f)[ SNew(SBorder).BorderImage(&White()).BorderBackgroundColor(Line) ] ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 20, 0, 0)[ Foot ]);
}

TSharedRef<SWidget> ULabSettingsWidget::Row(const FLabSetting& S)
{
	const FName Id = S.Id;
	const FLabSetting* P = &S;          // the list is static: rows may keep pointers into it
	auto IsFocus = [this, Id]() { return Focused().Id == Id; };
	TSharedRef<SWidget> Value = SNullWidget::NullWidget;
	if (S.bKey)
	{
		// a keycap: click it, then press the new key
		TSharedRef<SWidget> Cap = SNew(SBorder).BorderImage(&Outline()).BorderBackgroundColor(FLinearColor(0.09f, 0.088f, 0.08f)).Padding(FMargin(12.f, 6.f))
			[ Txt(TAttribute<FText>::CreateLambda([this, P]()
			{
				return F(Waiting == P->Id ? FLabSettings::L(TEXT("press a key..."), TEXT("druk een toets...")) : FLabSettings::ValueText(*P, 0.f));
			}), SemiBold, 15, TAttribute<FSlateColor>::CreateLambda([this, P]() { return FSlateColor(Waiting == P->Id ? Accent : Text); })) ];
		Value = SNew(SBox).WidthOverride(340.f).HAlign(HAlign_Right)
		[
			S.Fixed[0].IsEmpty()
			? StaticCastSharedRef<SWidget>(SNew(SButton).IsFocusable(false).ButtonStyle(&Flat(0.06f)).OnClicked_Lambda([this, Id]() { Waiting = Id; Focus = Id; return FReply::Handled(); })[ Cap ])
			: Cap
		];
	}
	else
	{
		TSharedRef<SHorizontalBox> Marks = SNew(SHorizontalBox);
		TSharedRef<SWidget> Under = SNullWidget::NullWidget;
		if (S.IsSlider())
		{
			Under = SNew(SBox).HeightOverride(3.f)
				[ SNew(SProgressBar).Style(&Bar()).Percent_Lambda([P]() { return TOptional<float>((FLabSettings::Get(P->Id) - P->Min) / FMath::Max(0.001f, P->Max - P->Min)); }) ];
		}
		else if (FLabSettings::NumOptions(S) <= 8)
		{
			for (int32 i = 0; i < FLabSettings::NumOptions(S); ++i)
			{
				Marks->AddSlot().FillWidth(1.f).Padding(i ? 4.f : 0.f, 0, 0, 0)
				[ SNew(SBox).HeightOverride(3.f)[ SNew(SBorder).BorderImage(&White()).BorderBackgroundColor_Lambda([P, i]() { return FLabSettings::GetInt(P->Id) == i ? Accent : FLinearColor(0.035f, 0.034f, 0.03f); }) ] ];
			}
			Under = Marks;
		}
		auto Arrow = [this, P](int32 Dir)
		{
			return SNew(SButton).IsFocusable(false).ButtonStyle(&Flat(0.06f)).IsEnabled(!P->bLater).OnClicked_Lambda([this, P, Dir]() { Focus = P->Id; Step(*P, Dir); return FReply::Handled(); })
				[ SNew(SBox).WidthOverride(44.f).HeightOverride(44.f).HAlign(HAlign_Center).VAlign(VAlign_Center)
					[ Txt(F(Dir < 0 ? TEXT("‹") : TEXT("›")), Medium, 26, FSlateColor(Dim)) ] ];
		};
		Value = SNew(SBox).WidthOverride(340.f)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()[ Arrow(-1) ]
			+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(6, 0)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
				[ Txt(TAttribute<FText>::CreateLambda([P]() { return F(FLabSettings::ValueText(*P, FLabSettings::Get(P->Id))); }), SemiBold, 18,
					TAttribute<FSlateColor>::CreateLambda([IsFocus, P]() { return FSlateColor(P->bLater ? Dim : IsFocus() ? Accent : Text); })) ]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 7, 0, 0)[ Under ]
			]
			+ SHorizontalBox::Slot().AutoWidth()[ Arrow(1) ]
		];
	}
	return SNew(SButton).IsFocusable(false).ButtonStyle(&Flat(0.f)).OnHovered_Lambda([this, Id]() { Focus = Id; })
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SBorder).BorderImage(&White()).Padding(FMargin(14.f, 4.f)).BorderBackgroundColor_Lambda([IsFocus]() { return IsFocus() ? FLinearColor(1.f, 1.f, 1.f, 0.06f) : FLinearColor::Transparent; })
				[
					SNew(SBox).MinDesiredHeight(48.f).VAlign(VAlign_Center)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
						[ Txt(F(S.Name[FLabSettings::Lang()]), Medium, 18, FSlateColor(S.bLater ? Dim : Text)) ]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 16, 0)
						[
							SNew(SBorder).BorderImage(&Outline()).BorderBackgroundColor(FLinearColor(0.06f, 0.06f, 0.054f)).Padding(FMargin(7.f, 2.f))
							.Visibility(S.bLater ? EVisibility::Visible : EVisibility::Collapsed)
							[ Txt(Up(FLabSettings::L(TEXT("Later"), TEXT("Later"))), SemiBold, 11, FSlateColor(Dim)) ]
						]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ Value ]
					]
				]
			]
			+ SVerticalBox::Slot().AutoHeight()[ SNew(SBox).HeightOverride(1.f)[ SNew(SBorder).BorderImage(&White()).BorderBackgroundColor(FLinearColor(0.011f, 0.011f, 0.01f)) ] ]
		];
}

void ULabSettingsWidget::Step(const FLabSetting& S, int32 Dir)
{
	Note.Empty();
	if (S.IsSlider())
	{
		FLabSettings::Set(S.Id, FMath::RoundToFloat((FLabSettings::Get(S.Id) + Dir * S.Step) * 10.f) / 10.f);
		return;
	}
	const int32 N = FLabSettings::NumOptions(S);
	if (N > 0)
	{
		FLabSettings::Set(S.Id, (FLabSettings::GetInt(S.Id) + Dir + N) % N);
	}
}

void ULabSettingsWidget::Back()
{
	FLabSettings::Restore(Saved);       // what was not applied goes back
	Close();
}

void ULabSettingsWidget::Apply()
{
	static const FName Display[] = {TEXT("res"), TEXT("win"), TEXT("hdr")};
	bool bDisplay = false;
	TMap<FName, float> Before;
	for (const FName& Id : Display)
	{
		Before.Add(Id, Saved.Values.FindRef(Id));
		bDisplay |= Saved.Values.FindRef(Id) != FLabSettings::Get(Id);
	}
	if (bDisplay)
	{
		DisplayBefore = Before;
		FLabSettings::ApplyDisplay();
		ConfirmUntil = FPlatformTime::Seconds() + 15.0;
	}
	FLabSettings::Save();
	Saved = FLabSettings::Snapshot();
	Note = FLabSettings::L(TEXT("Saved."), TEXT("Opgeslagen."));
}

void ULabSettingsWidget::EndConfirm(bool bKeep)
{
	ConfirmUntil = 0.0;
	if (!bKeep)
	{
		for (const TPair<FName, float>& It : DisplayBefore)
		{
			FLabSettings::Set(It.Key, It.Value);
		}
		FLabSettings::ApplyDisplay();
		FLabSettings::Save();
		Saved = FLabSettings::Snapshot();
		Note = FLabSettings::L(TEXT("The old display setting is back."), TEXT("Het oude beeld is terug."));
	}
}

void ULabSettingsWidget::ResetTab()
{
	for (int32 Pass = 0; Pass < 2; ++Pass)      // twice: a key swap of the first pass is undone by the second
	{
		for (const FLabSetting& S : FLabSettings::All())
		{
			if (S.Tab != Tab || S.Id == TEXT("res") || S.Id == TEXT("lang") || S.bLater || (S.bKey && !S.Fixed[0].IsEmpty()))
			{
				continue;
			}
			S.bKey ? FLabSettings::SetKey(S.Id, S.DefKey) : FLabSettings::Set(S.Id, S.Def);
		}
	}
	Note = FLabSettings::L(TEXT("This tab is back to its defaults (press Apply to keep it)."), TEXT("Deze tab staat weer op standaard (druk op Toepassen om dat te bewaren)."));
}

void ULabSettingsWidget::Close()
{
	ConfirmUntil = 0.0;
	Waiting = NAME_None;
	RemoveFromParent();
	APlayerController* PC = GetOwningPlayer();
	if (UUserWidget* M = ReturnTo.Get())
	{
		M->SetVisibility(ESlateVisibility::Visible);
		if (PC)
		{
			FInputModeUIOnly Mode;
			Mode.SetWidgetToFocus(M->TakeWidget());
			PC->SetInputMode(Mode);
		}
	}
}

void ULabSettingsWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (ConfirmUntil > 0.0 && FPlatformTime::Seconds() > ConfirmUntil)
	{
		EndConfirm(false);
	}
}

FReply ULabSettingsWidget::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey K = InKeyEvent.GetKey();
	if (!Waiting.IsNone())
	{
		if (K != EKeys::Escape)
		{
			FLabSettings::SetKey(Waiting, K);
		}
		Waiting = NAME_None;
		return FReply::Handled();
	}
	if (K == EKeys::Escape)
	{
		ConfirmUntil > 0.0 ? EndConfirm(false) : Back();
		return FReply::Handled();
	}
	if (K == EKeys::Enter)
	{
		ConfirmUntil > 0.0 ? EndConfirm(true) : Apply();
		return FReply::Handled();
	}
	if (K == EKeys::R && ConfirmUntil <= 0.0)
	{
		ResetTab();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

FReply ULabSettingsWidget::NativeOnPreviewMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (!Waiting.IsNone())
	{
		FLabSettings::SetKey(Waiting, InMouseEvent.GetEffectingButton());
		Waiting = NAME_None;
		return FReply::Handled();
	}
	return Super::NativeOnPreviewMouseButtonDown(InGeometry, InMouseEvent);
}
