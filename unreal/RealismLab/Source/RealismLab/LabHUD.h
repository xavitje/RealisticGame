#pragma once

#include "GameFramework/HUD.h"
#include "LabHUD.generated.h"

/**
 * Game M2 (Rafi 29-11: "ik mis een punt in het scherm van waar je mikt"): a crosshair in the middle of the screen while
 * an item is in the hand: a small dot when aiming (right mouse), a wider ring of four ticks when not.
 * Shortcut: drawn with the canvas, no widget assets; becomes part of the HUD widget with the menus (M2 step 8).
 */
UCLASS()
class REALISMLAB_API ALabHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;
};
