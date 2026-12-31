using UnrealBuildTool;

public class RealismLab : ModuleRules
{
	public RealismLab(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "PhysicsCore", "InputCore", "EnhancedInput", "HairStrandsCore", "AnimGraphRuntime", "AIModule", "UMG", "Slate", "SlateCore", "MoviePlayer", "RenderCore", "RHI", "LevelSequence", "MovieScene", "UniversalObjectLocator", "MovieSceneTracks", "DLSSBlueprint", "Water", "Landscape", "AudioMixer", "OnlineSubsystem", "OnlineSubsystemUtils" });
		DynamicallyLoadedModuleNames.Add("OnlineSubsystemSteam");
	}
}
