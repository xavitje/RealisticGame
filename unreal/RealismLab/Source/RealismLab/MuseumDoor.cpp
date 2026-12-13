#include "MuseumDoor.h"

#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Net/UnrealNetwork.h"

AMuseumDoor::AMuseumDoor()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	Leaf = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Leaf"));
	Leaf->SetupAttachment(GetRootComponent());
	Leaf->SetMobility(EComponentMobility::Movable);
	UsePoint = CreateDefaultSubobject<USceneComponent>(TEXT("UsePoint"));
	UsePoint->SetupAttachment(GetRootComponent());
	Tags.Add(FName("lab_use"));
}

void AMuseumDoor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMuseumDoor, bOpen);
	DOREPLIFETIME(AMuseumDoor, bUnlocked);
	DOREPLIFETIME(AMuseumDoor, bCardRequired);
	DOREPLIFETIME(AMuseumDoor, CardLevel);
	DOREPLIFETIME(AMuseumDoor, bPublic);
}

void AMuseumDoor::BeginPlay()
{
	Super::BeginPlay();
	LeafClosed = Leaf->GetRelativeLocation();
	LeafClosedRot = Leaf->GetRelativeRotation();
	if (HasAuthority() && bNeedsCode && Code.IsEmpty())
	{
		Code = FString::Printf(TEXT("%04d"), FMath::RandRange(0, 9999));
	}
	if (HasAuthority() && bNeedsCode)
	{
		// shortcut: the code is only in the log until the game has a way to find it (a note, a hack), M5
		UE_LOG(LogTemp, Log, TEXT("[museum] %s code %s"), *GetName(), *Code);
	}
}

void AMuseumDoor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Target = bOpen ? 1.f : 0.f;
	if (T == Target)
	{
		return;
	}
	T = FMath::FInterpConstantTo(T, Target, DeltaSeconds, Speed);
	// a swinging leaf must not shove a guard or the player into the wall and pin him there (13-12 test): it only
	// blocks pawns while it stands still
	Leaf->SetCollisionResponseToChannel(ECC_Pawn, T == Target ? ECR_Block : ECR_Ignore);
	const float E = T * T * (3.f - 2.f * T);       // ease in and out
	if (Kind == EMuseumDoorKind::Roller)
	{
		Leaf->SetRelativeLocation(LeafClosed + FVector(0.f, 0.f, OpenHeight * E));
	}
	else
	{
		Leaf->SetRelativeRotation(LeafClosedRot + FRotator(0.f, OpenAngle * E, 0.f));
	}
}

bool AMuseumDoor::TryUse(APawn* User)
{
	if (!User || !HasAuthority() || FVector::Dist(User->GetActorLocation(), UsePoint->GetComponentLocation()) > Reach)
	{
		return false;
	}
	if (bNeedsCode && !bUnlocked && !bOpen)
	{
		UE_LOG(LogTemp, Warning, TEXT("[museum] %s is locked: code needed (museum.code 1234)"), *GetName());
		return true;      // handled: the player stood at the keypad
	}
	if (NeedsLockpick())
	{
		return true;          // locked for the night (ULabPlayerComponent starts the lockpicking)
	}
	bOpen = !bOpen;
	if (!bOpen && !bPublic)
	{
		bUnlocked = false;    // closing locks it again (a public door stays as the clock left it)
	}
	const bool bNow = bOpen;
	ForPartners([bNow](AMuseumDoor* D) { D->bOpen = bNow; });
	UE_LOG(LogTemp, Warning, TEXT("[museum] %s %s"), *GetName(), bOpen ? TEXT("opens") : TEXT("closes"));
	return true;
}

void AMuseumDoor::Unlock()
{
	if (HasAuthority())
	{
		bUnlocked = true;
		ForPartners([](AMuseumDoor* D) { D->bUnlocked = true; });
	}
}

void AMuseumDoor::ForPartners(TFunctionRef<void(AMuseumDoor*)> Do)
{
	if (!bPublic)
	{
		return;
	}
	for (TActorIterator<AMuseumDoor> It(GetWorld()); It; ++It)
	{
		if (*It != this && It->bPublic && FVector::Dist(It->GetActorLocation(), GetActorLocation()) < 400.f)
		{
			Do(*It);
		}
	}
}

bool AMuseumDoor::EnterCode(const FString& Typed)
{
	if (!HasAuthority() || !bNeedsCode)
	{
		return false;
	}
	const bool bOk = Typed == Code;
	UE_LOG(LogTemp, Warning, TEXT("[museum] %s code %s: %s"), *GetName(), *Typed, bOk ? TEXT("right") : TEXT("wrong"));
	if (bOk)
	{
		bUnlocked = true;
		bOpen = true;
	}
	return bOk;
}

// museum.code 1234: types the code on the keypad door nearest to the first local player (standalone / listen host).
// shortcut: a console command until there is a keypad screen in the game.
static FAutoConsoleCommandWithWorldAndArgs GMuseumCode(
	TEXT("museum.code"), TEXT("Type a code on the nearest museum keypad door"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		APawn* P = PC ? PC->GetPawn() : nullptr;
		if (!P || Args.Num() < 1)
		{
			return;
		}
		AMuseumDoor* Best = nullptr;
		float BestD = 400.f;
		for (TActorIterator<AMuseumDoor> It(World); It; ++It)
		{
			const float D = FVector::Dist(It->UsePoint->GetComponentLocation(), P->GetActorLocation());
			if (It->bNeedsCode && D < BestD)
			{
				Best = *It;
				BestD = D;
			}
		}
		if (Best)
		{
			Best->EnterCode(Args[0]);
		}
	}));
