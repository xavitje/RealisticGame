// Rafi 25-12: "het is niet duidelijk wat je moet doen als je de game start": the first game's lessons on screen, the handbook
// that lies in the base to look things up later, and the alarm clock at a bed. All drawn by ALabHUD in the look of the menus.
#include "LabHUD.h"

#include "Algo/Count.h"
#include "Engine/Canvas.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "GameFramework/Pawn.h"
#include "Engine/Texture2D.h"
#include "GameFramework/PlayerController.h"
#include "LabCar.h"
#include "LabHeist.h"
#include "LabPlayerComponent.h"
#include "LabSettings.h"
#include "LabShop.h"
#include "Misc/ConfigCacheIni.h"

namespace
{
	const FLinearColor Ink = LabStyle::Text, Faint = LabStyle::Dim, Amber = LabStyle::Accent, Back(0.004f, 0.005f, 0.004f, 0.94f), Lit(1.f, 1.f, 1.f, 0.07f);

	/** {k_use} and the like become the key as the player has set it. */
	FString Keys(FString T)
	{
		int32 A, B;
		while (T.FindChar(TEXT('{'), A) && T.FindChar(TEXT('}'), B) && B > A)
		{
			const FString Id = T.Mid(A + 1, B - A - 1);
			T = T.Left(A) + FLabSettings::KeyText(FLabSettings::Key(*Id)) + T.Mid(B + 1);
		}
		return T;
	}

	// a line that starts with "- " is a point in a list, one with "# " a small heading
	struct FPage { const TCHAR* En; const TCHAR* Nl; TArray<const TCHAR*> TextEn, TextNl; };
	const TArray<FPage>& Book()
	{
		static const TArray<FPage> P = {
			{TEXT("Getting started"), TEXT("Beginnen"),
				{TEXT("You are a crew of thieves. The museum across the water is full of art and jewellery: get in, fill a bag, get away from the police and sell the loot to the fence."),
				 TEXT("# In this order"),
				 TEXT("- Earn your first money and buy tools from the fence."),
				 TEXT("- Visit the museum by day and look around. What you find out appears on the plan board."),
				 TEXT("- Put a getaway car near the base."),
				 TEXT("- Go in at night, take the loot, and drive it home."),
				 TEXT("The box under the small map always says what you can do next.")},
				{TEXT("Jullie zijn een dievenbende. Het museum aan de overkant ligt vol kunst en juwelen: kom binnen, vul een tas, ontsnap aan de politie en verkoop de buit aan de heler."),
				 TEXT("# In deze volgorde"),
				 TEXT("- Verdien je eerste geld en koop gereedschap bij de heler."),
				 TEXT("- Bezoek het museum overdag en kijk rond. Wat je ontdekt, komt op het planbord."),
				 TEXT("- Zet een vluchtauto bij de basis."),
				 TEXT("- Ga 's nachts naar binnen, pak de buit en rijd hem naar huis."),
				 TEXT("In het vakje onder de kleine kaart staat altijd wat je nu kunt doen.")}},
			{TEXT("Making money"), TEXT("Geld verdienen"),
				{TEXT("You start with 200 euros. That buys one or two tools, not everything."),
				 TEXT("# Loot from the museum"),
				 TEXT("- Take a bag along (it lies in the base), stand at a piece and press {k_use}."),
				 TEXT("- The fence at the table in the living room buys it: stand by him with the bag and press {k_use}. He pays 40 percent of what it is worth, split equally between everyone who was there."),
				 TEXT("- He does not buy while the police are looking for you."),
				 TEXT("# Shops"),
				 TEXT("- The first money: aim a gun at the cashier of the supermarket and keep aiming. The till is emptied for you, 280 to 520 euros. The police come, so leave at once."),
				 TEXT("- Food: take it from the shelf with {k_use}, pay at the checkout, eat with {k_eat} to recover health. Walking out without paying works too, if the cashier does not see you."),
				 TEXT("- Barber and clothes shop: press {k_use} at the counter, try things on and pay. With another look the police no longer recognise you, once they have lost sight of you."),
				 TEXT("Your money and tools are kept for the next game.")},
				{TEXT("Je begint met 200 euro. Daarvan koop je een of twee stuks gereedschap, niet alles."),
				 TEXT("# Buit uit het museum"),
				 TEXT("- Neem een tas mee (die ligt in de basis), ga bij een stuk staan en druk op {k_use}."),
				 TEXT("- De heler aan de tafel in de woonkamer koopt het: ga met de tas bij hem staan en druk op {k_use}. Hij betaalt 40 procent van de waarde, eerlijk verdeeld over iedereen die erbij was."),
				 TEXT("- Zolang de politie je zoekt, koopt hij niets."),
				 TEXT("# Winkels"),
				 TEXT("- Het eerste geld: richt een wapen op de kassier van de supermarkt en blijf richten. De kassa wordt voor je leeggehaald, 280 tot 520 euro. De politie komt, dus ga meteen weg."),
				 TEXT("- Eten: pak het van het schap met {k_use}, betaal bij de kassa en eet met {k_eat} om gezondheid terug te krijgen. Weglopen zonder te betalen kan ook, als de kassier je niet ziet."),
				 TEXT("- Kapper en kledingwinkel: druk op {k_use} bij de toonbank, probeer wat uit en betaal. Met een ander uiterlijk herkent de politie je niet meer, als ze je eerst uit het oog verloren zijn."),
				 TEXT("Je geld en gereedschap blijven bewaard voor het volgende spel.")}},
			{TEXT("Preparing"), TEXT("Voorbereiden"),
				{TEXT("The plan board hangs in the living room. Press {k_use} to look at it, click to look closer."),
				 TEXT("# What goes on it"),
				 TEXT("- Look at a camera, a guard, a locked door or the security room for two seconds and it is noted on the board, for the whole crew."),
				 TEXT("- Somewhere in the museum lies a note with the code of a door. It lies in another place each game."),
				 TEXT("- Drive a car to the base and mark it with {k_use}: that is your getaway car."),
				 TEXT("# What the fence sells"),
				 TEXT("- Lockpick set: opens locked doors."),
				 TEXT("- Bolt cutter: for the chain on the gates behind the museum."),
				 TEXT("- Balaclava: harder to recognise. Put it on with {k_mask}, but not by day."),
				 TEXT("- Big bag: holds 8 pieces instead of 4.")},
				{TEXT("Het planbord hangt in de woonkamer. Druk op {k_use} om het te bekijken en klik om dichterbij te kijken."),
				 TEXT("# Wat erop komt"),
				 TEXT("- Kijk twee seconden naar een camera, een bewaker, een deur met slot of de beveiligingsruimte en het staat op het bord, voor de hele groep."),
				 TEXT("- Ergens in het museum ligt een briefje met de code van een deur. Elk spel op een andere plek."),
				 TEXT("- Rijd een auto naar de basis en markeer hem met {k_use}: dat is je vluchtauto."),
				 TEXT("# Wat de heler verkoopt"),
				 TEXT("- Lockpickset: opent deuren die op slot zitten."),
				 TEXT("- Betonschaar: voor de ketting op de poorten achter het museum."),
				 TEXT("- Bivakmuts: je bent moeilijker te herkennen. Opzetten met {k_mask}, maar niet overdag."),
				 TEXT("- Grote tas: er passen 8 stukken in in plaats van 4.")}},
			{TEXT("In the museum"), TEXT("In het museum"),
				{TEXT("Open from 10:00 to 17:00. One hour in the game takes one minute. After closing everything is locked and guards walk their rounds."),
				 TEXT("- Crouched and in the dark they notice you later; running and light give you away."),
				 TEXT("- Whistle with {k_whistle} to lure a guard. Come up behind him and press {k_use} to take him down."),
				 TEXT("- Hide a body ({k_carry} to carry it): a guard who finds a colleague raises the alarm."),
				 TEXT("- In the security room you switch off the cameras, and with a level 2 keycard the alarm as well. A guard has such a card on him."),
				 TEXT("- Glass cases have a sensor: take one with the alarm still on and the police are on their way.")},
				{TEXT("Open van 10:00 tot 17:00. Een uur in het spel duurt een minuut. Na sluitingstijd zit alles op slot en lopen er bewakers rond."),
				 TEXT("- Gehurkt en in het donker zien ze je later; rennen en licht verraden je."),
				 TEXT("- Fluit met {k_whistle} om een bewaker te lokken. Kom achter hem en druk op {k_use} om hem uit te schakelen."),
				 TEXT("- Verstop een lichaam ({k_carry} om het op te tillen): een bewaker die een collega vindt, slaat alarm."),
				 TEXT("- In de beveiligingsruimte zet je de camera's uit, en met een pasje van niveau 2 ook het alarm. Een bewaker heeft zo'n pasje bij zich."),
				 TEXT("- Vitrines hebben een sensor: pak je er een terwijl het alarm aan staat, dan is de politie onderweg.")}},
			{TEXT("Police"), TEXT("Politie"),
				{TEXT("After an alarm the police are there in about two and a half minutes. The time runs at the top of the screen."),
				 TEXT("- Only those who were seen have to get away. The rest can walk home calmly."),
				 TEXT("- On foot: more than 300 metres away and two minutes out of sight."),
				 TEXT("- By car: more than 500 metres away."),
				 TEXT("- Everyone down means caught, and the loot is gone."),
				 TEXT("- A friend who is down can be helped up with {k_use}.")},
				{TEXT("Na een alarm is de politie er in ongeveer tweeënhalve minuut. De tijd loopt bovenin beeld."),
				 TEXT("- Alleen wie gezien is, moet ontsnappen. De rest kan rustig naar huis lopen."),
				 TEXT("- Te voet: meer dan 300 meter weg en twee minuten uit het zicht."),
				 TEXT("- Met de auto: meer dan 500 meter weg."),
				 TEXT("- Is iedereen neer, dan zijn jullie gepakt en is de buit weg."),
				 TEXT("- Een vriend die neer is, help je overeind met {k_use}.")}},
			{TEXT("Cars and water"), TEXT("Auto's en water"),
				{TEXT("The crew's own car stands on the quay in front of the base. Any other car you find you can take too."),
				 TEXT("- {k_use} to get in and out. Friends ride along in the other seats."),
				 TEXT("- A car in the canal is lost."),
				 TEXT("- You can swim. Swim up against a quay to climb out.")},
				{TEXT("De eigen auto van de groep staat op de kade voor de basis. Elke andere auto die je tegenkomt, kun je ook meenemen."),
				 TEXT("- {k_use} om in en uit te stappen. Vrienden rijden mee op de andere plaatsen."),
				 TEXT("- Een auto in de gracht ben je kwijt."),
				 TEXT("- Je kunt zwemmen. Zwem tegen de kade aan om eruit te klimmen.")}},
			{TEXT("Sleeping and health"), TEXT("Slapen en gezondheid"),
				{TEXT("There are beds on the floors above the living room. Press {k_use} at a bed, set the alarm clock and sleep until that hour."),
				 TEXT("- You wake up with full health."),
				 TEXT("- With friends: the night only passes once everyone is in bed. The earliest alarm clock counts."),
				 TEXT("- You cannot sleep while the police are looking for you.")},
				{TEXT("Op de verdiepingen boven de woonkamer staan bedden. Druk bij een bed op {k_use}, zet de wekker en slaap tot dat uur."),
				 TEXT("- Je wordt helemaal gezond wakker."),
				 TEXT("- Met vrienden: de nacht gaat pas voorbij als iedereen in bed ligt. De vroegste wekker telt."),
				 TEXT("- Zolang de politie je zoekt, kun je niet slapen.")}},
			{TEXT("Controls"), TEXT("Besturing"),
				{TEXT("- W A S D: walk.  Shift: run.  C: crouch.  Space: jump."),
				 TEXT("- {k_use}: do something here, pick up, help up"),
				 TEXT("- {k_map}: map. Click a place on it and the route shows on the small map.  {k_view}: first or third person"),
				 TEXT("- {k_gear1} rifle, {k_gear2} pistol, {k_gear3} torch, {k_hol} put away"),
				 TEXT("- Right mouse: aim.  {k_fire}: fire.  {k_reload}: reload"),
				 TEXT("- Left mouse or {k_lamp}: torch on or off.  {k_cover}: take cover.  {k_dodge}: dodge"),
				 TEXT("- {k_whistle}: whistle.  {k_carry}: carry a body.  {k_mask}: balaclava"),
				 TEXT("- {k_cars}: list of all cars. Put one in front of you, or swap the car you face"),
				 TEXT("You can change the keys in Esc, Settings, Controls.")},
				{TEXT("- W A S D: lopen.  Shift: rennen.  C: hurken.  Spatie: springen."),
				 TEXT("- {k_use}: hier iets doen, oppakken, helpen"),
				 TEXT("- {k_map}: kaart. Klik een plek aan en de route staat op de kleine kaart.  {k_view}: first of third person"),
				 TEXT("- {k_gear1} geweer, {k_gear2} pistool, {k_gear3} zaklamp, {k_hol} wegstoppen"),
				 TEXT("- Rechtermuis: richten.  {k_fire}: schieten.  {k_reload}: herladen"),
				 TEXT("- Linkermuis of {k_lamp}: zaklamp aan of uit.  {k_cover}: dekking.  {k_dodge}: ontwijken"),
				 TEXT("- {k_whistle}: fluiten.  {k_carry}: lichaam optillen.  {k_mask}: bivakmuts"),
				 TEXT("- {k_cars}: lijst van alle auto's. Zet er een voor je neer, of wissel de auto voor je om"),
				 TEXT("De toetsen verander je in Esc, Instellingen, Besturing.")}},
		};
		return P;
	}

	// the first game: one thing at a time, ticked off by doing it
	struct FLesson { const TCHAR* En; const TCHAR* Nl; };
	const FLesson Lessons[] = {
		{TEXT("Walk around with W A S D and look with the mouse. Hold Shift to run."), TEXT("Loop rond met W A S D en kijk met de muis. Houd Shift ingedrukt om te rennen.")},
		{TEXT("Open the map with {k_map}. Drag it, zoom with the wheel, click a place for a route there, and close it again."), TEXT("Open de kaart met {k_map}. Sleep hem, zoom met het wiel, klik een plek aan voor de route erheen en sluit hem weer.")},
		{TEXT("Go to the plan board in the living room of the base and press {k_use}. Here you plan the heist."), TEXT("Ga naar het planbord in de woonkamer van de basis en druk op {k_use}. Hier plan je de kraak.")},
		{TEXT("Look at the things on the fence's table in the same room. He sells tools and buys your loot."), TEXT("Kijk naar de spullen op de tafel van de heler in dezelfde kamer. Hij verkoopt gereedschap en koopt je buit.")},
		{TEXT("Read the handbook on the table with {k_use}. Everything you want to look up later is in it."), TEXT("Lees het handboek op de tafel met {k_use}. Alles wat je later wilt opzoeken staat erin.")},
		{TEXT("Done. Visit the museum by day to scout it, or sleep in a bed upstairs until it opens at 10:00."), TEXT("Klaar. Verken het museum overdag, of slaap boven in een bed tot het om 10:00 opengaat.")},
	};
	constexpr int32 TutDone = 99;

	void SaveTutorial(int32 Step)
	{
		GConfig->SetInt(TEXT("LabUitleg"), TEXT("Stap"), Step, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
}

float ALabHUD::Wrapped(const FString& T, float X, float Y, float W, int32 Weight, float Size, const FLinearColor& C, bool bDraw)
{
	TArray<FString> Words;
	T.ParseIntoArray(Words, TEXT(" "), false);      // two spaces stay two spaces
	FString Line;
	const float Step = Size * 1.42f * Px;
	auto Out = [&]()
	{
		if (bDraw)
		{
			Txt(Line, X, Y, Weight, Size, C);
		}
		Y += Step;
		Line.Reset();
	};
	for (const FString& Word : Words)
	{
		if (!Line.IsEmpty() && TextSize(Line + TEXT(" ") + Word, Weight, Size).X > W)
		{
			Out();
		}
		Line += Line.IsEmpty() ? Word : TEXT(" ") + Word;
	}
	Out();
	return Y;
}

void ALabHUD::DrawBook()
{
	const float SW = Canvas->ClipX, SH = Canvas->ClipY, W = 1240.f * Px, H = 800.f * Px, X = (SW - W) * 0.5f, Y = (SH - H) * 0.5f, Side = 330.f * Px;
	const bool bNl = FLabSettings::L(TEXT("e"), TEXT("n")) == TEXT("n");
	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.55f), 0, 0, SW, SH);
	DrawRect(Back, X, Y, W, H);
	DrawRect(FLinearColor(1.f, 1.f, 1.f, 0.03f), X, Y, Side, H);
	Txt(FLabSettings::L(TEXT("Handbook"), TEXT("Handboek")), X + 34.f * Px, Y + 26.f * Px, LabStyle::Condensed, 46.f, Ink);
	const TArray<FPage>& P = Book();
	BookPage = FMath::Clamp(BookPage, 0, P.Num() - 1);
	Buttons.Reset();
	float RY = Y + 110.f * Px;
	for (int32 i = 0; i < P.Num(); ++i, RY += 48.f * Px)
	{
		const FBox2D B(FVector2D(X, RY), FVector2D(X + Side, RY + 48.f * Px));
		Buttons.Add(B);
		if (i == BookPage || B.IsInside(MouseAt))
		{
			DrawRect(Lit, X, RY, Side, 48.f * Px);
		}
		if (i == BookPage)
		{
			DrawRect(Amber, X, RY, 3.f * Px, 48.f * Px);
		}
		Txt(FLabSettings::L(P[i].En, P[i].Nl), X + 34.f * Px, RY + 10.f * Px, LabStyle::Medium, 21.f, i == BookPage ? Ink : Faint);
	}
	// the last button: the lessons once more
	const FBox2D Again(FVector2D(X, Y + H - 72.f * Px), FVector2D(X + Side, Y + H - 24.f * Px));
	Buttons.Add(Again);
	Txt(FLabSettings::L(TEXT("Start the lessons again"), TEXT("Uitleg opnieuw starten")), X + 34.f * Px, Again.Min.Y + 11.f * Px, LabStyle::Medium, 19.f, Again.IsInside(MouseAt) ? Amber : Faint);
	const FPage& G = P[BookPage];
	const float TX = X + Side + 48.f * Px, TW = W - Side - 96.f * Px;
	Txt(FLabSettings::L(G.En, G.Nl), TX, Y + 34.f * Px, LabStyle::Condensed, 40.f, Ink);
	float TY = Y + 110.f * Px;
	for (const TCHAR* Raw : bNl ? G.TextNl : G.TextEn)
	{
		FString T = Keys(Raw);
		if (T.RemoveFromStart(TEXT("# ")))
		{
			TY = Wrapped(T, TX, TY + 8.f * Px, TW, LabStyle::SemiBold, 21.f, Amber) + 4.f * Px;
		}
		else if (T.RemoveFromStart(TEXT("- ")))
		{
			DrawRect(Faint, TX + 2.f * Px, TY + 13.f * Px, 5.f * Px, 5.f * Px);
			TY = Wrapped(T, TX + 24.f * Px, TY, TW - 24.f * Px, LabStyle::Regular, 21.f, Ink) + 8.f * Px;
		}
		else
		{
			TY = Wrapped(T, TX, TY, TW, LabStyle::Regular, 21.f, Ink) + 14.f * Px;
		}
	}
	PromptRow({TEXT("Esc: ") + FLabSettings::L(TEXT("close"), TEXT("sluiten"))}, SW * 0.5f, Y + H + 18.f * Px, -1.f, FString());
}

void ALabHUD::DrawAlarm()
{
	const float SW = Canvas->ClipX, SH = Canvas->ClipY, W = 560.f * Px, H = 400.f * Px, X = (SW - W) * 0.5f, Y = (SH - H) * 0.5f;
	const APawn* Me = GetOwningPawn();
	const ALabHeistState* HS = ALabHeistState::Get(GetWorld());
	if (!Me || !HS)
	{
		OpenPanel(EPanel::None);
		return;
	}
	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.55f), 0, 0, SW, SH);
	DrawRect(Back, X, Y, W, H);
	Txt(FLabSettings::L(TEXT("Alarm clock"), TEXT("Wekker")), X + 34.f * Px, Y + 24.f * Px, LabStyle::Condensed, 42.f, Ink);
	auto Clock = [](float Hour) { const int32 M = FMath::RoundToInt(Hour * 60.f) % 1440; return FString::Printf(TEXT("%02d:%02d"), M / 60, M % 60); };
	Txt(FLabSettings::L(TEXT("Now "), TEXT("Nu ")) + Clock(HS->Hour), X + W - 34.f * Px - TextSize(FLabSettings::L(TEXT("Now "), TEXT("Nu ")) + Clock(HS->Hour), LabStyle::Medium, 21.f).X, Y + 38.f * Px, LabStyle::Medium, 21.f, Faint);
	const FString T = Clock(WakeAt);
	const FVector2D TS = TextSize(T, LabStyle::Condensed, 120.f);
	const float MY = Y + 90.f * Px;
	Txt(T, (SW - TS.X) * 0.5f, MY, LabStyle::Condensed, 120.f, Amber);
	const float Hours = FMath::Fmod(WakeAt - HS->Hour + 24.f, 24.f);
	const FString Len = FString::Printf(TEXT("%d %s %d %s"), int32(Hours), *FLabSettings::L(TEXT("h"), TEXT("uur")), int32(FMath::Frac(Hours) * 60.f), *FLabSettings::L(TEXT("min of sleep"), TEXT("min slaap")));
	Txt(Len, (SW - TextSize(Len, LabStyle::Medium, 20.f).X) * 0.5f, MY + 152.f * Px, LabStyle::Medium, 20.f, Faint);
	Buttons.Reset();
	auto Button = [&](const FString& Label, float BX, float BY, float BW, float BH, float Size, bool bMain)
	{
		const FBox2D B(FVector2D(BX, BY), FVector2D(BX + BW, BY + BH));
		Buttons.Add(B);
		const bool bOver = B.IsInside(MouseAt);
		DrawRect(bMain ? (bOver ? FLinearColor(1.f, 0.55f, 0.12f) : Amber) : FLinearColor(1.f, 1.f, 1.f, bOver ? 0.16f : 0.08f), BX, BY, BW, BH);
		const FVector2D LS = TextSize(Label, LabStyle::SemiBold, Size);
		Txt(Label, BX + (BW - LS.X) * 0.5f, BY + (BH - LS.Y) * 0.5f, LabStyle::SemiBold, Size, bMain ? FLinearColor(0.005f, 0.005f, 0.005f) : Ink);
	};
	Button(TEXT("-"), X + 34.f * Px, MY + 46.f * Px, 60.f * Px, 60.f * Px, 34.f, false);
	Button(TEXT("+"), X + W - 94.f * Px, MY + 46.f * Px, 60.f * Px, 60.f * Px, 34.f, false);
	Button(FLabSettings::L(TEXT("Sleep"), TEXT("Slapen")), X + 34.f * Px, Y + H - 88.f * Px, 240.f * Px, 54.f * Px, 22.f, true);
	Button(FLabSettings::L(TEXT("Stay awake"), TEXT("Wakker blijven")), X + W - 274.f * Px, Y + H - 88.f * Px, 240.f * Px, 54.f * Px, 22.f, false);
}

// the pictures: tools/life/make_car_sheet.py, 5 x 5 cells in the order of the car table
constexpr int32 CarCols = 7;

void ALabHUD::ToggleCars()
{
	const APawn* Me = GetOwningPawn();
	if (Panel == EPanel::Cars || !Me || !WorldReady(GetWorld()))
	{
		OpenPanel(EPanel::None);
		return;
	}
	if (Cast<ALabCar>(Me->GetAttachParentActor()))
	{
		ShowNotice(FLabSettings::L(TEXT("Get out first, then choose a car"), TEXT("Stap eerst uit en kies dan een auto")));
		return;
	}
	CarFacing = ALabCar::InFront(Me);
	bCarSwap = CarFacing.IsValid();
	OpenPanel(EPanel::Cars);
}

void ALabHUD::DrawCars()
{
	const TConstArrayView<FLabCarSpec> All = ALabCar::Models();
	const float SW = Canvas->ClipX, SH = Canvas->ClipY, CW = 236.f * Px, PH = 142.f * Px, CH = 176.f * Px, Gap = 10.f * Px, Pad = 34.f * Px;
	const float W = CarCols * CW + (CarCols - 1) * Gap + 2.f * Pad, H = 990.f * Px, X = (SW - W) * 0.5f, Y = (SH - H - 64.f * Px) * 0.5f;      // the row of keys goes under it
	bCarSwap &= CarFacing.IsValid();
	if (!CarTex)
	{
		CarTex = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Lab/Map/T_AutoLijst.T_AutoLijst"));
	}
	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.55f), 0, 0, SW, SH);
	DrawRect(Back, X, Y, W, H);
	Txt(FLabSettings::L(TEXT("Choose a car"), TEXT("Kies een auto")), X + Pad, Y + 20.f * Px, LabStyle::Condensed, 44.f, Ink);
	Buttons.Reset();
	const float CellY[2] = {Y + 128.f * Px, Y + 548.f * Px};      // under the two headings
	const int32 Works = Algo::CountIf(All, [](const FLabCarSpec& S) { return FCString::Strncmp(S.Name, TEXT("dw_"), 3) == 0; });
	Txt(TEXT("Drissi Works"), X + Pad, CellY[0] - 34.f * Px, LabStyle::SemiBold, 21.f, Amber);
	Txt(FLabSettings::L(TEXT("Other cars"), TEXT("Andere auto's")), X + Pad, CellY[1] - 34.f * Px, LabStyle::SemiBold, 21.f, Amber);
	for (int32 i = 0; i < All.Num(); ++i)
	{
		const bool bWorks = i >= All.Num() - Works;            // they stand last in the table
		const int32 k = bWorks ? i - (All.Num() - Works) : i;
		const float BX = X + Pad + (k % CarCols) * (CW + Gap), BY = CellY[bWorks ? 0 : 1] + (k / CarCols) * (CH + Gap);
		const FBox2D B(FVector2D(BX, BY), FVector2D(BX + CW, BY + CH));
		Buttons.Add(B);
		if (B.IsInside(MouseAt))
		{
			CarAt = i;
		}
		DrawRect(i == CarAt ? Amber : FLinearColor(1.f, 1.f, 1.f, 0.06f), BX, BY, CW, CH);
		if (CarTex)
		{
			DrawTexture(CarTex, BX + 2.f * Px, BY + 2.f * Px, CW - 4.f * Px, PH - 2.f * Px, (i % 5) * 0.2f, (i / 5) * 0.2f, 0.2f, 0.2f, FLinearColor::White, BLEND_Opaque);
		}
		FString Name = FLabSettings::L(All[i].En, All[i].Nl);
		Name.RemoveFromStart(TEXT("Drissi Works "));
		Txt(Name, BX + 10.f * Px, BY + PH + 5.f * Px, LabStyle::SemiBold, 19.f, i == CarAt ? FLinearColor(0.005f, 0.005f, 0.005f) : Ink);
	}
	// what the chosen one is
	const FLabCarSpec& S = All[CarAt];
	const FString Drive = S.Drive == 0 ? FLabSettings::L(TEXT("front-wheel drive"), TEXT("voorwielaandrijving"))
		: S.Drive == 1 ? FLabSettings::L(TEXT("rear-wheel drive"), TEXT("achterwielaandrijving")) : FLabSettings::L(TEXT("four-wheel drive"), TEXT("vierwielaandrijving"));
	Txt(FString::Printf(TEXT("%s:  %d km/%s,  %d %s,  %d kg,  %s"), *FLabSettings::L(S.En, S.Nl), int32(S.TopKmh), *FLabSettings::L(TEXT("h"), TEXT("u")), FMath::RoundToInt(S.PowerKw * 1.36f),
		*FLabSettings::L(TEXT("hp"), TEXT("pk")), int32(S.MassKg), *Drive), X + Pad, Y + H - 62.f * Px, LabStyle::Medium, 22.f, Ink);
	// the two last buttons: where it goes
	const FString Ahead = FLabSettings::L(TEXT("Put in front of me"), TEXT("Voor me neerzetten")), Swap = FLabSettings::L(TEXT("Swap the car in front of me"), TEXT("Auto voor me omwisselen"));
	float BX = X + W - Pad;
	for (const bool bSwap : {true, false})
	{
		const FString& T = bSwap ? Swap : Ahead;
		const FVector2D TS = TextSize(T, LabStyle::SemiBold, 20.f);
		const float BW = TS.X + 40.f * Px, BH = 46.f * Px, BY = Y + 24.f * Px;
		BX -= BW;
		const FBox2D B(FVector2D(BX, BY), FVector2D(BX + BW, BY + BH));
		Buttons.Add(B);
		const bool bOn = bSwap == bCarSwap, bCan = !bSwap || CarFacing.IsValid();
		DrawRect(bOn ? Amber : FLinearColor(1.f, 1.f, 1.f, bCan && B.IsInside(MouseAt) ? 0.16f : 0.06f), BX, BY, BW, BH);
		Txt(T, BX + 20.f * Px, BY + (BH - TS.Y) * 0.5f, LabStyle::SemiBold, 20.f, bOn ? FLinearColor(0.005f, 0.005f, 0.005f) : bCan ? Ink : FLinearColor(1.f, 1.f, 1.f, 0.22f));
		BX -= Gap;
	}
	PromptRow({FLabSettings::L(TEXT("Enter: take this one"), TEXT("Enter: deze nemen")), FLabSettings::L(TEXT("Tab: ahead or swap"), TEXT("Tab: neerzetten of omwisselen")),
		TEXT("Esc: ") + FLabSettings::L(TEXT("close"), TEXT("sluiten"))}, SW * 0.5f, Y + H + 8.f * Px, -1.f, FString());
}

void ALabHUD::PickCar(int32 i)
{
	const APawn* Me = GetOwningPawn();
	ULabPlayerComponent* L = Me ? Me->FindComponentByClass<ULabPlayerComponent>() : nullptr;
	if (L && ALabCar::Models().IsValidIndex(i))
	{
		L->ServerCar(ALabCar::Models()[i].Name, bCarSwap ? CarFacing.Get() : nullptr);
	}
	OpenPanel(EPanel::None);
}

int32 ALabHUD::WornInShop() const { return LookGroup != 2 && ALabShop::Outfits()[Look[2]].Key == FString(TEXT("Missie")) ? 0 : Look[2]; }

void ALabHUD::PickLook(int32 Group, int32 i)
{
	const APawn* Me = GetOwningPawn();
	if (ULabPlayerComponent* L = Me ? Me->FindComponentByClass<ULabPlayerComponent>() : nullptr)
	{
		LookGroup = Group;
		Look[Group] = i;
		L->TryLook(Look[0], Look[1], WornInShop());
	}
}

void ALabHUD::BuyLook()
{
	const APawn* Me = GetOwningPawn();
	if (ULabPlayerComponent* L = Me ? Me->FindComponentByClass<ULabPlayerComponent>() : nullptr)
	{
		L->ServerBuyLook((uint8)Look[0], (uint8)Look[1], (uint8)Look[2]);
	}
}

void ALabHUD::DrawLook()
{
	const APawn* Me = GetOwningPawn();
	ULabPlayerComponent* L = Me ? Me->FindComponentByClass<ULabPlayerComponent>() : nullptr;
	if (!L)
	{
		OpenPanel(EPanel::None);
		return;
	}
	const bool bClothes = LookGroup == 2;
	L->PlaceMirror(!bClothes, LookTurn);
	const float SH = Canvas->ClipY, W = 520.f * Px, RowH = 42.f * Px, Pad = 34.f * Px, X = 60.f * Px;
	const int32 Rows = bClothes ? ALabShop::Outfits().Num() : ALabShop::Cuts().Num() + ALabShop::Colours().Num();
	const float H = Rows * RowH + (bClothes ? 250.f : 294.f) * Px, Y = (SH - H - 64.f * Px) * 0.5f;
	const int32 Paid[3] = {L->Haircut, L->HairColour, L->Outfit};
	auto Euro = [](int32 N) { return TEXT("\u20ac ") + FString::FromInt(N); };
	auto Right = [&](const FString& T, float At, int32 Weight, float Size, const FLinearColor& C) { Txt(T, X + W - Pad - TextSize(T, Weight, Size).X, At, Weight, Size, C); };
	DrawRect(Back, X, Y, W, H);
	Txt(bClothes ? FLabSettings::L(TEXT("Clothes shop"), TEXT("Kledingwinkel")) : FLabSettings::L(TEXT("Barber"), TEXT("Kapper")), X + Pad, Y + 20.f * Px, LabStyle::Condensed, 44.f, Ink);
	Right(FLabSettings::L(TEXT("You have "), TEXT("Je hebt ")) + Euro(L->GetSaldo()), Y + 40.f * Px, LabStyle::Medium, 20.f, Faint);
	Buttons.Reset();
	float RY = Y + 88.f * Px;
	auto Group = [&](int32 g, TConstArrayView<FLabLook> All, const FString& Head)
	{
		Txt(Head, X + Pad, RY + 8.f * Px, LabStyle::SemiBold, 21.f, Amber);
		if (!bClothes)
		{
			Right(Euro(All[0].Price), RY + 8.f * Px, LabStyle::SemiBold, 21.f, Amber);      // one price, whatever he chooses
		}
		RY += 44.f * Px;
		for (int32 i = 0; i < All.Num(); ++i, RY += RowH)
		{
			const FBox2D B(FVector2D(X, RY), FVector2D(X + W, RY + RowH));
			Buttons.Add(B);
			if (i == Look[g] || B.IsInside(MouseAt))
			{
				DrawRect(Lit, X, RY, W, RowH);
			}
			if (i == Look[g])
			{
				DrawRect(Amber, X, RY, 3.f * Px, RowH);
			}
			Txt(FLabSettings::L(All[i].En, All[i].Nl), X + Pad, RY + 8.f * Px, LabStyle::Medium, 20.f, i == Look[g] ? Ink : Faint);
			Right(i == Paid[g] ? FLabSettings::L(TEXT("yours now"), TEXT("heb je nu")) : bClothes ? Euro(All[i].Price) : FString(), RY + 8.f * Px, LabStyle::Medium, 20.f, i == Look[g] ? Ink : Faint);
		}
	};
	if (bClothes)
	{
		Group(2, ALabShop::Outfits(), FLabSettings::L(TEXT("Outfit"), TEXT("Kleding")));
	}
	else
	{
		Group(0, ALabShop::Cuts(), FLabSettings::L(TEXT("Cutting"), TEXT("Knippen")));
		Group(1, ALabShop::Colours(), FLabSettings::L(TEXT("Dyeing"), TEXT("Verven")));
	}
	// the last button: pay
	const int32 Sum = ALabShop::LookPrice(L, Look[0], Look[1], Look[2]);
	const bool bCan = Sum > 0 && Sum <= L->GetSaldo();
	const FBox2D B(FVector2D(X + Pad, Y + H - 82.f * Px), FVector2D(X + W - Pad, Y + H - 28.f * Px));
	Buttons.Add(B);
	DrawRect(bCan ? (B.IsInside(MouseAt) ? FLinearColor(1.f, 0.55f, 0.12f) : Amber) : FLinearColor(1.f, 1.f, 1.f, 0.08f), B.Min.X, B.Min.Y, B.GetSize().X, B.GetSize().Y);
	const bool bCut = Look[0] != Paid[0], bDye = Look[1] != Paid[1];
	const FString Do = bClothes ? FLabSettings::L(TEXT("Buy"), TEXT("Kopen")) : bCut && bDye ? FLabSettings::L(TEXT("Cut and dye"), TEXT("Knippen en verven"))
		: bCut ? FLabSettings::L(TEXT("Cut"), TEXT("Knippen")) : FLabSettings::L(TEXT("Dye"), TEXT("Verven"));
	const FString T = Sum == 0 ? FLabSettings::L(TEXT("This is how you look now"), TEXT("Zo zie je er nu uit"))
		: Sum > L->GetSaldo() ? FLabSettings::L(TEXT("Not enough money"), TEXT("Te weinig geld")) + TEXT(" (") + Euro(Sum) + TEXT(")") : Do + TEXT("  ") + Euro(Sum);
	const FVector2D TS = TextSize(T, LabStyle::SemiBold, 22.f);
	Txt(T, (B.Min.X + B.Max.X - TS.X) * 0.5f, (B.Min.Y + B.Max.Y - TS.Y) * 0.5f, LabStyle::SemiBold, 22.f, bCan ? FLinearColor(0.005f, 0.005f, 0.005f) : Faint);
	PromptRow({FLabSettings::L(TEXT("Wheel: turn round"), TEXT("Muiswiel: ronddraaien")), TEXT("Enter: ") + FLabSettings::L(TEXT("buy"), TEXT("kopen")),
		TEXT("Esc: ") + FLabSettings::L(TEXT("close"), TEXT("sluiten"))}, X + W * 0.5f, Y + H + 8.f * Px, -1.f, FString());
}

void ALabHUD::Sleep()
{
	const APawn* Me = GetOwningPawn();
	if (ULabPlayerComponent* L = Me ? Me->FindComponentByClass<ULabPlayerComponent>() : nullptr)
	{
		L->ServerSleep(WakeAt);
	}
	OpenPanel(EPanel::None);
}

void ALabHUD::PanelButton(int32 i)
{
	if (Panel == EPanel::Look)
	{
		const int32 N = LookGroup == 2 ? 0 : ALabShop::Cuts().Num(), M = LookGroup == 2 ? ALabShop::Outfits().Num() : N + ALabShop::Colours().Num();
		i == M ? BuyLook() : LookGroup == 2 ? PickLook(2, i) : i < N ? PickLook(0, i) : PickLook(1, i - N);
		return;
	}
	if (Panel == EPanel::Cars)
	{
		const int32 N = ALabCar::Models().Num();
		if (i < N)
		{
			PickCar(i);
		}
		else
		{
			bCarSwap = i == N && CarFacing.IsValid();      // the right-hand button (swap) comes first
		}
		return;
	}
	if (Panel == EPanel::Alarm)
	{
		switch (i)
		{
		case 0: MapWheel(-1.f); break;
		case 1: MapWheel(1.f); break;
		case 2: Sleep(); break;
		default: OpenPanel(EPanel::None);
		}
	}
	else if (Panel == EPanel::Book)
	{
		if (i < Book().Num())
		{
			BookPage = i;
			return;
		}
		TutStep = 0;
		TutWalked = 0.f;
		bTutMap = bTutBook = false;
		SaveTutorial(0);
		OpenPanel(EPanel::None);
	}
}

void ALabHUD::PanelKey(const FKey& Key)
{
	const bool bUse = Key == FLabSettings::Key(TEXT("k_use"));
	if (Panel == EPanel::Map)
	{
		if (Key == EKeys::Escape)
		{
			OpenPanel(EPanel::None);        // Rafi 26-12: Esc closes only the map, once more opens the menu
		}
		else if (Key == FLabSettings::Key(TEXT("k_map")))
		{
			OpenPanel(EPanel::None);
		}
	}
	else if (Key == EKeys::Escape || (bUse && Panel == EPanel::Book) || (Panel == EPanel::Cars && Key == FLabSettings::Key(TEXT("k_cars"))))
	{
		OpenPanel(EPanel::None);
	}
	else if (Panel == EPanel::Look)
	{
		const int32 N = (LookGroup == 2 ? ALabShop::Outfits() : LookGroup == 1 ? ALabShop::Colours() : ALabShop::Cuts()).Num();
		const int32 Step = Key == EKeys::Down || Key == EKeys::S ? 1 : Key == EKeys::Up || Key == EKeys::W ? N - 1 : 0;
		if (Step != 0)
		{
			PickLook(LookGroup, (Look[LookGroup] + Step) % N);
		}
		else if (Key == EKeys::Tab && LookGroup != 2)
		{
			LookGroup = 1 - LookGroup;
		}
		else if (Key == EKeys::Left || Key == EKeys::A || Key == EKeys::Right || Key == EKeys::D)
		{
			LookTurn += Key == EKeys::Left || Key == EKeys::A ? -15.f : 15.f;
		}
		else if (Key == EKeys::Enter)
		{
			BuyLook();
		}
	}
	else if (Panel == EPanel::Cars)
	{
		const int32 Step = Key == EKeys::Right || Key == EKeys::D ? 1 : Key == EKeys::Left || Key == EKeys::A ? -1
			: Key == EKeys::Down || Key == EKeys::S ? CarCols : Key == EKeys::Up || Key == EKeys::W ? -CarCols : 0;
		const int32 N = ALabCar::Models().Num();
		if (Step != 0)
		{
			CarAt = ((CarAt + Step) % N + N) % N;
			MouseAt = FVector2D(-1.);          // or the picture under the mouse takes over again
		}
		else if (Key == EKeys::Tab)
		{
			bCarSwap = !bCarSwap && CarFacing.IsValid();
		}
		else if (Key == EKeys::Enter || bUse)
		{
			PickCar(CarAt);
		}
	}
	else if (Panel == EPanel::Book)
	{
		const int32 N = Book().Num();
		BookPage = Key == EKeys::Down || Key == EKeys::S ? FMath::Min(BookPage + 1, N - 1) : Key == EKeys::Up || Key == EKeys::W ? FMath::Max(BookPage - 1, 0) : BookPage;
	}
	else if (Key == EKeys::Enter || bUse)
	{
		Sleep();
	}
	else if (Key == EKeys::Up || Key == EKeys::Right || Key == EKeys::W || Key == EKeys::D)
	{
		MapWheel(1.f);
	}
	else if (Key == EKeys::Down || Key == EKeys::Left || Key == EKeys::S || Key == EKeys::A)
	{
		MapWheel(-1.f);
	}
}

void ALabHUD::DrawTutorial(const ULabPlayerComponent* L, bool bBoard)
{
	APlayerController* PC = GetOwningPlayerController();
	const APawn* Me = GetOwningPawn();
	if (TutStep < 0)
	{
		// test runs start without it (-LabTutorial: with it, from the beginning)
		const bool bTest = FParse::Param(FCommandLine::Get(), TEXT("LabNoMenu"));
		TutStep = 0;
		GConfig->GetInt(TEXT("LabUitleg"), TEXT("Stap"), TutStep, GGameUserSettingsIni);
		TutStep = FParse::Param(FCommandLine::Get(), TEXT("LabTutorial")) ? 0 : bTest ? TutDone : TutStep;
	}
	if (TutStep >= TutDone || !L || !Me || !PC)
	{
		return;
	}
	const double Now = GetWorld()->GetRealTimeSeconds();
	const FVector At = Me->GetActorLocation();
	const float Step = FVector::Dist2D(At, TutLast);
	TutWalked += Step < 100.f ? Step : 0.f;
	TutLast = At;
	const bool bAlarm = ALabHeistState::Get(GetWorld()) && ALabHeistState::Get(GetWorld())->IsAlarm();
	bool bDid = false;
	switch (TutStep)
	{
	case 0: bDid = TutWalked > 400.f; break;
	case 1: bDid = bTutMap && !bMapOpen; bTutMap |= bMapOpen; break;
	case 2: bDid = bBoard; break;
	case 3: bDid = Now >= NextTutLook && L->WareInView() != INDEX_NONE; NextTutLook = Now >= NextTutLook ? Now + 0.25 : NextTutLook; break;
	case 4: bDid = bTutBook; break;
	default: bDid = Now - TutSince > 20.0;
	}
	if (bDid || PC->WasInputKeyJustPressed(EKeys::H))
	{
		TutStep = bDid && TutStep + 1 < UE_ARRAY_COUNT(Lessons) ? TutStep + 1 : TutDone;
		TutSince = Now;
		SaveTutorial(TutStep);
		return;
	}
	if (bBoard || bMapOpen || bAlarm)
	{
		return;       // its own screen, or something more urgent
	}
	// where the goal stands later: under the small map
	const float X = 18.f * Px, Y = 350.f * Px, W = 400.f * Px;
	const FString T = Keys(FLabSettings::L(Lessons[TutStep].En, Lessons[TutStep].Nl));
	const float H = Wrapped(T, 0.f, 0.f, W - 36.f * Px, LabStyle::Medium, 20.f, Ink, false) + 78.f * Px;
	DrawRect(FLinearColor(0.004f, 0.005f, 0.004f, 0.8f), X, Y, W, H);
	DrawRect(Amber, X, Y, 3.f * Px, H);
	Txt(FString::Printf(TEXT("%s %d / %d"), *FLabSettings::L(TEXT("LESSON"), TEXT("UITLEG")), TutStep + 1, UE_ARRAY_COUNT(Lessons)), X + 18.f * Px, Y + 10.f * Px, LabStyle::Medium, 14.f, Amber);
	Wrapped(T, X + 18.f * Px, Y + 32.f * Px, W - 36.f * Px, LabStyle::Medium, 20.f, Ink);
	Txt(FLabSettings::L(TEXT("H: skip the lessons"), TEXT("H: uitleg overslaan")), X + 18.f * Px, Y + H - 32.f * Px, LabStyle::Regular, 15.f, Faint);
}

// the same without the K key: lab.cars opens the list, lab.cars <model> [swap] does it at once (names: lab.car without a name)
static FAutoConsoleCommandWithWorldAndArgs GLabCars(
	TEXT("lab.cars"), TEXT("The list of cars; lab.cars <model>: that car ahead of you; lab.cars <model> swap: in the place of the car you face"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		const APawn* P = PC ? PC->GetPawn() : nullptr;
		ULabPlayerComponent* L = P ? P->FindComponentByClass<ULabPlayerComponent>() : nullptr;
		if (L && Args.Num() == 0)
		{
			L->ToggleCars();
		}
		else if (AActor* Old = L && Args.Num() > 1 ? ALabCar::InFront(P) : nullptr; L && (Old || Args.Num() == 1))
		{
			L->ServerCar(*Args[0], Old);
		}
	}));

// tests and photos: lab.look <cut> <colour> <outfit> shows him so, with the camera in front of him (nothing is paid); lab.look buy <cut> <colour> <outfit>
// pays at the counter; lab.look alone: back to how he is
static FAutoConsoleCommandWithWorldAndArgs GLabLook(
	TEXT("lab.look"), TEXT("lab.look [buy] <cut> <colour> <outfit>: indices of ALabShop::Cuts, Colours, Outfits"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		ULabPlayerComponent* L = PC && PC->GetPawn() ? PC->GetPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr;
		const bool bBuy = Args.Num() == 4 && Args[0] == TEXT("buy");
		if (!L)
		{
			return;
		}
		if (Args.Num() < 3)
		{
			L->TryLook(L->Haircut, L->HairColour, L->Outfit);
			L->Mirror(false);
			return;
		}
		const int32 At = bBuy ? 1 : 0, Cut = FCString::Atoi(*Args[At]), Colour = FCString::Atoi(*Args[At + 1]), Outfit = FCString::Atoi(*Args[At + 2]);
		if (bBuy)
		{
			L->ServerBuyLook((uint8)Cut, (uint8)Colour, (uint8)Outfit);
			return;
		}
		L->TryLook(Cut, Colour, Outfit);
		L->Mirror(true);
		L->PlaceMirror(Outfit == L->Outfit, 0.f);
	}));
