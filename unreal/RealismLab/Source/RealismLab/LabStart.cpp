#include "LabStart.h"

#include "Brushes/SlateColorBrush.h"
#include "Brushes/SlateDynamicImageBrush.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "Kismet/GameplayStatics.h"
#include "LabOnline.h"
#include "LabSave.h"
#include "LabSettings.h"
#include "LabSettingsWidget.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "TimerManager.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SUniformGridPanel.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

using namespace LabStyle;

namespace
{
	const FLinearColor NearBlack(0.0018f, 0.0021f, 0.0015f);

	const FSlateColorBrush& Solid() { static const FSlateColorBrush B(FLinearColor::White); return B; }
	const FButtonStyle& NoButton()
	{
		static const FButtonStyle S = FButtonStyle().SetNormal(FSlateColorBrush(FLinearColor::Transparent)).SetHovered(FSlateColorBrush(FLinearColor::Transparent))
			.SetPressed(FSlateColorBrush(FLinearColor::Transparent)).SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
		return S;
	}
	FText Str(const FString& S) { return FText::FromString(S); }
	FText Tr(const TCHAR* En, const TCHAR* Nl) { return FText::FromString(FLabSettings::L(En, Nl)); }
	// sizes as in the mockups: pixels on a 1080 high screen
	TSharedRef<STextBlock> Words(const TAttribute<FText>& S, EWeight W, float Size, const FLinearColor& C = Text)
	{
		return SNew(STextBlock).Text(S).Font(Font(W, Size * 0.75f)).ColorAndOpacity(C);
	}
	TSharedRef<SWidget> Block(const TAttribute<FSlateColor>& C) { return SNew(SBorder).BorderImage(&Solid()).BorderBackgroundColor(C); }
	/** A shade that gets lighter in Steps strips, from A to B; to the right, or upwards. */
	TSharedRef<SWidget> Shade(float A, float B, float Part, bool bUp)
	{
		constexpr int32 Steps = 48;
		TSharedRef<SHorizontalBox> H = SNew(SHorizontalBox);
		TSharedRef<SVerticalBox> V = SNew(SVerticalBox);
		if (bUp)
		{
			V->AddSlot().FillHeight(1.f - Part);
		}
		for (int32 i = 0; i < Steps; ++i)
		{
			const float K = FMath::SmoothStep(0.f, 1.f, (i + 0.5f) / Steps);
			const FLinearColor C = NearBlack.CopyWithNewOpacity(bUp ? FMath::Lerp(B, A, K) : FMath::Lerp(A, B, K));
			if (bUp) { V->AddSlot().FillHeight(Part / Steps)[ Block(FSlateColor(C)) ]; }
			else { H->AddSlot().FillWidth(Part / Steps)[ Block(FSlateColor(C)) ]; }
		}
		if (bUp)
		{
			return V;
		}
		H->AddSlot().FillWidth(1.f - Part);
		return H;
	}
	TSharedRef<SWidget> FullCover(const FSlateBrush* B)
	{
		return SNew(SScaleBox).Stretch(EStretch::ScaleToFill).HAlign(HAlign_Center).VAlign(VAlign_Center)[ SNew(SImage).Image(B) ];
	}

	// ---- the pictures behind the start screen: a slow zoom, the next one fades in over it
	TSharedRef<SWidget> Slides()
	{
		TArray<const FSlateBrush*> Shots;
		for (int32 i = 1; i <= 6; ++i)
		{
			if (const FSlateBrush* B = LabLoading::Picture(FString::Printf(TEXT("start_%d.png"), i)))
			{
				Shots.Add(B);
			}
		}
		if (const FSlateBrush* B = Shots.Num() ? nullptr : LabLoading::Picture(TEXT("laadscherm.png")))
		{
			Shots.Add(B);
		}
		constexpr double Each = 14.0, Fade = 2.0;
		const double T0 = FPlatformTime::Seconds();
		const int32 N = Shots.Num();
		TSharedRef<SOverlay> O = SNew(SOverlay);
		for (int32 i = 0; i < N; ++i)
		{
			// how long this picture has been up; negative: not its turn
			auto Age = [T0, i, N]() { double A = FMath::Fmod(FPlatformTime::Seconds() - T0 - i * Each, N * Each); return N == 1 ? A : A < 0.0 ? A + N * Each : A; };
			O->AddSlot(i)
			[
				SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBorder")).Padding(0.f).Clipping(EWidgetClipping::ClipToBounds)
				.Visibility_Lambda([Age, N]() { return N == 1 || Age() < Each + Fade ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
				.ColorAndOpacity_Lambda([Age, T0, N, i]()
				{
					// the newest lies on top or underneath: both fade, one in and one out
					const double A = Age();
					const bool bFirst = i == 0 && FPlatformTime::Seconds() - T0 < Fade;
					return FLinearColor(1.f, 1.f, 1.f, N == 1 || bFirst ? 1.f : float(FMath::Min(FMath::Clamp(A / Fade, 0.0, 1.0), FMath::Clamp((Each + Fade - A) / Fade, 0.0, 1.0))));
				})
				.RenderTransformPivot(FVector2D(0.6, 0.5))
				.RenderTransform_Lambda([Age, N]() { return TOptional<FSlateRenderTransform>(FSlateRenderTransform(FScale2D(1.f + 0.004f * float(N == 1 ? 7.0 - 7.0 * FMath::Cos(Age() * 0.2) : Age())))); })
				[ FullCover(Shots[i]) ]
			];
		}
		return O;
	}

	TSharedRef<SWidget> KeyHint(const FString& K, const FText& What)
	{
		static const FSlateRoundedBoxBrush Edge(FLinearColor::Transparent, 4.f, Text, 2.f);
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(34, 0, 12, 0)
			[ SNew(SBorder).BorderImage(&Edge).Padding(FMargin(10.f, 4.f))[ Words(FText::FromString(K), Condensed, 19) ] ]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ Words(What, Medium, 21) ];
	}

	TSharedRef<SWidget> Portrait(const FString& Who, float Light = 1.f)
	{
		const FSlateBrush* B = LabLoading::Picture(FString::Printf(TEXT("personages/%s.png"), *Who));
		return B ? StaticCastSharedRef<SWidget>(SNew(SScaleBox).Stretch(EStretch::ScaleToFill).VAlign(VAlign_Top)[ SNew(SImage).Image(B).ColorAndOpacity(FLinearColor(Light, Light, Light)) ])
			: Block(FSlateColor(FLinearColor(0.014f, 0.015f, 0.012f)));
	}

	FString NameOf(const FString& Who)
	{
		const FLabCharacter* C = ULabSaves::Find(Who);
		return C ? C->Name : FLabSettings::L(TEXT("no character yet"), TEXT("nog geen personage"));
	}
	const FString Middot = TEXT("   ·   ");

	// ---- the loading screen
	struct FPlace { const TCHAR* File; const TCHAR* En; const TCHAR* Nl; };
	const FPlace Places[] = {
		{TEXT("laden_museum.png"), TEXT("The Museum"), TEXT("Het museum")}, {TEXT("laden_grachten.png"), TEXT("The Canals"), TEXT("De grachten")},
		{TEXT("laden_haven.png"), TEXT("The Harbour"), TEXT("De haven")}, {TEXT("laden_polder.png"), TEXT("The Polder"), TEXT("De polder")},
		{TEXT("laden_basis.png"), TEXT("The Base"), TEXT("De basis")}};
	const FPlace OldPicture{TEXT("laadscherm.png"), TEXT("The Canals"), TEXT("De grachten")};
	const FPlace* Place = &OldPicture;
	FString WorldName;
	double Started = 0.0;
	float Expected = 60.f;

	const TCHAR* const Tips[][2] = {
		{TEXT("V switches between first and third person."), TEXT("V wisselt tussen first en third person.")},
		{TEXT("M opens the map. Click a place and the route shows on the small map."), TEXT("M opent de kaart. Klik een plek aan en de route staat op de kleine kaart.")},
		{TEXT("By day a drawn weapon gets you a warning first. Put it away within 8 seconds."), TEXT("Overdag krijg je met een getrokken wapen eerst een waarschuwing. Stop het binnen 8 seconden weg.")},
		{TEXT("1 rifle, 2 pistol, 3 torch, X puts it away. Left mouse turns the torch on or off."), TEXT("1 geweer, 2 pistool, 3 zaklamp, X stopt het weg. Linkermuis zet de zaklamp aan of uit.")},
		{TEXT("Right mouse aims. With the torch it points the beam ahead."), TEXT("Rechtermuis richt. Met de zaklamp schijn je dan recht vooruit.")},
		{TEXT("Guards notice you faster in the light. Stay in the shadows at night."), TEXT("Bewakers zien je sneller in het licht. Blijf 's nachts in de schaduw.")},
		{TEXT("Come up behind a guard unseen to take him down."), TEXT("Kom ongezien achter een bewaker om hem uit te schakelen.")},
		{TEXT("F lifts a body. Hide them: a guard who finds a colleague raises the alarm."), TEXT("F tilt een lichaam op. Verstop ze: een bewaker die een collega vindt, slaat alarm.")},
		{TEXT("Q takes cover, G whistles to lure a guard."), TEXT("Q zoekt dekking, G fluit om een bewaker te lokken.")}};

	// shortcut: timed by the last loading, not a count of bytes; it never fills up before the world stands
	float Progress() { return 0.97f * (1.f - FMath::Exp(-3.f * float(FPlatformTime::Seconds() - Started) / Expected)); }
}

const FSlateBrush* LabLoading::Picture(const FString& File)
{
	static TMap<FString, TSharedPtr<FSlateDynamicImageBrush>> Known;
	if (const TSharedPtr<FSlateDynamicImageBrush>* B = Known.Find(File))
	{
		return B->Get();
	}
	const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("Splash") / File);
	TSharedPtr<FSlateDynamicImageBrush> B;
	if (IFileManager::Get().FileExists(*Path))
	{
		// only the proportions count, every picture fills its place
		B = MakeShared<FSlateDynamicImageBrush>(FName(*Path), File.StartsWith(TEXT("personages")) ? FVector2D(900.f, 1200.f) : FVector2D(1920.f, 1080.f));
	}
	return Known.Add(File, B).Get();
}

void LabLoading::Next(const FString& World)
{
	WorldName = World;
	Started = FPlatformTime::Seconds();
	GConfig->GetFloat(TEXT("LabMenu"), TEXT("LoadSeconds"), Expected, GGameUserSettingsIni);
	Expected = FMath::Clamp(Expected, 10.f, 240.f);
	TArray<const FPlace*> There;
	for (const FPlace& P : Places)
	{
		if (&P != Place && Picture(P.File))
		{
			There.Add(&P);
		}
	}
	Place = There.Num() ? There[FMath::RandRange(0, There.Num() - 1)] : &OldPicture;
}

void LabLoading::Done()
{
	if (Started > 0.0)
	{
		GConfig->SetFloat(TEXT("LabMenu"), TEXT("LoadSeconds"), float(FPlatformTime::Seconds() - Started), GGameUserSettingsIni);
		Started = 0.0;
	}
}

void SLabLoading::Construct(const FArguments&)
{
	if (Started <= 0.0)
	{
		LabLoading::Next(WorldName);      // a map opened without the start screen
	}
	const FSlateBrush* B = LabLoading::Picture(Place->File);
	const FLinearColor Track(1.f, 1.f, 1.f, 0.18f);
	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot()[ Block(FSlateColor(FLinearColor::Black)) ]
		+ SOverlay::Slot()[ B ? FullCover(B) : SNullWidget::NullWidget ]
		+ SOverlay::Slot()[ Shade(0.95f, 0.f, 0.6f, true) ]
		+ SOverlay::Slot()
		[
			// laid out on 1920 x 1080 and scaled: neither the movie player nor the viewport does that for us
			SNew(SScaleBox).Stretch(EStretch::ScaleToFit)
			[
				SNew(SBox).WidthOverride(1920.f).HeightOverride(1080.f).Padding(FMargin(90.f, 0.f, 90.f, 64.f)).VAlign(VAlign_Bottom)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()[ Words(Str(WorldName).ToUpper(), SemiBold, 22, Accent) ]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 26)[ Words(Tr(Place->En, Place->Nl), Condensed, 92) ]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 22)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().FillWidth(1.f)
						[ Words(TAttribute<FText>::CreateLambda([]() { const TCHAR* const* X = Tips[int32(FPlatformTime::Seconds() / 7.0) % UE_ARRAY_COUNT(Tips)]; return Tr(X[0], X[1]); }), Medium, 24) ]
						+ SHorizontalBox::Slot().AutoWidth()
						[ Words(TAttribute<FText>::CreateLambda([]() { return Str(FString::Printf(TEXT("%s   %d%%"), *FLabSettings::L(TEXT("Loading the city"), TEXT("De stad laden")), FMath::FloorToInt(Progress() * 100.f))); }), Medium, 24, Dim) ]
					]
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(SBox).HeightOverride(5.f)
						[
							SNew(SOverlay)
							+ SOverlay::Slot()[ Block(FSlateColor(Track)) ]
							+ SOverlay::Slot()
							[
								SNew(SBox).RenderTransformPivot(FVector2D(0.0, 0.0))
								.RenderTransform_Lambda([]() { return TOptional<FSlateRenderTransform>(FSlateRenderTransform(FScale2D(Progress(), 1.f))); })
								[ Block(FSlateColor(Accent)) ]
							]
						]
					]
				]
			]
		]
	];
}

ALabStartMode::ALabStartMode()
{
	DefaultPawnClass = nullptr;
	HUDClass = ALabStartHUD::StaticClass();
}

void ALabStartHUD::BeginPlay()
{
	Super::BeginPlay();
	APlayerController* PC = GetOwningPlayerController();
	if (!PC || !PC->IsLocalController())
	{
		return;
	}
	FLabSettings::ApplyLive();
	// nothing but pictures: the graphics card can rest. A second late: the .bat's own t.MaxFPS comes after this. ALabHUD's
	// ApplyLive puts the player's limit back
	FTimerHandle Rest;
	GetWorldTimerManager().SetTimer(Rest, FTimerDelegate::CreateLambda([]() { GEngine->SetMaxFPS(60.f); }), 1.f, false);
	if (ULabOnline* O = ULabOnline::Get(this))
	{
		O->Leave();                  // every way out of a game ends here
	}
	Menu = CreateWidget<ULabStartWidget>(PC);
	Menu->Open();
}

void ULabStartWidget::Open()
{
	AddToViewport(10);
	Show(EPage::Main);
	// tests: -LabPage=load|join|choose for a picture of that page, -LabContinue as if Continue was pressed
	FString Test;
	if (FParse::Value(FCommandLine::Get(), TEXT("LabPage="), Test))
	{
		For = ULabSaves::Get(this)->NewWorld();
		Show(Test == TEXT("load") ? EPage::Load : Test == TEXT("join") ? EPage::Join : EPage::Choose);
	}
	static bool bOnce = false;
	if (!bOnce && FParse::Param(FCommandLine::Get(), TEXT("LabContinue")))
	{
		bOnce = true;
		Press();
	}
}

void ULabStartWidget::Choose(ULabSave* InWorld)
{
	For = InWorld;
	bInWorld = true;
	AddToViewport(30);
	Show(EPage::Choose);
}

void ULabStartWidget::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
	TextHandle = FLabSettings::OnChanged.AddUObject(this, &ULabStartWidget::Fill);
	if (ULabOnline* O = ULabOnline::Get(this))
	{
		OnlineHandle = O->OnChanged.AddUObject(this, &ULabStartWidget::Fill);
	}
}

void ULabStartWidget::NativeDestruct()
{
	FLabSettings::OnChanged.Remove(TextHandle);
	if (ULabOnline* O = ULabOnline::Get(this))
	{
		O->OnChanged.Remove(OnlineHandle);
	}
	if (UWorld* W = GetWorld())
	{
		W->GetTimerManager().ClearTimer(SearchTimer);
	}
	Super::NativeDestruct();
}

void ULabStartWidget::ReleaseSlateResources(bool bReleaseChildren)
{
	Super::ReleaseSlateResources(bReleaseChildren);
	Body.Reset();
	Scroll.Reset();
}

TSharedRef<SWidget> ULabStartWidget::RebuildWidget()
{
	return SNew(SOverlay)
		+ SOverlay::Slot()[ Block(FSlateColor(FLinearColor::Black)) ]
		+ SOverlay::Slot()[ Slides() ]
		+ SOverlay::Slot()[ SAssignNew(Body, SBox) ];
}

void ULabStartWidget::Focus()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		FInputModeUIOnly M;
		M.SetWidgetToFocus(TakeWidget());
		PC->SetInputMode(M);
		PC->SetShowMouseCursor(true);
	}
}

void ULabStartWidget::Show(EPage To)
{
	Page = To;
	At = 0;
	AskDelete = INDEX_NONE;
	GetWorld()->GetTimerManager().ClearTimer(SearchTimer);
	if (Page == EPage::Join)
	{
		GetWorld()->GetTimerManager().SetTimer(SearchTimer, FTimerDelegate::CreateUObject(this, &ULabStartWidget::SearchAgain), 10.f, true, 0.01f);
	}
	Fill();
	Focus();
}

void ULabStartWidget::SearchAgain()
{
	if (ULabOnline* O = ULabOnline::Get(this))
	{
		O->Search();
	}
}

void ULabStartWidget::Fill()
{
	if (!Body.IsValid())
	{
		return;
	}
	Lines.Reset();
	LineWidgets.Reset();
	Scroll.Reset();
	const TSharedRef<SWidget> Inside = Page == EPage::Main ? MainPage() : Page == EPage::Load ? LoadPage() : Page == EPage::Join ? JoinPage() : ChoosePage();
	At = FMath::Clamp(At, 0, FMath::Max(0, Lines.Num() - 1));
	TSharedRef<SHorizontalBox> Foot = SNew(SHorizontalBox);
	auto Add = [&Foot](const FString& K, const FText& What) { Foot->AddSlot().AutoWidth()[ KeyHint(K, What) ]; };
	if (Page == EPage::Main)
	{
		Add(FLabSettings::L(TEXT("ARROWS"), TEXT("PIJLTJES")), Tr(TEXT("Choose"), TEXT("Kiezen")));
		Add(TEXT("ENTER"), Tr(TEXT("Select"), TEXT("Openen")));
	}
	else
	{
		if (Page != EPage::Choose)
		{
			Add(TEXT("ENTER"), Page == EPage::Load ? Tr(TEXT("Play"), TEXT("Spelen")) : Tr(TEXT("Join"), TEXT("Meedoen")));
		}
		if (Page == EPage::Load && Worlds.Num())
		{
			Add(TEXT("DEL"), Tr(TEXT("Delete"), TEXT("Verwijderen")));
		}
		Add(TEXT("ESC"), bInWorld ? Tr(TEXT("Leave"), TEXT("Weggaan")) : Tr(TEXT("Back"), TEXT("Terug")));
	}
	Body->SetContent(SNew(SOverlay)
		+ SOverlay::Slot()[ Shade(Page == EPage::Main ? 0.93f : 0.95f, 0.05f, 0.7f, false) ]
		+ SOverlay::Slot()[ Shade(0.7f, 0.f, 0.3f, true) ]
		+ SOverlay::Slot()[ Inside ]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(0, 0, 70, 46)[ Foot ]);
}

TSharedRef<SWidget> ULabStartWidget::Line(const TSharedRef<SWidget>& Inside, TFunction<void()> Do)
{
	const int32 No = Lines.Add(MoveTemp(Do));
	auto On = [this, No]() { return At == No; };
	const TSharedRef<SWidget> W = SNew(SButton).IsFocusable(false).ButtonStyle(&NoButton()).ContentPadding(0)
		.OnHovered_Lambda([this, No]() { At = No; if (AskDelete != INDEX_NONE && AskDelete != No) { AskDelete = INDEX_NONE; Fill(); } })
		.OnClicked_Lambda([this, No]() { At = No; Press(); return FReply::Handled(); })
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()
			[ SNew(SBox).WidthOverride(4.f)[ Block(TAttribute<FSlateColor>::CreateLambda([On]() { return FSlateColor(On() ? Accent : FLinearColor::Transparent); })) ] ]
			+ SHorizontalBox::Slot().FillWidth(1.f)
			[
				SNew(SBorder).BorderImage(&Solid()).Padding(0)
				.BorderBackgroundColor_Lambda([On]() { return FSlateColor(On() ? Accent.CopyWithNewOpacity(0.10f) : FLinearColor::Transparent); })
				[ Inside ]
			]
		];
	LineWidgets.Add(W);
	return W;
}

TSharedRef<SWidget> ULabStartWidget::MainPage()
{
	Worlds.Reset();
	const ULabSaves* Saves = ULabSaves::Get(this);
	Worlds.Append(Saves->MyWorlds());
	TSharedRef<SVerticalBox> Menu = SNew(SVerticalBox);
	auto Item = [&](const FText& Name, const FString& Under, TFunction<void()> Do)
	{
		TSharedRef<SVerticalBox> Two = SNew(SVerticalBox) + SVerticalBox::Slot().AutoHeight()[ Words(Name, Condensed, 46) ];
		if (!Under.IsEmpty())
		{
			Two->AddSlot().AutoHeight().Padding(0, 6, 0, 0)[ Words(Str(Under), Medium, 20, Dim) ];
		}
		Menu->AddSlot().AutoHeight()[ Line(SNew(SBox).Padding(FMargin(22.f, 13.f))[ Two ], MoveTemp(Do)) ];
	};
	if (Worlds.Num())
	{
		ULabSave* S = Worlds[0];
		Item(Tr(TEXT("Continue game"), TEXT("Verder spelen")), S->Title + Middot + NameOf(S->Character) + Middot + ULabSaves::Euro(S->Saldo), [this, S]() { Play(S); });
		Item(Tr(TEXT("Load game"), TEXT("Spel laden")), FString(), [this]() { Show(EPage::Load); });
	}
	else
	{
		Item(Tr(TEXT("New game"), TEXT("Nieuw spel")), FString(), [this]() { Play(ULabSaves::Get(this)->NewWorld()); });
	}
	Item(Tr(TEXT("Join game"), TEXT("Meedoen")), FString(), [this]() { Show(EPage::Join); });
	Item(Tr(TEXT("Settings"), TEXT("Instellingen")), FString(), [this]()
	{
		if (!Settings)
		{
			Settings = CreateWidget<ULabSettingsWidget>(GetOwningPlayer());
		}
		Settings->OpenFrom(this);
	});
	Item(Tr(TEXT("Quit game"), TEXT("Afsluiten")), FString(), [this]() { GetOwningPlayer()->ConsoleCommand(TEXT("quit")); });
	const ULabOnline* O = ULabOnline::Get(this);
	return SNew(SOverlay)
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(110, 105, 0, 0)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[ Words(Str(TEXT("THE LONG\nWAY OUT")), Condensed, 118) ]
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(0, 22, 0, 0)[ SNew(SBox).WidthOverride(120.f).HeightOverride(5.f)[ Block(FSlateColor(Accent)) ] ]
		]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(84, 470, 0, 0)
		[
			SNew(SBox).WidthOverride(620.f)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[ Menu ]
				+ SVerticalBox::Slot().AutoHeight().Padding(26, 18, 0, 0)[ Words(Str(O ? O->Trouble : FString()), Medium, 21, Accent) ]
			]
		]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(110, 0, 0, 46)[ Words(Str(TEXT("L O W L A N D   G A M E S")), Medium, 19, Dim) ];
}

TSharedRef<SWidget> ULabStartWidget::WorldLine(const FString& Who, const FString& Title, const FString& Under, const FString& Right, const FString& RightUnder, TFunction<void()> Do)
{
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()
		[
			Line(SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().Padding(20, 16, 26, 16)[ SNew(SBox).WidthOverride(92.f).HeightOverride(92.f).Clipping(EWidgetClipping::ClipToBounds)[ Portrait(Who) ] ]
				+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()[ Words(Str(Title), Condensed, 34) ]
					+ SVerticalBox::Slot().AutoHeight()[ Words(Str(Under), Medium, 20, Dim) ]
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 40, 0)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)[ Words(Str(Right), Condensed, 34) ]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)[ Words(Str(RightUnder), Medium, 20, Dim) ]
				], MoveTemp(Do))
		]
		+ SVerticalBox::Slot().AutoHeight()[ SNew(SBox).HeightOverride(1.f)[ Block(FSlateColor(LabStyle::Line)) ] ];
}

namespace
{
	TSharedRef<SWidget> Panel1000(const FText& Title, const TSharedRef<SWidget>& Inside)
	{
		return SNew(SBox).HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(FMargin(110.f, 110.f, 0.f, 0.f))
			[
				SNew(SBox).WidthOverride(1000.f)
				[
					SNew(SBorder).BorderImage(&Solid()).BorderBackgroundColor(Panel.CopyWithNewOpacity(0.88f)).Padding(FMargin(0.f, 40.f, 0.f, 36.f))
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().Padding(44, 0, 44, 26)[ Words(Title, Condensed, 64) ]
						+ SVerticalBox::Slot().AutoHeight()[ Inside ]
					]
				]
			];
	}

	FString DayOf(const FDateTime& D)
	{
		const int32 Days = (FDateTime::Now().GetDate() - D.GetDate()).GetDays();
		const FString Clock = D.ToString(TEXT("%H:%M"));
		return Days == 0 ? FLabSettings::L(TEXT("Today, "), TEXT("Vandaag, ")) + Clock : Days == 1 ? FLabSettings::L(TEXT("Yesterday, "), TEXT("Gisteren, ")) + Clock : D.ToString(TEXT("%d-%m-%Y"));
	}

	FString TimeOf(double Seconds)
	{
		const int32 Min = int32(Seconds / 60.0);
		const FString M = FString::Printf(TEXT("%d min"), Min % 60);
		return (Min >= 60 ? FString::Printf(TEXT("%d %s "), Min / 60, *FLabSettings::L(TEXT("h"), TEXT("u"))) + M : M) + FLabSettings::L(TEXT(" played"), TEXT(" gespeeld"));
	}
}

TSharedRef<SWidget> ULabStartWidget::LoadPage()
{
	Worlds.Reset();
	Worlds.Append(ULabSaves::Get(this)->MyWorlds());
	SAssignNew(Scroll, SScrollBox).ScrollBarThickness(FVector2D(4.f, 4.f));
	for (int32 i = 0; i < Worlds.Num(); ++i)
	{
		ULabSave* S = Worlds[i];
		const FString Under = AskDelete == i ? FLabSettings::L(TEXT("Press DEL again: this world is gone for good"), TEXT("Druk nog eens op DEL: deze wereld is dan voorgoed weg"))
			: NameOf(S->Character) + Middot + TimeOf(S->Seconds);
		Scroll->AddSlot()[ WorldLine(S->Character, S->Title, Under, ULabSaves::Euro(S->Saldo), DayOf(S->Played), [this, S]() { Play(S); }) ];
	}
	const TSharedRef<SWidget> New = Line(SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(24, 28)[ Words(Tr(TEXT("+   New game"), TEXT("+   Nieuw spel")), Condensed, 38, Accent) ]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 40, 0)
		[ Words(Tr(TEXT("A new world, a new character, € 200 to start with"), TEXT("Een nieuwe wereld, een nieuw personage, € 200 om mee te beginnen")), Medium, 20, Dim) ],
		[this]() { Play(ULabSaves::Get(this)->NewWorld()); });
	return Panel1000(Tr(TEXT("Load game"), TEXT("Spel laden")), SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[ SNew(SBox).MaxDesiredHeight(560.f)[ Scroll.ToSharedRef() ] ]
		+ SVerticalBox::Slot().AutoHeight()[ New ]);
}

TSharedRef<SWidget> ULabStartWidget::JoinPage()
{
	ULabOnline* O = ULabOnline::Get(this);
	const ULabSaves* Saves = ULabSaves::Get(this);
	TSharedRef<SVerticalBox> List = SNew(SVerticalBox);
	auto Say = [&](const FText& What, const FLinearColor& C) { List->AddSlot().AutoHeight().Padding(44, 8)[ SNew(STextBlock).AutoWrapText(true).Text(What).Font(Font(Medium, 18.f)).ColorAndOpacity(C) ]; };
	Say(Tr(TEXT("Friends on Steam who are playing now"), TEXT("Vrienden op Steam die nu spelen")), Accent);
	for (int32 i = 0; O && i < O->Games.Num(); ++i)
	{
		const FLabFriendGame& G = O->Games[i];
		const ULabSave* Mine = Saves->FindWorld(G.Id);
		const FString Who = Mine ? Mine->Character : FString();
		List->AddSlot().AutoHeight()
		[
			WorldLine(Who, G.Friend, G.World + Middot + (Mine ? FLabSettings::L(TEXT("you play "), TEXT("jij speelt ")) + NameOf(Who) + FLabSettings::L(TEXT(" here"), TEXT(" hier"))
					: FLabSettings::L(TEXT("new for you: choose a character"), TEXT("nieuw voor jou: kies een personage"))),
				FString::Printf(TEXT("%d / %d"), G.Players, G.Max), FLabSettings::L(TEXT("players"), TEXT("spelers")),
				[this, G]() { if (ULabOnline* P = ULabOnline::Get(this)) { P->Trouble.Empty(); P->Join(G); } })
		];
	}
	if (!O || !O->HasSteam())
	{
		Say(Tr(TEXT("Steam is not running. Start Steam and log in, then start the game again."), TEXT("Steam staat niet aan. Start Steam, log in en start het spel dan opnieuw.")), Text);
	}
	else if (!O->Games.Num())
	{
		Say(O->IsSearching() ? Tr(TEXT("Looking for your friends..."), TEXT("Je vrienden worden gezocht...")) : Tr(TEXT("None of your friends is playing right now. This list refreshes by itself."), TEXT("Geen van je vrienden speelt nu. Deze lijst ververst vanzelf.")), Text);
	}
	if (O && !O->Trouble.IsEmpty())
	{
		Say(Str(O->Trouble), Accent);
	}
	Say(Tr(TEXT("Playing yourself? Then your friends see your world here and can join."), TEXT("Speel je zelf? Dan zien je vrienden jouw wereld hier staan en kunnen ze meedoen.")), Dim);
	return Panel1000(Tr(TEXT("Join game"), TEXT("Meedoen")), List);
}

TSharedRef<SWidget> ULabStartWidget::ChoosePage()
{
	TSharedRef<SUniformGridPanel> Grid = SNew(SUniformGridPanel).SlotPadding(FMargin(6.f));
	const TArray<const FLabCharacter*> All = ULabSaves::Playable();
	TSharedRef<SOverlay> Big = SNew(SOverlay);
	for (int32 i = 0; i < All.Num(); ++i)
	{
		auto On = [this, i]() { return At == i; };
		Lines.Add([this]() { Chosen(); });
		const TSharedRef<SWidget> Card = SNew(SButton).IsFocusable(false).ButtonStyle(&NoButton()).ContentPadding(0)
			.OnClicked_Lambda([this, i]() { At = i; return FReply::Handled(); })
			[
				SNew(SBorder).BorderImage(&Solid()).Padding(3.f)
				.BorderBackgroundColor_Lambda([On]() { return FSlateColor(On() ? Accent : FLinearColor(0.014f, 0.015f, 0.012f)); })
				[
					// a fixed size: the picture itself asks for 900 x 1200, and only five cards fitted on the screen
					SNew(SBox).WidthOverride(184.f).HeightOverride(190.f).Clipping(EWidgetClipping::ClipToBounds)
					[
						SNew(SOverlay)
						+ SOverlay::Slot()[ Portrait(All[i]->Key, 0.8f) ]
						+ SOverlay::Slot().VAlign(VAlign_Bottom)
						[ SNew(SBorder).BorderImage(&Solid()).BorderBackgroundColor(NearBlack.CopyWithNewOpacity(0.72f)).Padding(FMargin(10.f, 4.f, 10.f, 6.f))[ Words(Str(All[i]->Name), Condensed, 24) ] ]
					]
				]
			];
		LineWidgets.Add(Card);
		Grid->AddSlot(i % 5, i / 5)[ Card ];
		Big->AddSlot()[ SNew(SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBorder")).Padding(0.f).Clipping(EWidgetClipping::ClipToBounds).Visibility_Lambda([On]() { return On() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })[ Portrait(All[i]->Key) ] ];
	}
	auto Name = [this, All](const FString& Before) { return TAttribute<FText>::CreateLambda([this, All, Before]() { return Str(All.IsValidIndex(At) ? Before + All[At]->Name : FString()); }); };
	return SNew(SOverlay)
		+ SOverlay::Slot()[ SNew(SBackgroundBlur).BlurStrength(18.f)[ Block(FSlateColor(NearBlack.CopyWithNewOpacity(0.72f))) ] ]
		+ SOverlay::Slot().HAlign(HAlign_Right)
		[
			SNew(SBox).WidthOverride(740.f)
			[
				SNew(SOverlay)
				+ SOverlay::Slot()[ Big ]
				+ SOverlay::Slot()[ Shade(1.f, 0.f, 0.3f, false) ]
				+ SOverlay::Slot()[ Shade(0.95f, 0.f, 0.45f, true) ]
			]
		]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(90, 70, 0, 0)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[ Words(Tr(TEXT("Choose your character"), TEXT("Kies je personage")), Condensed, 80) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 30)
			[ Words(Tr(TEXT("You choose once for this world. After that you always play as this character here."), TEXT("Je kiest één keer voor deze wereld. Daarna speel je hier altijd als dit personage.")), Medium, 24, Dim) ]
			+ SVerticalBox::Slot().AutoHeight()[ SNew(SBox).WidthOverride(1010.f).HAlign(HAlign_Left)[ Grid ] ]
		]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(0, 0, 70, 120)
		[
			SNew(SBox).WidthOverride(560.f)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[ Words(Name(FString()), Condensed, 96) ]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 24)
				[
					SNew(STextBlock).AutoWrapText(true).Font(Font(Medium, 18.f)).ColorAndOpacity(Dim)
					.Text(Tr(TEXT("All characters are equally strong and fast. Hair and clothes you change in the city."), TEXT("Alle personages zijn even sterk en snel. Haar en kleding verander je in de stad.")))
				]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)
				[
					SNew(SButton).IsFocusable(false).ButtonStyle(&NoButton()).ContentPadding(0).OnClicked_Lambda([this]() { Chosen(); return FReply::Handled(); })
					[ SNew(SBorder).BorderImage(&Solid()).BorderBackgroundColor(Accent).Padding(FMargin(34.f, 14.f))[ Words(Name(FLabSettings::L(TEXT("Play as "), TEXT("Speel als "))), SemiBold, 26, NearBlack) ] ]
				]
			]
		];
}

void ULabStartWidget::Press()
{
	if (Lines.IsValidIndex(At))
	{
		const TFunction<void()> Do = Lines[At];      // it may rebuild the page
		Do();
	}
}

void ULabStartWidget::Move(int32 By)
{
	if (Lines.IsValidIndex(At + By))
	{
		At += By;
		if (Page == EPage::Load && AskDelete != INDEX_NONE)
		{
			AskDelete = INDEX_NONE;
			Fill();
		}
		if (Scroll.IsValid() && LineWidgets.IsValidIndex(At) && LineWidgets[At].IsValid() && At < Worlds.Num())
		{
			Scroll->ScrollDescendantIntoView(LineWidgets[At].Pin());
		}
	}
}

FReply ULabStartWidget::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey K = InKeyEvent.GetKey();
	const int32 Row = Page == EPage::Choose ? 5 : 1;
	if (K == EKeys::Up || K == EKeys::W) { Move(-Row); }
	else if (K == EKeys::Down || K == EKeys::S) { Move(Row); }
	else if (Page == EPage::Choose && (K == EKeys::Left || K == EKeys::A)) { Move(-1); }
	else if (Page == EPage::Choose && (K == EKeys::Right || K == EKeys::D)) { Move(1); }
	else if (K == EKeys::Enter && !InKeyEvent.IsRepeat()) { Press(); }
	else if (K == EKeys::Escape && !InKeyEvent.IsRepeat()) { Back(); }
	else if (K == EKeys::Delete && Page == EPage::Load && !InKeyEvent.IsRepeat()) { DeleteWorld(); }
	else { return Super::NativeOnKeyDown(InGeometry, InKeyEvent); }
	return FReply::Handled();
}

void ULabStartWidget::Back()
{
	if (bInWorld)
	{
		GetOwningPlayer()->ConsoleCommand(TEXT("disconnect"));
	}
	else if (Page != EPage::Main)
	{
		Show(EPage::Main);
	}
}

void ULabStartWidget::DeleteWorld()
{
	if (!Worlds.IsValidIndex(At))
	{
		return;
	}
	if (AskDelete == At)
	{
		ULabSaves::Get(this)->Delete(Worlds[At]);
		AskDelete = INDEX_NONE;
	}
	else
	{
		AskDelete = At;
	}
	Fill();
}

void ULabStartWidget::Play(ULabSave* S)
{
	if (S->Character.IsEmpty())
	{
		For = S;
		Show(EPage::Choose);
		return;
	}
	ULabSaves::Get(this)->Play(S);
	if (ULabOnline* O = ULabOnline::Get(this))
	{
		O->Trouble.Empty();
	}
	LabLoading::Next(S->Title);
	UGameplayStatics::OpenLevel(this, TEXT("/Game/Maps/Wereld"), true, TEXT("listen"));
}

void ULabStartWidget::Chosen()
{
	const TArray<const FLabCharacter*> All = ULabSaves::Playable();
	if (!For || !All.IsValidIndex(At))
	{
		return;
	}
	For->Character = All[At]->Key;
	if (!bInWorld)
	{
		Play(For);
		return;
	}
	ULabSaves::Get(this)->Write();       // ULabPlayerComponent::SendSaldo is waiting for it
	APlayerController* PC = GetOwningPlayer();
	RemoveFromParent();
	PC->SetInputMode(FInputModeGameOnly());
	PC->SetShowMouseCursor(false);
}
