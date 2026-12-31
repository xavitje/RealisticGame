#pragma once

#include "Containers/Ticker.h"
#include "GameFramework/SaveGame.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "LabSave.generated.h"

/** Somebody you can play as (Rafi 31-12). Key: the MetaHuman /Game/MetaHumans/<Key>_<outfit>; it is saved, so never change it. */
struct FLabCharacter
{
	const TCHAR* Key;
	const TCHAR* Name;
};

/** One player in one world: his own worlds and those of friends each have their own file, on his own machine. */
UCLASS()
class REALISMLAB_API ULabSave : public USaveGame
{
	GENERATED_BODY()

public:
	UPROPERTY() FGuid World;
	UPROPERTY() FString Title;
	UPROPERTY() bool bMine = true;          // false: a friend's world
	UPROPERTY() FString Character;          // FLabCharacter::Key; empty: not chosen yet, and after that never again
	UPROPERTY() int32 Saldo = 200;          // a new player can buy one or two things for his first heist (Rafi 19-12)
	UPROPERTY() int32 Owned = 0;
	UPROPERTY() int32 Cut = 0;
	UPROPERTY() int32 Colour = 0;
	UPROPERTY() int32 Outfit = 0;
	UPROPERTY() float Hour = 22.f;          // own worlds: the time of day
	UPROPERTY() FDateTime Played;
	UPROPERTY() double Seconds = 0.0;
};

/**
 * Rafi 31-12: "continue game, load game (daarin optie voor new game te starten)": the saved worlds, Saved/SaveGames/World_<id>.sav.
 * The first time what he had earned before (GameUserSettings.ini) becomes World 1. Test runs (-LabNoMenu, -LabShot=) play a
 * world that is never written; -LabSave: they use the real files.
 */
UCLASS()
class REALISMLAB_API ULabSaves : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	static ULabSaves* Get(const UObject* Context);
	static TConstArrayView<FLabCharacter> Characters();
	static const FLabCharacter* Find(const FString& Key);
	/** Those whose model is in the game. */
	static TArray<const FLabCharacter*> Playable();
	static FString Euro(int32 Amount);

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	/** Newest first. */
	TArray<ULabSave*> MyWorlds() const;
	ULabSave* FindWorld(const FGuid& World) const;
	/** Not on disk before the first Write. */
	ULabSave* NewWorld();
	void Delete(ULabSave* S);
	void Play(ULabSave* S);
	/** The host: the world being played; a map started without the menu continues the last one. */
	ULabSave* HostWorld();
	/** In a friend's world: what I have there, or a new one without a character. */
	ULabSave* Enter(const FGuid& World, const FString& Title);
	ULabSave* GetCurrent() const { return Current; }
	void Write();
	/** Out of the world: written, and nobody is playing any more. */
	void Leave();

private:
	void MoveOldProgress();
	ULabSave* TestWorld();

	UPROPERTY() TArray<TObjectPtr<ULabSave>> Saves;
	UPROPERTY() TObjectPtr<ULabSave> Current;
	double Since = 0.0;
	bool bTest = false;
	FTSTicker::FDelegateHandle Auto;
};
