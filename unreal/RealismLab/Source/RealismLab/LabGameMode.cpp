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
