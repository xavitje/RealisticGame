#include "LabWorldTools.h"

#include "Engine/World.h"
#include "UObject/UnrealType.h"
#include "WorldPartition/WorldPartition.h"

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
