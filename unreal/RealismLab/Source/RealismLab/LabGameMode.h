#pragma once

#include "GameFramework/GameModeBase.h"
#include "LabGameMode.generated.h"

/** Game M0: the default game mode of every map (DefaultEngine.ini GlobalDefaultGameMode) - spawns ALabCharacter. */
UCLASS()
class REALISMLAB_API ALabGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ALabGameMode();
};
