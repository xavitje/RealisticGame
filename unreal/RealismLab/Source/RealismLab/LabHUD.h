#pragma once

#include "GameFramework/HUD.h"
#include "LabHUD.generated.h"

class ULabMenuWidget;

/**
 * Game M2 (Rafi 29-11: "ik mis een punt in het scherm van waar je mikt"): a crosshair in the middle of the screen while
 * an item is in the hand: a small dot when aiming (right mouse), a wider ring of four ticks when not.
 * Shortcut: drawn with the canvas, no widget assets.
 * Also owns the pause menu (Esc), ULabMenuWidget, and the loading screen until the city has streamed in. The start screen: LabStart.h.
 * Rafi 1-12: a minimap top left (you and the other players with their names) and the whole map on M, with a legend.
 * The picture is /Game/Lab/Map/T_WijkMap, drawn from the district's vector data by tools/life/make_map.py.
 */
UCLASS()
class REALISMLAB_API ALabHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;
	/** Esc: the pause menu open/closed. */
	void TogglePause();
	/** M: the whole map open/closed. */
	/** What lies over the game with a mouse cursor: the map, the handbook, the alarm clock at a bed (LabPanels.cpp). */
	enum class EPanel : uint8 { None, Map, Book, Alarm, Cars, Look };
	void ToggleMap() { OpenPanel(bMapOpen ? EPanel::None : EPanel::Map); }
	/** K: every car with its picture and name; a click puts it ahead of you or in the place of the car you face. */
	void ToggleCars();
	void OpenPanel(EPanel Which);
	/** A key while a panel is open. */
	void PanelKey(const FKey& Key);
	/** The mouse on the big map (ULabKeypadInput), in viewport pixels. */
	void MapMouse(const FVector2D& At, bool bDrag);
	void MapWheel(float Delta);
	void MapClick(const FVector2D& At);
	/** Rafi 26-12: a click sets the waypoint (a place, or any point on the map), the right button takes it away. */
	void MapPin(const FVector2D& At, bool bRemove);
	/** A short message top right for a few seconds ("Pasje nodig (niveau 1)"); Speaker: "words" becomes a subtitle. */
	void ShowNotice(const FString& Text, float Seconds = 3.f);
	/** Rafi 1-12: the keypad of a museum door on screen, and the server's answer to the code. */
	void OpenKeypad(class AMuseumDoor* Door);
	void KeypadResult(bool bOk);
	/** The start cover is gone on this machine (textures and World Partition streamed in round the player); on a machine
	 *  without a local HUD (a server) World Partition alone. The guards see nobody before it (no alarm while loading). */
	static bool WorldReady(const UWorld* World);
	/** The first time in a friend's world: which character. Already on screen: nothing happens. */
	void ChooseCharacter(class ULabSave* World);

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	UPROPERTY() TObjectPtr<ULabMenuWidget> PauseMenu;
	UPROPERTY() TObjectPtr<class ULabKeypadWidget> Keypad;
	UPROPERTY() TObjectPtr<class ALabKeypadView> KeypadView;
	// Rafi 16-12, the redrawn ingame HUD: messages top right (4 s), what somebody says as a subtitle
	struct FLabToast { FString Head, Body; double Until = 0.0; bool bAlert = false; };
	TArray<FLabToast> Toasts;
	FString SubSpeaker, SubLine;
	double SubUntil = 0.0;
	FString NotedCode;                // the code on the last note you read, shown again at a keypad
	FString HoldLabel;                // the action line as it stood when a hold (taking loot) began
	double CarriedSince = -100.0, CoverSince = -100.0, GearSince = -100.0, CarSince = -100.0;
	bool bWasCarried = false, bWasCover = false, bWasCar = false, bWasAlarm = false;
	int32 LastGear = INDEX_NONE;
	bool bCaught = false;             // down, and the police have been: the heist is over
	float AlarmTotal = 0.f;
	float Px = 1.f;                   // screen pixels per pixel of a 1080 high screen
	FVector2D TextSize(const FString& T, int32 Weight, float Size) const;
	void Txt(const FString& T, float X, float Y, int32 Weight, float Size, const FLinearColor& C, bool bShadow = false);
	float KeyCapWidth(const FString& Key, float H) const;
	float KeyCap(const FString& Key, float X, float Y, float H, const FLinearColor& C, bool bBox = true);
	void Arc(const FVector2D& C, float R, float A0, float A1, float Thick, const FLinearColor& Col);
	void Icon(int32 Kind, float X, float Y, float S, const FLinearColor& C);      // 0 padlock, 1 bag, 2 microphone
	void PromptRow(const TArray<FString>& Segs, float CX, float Y, float Progress, const FString& KeyHint);
	FString CachedPrompt;
	double NextPromptAt = 0.0;
	void DrawMap(bool bFull);
	void MapMarker(int32 Place, float X, float Y, float Size, bool bLit);
	/** A picture from the icon sheet (tools/life/make_map_icons.py), Size wide with its middle at (X, Y). */
	void MapIcon(int32 Cell, float X, float Y, float Size, const FLinearColor& C);
	int32 PlaceUnder(const FVector2D& At) const;      // the place whose legend line or marker is there, or INDEX_NONE
	UPROPERTY() TObjectPtr<class UTexture2D> IconTex;
	bool bPin = false;
	FVector2D Pin = FVector2D::ZeroVector;      // the waypoint, scene metres (x east, y north)
	TArray<FVector2D> Route;                    // from you to the waypoint along the streets, scene metres
	float RouteM = 0.f;
	double NextRoute = 0.0;
	TMap<int32, FVector2D> PlaceSeen;           // the markers drawn on the big map, on screen
	UPROPERTY() TObjectPtr<class UTexture2D> MapTex;
	EPanel Panel = EPanel::None;
	// LabPanels.cpp
	void DrawBook();
	void DrawAlarm();
	void DrawCars();
	void DrawLook();                       // the barber and the clothing shop: a list beside yourself
	void PickLook(int32 Group, int32 i);   // try it on
	void BuyLook();
	int32 WornInShop() const;             // the barber takes the helmet off: the plain work clothes
	int32 Look[3] = {0, 0, 0};             // haircut, colour, clothes tried on
	int32 LookGroup = 0;                   // the one the keys go through
	float LookTurn = 0.f;
	void PickCar(int32 i);
	int32 CarAt = 0;                       // the picture chosen with the keys or under the mouse
	bool bCarSwap = false;                 // in the place of CarFacing instead of ahead
	TWeakObjectPtr<AActor> CarFacing;      // what stood in front when the list opened
	UPROPERTY() TObjectPtr<class UTexture2D> CarTex;
	void DrawTutorial(const class ULabPlayerComponent* L, bool bBoard);
	float Wrapped(const FString& T, float X, float Y, float W, int32 Weight, float Size, const FLinearColor& C, bool bDraw = true);
	void Sleep();
	void PanelButton(int32 i);
	int32 BookPage = 0;
	float WakeAt = 8.f;                    // the alarm clock (hours)
	TArray<FBox2D> Buttons;                // the open panel's buttons on screen
	int32 TutStep = -1;                    // -1: not read from the settings yet, 99: done
	double TutSince = 0.0;
	float TutWalked = 0.f;
	double NextTutLook = 0.0;
	bool bTutMap = false, bTutBook = false;      // opened since the lessons began
	FVector TutLast = FVector::ZeroVector;
	bool bMapOpen = false;
	// Rafi 25-12: the big map with the mouse: drag, zoom to the cursor, a legend with every building that matters
	UPROPERTY() TObjectPtr<class ULabKeypadInput> MapInput;
	bool bMapToMe = false;                 // just opened: centred on the player at the next draw
	float MapScale = 2.5f;                 // 1 = the whole world, 12 = the streets round one block
	FVector2D MapMid = FVector2D(0.5);     // the picture's point (0..1) in the middle of the map
	FVector2D MapAt = FVector2D::ZeroVector, MapSq = FVector2D::ZeroVector;      // the map on screen: top left and (X) size
	FVector2D MouseAt = FVector2D(-1.);
	TArray<FBox2D> MapRows;                // the legend's lines on screen, one per building
	bool bWorldReady = false;       // the start cover is gone once streaming has settled
	double QuietSince = 0.0;
	TSharedPtr<class SWidget> Loading;
	UPROPERTY() TObjectPtr<class ULabStartWidget> Chooser;
};
