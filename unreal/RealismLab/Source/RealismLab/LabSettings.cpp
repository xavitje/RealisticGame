#include "LabSettings.h"

#include "AudioDevice.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "DLSSLibrary.h"
#include "Engine/Engine.h"
#include "Engine/UserInterfaceSettings.h"
#include "Fonts/CompositeFont.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/App.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "Scalability.h"

FSimpleMulticastDelegate FLabSettings::OnChanged;

const FString FLabSettings::TabNames[6][2] = {
	{TEXT("General"), TEXT("Algemeen")}, {TEXT("Controls"), TEXT("Besturing")}, {TEXT("Display"), TEXT("Beeld")},
	{TEXT("Graphics"), TEXT("Graphics")}, {TEXT("Audio"), TEXT("Geluid")}, {TEXT("Accessibility"), TEXT("Toegankelijkheid")}};

namespace
{
	const TCHAR* Section = TEXT("LabSettings");
	TMap<FName, float> Values;
	TMap<FName, FKey> Keys;
	bool bLoaded = false;
	TArray<FIntPoint> Resolutions;
	const float Caps[] = {30.f, 60.f, 120.f, 144.f, 165.f, 240.f, 0.f};
	const float UpscalePct[] = {33.3f, 50.f, 58.f, 66.7f, 100.f};
	// the settings that are a scalability group, in the order of UGameUserSettings' setters below
	const FName QualityIds[] = {TEXT("gi"), TEXT("refl"), TEXT("shadows"), TEXT("viewd"), TEXT("tex"), TEXT("foliage"), TEXT("effects"), TEXT("post"), TEXT("shading"), TEXT("aa")};

	enum ETab { General, Controls, Display, Graphics, Audio, Access };

	TArray<FLabSetting> Build()
	{
		TArray<FLabSetting> A;
		const TCHAR* Cat[2] = {};
		int32 Tab = 0;
		auto Head = [&](int32 T, const TCHAR* En, const TCHAR* Nl) { Tab = T; Cat[0] = En; Cat[1] = Nl; };
		auto Base = [&](const TCHAR* Id, const TCHAR* En, const TCHAR* Nl, const TCHAR* DEn, const TCHAR* DNl) -> FLabSetting&
		{
			FLabSetting& S = A.AddDefaulted_GetRef();
			S.Id = Id; S.Tab = Tab;
			S.Cat[0] = Cat[0]; S.Cat[1] = Cat[1]; S.Name[0] = En; S.Name[1] = Nl; S.Desc[0] = DEn; S.Desc[1] = DNl;
			return S;
		};
		auto Opt = [&](const TCHAR* Id, const TCHAR* En, const TCHAR* Nl, std::initializer_list<const TCHAR*> O, float Def, const TCHAR* DEn, const TCHAR* DNl) -> FLabSetting&
		{
			FLabSetting& S = Base(Id, En, Nl, DEn, DNl);
			for (const TCHAR* X : O) S.Opts.Add(X);
			S.Def = Def;
			return S;
		};
		auto Sld = [&](const TCHAR* Id, const TCHAR* En, const TCHAR* Nl, float Min, float Max, float Step, const TCHAR* Unit, float Def, const TCHAR* DEn, const TCHAR* DNl) -> FLabSetting&
		{
			FLabSetting& S = Base(Id, En, Nl, DEn, DNl);
			S.Min = Min; S.Max = Max; S.Step = Step; S.Unit = Unit; S.Def = Def;
			return S;
		};
		const TCHAR* KeyDEn = TEXT("Click, then press the new key or mouse button. Esc cancels.");
		const TCHAR* KeyDNl = TEXT("Klik, druk dan de nieuwe toets of muisknop in. Esc annuleert.");
		auto Key = [&](const TCHAR* Id, const TCHAR* En, const TCHAR* Nl, const FKey& K) -> FLabSetting&
		{
			FLabSetting& S = Base(Id, En, Nl, KeyDEn, KeyDNl);
			S.bKey = true; S.DefKey = K;
			return S;
		};
		auto Fixed = [&](const TCHAR* Id, const TCHAR* En, const TCHAR* Nl, const TCHAR* KEn, const TCHAR* KNl) -> FLabSetting&
		{
			FLabSetting& S = Base(Id, En, Nl, TEXT("Part of the movement system; this key cannot be changed yet."), TEXT("Hoort bij het bewegingssysteem; deze toets kan nog niet veranderd worden."));
			S.bKey = true; S.Fixed[0] = KEn; S.Fixed[1] = KNl;
			return S;
		};
		#define OO {TEXT("Off"), TEXT("Uit"), TEXT("On"), TEXT("Aan")}
		#define HT {TEXT("Hold"), TEXT("Vasthouden"), TEXT("Toggle"), TEXT("Aan/uit")}
		#define QL {TEXT("Low"), TEXT("Laag"), TEXT("Medium"), TEXT("Middel"), TEXT("High"), TEXT("Hoog"), TEXT("Epic"), TEXT("Episch"), TEXT("Cinematic"), TEXT("Cinematisch")}
		auto Q = [&](const TCHAR* Id, const TCHAR* En, const TCHAR* Nl, int32 Impact, const TCHAR* DEn, const TCHAR* DNl)
		{
			FLabSetting& S = Opt(Id, En, Nl, QL, 3.f, DEn, DNl);
			S.bQuality = true; S.Impact = Impact;
		};

		Head(General, TEXT("Language"), TEXT("Taal"));
		Opt(TEXT("lang"), TEXT("Language"), TEXT("Taal"), {TEXT("English"), TEXT("English"), TEXT("Nederlands"), TEXT("Nederlands")}, 0, TEXT("Language of all menus, prompts and the HUD."), TEXT("Taal van alle menu's, meldingen en de HUD."));
		Head(General, TEXT("Camera"), TEXT("Camera"));
		Opt(TEXT("view"), TEXT("Start view"), TEXT("Startweergave"), {TEXT("First person"), TEXT("Eerste persoon"), TEXT("Third person"), TEXT("Derde persoon")}, 1, TEXT("The view you start in. V switches during play."), TEXT("De weergave waarmee je begint. Met V wissel je tijdens het spelen."));
		Sld(TEXT("fov"), TEXT("Field of view"), TEXT("Gezichtsveld"), 70, 110, 5, TEXT("°"), 85, TEXT("How wide you see in first person and over the shoulder. Wider shows more of the street, but makes things look further away."), TEXT("Hoe breed je kijkt in eerste persoon en over de schouder. Breder laat meer van de straat zien, maar alles lijkt verder weg."));
		Sld(TEXT("bob"), TEXT("Head bob"), TEXT("Hoofdbeweging"), 0, 100, 10, TEXT("%"), 100, TEXT("How much the camera moves with your steps."), TEXT("Hoeveel de camera meebeweegt met je stappen.")).bLater = true;
		Sld(TEXT("shake"), TEXT("Camera shake"), TEXT("Camerabeving"), 0, 100, 10, TEXT("%"), 100, TEXT("Shake from recoil, explosions and hits. Lower it if you get motion sick."), TEXT("Beving door terugslag, explosies en treffers. Zet lager als je er misselijk van wordt.")).bLater = true;
		Opt(TEXT("bodycam"), TEXT("Bodycam lens"), TEXT("Bodycam-lens"), {TEXT("Off"), TEXT("Uit"), TEXT("Subtle"), TEXT("Subtiel"), TEXT("Full"), TEXT("Volledig")}, 1, TEXT("Fisheye edge, vignette and timestamp of a real body camera."), TEXT("Fisheye-rand, vignet en tijdstempel van een echte bodycam.")).bLater = true;
		Head(General, TEXT("HUD"), TEXT("HUD"));
		Opt(TEXT("hud"), TEXT("HUD"), TEXT("HUD"), {TEXT("Full"), TEXT("Volledig"), TEXT("Minimal"), TEXT("Minimaal"), TEXT("Off"), TEXT("Uit")}, 0, TEXT("Minimal hides the minimap and keycard level. Off also hides the ammo. What E does always stays."), TEXT("Minimaal verbergt de minimap en het pasjesniveau. Uit verbergt ook de munitie. Wat E doet blijft altijd staan."));
		Opt(TEXT("minimap"), TEXT("Minimap"), TEXT("Minimap"), OO, 1, TEXT("The map in the top left. M always opens the full map."), TEXT("De kaart linksboven. M opent altijd de grote kaart."));
		Opt(TEXT("cross"), TEXT("Crosshair"), TEXT("Richtkruis"), {TEXT("Dot"), TEXT("Punt"), TEXT("Off"), TEXT("Uit")}, 0, TEXT("The dot in the centre that shows what you look at."), TEXT("Het puntje in het midden dat laat zien waar je naar kijkt."));
		Opt(TEXT("names"), TEXT("Player names"), TEXT("Spelersnamen"), {TEXT("Always"), TEXT("Altijd"), TEXT("When looking"), TEXT("Als je kijkt"), TEXT("Off"), TEXT("Uit")}, 0, TEXT("Names above your teammates."), TEXT("Namen boven je teamgenoten.")).bLater = true;
		Head(General, TEXT("Online"), TEXT("Online"));
		Opt(TEXT("ping"), TEXT("Show ping"), TEXT("Ping tonen"), OO, 0, TEXT("Shows your connection delay to the host in the top right, when playing online."), TEXT("Toont rechtsboven de vertraging naar de host, als je online speelt."));

		Head(Controls, TEXT("Mouse"), TEXT("Muis"));
		Sld(TEXT("sens"), TEXT("Mouse sensitivity"), TEXT("Muisgevoeligheid"), 0.2f, 4.f, 0.1f, TEXT("×"), 1, TEXT("How fast you look around."), TEXT("Hoe snel je rondkijkt."));
		Sld(TEXT("adssens"), TEXT("Aim sensitivity"), TEXT("Richtgevoeligheid"), 20, 150, 10, TEXT("%"), 100, TEXT("Sensitivity while aiming, compared to normal."), TEXT("Gevoeligheid tijdens het richten, vergeleken met normaal."));
		Opt(TEXT("inverty"), TEXT("Invert Y-axis"), TEXT("Y-as omkeren"), OO, 0, TEXT("Mouse up looks down."), TEXT("Muis omhoog kijkt omlaag."));
		Head(Controls, TEXT("Actions"), TEXT("Acties"));
		Opt(TEXT("aimmode"), TEXT("Aim"), TEXT("Richten"), HT, 0, TEXT("Hold the right mouse button, or click once to aim and again to stop."), TEXT("Rechtermuis vasthouden, of een keer klikken om te richten en nog eens om te stoppen."));
		Opt(TEXT("crouchmode"), TEXT("Crouch"), TEXT("Bukken"), HT, 1, TEXT("Hold or toggle crouching."), TEXT("Bukken vasthouden of aan/uit.")).bLater = true;
		Opt(TEXT("sprintmode"), TEXT("Sprint"), TEXT("Sprinten"), HT, 0, TEXT("Hold or toggle sprinting."), TEXT("Sprinten vasthouden of aan/uit.")).bLater = true;
		Head(Controls, TEXT("Key bindings"), TEXT("Toetsen"));
		Fixed(TEXT("k_move"), TEXT("Move"), TEXT("Lopen"), TEXT("W A S D"), TEXT("W A S D"));
		Fixed(TEXT("k_aim"), TEXT("Aim"), TEXT("Richten"), TEXT("Right mouse"), TEXT("Rechtermuis"));
		Key(TEXT("k_fire"), TEXT("Fire"), TEXT("Schieten"), EKeys::LeftMouseButton);
		Key(TEXT("k_reload"), TEXT("Reload"), TEXT("Herladen"), EKeys::R);
		Key(TEXT("k_cover"), TEXT("Take cover"), TEXT("Dekking"), EKeys::Q);
		Key(TEXT("k_use"), TEXT("Interact / help up"), TEXT("Oppakken / helpen"), EKeys::E);
		Key(TEXT("k_view"), TEXT("Switch view"), TEXT("Wissel weergave"), EKeys::V);
		Key(TEXT("k_gear1"), TEXT("Rifle"), TEXT("Geweer"), EKeys::One);
		Key(TEXT("k_gear2"), TEXT("Pistol"), TEXT("Pistool"), EKeys::Two);
		Key(TEXT("k_gear3"), TEXT("Torch"), TEXT("Lamp"), EKeys::Three);
		Key(TEXT("k_hol"), TEXT("Holster"), TEXT("Wegstoppen"), EKeys::X);
		Key(TEXT("k_map"), TEXT("Map"), TEXT("Kaart"), EKeys::M);
		Key(TEXT("k_dodge"), TEXT("Dodge"), TEXT("Ontwijken"), EKeys::LeftAlt);
		Key(TEXT("k_whistle"), TEXT("Whistle"), TEXT("Fluiten"), EKeys::G);
		Key(TEXT("k_carry"), TEXT("Carry a body"), TEXT("Lichaam optillen"), EKeys::F);
		Key(TEXT("k_lamp"), TEXT("Torch on/off"), TEXT("Lamp aan/uit"), EKeys::T);
		Key(TEXT("k_mask"), TEXT("Balaclava on/off"), TEXT("Bivakmuts op/af"), EKeys::N);
		Key(TEXT("k_eat"), TEXT("Eat"), TEXT("Eten"), EKeys::B);
		Key(TEXT("k_cars"), TEXT("List of cars"), TEXT("Autolijst"), EKeys::K);

		Head(Display, TEXT("Screen"), TEXT("Scherm"));
		Opt(TEXT("win"), TEXT("Window mode"), TEXT("Venstermodus"), {TEXT("Fullscreen"), TEXT("Volledig scherm"), TEXT("Borderless window"), TEXT("Randloos venster"), TEXT("Window"), TEXT("Venster")}, 0, TEXT("Borderless makes alt-tabbing faster; fullscreen is usually a few fps quicker."), TEXT("Randloos maakt alt-tab sneller; volledig scherm is meestal een paar fps sneller."));
		Opt(TEXT("res"), TEXT("Resolution"), TEXT("Resolutie"), {}, 0, TEXT("The size of the picture. For more fps, lower the upscaling quality under Graphics instead."), TEXT("De grootte van het beeld. Voor meer fps kun je beter de kwaliteit van het opschalen onder Graphics verlagen."));
		Head(Display, TEXT("Frame rate"), TEXT("Beeldsnelheid"));
		Opt(TEXT("vsync"), TEXT("VSync"), TEXT("VSync"), OO, 0, TEXT("Stops screen tearing, adds a little input delay."), TEXT("Voorkomt scheuren in beeld, geeft iets meer vertraging."));
		Opt(TEXT("cap"), TEXT("Frame rate limit"), TEXT("Fps-limiet"), {TEXT("30"), TEXT("30"), TEXT("60"), TEXT("60"), TEXT("120"), TEXT("120"), TEXT("144"), TEXT("144"), TEXT("165"), TEXT("165"), TEXT("240"), TEXT("240"), TEXT("Unlimited"), TEXT("Onbeperkt")}, 6, TEXT("Caps the fps. Keeps the PC cooler and quieter."), TEXT("Begrenst de fps. Houdt de pc koeler en stiller."));
		Opt(TEXT("fpsshow"), TEXT("Show fps"), TEXT("Fps tonen"), OO, 0, TEXT("A small fps counter in the top right."), TEXT("Een kleine fps-teller rechtsboven."));
		Head(Display, TEXT("Picture"), TEXT("Beeld"));
		Sld(TEXT("bright"), TEXT("Brightness"), TEXT("Helderheid"), 0, 100, 5, TEXT(""), 50, TEXT("Raise until you can just see into dark alleys at night."), TEXT("Zet hoger tot je 's nachts net in donkere steegjes kunt kijken."));
		Opt(TEXT("hdr"), TEXT("HDR"), TEXT("HDR"), OO, 0, TEXT("Only on an HDR screen with HDR on in Windows."), TEXT("Alleen op een HDR-scherm met HDR aan in Windows."));

		Head(Graphics, TEXT("Upscaling"), TEXT("Opschalen"));
		Opt(TEXT("upscaler"), TEXT("Upscaler"), TEXT("Opschaler"), {TEXT("Off"), TEXT("Uit"), TEXT("TSR (Unreal)"), TEXT("TSR (Unreal)"), TEXT("DLSS (NVIDIA)"), TEXT("DLSS (NVIDIA)")}, 1, TEXT("Renders at a lower resolution and sharpens back up. The biggest fps boost there is. DLSS needs an NVIDIA RTX card; without one TSR is used."), TEXT("Rendert op een lagere resolutie en maakt het weer scherp. De grootste fps-winst die er is. DLSS vraagt een NVIDIA RTX-kaart; zonder wordt TSR gebruikt.")).Impact = 0;
		Opt(TEXT("upq"), TEXT("Upscaling quality"), TEXT("Kwaliteit opschalen"), {TEXT("Ultra performance"), TEXT("Ultra prestaties"), TEXT("Performance"), TEXT("Prestaties"), TEXT("Balanced"), TEXT("Gebalanceerd"), TEXT("Quality"), TEXT("Kwaliteit"), TEXT("Native"), TEXT("Native")}, 4, TEXT("Lower renders fewer pixels: more fps, slightly softer image."), TEXT("Lager rendert minder pixels: meer fps, iets zachter beeld.")).Impact = 3;
		Opt(TEXT("fg"), TEXT("Frame generation"), TEXT("Framegeneratie"), OO, 0, TEXT("Generates extra frames on RTX 40 and newer. Smoother, a bit more delay."), TEXT("Maakt extra beelden op RTX 40 en nieuwer. Vloeiender, iets meer vertraging.")).bLater = true;
		Sld(TEXT("sharp"), TEXT("Sharpness"), TEXT("Scherpte"), 0, 100, 10, TEXT("%"), 0, TEXT("Extra sharpening of the final picture."), TEXT("Extra verscherping van het uiteindelijke beeld.")).Impact = 1;
		Head(Graphics, TEXT("Lighting"), TEXT("Licht"));
		Q(TEXT("gi"), TEXT("Global illumination"), TEXT("Indirect licht"), 3, TEXT("Light that bounces off walls and the street (Lumen). The biggest cost of all."), TEXT("Licht dat van muren en straat terugkaatst (Lumen). Kost het meeste van allemaal."));
		Q(TEXT("refl"), TEXT("Reflections"), TEXT("Reflecties"), 3, TEXT("Reflections in the canals, windows and wet streets."), TEXT("Reflecties in de grachten, ramen en natte straten."));
		Q(TEXT("shadows"), TEXT("Shadows"), TEXT("Schaduwen"), 3, TEXT("Sharpness and reach of shadows from the sun and lamps."), TEXT("Scherpte en bereik van schaduwen van zon en lampen."));
		Head(Graphics, TEXT("Detail"), TEXT("Detail"));
		Q(TEXT("viewd"), TEXT("View distance"), TEXT("Zichtafstand"), 2, TEXT("How far away houses, people and cars stay detailed."), TEXT("Hoe ver huizen, mensen en auto's gedetailleerd blijven."));
		Q(TEXT("tex"), TEXT("Textures"), TEXT("Texturen"), 1, TEXT("Mostly uses video memory. Lower it if the game stutters on a card with 6 GB or less."), TEXT("Kost vooral videogeheugen. Zet lager als het spel hapert op een kaart met 6 GB of minder."));
		Q(TEXT("foliage"), TEXT("Trees and plants"), TEXT("Bomen en planten"), 2, TEXT("Leaf detail and how far plants are drawn."), TEXT("Detail van bladeren en hoe ver planten getekend worden."));
		Q(TEXT("effects"), TEXT("Effects"), TEXT("Effecten"), 2, TEXT("Smoke, sparks, dust and water splashes."), TEXT("Rook, vonken, stof en opspattend water."));
		Q(TEXT("post"), TEXT("Post processing"), TEXT("Nabewerking"), 2, TEXT("Bloom, exposure and colour grading quality."), TEXT("Kwaliteit van gloed, belichting en kleurbewerking."));
		Q(TEXT("shading"), TEXT("Materials"), TEXT("Materialen"), 1, TEXT("Detail in brick, skin, cloth and metal."), TEXT("Detail in baksteen, huid, stof en metaal."));
		Q(TEXT("aa"), TEXT("Anti-aliasing"), TEXT("Anti-aliasing"), 1, TEXT("Smooths jagged edges."), TEXT("Maakt kartelranden glad."));
		Opt(TEXT("clouds"), TEXT("Clouds"), TEXT("Wolken"), OO, 1, TEXT("Clouds with depth, and their shadows over the city."), TEXT("Wolken met diepte, en hun schaduw over de stad."));
		Opt(TEXT("mist"), TEXT("Mist and light beams"), TEXT("Mist en lichtbundels"), OO, 1, TEXT("Haze around street lights, headlights and your torch at night."), TEXT("Waas rond lantaarns, koplampen en je lamp in het donker."));
		Head(Graphics, TEXT("City life"), TEXT("Stadsleven"));
		Opt(TEXT("crowd"), TEXT("Passers-by"), TEXT("Voorbijgangers"), {TEXT("Few"), TEXT("Weinig"), TEXT("Normal"), TEXT("Normaal"), TEXT("Many"), TEXT("Veel")}, 2, TEXT("How many people walk the streets. Mostly uses the processor. Takes effect when the street loads again."), TEXT("Hoeveel mensen er over straat lopen. Kost vooral de processor. Gaat in als de wijk opnieuw laadt.")).Impact = 3;
		Opt(TEXT("traffic"), TEXT("Traffic"), TEXT("Verkeer"), {TEXT("Quiet"), TEXT("Rustig"), TEXT("Normal"), TEXT("Normaal"), TEXT("Busy"), TEXT("Druk")}, 1, TEXT("Cars and boats in the canals."), TEXT("Auto's en boten in de grachten.")).bLater = true;
		Head(Graphics, TEXT("Camera effects"), TEXT("Camera-effecten"));
		Opt(TEXT("mblur"), TEXT("Motion blur"), TEXT("Bewegingsonscherpte"), {TEXT("Off"), TEXT("Uit"), TEXT("Low"), TEXT("Laag"), TEXT("High"), TEXT("Hoog")}, 1, TEXT("Blur when you turn quickly."), TEXT("Vervaging als je snel draait.")).Impact = 1;
		Opt(TEXT("dof"), TEXT("Depth of field"), TEXT("Scherptediepte"), OO, 1, TEXT("Soft background where the camera focuses close."), TEXT("Zachte achtergrond waar de camera dichtbij scherpstelt.")).bLater = true;
		Opt(TEXT("grain"), TEXT("Film grain"), TEXT("Filmkorrel"), OO, 0, TEXT("Fine camera noise."), TEXT("Fijne cameraruis.")).Impact = 0;
		Opt(TEXT("chroma"), TEXT("Chromatic aberration"), TEXT("Kleurschifting"), OO, 0, TEXT("Colour fringes at the edges of the lens."), TEXT("Kleurranden aan de randen van de lens.")).Impact = 0;
		Opt(TEXT("flare"), TEXT("Lens flares"), TEXT("Lensflares"), OO, 0, TEXT("Flares from the sun and street lights."), TEXT("Flares van de zon en straatlantaarns.")).Impact = 0;

		Head(Audio, TEXT("Volume"), TEXT("Volume"));
		Sld(TEXT("master"), TEXT("Master"), TEXT("Totaal"), 0, 100, 5, TEXT("%"), 100, TEXT("Everything at once."), TEXT("Alles tegelijk."));
		Sld(TEXT("sfx"), TEXT("Weapons and effects"), TEXT("Wapens en effecten"), 0, 100, 5, TEXT("%"), 100, TEXT("Gunfire, impacts, doors."), TEXT("Schoten, inslagen, deuren."));
		Sld(TEXT("music"), TEXT("Music"), TEXT("Muziek"), 0, 100, 5, TEXT("%"), 70, TEXT("Menu and mission music."), TEXT("Menu- en missiemuziek.")).bLater = true;
		Sld(TEXT("amb"), TEXT("City and ambience"), TEXT("Stad en omgeving"), 0, 100, 5, TEXT("%"), 80, TEXT("Traffic, birds, water, voices on the street."), TEXT("Verkeer, vogels, water, stemmen op straat.")).bLater = true;
		Sld(TEXT("dlg"), TEXT("Voices"), TEXT("Stemmen"), 0, 100, 5, TEXT("%"), 100, TEXT("Characters and radio."), TEXT("Personages en portofoon.")).bLater = true;
		Head(Audio, TEXT("Voice chat"), TEXT("Spraakchat"));
		Opt(TEXT("voice"), TEXT("Voice chat"), TEXT("Spraakchat"), OO, 1, TEXT("Talk to your crew in online play."), TEXT("Praat met je crew als je online speelt.")).bLater = true;
		Opt(TEXT("mic"), TEXT("Microphone"), TEXT("Microfoon"), {TEXT("Push to talk"), TEXT("Indrukken om te praten"), TEXT("Open mic"), TEXT("Open microfoon")}, 0, TEXT("Push to talk or always open."), TEXT("Indrukken om te praten of altijd open.")).bLater = true;
		Head(Audio, TEXT("Other"), TEXT("Overig"));
		Opt(TEXT("bgmute"), TEXT("Mute in background"), TEXT("Stil op de achtergrond"), OO, 1, TEXT("Silence when you alt-tab out of the game."), TEXT("Stil als je met alt-tab uit het spel gaat."));
		Opt(TEXT("range"), TEXT("Dynamic range"), TEXT("Dynamisch bereik"), {TEXT("Wide (speakers)"), TEXT("Breed (speakers)"), TEXT("Narrow (headphones)"), TEXT("Smal (koptelefoon)")}, 0, TEXT("Narrow makes gunfire quieter and footsteps louder."), TEXT("Smal maakt schoten zachter en voetstappen harder.")).bLater = true;

		Head(Access, TEXT("Interface"), TEXT("Interface"));
		Sld(TEXT("uiscale"), TEXT("Menu size"), TEXT("Menugrootte"), 80, 130, 10, TEXT("%"), 100, TEXT("Size of the menus."), TEXT("Grootte van de menu's."));
		Head(Access, TEXT("Colour"), TEXT("Kleur"));
		Opt(TEXT("cvd"), TEXT("Colour-blind mode"), TEXT("Kleurenblindmodus"), {TEXT("Off"), TEXT("Uit"), TEXT("Protanopia (red)"), TEXT("Protanopie (rood)"), TEXT("Deuteranopia (green)"), TEXT("Deuteranopie (groen)"), TEXT("Tritanopia (blue)"), TEXT("Tritanopie (blauw)")}, 0, TEXT("Shifts colours so the ones you have trouble with stand apart."), TEXT("Verschuift kleuren zodat de kleuren die je slecht ziet uit elkaar te houden zijn."));
		Sld(TEXT("cvds"), TEXT("Strength"), TEXT("Sterkte"), 0, 100, 10, TEXT("%"), 100, TEXT("How strongly the colours are corrected."), TEXT("Hoe sterk de kleuren worden aangepast."));
		Head(Access, TEXT("Subtitles"), TEXT("Ondertitels"));
		Opt(TEXT("subs"), TEXT("Subtitles"), TEXT("Ondertitels"), OO, 1, TEXT("Text for everything that is said."), TEXT("Tekst bij alles wat er gezegd wordt.")).bLater = true;
		Opt(TEXT("subsize"), TEXT("Subtitle size"), TEXT("Grootte ondertitels"), {TEXT("Small"), TEXT("Klein"), TEXT("Normal"), TEXT("Normaal"), TEXT("Large"), TEXT("Groot")}, 1, TEXT("Size of the subtitles."), TEXT("Grootte van de ondertitels.")).bLater = true;
		Head(Access, TEXT("Comfort"), TEXT("Comfort"));
		Opt(TEXT("flash"), TEXT("Reduce flashes"), TEXT("Minder flitsen"), OO, 0, TEXT("Softens muzzle flashes, explosions and the torch in your face."), TEXT("Dempt mondingsvuur, explosies en de lamp in je gezicht.")).bLater = true;
		#undef OO
		#undef HT
		#undef QL
		return A;
	}

	UGameUserSettings* GUS() { return GEngine ? GEngine->GetGameUserSettings() : nullptr; }

	bool IsEngineOwned(FName Id)
	{
		static const TSet<FName> Owned = {TEXT("win"), TEXT("res"), TEXT("vsync"), TEXT("cap"), TEXT("hdr")};
		return Owned.Contains(Id) || FLabSettings::Find(Id) && FLabSettings::Find(Id)->bQuality;
	}

	void SetCVar(const TCHAR* Name, float V, EConsoleVariableFlags How)
	{
		if (IConsoleVariable* C = IConsoleManager::Get().FindConsoleVariable(Name))
		{
			C->Set(V, How);
		}
	}

	void GatherResolutions()
	{
		if (Resolutions.Num() == 0)
		{
			UKismetSystemLibrary::GetSupportedFullscreenResolutions(Resolutions);
			Resolutions.Sort([](const FIntPoint& A, const FIntPoint& B) { return A.X != B.X ? A.X < B.X : A.Y < B.Y; });
			if (const UGameUserSettings* G = GUS(); G && !Resolutions.Contains(G->GetScreenResolution()))
			{
				Resolutions.Add(G->GetScreenResolution());     // a window size the monitor does not list
			}
		}
	}
}

const TArray<FLabSetting>& FLabSettings::All()
{
	static const TArray<FLabSetting> List = Build();
	return List;
}

const FLabSetting* FLabSettings::Find(FName Id)
{
	return All().FindByPredicate([Id](const FLabSetting& S) { return S.Id == Id; });
}

float FLabSettings::Get(FName Id)
{
	Load();
	if (const float* V = Values.Find(Id))
	{
		return *V;
	}
	const FLabSetting* S = Find(Id);
	return S ? S->Def : 0.f;
}

void FLabSettings::Set(FName Id, float Value)
{
	const FLabSetting* S = Find(Id);
	if (!S)
	{
		return;
	}
	Value = S->IsSlider() ? FMath::Clamp(Value, S->Min, S->Max) : FMath::Clamp(FMath::RoundToFloat(Value), 0.f, float(FMath::Max(0, NumOptions(*S) - 1)));
	Values.Add(Id, Value);
	if (Id != TEXT("res") && Id != TEXT("win") && Id != TEXT("hdr"))
	{
		ApplyLive();
	}
	if (Id == TEXT("lang"))
	{
		OnChanged.Broadcast();
	}
}

FKey FLabSettings::Key(FName Id)
{
	Load();
	if (const FKey* K = Keys.Find(Id))
	{
		return *K;
	}
	const FLabSetting* S = Find(Id);
	return S ? S->DefKey : EKeys::Invalid;
}

void FLabSettings::SetKey(FName Id, const FKey& NewKey)
{
	const FKey Old = Key(Id);
	for (const FLabSetting& S : All())
	{
		if (S.bKey && S.Fixed[0].IsEmpty() && S.Id != Id && Key(S.Id) == NewKey)
		{
			Keys.Add(S.Id, Old);
		}
	}
	Keys.Add(Id, NewKey);
	OnChanged.Broadcast();
}

FString FLabSettings::KeyText(const FKey& K)
{
	if (K == EKeys::LeftMouseButton) return L(TEXT("Left mouse"), TEXT("Linkermuis"));
	if (K == EKeys::RightMouseButton) return L(TEXT("Right mouse"), TEXT("Rechtermuis"));
	if (K == EKeys::MiddleMouseButton) return L(TEXT("Middle mouse"), TEXT("Middelste muisknop"));
	if (K == EKeys::SpaceBar) return L(TEXT("Space"), TEXT("Spatie"));
	return K.GetDisplayName(false).ToString();
}

int32 FLabSettings::NumOptions(const FLabSetting& S)
{
	if (S.Id == TEXT("res"))
	{
		GatherResolutions();
		return Resolutions.Num();
	}
	return S.NumOpts();
}

FString FLabSettings::OptionText(const FLabSetting& S, int32 Index)
{
	if (S.Id == TEXT("res"))
	{
		GatherResolutions();
		return Resolutions.IsValidIndex(Index) ? FString::Printf(TEXT("%d × %d"), Resolutions[Index].X, Resolutions[Index].Y) : FString();
	}
	return S.Opts.IsValidIndex(Index * 2) ? S.Opts[Index * 2 + Lang()] : FString();
}

FString FLabSettings::ValueText(const FLabSetting& S, float Value)
{
	if (S.bKey)
	{
		return S.Fixed[0].IsEmpty() ? KeyText(Key(S.Id)) : S.Fixed[Lang()];
	}
	if (S.IsSlider())
	{
		return (S.Step < 1.f ? FString::Printf(TEXT("%.1f"), Value) : FString::Printf(TEXT("%d"), FMath::RoundToInt(Value))) + S.Unit;
	}
	return OptionText(S, FMath::RoundToInt(Value));
}

int32 FLabSettings::Preset()
{
	const int32 First = GetInt(QualityIds[0]);
	for (const FName& Id : QualityIds)
	{
		if (GetInt(Id) != First)
		{
			return 5;
		}
	}
	return First;
}

void FLabSettings::SetPreset(int32 Level)
{
	for (const FName& Id : QualityIds)
	{
		Values.Add(Id, Level);
	}
	ApplyLive();
}

void FLabSettings::AutoDetect()
{
	if (UGameUserSettings* G = GUS())
	{
		G->RunHardwareBenchmark();
		G->ApplyHardwareBenchmarkResults();
		const Scalability::FQualityLevels& Q = G->ScalabilityQuality;
		const int32 Got[] = {Q.GlobalIlluminationQuality, Q.ReflectionQuality, Q.ShadowQuality, Q.ViewDistanceQuality, Q.TextureQuality, Q.FoliageQuality, Q.EffectsQuality, Q.PostProcessQuality, Q.ShadingQuality, Q.AntiAliasingQuality};
		for (int32 i = 0; i < UE_ARRAY_COUNT(QualityIds); ++i)
		{
			Values.Add(QualityIds[i], FMath::Clamp(Got[i], 0, 4));
		}
		ApplyLive();
	}
}

void FLabSettings::Load()
{
	if (bLoaded || !GConfig)
	{
		return;
	}
	bLoaded = true;
	for (const FLabSetting& S : All())
	{
		if (S.bKey)
		{
			FString K;
			if (S.Fixed[0].IsEmpty() && GConfig->GetString(Section, *(S.Id.ToString() + TEXT("_key")), K, GGameUserSettingsIni) && FKey(*K).IsValid())
			{
				Keys.Add(S.Id, FKey(*K));
			}
			continue;
		}
		float V = 0.f;
		if (!IsEngineOwned(S.Id) && GConfig->GetFloat(Section, *S.Id.ToString(), V, GGameUserSettingsIni))
		{
			Values.Add(S.Id, V);
		}
	}
	if (!Values.Contains(TEXT("upscaler")) && UDLSSLibrary::IsDLSSSupported())
	{
		Values.Add(TEXT("upscaler"), 2.f);       // never chosen: the best one the card has
	}
	// the engine's own: from UGameUserSettings (already loaded and applied at start-up, the command line included)
	if (UGameUserSettings* G = GUS())
	{
		const Scalability::FQualityLevels& Q = G->ScalabilityQuality;
		const int32 Got[] = {Q.GlobalIlluminationQuality, Q.ReflectionQuality, Q.ShadowQuality, Q.ViewDistanceQuality, Q.TextureQuality, Q.FoliageQuality, Q.EffectsQuality, Q.PostProcessQuality, Q.ShadingQuality, Q.AntiAliasingQuality};
		for (int32 i = 0; i < UE_ARRAY_COUNT(QualityIds); ++i)
		{
			Values.Add(QualityIds[i], FMath::Clamp(Got[i], 0, 4));
		}
		Values.Add(TEXT("win"), FMath::Clamp(int32(G->GetFullscreenMode()), 0, 2));
		Values.Add(TEXT("vsync"), G->IsVSyncEnabled() ? 1.f : 0.f);
		const float Cap = G->GetFrameRateLimit();
		int32 CapIndex = UE_ARRAY_COUNT(Caps) - 1;
		for (int32 i = 0; i < UE_ARRAY_COUNT(Caps) - 1; ++i)
		{
			if (FMath::IsNearlyEqual(Caps[i], Cap, 1.f)) CapIndex = i;
		}
		Values.Add(TEXT("cap"), CapIndex);
		Values.Add(TEXT("hdr"), G->IsHDREnabled() ? 1.f : 0.f);
		GatherResolutions();
		Values.Add(TEXT("res"), FMath::Max(0, Resolutions.IndexOfByKey(G->GetScreenResolution())));
	}
}

void FLabSettings::Save()
{
	for (const FLabSetting& S : All())
	{
		if (S.bKey)
		{
			if (S.Fixed[0].IsEmpty())
			{
				GConfig->SetString(Section, *(S.Id.ToString() + TEXT("_key")), *Key(S.Id).ToString(), GGameUserSettingsIni);
			}
		}
		else if (!IsEngineOwned(S.Id))
		{
			GConfig->SetFloat(Section, *S.Id.ToString(), Get(S.Id), GGameUserSettingsIni);
		}
	}
	if (UGameUserSettings* G = GUS())
	{
		G->SaveSettings();       // flushes GameUserSettings.ini, [LabSettings] included
	}
	else
	{
		GConfig->Flush(false, GGameUserSettingsIni);
	}
}

void FLabSettings::ApplyLive()
{
	UGameUserSettings* G = GUS();
	if (!G)
	{
		return;
	}
	// graphics: the scalability groups, the upscaler's render resolution, vsync and the fps limit
	G->SetGlobalIlluminationQuality(GetInt(QualityIds[0]));
	G->SetReflectionQuality(GetInt(QualityIds[1]));
	G->SetShadowQuality(GetInt(QualityIds[2]));
	G->SetViewDistanceQuality(GetInt(QualityIds[3]));
	G->SetTextureQuality(GetInt(QualityIds[4]));
	G->SetFoliageQuality(GetInt(QualityIds[5]));
	G->SetVisualEffectQuality(GetInt(QualityIds[6]));
	G->SetPostProcessingQuality(GetInt(QualityIds[7]));
	G->SetShadingQuality(GetInt(QualityIds[8]));
	G->SetAntiAliasingQuality(GetInt(QualityIds[9]));
	const int32 Up = GetInt(TEXT("upscaler"));
	const bool bDLSS = Up == 2 && UDLSSLibrary::IsDLSSSupported();
	if (UDLSSLibrary::IsDLSSSupported())
	{
		UDLSSLibrary::EnableDLSS(bDLSS);
	}
	G->SetResolutionScaleValueEx(Up == 0 ? 100.f : UpscalePct[FMath::Clamp(GetInt(TEXT("upq")), 0, 4)]);
	G->SetVSyncEnabled(GetInt(TEXT("vsync")) == 1);
	G->SetFrameRateLimit(Caps[FMath::Clamp(GetInt(TEXT("cap")), 0, int32(UE_ARRAY_COUNT(Caps)) - 1)]);
	G->ApplyNonResolutionSettings();
	// forced: the camera effects below may have overridden cvars of these groups before
	Scalability::SetQualityLevels(G->ScalabilityQuality, true);

	// camera effects: "off" overrides its group's cvar at the same priority, so the next quality change wins again
	if (GetInt(TEXT("dof")) == 0) SetCVar(TEXT("r.DepthOfFieldQuality"), 0, ECVF_SetByScalability);
	if (GetInt(TEXT("chroma")) == 0) SetCVar(TEXT("r.SceneColorFringeQuality"), 0, ECVF_SetByScalability);
	if (GetInt(TEXT("flare")) == 0) SetCVar(TEXT("r.LensFlareQuality"), 0, ECVF_SetByScalability);
	SetCVar(TEXT("r.VolumetricFog"), GetInt(TEXT("mist")), ECVF_SetByScalability);      // on means on: low shadows turn it off
	SetCVar(TEXT("r.VolumetricFog.GridPixelSize"), 16, ECVF_SetByScalability);
	SetCVar(TEXT("r.VolumetricFog.GridSizeZ"), 64, ECVF_SetByScalability);
	const float Blur[] = {0.f, 0.2f, -1.f};       // -1: the post process volume's own amount
	SetCVar(TEXT("r.MotionBlur.Amount"), Blur[FMath::Clamp(GetInt(TEXT("mblur")), 0, 2)], ECVF_SetByGameSetting);
	SetCVar(TEXT("r.VolumetricCloud"), GetInt(TEXT("clouds")), ECVF_SetByGameSetting);
	SetCVar(TEXT("r.FilmGrain"), GetInt(TEXT("grain")), ECVF_SetByGameSetting);
	SetCVar(TEXT("r.Tonemapper.Sharpen"), Get(TEXT("sharp")) / 100.f, ECVF_SetByGameSetting);

	// picture: 1.7 .. 2.7 around the engine's 2.2
	GEngine->DisplayGamma = 1.7f + Get(TEXT("bright")) / 100.f;

	// sound
	if (FAudioDeviceHandle Dev = GEngine->GetMainAudioDevice(); Dev.IsValid())
	{
		// shortcut: every sound in the game is a weapon/effect sound for now, so "sfx" scales the whole mix; give it a sound class once music or ambience exist
		Dev->SetTransientPrimaryVolume(Get(TEXT("master")) / 100.f * Get(TEXT("sfx")) / 100.f);
	}
	FApp::SetUnfocusedVolumeMultiplier(GetInt(TEXT("bgmute")) == 1 ? 0.f : 1.f);

	// accessibility
	static const EColorVisionDeficiency Cvd[] = {EColorVisionDeficiency::NormalVision, EColorVisionDeficiency::Protanope, EColorVisionDeficiency::Deuteranope, EColorVisionDeficiency::Tritanope};
	UWidgetBlueprintLibrary::SetColorVisionDeficiencyType(Cvd[FMath::Clamp(GetInt(TEXT("cvd")), 0, 3)], Get(TEXT("cvds")) / 100.f, true, false);
	GetMutableDefault<UUserInterfaceSettings>()->ApplicationScale = Get(TEXT("uiscale")) / 100.f;
}

void FLabSettings::ApplyDisplay()
{
	UGameUserSettings* G = GUS();
	if (!G)
	{
		return;
	}
	GatherResolutions();
	const int32 R = GetInt(TEXT("res"));
	if (Resolutions.IsValidIndex(R))
	{
		G->SetScreenResolution(Resolutions[R]);
	}
	G->SetFullscreenMode(EWindowMode::ConvertIntToWindowMode(GetInt(TEXT("win"))));
	if (G->SupportsHDRDisplayOutput())
	{
		G->EnableHDRDisplayOutput(GetInt(TEXT("hdr")) == 1);
	}
	G->ApplyResolutionSettings(false);
}

void FLabSettings::ApplyLook(APlayerController* PC, bool bAiming)
{
	if (!PC)
	{
		return;
	}
	const APlayerController* Def = PC->GetClass()->GetDefaultObject<APlayerController>();
	const float S = Get(TEXT("sens")) * (bAiming ? Get(TEXT("adssens")) / 100.f : 1.f);
	PC->InputYawScale_DEPRECATED = Def->InputYawScale_DEPRECATED * S;
	PC->InputPitchScale_DEPRECATED = Def->InputPitchScale_DEPRECATED * S * (GetInt(TEXT("inverty")) == 1 ? -1.f : 1.f);
}

FLabSettings::FSnapshot FLabSettings::Snapshot()
{
	Load();
	return FSnapshot{Values, Keys};
}

void FLabSettings::Restore(const FSnapshot& S)
{
	const bool bKeys = !S.Keys.OrderIndependentCompareEqual(Keys) || S.Values.FindRef(TEXT("lang")) != Values.FindRef(TEXT("lang"));
	Values = S.Values;
	Keys = S.Keys;
	ApplyLive();
	if (bKeys)
	{
		OnChanged.Broadcast();
	}
}

FSlateFontInfo LabStyle::Font(EWeight W, float Size)
{
	static TSharedPtr<const FCompositeFont> Fonts[4];
	static const TCHAR* Files[4] = {TEXT("Barlow-Regular.ttf"), TEXT("Barlow-Medium.ttf"), TEXT("Barlow-SemiBold.ttf"), TEXT("BarlowCondensed-SemiBold.ttf")};
	if (!Fonts[W])
	{
		// loose .ttf files under Content/Lab/Fonts (staged as files, DefaultGame.ini); OFL, see ATTRIBUTION.md
		Fonts[W] = MakeShared<FStandaloneCompositeFont>(NAME_None, FPaths::ProjectContentDir() / TEXT("Lab/Fonts") / Files[W], EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
	}
	return FSlateFontInfo(Fonts[W], Size);
}

FString FLabSettings::Local(const FString& Text)
{
	FString Out;
	int32 At = 0;
	while (At < Text.Len())
	{
		const int32 B = Text.Find(TEXT("\x02"), ESearchCase::CaseSensitive, ESearchDir::FromStart, At);
		const int32 M = B < 0 ? -1 : Text.Find(TEXT("\x03"), ESearchCase::CaseSensitive, ESearchDir::FromStart, B);
		const int32 E = M < 0 ? -1 : Text.Find(TEXT("\x04"), ESearchCase::CaseSensitive, ESearchDir::FromStart, M);
		if (E < 0)
		{
			break;
		}
		Out += Text.Mid(At, B - At) + (Dutch() ? Text.Mid(M + 1, E - M - 1) : Text.Mid(B + 1, M - B - 1));
		At = E + 1;
	}
	return Out + Text.Mid(At);
}

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLabLanguageTest, "Lab.Language", EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)
bool FLabLanguageTest::RunTest(const FString&)
{
	const FString Sent = FString::Printf(TEXT("%s: EUR %d (%s)"), *FLabSettings::Both(TEXT("Bought"), TEXT("Gekocht")), 5, *FLabSettings::Both(TEXT("bag"), TEXT("tas")));
	TestEqual(TEXT("own language"), FLabSettings::Local(Sent), FString(FLabSettings::Dutch() ? TEXT("Gekocht: EUR 5 (tas)") : TEXT("Bought: EUR 5 (bag)")));
	TestEqual(TEXT("plain text"), FLabSettings::Local(TEXT("plain")), FString(TEXT("plain")));
	return true;
}
#endif
