#pragma once

#include "GameFramework/HUD.h"
#include "LabHUD.generated.h"

class ULabMenuWidget;

/**
 * Game M2 (Rafi 29-11: "ik mis een punt in het scherm van waar je mikt"): a crosshair in the middle of the screen while
 * an item is in the hand: a small dot when aiming (right mouse), a wider ring of four ticks when not.
 * Shortcut: drawn with the canvas, no widget assets.
 * Also owns the start menu (at launch) and the pause menu (Esc), ULabMenuWidget.
 * Rafi 1-12: a minimap top left (you and the other players with their names) and the whole map on M, with a legend.
 * The picture is /Game/Lab/Map/T_WijkMap, drawn from the district's vector data by tools/life/make_map.py.
 */
UCLASS()
class REALISMLAB_API ALabHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;
	/** Esc: the pause menu open/closed (not while the start menu is up). */
	void TogglePause();
	/** M: the whole map open/closed. */
	void ToggleMap() { bMapOpen = !bMapOpen; }
	/** A short message top right for a few seconds ("Pasje nodig (niveau 1)"); Speaker: "words" becomes a subtitle. */
	void ShowNotice(const FString& Text, float Seconds = 3.f);
	/** Rafi 1-12: the keypad of a museum door on screen, and the server's answer to the code. */
	void OpenKeypad(class AMuseumDoor* Door);
	void KeypadResult(bool bOk);
	/** The start cover is gone on this machine (textures and World Partition streamed in round the player); on a machine
	 *  without a local HUD (a server) World Partition alone. The guards see nobody before it (no alarm while loading). */
	static bool WorldReady(const UWorld* World);

protected:
	virtual void BeginPlay() override;

private:
	UPROPERTY() TObjectPtr<ULabMenuWidget> StartMenu;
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
	UPROPERTY() TObjectPtr<class UTexture2D> MapTex;
	bool bMapOpen = false;
	int32 MapZoom = 1;      // the big map of the Wereld: 0 whole world, 1 the city, 2 streets
	bool bWorldReady = false;       // the start cover is gone once streaming has settled
	double QuietSince = 0.0;
	void DrawLoading(int32 Wanting, bool bStreamed, double Now);
	UPROPERTY() TObjectPtr<class UTexture2D> LoadTex;
};
