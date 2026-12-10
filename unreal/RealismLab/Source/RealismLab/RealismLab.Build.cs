using UnrealBuildTool;

public class RealismLab : ModuleRules
{
	public RealismLab(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "HairStrandsCore", "AnimGraphRuntime", "AIModule", "UMG", "Slate", "SlateCore", "MoviePlayer", "RenderCore", "LevelSequence", "MovieScene", "MovieSceneTracks", "DLSSBlueprint", "Water", "Landscape" });
	}
}
