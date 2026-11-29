#pragma once

#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNode_SequencePlayer.h"
#include "AnimNodes/AnimNode_CopyPoseFromMesh.h"
#include "AnimNodes/AnimNode_LayeredBoneBlend.h"
#include "LabBodyAnimInstance.generated.h"

/** The anim graph of LabBodyAnimInstance, built in code: the driver's bone rotations on Pieter's own bone lengths,
 *  upper body from the hold pose. */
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
	FAnimNode_SequencePlayer_Standalone Hold;
	FAnimNode_LayeredBoneBlend Blend;
	UAnimSequenceBase* WantHold = nullptr;
	float Weight = 0.f;            // 0 nothing in the hands .. 1 holding/aiming
	float TargetWeight = 0.f;
	bool bLinked = false;
};

/**
 * Game M1 (Rafi: "gepakte gear zonder richtpose"): Pieter's body follows the Game Animation Sample's mannequin (all
 * locomotion), but from the spine up it blends to a weapon pose while an item is in the hand. Set on the MetaHuman's
 * Body component by ULabPlayerComponent; the face and clothes follow the Body (leader pose).
 */
UCLASS(Transient, NotBlueprintable)
class REALISMLAB_API ULabBodyAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	/** The mannequin that runs the sample's animation graph. */
	void SetDriver(USkeletalMeshComponent* Driver);
	/** nullptr: no hold pose (blends back to the driver's arms). */
	void SetHoldPose(UAnimSequenceBase* Pose);

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FLabBodyProxy(this); }
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override { delete static_cast<FLabBodyProxy*>(InProxy); }

private:
	FLabBodyProxy& Proxy() { return GetProxyOnGameThread<FLabBodyProxy>(); }
};
