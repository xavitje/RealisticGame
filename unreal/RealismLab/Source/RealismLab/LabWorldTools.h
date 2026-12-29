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

	/** Zee (10-12): a new Landscape from a height grid, so the Water plugin's CPU queries (buoyancy, swimming) find a
	 *  sea floor; they read depth only from an ALandscape, else r.Water.OceanFallbackDepth. Editor only.
	 *  Origin = world position of vertex (0,0); QuadSize in cm; components of 63x63 quads, so the grid is
	 *  (ComponentsX*63+1) x (ComponentsY*63+1) heights in cm relative to Origin.Z, row by row (Y outer), within +-256 m.
	 *  World Partition maps get streaming proxies of GridSizeInComponents. Returns the landscape or None.
	 *  Python: unreal.LabWorldTools.create_landscape_from_heights(world, origin, 5000, 8, 2, heights, mat, 2) */
	UFUNCTION(BlueprintCallable, Category = "Lab|World")
	static class ALandscape* CreateLandscapeFromHeights(UWorld* World, FVector Origin, float QuadSize, int32 ComponentsX,
		int32 ComponentsY, const TArray<float>& HeightsCm, class UMaterialInterface* Material, int32 GridSizeInComponents);
};
