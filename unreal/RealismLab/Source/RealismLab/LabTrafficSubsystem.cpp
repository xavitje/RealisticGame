#include "LabTrafficSubsystem.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "LabCombatComponent.h"
#include "LevelSequence.h"
#include "MovieSceneBindingReferences.h"
#include "LevelSequenceActor.h"
#include "LevelSequencePlayer.h"
#include "MovieScene.h"
#include "Channels/MovieSceneDoubleChannel.h"
#include "Sections/MovieScene3DTransformSection.h"
#include "Tracks/MovieScene3DTransformTrack.h"
#include "PasserbySubsystem.h"

namespace
{
	/** The section's 9 channels (location, rotation roll/pitch/yaw, scale) at time T (seconds), starting from Out: a
	 *  channel without keys (a wheel only turns) keeps Out's value. */
	bool EvalTransform(const UMovieScene3DTransformSection* S, double Resolution, double T, FTransform& Out)
	{
		const TArrayView<FMovieSceneDoubleChannel*> Ch = S->GetChannelProxy().GetChannels<FMovieSceneDoubleChannel>();
		if (Ch.Num() < 6)
		{
			return false;
		}
		const FFrameTime F = FFrameTime::FromDecimal(T * Resolution);
		const FVector L = Out.GetLocation(), Sc = Out.GetScale3D();
		const FRotator R = Out.Rotator();
		double V[9] = {L.X, L.Y, L.Z, R.Roll, R.Pitch, R.Yaw, Sc.X, Sc.Y, Sc.Z};
		for (int32 i = 0; i < FMath::Min(9, Ch.Num()); ++i)
		{
			if (Ch[i]->GetNumKeys() > 0)
			{
				Ch[i]->Evaluate(F, V[i]);
			}
		}
		Out = FTransform(FRotator(V[4], V[5], V[3]), FVector(V[0], V[1], V[2]), FVector(V[6], V[7], V[8]));
		return true;
	}
}

void ULabTrafficSubsystem::Place(FCar& C)
{
	AStaticMeshActor* A = C.Actor.Get();
	UMovieScene3DTransformSection* S = C.Track.Get();
	if (!A || !S || TickResolution <= 0.0)
	{
		return;
	}
	FTransform X = A->GetActorTransform();
	if (EvalTransform(S, TickResolution, C.Clock, X))
	{
		A->SetActorTransform(X, false, nullptr, ETeleportType::None);
	}
	for (const auto& Wh : C.Wheels)
	{
		AActor* WA = Wh.Key.Get();
		if (!WA || !WA->GetRootComponent() || !Wh.Value.IsValid())
		{
			continue;
		}
		FTransform WX = WA->GetRootComponent()->GetRelativeTransform();
		if (EvalTransform(Wh.Value.Get(), TickResolution, C.Clock, WX))
		{
			WA->SetActorRelativeTransform(WX);
		}
	}
}

void ULabTrafficSubsystem::PostActorTick(UWorld* W, ELevelTick, float)
{
	// the life sequence ticks with the actors and puts every car where it would be without braking: put them back
	if (W == GetWorld())
	{
		for (FCar& C : Cars)
		{
			Place(C);
		}
	}
}

void ULabTrafficSubsystem::GatherTracks(UWorld* W)
{
	if (!PostTickHandle.IsValid())
	{
		PostTickHandle = FWorldDelegates::OnWorldPostActorTick.AddUObject(this, &ULabTrafficSubsystem::PostActorTick);
	}
	// the life sequence and, per driving car and its wheels, the transform section that moves it
	for (TActorIterator<ALevelSequenceActor> It(W); It; ++It)
	{
		ULevelSequence* Seq = It->GetSequence();
		ULevelSequencePlayer* Player = It->GetSequencePlayer();
		UMovieScene* MS = Seq ? Seq->GetMovieScene() : nullptr;
		if (!MS || !Player)
		{
			continue;
		}
		TickResolution = MS->GetTickResolution().AsDecimal();
		// stap 19 (Rafi: people stand still in the Wereld): SEQ_Leven was made in /Game/Maps/Wijk and its bindings name that
		// map; the Wereld holds the same actors under the same names, so bind each actor binding to its namesake here
		// (runtime binding overrides: works cooked too; child bindings, the body's animation, follow their actor)
		if (const FMovieSceneBindingReferences* Refs = Seq->GetBindingReferences(); Refs && W->PersistentLevel)
		{
			int32 Fixed = 0, Missing = 0;
			for (int32 i = 0; i < MS->GetPossessableCount(); ++i)
			{
				const FMovieScenePossessable& P = MS->GetPossessable(i);
				const FMovieSceneObjectBindingID Id = UE::MovieScene::FRelativeObjectBindingID(P.GetGuid());
				if (P.GetParent().IsValid() || Player->GetBoundObjects(Id).Num())
				{
					continue;
				}
				TArray<AActor*> Found;
				for (const FMovieSceneBindingReference& R : Refs->GetReferences(P.GetGuid()))
				{
					TStringBuilder<256> B;
					R.Locator.ToString(B);
					FString Path(B.ToString());
					int32 At = Path.Find(TEXT("PersistentLevel."), ESearchCase::IgnoreCase, ESearchDir::FromEnd);
					if (At == INDEX_NONE)
					{
						continue;
					}
					FString Name = Path.Mid(At + 16);
					int32 Cut;
					if (Name.FindChar(TEXT('.'), Cut) || Name.FindChar(TEXT(':'), Cut))
					{
						Name.LeftInline(Cut);
					}
					if (AActor* A = FindObject<AActor>(W->PersistentLevel, *Name))
					{
						Found.Add(A);
					}
				}
				if (Found.Num())
				{
					It->SetBinding(Id, Found);
					++Fixed;
				}
				else
				{
					++Missing;
				}
			}
			UE_LOG(LogTemp, Warning, TEXT("[lab] life sequence: %d actor bindings set to their namesakes in this map, %d not found"), Fixed, Missing);
		}
		const double Now = Player->GetCurrentTime().AsSeconds();
		auto SectionOf = [&](AActor* A) -> UMovieScene3DTransformSection*
		{
			for (const FMovieSceneObjectBindingID& Id : Player->GetObjectBindings(A))
			{
				if (const UMovieScene3DTransformTrack* T = MS->FindTrack<UMovieScene3DTransformTrack>(Id.GetGuid()); T && T->GetAllSections().Num())
				{
					return Cast<UMovieScene3DTransformSection>(T->GetAllSections()[0]);
				}
			}
			return nullptr;
		};
		int32 Found = 0;
		for (FCar& C : Cars)
		{
			AStaticMeshActor* A = C.Actor.Get();
			if (!A || C.Track.IsValid())
			{
				continue;
			}
			C.Track = SectionOf(A);
			C.Clock = Now;
			TArray<AActor*> Kids;
			A->GetAttachedActors(Kids);
			for (AActor* K : Kids)
			{
				if (UMovieScene3DTransformSection* WS = SectionOf(K))
				{
					C.Wheels.Emplace(K, WS);
				}
			}
			Found += C.Track.IsValid();
		}
		UE_LOG(LogTemp, Warning, TEXT("[lab] traffic: %d of %d cars on their own clock (sequence at %.1f s)"), Found, Cars.Num(), Now);
	}
}

TStatId ULabTrafficSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(ULabTrafficSubsystem, STATGROUP_Tickables);
}

void ULabTrafficSubsystem::Tick(float DeltaTime)
{
	if (FParse::Param(FCommandLine::Get(), TEXT("LabNoSubsystems")))
	{
		return;      // test: rule out this subsystem
	}
	UWorld* W = GetWorld();
	// clients brake too (each plays the sequence itself, else their cars drive through whoever the server's car stops
	// for); knocking people over stays on the server, below
	if (!W || DeltaTime <= 0.f)
	{
		return;
	}
	if (!bGathered)
	{
		// the cars are in the map from the start (always loaded, M0); gather them once the game has begun
		if (W->GetTimeSeconds() < 1.f)
		{
			return;
		}
		bGathered = true;
		for (TActorIterator<AStaticMeshActor> It(W); It; ++It)
		{
			const UStaticMesh* M = It->GetStaticMeshComponent()->GetStaticMesh();
			if (It->Tags.Contains(FName("leven")) && M && M->GetName().EndsWith(TEXT("_body")))
			{
				FCar C;
				C.Actor = *It;
				C.LocalBox = M->GetBoundingBox().ExpandBy(FVector(30.f, 30.f, 0.f));    // + a person's radius
				C.LastPos = It->GetActorLocation();
				Cars.Add(C);
			}
		}
		UE_LOG(LogTemp, Warning, TEXT("[lab] traffic: %d driving cars"), Cars.Num());
		GatherTracks(W);
	}
	// brake for whoever stands in the lane ahead: from the front bumper 9 m on, 1.7 m either side of the middle
	const UPasserbySubsystem* PB = W->GetSubsystem<UPasserbySubsystem>();
	for (FCar& C : Cars)
	{
		AStaticMeshActor* A = C.Actor.Get();
		UMovieScene3DTransformSection* S = C.Track.Get();
		if (!A || !S || TickResolution <= 0.0)
		{
			continue;
		}
		if (A->IsHidden())      // a player took it (ALabCar::Take)
		{
			C.Engine.Update(A->GetStaticMeshComponent(), FString(), false, 0.f, 0.f, DeltaTime);
			continue;
		}
		// where the car is on ITS clock: the sequence has already moved the actor to where it would be without braking
		FTransform T = A->GetActorTransform();
		EvalTransform(S, TickResolution, C.Clock, T);
		const float Front = C.LocalBox.Max.X - 30.f;
		bool bBlocked = false;
		auto Ahead = [&](const FVector& P)
		{
			const FVector L = T.InverseTransformPosition(P);
			// once stopped it waits until the way is clearly free (a wider box): no creeping on and off at the edge
			const float Far = C.bWasBlocked ? 1300.f : 900.f, Side = C.bWasBlocked ? 220.f : 170.f;
			return L.X > Front - 50.f && L.X < Front + Far && FMath::Abs(L.Y) < Side && FMath::Abs(L.Z) < 300.f;
		};
		for (TActorIterator<APawn> It(W); It && !bBlocked; ++It)
		{
			const ULabCombatComponent* K = It->FindComponentByClass<ULabCombatComponent>();
			bBlocked = (!K || !K->IsDown()) && Ahead(It->GetActorLocation());
		}
		if (PB && !bBlocked)
		{
			TArray<FVector> Near;
			PB->PeopleNear(T.GetLocation(), Front + 1000.f, Near);
			for (const FVector& P : Near)
			{
				if (Ahead(P))
				{
					bBlocked = true;
					break;
				}
			}
		}
		if (bBlocked != C.bWasBlocked && FParse::Param(FCommandLine::Get(), TEXT("LabDebugTraffic")))
		{
			FString Who;
			for (TActorIterator<APawn> It(W); It; ++It)
			{
				Who += FString::Printf(TEXT(" %s local %s;"), *It->GetName(), *T.InverseTransformPosition(It->GetActorLocation()).ToString());
			}
			UE_LOG(LogTemp, Warning, TEXT("[traffic] %s %s, rate %.2f, clock %.1f, front %.0f:%s"), *A->GetName(), bBlocked ? TEXT("brakes") : TEXT("drives on"), C.Rate, C.Clock, Front, *Who);
		}
		C.bWasBlocked = bBlocked;
		// ~4 m/s2 braking from 18 km/h (stops in ~1.3 s), pulling away a little slower
		C.Rate = FMath::FInterpConstantTo(C.Rate, bBlocked ? 0.f : 1.f, DeltaTime, bBlocked ? 0.8f : 0.5f);
		C.Clock += DeltaTime * C.Rate;
		C.Engine.Update(A->GetStaticMeshComponent(), A->GetStaticMeshComponent()->GetStaticMesh()->GetName(), true, C.Rate * 500.f, 0.f, DeltaTime);      // the traffic drives ~18 km/h
		Place(C);     // now, for the hit test below; again after the sequence has run this frame (PostActorTick)
	}
	if (W->GetNetMode() == NM_Client)
	{
		return;
	}
	TArray<TPair<APawn*, ULabCombatComponent*>> People;
	for (TActorIterator<APawn> It(W); It; ++It)
	{
		if (ULabCombatComponent* K = It->FindComponentByClass<ULabCombatComponent>(); K && !K->IsDown())
		{
			People.Emplace(*It, K);
		}
	}
	const double Now = W->GetTimeSeconds();
	// test: -LabCarTest=S puts the first player 15 m in front of a driving car after S seconds (real time)
	static float CarTest = -1.f;
	if (CarTest < 0.f && !FParse::Value(FCommandLine::Get(), TEXT("LabCarTest="), CarTest))
	{
		CarTest = 1e9f;
	}
	if (FPlatformTime::Seconds() - GStartTime > CarTest && Cars.Num() && People.Num() && !Cars[0].LastPos.Equals(Cars[0].Actor->GetActorLocation(), 1.f))
	{
		CarTest = 1e9f;
		for (const TPair<APawn*, ULabCombatComponent*>& P : People)
		{
			if (P.Key->IsPlayerControlled() && Cars[0].Actor.IsValid())
			{
				const AActor* A = Cars[0].Actor.Get();
				const FVector Fwd = (A->GetActorLocation() - Cars[0].LastPos).GetSafeNormal2D();
				P.Key->SetActorLocation(A->GetActorLocation() + Fwd * 1500.f + FVector(0.f, 0.f, 100.f), false, nullptr, ETeleportType::TeleportPhysics);
				if (P.Key->GetController())
				{
					P.Key->GetController()->SetControlRotation((-Fwd).Rotation());   // facing the car
				}
				UE_LOG(LogTemp, Warning, TEXT("[lab] car test: %s placed in front of %s"), *P.Key->GetName(), *A->GetName());
				break;
			}
		}
	}
	for (FCar& C : Cars)
	{
		AStaticMeshActor* A = C.Actor.Get();
		if (!A || A->IsHidden())
		{
			continue;
		}
		const FVector Pos = A->GetActorLocation();
		const FVector Vel = (Pos - C.LastPos) / DeltaTime;
		C.LastPos = Pos;
		// the sequence jumps back to the start of its lap now and then: ignore teleports
		if (Vel.Size() < 100.f || Vel.Size() > 3000.f)
		{
			continue;
		}
		const FTransform T = A->GetActorTransform();
		for (const TPair<APawn*, ULabCombatComponent*>& P : People)
		{
			const FVector Local = T.InverseTransformPosition(P.Key->GetActorLocation());
			if (!C.LocalBox.ExpandBy(FVector(0.f, 0.f, 90.f)).IsInside(Local))
			{
				continue;
			}
			double& Until = Cooldown.FindOrAdd(P.Key);
			if (Now < Until)
			{
				continue;
			}
			Until = Now + 1.5;
			UE_LOG(LogTemp, Warning, TEXT("[lab] car %s box %s, person at %s (local)"), *A->GetName(), *C.LocalBox.GetExtent().ToString(), *Local.ToString());
			P.Value->HitByVehicle(Vel, A);
		}
	}
}
