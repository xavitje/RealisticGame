"""Kraak (stap 15): MensenLab GUI task that runs the worktree's make_people.py (with the <naam>_Bewaker uniform set)
for the given names, without touching this checkout's make_people.py. Run: python tools/people/run_ue.py "make_guards Henk_Bewaker ..."."""
import runpy
import sys

sys.argv = ["make_people"] + list(getattr(sys, "lab_argv", sys.argv)[1:])
runpy.run_path(r"D:/RG_k/tools/people/make_people.py", run_name="make_people_guards")  # not __main__: it quits the editor
