#include "LabBodyAnimInstance.h"

#include "Animation/AnimNodeBase.h"

namespace
{
	constexpr float HoldSpeed = 5.f;      // per second: ±0.2 s to take an item in the hands or put it away
	constexpr float AimSpeed = 7.f;       // ±0.15 s to raise the weapon to the eye
}

void FLabBodyProxy::Initialize(UAnimInstance* InAnimInstance)
{
	FAnimInstanceProxy::Initialize(InAnimInstance);
	if (!bLinked)
	{
		// base: the whole body from the driver; layers from spine_01 up: low ready, then the aim pose on top
		Blend.BasePose.SetLinkNode(&Copy);
		Copy.bCopyCurves = true;
		Blend.BlendPoses.SetNum(1);
		Blend.BlendPoses[0].SetLinkNode(&Low);
		Blend.BlendWeights = {0.f};
		Blend.LayerSetup.SetNum(1);
		Blend.LayerSetup[0].BranchFilters = {FBranchFilter{TEXT("spine_01"), 0}};
		// local-space blend: the upper body turns with the pelvis at once (Rafi 29-11: in mesh space the spine stayed
		// behind for a moment when he turned, "knikje in het middel")
		Blend.bMeshSpaceRotationBlend = false;
		// aiming: mesh space, so the rifle points straight ahead whatever the legs do (30-11: in local space the aim
		// clip's own hip turn was lost and the rifle pointed 45 degrees left)
		AimBlend.BasePose.SetLinkNode(&Blend);
		AimBlend.BlendPoses.SetNum(1);
		AimBlend.BlendPoses[0].SetLinkNode(&Aim);
		AimBlend.BlendWeights = {0.f};
		AimBlend.LayerSetup.SetNum(1);
		AimBlend.LayerSetup[0].BranchFilters = {FBranchFilter{TEXT("spine_01"), 0}};
		AimBlend.bMeshSpaceRotationBlend = true;
		Low.SetLoopAnimation(true);
		Low.SetPlayRate(0.f);              // the walk-with-rifle clip, frozen: a steady low-ready pose
		Aim.SetLoopAnimation(true);
		bLinked = true;
	}
	FAnimationInitializeContext Ctx(this);
	AimBlend.Initialize_AnyThread(Ctx);
}

void FLabBodyProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
	Copy.PreUpdate(InAnimInstance);           // reads the driver's bones on the game thread
	if (WantLow && WantLow != Low.GetSequence())
	{
		Low.SetSequence(WantLow);
	}
	if (WantAim && WantAim != Aim.GetSequence())
	{
		Aim.SetSequence(WantAim);
	}
	Hold = FMath::FInterpConstantTo(Hold, TargetHold, DeltaSeconds, HoldSpeed);
	Aiming = FMath::FInterpConstantTo(Aiming, TargetAim, DeltaSeconds, AimSpeed);
	Blend.BlendWeights[0] = Low.GetSequence() ? Hold : 0.f;
	AimBlend.BlendWeights[0] = Aim.GetSequence() ? Hold * Aiming : 0.f;
}

void FLabBodyProxy::UpdateAnimationNode(const FAnimationUpdateContext& InContext)
{
	AimBlend.Update_AnyThread(InContext);
}

void FLabBodyProxy::CacheBones()
{
	FAnimInstanceProxy::CacheBones();
	FAnimationCacheBonesContext Ctx(this);
	AimBlend.CacheBones_AnyThread(Ctx);
}

bool FLabBodyProxy::Evaluate(FPoseContext& Output)
{
	AimBlend.Evaluate_AnyThread(Output);
	// Rafi 29-11: with the mannequin's bone lengths Pieter's torso collapsed ("kleiner, middenlijf in elkaar"): keep
	// the copied rotations but give every bone below the pelvis-root pair Pieter's own length (his reference pose).
	// The pelvis keeps the driver's translation: it carries the walk's up-and-down and the crouch.
	// (An IK Retargeter node did this properly but crashed when built in code, 29-11; shortcut until it runs.)
	const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
	for (FCompactPoseBoneIndex I : Output.Pose.ForEachBoneIndex())
	{
		if (I.GetInt() > 1)
		{
			Output.Pose[I].SetTranslation(Bones.GetRefPoseTransform(I).GetTranslation());
		}
	}
	return true;
}

void ULabBodyAnimInstance::SetDriver(USkeletalMeshComponent* Driver)
{
	Proxy().Copy.SourceMeshComponent = Driver;
	Proxy().Copy.bUseAttachedParent = false;
}

void ULabBodyAnimInstance::SetHoldPoses(UAnimSequenceBase* LowPose, UAnimSequenceBase* AimPose)
{
	if (LowPose)
	{
		Proxy().WantLow = LowPose;
		Proxy().WantAim = AimPose;
	}
	Proxy().TargetHold = LowPose ? 1.f : 0.f;
}

void ULabBodyAnimInstance::SetAiming(bool bAiming)
{
	Proxy().TargetAim = bAiming ? 1.f : 0.f;
}
