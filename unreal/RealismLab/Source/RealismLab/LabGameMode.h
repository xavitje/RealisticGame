#pragma once

#include "GameFramework/GameModeBase.h"
#include "LabGameMode.generated.h"

/** Game M1: the default game mode of every map (DefaultEngine.ini GlobalDefaultGameMode): our player on the Game Animation Sample. */
UCLASS()
class REALISMLAB_API ALabGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	virtual void InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage) override;
	virtual void StartPlay() override;
	virtual APawn* SpawnDefaultPawnFor_Implementation(AController* NewPlayer, AActor* StartSpot) override;

private:
	void SpawnEnemies(const FTransform& Start);
};
