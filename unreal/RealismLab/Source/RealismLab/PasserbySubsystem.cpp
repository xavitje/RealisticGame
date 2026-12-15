#include "PasserbySubsystem.h"
#include "LabSettings.h"

#include "Misc/CommandLine.h"

#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GroomComponent.h"
#include "Kismet/GameplayStatics.h"

bool UPasserbySubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UPasserbySubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UPasserbySubsystem, STATGROUP_Tickables);
}

void UPasserbySubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);

	int32 Faces = 0;
	for (TActorIterator<AActor> It(&InWorld); It; ++It)
	{
		AActor* A = *It;
		if (!A->Tags.Contains(FName("leven")) || !A->GetClass()->GetName().StartsWith(TEXT("BP_")))
		{
			continue;
		}
		// Rafi 2-12 settings "Passers-by": Few / Normal / Many keeps a fixed share of the people (the same ones each time)
		static const int32 Share[] = {35, 65, 100};
		if (GetTypeHash(A->GetFName()) % 100 >= (uint32)Share[FMath::Clamp(FLabSettings::GetInt(TEXT("crowd")), 0, 2)])
		{
			A->SetActorHiddenInGame(true);
			A->SetActorEnableCollision(false);
			A->SetActorTickEnabled(false);
			A->ForEachComponent<UActorComponent>(false, [](UActorComponent* Comp) { Comp->SetComponentTickEnabled(false); });
			continue;
		}
		AddPerson(A);
	}
	for (const FPerson& P : People)
	{
		Faces += P.bFace;
	}
	UE_LOG(LogTemp, Warning, TEXT("[passerby] %d people, %d faces on the body's pose"), People.Num(), Faces);
}

void UPasserbySubsystem::AddPerson(AActor* A)
{
	{
		FPerson P;
		P.Actor = A;
		USkeletalMeshComponent* Body = nullptr;
		USkeletalMeshComponent* Face = nullptr;
		for (USkeletalMeshComponent* C : TInlineComponentArray<USkeletalMeshComponent*>(A))
		{
			if (C->GetName() == TEXT("Body")) Body = C;
			if (C->GetName() == TEXT("Face")) Face = C;
		}
		if (Body && Face && !Face->LeaderPoseComponent.IsValid())
		{
			Face->SetLeaderPoseComponent(Body, true);
			P.bFace = true;
		}
		// fps 1-12 (game thread 18 ms: animation 4.3, end-of-frame updates 4.9): out of sight no pose at all, and the
		// further LODs (passers-by are LOD 2+) evaluate every 2nd/3rd frame, interpolated in between
		if (Body && !FParse::Param(FCommandLine::Get(), TEXT("LabFullAnim")))
		{
			Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
			Body->bEnableUpdateRateOptimizations = true;
			if (FAnimUpdateRateParameters* U = Body->AnimUpdateRateParams)
			{
				U->bShouldUseLodMap = true;
				U->LODToFrameSkipMap = {{0, 0}, {1, 1}, {2, 1}, {3, 2}};
				U->MaxEvalRateForInterpolation = 4;
				U->BaseNonRenderedUpdateRate = 8;
			}
		}
		if (FParse::Param(FCommandLine::Get(), TEXT("LabDebugPeople")) && true)
		{
			for (USkeletalMeshComponent* C : TInlineComponentArray<USkeletalMeshComponent*>(A))
			{
				UE_LOG(LogTemp, Warning, TEXT("[passerby] %s.%s mesh %s leader %s lods %d"), *A->GetName(), *C->GetName(),
					C->GetSkeletalMeshAsset() ? *C->GetSkeletalMeshAsset()->GetName() : TEXT("-"),
					C->LeaderPoseComponent.IsValid() ? *C->LeaderPoseComponent->GetName() : TEXT("-"), C->GetNumLODs());
			}
		}
		if (Body && !A->GetOwner() && Body->GetAttachParent())     // never players'/enemies' bodies; the root drives the body
		{
			P.Body = Body;
			P.BodyRel = Body->GetRelativeTransform();
			P.Parent = Body->GetAttachParent();
			P.Socket = Body->GetAttachSocketName();
		}
		for (UGroomComponent* G : TInlineComponentArray<UGroomComponent*>(A))
		{
			(G->GetName() == TEXT("Hair") ? P.Hair : P.Small).Add(G);
		}
		People.Add(MoveTemp(P));
	}
}

void UPasserbySubsystem::Tick(float DeltaTime)
{
	if (FParse::Param(FCommandLine::Get(), TEXT("LabNoSubsystems")))
	{
		return;      // test: rule out this subsystem
	}
	static FString NoLife;     // test: -LabNoLife=people|cars|boats|birds|all: that part of the life layer gone after 3 s
	static bool bNoLifeDone = false;
	if (!bNoLifeDone && FParse::Value(FCommandLine::Get(), TEXT("LabNoLife="), NoLife) && GetWorld()->GetTimeSeconds() > 3.f)
	{
		bNoLifeDone = true;
		int32 Gone = 0;
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		{
			if (!It->Tags.Contains(FName("leven")))
			{
				continue;
			}
			const FString Cls = It->GetClass()->GetName();
			const FString Mesh = It->GetName();
			bool bKind = NoLife == TEXT("all");
			if (NoLife == TEXT("people")) bKind = Cls.StartsWith(TEXT("BP_"));
			if (NoLife == TEXT("birds")) bKind = Cls == TEXT("SkeletalMeshActor");
			if (NoLife == TEXT("cars") || NoLife == TEXT("boats"))
			{
				const UStaticMeshComponent* SC = It->FindComponentByClass<UStaticMeshComponent>();
				const FString P = SC && SC->GetStaticMesh() ? SC->GetStaticMesh()->GetPathName() : FString();
				bKind = P.Contains(NoLife == TEXT("cars") ? TEXT("/Life/Cars") : TEXT("/Life/Boats"));
			}
			if (NoLife == TEXT("seq")) bKind = Cls.Contains(TEXT("LevelSequenceActor"));
			if (bKind)
			{
				It->Destroy();
				++Gone;
			}
		}
		UE_LOG(LogTemp, Warning, TEXT("[test] no life: %s, %d actors removed"), *NoLife, Gone);
	}
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(GetWorld(), 0);
	if (!Cam || People.Num() == 0)
	{
		return;
	}
	const FVector Eye = Cam->GetCameraLocation();
	// every frame (a dot product per person): park who is far or out of view, so turning round never shows a gap
	if (!FParse::Param(FCommandLine::Get(), TEXT("LabNoPark")))     // stap 24: checked with people in view, 22 -> 48 fps
	{
		const FVector Look = Cam->GetCameraRotation().Vector();
		// half the horizontal view plus a margin, as a cosine against the direction to the person
		const float Cos = FMath::Cos(FMath::DegreesToRadians(FMath::Min(Cam->GetFOVAngle() * 0.5f + 25.f, 89.f)));
		const float Now = GetWorld()->GetTimeSeconds();
		for (FPerson& P : People)
		{
			AActor* A = P.Actor.Get();
			USkeletalMeshComponent* B = P.Body.Get();
			if (!A || !B)
			{
				continue;
			}
			if (P.DownAt > 0.f)
			{
				// run over: he lies there until neither he nor the place where he walks on is in view
				auto Seen = [&](const FVector& W) { const FVector D = W - Eye; return D.Size() < NearM * 100.f || (D.Size() < 8000.f && FVector::DotProduct(D.GetSafeNormal(), Look) > Cos); };
				if (Now > P.DownAt + 10.f && !Seen(B->GetSocketLocation(TEXT("pelvis"))) && !Seen(P.At()))
				{
					StandUp(P);
				}
				continue;
			}
			if (!P.WantAside.IsZero() || !P.Aside.IsZero())
			{
				// a quick hop out of the way, a calm walk back to his own path
				const bool bBack = Now > P.AsideUntil;
				P.WantAside = bBack ? FVector::ZeroVector : P.WantAside;
				P.Aside = FMath::VInterpConstantTo(P.Aside, P.WantAside, DeltaTime, bBack ? 90.f : 350.f);
				if (const USceneComponent* Parent = P.Parent.Get(); Parent && !P.bParked)
				{
					B->SetRelativeLocation(P.BodyRel.GetLocation() + Parent->GetSocketTransform(P.Socket).InverseTransformVector(P.Aside));
				}
			}
			// where the body stands when it follows the root (some bodies sit far from their actor's origin)
			const FVector To = A->GetActorTransform().TransformPosition(P.BodyRel.GetLocation()) - Eye;
			const float M = To.Size() / 100.f;
			const bool bLive = B->IsSimulatingPhysics() || (M < LiveM && (M < NearM || FVector::DotProduct(To.GetSafeNormal(), Look) > Cos));
			if (bLive == P.bParked)
			{
				Park(P, !bLive);
			}
		}
	}
	// test (-LabDebugPark=S): after S seconds, once, the state of everyone within 25 m of the camera
	static float DebugAt = -1.f;
	if (DebugAt < 0.f && !FParse::Value(FCommandLine::Get(), TEXT("LabDebugPark="), DebugAt))
	{
		DebugAt = 1e9f;
	}
	if (GetWorld()->GetTimeSeconds() > DebugAt)
	{
		DebugAt = 1e9f;
		for (const FPerson& P : People)
		{
			const AActor* A = P.Actor.Get();
			const USkeletalMeshComponent* B = P.Body.Get();
			if (A && (FVector::Dist(A->GetActorLocation(), Eye) < 2500.f || (B && FVector::Dist(B->GetComponentLocation(), Eye) < 2500.f)))
			{
				UE_LOG(LogTemp, Warning, TEXT("[park] %s at %.0f m: parked %d hidden %d body %s (visible %d, tick %d, rendered %d) actor %s"),
					*A->GetName(), FVector::Dist(A->GetActorLocation(), Eye) / 100.f, P.bParked, A->IsHidden(),
					B ? *B->GetComponentLocation().ToString() : TEXT("-"), B ? B->IsVisible() : -1, B ? B->IsComponentTickEnabled() : -1,
					B ? B->WasRecentlyRendered(0.2f) : -1, *A->GetActorLocation().ToString());
			}
		}
	}
	Accum += DeltaTime;
	if (Accum < 0.25f)
	{
		return;
	}
	Accum = 0.f;
	// tests (-LabTrackWalker): where is the nearest walker every 0.25 s; a walk that jumps back shows up as a step back
	if (FParse::Param(FCommandLine::Get(), TEXT("LabTrackWalker")) && People.Num())
	{
		static TWeakObjectPtr<AActor> Track;
		static FVector Last = FVector::ZeroVector;
		if (!Track.IsValid())
		{
			float Best = 1e9f;
			for (FPerson& P : People)
			{
				if (P.Actor.IsValid() && FVector::Dist(P.Actor->GetActorLocation(), Eye) < Best)
				{
					Best = FVector::Dist(P.Actor->GetActorLocation(), Eye);
					Track = P.Actor;
				}
			}
			Last = Track.IsValid() ? Track->GetActorLocation() : FVector::ZeroVector;
		}
		if (Track.IsValid())
		{
			const FVector Now = Track->GetActorLocation();
			float Off = -1.f;
			for (USkeletalMeshComponent* S : TInlineComponentArray<USkeletalMeshComponent*>(Track.Get()))
			{
				if (S->GetName() == TEXT("Body"))
				{
					Off = FVector::Dist2D(S->GetSocketLocation(TEXT("pelvis")), Now);   // body drifting off the actor = rubber band
				}
			}
			UE_LOG(LogTemp, Warning, TEXT("[walker] %s step %.0f cm, pelvis off %.0f cm"), *Track->GetName(), FVector::Dist2D(Now, Last), Off);
			Last = Now;
		}
	}
	auto Show = [](TArray<TWeakObjectPtr<UGroomComponent>>& List, bool bOn)
	{
		for (TWeakObjectPtr<UGroomComponent>& G : List)
		{
			if (G.IsValid() && G->IsVisible() != bOn)
			{
				G->SetVisibility(bOn);
				G->SetComponentTickEnabled(bOn);
			}
		}
	};
	for (FPerson& P : People)
	{
		if (!P.Actor.IsValid())
		{
			continue;
		}
		const float M = FVector::Dist(Eye, P.Actor->GetActorLocation()) / 100.f;
		Show(P.Hair, M < HairM);
		Show(P.Small, M < SmallGroomM);
	}
}

void UPasserbySubsystem::Park(FPerson& P, bool bPark)
{
	AActor* A = P.Actor.Get();
	USkeletalMeshComponent* B = P.Body.Get();
	P.bParked = bPark;
	if (FParse::Param(FCommandLine::Get(), TEXT("LabDebugPeople")))
	{
		UE_LOG(LogTemp, Warning, TEXT("[park] %s %s at %s"), *A->GetName(), bPark ? TEXT("parked") : TEXT("woken"), *A->GetActorLocation().ToString());
	}
	A->SetActorHiddenInGame(bPark);
	// the body (and the face and clothes on it) stops following the root the sequence moves; back in place when it wakes
	// stap 23: absolute location flags left a woken body at the world origin; detach and re-attach instead
	if (bPark)
	{
		B->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	}
	else if (USceneComponent* Parent = P.Parent.Get())
	{
		B->AttachToComponent(Parent, FAttachmentTransformRules::KeepRelativeTransform, P.Socket);
		B->SetRelativeTransform(P.BodyRel);
	}
	for (USkeletalMeshComponent* S : TInlineComponentArray<USkeletalMeshComponent*>(A))
	{
		S->SetComponentTickEnabled(!bPark);
	}
}

FVector UPasserbySubsystem::FPerson::At() const
{
	return Actor->GetActorTransform().TransformPosition(BodyRel.GetLocation()) + Aside;
}

void UPasserbySubsystem::MeetCar(const FTransform& X, const FBox& Box, float Speed, float DeltaTime, bool bWarns, TArray<AActor*>& OutHit)
{
	const float Dir = FMath::Sign(Speed), Fast = FMath::Abs(Speed), Bumper = Dir > 0.f ? Box.Max.X : -Box.Min.X;
	const FVector Right = X.GetUnitAxis(EAxis::Y);
	const float Now = GetWorld()->GetTimeSeconds();
	for (FPerson& P : People)
	{
		const USkeletalMeshComponent* B = P.Body.Get();      // null: a player's or enemy's body, his capsule counts (ALabCar::MeetPeople)
		if (!P.Actor.IsValid() || !B || P.DownAt > 0.f || B->IsSimulatingPhysics())
		{
			continue;
		}
		const FVector At = P.At();
		if (FVector::DistSquared(At, X.GetLocation()) > FMath::Square(1500.f + Fast * 1.5f))
		{
			continue;
		}
		const FVector L = X.InverseTransformPosition(At);       // At is at his feet
		const float Gap = L.X * Dir - Bumper - 25.f;
		if (FMath::Abs(L.Z) > 120.f || Gap < -Box.GetSize().X - 50.f || Gap > 80.f + Fast * (bWarns ? 1.5f : 1.f))
		{
			continue;
		}
		if (FMath::Abs(L.Y) > Box.Max.Y + 15.f)
		{
			P.AsideUntil = FMath::Max(P.AsideUntil, Now + 0.8f);       // beside the car: not back under its wheels
			continue;
		}
		if (Fast * 0.036f >= 20.f && !bWarns)
		{
			if (Gap < Fast * DeltaTime * 2.f + 5.f)
			{
				OutHit.Add(P.Actor.Get());
			}
			continue;
		}
		if (P.bParked || !P.WantAside.IsZero())
		{
			continue;               // not on this machine's screen, or already on his way
		}
		// to his own side of the car, where no wall is in the way and the street goes on (not into the canal)
		auto Step = [&](float Side) { return Right * (Side * (Box.Max.Y + 70.f) - L.Y); };
		auto Free = [&](float Side)
		{
			const FVector To = At + Step(Side) + FVector(0.f, 0.f, 90.f);
			FHitResult H;
			return !GetWorld()->LineTraceTestByChannel(At + FVector(0.f, 0.f, 90.f), To, ECC_Pawn)
				&& GetWorld()->LineTraceSingleByChannel(H, To, To - FVector(0.f, 0.f, 150.f), ECC_Pawn);
		};
		float Side = L.Y < 0.f ? -1.f : 1.f;
		Side = !Free(Side) && Free(-Side) ? -Side : Side;
		P.WantAside = P.Aside + Step(Side);
		P.AsideUntil = Now + 1.5f;
		UE_LOG(LogTemp, Warning, TEXT("[passerby] %s steps aside (car at %.0f km/h, %.0f cm away)"), *P.Actor->GetName(), Fast * 0.036f, Gap);
	}
}

void UPasserbySubsystem::PlaceAhead(const FTransform& X, float Ahead)
{
	TArray<FPerson*> Near;
	for (FPerson& P : People)
	{
		if (P.Actor.IsValid() && P.Body.IsValid() && P.Parent.IsValid() && P.DownAt <= 0.f)
		{
			Near.Add(&P);
		}
	}
	Near.Sort([&](const FPerson& A, const FPerson& B) { return FVector::DistSquared(A.At(), X.GetLocation()) < FVector::DistSquared(B.At(), X.GetLocation()); });
	for (int32 i = 0; i < FMath::Min(6, Near.Num()); ++i)
	{
		FPerson& P = *Near[i];
		P.BodyRel.SetLocation(P.Parent->GetSocketTransform(P.Socket).InverseTransformPosition(X.TransformPosition(FVector(Ahead + i * 130.f, (i % 3 - 1) * 60.f, 0.f))));
		P.Aside = P.WantAside = FVector::ZeroVector;
		if (!P.bParked)
		{
			P.Body->SetRelativeTransform(P.BodyRel);
		}
	}
}

void UPasserbySubsystem::KnockDown(AActor* Person, const FVector& Velocity)
{
	FPerson* P = Person ? People.FindByPredicate([&](const FPerson& Q) { return Q.Actor == Person; }) : nullptr;
	USkeletalMeshComponent* B = P ? P->Body.Get() : nullptr;
	if (!B || P->DownAt > 0.f || !B->GetPhysicsAsset())
	{
		return;
	}
	if (P->bParked)
	{
		Park(*P, false);          // another player's car: here he was not on screen
	}
	P->DownAt = GetWorld()->GetTimeSeconds();
	P->Profile = B->GetCollisionProfileName();
	// as when shot (ULabCombatComponent::MulticastPasserbyHit)
	B->SetCollisionProfileName(TEXT("Ragdoll"));
	B->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	B->SetAllBodiesSimulatePhysics(true);
	B->SetSimulatePhysics(true);
	B->WakeAllRigidBodies();
	B->SetAllPhysicsLinearVelocity(Velocity * 1.1f + FVector(0.f, 0.f, 150.f + Velocity.Size() * 0.15f));
	UE_LOG(LogTemp, Warning, TEXT("[passerby] %s run over at %.0f km/h"), *Person->GetName(), Velocity.Size() * 0.036f);
}

void UPasserbySubsystem::StandUp(FPerson& P)
{
	USkeletalMeshComponent* B = P.Body.Get();
	P.DownAt = 0.f;
	P.Aside = P.WantAside = FVector::ZeroVector;
	B->SetSimulatePhysics(false);
	B->SetAllBodiesSimulatePhysics(false);
	B->SetCollisionProfileName(P.Profile);
	if (USceneComponent* Parent = P.Parent.Get())
	{
		B->AttachToComponent(Parent, FAttachmentTransformRules::KeepRelativeTransform, P.Socket);      // simulating let go of it
		B->SetRelativeTransform(P.BodyRel);
	}
	UE_LOG(LogTemp, Warning, TEXT("[passerby] %s up again"), *P.Actor->GetName());
}

AActor* UPasserbySubsystem::RayHitPerson(const FVector& From, const FVector& To, FVector& OutAt) const
{
	const FVector Dir = (To - From).GetSafeNormal();
	const float Len = FVector::Dist(From, To);
	float Best = Len;
	AActor* Hit = nullptr;
	for (const FPerson& P : People)
	{
		AActor* A = P.Actor.Get();
		// a body with an owner belongs to a player or an enemy (AddPerson for its grooms): bullets hit its capsule, and a
		// ragdoll from here would tear the body off its capsule
		if (!A || A->GetOwner() || P.bParked || A->GetActorLocation().Z < -1e5f)
		{
			continue;
		}
		// quick reject: more than 2 m from the line
		const FVector Mid = A->GetActorLocation();
		const float Along0 = FVector::DotProduct(Mid - From, Dir);
		if (Along0 < -200.f || Along0 > Len + 200.f || FVector::Dist(From + Dir * Along0, Mid) > 250.f)
		{
			continue;
		}
		const USkeletalMeshComponent* Body = nullptr;
		for (const USkeletalMeshComponent* S : TInlineComponentArray<USkeletalMeshComponent*>(A))
		{
			if (S->GetName() == TEXT("Body"))
			{
				Body = S;
			}
		}
		if (!Body || Body->IsSimulatingPhysics())
		{
			continue;          // already down
		}
		for (const TCHAR* Bone : {TEXT("head"), TEXT("spine_03"), TEXT("pelvis"), TEXT("thigh_l"), TEXT("thigh_r")})
		{
			const FVector B = Body->GetSocketLocation(Bone);
			const float Along = FVector::DotProduct(B - From, Dir);
			if (Along > 0.f && Along < Best && FVector::Dist(From + Dir * Along, B) < (FCString::Strcmp(Bone, TEXT("head")) == 0 ? 13.f : 22.f))
			{
				Best = Along;
				Hit = A;
				OutAt = From + Dir * Along;
			}
		}
	}
	return Hit;
}

void UPasserbySubsystem::PeopleNear(const FVector& At, float R, TArray<FVector>& Out) const
{
	for (const FPerson& P : People)
	{
		if (const AActor* A = P.Actor.Get(); A && FVector::DistSquared2D(A->GetActorLocation(), At) < R * R)
		{
			Out.Add(A->GetActorLocation());
		}
	}
}
