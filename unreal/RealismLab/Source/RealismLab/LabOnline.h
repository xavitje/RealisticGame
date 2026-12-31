#pragma once

#include "OnlineSessionSettings.h"
#include "Interfaces/OnlineSessionInterface.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "LabOnline.generated.h"

struct FLabFriendGame
{
	FString Friend;
	FString World;
	FGuid Id;
	int32 Players = 0;
	int32 Max = 0;
	FOnlineSessionSearchResult Result;
};

/**
 * Rafi 31-12: joining goes through Steam, never an IP address. A world you play is open to your Steam friends (a friends-only
 * Steam lobby); the join screen lists the friends who are playing. Also "Join game" and invitations in Steam itself.
 * Without Steam (or with -nosteam) everybody plays alone, and tests join with an address on the command line.
 */
UCLASS()
class REALISMLAB_API ULabOnline : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	static constexpr int32 MaxPlayers = 4;
	static ULabOnline* Get(const UObject* Context);

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	bool HasSteam() const;
	/** Opens the world this machine is running for friends. */
	void Host(const FGuid& World, const FString& Title);
	/** Out of the Steam lobby. */
	void Leave() { LeaveThen([]() {}); }
	/** Fills Games, one friend after the other. */
	void Search();
	bool IsSearching() const { return bSearching; }
	void Join(const FLabFriendGame& Game);

	TArray<FLabFriendGame> Games;
	/** Why the last game ended or could not be joined; the start screen shows it. */
	FString Trouble;
	FSimpleMulticastDelegate OnChanged;

private:
	IOnlineSessionPtr Sessions() const;
	void LeaveThen(TFunction<void()> Then);
	void NextFriend();
	bool Read(const FOnlineSessionSearchResult& R, const FString& Friend, FLabFriendGame& Out) const;
	void Failed(const FString& Why);

	struct FFriendId { FUniqueNetIdPtr Id; FString Name; };
	TArray<FFriendId> ToAsk;
	bool bSearching = false;
	FDelegateHandle InviteHandle, NetHandle, TravelHandle, CreateHandle, FindHandle, JoinHandle, DestroyHandle;
};
