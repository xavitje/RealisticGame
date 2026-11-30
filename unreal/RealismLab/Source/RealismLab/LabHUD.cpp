#include "LabHUD.h"

#include "Engine/Canvas.h"
#include "GameFramework/Pawn.h"
#include "LabPlayerComponent.h"

void ALabHUD::DrawHUD()
{
	Super::DrawHUD();
	const APawn* P = GetOwningPawn();
	const ULabPlayerComponent* L = P ? P->FindComponentByClass<ULabPlayerComponent>() : nullptr;
	static bool bLogged = false;
	if (!bLogged)
	{
		bLogged = true;
		UE_LOG(LogTemp, Warning, TEXT("[lab] HUD drawing (pawn %s, player component %d)"), P ? *P->GetName() : TEXT("-"), L != nullptr);
	}
	if (!L || L->GetGearInHand() == INDEX_NONE || !Canvas)
	{
		return;
	}
	const float S = Canvas->ClipY / 1080.f;           // same size on every screen height
	const FVector2D C(Canvas->ClipX * 0.5f, Canvas->ClipY * 0.5f);
	const FLinearColor White(1.f, 1.f, 1.f, 0.85f);
	const FLinearColor Shadow(0.f, 0.f, 0.f, 0.5f);
	auto Box = [&](float X, float Y, float W, float H)
	{
		DrawRect(Shadow, X - 1.f, Y - 1.f, W + 2.f, H + 2.f);
		DrawRect(White, X, Y, W, H);
	};
	const float Dot = 3.f * S;
	Box(C.X - Dot * 0.5f, C.Y - Dot * 0.5f, Dot, Dot);
	if (!L->IsAiming())
	{
		// hip: four short ticks around the dot, the spread you would have without aiming
		const float Gap = 14.f * S, Len = 8.f * S, T = 2.f * S;
		Box(C.X - T * 0.5f, C.Y - Gap - Len, T, Len);
		Box(C.X - T * 0.5f, C.Y + Gap, T, Len);
		Box(C.X - Gap - Len, C.Y - T * 0.5f, Len, T);
		Box(C.X + Gap, C.Y - T * 0.5f, Len, T);
	}
}
