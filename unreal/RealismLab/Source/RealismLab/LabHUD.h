#pragma once

#include "GameFramework/HUD.h"
#include "LabHUD.generated.h"

class ULabMenuWidget;

/**
 * Game M2 (Rafi 29-11: "ik mis een punt in het scherm van waar je mikt"): a crosshair in the middle of the screen while
 * an item is in the hand: a small dot when aiming (right mouse), a wider ring of four ticks when not.
 * Shortcut: drawn with the canvas, no widget assets.
 * Also owns the start menu (at launch) and the pause menu (Esc), ULabMenuWidget.
 */
UCLASS()
class REALISMLAB_API ALabHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;
	/** Esc: the pause menu open/closed (not while the start menu is up). */
	void TogglePause();

protected:
	virtual void BeginPlay() override;

private:
	UPROPERTY() TObjectPtr<ULabMenuWidget> StartMenu;
	UPROPERTY() TObjectPtr<ULabMenuWidget> PauseMenu;
	bool bWorldReady = false;       // the start cover is gone once streaming has settled
	double QuietSince = 0.0;
};
