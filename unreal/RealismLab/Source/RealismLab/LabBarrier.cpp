#include "LabBarrier.h"

#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "LabCar.h"
#include "Net/UnrealNetwork.h"

ALabBarrier::ALabBarrier()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	Arm = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Arm"));
	Tip = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Tip"));
	for (UStaticMeshComponent* C : {Arm.Get(), Tip.Get()})
	{
		C->SetupAttachment(GetRootComponent());
		C->SetMobility(EComponentMobility::Movable);
	}
}

void ALabBarrier::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALabBarrier, bOpen);
}

void ALabBarrier::BeginPlay()
{
	Super::BeginPlay();
	Joint = Tip->GetRelativeLocation().Y;
}

void ALabBarrier::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Now = GetWorld()->GetTimeSeconds();
	if (HasAuthority() && Now >= NextLook)
	{
		NextLook = Now + 0.2f;
		for (TActorIterator<ALabCar> It(GetWorld()); It; ++It)
		{
			// the lane: 9 m before and behind the arm, from the cabinet to half a metre past its end; the decks above do not count
			const FVector At = GetActorTransform().InverseTransformPositionNoScale(It->GetActorLocation());
			if (It->GetDriver() && FMath::Abs(At.X) < 900.f && At.Y > -50.f && At.Y < 400.f && FMath::Abs(At.Z) < 200.f)
			{
				CloseAt = Now + 2.f;
			}
		}
		if (bOpen != (Now < CloseAt))
		{
			bOpen = !bOpen;
			UE_LOG(LogTemp, Log, TEXT("[barrier] %s %s"), *GetName(), bOpen ? TEXT("up") : TEXT("down"));
		}
	}
	const float Target = bOpen ? 1.f : 0.f;
	if (T == Target)
	{
		return;
	}
	T = FMath::FInterpConstantTo(T, Target, DeltaSeconds, 0.8f);
	// only the closed arm stops anything: a moving one would throw a car about
	for (UStaticMeshComponent* C : {Arm.Get(), Tip.Get()})
	{
		C->SetCollisionEnabled(T == 0.f ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	}
	const FQuat Up(FVector::XAxisVector, HALF_PI * T * T * (3.f - 2.f * T));
	Arm->SetRelativeRotation(Up);
	Tip->SetRelativeLocation(Up.RotateVector(FVector(0.f, Joint, 0.f)));
}
