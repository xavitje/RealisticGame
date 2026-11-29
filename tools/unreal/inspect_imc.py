"""M1: the keys of the Game Animation Sample (IMC_Sandbox), to tell Rafi how to play."""
import unreal

imc = unreal.load_asset("/Game/Input/IMC_Sandbox")
for m in imc.get_editor_property("default_key_mappings").get_editor_property("mappings") if hasattr(imc, "default_key_mappings") else imc.get_editor_property("mappings"):
    unreal.log_warning(f"[imc] {m.action.get_name() if m.action else None}: {m.key.export_text()}")
