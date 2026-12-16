#include "LabKeypadView.h"

#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "UObject/UObjectIterator.h"
#include "Components/TextRenderComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "LabKeypadInput.h"
#include "LabPlayerComponent.h"
#include "MuseumDoor.h"

namespace
{
	const TCHAR* KeyText[12] = {TEXT("1"), TEXT("2"), TEXT("3"), TEXT("4"), TEXT("5"), TEXT("6"), TEXT("7"), TEXT("8"), TEXT("9"), TEXT("*"), TEXT("0"), TEXT("#")};
	// the key grid and the two LEDs on the CC0 keypad (assets/museum_props/keypad.glb), as fractions of its face:
	// across from the viewer's left, up from the bottom (measured on a front render, 1-12)
	const float ColFrac[3] = {0.292f, 0.5f, 0.708f};
	const float RowFrac[4] = {0.675f, 0.530f, 0.383f, 0.236f};
	const float LedFrac[2] = {0.193f, 0.44f};
	constexpr float LedRow = 0.872f;
}

ALabKeypadView::ALabKeypadView()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	Cam = CreateDefaultSubobject<UCameraComponent>(TEXT("Cam"));
	Cam->SetupAttachment(GetRootComponent());
	Cam->SetFieldOfView(40.f);
	// a fixed exposure for the close-up (1-12: switching to this view the wall came out white, 205/255): EV100 10, a
	// shaded wall by day, written as luminance like build_life.exposure (0.125 * 2^EV cd/m2)
	FPostProcessSettings& PP = Cam->PostProcessSettings;
	PP.bOverride_AutoExposureMethod = PP.bOverride_AutoExposureMinBrightness = PP.bOverride_AutoExposureMaxBrightness = true;
	PP.bOverride_AutoExposureBias = PP.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	PP.AutoExposureMethod = AEM_Histogram;
	PP.AutoExposureApplyPhysicalCameraExposure = false;
	PP.AutoExposureBias = 0.f;
	PP.AutoExposureMinBrightness = PP.AutoExposureMaxBrightness = 0.125f * FMath::Pow(2.f, 10.f);
	Cam->PostProcessBlendWeight = 1.f;
	bReplicates = false;
}

bool ALabKeypadView::Begin(APlayerController* PC, AMuseumDoor* InDoor)
{
	if (!PC || !InDoor)
	{
		return false;
	}
	Player = PC;
	Answer = 0;
	Door = InDoor;
	// the keypad prop on the wall next to this door: the nearest keypad mesh within 3 m of where you stand, a single
	// actor or one instance of the museum's instanced props (APropInstances)
	const FVector Use = InDoor->UsePoint->GetComponentLocation();
	const UStaticMesh* Mesh = nullptr;
	FTransform T;
	float BestD = 300.f;
	for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
	{
		UStaticMeshComponent* M = *It;
		if (M->GetWorld() != GetWorld() || !M->GetStaticMesh() || !M->GetStaticMesh()->GetName().Contains(TEXT("keypad")))
		{
			continue;
		}
		if (const UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(M))
		{
			for (int32 i = 0; i < I->GetInstanceCount(); ++i)
			{
				FTransform W;
				I->GetInstanceTransform(i, W, true);
				const float D = FVector::Dist(W.GetLocation(), Use);
				if (D < BestD)
				{
					BestD = D;
					Mesh = M->GetStaticMesh();
					T = W;
					Pad = M->GetOwner();
				}
			}
		}
		else if (FVector::Dist(M->GetComponentLocation(), Use) < BestD)
		{
			BestD = FVector::Dist(M->GetComponentLocation(), Use);
			Mesh = M->GetStaticMesh();
			T = M->GetComponentTransform();
			Pad = M->GetOwner();
		}
	}
	if (!Mesh)
	{
		UE_LOG(LogTemp, Warning, TEXT("[keypad] no keypad mesh within 3 m of %s: the keypad on screen"), *InDoor->GetName());
		return false;
	}
	const FBox B = Mesh->GetBoundingBox();
	const FVector Ext = B.GetExtent();
	// local axes: the thinnest is the depth, the longest is up (13 x 9 x 4 cm)
	int32 Thin = 0, Tall = 0;
	for (int32 i = 1; i < 3; ++i)
	{
		Thin = Ext[i] < Ext[Thin] ? i : Thin;
		Tall = Ext[i] > Ext[Tall] ? i : Tall;
	}
	const int32 Across = 3 - Thin - Tall;
	FVector Axis(0.f);
	Axis[Thin] = 1.f;
	// the face is the side that looks towards the player at the door
	const FVector Out = T.TransformVectorNoScale(Axis);
	const float Sign = FVector::DotProduct(Out, PC->GetPawn() ? PC->GetPawn()->GetActorLocation() - T.GetLocation() : Use - T.GetLocation()) >= 0.f ? 1.f : -1.f;
	Face = Out * Sign;
	auto At = [&](float FA, float FU)
	{
		FVector L = B.GetCenter();
		L[Thin] = Sign > 0.f ? B.Max[Thin] : B.Min[Thin];
		L[Across] = FMath::Lerp(B.Min[Across], B.Max[Across], FA);
		L[Tall] = FMath::Lerp(B.Min[Tall], B.Max[Tall], FU);
		return T.TransformPosition(L) + Face * 0.15f;
	};
	// left to right as the player sees it (the mesh may be mirrored)
	const FVector Right = FVector::CrossProduct(FVector::UpVector, -Face).GetSafeNormal();
	const bool bFlip = FVector::DotProduct(At(1.f, 0.5f) - At(0.f, 0.5f), Right) < 0.f;
	for (int32 r = 0; r < 4; ++r)
	{
		for (int32 c = 0; c < 3; ++c)
		{
			KeyAt[r * 3 + c] = At(bFlip ? 1.f - ColFrac[c] : ColFrac[c], RowFrac[r]);
		}
	}
	const float KeySize = FVector::Dist(KeyAt[0], KeyAt[1]);
	const FRotator Facing = Face.Rotation();
	for (int32 k = 0; k < 12; ++k)
	{
		// the printed digit on each key
		UTextRenderComponent* L = NewObject<UTextRenderComponent>(this);
		L->SetupAttachment(GetRootComponent());
		L->RegisterComponent();
		L->SetWorldLocationAndRotation(KeyAt[k], Facing);
		L->SetText(FText::FromString(KeyText[k]));
		L->SetHorizontalAlignment(EHTA_Center);
		L->SetVerticalAlignment(EVRTA_TextCenter);
		L->SetWorldSize(KeySize * 0.55f);
		L->SetTextRenderColor(FColor(225, 225, 220));
		Labels.Add(L);
	}
	for (int32 i = 0; i < 2; ++i)
	{
		UPointLightComponent* P = NewObject<UPointLightComponent>(this);
		P->SetupAttachment(GetRootComponent());
		P->RegisterComponent();
		P->SetWorldLocation(At(bFlip ? 1.f - LedFrac[i] : LedFrac[i], LedRow) + Face * 0.4f);
		P->SetAttenuationRadius(6.f);
		P->SetIntensity(0.f);
		P->SetCastShadows(false);
		Led[i] = P;
	}
	// how many digits are in: small dots right of the LEDs
	Dots = NewObject<UTextRenderComponent>(this);
	Dots->SetupAttachment(GetRootComponent());
	Dots->RegisterComponent();
	Dots->SetWorldLocationAndRotation(At(bFlip ? 1.f - 0.72f : 0.72f, LedRow), Facing);
	Dots->SetHorizontalAlignment(EHTA_Center);
	Dots->SetVerticalAlignment(EVRTA_TextCenter);
	Dots->SetWorldSize(KeySize * 0.45f);
	Dots->SetTextRenderColor(FColor(90, 255, 120));
	Dots->SetText(FText::FromString(TEXT("")));
	UE_LOG(LogTemp, Warning, TEXT("[keypad] %s: keypad %.0f cm from the use point, face %s"), *InDoor->GetName(), BestD, *Face.ToString());
	// the camera ~55 cm in front of the keypad, looking at it: the view glides there from the player's eyes
	const FVector Mid = (KeyAt[1] + KeyAt[10]) * 0.5f;
	SetActorLocationAndRotation(Mid + Face * 55.f, (-Face).Rotation());     // the whole keypad and a bit of wall (32 cm: only the keys)
	{
		FHitResult H;
		FCollisionQueryParams Q(TEXT("KeypadView"), true);
		if (PC->GetPawn()) Q.AddIgnoredActor(PC->GetPawn());
		const bool bHit = GetWorld()->LineTraceSingleByChannel(H, GetActorLocation(), Mid, ECC_Visibility, Q);
		UE_LOG(LogTemp, Warning, TEXT("[keypad] mid %s cam %s, mesh scale %s, between: %s"), *Mid.ToString(), *GetActorLocation().ToString(),
			*T.GetScale3D().ToString(), bHit && H.GetActor() ? *FString::Printf(TEXT("%s at %.0f cm"), *H.GetActor()->GetName(), H.Distance) : TEXT("nothing"));
	}
	Before = PC->GetViewTarget();
	if (APawn* Body = PC->GetPawn())
	{
		TArray<AActor*> Own;
		Body->GetAttachedActors(Own, true, true);
		Own.Add(Body);
		for (AActor* A : Own)
		{
			if (!PC->HiddenActors.Contains(A))
			{
				PC->HiddenActors.Add(A);
				Hid.Add(A);
			}
		}
	}
	PC->SetViewTargetWithBlend(this, 0.35f, VTBlend_EaseInOut, 2.f);
	Input = CreateWidget<ULabKeypadInput>(PC, ULabKeypadInput::StaticClass());
	Input->View = this;
	Input->AddToViewport(20);
	FInputModeUIOnly M;
	M.SetWidgetToFocus(Input->TakeWidget());
	PC->SetInputMode(M);
	PC->SetShowMouseCursor(true);
	return true;
}

void ALabKeypadView::End()
{
	if (Input)
	{
		Input->RemoveFromParent();
		Input = nullptr;
	}
	if (APlayerController* PC = Player.Get())
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
		for (const TWeakObjectPtr<AActor>& A : Hid)
		{
			PC->HiddenActors.Remove(A.Get());
		}
		Hid.Reset();
		if (PC->GetPawn())
		{
			PC->SetViewTargetWithBlend(Before.IsValid() ? Before.Get() : PC->GetPawn(), 0.3f, VTBlend_EaseInOut, 2.f);
		}
	}
	SetLifeSpan(0.5f);       // the LEDs stay a moment while the view glides back
	bDone = true;
}

void ALabKeypadView::SetLed(int32 Which, const FLinearColor& Color, float Seconds)
{
	if (Led[Which])
	{
		Led[Which]->SetLightColor(Color);
		Led[Which]->SetIntensity(30.f);
		LedLeft[Which] = Seconds;
	}
}

void ALabKeypadView::PressKey(int32 Index)
{
	if (bDone || Index < 0 || Index > 11)
	{
		return;
	}
	PressedLeft[Index] = 0.15f;
	Answer = 0;
	SetLed(0, FLinearColor(0.2f, 1.f, 0.3f), 0.12f);
	if (Index == 9)              // *: clear
	{
		Typed.Empty();
	}
	else if (Index == 11)        // #: send
	{
		Submit();
		return;
	}
	else if (Typed.Len() < 8)
	{
		Typed += KeyText[Index];
	}
	if (Dots)
	{
		Dots->SetText(FText::FromString(FString::ChrN(Typed.Len(), TEXT('*'))));
	}
	if (Typed.Len() == 4)        // four digits: sent at once, as most door keypads do
	{
		Submit();
	}
}

void ALabKeypadView::Submit()
{
	const APlayerController* PC = Player.Get();
	ULabPlayerComponent* L = PC && PC->GetPawn() ? PC->GetPawn()->FindComponentByClass<ULabPlayerComponent>() : nullptr;
	if (L && Door.IsValid() && !Typed.IsEmpty())
	{
		L->ServerEnterCode(Door.Get(), Typed);
	}
}

void ALabKeypadView::Result(bool bOk)
{
	Sent = Typed;
	Answer = bOk ? 1 : -1;
	Typed.Empty();
	if (Dots)
	{
		Dots->SetText(FText::FromString(TEXT("")));
	}
	if (bOk)
	{
		SetLed(0, FLinearColor(0.1f, 1.f, 0.2f), 1.f);
		FTimerHandle H;
		GetWorldTimerManager().SetTimer(H, this, &ALabKeypadView::End, 0.6f, false);
	}
	else
	{
		Blink = 1.2f;            // the red LED blinks three times
	}
}

void ALabKeypadView::ClickAt(const FVector2D& Screen)
{
	APlayerController* PC = Player.Get();
	FVector O, D;
	if (!PC || !PC->DeprojectScreenPositionToWorld(Screen.X, Screen.Y, O, D))
	{
		return;
	}
	// where the click ray meets the keypad's face; the nearest key within half a key's width
	const float Den = FVector::DotProduct(D, Face);
	if (FMath::Abs(Den) < 1e-4f)
	{
		return;
	}
	const FVector Hit = O + D * (FVector::DotProduct(KeyAt[4] - O, Face) / Den);
	const float Half = FVector::Dist(KeyAt[0], KeyAt[1]) * 0.55f;
	for (int32 k = 0; k < 12; ++k)
	{
		if (FVector::Dist(Hit, KeyAt[k]) < Half)
		{
			PressKey(k);
			return;
		}
	}
}

void ALabKeypadView::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	for (int32 i = 0; i < 2; ++i)
	{
		if (LedLeft[i] > 0.f && (LedLeft[i] -= DeltaSeconds) <= 0.f && Led[i])
		{
			Led[i]->SetIntensity(0.f);
		}
	}
	if (Blink > 0.f)
	{
		Blink -= DeltaSeconds;
		const bool bOn = FMath::Fmod(Blink, 0.4f) > 0.2f;
		if (Led[1])
		{
			Led[1]->SetLightColor(FLinearColor(1.f, 0.05f, 0.02f));
			Led[1]->SetIntensity(bOn && Blink > 0.f ? 40.f : 0.f);
		}
	}
	for (int32 k = 0; k < Labels.Num(); ++k)
	{
		// a pressed key lights up for a moment
		PressedLeft[k] = FMath::Max(0.f, PressedLeft[k] - DeltaSeconds);
		Labels[k]->SetTextRenderColor(PressedLeft[k] > 0.f ? FColor(120, 255, 140) : FColor(225, 225, 220));
	}
}
