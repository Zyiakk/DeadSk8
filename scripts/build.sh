#!/usr/bin/env bash
# Builds build/DeadSk8.pak (/Game/Mod/DeadSk8) and installs it to the game's Mods/. Usage: scripts/build.sh [--no-deploy]
# Steps: board textures (tools/ds_skin.py) and the built-in deck picture (tools/ds_deck.py) -> 0.2.0: the trick stamp's words
# (tools/ds_stamp.py; imported by scripts/import_stamps.py) -> stage 7: the sounds (sound_synth.py; imported with
# the board by scripts/import_sounds.py) -> board mesh in Blender (tools/blender/ds_board.py, from scripts/deadsk8/model.py) -> the
# rider's animations on her kit rig (tools/blender/ds_rider.py, read from AltUI's kit export in $EXTRACTED; scripts/deadsk8/anims.py spec)
# -> unit tests (incl. the 2D ride simulation) -> kit import (scripts/import_board.py) -> BPGen twice: the animations first (their own
# manifest beside the FBX files; the board's Blueprint names them), then augments, W_DS_Diag, BP_DS_Board, W_DS_Stamp, BP_DS_Caller, loader and
# mod tables -> kit test (scripts/test_ride_kit.py) -> Wine cook -> pak -> verify_modpak.py + scripts/verify_cooked.py -> Mods/.
# The game must be closed (ue.sh and wincook.sh refuse otherwise).
# Needs in the kit: /Game/Mod/TKA_BlueprintLoader/BlueprintToLoad_Struct and /Game/Project/Tables/DLC_Struct (stand-ins, never
# packed); in the game: Content/Paks/~mods/TKA_BlueprintLoader.pak. Stage 2: AltUI's S_AltUIModEntry, S_AltUIModField, BPI_AltUIMod
# and BPI_AltUIModFigure in the kit's Content/Mod/AltUI (never packed); stage 6: S_AltUIModVehicle and BPI_AltUIVehicle (followers' boards).
# Deploy: the game's file is removed before the `cp`, so a hardlink to the file elsewhere is never written through.
set -eo pipefail
source "$(dirname "$0")/../config.sh"
MOD=DeadSk8; H="$BUILD/deadsk8"; mkdir -p "$H"
T0=$(date +%s)
fail() { echo "$1 failed: $2"; tail -8 "$2" 2>/dev/null; exit 1; }

for f in Mod/TKA_BlueprintLoader/BlueprintToLoad_Struct Project/Tables/DLC_Struct Mod/AltUI/S_AltUIModEntry Mod/AltUI/S_AltUIModField \
         Mod/AltUI/BPI_AltUIMod Mod/AltUI/BPI_AltUIModFigure Mod/AltUI/S_AltUIModVehicle Mod/AltUI/BPI_AltUIVehicle; do
  [ -f "$KIT/Content/$f.uasset" ] || { echo "kit lacks /Game/$f (stand-in of the Blueprint Loader / game struct)"; exit 1; }; done
[ -f "$GAME/Mods/AltUI.pak" ] || { echo "AltUI.pak missing: $GAME/Mods/AltUI.pak (the page's interfaces come from it; the import check needs its file list)"; exit 1; }
[ -f "$GAME/Content/Paks/~mods/TKA_BlueprintLoader.pak" ] || { echo "Blueprint Loader pak missing: $GAME/Content/Paks/~mods/TKA_BlueprintLoader.pak"; exit 1; }

python3 "$W/tools/ds_skin.py" "$H/tex" > "$H/skin.log" 2>&1 || fail skin "$H/skin.log"
grep -q "SKIN OK 15$" "$H/skin.log" || fail skin "$H/skin.log"
python3 "$W/tools/ds_deck.py" "$H/tex" > "$H/deck.log" 2>&1 || fail deck "$H/deck.log"       # stage 2: the built-in deck picture
grep -q "DECK OK 1 files" "$H/deck.log" || fail deck "$H/deck.log"
# 0.2.0 task 7b: the trick stamp's words, white ink for the runtime tint (names.STAMP_WORDS)
NST=$(cd "$W/scripts" && python3 -c 'from deadsk8 import names; print(len(names.STAMP_WORDS))')
rm -rf "$H/stamp/words"
python3 "$W/tools/ds_stamp.py" "$H/stamp/words" > "$H/stamp.log" 2>&1 || fail stamps "$H/stamp.log"
grep -q "STAMPS OK: $NST words" "$H/stamp.log" || fail stamps "$H/stamp.log"
blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/ds_board.py" -- "$H" > "$H/board.log" 2>&1 || fail board "$H/board.log"
grep -E "^BOARD OK [0-9]+$" "$H/board.log" || fail board "$H/board.log"
# her riding pose and falls: our keys on the kit's rig (read at build time, never in the repo), checked against deck and ground
[ -f "$EXTRACTED/kit/female.fbx" ] || { echo "the kit's rig is missing: $EXTRACTED/kit/female.fbx (AltUI's kit export)"; exit 1; }
NFR=$(cd "$W/scripts" && python3 -c 'from deadsk8 import pose; print(pose.TOTAL)')
blender -b --factory-startup --python-exit-code 1 --python "$W/tools/blender/ds_rider.py" -- "$H/anim" > "$H/rider.log" 2>&1 || fail rider "$H/rider.log"
grep -E "^RIDER OK frames=$NFR falls=2$" "$H/rider.log" || fail rider "$H/rider.log"
python3 "$W/scripts/deadsk8/anims.py" spec "$H/anim" > /dev/null
# stage 7: the board's sounds, every sample computed (scripts/deadsk8/sound_synth.py)
NSND=$(cd "$W/scripts" && python3 -c 'from deadsk8 import sound; print(len(sound.SOUNDS))')
rm -rf "$H/sound"
python3 "$W/scripts/deadsk8/sound_synth.py" "$H/sound" > "$H/sound.log" 2>&1 || fail sounds "$H/sound.log"
grep -q "SOUNDS OK $NSND\$" "$H/sound.log" || fail sounds "$H/sound.log"
(cd "$W" && python3 -m unittest tests.test_board tests.test_model tests.test_ride tests.test_sim tests.test_gen tests.test_pose tests.test_rider tests.test_look tests.test_deck_art tests.test_grind tests.test_mirror tests.test_carry tests.test_follow tests.test_sounds tests.test_loose tests.test_spots tests.test_vert_bowl tests.test_stamp)

rm -rf "$KIT/Content/Mod/$MOD"
"$ALTUI_DEV/scripts/edtest.sh" "$W/scripts/import_board.py" "$W/scripts/import_sounds.py" "$W/scripts/import_stamps.py" > "$H/import.log" 2>&1 || fail import "$H/import.log"
grep -q "EDTEST PASS" "$H/import.log" && ! grep -q "EDTEST FAIL" "$H/import.log" || fail import "$H/import.log"
grep -q "EDTEST PASS sounds $NSND" "$H/import.log" || fail "sound import" "$H/import.log"
grep -q "EDTEST PASS stamps $NST" "$H/import.log" || fail "stamp import" "$H/import.log"
python3 "$W/assets/gen/gen_deadsk8.py"
# the animations first (their own manifest beside the FBX files): the board's Blueprint names them
"$ALTUI_DEV/scripts/ue.sh" "$UPROJECT" -run=TKA_BPGen.BPGen -manifest="$H/anim/manifest.txt" \
  -fastexit -unattended -nullrhi -nosplash -stdout > "$H/bpgen_anim.log" 2>&1 || true
grep -q "BPGEN manifest ok .*anims.json" "$H/bpgen_anim.log" || { grep -iE "error|BPGEN.*fail" "$H/bpgen_anim.log" | head; echo "bpgen (animations) failed: $H/bpgen_anim.log"; exit 1; }
! grep -q "BPGEN FAILED" "$H/bpgen_anim.log" || { echo "bpgen (animations) failed: $H/bpgen_anim.log"; exit 1; }
"$ALTUI_DEV/scripts/ue.sh" "$UPROJECT" -run=TKA_BPGen.BPGen -manifest="$W/assets/deadsk8_manifest.txt" \
  -fastexit -unattended -nullrhi -nosplash -stdout > "$H/bpgen_raw.log" 2>&1 || true
grep -q "BPGEN manifest ok .*93_deadsk8.json" "$H/bpgen_raw.log" || { grep -iE "error|BPGEN.*fail" "$H/bpgen_raw.log" | head; echo "bpgen failed: $H/bpgen_raw.log"; exit 1; }
! grep -E "BPGEN FAILED|BPGEN compiled .*(warnings|errors)=[1-9]" "$H/bpgen_raw.log" || { echo "BPGEN: compile warnings/errors present ($H/bpgen_raw.log)"; exit 1; }
! grep -q "LogBlueprint: Error" "$H/bpgen_raw.log" || { echo "BPGEN: blueprint errors on load"; grep "LogBlueprint: Error" "$H/bpgen_raw.log" | sort -u | head -5; exit 1; }
"$ALTUI_DEV/scripts/edtest.sh" "$W/scripts/test_ride_kit.py" > "$H/kit_ride.log" 2>&1 || fail "kit ride test" "$H/kit_ride.log"
grep -q "EDTEST PASS" "$H/kit_ride.log" && ! grep -q "EDTEST FAIL" "$H/kit_ride.log" || fail "kit ride test" "$H/kit_ride.log"
grep -E "EDTEST info (ride|look|carry|sound|spot|stamp) cases" "$H/kit_ride.log" | tail -6

rm -rf "$COOKED_WIN/Mod/$MOD"
"$ALTUI_DEV/scripts/wincook.sh" -cookdir=Mod/$MOD | tee "$H/cook.log"
RSP="$H/pak.rsp"; : > "$RSP"
(cd "$COOKED_WIN" && find "Mod/$MOD" -type f | sort) | while read -r f; do
  echo "\"$COOKED_WIN/$f\" \"../../../TheKillingAntidote/Content/$f\"" >> "$RSP"; done
PAK_ASSETS=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1] + "/scripts")
from deadsk8 import names; print(" ".join(names.pak_assets()))' "$W")
for a in $PAK_ASSETS; do
  grep -q "Mod/$MOD/$a.uasset" "$RSP" || { echo "missing in pak: $a"; exit 1; }; done
rm -f "$BUILD/$MOD.pak"
"$UNREALPAK" "$BUILD/$MOD.pak" -create="$RSP" 2>&1 | { grep -E "Added [0-9]+ files|Error|error" || true; } | tail -2 || true
[ -s "$BUILD/$MOD.pak" ] || { echo "UnrealPak failed: $BUILD/$MOD.pak missing or empty"; exit 1; }
# the loader row's struct comes from the Blueprint Loader's own pak: add its files to the game's list
FL="$H/game_filelist_with_loader.txt"; cp "$GAME_PAK_FILELIST" "$FL"
# stage 2: AltUI's interfaces and row structs come from AltUI.pak (never from ours): their files too
for P in "$GAME/Content/Paks/~mods/TKA_BlueprintLoader.pak" "$GAME/Mods/AltUI.pak"; do
python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from pak11_extract import Pak; p = Pak(sys.argv[2])
print("\n".join((p.mount + f).replace("../../../", "").replace("//", "/") for f in p.files))' "$ALTUI_DEV/scripts" "$P" >> "$FL"; done
GAME_PAK_FILELIST="$FL" python3 "$TKAINFO_DEV/scripts/verify_modpak.py" "$BUILD/$MOD.pak" > "$H/verify.log" 2>&1 || true
grep -q "VERIFY OK" "$H/verify.log" || fail verify "$H/verify.log"
python3 "$W/scripts/verify_cooked.py" "$BUILD/$MOD.pak"
# stage 2: AltUI's check of shared text IDs between mods' AltUI tables (our pak alone)
python3 "$ALTUI_DEV/scripts/mod_ui_check.py" "$BUILD/$MOD.pak" | tail -3
# a plain copy on purpose (never written through the hardlink into an archive copy); an archive step may link it again
if [[ " $* " != *" --no-deploy "* ]]; then
  ARC="${MOD_ARCHIVE:-}/library/_own/$MOD.pak"; LINKED=0; [ -e "$ARC" ] && [ "$ARC" -ef "$GAME/Mods/$MOD.pak" ] && LINKED=1
  rm -f "$GAME/Mods/$MOD.pak"; cp -v "$BUILD/$MOD.pak" "$GAME/Mods/"
  [ "$LINKED" = 0 ] || echo "note: Mods/$MOD.pak was a hardlink to $ARC and is a copy now; scripts/version.sh archives this build and links it again"
fi
echo "DEADSK8 OK $(( $(date +%s) - T0 )) s"
