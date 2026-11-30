#include "PasserbySubsystem.h"

#include "Misc/CommandLine.h"

#include "Components/SkeletalMeshComponent.h"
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
		for (UGroomComponent* G : TInlineComponentArray<UGroomComponent*>(A))
		{
			(G->GetName() == TEXT("Hair") ? P.Hair : P.Small).Add(G);
		}
		People.Add(MoveTemp(P));
	}
}

void UPasserbySubsystem::Tick(float DeltaTime)
{
	Accum += DeltaTime;
	if (Accum < 0.25f || People.Num() == 0)
	{
		return;
	}
	Accum = 0.f;
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(GetWorld(), 0);
	if (!Cam)
	{
		return;
	}
	const FVector Eye = Cam->GetCameraLocation();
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
