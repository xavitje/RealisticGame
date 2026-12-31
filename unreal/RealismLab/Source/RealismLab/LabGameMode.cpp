#include "LabGameMode.h"

#include "LabEnemyController.h"
#include "LabHUD.h"
#include "LabOnline.h"
#include "LabPlayerComponent.h"
#include "LabSave.h"

#include "Animation/SkeletalMeshActor.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerStart.h"
#include "Engine/GameInstance.h"

void ALabGameMode::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	// the Game Animation Sample character with our player component (tools/unreal/make_player.py) and its controller.
	// Loaded here, not with ConstructorHelpers: that loaded the sample's blueprints when this module started, before
	// the DrawDebugLibrary plugin they use, and broke their compile.
	if (UClass* Player = LoadClass<APawn>(nullptr, TEXT("/Game/Lab/Player/BP_LabPlayer.BP_LabPlayer_C"))) DefaultPawnClass = Player;
	if (UClass* PC = LoadClass<APlayerController>(nullptr, TEXT("/Game/Blueprints/PC_Sandbox.PC_Sandbox_C"))) PlayerControllerClass = PC;
	HUDClass = ALabHUD::StaticClass();      // crosshair (and later the menus)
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

void ALabGameMode::PostLogin(APlayerController* NewPlayer)
{
	Super::PostLogin(NewPlayer);
	// alone the pause menu stops the world; a friend who comes in would stand still with it
	APlayerController* Host = GetGameInstance()->GetFirstLocalPlayerController(GetWorld());
	if (Host && Host != NewPlayer)
	{
		Host->SetPause(false);
	}
}

void ALabGameMode::StartPlay()
{
	Super::StartPlay();
	ULabSaves* Saves = ULabSaves::Get(this);
	ULabOnline* Online = ULabOnline::Get(this);
	if (Saves && Online && GetNetMode() == NM_ListenServer)
	{
		const ULabSave* World = Saves->HostWorld();
		Online->Host(World->World, World->Title);
	}
	// M1 interaction test: a loot bag (museum heist props) 2 m in front of the start, to pick up with E; the server
	// owns it and it replicates (position and attachment), so every player sees who carries it
	TActorIterator<APlayerStart> Start(GetWorld());
	USkeletalMesh* Bag = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Heist/Props/loot_bag/loot_bag/SkeletalMeshes/loot_bag.loot_bag"));
	UE_LOG(LogTemp, Warning, TEXT("[lab] loot bag: start %d mesh %d"), Start ? 1 : 0, Bag ? 1 : 0);
	if (!Start || !Bag)
	{
		return;
	}
	const FTransform S = Start->GetActorTransform();
	SpawnEnemies(S);
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	FVector At = S.GetLocation() + S.GetRotation().GetForwardVector() * 200.f;
	At.Z -= 90.f;       // on the street at the start's feet (a downward trace passed through the street's collision)
	ASkeletalMeshActor* A = GetWorld()->SpawnActor<ASkeletalMeshActor>(At, FRotator::ZeroRotator, P);
	A->GetSkeletalMeshComponent()->SetSkeletalMeshAsset(Bag);
	A->GetSkeletalMeshComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	A->SetReplicates(true);
	A->SetReplicateMovement(true);
	A->Tags.Add(FName("lab_pickup"));
	UE_LOG(LogTemp, Warning, TEXT("[lab] loot bag at %s (start %s)"), *At.ToString(), *S.GetLocation().ToString());
}

void ALabGameMode::SpawnEnemies(const FTransform& Start, int32 N)
{
	// -LabEnemies=N at the start (tests), or the pause menu's "Vijanden" ahead of the player (later: placed per mission)
	if (N < 0)
	{
		N = 0;
		FParse::Value(FCommandLine::Get(), TEXT("LabEnemies="), N);
	}
	const TCHAR* Bodies[] = {TEXT("Bram"), TEXT("Daan"), TEXT("Henk"), TEXT("Sem"), TEXT("Youssef")};
	for (int32 i = 0; i < FMath::Min(N, 15); ++i)
	{
		const FVector Fwd = Start.GetRotation().GetForwardVector(), Right = Start.GetRotation().GetRightVector();
		FTransform T(Start.Rotator() + FRotator(0.f, 180.f, 0.f), Start.GetLocation() + Fwd * (2500.f + 400.f * (i / 3)) + Right * (250.f * (i % 3 - 1)));
		const FString B = Bodies[i % UE_ARRAY_COUNT(Bodies)];
		if (!SpawnArmedAI(T, B, [](ALabEnemyController*) {}))
		{
			continue;
		}
		UE_LOG(LogTemp, Warning, TEXT("[lab] enemy %d (%s) at %s"), i, *B, *T.GetLocation().ToString());
	}
}

APawn* ALabGameMode::SpawnArmedAI(const FTransform& T, const FString& Body, TFunctionRef<void(ALabEnemyController*)> Setup)
{
	APawn* E = GetWorld()->SpawnActorDeferred<APawn>(DefaultPawnClass, T, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
	if (!E)
	{
		return nullptr;
	}
	// by tag, like the guards: the pawn's components do not exist before FinishSpawning (15-12: every officer was Pieter)
	E->Tags.Add(FName(*(TEXT("lab_body:") + Body)));
	E->AIControllerClass = ALabEnemyController::StaticClass();
	E->AutoPossessAI = EAutoPossessAI::Disabled;      // possessed below, after Setup (OnPossess draws the gun)
	E->FinishSpawning(T);
	FActorSpawnParameters P;
	P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ALabEnemyController* C = GetWorld()->SpawnActor<ALabEnemyController>(E->GetActorLocation(), E->GetActorRotation(), P);
	if (C)
	{
		Setup(C);
		C->Possess(E);
	}
	return E;
}
