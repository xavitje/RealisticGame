#pragma once

#include "Kismet/BlueprintFunctionLibrary.h"
#include "LabWorldTools.generated.h"

/** Eén wereld (1-12): editor helpers that Python cannot reach on its own. The World Partition runtime grid
 *  (cell size, loading range) is not Blueprint/Python-visible, so the build scripts set it through this. */
UCLASS()
class REALISMLAB_API ULabWorldTools : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()
public:
	/** Sets CellSize and LoadingRange (cm) on every runtime grid/partition of the world's World Partition,
	 *  for both the classic spatial hash and the newer hash set. Returns how many values were set (0 = nothing found).
	 *  Python: unreal.LabWorldTools.set_runtime_grid(world, 12800, 60000); then save the map. */
	UFUNCTION(BlueprintCallable, Category = "Lab|World")
	static int32 SetRuntimeGrid(UWorld* World, int32 CellSize, float LoadingRange);
};
