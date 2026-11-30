#include "PropInstances.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"

APropInstances::APropInstances()
{
	PrimaryActorTick.bCanEverTick = false;
	Instances = CreateDefaultSubobject<UHierarchicalInstancedStaticMeshComponent>(TEXT("Instances"));
	Instances->SetMobility(EComponentMobility::Static);
	Instances->SetCollisionProfileName(TEXT("BlockAll"));
	Instances->SetCullDistances(0, 6000);          // small props: gone beyond 60 m
	RootComponent = Instances;
}
