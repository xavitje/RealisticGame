"""Diagnosis (N7 v2, Rafi: "in Play no house is right"): start Play-In-Editor on the district, let streaming settle,
take a game screenshot from the player's view, write what is loaded, quit. Run via init_unreal task 'district_pie'."""
import unreal

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
state = {"f": 0}


def tick(dt):
    state["f"] += 1
    f = state["f"]
    if f == 30:
        les.editor_request_begin_play()
    if f == 900:
        w = unreal.EditorLevelLibrary.get_game_world()
        unreal.SystemLibrary.execute_console_command(w, "HighResShot 1920x1080")
        acts = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Actor) if w else []
        names = [a.get_class().get_name() for a in acts]
        tiles = sum(1 for a in acts if a.get_actor_label().startswith("Tile_")) if acts else 0
        unreal.log_warning(f"[ue] PIE: {len(acts)} actors, tiles loaded {tiles}, HLOD actors "
                           f"{sum(1 for n in names if 'HLOD' in n)}")
    if f == 1000:
        les.editor_request_end_play()
    if f == 1100:
        unreal.unregister_slate_post_tick_callback(h)
        unreal.SystemLibrary.quit_editor()


h = unreal.register_slate_post_tick_callback(tick)
