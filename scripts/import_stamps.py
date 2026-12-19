"""Editor script (AltUI edtest.sh, after import_board.py): 0.2.0 task 7b, the trick stamp's words (tools/ds_stamp.py, white ink with a
dark halo, build/deadsk8/stamp/words/T_DS_Stamp_<Name>.png) as UI textures names.STAMP_TEX: no mips, UserInterface2D (TC_EDITOR_ICON),
sRGB, the UI texture group, never streamed (W_DS_Stamp shows them at once). Deleted first, so a failed import cannot keep an old one.
Read back from the saved assets (settings, 256 px high, the PNG's width): EDTEST PASS stamps <n> / EDTEST FAIL."""
import os, struct, sys
import unreal
W = os.environ["DEADSK8_DEV"]; sys.path.insert(0, os.path.join(W, "scripts"))
from deadsk8 import names, stamp as SM
AT = unreal.AssetToolsHelpers.get_asset_tools(); EAL = unreal.EditorAssetLibrary
SRC = os.path.join(names.build_dir(W), "stamp", "words")
COMP = unreal.TextureCompressionSettings.TC_EDITOR_ICON
MIPS = unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS
GROUP = unreal.TextureGroup.TEXTUREGROUP_UI


def png_size(f):
    """(width, height) from the PNG's IHDR (no PIL needed in the editor)."""
    with open(f, "rb") as fh: head = fh.read(24)
    return struct.unpack(">II", head[16:24])


def fail(msg):
    unreal.log_error("EDTEST FAIL stamps: " + msg); raise SystemExit(1)


def main():
    tasks = []
    for p in names.STAMP_TEX:
        n = p.rsplit("/", 1)[1]; f = os.path.join(SRC, n + ".png")
        if not os.path.exists(f): fail("no source %s (did tools/ds_stamp.py run?)" % f)
        if EAL.does_asset_exist(p) and not EAL.delete_asset(p): fail("cannot delete " + p)
        t = unreal.AssetImportTask()
        for k, v in (("filename", f), ("destination_path", names.TEX), ("destination_name", n), ("automated", True),
                     ("replace_existing", True), ("save", False)):
            t.set_editor_property(k, v)
        tasks.append(t)
    AT.import_asset_tasks(tasks)
    for p in names.STAMP_TEX:
        x = unreal.load_asset(p)
        if not isinstance(x, unreal.Texture2D): fail("%s imported as %s" % (p, x))
        x.set_editor_property("compression_settings", COMP); x.set_editor_property("mip_gen_settings", MIPS)
        x.set_editor_property("srgb", True); x.set_editor_property("lod_group", GROUP); x.set_editor_property("never_stream", True)
        EAL.save_loaded_asset(x)
    for p in names.STAMP_TEX:                                   # read back what was saved
        x = unreal.load_asset(p); n = p.rsplit("/", 1)[1]
        got = (x.get_editor_property("compression_settings"), x.get_editor_property("mip_gen_settings"), x.get_editor_property("srgb"),
               x.get_editor_property("lod_group"))
        if got != (COMP, MIPS, True, GROUP): fail("%s settings %s" % (n, got))
        w, h = png_size(os.path.join(SRC, n + ".png"))
        if (x.blueprint_get_size_x(), x.blueprint_get_size_y()) != (w, h) or h != SM.TEX_H:
            fail("%s size %dx%d, the PNG %dx%d" % (n, x.blueprint_get_size_x(), x.blueprint_get_size_y(), w, h))
    unreal.log_warning("EDTEST PASS stamps %d" % len(names.STAMP_TEX))


main()
