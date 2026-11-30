// Many copies of one prop mesh (the museum's books, chairs, crates ...) as one actor with instanced meshes, so that
// thousands of props cost a handful of draw calls. Filled by tools/unreal/build_grey_city.py (museum_extras).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "PropInstances.generated.h"

class UHierarchicalInstancedStaticMeshComponent;

UCLASS()
class REALISMLAB_API APropInstances : public AActor
{
	GENERATED_BODY()

public:
	APropInstances();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Props") TObjectPtr<UHierarchicalInstancedStaticMeshComponent> Instances;
};
