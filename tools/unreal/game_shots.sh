#!/bin/sh
# Game M0: player screenshots from inside the game, e.g.  sh tools/unreal/game_shots.sh front -LabTurn=150
# (a screen grab caught whatever window was in front)
name=$1; shift
out="D:/RealisticGame/renders/m0_shot_$name.png"
rm -f "$out"
python tools/unreal/game_peek.py 280 renders/m0_grab.png -LabShot=${LABSHOT:-90} "-LabShotFile=$out" "$@" > /dev/null
[ -f "$out" ] && echo "$out" || { echo "no screenshot"; grep "\[lab\]" unreal/RealismLab/Saved/Logs/lab_game_peek.log | tail -2; }
