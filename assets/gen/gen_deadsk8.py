"""Generates assets/93_deadsk8.json for BPGen. Order: what the kit's stubs of the game's classes lack (augments) -> the diagnostic
panel and the balance bar -> the board (names both) -> stage 5: the board spot (names the board) -> the save game -> 0.2.0: the
trick stamp's widget W_DS_Stamp -> the caller (names the board, the spot and the save game) -> AltUI's tables (name the
caller; stage 6: AltUI_Vehicles names the board) -> loader and mod tables (a row naming a class not built yet
cooks as null)."""
import os, sys

W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(W, "scripts"))
from deadsk8.paths import altui_dev
sys.path.insert(0, os.path.join(altui_dev(), "assets", "gen"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))      # ds_*.py next to this file (also when loaded by tests)
from bpdsl import datatable, write
import modui as mu
import ds_bp_diag, ds_bp_balance, ds_bp_board, ds_bp_spot, ds_bp_caller, ds_bp_stamp
from deadsk8 import names, ui as UI

BPL_STRUCT = "/Game/Mod/TKA_BlueprintLoader/BlueprintToLoad_Struct"
DLC_STRUCT = "/Game/Project/Tables/DLC_Struct"
VERSION = float(names.VERSION.rsplit(".", 1)[0])   # the mod table's number: 0.1 for 0.1.0 (stage 6 was 0.06)


def loader_table():
    return datatable(names.ROOT + "/TKA_BlueprintLoader", BPL_STRUCT, rows={names.MOD: {"Actor Class": names.CALLER_CLASS}})


def mod_table():
    return datatable(names.ROOT + "/TKA_Mod_Table", DLC_STRUCT,
                     rows={names.MOD: {"Caption": "DeadSk8", "Desc": "Skateboard", "Version": VERSION, "Tables": []}})


def altui_tables():
    """The page in AltUI's Mods tab (ui.py), on AltUI's row structs (in the kit, never packed)."""
    t = lambda name, struct, rows: datatable(names.ROOT + "/" + name, struct, rows=rows)
    return [t(mu.ENTRIES_TABLE, mu.ENTRY_STRUCT, UI.entry_rows(names.CALLER_CLASS)), t(mu.FIELDS_TABLE, mu.FIELD_STRUCT, UI.field_rows()),
            t(mu.VEHICLES_TABLE, mu.VEHICLE_STRUCT, UI.vehicle_rows(names.BOARD_CLASS))]          # stage 6: the board for followers


def build():
    return (ds_bp_board.augments() + [ds_bp_diag.panel(), ds_bp_balance.widget_bp(), ds_bp_board.board_bp(), ds_bp_spot.spot_bp(), ds_bp_caller.save_game(),
                                        ds_bp_stamp.widget_bp(), ds_bp_caller.caller_bp()]
            + altui_tables() + [loader_table(), mod_table()])


def main():
    assets_dir = os.path.join(W, "assets")
    write(os.path.join(assets_dir, "93_deadsk8.json"), build())
    with open(os.path.join(assets_dir, "deadsk8_manifest.txt"), "w") as f: f.write("93_deadsk8.json\n")


if __name__ == "__main__":
    main()
