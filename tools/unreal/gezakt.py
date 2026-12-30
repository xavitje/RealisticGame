"""In a running game (console: py <this file>): pawns more than 4 m under street level, that fell through a road that was not loaded yet."""
import collections
import unreal as ue

w = ue.find_object(None, "/Game/Maps/Wereld.Wereld")          # no editor library here: it crashes the game
p = ue.GameplayStatics.get_all_actors_of_class(w, ue.Pawn)
low = [a for a in p if a.get_actor_location().z < -400]
ue.log_warning(f"[gezakt] {len(low)} of {len(p)} pawns " + str(dict(collections.Counter(a.get_class().get_name() for a in low)))
               + " " + str([tuple(round(v / 100) for v in a.get_actor_location().to_tuple()) for a in low[:8]]))
