#include "LabGameMode.h"

#include "LabCharacter.h"

ALabGameMode::ALabGameMode()
{
	DefaultPawnClass = ALabCharacter::StaticClass();
}
