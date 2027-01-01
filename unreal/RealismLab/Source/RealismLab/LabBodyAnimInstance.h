#pragma once

#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNode_SequencePlayer.h"
#include "AnimNodes/AnimNode_CopyPoseFromMesh.h"
#include "AnimNodes/AnimNode_LayeredBoneBlend.h"
#include "AnimNodes/AnimNode_TwoWayBlend.h"
#include "AnimNodes/AnimNode_ApplyAdditive.h"
#include "Animation/AnimNodeSpaceConversions.h"
#include "BoneControllers/AnimNode_TwoBoneIK.h"
#include "LabBodyAnimInstance.generated.h"

/** Pieter's own bone lengths on a pose copied from the mannequin (see FLabBodyProxy::Evaluate); a node, so the hand
 *  IK after it works with the right arm lengths. */
USTRUCT()
struct FAnimNode_LabRefLengths : public FAnimNode_Base
{
	GENERATED_BODY()

	FPoseLink Source;
	float PitchDeg = 0.f, PitchW = 0.f;      // aim up/down: the upper body bends (before the IK, so the hands follow)
	float ArmsDeg = 0.f, HeadDeg = 0.f, LiftDeg = 0.f;      // pistol in the hand: both arms and the head up/down on top of that
	bool bDriven = false;                    // follows the mannequin: the pelvis goes up or down with the length of the legs
	virtual void Initialize_AnyThread(const FAnimationInitializeContext& Context) override { Source.Initialize(Context); }
	virtual void CacheBones_AnyThread(const FAnimationCacheBonesContext& Context) override { Source.CacheBones(Context); }
	virtual void Update_AnyThread(const FAnimationUpdateContext& Context) override { Source.Update(Context); }
	virtual void Evaluate_AnyThread(FPoseContext& Output) override;
};

/** The anim graph of LabBodyAnimInstance, built in code: the driver's bone rotations on Pieter's own bone lengths,
 *  upper body from a held-weapon pose (low ready) and an aim pose on top. */
USTRUCT()
struct FLabBodyProxy : public FAnimInstanceProxy
{
	GENERATED_BODY()

	FLabBodyProxy() = default;
	explicit FLabBodyProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual void Initialize(UAnimInstance* InAnimInstance) override;
	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
	virtual void UpdateAnimationNode(const FAnimationUpdateContext& InContext) override;
	virtual void CacheBones() override;
	virtual bool Evaluate(FPoseContext& Output) override;

	FAnimNode_CopyPoseFromMesh Copy;
	// swimming (Rafi 1-12): a whole-body clip over the driver's pose (treading water / swimming / climbing out)
	FAnimNode_SequencePlayer_Standalone Swim;
	FAnimNode_TwoWayBlend SwimBlend;
	UAnimSequenceBase* WantSwim = nullptr;
	bool bRestartSwim = false;     // PlayBody: the same clip again from the start (a second punch)
	float SwimW = 0.f, TargetSwim = 0.f;
	FAnimNode_SequencePlayer_Standalone Low;     // layer 0: weapon held forward at the hip (frozen frame)
	FAnimNode_SequencePlayer_Standalone Aim;     // layer 1: raised to the eye (right mouse)
	FAnimNode_LayeredBoneBlend Blend;            // low ready over the driver, local space (turns with the pelvis)
	FAnimNode_LayeredBoneBlend AimBlend;         // aim over that, mesh space: the gun points where the body faces
	FAnimNode_SequencePlayer_Standalone Act;     // one-shot upper-body action: fire kick, reload, hit reaction
	FAnimNode_LayeredBoneBlend ActBlend;
	UAnimSequenceBase* WantAct = nullptr;
	bool bRestartAct = false;
	bool bActLoop = false;         // SetUpperLoop: a held upper-body clip (carrying a body) instead of a one-shot
	float ActTime = 0.f, ActLen = 0.f, ActPeak = 0.f;
	// additive clips (fire kick, hit reactions: differences to a pose) go on top of everything with ApplyAdditive;
	// played as a pose they collapsed the upper body (Rafi 30-11: "bij schieten verdwijnt het bovenlijf")
	FAnimNode_SequencePlayer_Standalone Add;
	FAnimNode_ApplyAdditive AddApply;
	UAnimSequenceBase* WantAdd = nullptr;
	bool bRestartAdd = false;
	float AddTime = 0.f, AddLen = 0.f, AddPeak = 0.f;
	float AimPitch = 0.f;
	bool bGunInHand = false;     // the pistol hangs in the right hand (SetGunInHand)
	float RestDeg = 0.f, HeadRest = 0.f;
	bool bPitchAlways = false;   // first person: the upper body follows the view up/down also when not aiming
	// hands onto the gun (Rafi 30-11: "handen houden de wapens niet goed vast"): two-bone IK per arm, targets in world space
	FAnimNode_LabRefLengths Lengths;
	FAnimNode_ConvertLocalToComponentSpace ToCS;
	FAnimNode_TwoBoneIK IKR;
	FAnimNode_TwoBoneIK IKL;
	FAnimNode_ConvertComponentToLocalSpace ToLocal;        // degrees, the view's up/down: the upper body bends with it while aiming
	UAnimSequenceBase* WantLow = nullptr;
	UAnimSequenceBase* WantAim = nullptr;
	float Hold = 0.f, TargetHold = 0.f;          // 0 nothing in the hands .. 1 holding
	float Aiming = 0.f, TargetAim = 0.f;         // 0 low ready .. 1 aiming
	bool bLinked = false;
};

/**
 * Game M1/M2 (Rafi: "richten pas als je op rechtermuisknop klikt"): Pieter's body follows the Game Animation Sample's
 * mannequin (all locomotion); from the spine up it blends to a low-ready pose while an item is in the hand, and to the
 * aim pose while aiming. Set on the MetaHuman's Body component by ULabPlayerComponent; face and clothes follow the Body.
 */
UCLASS(Transient, NotBlueprintable)
class REALISMLAB_API ULabBodyAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	/** The mannequin that runs the sample's animation graph. */
	void SetDriver(USkeletalMeshComponent* Driver);
	/** Low = held pose, Aim = raised pose; nullptr Low: nothing in the hands (blends back to the driver's arms). */
	void SetHoldPoses(UAnimSequenceBase* Low, UAnimSequenceBase* AimPose);
	void SetAiming(bool bAiming);
	/** The view's pitch (degrees, + up): while aiming the upper body bends so the gun follows it. */
	void SetAimPitch(float Degrees, bool bAlways = false);
	/** Hands on the gun: wrist targets and elbow pole points in world space; Alpha 0 = the animation's own hand. */
	void SetHandTargets(float AlphaR, const FVector& R, const FVector& PoleR, float AlphaL, const FVector& L, const FVector& PoleL,
	                    bool bComponentSpace = false);
	/** The pistol sits in the right hand of the clip itself; the left hand closes round it (AlphaL). At rest the arms hang
	 *  RestPitch degrees lower than the clip and the head turns HeadPitch (both + up). */
	void SetGunInHand(float AlphaL, float RestPitch, float HeadPitch);
	/** Swimming: a looping whole-body clip over the mannequin's pose (crossfades in 0.3 s); nullptr = back to walking. */
	void SetSwim(UAnimSequenceBase* Clip, bool bLoop = true);
	/** Play a one-shot upper-body clip (from spine_01 up) over everything, at Weight; again restarts it. */
	void PlayAction(UAnimSequenceBase* Clip, float Weight = 1.f);
	/** Melee / takedown / dodge (13-12): a whole-body clip over the driver's pose (the swim channel), from the start.
	 *  Null blends back to the driver over 0.3 s. */
	void PlayBody(UAnimSequenceBase* Clip, bool bLoop = false);
	/** An upper-body clip held in a loop over the walk (carrying, dragging); null ends it. */
	void SetUpperLoop(UAnimSequenceBase* Clip);

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FLabBodyProxy(this); }
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override { delete static_cast<FLabBodyProxy*>(InProxy); }

private:
	FLabBodyProxy& Proxy() { return GetProxyOnGameThread<FLabBodyProxy>(); }
};
