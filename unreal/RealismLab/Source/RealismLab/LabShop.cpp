#include "LabShop.h"

#include "Algo/IndexOf.h"
#include "AIController.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameModeBase.h"
#include "LabCar.h"
#include "LabCombatComponent.h"
#include "LabHeist.h"
#include "LabPlayerComponent.h"
#include "LabSettings.h"
#include "Net/UnrealNetwork.h"

namespace
{
	const FLabFood Foods[] = {      // saved nowhere, sent as an index: any order
		{TEXT("appels"), TEXT("apple"), TEXT("appel"), 1, 8.f},
		{TEXT("bananen"), TEXT("banana"), TEXT("banaan"), 1, 10.f},
		{TEXT("peren"), TEXT("pear"), TEXT("peer"), 1, 8.f},
		{TEXT("kiwis"), TEXT("kiwi"), TEXT("kiwi"), 1, 6.f},
		{TEXT("avocados"), TEXT("avocado"), TEXT("avocado"), 2, 12.f},
		{TEXT("granaatappels"), TEXT("pomegranate"), TEXT("granaatappel"), 2, 12.f},
		{TEXT("croissants"), TEXT("croissant"), TEXT("croissant"), 2, 15.f},
		{TEXT("broodjes"), TEXT("bread rolls"), TEXT("broodjes"), 2, 20.f},
		{TEXT("taart"), TEXT("carrot cake"), TEXT("worteltaart"), 5, 35.f},
		{TEXT("aardbeientaart"), TEXT("strawberry cake"), TEXT("aardbeientaart"), 6, 40.f},
		{TEXT("melk"), TEXT("milk"), TEXT("melk"), 2, 15.f},
		{TEXT("melk_b"), TEXT("semi-skimmed milk"), TEXT("halfvolle melk"), 2, 15.f},
		{TEXT("melk_c"), TEXT("buttermilk"), TEXT("karnemelk"), 2, 15.f},
		{TEXT("bonen"), TEXT("baked beans"), TEXT("bonen in tomatensaus"), 2, 22.f},
		{TEXT("bonen_b"), TEXT("spicy beans"), TEXT("pittige bonen"), 2, 22.f},
		{TEXT("sardines"), TEXT("sardines"), TEXT("sardientjes"), 3, 25.f},
		{TEXT("vis"), TEXT("tinned fish"), TEXT("vis in blik"), 3, 25.f},
		{TEXT("chips_a"), TEXT("salted crisps"), TEXT("chips naturel"), 2, 14.f},
		{TEXT("chips_b"), TEXT("paprika crisps"), TEXT("chips paprika"), 2, 14.f},
		{TEXT("chips_c"), TEXT("onion crisps"), TEXT("chips ui"), 2, 14.f},
		{TEXT("cola"), TEXT("cola"), TEXT("cola"), 2, 10.f},
		{TEXT("sinas"), TEXT("orange soda"), TEXT("sinas"), 2, 10.f},
		{TEXT("limo"), TEXT("lime soda"), TEXT("limoenlimonade"), 2, 10.f},
		{TEXT("water"), TEXT("water"), TEXT("water"), 1, 8.f},
		{TEXT("kaas"), TEXT("cheese"), TEXT("kaas"), 5, 30.f},
		{TEXT("kaas_rood"), TEXT("red-wax cheese"), TEXT("kaas met rode korst"), 5, 30.f},
		{TEXT("yoghurt"), TEXT("kiwi yoghurt"), TEXT("kiwiyoghurt"), 2, 16.f},
		{TEXT("yoghurt_b"), TEXT("banana yoghurt"), TEXT("bananenyoghurt"), 2, 16.f},
		{TEXT("chocolade"), TEXT("dark chocolate"), TEXT("pure chocolade"), 2, 18.f},
		{TEXT("chocolade_b"), TEXT("milk chocolate"), TEXT("melkchocolade"), 2, 18.f},
		{TEXT("appelmoes"), TEXT("apple sauce"), TEXT("appelmoes"), 2, 15.f},
		// ordered at the counter of the snack bar and the restaurant ("eten" in their json), no shelf metre
		{TEXT("friet_groot"), TEXT("large fries"), TEXT("friet groot"), 4, 30.f},
		{TEXT("frikandel"), TEXT("frikandel"), TEXT("frikandel"), 2, 20.f},
		{TEXT("kroket"), TEXT("croquette"), TEXT("kroket"), 2, 20.f},
		{TEXT("kaassouffle"), TEXT("cheese souffle"), TEXT("kaassouffl\u00e9"), 3, 22.f},
		{TEXT("hamburger"), TEXT("hamburger"), TEXT("hamburger"), 5, 40.f},
		{TEXT("uiensoep"), TEXT("onion soup"), TEXT("uiensoep"), 8, 40.f},
		{TEXT("mosselen"), TEXT("mussels"), TEXT("mosselen"), 22, 80.f},
		{TEXT("biefstuk"), TEXT("steak"), TEXT("biefstuk"), 26, 100.f},
		{TEXT("zalm"), TEXT("salmon"), TEXT("zalm"), 24, 90.f},
		{TEXT("appeltaart"), TEXT("apple pie"), TEXT("appeltaart"), 7, 35.f},
	};
	constexpr float HandsUpTime = 2.5f, EmptyTime = 6.f, LostAim = 4.f, AimRange = 900.f;
	constexpr float LiveNear = 12000.f, LiveFar = 18000.f;      // the cashier exists while a player is this near

	// Rafi 25-12: barber and clothing shop you can really use; 31-12: choose from a list, real haircuts
	const FLabLook OutfitList[] = {      // saved as an index ([LabUiterlijk]): add at the end
		{TEXT("Heist"), TEXT("Black work clothes"), TEXT("Zwarte werkkleding"), 80},
		{TEXT("Missie"), TEXT("Mission clothes"), TEXT("Missiekleding"), 120},
		{TEXT("Undercover"), TEXT("Everyday clothes"), TEXT("Gewone kleren"), 95},
		{TEXT("Leer"), TEXT("Brown jacket and boots"), TEXT("Bruine jas en laarzen"), 180},
		{TEXT("Zomer"), TEXT("Summer clothes"), TEXT("Zomerkleding"), 65},
		{TEXT("Groen"), TEXT("Green T-shirt"), TEXT("Groen T-shirt"), 60},
		{TEXT("Sport"), TEXT("Yellow sports jacket"), TEXT("Geel sportjack"), 140},
		{TEXT("Ruit"), TEXT("Checked shirt and jeans"), TEXT("Geruit overhemd en jeans"), 110},
		{TEXT("Werk"), TEXT("Rolled sleeves, work trousers"), TEXT("Opgerolde mouwen, werkbroek"), 90},
		{TEXT("Tshirt"), TEXT("Black T-shirt and jeans"), TEXT("Zwart T-shirt en jeans"), 75},
		{TEXT("Training"), TEXT("Tracksuit bottoms"), TEXT("Trainingsbroek"), 55},
		{TEXT("Oranje"), TEXT("Orange work shirt"), TEXT("Oranje werkshirt"), 85},
		{TEXT("Donker"), TEXT("Dark shirt and black jeans"), TEXT("Donker overhemd, zwarte jeans"), 120},
	};
	constexpr int32 CutPrice = 28, DyePrice = 40;      // Rafi 31-12: you pay for the cutting, whichever haircut it becomes
	const FLabLook CutList[] = {         // saved as an index: add at the end
		{TEXT("eigen"), TEXT("Your own hair"), TEXT("Je eigen haar"), CutPrice},
		{TEXT("kaal"), TEXT("Shaved"), TEXT("Kaalgeschoren"), CutPrice},
		{TEXT("buzzcut"), TEXT("Buzz cut"), TEXT("Gemillimeterd"), CutPrice},
		{TEXT("krullen_fade"), TEXT("Short with a fade"), TEXT("Kort, opgeschoren zijkant"), CutPrice},
		{TEXT("lok"), TEXT("Side-swept fringe"), TEXT("Lok opzij"), CutPrice},
		{TEXT("laagjes"), TEXT("Layered, half long"), TEXT("Halflang in laagjes"), CutPrice},
		{TEXT("bob"), TEXT("Short bob"), TEXT("Korte bob"), CutPrice},
		{TEXT("kroes"), TEXT("Short coils"), TEXT("Kort kroeshaar"), CutPrice},
		{TEXT("staart"), TEXT("Low ponytail"), TEXT("Lage staart"), CutPrice},
		{TEXT("vlechten"), TEXT("Braids, pinned up"), TEXT("Opgestoken vlechten"), CutPrice},
	};
	const FLabLook ColourList[] = {      // saved as an index: add at the end
		{TEXT("eigen"), TEXT("Your own colour"), TEXT("Je eigen kleur"), DyePrice},
		{TEXT("blond"), TEXT("Blond"), TEXT("Blond"), DyePrice, FVector(0.28, 0.4, 0.)},
		{TEXT("bruin"), TEXT("Dark brown"), TEXT("Donkerbruin"), DyePrice, FVector(0.72, 0.3, 0.)},
		{TEXT("zwart"), TEXT("Black"), TEXT("Zwart"), DyePrice, FVector(1., 0., 0.)},
		{TEXT("rood"), TEXT("Red"), TEXT("Rood"), DyePrice, FVector(0.65, 1., 0.)},
		{TEXT("grijs"), TEXT("Grey"), TEXT("Grijs"), DyePrice, FVector(0.6, 0., 0.85)},
	};

	FString LookText(FName Service)
	{
		return Service == TEXT("hair") ? FLabSettings::L(TEXT("choose a haircut"), TEXT("kapsel kiezen")) : FLabSettings::L(TEXT("choose clothes"), TEXT("kleren kiezen"));
	}

	FString Eur(int32 N) { return TEXT("€ ") + FString::FromInt(N); }

	bool Standing(const APawn* P)
	{
		const ULabCombatComponent* K = P ? P->FindComponentByClass<ULabCombatComponent>() : nullptr;
		return K && !K->IsDown();
	}

	int32 Cost(const TArray<uint8>& Basket)
	{
		int32 Sum = 0;
		for (const uint8 F : Basket)
		{
			Sum += ALabShop::Food(F).Price;
		}
		return Sum;
	}
}

const FLabFood& ALabShop::Food(int32 Index) { return Foods[FMath::Clamp(Index, 0, (int32)UE_ARRAY_COUNT(Foods) - 1)]; }

ALabShop::ALabShop()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	bReplicates = true;
}

void ALabShop::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALabShop, Till);
	DOREPLIFETIME(ALabShop, Clerk);
}

bool ALabShop::Inside(const FVector& At, float Margin) const
{
	const FVector P = GetActorTransform().InverseTransformPositionNoScale(At);
	return FMath::Abs(P.X) < Size.X * 0.5f + Margin && FMath::Abs(P.Y) < Size.Y * 0.5f + Margin && FMath::Abs(P.Z) < 400.f;
}

bool ALabShop::AtCounter(const APawn* P) const { return P && FVector::Dist2D(P->GetActorLocation(), CustomerAt) < 170.f; }

bool ALabShop::Serves() const { return Standing(Clerk) && (Till == ELabTill::Open || Till == ELabTill::Robbed); }

int32 ALabShop::FoodInView(const ULabPlayerComponent* L) const
{
	const APawn* P = Cast<APawn>(L->GetOwner());
	if (!P)
	{
		return INDEX_NONE;
	}
	const FVector Eye = P->GetPawnViewLocation(), Look = P->GetBaseAimRotation().Vector();
	float Best = 0.6f;               // wide: in third person the camera looks from beside him
	int32 At = INDEX_NONE;
	for (int32 i = 0; i < ShelfAt.Num() && i < ShelfFood.Num(); ++i)
	{
		const FVector To = ShelfAt[i] - Eye;
		const float Dot = FVector::DotProduct(To.GetSafeNormal(), Look);
		if (Dot > Best && To.Size2D() < 170.f)
		{
			Best = Dot;
			At = i;
		}
	}
	return At == INDEX_NONE ? INDEX_NONE : (int32)Algo::IndexOfByPredicate(Foods, [&](const FLabFood& F) { return ShelfFood[At] == F.Mesh; });
}

static ALabShop* ShopOf(const ULabPlayerComponent* L)
{
	ALabShop* Best = nullptr;
	for (TActorIterator<ALabShop> It(L->GetWorld()); It; ++It)
	{
		if (!It->Inside(L->GetOwner()->GetActorLocation()))
		{
			continue;
		}
		if (It->AtCounter(Cast<APawn>(L->GetOwner())))
		{
			return *It;               // of two checkouts the one he stands at
		}
		Best = !Best || It->ShelfAt.Num() > Best->ShelfAt.Num() ? *It : Best;      // away from them the one that has the shelves
	}
	return Best;
}

FString ALabShop::Prompt(const ULabPlayerComponent* L)
{
	const ALabShop* S = ShopOf(L);
	if (!S)
	{
		return FString();
	}
	const FString E = FLabSettings::KeyText(FLabSettings::Key(TEXT("k_use"))) + TEXT(": ");
	if (S->AtCounter(Cast<APawn>(L->GetOwner())) && L->Basket.Num() > 0)
	{
		return S->Serves() ? E + FLabSettings::L(TEXT("pay"), TEXT("betalen")) + FString::Printf(TEXT(" (%s)"), *Eur(Cost(L->Basket))) : FString();
	}
	if (const FName Look = LookService(L); !Look.IsNone())
	{
		return E + LookText(Look);
	}
	if (const int32 F = S->FoodInView(L); F != INDEX_NONE)
	{
		return L->Basket.Num() + L->Pocket.Num() >= MaxFood ? FLabSettings::L(TEXT("You cannot carry any more food"), TEXT("Je kunt niet meer eten meenemen"))
			: E + FLabSettings::L(*FString::Printf(TEXT("take %s (%s)"), Foods[F].En, *Eur(Foods[F].Price)), *FString::Printf(TEXT("%s pakken (%s)"), Foods[F].Nl, *Eur(Foods[F].Price)));
	}
	return FString();
}

bool ALabShop::Use(ULabPlayerComponent* L)
{
	ALabShop* S = ShopOf(L);
	ULabCombatComponent* K = L->GetOwner()->FindComponentByClass<ULabCombatComponent>();
	if (!S || !K)
	{
		return false;
	}
	if (S->AtCounter(Cast<APawn>(L->GetOwner())) && L->Basket.Num() > 0)
	{
		const int32 Sum = Cost(L->Basket);
		if (!S->Serves())
		{
			return true;
		}
		if (!L->Spend(Sum))
		{
			L->ClientNotice(FLabSettings::Both(TEXT("Not enough money"), TEXT("Te weinig geld")) + TEXT(": ") + Eur(Sum));
			return true;
		}
		L->Pocket.Append(L->Basket);
		L->Basket.Reset();
		K->MulticastSound((uint8)ELabMeleeSound::Scanner, S->TillAt);
		L->ClientNotice(FLabSettings::Both(TEXT("Paid"), TEXT("Betaald")) + TEXT(": ") + Eur(Sum) + TEXT(".  ")
			+ FLabSettings::Both(TEXT("Eat it to recover health:"), TEXT("Eet het op om gezondheid terug te krijgen:")) + TEXT(" ") + FLabSettings::KeyText(FLabSettings::Key(TEXT("k_eat"))));
		UE_LOG(LogTemp, Warning, TEXT("[shop] %s paid EUR %d"), *L->GetOwner()->GetName(), Sum);
		return true;
	}
	if (const int32 F = S->FoodInView(L); F != INDEX_NONE)
	{
		if (L->Basket.Num() + L->Pocket.Num() < MaxFood)
		{
			L->Basket.Add((uint8)F);
			UE_LOG(LogTemp, Warning, TEXT("[shop] %s took %s (%d in the basket)"), *L->GetOwner()->GetName(), Foods[F].En, L->Basket.Num());
		}
		return true;
	}
	return false;
}

TConstArrayView<FLabLook> ALabShop::Cuts() { return CutList; }
TConstArrayView<FLabLook> ALabShop::Colours() { return ColourList; }
TConstArrayView<FLabLook> ALabShop::Outfits() { return OutfitList; }

TSubclassOf<AActor> ALabShop::OutfitClass(const ULabPlayerComponent* L, int32 Outfit)
{
	FString Man = L->BodyClass ? L->BodyClass->GetName() : FString();         // BP_<name>_<outfit>_C
	if (!Outfits().IsValidIndex(Outfit) || !Man.RemoveFromStart(TEXT("BP_")))
	{
		return nullptr;
	}
	Man = Man.Left(Man.Find(TEXT("_"))) + TEXT("_") + OutfitList[Outfit].Key;
	return LoadClass<AActor>(nullptr, *FString::Printf(TEXT("/Game/MetaHumans/%s/BP_%s.BP_%s_C"), *Man, *Man, *Man));
}

FName ALabShop::LookService(const ULabPlayerComponent* L)
{
	const ALabShop* S = ShopOf(L);
	const bool bLook = S && (S->Service == TEXT("hair") || S->Service == TEXT("clothes"));
	return bLook && L->Basket.IsEmpty() && S->AtCounter(Cast<APawn>(L->GetOwner())) && S->Serves() ? S->Service : FName();
}

int32 ALabShop::LookPrice(const ULabPlayerComponent* L, int32 Cut, int32 Colour, int32 Outfit)
{
	return (Cut != L->Haircut ? CutList[Cut].Price : 0) + (Colour != L->HairColour ? ColourList[Colour].Price : 0) + (Outfit != L->Outfit ? OutfitList[Outfit].Price : 0);
}

void ALabShop::SellLook(ULabPlayerComponent* L, int32 Cut, int32 Colour, int32 Outfit)
{
	const FName Service = LookService(L);
	// the barber only cuts and dyes, the clothing shop only sells clothes
	if (Service.IsNone() || !Cuts().IsValidIndex(Cut) || !Colours().IsValidIndex(Colour) || !Outfits().IsValidIndex(Outfit)
		|| (Service == TEXT("hair") ? Outfit != L->Outfit : Cut != L->Haircut || Colour != L->HairColour))
	{
		return;
	}
	const int32 Sum = LookPrice(L, Cut, Colour, Outfit);
	if (Sum == 0)
	{
		return;                       // he looks like that already
	}
	APawn* P = Cast<APawn>(L->GetOwner());
	ALabHeistState* H = ALabHeistState::Get(L->GetWorld());
	if (H && !H->CanDisguise())
	{
		L->ClientNotice(FLabSettings::Both(TEXT("The police are watching you: lose them first"), TEXT("De politie ziet je: raak ze eerst kwijt")));
		return;
	}
	const TSubclassOf<AActor> Clothes = OutfitClass(L, Outfit);
	if (!Clothes)
	{
		UE_LOG(LogTemp, Warning, TEXT("[shop] no outfit %s for %s"), OutfitList[Outfit].Key, *GetNameSafe(L->BodyClass));
		return;
	}
	if (!L->Spend(Sum))
	{
		L->ClientNotice(FLabSettings::Both(TEXT("Not enough money"), TEXT("Te weinig geld")) + TEXT(": ") + Eur(Sum));
		return;
	}
	L->SetLook(Cut, Colour, Outfit);
	L->ClientSaveLook(Cut, Colour, Outfit);
	const bool bLost = H && H->Disguise(P);
	L->ClientNotice(FLabSettings::Both(TEXT("Paid"), TEXT("Betaald")) + TEXT(": ") + Eur(Sum)
		+ (bLost ? TEXT(".  ") + FLabSettings::Both(TEXT("The police no longer recognise you"), TEXT("De politie herkent je niet meer")) : FString()));
	UE_LOG(LogTemp, Warning, TEXT("[shop] %s bought %s, %s, %s for EUR %d, police lost him %d"), *P->GetName(), CutList[Cut].Key, ColourList[Colour].Key, OutfitList[Outfit].Key, Sum, bLost);
}

bool ALabShop::FloorAt(FHitResult& Hit) const
{
	return GetWorld()->LineTraceSingleByChannel(Hit, ClerkAt + FVector(0.f, 0.f, 60.f), ClerkAt - FVector(0.f, 0.f, 60.f), ECC_Visibility, FCollisionQueryParams(TEXT("LabClerkFloor"), false, Clerk));
}

void ALabShop::SpawnClerk()
{
	FHitResult Hit;
	const AGameModeBase* GM = GetWorld()->GetAuthGameMode();
	if (!GM || !GM->DefaultPawnClass || !FloorAt(Hit))
	{
		return;                       // the floor has not streamed in yet
	}
	const FTransform T((CustomerAt - ClerkAt).GetSafeNormal2D().Rotation(), Hit.ImpactPoint + FVector(0.f, 0.f, 92.f));
	APawn* P = GetWorld()->SpawnActorDeferred<APawn>(GM->DefaultPawnClass, T, this, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!P)
	{
		return;
	}
	P->AIControllerClass = AAIController::StaticClass();
	P->AutoPossessAI = EAutoPossessAI::Spawned;
	P->Tags.Add(TEXT("lab_clerk"));
	P->Tags.Add(FName(*(TEXT("lab_body:") + Body)));
	P->FinishSpawning(T);
	Clerk = P;
	bClerkDown = false;
	UE_LOG(LogTemp, Warning, TEXT("[shop] %s: cashier %s at %s"), *NameEn, *Body, *T.GetLocation().ToCompactString());
}

void ALabShop::Tell(const TArray<APawn*>& Players, const FString& Text) const
{
	for (APawn* P : Players)
	{
		if (Inside(P->GetActorLocation(), 1500.f))
		{
			P->FindComponentByClass<ULabPlayerComponent>()->ClientNotice(Text);
		}
	}
}

void ALabShop::SetTill(ELabTill To)
{
	if (Till == To)
	{
		return;
	}
	Till = To;
	Since = GetWorld()->GetTimeSeconds();
	if (ULabPlayerComponent* L = Clerk ? Clerk->FindComponentByClass<ULabPlayerComponent>() : nullptr)
	{
		L->SetClerkPose(To == ELabTill::HandsUp ? 1 : To == ELabTill::Emptying ? 2 : 0, TillAt);
	}
}

bool ALabShop::ClerkSees(const APawn* P, const TArray<APawn*>& Players) const
{
	if (!Serves() || Players.ContainsByPredicate([&](const APawn* O) { return O != P && AtCounter(O); }))
	{
		return false;                 // a friend at the counter keeps the cashier busy
	}
	FCollisionQueryParams Q(TEXT("LabClerk"), false, P);
	Q.AddIgnoredActor(Clerk);
	Q.AddIgnoredActor(P->FindComponentByClass<ULabPlayerComponent>()->GetBody());
	Q.AddIgnoredActor(Clerk->FindComponentByClass<ULabPlayerComponent>()->GetBody());
	FHitResult H;
	const FVector To = P->GetActorLocation() + FVector(0.f, 0.f, 25.f);
	const bool bWall = GetWorld()->LineTraceSingleByChannel(H, Clerk->GetPawnViewLocation(), To, ECC_Visibility, Q);
	return FVector::Dist(To, Clerk->GetActorLocation()) < 1800.f && (!bWall || FVector::Dist(H.ImpactPoint, To) < 100.f);
}

void ALabShop::TickThieves(const TArray<APawn*>& Players)
{
	ALabHeistState* HS = ALabHeistState::Get(GetWorld());
	for (APawn* P : Players)
	{
		const TObjectKey<APawn> Key(P);
		if (Inside(P->GetActorLocation()))
		{
			WasIn.Add(Key);
			continue;
		}
		if (!WasIn.Contains(Key) || Inside(P->GetActorLocation(), 60.f))
		{
			continue;
		}
		WasIn.Remove(Key);
		ULabPlayerComponent* L = P->FindComponentByClass<ULabPlayerComponent>();
		if (L->Basket.Num() == 0)
		{
			continue;
		}
		const int32 Sum = Cost(L->Basket);
		L->Pocket.Append(L->Basket);
		L->Basket.Reset();
		bool bSeen = false;
		for (TActorIterator<ALabShop> It(GetWorld()); It; ++It)
		{
			bSeen |= SameShop(*It) && It->ClerkSees(P, Players);      // any of its cashiers
		}
		UE_LOG(LogTemp, Warning, TEXT("[shop] %s stole food worth EUR %d, seen %d"), *P->GetName(), Sum, bSeen);
		if (!bSeen)
		{
			L->ClientNotice(FLabSettings::Both(TEXT("Nobody saw you take it"), TEXT("Niemand heeft je iets zien pakken")));
		}
		else if (HS && !HS->IsAlarm())
		{
			HS->RaiseAlarm(FLabSettings::Both(TEXT("The cashier saw you steal"), TEXT("De kassier zag je stelen")), this);
			HS->MarkSeen(P);
		}
	}
}

void ALabShop::TickRobbery(float DeltaSeconds, const TArray<APawn*>& Players)
{
	const float Now = GetWorld()->GetTimeSeconds();
	ALabHeistState* HS = ALabHeistState::Get(GetWorld());
	// who has a gun on the cashier
	for (APawn* P : Players)
	{
		const ULabPlayerComponent* L = P->FindComponentByClass<ULabPlayerComponent>();
		const FVector To = Clerk->GetActorLocation() - P->GetPawnViewLocation();
		if (Standing(P) && L->IsAiming() && (L->GetGearInHand() == 0 || L->GetGearInHand() == 1) && To.Size() < AimRange
			&& Inside(P->GetActorLocation(), 200.f) && FVector::DotProduct(To.GetSafeNormal2D(), P->GetBaseAimRotation().Vector().GetSafeNormal2D()) > 0.94f)
		{
			// two cashiers in one line (30-12: both tills emptied at once): only the one nearest to where the gun points
			const FVector2D Aim(P->GetBaseAimRotation().Vector().GetSafeNormal2D());
			const auto Off = [&](const APawn* C) { return FMath::Abs(FVector2D::CrossProduct(Aim, FVector2D(C->GetActorLocation() - P->GetPawnViewLocation()))); };
			bool bOther = false;
			for (TActorIterator<ALabShop> It(GetWorld()); It; ++It)
			{
				bOther |= *It != this && SameShop(*It) && Standing(It->Clerk) && FVector::DotProduct(It->Clerk->GetActorLocation() - P->GetPawnViewLocation(), FVector(Aim, 0.f)) > 0.f
					&& Off(It->Clerk) < Off(Clerk);
			}
			if (bOther)
			{
				continue;
			}
			Robber = P;
			AimedAt = Now;
		}
	}
	switch (Till)
	{
		case ELabTill::Open:
			if (Now - AimedAt < 0.3f)
			{
				SetTill(ELabTill::HandsUp);
				Emptied = 0.f;
				Tell(Players, FLabSettings::Both(TEXT("Cashier: \"Don't shoot! I'll get the money!\""), TEXT("Kassier: \"Niet schieten! Ik pak het geld!\"")));
				UE_LOG(LogTemp, Warning, TEXT("[shop] %s: hold-up by %s"), *NameEn, *GetNameSafe(Robber.Get()));
			}
			break;
		case ELabTill::HandsUp:
			if (Now - AimedAt > LostAim)
			{
				// he put his gun away before the money was out: the button under the counter
				SetTill(ELabTill::Open);
				CallAt = Now;
			}
			else if (Now - Since > HandsUpTime && Now - AimedAt < 0.5f)
			{
				SetTill(ELabTill::Emptying);
				if (ULabCombatComponent* K = Clerk->FindComponentByClass<ULabCombatComponent>())
				{
					K->MulticastSound((uint8)ELabMeleeSound::Till, TillAt);
				}
			}
			break;
		case ELabTill::Emptying:
			if (Now - AimedAt > 1.f)
			{
				SetTill(ELabTill::HandsUp);      // looked away: the hands go up again and it takes longer
				break;
			}
			Emptied += DeltaSeconds;
			if (Emptied >= EmptyTime && Robber.IsValid())
			{
				const int32 Money = FMath::RandRange(28, 52) * 10;
				ULabPlayerComponent* L = Robber->FindComponentByClass<ULabPlayerComponent>();
				L->Earn(Money);
				L->ClientNotice(FLabSettings::Both(TEXT("Money from the till"), TEXT("Geld uit de kassa")) + TEXT(": ") + Eur(Money) + TEXT(".  ") + FLabSettings::Both(TEXT("Get out of here"), TEXT("Wegwezen")));
				UE_LOG(LogTemp, Warning, TEXT("[shop] %s: EUR %d to %s"), *NameEn, Money, *Robber->GetName());
				SetTill(ELabTill::Robbed);
				RefillAt = Now + 1440.f / FMath::Max(HS ? HS->MinutesPerSecond : 1.f, 0.01f);      // one game day
				CallAt = Now + 8.f;
			}
			break;
		case ELabTill::Robbed:
			if (Now > RefillAt)
			{
				SetTill(ELabTill::Open);
			}
			break;
	}
}

void ALabShop::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!HasAuthority())
	{
		return;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	TArray<APawn*> Players;
	float Nearest = 1e9f;
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		if (It->IsPlayerControlled() && It->FindComponentByClass<ULabPlayerComponent>())
		{
			Players.Add(*It);
			Nearest = FMath::Min(Nearest, FVector::Dist(It->GetActorLocation(), GetActorLocation()));
		}
	}
	if (Clerk && Nearest > LiveFar)
	{
		// everyone has gone: a new cashier next time, also after this one was shot
		Clerk->Destroy();
		Clerk = nullptr;
		if (Till != ELabTill::Robbed)
		{
			Till = ELabTill::Open;
		}
	}
	else if (!Clerk && Nearest < LiveNear && Now > Next)
	{
		Next = Now + 1.f;
		SpawnClerk();
	}
	TickThieves(Players);
	if (!IsValid(Clerk))
	{
		return;
	}
	// Rafi 29-12: nobody at the till. The shop's floor streamed out for a second and the cashier sank into the water under it (a player
	// is held then, ULabPlayerComponent::HoldOnFloor): held too, and put back at the till if they did leave it
	if (ACharacter* C = Cast<ACharacter>(Clerk); C && Standing(Clerk))
	{
		UCharacterMovementComponent* M = C->GetCharacterMovement();
		const FVector At = C->GetActorLocation();
		FHitResult Floor;
		if (!FloorAt(Floor))
		{
			M->DisableMovement();
		}
		else if (At.Z < ClerkAt.Z || FVector::Dist(At, ClerkAt) > 220.f)
		{
			UE_LOG(LogTemp, Warning, TEXT("[shop] %s: cashier was at %s, back to the till"), *NameEn, *At.ToCompactString());
			C->TeleportTo(Floor.ImpactPoint + FVector(0.f, 0.f, 92.f), (CustomerAt - ClerkAt).GetSafeNormal2D().Rotation(), false, true);
			M->SetMovementMode(MOVE_Falling);
		}
		else if (M->MovementMode == MOVE_None)
		{
			M->SetMovementMode(MOVE_Falling);
		}
	}
	if (Standing(Clerk))
	{
		TickRobbery(DeltaSeconds, Players);
	}
	else if (!bClerkDown)
	{
		bClerkDown = true;            // the shot was heard in the street
		SetTill(ELabTill::Robbed);
		RefillAt = Now + 1440.f;
		CallAt = Now + 4.f;
	}
	if (CallAt >= 0.f && Now >= CallAt)
	{
		CallAt = -1.f;
		if (ALabHeistState* HS = ALabHeistState::Get(GetWorld()); HS && !HS->IsAlarm())
		{
			HS->RaiseAlarm(FLabSettings::Both(TEXT("Robbery at "), TEXT("Overval op ")) + FLabSettings::Both(*NameEn, *NameNl), this);
			if (Robber.IsValid())
			{
				HS->MarkSeen(Robber.Get());
			}
		}
	}
}

#if !UE_BUILD_SHIPPING
/** Tests without the building: a shop of 16 x 12 m round the player, the cashier 3 m ahead, bread within reach on the left. */
static FAutoConsoleCommandWithWorldAndArgs CmdShop(TEXT("lab.shop"), TEXT("put a test shop round the first player: lab.shop [hair|clothes]"), FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W)
{
	const APlayerController* PC = W->GetFirstPlayerController();
	const ACharacter* C = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	if (!C)
	{
		return;
	}
	const FVector F = C->GetActorForwardVector().GetSafeNormal2D(), Feet = C->GetActorLocation() - FVector(0.f, 0.f, 88.f);
	ALabShop* S = W->SpawnActor<ALabShop>(Feet, FRotator(0.f, F.Rotation().Yaw + 90.f, 0.f));      // the door side is behind him
	S->Size = FVector2D(1600.f, 1200.f);
	S->NameEn = TEXT("the test shop");
	S->NameNl = TEXT("de testwinkel");
	S->ClerkAt = Feet + F * 300.f;
	S->TillAt = Feet + F * 245.f + FVector(0.f, 0.f, 85.f);
	S->CustomerAt = Feet + F * 130.f;
	S->DoorAt = Feet + S->Out() * 600.f;
	S->ShelfAt = {Feet + C->GetActorRightVector() * -100.f + FVector(0.f, 0.f, 120.f)};
	S->ShelfFood = {TEXT("broodjes")};
	S->Service = Args.Num() ? FName(*Args[0]) : NAME_None;
	UE_LOG(LogTemp, Warning, TEXT("[shop] test shop at %s, door side %s"), *Feet.ToCompactString(), *S->Out().ToCompactString());
}));
#endif
