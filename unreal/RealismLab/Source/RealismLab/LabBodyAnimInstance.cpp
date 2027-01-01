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
		SwimBlend.A.SetLinkNode(&Copy);
		SwimBlend.B.SetLinkNode(&Swim);
		SwimBlend.Alpha = 0.f;
		Swim.SetLoopAnimation(true);
		Blend.BasePose.SetLinkNode(&SwimBlend);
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
		// blend depth 4: the aim clip's hip turn is spread over spine_01..spine_04 (25/50/75/100 %) instead of all on
		// spine_01; that one-bone twist pinched and bulged the waist in third person (Rafi 03-12)
		AimBlend.LayerSetup[0].BranchFilters = {FBranchFilter{TEXT("spine_01"), 4}};
		AimBlend.bMeshSpaceRotationBlend = true;
		ActBlend.BasePose.SetLinkNode(&AimBlend);
		ActBlend.BlendPoses.SetNum(1);
		ActBlend.BlendPoses[0].SetLinkNode(&Act);
		ActBlend.BlendWeights = {0.f};
		ActBlend.LayerSetup.SetNum(1);
		ActBlend.LayerSetup[0].BranchFilters = {FBranchFilter{TEXT("spine_01"), 0}};
		ActBlend.bMeshSpaceRotationBlend = true;
		Act.SetLoopAnimation(false);
		AddApply.Base.SetLinkNode(&ActBlend);
		AddApply.Additive.SetLinkNode(&Add);
		AddApply.Alpha = 0.f;
		Add.SetLoopAnimation(false);
		Lengths.Source.SetLinkNode(&AddApply);
		ToCS.LocalPose.SetLinkNode(&Lengths);
		IKR.ComponentPose.SetLinkNode(&ToCS);
		IKL.ComponentPose.SetLinkNode(&IKR);
		ToLocal.ComponentPose.SetLinkNode(&IKL);
		for (FAnimNode_TwoBoneIK* K : {&IKR, &IKL})
		{
			K->EffectorLocationSpace = BCS_WorldSpace;
			K->JointTargetLocationSpace = BCS_WorldSpace;
			K->bAllowStretching = false;
			K->Alpha = 0.f;
		}
		IKR.IKBone.BoneName = TEXT("hand_r");
		IKL.IKBone.BoneName = TEXT("hand_l");
		IKL.EffectorTarget = FBoneSocketTarget(TEXT("hand_r"));          // only used in bone space (SetGunInHand)
		IKL.JointTarget = FBoneSocketTarget(TEXT("lowerarm_l"));
		Low.SetLoopAnimation(true);
		Low.SetPlayRate(0.f);              // the walk-with-rifle clip, frozen: a steady low-ready pose
		Aim.SetLoopAnimation(true);
		bLinked = true;
	}
	FAnimationInitializeContext Ctx(this);
	ToLocal.Initialize_AnyThread(Ctx);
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
	if (WantSwim && (WantSwim != Swim.GetSequence() || bRestartSwim))
	{
		bRestartSwim = false;
		Swim.SetSequence(WantSwim);
		Swim.SetAccumulatedTime(0.f);
	}
	SwimW = FMath::FInterpConstantTo(SwimW, Swim.GetSequence() ? TargetSwim : 0.f, DeltaSeconds, 1.f / 0.3f);
	SwimBlend.Alpha = SwimW;
	Hold = FMath::FInterpConstantTo(Hold, TargetHold, DeltaSeconds, HoldSpeed);
	Aiming = FMath::FInterpConstantTo(Aiming, TargetAim, DeltaSeconds, AimSpeed);
	Blend.BlendWeights[0] = Low.GetSequence() ? Hold : 0.f;
	AimBlend.BlendWeights[0] = Aim.GetSequence() ? Hold * Aiming : 0.f;
	if (bRestartAct && WantAct)
	{
		bRestartAct = false;
		Act.SetSequence(WantAct);
		Act.SetLoopAnimation(bActLoop);
		Act.SetAccumulatedTime(0.f);
		ActTime = 0.f;
		ActLen = WantAct->GetPlayLength();
	}
	ActTime += DeltaSeconds;
	// in over 0.05 s, out over the last 0.2 s of the clip
	const float In = FMath::Clamp(ActTime / (bActLoop ? 0.3f : 0.05f), 0.f, 1.f), Out = bActLoop ? 1.f : FMath::Clamp((ActLen - ActTime) / 0.2f, 0.f, 1.f);
	ActBlend.BlendWeights[0] = Act.GetSequence() ? ActPeak * In * Out : 0.f;
	if (bRestartAdd && WantAdd)
	{
		bRestartAdd = false;
		Add.SetSequence(WantAdd);
		Add.SetAccumulatedTime(0.f);
		AddTime = 0.f;
		AddLen = WantAdd->GetPlayLength();
	}
	AddTime += DeltaSeconds;
	Lengths.PitchDeg = AimPitch;
	Lengths.PitchW = Hold * (bPitchAlways ? 1.f : Aiming);
	Lengths.ArmsDeg = Lengths.HeadDeg = Lengths.LiftDeg = 0.f;
	if (bGunInHand)
	{
		// looking up or down goes mostly with the arms and the head: with the whole upper body an officer close by stood bent
		// over his gun (Rafi 19-12)
		Lengths.ArmsDeg = 0.7f * AimPitch * Lengths.PitchW + RestDeg * Hold * (1.f - Aiming);
		Lengths.HeadDeg = 0.4f * AimPitch * Lengths.PitchW + HeadRest * Hold * (1.f - Aiming);
		Lengths.PitchW *= 0.3f;
		Lengths.LiftDeg = 8.f * Hold * Aiming;       // the sights at eye height (the clip holds them at the chin), the barrel stays level
	}
	AddApply.Alpha = Add.GetSequence() && AddTime < AddLen ? AddPeak * FMath::Clamp((AddLen - AddTime) / 0.1f, 0.f, 1.f) : 0.f;
}

void FLabBodyProxy::UpdateAnimationNode(const FAnimationUpdateContext& InContext)
{
	ToLocal.Update_AnyThread(InContext);
}

void FLabBodyProxy::CacheBones()
{
	FAnimInstanceProxy::CacheBones();
	FAnimationCacheBonesContext Ctx(this);
	ToLocal.CacheBones_AnyThread(Ctx);
}

bool FLabBodyProxy::Evaluate(FPoseContext& Output)
{
	ToLocal.Evaluate_AnyThread(Output);
	// Rafi 29-11: with the mannequin's bone lengths Pieter's torso collapsed ("kleiner, middenlijf in elkaar"): keep
	// the copied rotations but give every bone below the pelvis-root pair Pieter's own length (his reference pose).
	// The pelvis keeps the driver's translation: it carries the walk's up-and-down and the crouch.
	// (An IK Retargeter node did this properly but crashed when built in code, 29-11; shortcut until it runs.)
	// (the bone lengths are set in FAnimNode_LabRefLengths, before the hand IK)
	return true;
}

void ULabBodyAnimInstance::SetDriver(USkeletalMeshComponent* Driver)
{
	Proxy().Copy.SourceMeshComponent = Driver;
	Proxy().Copy.bUseAttachedParent = false;
	Proxy().Lengths.bDriven = Driver != nullptr;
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

void ULabBodyAnimInstance::SetSwim(UAnimSequenceBase* Clip, bool bLoop)
{
	if (Clip)
	{
		Proxy().WantSwim = Clip;
		Proxy().Swim.SetLoopAnimation(bLoop);
	}
	Proxy().TargetSwim = Clip ? 1.f : 0.f;
}

void ULabBodyAnimInstance::PlayAction(UAnimSequenceBase* Clip, float Weight)
{
	if (Clip && Clip->IsValidAdditive())
	{
		Proxy().WantAdd = Clip;
		Proxy().bRestartAdd = true;
		Proxy().AddPeak = Weight;
	}
	else if (Clip)
	{
		Proxy().WantAct = Clip;
		Proxy().bRestartAct = true;
		Proxy().ActPeak = Weight;
		Proxy().bActLoop = false;
	}
}

void ULabBodyAnimInstance::PlayBody(UAnimSequenceBase* Clip, bool bLoop)
{
	SetSwim(Clip, bLoop);
	Proxy().bRestartSwim = Clip != nullptr;
}

void ULabBodyAnimInstance::SetUpperLoop(UAnimSequenceBase* Clip)
{
	FLabBodyProxy& P = Proxy();
	if (Clip)
	{
		P.bActLoop = true;
		P.WantAct = Clip;
		P.bRestartAct = Clip != P.Act.GetSequence();
		P.ActPeak = 1.f;
	}
	else if (P.bActLoop)
	{
		P.bActLoop = false;
		P.ActTime = 0.05f;                 // In ramp full, Out ramp 1 -> 0 over the next 0.2 s
		P.ActLen = 0.25f;
	}
}

void ULabBodyAnimInstance::SetAimPitch(float Degrees, bool bAlways)
{
	Proxy().AimPitch = FMath::Clamp(Degrees, -70.f, 70.f);
	Proxy().bPitchAlways = bAlways;
}

void ULabBodyAnimInstance::SetGunInHand(float AlphaL, float RestPitch, float HeadPitch)
{
	FLabBodyProxy& P = Proxy();
	P.bGunInHand = true;
	P.RestDeg = RestPitch;
	P.HeadRest = HeadPitch;
	P.IKR.Alpha = 0.f;                 // the clip's own right arm, the gun hangs in it
	P.IKL.Alpha = AlphaL;              // the left wrist where the clip has it, seen from the right hand
	P.IKL.EffectorLocationSpace = BCS_BoneSpace;
	P.IKL.EffectorLocation = FVector(-0.6f, 5.8f, -5.9f);
	P.IKL.JointTargetLocationSpace = BCS_BoneSpace;      // its elbow stays where it is
	P.IKL.JointTargetLocation = FVector::ZeroVector;
}

void FAnimNode_LabRefLengths::Evaluate_AnyThread(FPoseContext& Output)
{
	Source.Evaluate(Output);
	const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
	for (FCompactPoseBoneIndex I : Output.Pose.ForEachBoneIndex())
	{
		if (I.GetInt() > 1)
		{
			Output.Pose[I].SetTranslation(Bones.GetRefPoseTransform(I).GetTranslation());
		}
	}
	// the pelvis height is made for Pieter's legs: short people floated, long ones sank into the street (1-1)
	// (not the first-person arms: they have no driver and hang from the camera)
	if (bDriven)
	{
		constexpr float PieterPelvis = 91.13f;
		FVector Pelvis = Output.Pose[FCompactPoseBoneIndex(1)].GetTranslation();
		Pelvis.Z *= Bones.GetRefPoseTransform(FCompactPoseBoneIndex(1)).GetTranslation().Z / PieterPelvis;
		Output.Pose[FCompactPoseBoneIndex(1)].SetTranslation(Pelvis);
	}
	// aim up/down (M2: the gun stayed level when looking up or down; first person looked over the sights): turn
	// spine_03 about the body's left-right axis (component X; MetaHuman faces +Y), arms, head and gun go along
	// (PitchDeg/PitchW set by the proxy each frame)
	auto BendBone = [&Output, &Bones](const TCHAR* Name, float Degrees)
	{
		const int32 Mesh = Bones.GetPoseBoneIndexForBoneName(Name);
		const FCompactPoseBoneIndex Bone = Mesh != INDEX_NONE ? Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mesh)) : FCompactPoseBoneIndex(INDEX_NONE);
		if (Bone == INDEX_NONE || FMath::Abs(Degrees) < 0.01f)
		{
			return;
		}
		FQuat Parent = FQuat::Identity;     // component-space rotation of the bone's parent
		for (FCompactPoseBoneIndex I = Output.Pose.GetParentBoneIndex(Bone); I != INDEX_NONE; I = Output.Pose.GetParentBoneIndex(I))
		{
			Parent = Output.Pose[I].GetRotation() * Parent;
		}
		const FQuat Bend(FVector(1.f, 0.f, 0.f), FMath::DegreesToRadians(Degrees));      // + = up (19-12: it was the wrong way round, he bent back to aim down)
		Output.Pose[Bone].SetRotation(Parent.Inverse() * Bend * Parent * Output.Pose[Bone].GetRotation());
	};
	BendBone(TEXT("spine_03"), PitchDeg * PitchW);
	BendBone(TEXT("upperarm_r"), ArmsDeg + LiftDeg);
	BendBone(TEXT("upperarm_l"), ArmsDeg + LiftDeg);
	BendBone(TEXT("hand_r"), -LiftDeg);
	BendBone(TEXT("hand_l"), -LiftDeg);
	BendBone(TEXT("neck_01"), HeadDeg);
}

void ULabBodyAnimInstance::SetHandTargets(float AlphaR, const FVector& R, const FVector& PoleR, float AlphaL, const FVector& L, const FVector& PoleL,
                                          bool bComponentSpace)
{
	FLabBodyProxy& P = Proxy();
	// component space for the first-person arms: they and the gun hang from the camera, so the targets do not move
	// when the view turns (world-space targets lagged a frame behind: the hands flew off the pistol, Rafi 30-11)
	for (FAnimNode_TwoBoneIK* K : {&P.IKR, &P.IKL})
	{
		K->EffectorLocationSpace = bComponentSpace ? BCS_ComponentSpace : BCS_WorldSpace;
		K->JointTargetLocationSpace = bComponentSpace ? BCS_ComponentSpace : BCS_WorldSpace;
	}
	P.bGunInHand = false;
	P.IKR.Alpha = AlphaR;
	P.IKR.EffectorLocation = R;
	P.IKR.JointTargetLocation = PoleR;
	P.IKL.Alpha = AlphaL;
	P.IKL.EffectorLocation = L;
	P.IKL.JointTargetLocation = PoleL;
}
