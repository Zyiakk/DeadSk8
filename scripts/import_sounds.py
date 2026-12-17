"""Editor script (AltUI edtest.sh, after import_board.py): the board's sounds (scripts/deadsk8/sound.py, synthesised by
scripts/deadsk8/sound_synth.py into build/deadsk8/sound/) as SoundWaves in the game's SoundClass_SFX (its options menu sets the SFX
volume through that class) with the attenuation ATT_DS_Board (spatialised, a sphere of full volume, natural falloff beyond it); the
loops loop. The class is only referenced: a kit without it gets an empty stand-in (outside /Game/Mod/DeadSk8, never packed).
Everything is read back from the saved assets: EDTEST PASS sounds <n> / EDTEST FAIL. The way of an earlier vehicle mod's and VelvetPaws' sounds."""
import os, sys, wave
import unreal
W = os.environ["DEADSK8_DEV"]; sys.path.insert(0, os.path.join(W, "scripts"))
from deadsk8 import sound as SN
AT = unreal.AssetToolsHelpers.get_asset_tools(); EAL = unreal.EditorAssetLibrary


def fail(msg):
    unreal.log_error("EDTEST FAIL sounds: " + msg); raise SystemExit(1)


def sound_class():
    if not EAL.does_asset_exist(SN.SOUND_CLASS_SFX):
        folder, n = SN.SOUND_CLASS_SFX.rsplit("/", 1)
        EAL.save_loaded_asset(AT.create_asset(n, folder, unreal.SoundClass, unreal.SoundClassFactory()))
    return unreal.load_asset(SN.SOUND_CLASS_SFX)


def attenuation():
    p = SN.att_path()
    a = unreal.load_asset(p) if EAL.does_asset_exist(p) else AT.create_asset(SN.ATT, SN.FOLDER, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    s = a.get_editor_property("attenuation")
    s.set_editor_property("attenuate", True); s.set_editor_property("spatialize", True)
    s.set_editor_property("attenuation_shape", unreal.AttenuationShape.SPHERE)
    s.set_editor_property("attenuation_shape_extents", unreal.Vector(SN.ATT_INNER, 0.0, 0.0))
    s.set_editor_property("falloff_distance", SN.ATT_FALLOFF)
    s.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND)
    a.set_editor_property("attenuation", s); EAL.save_loaded_asset(a)
    return a


def seconds(path):
    w = wave.open(path)
    try: return w.getnframes() / float(w.getframerate())
    finally: w.close()


def main():
    sfx = sound_class(); att = attenuation(); tasks = []
    for s in SN.SOUNDS:
        src = SN.source(W, s.name)
        if not os.path.exists(src): fail("%s: no source %s (did sound_synth.py run?)" % (s.name, src))
        t = unreal.AssetImportTask()
        for k, v in (("filename", src), ("destination_path", SN.FOLDER), ("destination_name", SN.asset(s.name)), ("automated", True),
                     ("replace_existing", True), ("save", False)):
            t.set_editor_property(k, v)
        tasks.append(t)
    AT.import_asset_tasks(tasks)
    for s in SN.SOUNDS:
        w = unreal.load_asset(SN.path(s.name))
        if not isinstance(w, unreal.SoundWave): fail("%s imported as %s" % (s.name, w))
        w.set_editor_property("sound_class_object", sfx); w.set_editor_property("looping", s.loop)
        w.set_editor_property("attenuation_settings", att); EAL.save_loaded_asset(w)
    for s in SN.SOUNDS:                                   # read back what was saved
        w = unreal.load_asset(SN.path(s.name))
        if abs(w.get_editor_property("duration") - seconds(SN.source(W, s.name))) > 0.02: fail("%s duration %s" % (s.name, w.get_editor_property("duration")))
        if w.get_editor_property("sound_class_object").get_path_name() != sfx.get_path_name(): fail(s.name + " class")
        if w.get_editor_property("looping") != s.loop: fail(s.name + " looping")
        if w.get_editor_property("attenuation_settings").get_path_name() != att.get_path_name(): fail(s.name + " attenuation")
    st = unreal.load_asset(SN.att_path()).get_editor_property("attenuation")
    if abs(st.get_editor_property("falloff_distance") - SN.ATT_FALLOFF) > 0.01: fail("falloff")
    if abs(st.get_editor_property("attenuation_shape_extents").x - SN.ATT_INNER) > 0.01: fail("radius")
    unreal.log_warning("EDTEST PASS sounds %d, class %s" % (len(SN.SOUNDS), sfx.get_path_name()))


main()
