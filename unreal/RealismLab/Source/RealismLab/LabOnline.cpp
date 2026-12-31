#include "LabOnline.h"

#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Interfaces/OnlineFriendsInterface.h"
#include "Interfaces/OnlineIdentityInterface.h"
#include "Interfaces/OnlinePresenceInterface.h"
#include "LabSettings.h"
#include "LabStart.h"
#include "OnlineSubsystem.h"
#include "OnlineSubsystemNames.h"
#include "OnlineSubsystemUtils.h"

namespace
{
	// with Valve's shared test app id every other game in development shows up as well: ours carry this mark
	const FName KeyGame(TEXT("LABGAME")), KeyWorld(TEXT("LABWORLD")), KeyTitle(TEXT("LABTITLE"));
	const FString GameMark(TEXT("TheLongWayOut"));
}

ULabOnline* ULabOnline::Get(const UObject* Context)
{
	const UWorld* W = Context ? Context->GetWorld() : nullptr;
	return W && W->GetGameInstance() ? W->GetGameInstance()->GetSubsystem<ULabOnline>() : nullptr;
}

IOnlineSessionPtr ULabOnline::Sessions() const
{
	const IOnlineSubsystem* S = Online::GetSubsystem(GetWorld());
	return S && S->GetSubsystemName() == STEAM_SUBSYSTEM ? S->GetSessionInterface() : nullptr;
}

bool ULabOnline::HasSteam() const { return Sessions().IsValid(); }

void ULabOnline::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	if (GEngine)
	{
		NetHandle = GEngine->OnNetworkFailure().AddWeakLambda(this, [this](UWorld* W, UNetDriver*, ENetworkFailure::Type Type, const FString& Why)
		{
			UE_LOG(LogTemp, Warning, TEXT("[online] network failure %s: %s"), ENetworkFailure::ToString(Type), *Why);
			if (!W || W->GetNetMode() == NM_Client || Type == ENetworkFailure::PendingConnectionFailure)      // a host does not lose his world when a friend drops out
			{
				Failed(FLabSettings::L(TEXT("The connection with your friend's game was lost."), TEXT("De verbinding met het spel van je vriend is weggevallen.")));
			}
		});
		TravelHandle = GEngine->OnTravelFailure().AddWeakLambda(this, [this](UWorld*, ETravelFailure::Type Type, const FString& Why)
		{
			UE_LOG(LogTemp, Warning, TEXT("[online] travel failure %s: %s"), ETravelFailure::ToString(Type), *Why);
			Failed(FLabSettings::L(TEXT("The game could not be opened."), TEXT("Het spel kon niet worden geopend.")));
		});
	}
	if (IOnlineSessionPtr S = Sessions())
	{
		// "Join game" on a friend, or an accepted invitation, in Steam itself
		InviteHandle = S->AddOnSessionUserInviteAcceptedDelegate_Handle(FOnSessionUserInviteAcceptedDelegate::CreateWeakLambda(this,
			[this](bool bOk, int32, FUniqueNetIdPtr, const FOnlineSessionSearchResult& R)
			{
				FLabFriendGame G;
				if (bOk && Read(R, R.Session.OwningUserName, G))
				{
					Join(G);
				}
			}));
	}
	UE_LOG(LogTemp, Display, TEXT("[online] Steam %s"), HasSteam() ? TEXT("is there") : TEXT("is not running: playing alone"));
}

void ULabOnline::Deinitialize()
{
	if (GEngine)
	{
		GEngine->OnNetworkFailure().Remove(NetHandle);
		GEngine->OnTravelFailure().Remove(TravelHandle);
	}
	if (IOnlineSessionPtr S = Sessions())
	{
		S->ClearOnSessionUserInviteAcceptedDelegate_Handle(InviteHandle);
		if (S->GetNamedSession(NAME_GameSession))
		{
			S->DestroySession(NAME_GameSession);
		}
	}
	Super::Deinitialize();
}

void ULabOnline::Failed(const FString& Why)
{
	Trouble = Why;
	OnChanged.Broadcast();
}

void ULabOnline::LeaveThen(TFunction<void()> Then)
{
	IOnlineSessionPtr S = Sessions();
	if (!S || !S->GetNamedSession(NAME_GameSession))
	{
		Then();
		return;
	}
	S->ClearOnDestroySessionCompleteDelegate_Handle(DestroyHandle);
	DestroyHandle = S->AddOnDestroySessionCompleteDelegate_Handle(FOnDestroySessionCompleteDelegate::CreateWeakLambda(this, [this, Then](FName, bool)
	{
		const TFunction<void()> Do = Then;             // clearing the delegate frees this lambda
		if (IOnlineSessionPtr T = Sessions())
		{
			T->ClearOnDestroySessionCompleteDelegate_Handle(DestroyHandle);
		}
		Do();
	}));
	S->DestroySession(NAME_GameSession);
}

void ULabOnline::Host(const FGuid& World, const FString& Title)
{
	if (!HasSteam())
	{
		return;
	}
	LeaveThen([this, World, Title]()
	{
		IOnlineSessionPtr S = Sessions();
		if (!S)
		{
			return;
		}
		FOnlineSessionSettings Set;
		Set.NumPublicConnections = MaxPlayers;
		Set.bShouldAdvertise = true;
		Set.bAllowJoinInProgress = true;
		Set.bAllowInvites = true;
		Set.bUsesPresence = true;
		Set.bUseLobbiesIfAvailable = true;
		Set.bAllowJoinViaPresence = true;
		Set.bAllowJoinViaPresenceFriendsOnly = true;       // strangers never see it
		Set.Set(KeyGame, GameMark, EOnlineDataAdvertisementType::ViaOnlineService);
		Set.Set(KeyWorld, World.ToString(), EOnlineDataAdvertisementType::ViaOnlineService);
		Set.Set(KeyTitle, Title, EOnlineDataAdvertisementType::ViaOnlineService);
		S->ClearOnCreateSessionCompleteDelegate_Handle(CreateHandle);
		CreateHandle = S->AddOnCreateSessionCompleteDelegate_Handle(FOnCreateSessionCompleteDelegate::CreateWeakLambda(this, [this](FName Name, bool bOk)
		{
			UE_LOG(LogTemp, Display, TEXT("[online] open for friends: %d"), bOk);
			if (IOnlineSessionPtr T = Sessions(); T && bOk)
			{
				T->StartSession(Name);
			}
		}));
		S->CreateSession(0, NAME_GameSession, Set);
	});
}

bool ULabOnline::Read(const FOnlineSessionSearchResult& R, const FString& Friend, FLabFriendGame& Out) const
{
	FString Game, World;
	if (!R.IsValid() || !R.Session.SessionSettings.Get(KeyGame, Game) || Game != GameMark
		|| !R.Session.SessionSettings.Get(KeyWorld, World) || !FGuid::Parse(World, Out.Id))
	{
		return false;
	}
	R.Session.SessionSettings.Get(KeyTitle, Out.World);
	Out.World = Out.World.Left(40);      // another machine wrote it
	Out.Friend = Friend;
	Out.Max = R.Session.SessionSettings.NumPublicConnections;
	Out.Players = FMath::Max(1, Out.Max - R.Session.NumOpenPublicConnections);
	Out.Result = R;
	// a lobby that was found does not say it is one, and joining then fails (UE 5.5 and later)
	Out.Result.Session.SessionSettings.bUsesPresence = true;
	Out.Result.Session.SessionSettings.bUseLobbiesIfAvailable = true;
	return true;
}

void ULabOnline::Search()
{
	const IOnlineSubsystem* Sub = Online::GetSubsystem(GetWorld());
	IOnlineFriendsPtr F = HasSteam() ? Sub->GetFriendsInterface() : nullptr;
	if (!F || bSearching)
	{
		return;
	}
	bSearching = true;
	const FString List = EFriendsLists::ToString(EFriendsLists::Default);
	const bool bAsked = F->ReadFriendsList(0, List, FOnReadFriendsListComplete::CreateWeakLambda(this, [this, List](int32, bool bOk, const FString&, const FString&)
	{
		const IOnlineSubsystem* S = Online::GetSubsystem(GetWorld());
		IOnlineFriendsPtr G = S ? S->GetFriendsInterface() : nullptr;
		TArray<TSharedRef<FOnlineFriend>> Friends;
		ToAsk.Reset();
		Games.Reset();
		if (bOk && G && G->GetFriendsList(0, List, Friends))
		{
			for (const TSharedRef<FOnlineFriend>& X : Friends)
			{
				if (X->GetPresence().bIsPlayingThisGame)
				{
					ToAsk.Add({X->GetUserId(), X->GetDisplayName()});
				}
			}
		}
		NextFriend();
	}));
	if (!bAsked)
	{
		bSearching = false;
	}
	OnChanged.Broadcast();
}

void ULabOnline::NextFriend()
{
	IOnlineSessionPtr S = Sessions();
	if (S)
	{
		S->ClearOnFindFriendSessionCompleteDelegate_Handle(0, FindHandle);
	}
	if (!S || !ToAsk.Num())
	{
		bSearching = false;
		OnChanged.Broadcast();
		return;
	}
	const FFriendId Friend = ToAsk.Pop();
	// Steam answers one of these at a time
	FindHandle = S->AddOnFindFriendSessionCompleteDelegate_Handle(0, FOnFindFriendSessionCompleteDelegate::CreateWeakLambda(this,
		[this, Name = Friend.Name](int32, bool bOk, const TArray<FOnlineSessionSearchResult>& Found)
		{
			FLabFriendGame G;
			// two friends in one world are one line
			if (bOk && Found.Num() && Read(Found[0], Name, G) && !Games.ContainsByPredicate([&](const FLabFriendGame& X) { return X.Id == G.Id; }))
			{
				Games.Add(G);
			}
			// a tick later: this lambda is freed by the next question
			FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this](float) { NextFriend(); return false; }));
		}));
	S->FindFriendSession(0, *Friend.Id);
}

void ULabOnline::Join(const FLabFriendGame& Game)
{
	LeaveThen([this, Game]()
	{
		IOnlineSessionPtr S = Sessions();
		if (!S)
		{
			return;
		}
		S->ClearOnJoinSessionCompleteDelegate_Handle(JoinHandle);
		JoinHandle = S->AddOnJoinSessionCompleteDelegate_Handle(FOnJoinSessionCompleteDelegate::CreateWeakLambda(this,
			[this, Title = Game.World](FName Name, EOnJoinSessionCompleteResult::Type Result)
			{
				FString Url;
				IOnlineSessionPtr T = Sessions();
				APlayerController* PC = GetGameInstance()->GetFirstLocalPlayerController();
				if (Result == EOnJoinSessionCompleteResult::Success && T && PC && T->GetResolvedConnectString(Name, Url))
				{
					LabLoading::Next(Title);
					PC->ClientTravel(Url, TRAVEL_Absolute);
					return;
				}
				UE_LOG(LogTemp, Warning, TEXT("[online] join: %s"), LexToString(Result));
				Failed(Result == EOnJoinSessionCompleteResult::SessionIsFull
					? FLabSettings::L(TEXT("That game is full (4 players)."), TEXT("Dat spel is vol (4 spelers)."))
					: FLabSettings::L(TEXT("Your friend's game could not be joined."), TEXT("Meedoen met het spel van je vriend lukte niet.")));
			}));
		if (!S->JoinSession(0, NAME_GameSession, Game.Result))
		{
			Failed(FLabSettings::L(TEXT("Your friend's game could not be joined."), TEXT("Meedoen met het spel van je vriend lukte niet.")));
		}
	});
}
