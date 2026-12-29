#pragma once

#include "CoreMinimal.h"
#include "InputCoreTypes.h"
#include "Fonts/SlateFontInfo.h"

class APlayerController;

/** One setting of the settings menu (Rafi 2-12: tabs, categories, English/Dutch, quality presets). */
struct FLabSetting
{
	FName Id;
	int32 Tab = 0;                    // index into FLabSettings::TabNames
	FString Cat[2], Name[2], Desc[2]; // [0] English, [1] Dutch
	TArray<FString> Opts;             // option list as English/Dutch pairs (empty for a slider or a key)
	float Min = 0.f, Max = 0.f, Step = 0.f;     // a slider when Step > 0
	FString Unit;
	float Def = 0.f;
	int32 Impact = -1;                // graphics: 0 none .. 3 high
	bool bLater = false;              // shown, but the game has no system for it yet
	bool bKey = false;                // a key binding (rebindable unless Fixed is set)
	FKey DefKey;
	FString Fixed[2];                 // a key row that belongs to the movement sample: shown, not rebindable
	bool bQuality = false;            // a scalability group (follows the preset)

	bool IsSlider() const { return Step > 0.f; }
	int32 NumOpts() const { return Opts.Num() / 2; }
};

/**
 * The game's settings: what each one is, its value, and putting it into effect. Engine settings (resolution, window,
 * vsync, fps limit, scalability) live in UGameUserSettings as usual; the rest in GameUserSettings.ini [LabSettings].
 * A value set here shows at once (Set); Save keeps it; Snapshot/Restore undo a visit to the menu without Apply.
 */
struct REALISMLAB_API FLabSettings
{
	static const TArray<FLabSetting>& All();
	static const FLabSetting* Find(FName Id);
	static const FString TabNames[6][2];

	static float Get(FName Id);
	static int32 GetInt(FName Id) { return FMath::RoundToInt(Get(Id)); }
	/** Store and show (not the resolution or window mode: those wait for ApplyDisplay). */
	static void Set(FName Id, float Value);
	static FKey Key(FName Id);
	/** A key already used by another action goes to that action's old key (a swap). */
	static void SetKey(FName Id, const FKey& NewKey);

	static bool Dutch() { return GetInt(TEXT("lang")) == 1; }
	static FString L(const TCHAR* En, const TCHAR* Nl) { return Dutch() ? Nl : En; }
	/** Text the host sends to a player: both languages, the receiver picks his own with Local(). */
	static FString Both(const FString& En, const FString& Nl) { return FString::Printf(TEXT("\x02%s\x03%s\x04"), *En, *Nl); }
	static FString Local(const FString& Text);
	static int32 Lang() { return Dutch() ? 1 : 0; }
	/** The options as shown (the resolution list comes from the monitor). */
	static FString OptionText(const FLabSetting& S, int32 Index);
	static int32 NumOptions(const FLabSetting& S);
	static FString ValueText(const FLabSetting& S, float Value);
	static FString KeyText(const FKey& K);

	/** Graphics preset 0..4 (Low..Cinematic), or 5 when the groups differ. */
	static int32 Preset();
	static void SetPreset(int32 Level);
	/** UGameUserSettings' benchmark, then its levels into the settings. */
	static void AutoDetect();

	static void Load();
	static void Save();
	static void ApplyLive();
	static void ApplyDisplay();
	/** Every tick of the local player: mouse sensitivity (lower while aiming) and invert. */
	static void ApplyLook(APlayerController* PC, bool bAiming);

	struct FSnapshot { TMap<FName, float> Values; TMap<FName, FKey> Keys; };
	static FSnapshot Snapshot();
	static void Restore(const FSnapshot& S);

	/** Key bindings or the language changed: menus and input contexts rebuild. */
	static FSimpleMulticastDelegate OnChanged;
};

/** The look of the menus (Barlow, dark, amber; see the design canvas of 2-12). */
namespace LabStyle
{
	enum EWeight { Regular, Medium, SemiBold, Condensed };
	REALISMLAB_API FSlateFontInfo Font(EWeight W, float Size);
	inline const FLinearColor Text(0.84f, 0.83f, 0.79f);        // #EDEBE6 (linear)
	inline const FLinearColor Dim(0.32f, 0.31f, 0.28f);         // #9A9890
	inline const FLinearColor Accent(0.76f, 0.37f, 0.044f);     // #E2A33B
	inline const FLinearColor Panel(0.0065f, 0.0070f, 0.0060f, 0.96f);
	inline const FLinearColor Line(0.023f, 0.023f, 0.020f);
}
