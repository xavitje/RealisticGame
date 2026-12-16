#pragma once

#include "GameFramework/Actor.h"
#include "LabKeypadView.generated.h"

class AMuseumDoor;
class UCameraComponent;
class UTextRenderComponent;
class UPointLightComponent;

/**
 * Rafi 1-12: "geen popup, de keypad gewoon in het echt invullen, beetje inzoomen". Spawned on the local machine when
 * E is pressed at a keypad door: the view glides to the real keypad on the wall (the museum's keypad prop near the
 * door), the keys get printed digits, and you press them with the mouse (or type 0-9). Four digits or # sends the code;
 * the LEDs answer (green flash per key, green = open, red blinks = wrong). * clears, Esc / E steps back.
 */
UCLASS()
class REALISMLAB_API ALabKeypadView : public AActor
{
	GENERATED_BODY()

public:
	ALabKeypadView();
	/** Find the keypad prop at the door, put the camera in front of it and take the input. False: no keypad found. */
	bool Begin(APlayerController* PC, AMuseumDoor* Door);
	void End();
	/** The server's answer to the code. */
	void Result(bool bOk);
	void PressKey(int32 Index);              // 0..11: 1 2 3 / 4 5 6 / 7 8 9 / * 0 #
	/** Mouse click at a screen position: the key under it, if any. */
	void ClickAt(const FVector2D& Screen);
	virtual void Tick(float DeltaSeconds) override;
	/** For the HUD's panel beside the keypad: the digits so far (after an answer: the code that was sent), and the
	 *  server's answer to it (0 none yet, 1 right, -1 wrong) until the next key. */
	const FString& GetShown() const { return Answer ? Sent : Typed; }
	int32 GetAnswer() const { return Answer; }

private:
	void Submit();
	void SetLed(int32 Which, const FLinearColor& Color, float Seconds);
	UPROPERTY() TObjectPtr<UCameraComponent> Cam;
	UPROPERTY() TArray<TObjectPtr<UTextRenderComponent>> Labels;
	UPROPERTY() TObjectPtr<UTextRenderComponent> Dots;
	UPROPERTY() TObjectPtr<UPointLightComponent> Led[2];
	UPROPERTY() TObjectPtr<class ULabKeypadInput> Input;
	TWeakObjectPtr<APlayerController> Player;
	TArray<TWeakObjectPtr<AActor>> Hid;     // your own body and what hangs on it: close to the wall it fills the view
	TWeakObjectPtr<AActor> Before;   // what the player looked through: the pawn, or the first person camera
	TWeakObjectPtr<AMuseumDoor> Door;
	TWeakObjectPtr<AActor> Pad;
	FVector KeyAt[12];
	FVector Face = FVector::ForwardVector;      // out of the keypad, towards the player
	FString Typed, Sent;
	int32 Answer = 0;
	float LedLeft[2] = {0.f, 0.f};
	float PressedLeft[12] = {};
	float Blink = 0.f;
	bool bDone = false;
};
