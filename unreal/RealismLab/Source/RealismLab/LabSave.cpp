#include "LabSave.h"

#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "Kismet/GameplayStatics.h"
#include "LabHeist.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"

namespace
{
	// Pieter is the man Rafi calls Kevin, Ravi became Marlon (too close to a real name); the files keep their name
	const FLabCharacter LabCast[] = {
		{TEXT("Pieter"), TEXT("Kevin")}, {TEXT("Dennis"), TEXT("Dennis")}, {TEXT("Milan"), TEXT("Milan")}, {TEXT("Jayden"), TEXT("Jayden")},
		{TEXT("Tarik"), TEXT("Tarik")}, {TEXT("Bo"), TEXT("Bo")}, {TEXT("Ravi"), TEXT("Marlon")}, {TEXT("Anne"), TEXT("Anne")},
		{TEXT("Naomi"), TEXT("Naomi")}, {TEXT("Yara"), TEXT("Yara")}, {TEXT("Femke"), TEXT("Femke")}, {TEXT("Esra"), TEXT("Esra")},
		{TEXT("Mei"), TEXT("Mei")}, {TEXT("Dewi"), TEXT("Dewi")}};

	FString SlotOf(const ULabSave* S) { return TEXT("World_") + S->World.ToString(EGuidFormats::Digits); }
}

ULabSaves* ULabSaves::Get(const UObject* Context)
{
	const UWorld* W = Context ? Context->GetWorld() : nullptr;
	return W && W->GetGameInstance() ? W->GetGameInstance()->GetSubsystem<ULabSaves>() : nullptr;
}

TConstArrayView<FLabCharacter> ULabSaves::Characters() { return LabCast; }

const FLabCharacter* ULabSaves::Find(const FString& Key)
{
	return Characters().FindByPredicate([&](const FLabCharacter& C) { return Key == C.Key; });
}

TArray<const FLabCharacter*> ULabSaves::Playable()
{
	TArray<const FLabCharacter*> Out;
	for (const FLabCharacter& C : Characters())
	{
		if (FPackageName::DoesPackageExist(FString::Printf(TEXT("/Game/MetaHumans/%s_Heist/BP_%s_Heist"), C.Key, C.Key)))
		{
			Out.Add(&C);
		}
	}
	return Out;
}

FString ULabSaves::Euro(int32 Amount) { return TEXT("€ ") + FString::FormatAsNumber(Amount).Replace(TEXT(","), TEXT(".")); }

void ULabSaves::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	const TCHAR* Line = FCommandLine::Get();
	bTest = (FParse::Param(Line, TEXT("LabNoMenu")) || FCString::Strifind(Line, TEXT("-LabShot="))) && !FParse::Param(Line, TEXT("LabSave"));
	TArray<FString> Files;
	IFileManager::Get().FindFiles(Files, *(FPaths::ProjectSavedDir() / TEXT("SaveGames/World_*.sav")), true, false);
	for (const FString& File : Files)
	{
		ULabSave* S = Cast<ULabSave>(UGameplayStatics::LoadGameFromSlot(FPaths::GetBaseFilename(File), 0));
		if (S && S->World.IsValid())
		{
			Saves.Add(S);
		}
		else
		{
			UE_LOG(LogTemp, Error, TEXT("[save] %s cannot be read; left where it is"), *File);
		}
	}
	if (!bTest)
	{
		MoveOldProgress();
	}
	// a crash costs at most a minute of playing time
	Auto = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this](float) { Write(); return true; }), 60.f);
}

void ULabSaves::Deinitialize()
{
	FTSTicker::GetCoreTicker().RemoveTicker(Auto);
	Leave();
	Super::Deinitialize();
}

void ULabSaves::MoveOldProgress()
{
	bool bMoved = false;
	int32 Saldo = 0;
	GConfig->GetBool(TEXT("LabMenu"), TEXT("ProgressMoved"), bMoved, GGameUserSettingsIni);
	if (bMoved || !GConfig->GetInt(TEXT("LabSaldo"), TEXT("Saldo"), Saldo, GGameUserSettingsIni))
	{
		return;
	}
	ULabSave* S = NewWorld();
	S->Saldo = Saldo;
	GConfig->GetInt(TEXT("LabSaldo"), TEXT("Spullen"), S->Owned, GGameUserSettingsIni);
	GConfig->GetInt(TEXT("LabUiterlijk"), TEXT("Kapsel"), S->Cut, GGameUserSettingsIni);
	GConfig->GetInt(TEXT("LabUiterlijk"), TEXT("Kleur"), S->Colour, GGameUserSettingsIni);
	GConfig->GetInt(TEXT("LabUiterlijk"), TEXT("Kleding"), S->Outfit, GGameUserSettingsIni);
	S->Played = FDateTime::Now();
	if (UGameplayStatics::SaveGameToSlot(S, SlotOf(S), 0))      // the old values stay in the ini; only never moved twice
	{
		Saves.Add(S);
		GConfig->SetBool(TEXT("LabMenu"), TEXT("ProgressMoved"), true, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
		UE_LOG(LogTemp, Display, TEXT("[save] the progress so far is now %s: EUR %d, things %d"), *S->Title, S->Saldo, S->Owned);
	}
}

TArray<ULabSave*> ULabSaves::MyWorlds() const
{
	TArray<ULabSave*> Out;
	for (ULabSave* S : Saves)
	{
		if (S->bMine)
		{
			Out.Add(S);
		}
	}
	Out.Sort([](const ULabSave& A, const ULabSave& B) { return A.Played > B.Played; });
	return Out;
}

ULabSave* ULabSaves::FindWorld(const FGuid& World) const
{
	const TObjectPtr<ULabSave>* S = Saves.FindByPredicate([&](const TObjectPtr<ULabSave>& X) { return X->World == World; });
	return S ? S->Get() : nullptr;
}

ULabSave* ULabSaves::NewWorld()
{
	int32 Last = 0;
	for (const ULabSave* S : Saves)
	{
		FString No;
		if (S->bMine && S->Title.Split(TEXT(" "), nullptr, &No))
		{
			Last = FMath::Max(Last, FCString::Atoi(*No));
		}
	}
	ULabSave* S = NewObject<ULabSave>(this);
	S->World = FGuid::NewGuid();
	S->Title = FString::Printf(TEXT("World %d"), Last + 1);
	return S;
}

void ULabSaves::Delete(ULabSave* S)
{
	if (S && S != Current && UGameplayStatics::DeleteGameInSlot(SlotOf(S), 0))
	{
		Saves.Remove(S);
	}
}

void ULabSaves::Play(ULabSave* S)
{
	Current = S;
	Since = FPlatformTime::Seconds();
	Saves.AddUnique(S);
	Write();
}

ULabSave* ULabSaves::TestWorld()
{
	if (!Current)
	{
		FString Body = TEXT("Pieter_Heist");
		FParse::Value(FCommandLine::Get(), TEXT("LabBody="), Body);
		Current = NewWorld();
		Current->Character = Body.Left(Body.Find(TEXT("_")));
	}
	return Current;
}

ULabSave* ULabSaves::HostWorld()
{
	if (bTest)
	{
		return TestWorld();
	}
	if (!Current)
	{
		const TArray<ULabSave*> Mine = MyWorlds();
		Play(Mine.Num() ? Mine[0] : NewWorld());
	}
	return Current;
}

ULabSave* ULabSaves::Enter(const FGuid& World, const FString& Title)
{
	if (bTest)
	{
		return TestWorld();
	}
	if (!Current || Current->World != World)
	{
		Leave();
		ULabSave* S = FindWorld(World);
		if (!S)
		{
			S = NewObject<ULabSave>(this);
			S->World = World;
			S->bMine = false;
		}
		// on the disk only once he has chosen: who leaves at the choice was never here
		Current = S;
		Since = FPlatformTime::Seconds();
		S->Title = Title;
	}
	return Current;
}

void ULabSaves::Write()
{
	if (!Current || bTest || Current->Character.IsEmpty())
	{
		return;
	}
	const double Now = FPlatformTime::Seconds();
	Current->Seconds += Now - Since;
	Since = Now;
	Current->Played = FDateTime::Now();
	const ALabHeistState* H = Current->bMine ? ALabHeistState::Get(GetWorld()) : nullptr;
	Current->Hour = H ? H->Hour : Current->Hour;
	Saves.AddUnique(Current);
	if (!UGameplayStatics::SaveGameToSlot(Current, SlotOf(Current), 0))
	{
		UE_LOG(LogTemp, Error, TEXT("[save] %s could not be written"), *Current->Title);
	}
}

void ULabSaves::Leave()
{
	Write();
	Current = nullptr;
}

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLabSaveTest, "Lab.Save", EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)
bool FLabSaveTest::RunTest(const FString&)
{
	ULabSave* A = NewObject<ULabSave>();
	A->World = FGuid::NewGuid();
	A->Character = TEXT("Anne");
	A->Saldo = 1080;
	A->Outfit = 3;
	TArray<uint8> Data;
	TestTrue(TEXT("written"), UGameplayStatics::SaveGameToMemory(A, Data));
	const ULabSave* B = Cast<ULabSave>(UGameplayStatics::LoadGameFromMemory(Data));
	TestTrue(TEXT("comes back the same"), B && B->World == A->World && B->Character == A->Character && B->Saldo == 1080 && B->Outfit == 3 && B->bMine);
	TestTrue(TEXT("known character"), ULabSaves::Find(TEXT("Anne")) != nullptr);
	TestTrue(TEXT("unknown character refused"), !ULabSaves::Find(TEXT("../x")) && !ULabSaves::Find(FString()));
	TestEqual(TEXT("money"), ULabSaves::Euro(1080), FString(TEXT("€ 1.080")));
	return true;
}
#endif
