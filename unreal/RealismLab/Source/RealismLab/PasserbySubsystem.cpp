#include "PasserbySubsystem.h"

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
		FPerson P;
		P.Actor = A;
		USkeletalMeshComponent* Body = nullptr;
		USkeletalMeshComponent* Face = nullptr;
		for (USkeletalMeshComponent* C : TInlineComponentArray<USkeletalMeshComponent*>(A))
		{
			if (C->GetName() == TEXT("Body")) Body = C;
			if (C->GetName() == TEXT("Face")) Face = C;
		}
		if (Body && Face)
		{
			Face->SetLeaderPoseComponent(Body, true);
			++Faces;
		}
		for (UGroomComponent* G : TInlineComponentArray<UGroomComponent*>(A))
		{
			(G->GetName() == TEXT("Hair") ? P.Hair : P.Small).Add(G);
		}
		People.Add(MoveTemp(P));
	}
	UE_LOG(LogTemp, Warning, TEXT("[passerby] %d people, %d faces on the body's pose"), People.Num(), Faces);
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
