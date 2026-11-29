#include "LabBodyAnimInstance.h"

#include "Animation/AnimNodeBase.h"

namespace
{
	constexpr float BlendSpeed = 6.f;     // per second: ±0.2 s to raise or lower the weapon
}

void FLabBodyProxy::Initialize(UAnimInstance* InAnimInstance)
{
	FAnimInstanceProxy::Initialize(InAnimInstance);
	if (!bLinked)
	{
		// base: the whole body from the driver; layer 0: from spine_01 up, the hold pose
		Blend.BasePose.SetLinkNode(&Copy);
		Copy.bCopyCurves = true;
		Blend.BlendPoses.SetNum(1);
		Blend.BlendPoses[0].SetLinkNode(&Hold);
		Blend.BlendWeights = {0.f};
		Blend.LayerSetup.SetNum(1);
		Blend.LayerSetup[0].BranchFilters = {FBranchFilter{TEXT("spine_01"), 0}};
		// local-space blend: the upper body turns with the pelvis at once (Rafi 29-11: in mesh space the spine stayed
		// behind for a moment when he turned, "knikje in het middel")
		Blend.bMeshSpaceRotationBlend = false;
		Hold.SetLoopAnimation(true);
		bLinked = true;
	}
	FAnimationInitializeContext Ctx(this);
	Blend.Initialize_AnyThread(Ctx);
}

void FLabBodyProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
	Copy.PreUpdate(InAnimInstance);           // reads the driver's bones on the game thread
	if (WantHold && WantHold != Hold.GetSequence())
	{
		Hold.SetSequence(WantHold);
	}
	Weight = FMath::FInterpConstantTo(Weight, TargetWeight, DeltaSeconds, BlendSpeed);
	Blend.BlendWeights[0] = Hold.GetSequence() ? Weight : 0.f;
}

void FLabBodyProxy::UpdateAnimationNode(const FAnimationUpdateContext& InContext)
{
	Blend.Update_AnyThread(InContext);
}

void FLabBodyProxy::CacheBones()
{
	FAnimInstanceProxy::CacheBones();
	FAnimationCacheBonesContext Ctx(this);
	Blend.CacheBones_AnyThread(Ctx);
}

bool FLabBodyProxy::Evaluate(FPoseContext& Output)
{
	Blend.Evaluate_AnyThread(Output);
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

void ULabBodyAnimInstance::SetHoldPose(UAnimSequenceBase* Pose)
{
	if (Pose)
	{
		Proxy().WantHold = Pose;
	}
	Proxy().TargetWeight = Pose ? 1.f : 0.f;
}
