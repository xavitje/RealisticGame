#include "LabGameMode.h"

#include "GameFramework/PlayerController.h"

void ALabGameMode::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	// the Game Animation Sample character with our player component (tools/unreal/make_player.py) and its controller.
	// Loaded here, not with ConstructorHelpers: that loaded the sample's blueprints when this module started, before
	// the DrawDebugLibrary plugin they use, and broke their compile.
	if (UClass* Player = LoadClass<APawn>(nullptr, TEXT("/Game/Lab/Player/BP_LabPlayer.BP_LabPlayer_C"))) DefaultPawnClass = Player;
	if (UClass* PC = LoadClass<APlayerController>(nullptr, TEXT("/Game/Blueprints/PC_Sandbox.PC_Sandbox_C"))) PlayerControllerClass = PC;
	Super::InitGame(MapName, Options, ErrorMessage);
}

APawn* ALabGameMode::SpawnDefaultPawnFor_Implementation(AController* NewPlayer, AActor* StartSpot)
{
	// the Wijk has one PlayerStart: the 2nd-4th player would spawn inside the 1st and not spawn at all; stand them in a
	// row 1.5 m apart to the right of the start instead
	FTransform T = StartSpot ? StartSpot->GetActorTransform() : FTransform::Identity;
	const int32 Index = FMath::Max(0, GetNumPlayers() - 1);
	T.AddToTranslation(T.GetRotation().GetRightVector() * 150.f * Index);
	return SpawnDefaultPawnAtTransform(NewPlayer, T);
}
