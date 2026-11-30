#pragma once

#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNode_SequencePlayer.h"
#include "AnimNodes/AnimNode_CopyPoseFromMesh.h"
#include "AnimNodes/AnimNode_LayeredBoneBlend.h"
#include "AnimNodes/AnimNode_ApplyAdditive.h"
#include "LabBodyAnimInstance.generated.h"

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
	FAnimNode_SequencePlayer_Standalone Low;     // layer 0: weapon held forward at the hip (frozen frame)
	FAnimNode_SequencePlayer_Standalone Aim;     // layer 1: raised to the eye (right mouse)
	FAnimNode_LayeredBoneBlend Blend;            // low ready over the driver, local space (turns with the pelvis)
	FAnimNode_LayeredBoneBlend AimBlend;         // aim over that, mesh space: the gun points where the body faces
	FAnimNode_SequencePlayer_Standalone Act;     // one-shot upper-body action: fire kick, reload, hit reaction
	FAnimNode_LayeredBoneBlend ActBlend;
	UAnimSequenceBase* WantAct = nullptr;
	bool bRestartAct = false;
	float ActTime = 0.f, ActLen = 0.f, ActPeak = 0.f;
	// additive clips (fire kick, hit reactions: differences to a pose) go on top of everything with ApplyAdditive;
	// played as a pose they collapsed the upper body (Rafi 30-11: "bij schieten verdwijnt het bovenlijf")
	FAnimNode_SequencePlayer_Standalone Add;
	FAnimNode_ApplyAdditive AddApply;
	UAnimSequenceBase* WantAdd = nullptr;
	bool bRestartAdd = false;
	float AddTime = 0.f, AddLen = 0.f, AddPeak = 0.f;
	float AimPitch = 0.f;        // degrees, the view's up/down: the upper body bends with it while aiming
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
	void SetAimPitch(float Degrees);
	/** Play a one-shot upper-body clip (from spine_01 up) over everything, at Weight; again restarts it. */
	void PlayAction(UAnimSequenceBase* Clip, float Weight = 1.f);

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FLabBodyProxy(this); }
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override { delete static_cast<FLabBodyProxy*>(InProxy); }

private:
	FLabBodyProxy& Proxy() { return GetProxyOnGameThread<FLabBodyProxy>(); }
};
