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
	virtual void PostLogin(APlayerController* NewPlayer) override;
	virtual APawn* SpawnDefaultPawnFor_Implementation(AController* NewPlayer, AActor* StartSpot) override;

	/** Rafi 30-11: "hoe kan ik tegen de vijanden vechten": N armed men 25-40 m ahead of Where, facing it. */
	void SpawnEnemies(const FTransform& Where, int32 N = -1);
	/** One armed AI man (ALabEnemyController) with the MetaHuman /Game/MetaHumans/<Body>/BP_<Body>; Setup runs on the
	 *  controller before it takes the pawn (weapon, shout). Null when the spawn failed. */
	APawn* SpawnArmedAI(const FTransform& T, const FString& Body, TFunctionRef<void(class ALabEnemyController*)> Setup);
};
