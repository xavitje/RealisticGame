#include "LabWorldTools.h"

#include "Engine/World.h"
#include "UObject/UnrealType.h"
#include "WorldPartition/WorldPartition.h"
#include "Landscape.h"
#if WITH_EDITOR
#include "LandscapeInfo.h"
#include "LandscapeSubsystem.h"
#endif

namespace
{
	// Walks the runtime hash by reflection (its grids are protected and not Python-visible) and sets every numeric
	// property named CellSize / LoadingRange. Only follows objects owned by the hash, so it cannot wander into the level.
	int32 Visit(void* Data, const UStruct* Type, UObject* Root, int32 Cell, float Range, int32 Depth)
	{
		if (!Data || Depth > 6)
		{
			return 0;
		}
		int32 Set = 0;
		for (TFieldIterator<FProperty> It(Type); It; ++It)
		{
			FProperty* P = *It;
			const FName N = P->GetFName();
			if (FNumericProperty* Num = CastField<FNumericProperty>(P); Num && (N == "CellSize" || N == "LoadingRange"))
			{
				void* V = Num->ContainerPtrToValuePtr<void>(Data);
				const double Value = N == "CellSize" ? Cell : Range;
				Num->IsFloatingPoint() ? Num->SetFloatingPointPropertyValue(V, Value) : Num->SetIntPropertyValue(V, (int64)Value);
				UE_LOG(LogTemp, Warning, TEXT("[ue] %s.%s = %.0f"), *Type->GetName(), *N.ToString(), Value);
				++Set;
			}
			else if (FStructProperty* S = CastField<FStructProperty>(P))
			{
				Set += Visit(S->ContainerPtrToValuePtr<void>(Data), S->Struct, Root, Cell, Range, Depth + 1);
			}
			else if (FArrayProperty* A = CastField<FArrayProperty>(P))
			{
				FScriptArrayHelper Arr(A, A->ContainerPtrToValuePtr<void>(Data));
				for (int32 i = 0; i < Arr.Num(); ++i)
				{
					if (FStructProperty* IS = CastField<FStructProperty>(A->Inner))
					{
						Set += Visit(Arr.GetRawPtr(i), IS->Struct, Root, Cell, Range, Depth + 1);
					}
					else if (FObjectPropertyBase* IO = CastField<FObjectPropertyBase>(A->Inner))
					{
						UObject* O = IO->GetObjectPropertyValue(Arr.GetRawPtr(i));
						if (O && O->IsIn(Root))
						{
							Set += Visit(O, O->GetClass(), Root, Cell, Range, Depth + 1);
						}
					}
				}
			}
			else if (FObjectPropertyBase* OP = CastField<FObjectPropertyBase>(P))
			{
				UObject* O = OP->GetObjectPropertyValue_InContainer(Data);
				if (O && O->IsIn(Root))
				{
					Set += Visit(O, O->GetClass(), Root, Cell, Range, Depth + 1);
				}
			}
		}
		return Set;
	}
}

int32 ULabWorldTools::SetRuntimeGrid(UWorld* World, int32 CellSize, float LoadingRange)
{
	UWorldPartition* WP = World ? World->GetWorldPartition() : nullptr;
	if (!WP)
	{
		UE_LOG(LogTemp, Error, TEXT("[ue] SetRuntimeGrid: no World Partition"));
		return 0;
	}
	FObjectPropertyBase* HashProp = CastField<FObjectPropertyBase>(WP->GetClass()->FindPropertyByName("RuntimeHash"));
	UObject* Hash = HashProp ? HashProp->GetObjectPropertyValue_InContainer(WP) : nullptr;
	if (!Hash)
	{
		UE_LOG(LogTemp, Error, TEXT("[ue] SetRuntimeGrid: no RuntimeHash on %s"), *WP->GetClass()->GetName());
		return 0;
	}
	Hash->Modify();
	const int32 Set = Visit(Hash, Hash->GetClass(), Hash, CellSize, LoadingRange, 0);
	UE_LOG(LogTemp, Warning, TEXT("[ue] SetRuntimeGrid on %s: %d values set"), *Hash->GetClass()->GetName(), Set);
	if (Set)
	{
		WP->MarkPackageDirty();
	}
	return Set;
}

ALandscape* ULabWorldTools::CreateLandscapeFromHeights(UWorld* World, FVector Origin, float QuadSize, int32 ComponentsX,
	int32 ComponentsY, const TArray<float>& HeightsCm, UMaterialInterface* Material, int32 GridSizeInComponents)
{
#if WITH_EDITOR
	constexpr int32 Quads = 63;          // per component (one section)
	constexpr double ScaleZ = 100.0;     // landscape Z scale: +-256 m in 1/128 m steps
	const int32 SX = ComponentsX * Quads + 1, SY = ComponentsY * Quads + 1;
	if (!World || ComponentsX < 1 || ComponentsY < 1 || QuadSize <= 0.f || HeightsCm.Num() != SX * SY)
	{
		UE_LOG(LogTemp, Error, TEXT("[ue] CreateLandscapeFromHeights: need %d x %d heights, got %d"), SX, SY, HeightsCm.Num());
		return nullptr;
	}
	TArray<uint16> Data;
	Data.SetNumUninitialized(SX * SY);
	for (int32 i = 0; i < Data.Num(); ++i)
	{
		Data[i] = (uint16)FMath::Clamp(FMath::RoundToInt(32768.0 + HeightsCm[i] / ScaleZ * 128.0), 0, 65535);
	}
	TMap<FGuid, TArray<uint16>> Heights;
	Heights.Add(FGuid(), MoveTemp(Data));
	TMap<FGuid, TArray<FLandscapeImportLayerInfo>> Layers;
	Layers.Add(FGuid(), TArray<FLandscapeImportLayerInfo>());
	ALandscape* Landscape = World->SpawnActor<ALandscape>(Origin, FRotator::ZeroRotator);
	if (!Landscape)
	{
		return nullptr;
	}
	Landscape->LandscapeMaterial = Material;
	Landscape->SetActorRelativeScale3D(FVector(QuadSize, QuadSize, ScaleZ));
	Landscape->Import(FGuid::NewGuid(), 0, 0, SX - 1, SY - 1, 1, Quads, Heights, TEXT(""), Layers,
		ELandscapeImportAlphamapType::Additive, TArrayView<const FLandscapeLayer>());
	ULandscapeInfo* Info = Landscape->GetLandscapeInfo();
	ULandscapeSubsystem* Sub = World->GetSubsystem<ULandscapeSubsystem>();
	if (Info && Sub && Sub->IsGridBased() && GridSizeInComponents > 0)
	{
		Sub->ChangeGridSize(Info, GridSizeInComponents);
	}
	UE_LOG(LogTemp, Warning, TEXT("[ue] CreateLandscapeFromHeights: %d x %d verts, quad %.0f cm, proxies of %d"), SX, SY, QuadSize, GridSizeInComponents);
	return Landscape;
#else
	return nullptr;
#endif
}
