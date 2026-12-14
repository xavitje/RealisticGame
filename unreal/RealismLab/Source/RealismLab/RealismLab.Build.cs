using UnrealBuildTool;

public class RealismLab : ModuleRules
{
	public RealismLab(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "HairStrandsCore", "AnimGraphRuntime", "AIModule", "UMG", "Slate", "SlateCore", "MoviePlayer", "RenderCore", "RHI", "LevelSequence", "MovieScene", "UniversalObjectLocator", "MovieSceneTracks", "DLSSBlueprint", "Water", "Landscape" });
	}
}
