"""Editor script (AltUI edtest.sh): imports the board's painted textures (tools/ds_skin.py) and its mesh (tools/blender/ds_board.py) as a
static mesh without collision (the board moves by its own traces; Jodi must not stand on it), builds one material per slot from
its texture set (base colour, normal, packed mask: R occlusion, G roughness, B metallic, as an earlier vehicle mod's M_EH_Surface) and maps the
slots. M_DS_Grip multiplies its texture by the vector parameter GripColor (default names.GRIP_DEFAULT, divided by names.GRIP_TONE so
the parameter is the grip's colour). Reads back: the bounds in the kit equal board.bounds() in cm (scale and axes), the slots are
names.SLOTS in order and carry their materials, each material samples its own three textures, M_DS_Grip has GripColor.
Stage 2: the built-in deck picture T_DS_DeckDefault (tools/ds_deck.py, colour, sRGB, with mips) and M_DS_Deck for the slot Deck: the
texture parameter Picture (default T_DS_DeckDefault) sampled at (dot(FitA, (u, v, 1)), dot(FitB, (u, v, 1))) of the mesh's UV
(look.py; defaults = look.deck_fit of the built-in picture), satin, no normal map.
Prints EDTEST PASS."""
import os, sys, unreal

W = os.environ["DEADSK8_DEV"]; sys.path.insert(0, os.path.join(W, "scripts"))
from deadsk8 import names, board as B, look as L

AT = unreal.AssetToolsHelpers.get_asset_tools(); MEL = unreal.MaterialEditingLibrary; EAL = unreal.EditorAssetLibrary
OUT = names.build_dir(W)
TC = unreal.TextureCompressionSettings; ST = unreal.MaterialSamplerType


def fail(msg):
    unreal.log_error("EDTEST FAIL " + msg); raise SystemExit(1)


TEX_ALL = names.TEXTURES + [(names.TEX_DECK_DEFAULT.rsplit("/", 1)[1], "color")]


def import_textures():
    """The PNGs of build/deadsk8/tex as textures; deleted first, so a failed import cannot keep an old picture."""
    for t, _ in TEX_ALL:
        if EAL.does_asset_exist(names.TEX + "/" + t) and not EAL.delete_asset(names.TEX + "/" + t): fail("cannot delete texture " + t)
    tasks = []
    for t, _ in TEX_ALL:
        f = os.path.join(OUT, "tex", t + ".png")
        if not os.path.exists(f): fail("texture file missing: " + f)
        k = unreal.AssetImportTask()
        for key, v in (("filename", f), ("destination_path", names.TEX), ("destination_name", t), ("automated", True), ("save", False), ("replace_existing", True)):
            k.set_editor_property(key, v)
        tasks.append(k)
    AT.import_asset_tasks(tasks)
    out = {}
    for t, kind in TEX_ALL:
        x = unreal.load_asset(names.TEX + "/" + t)
        if not x: fail("texture not imported: " + t)
        comp, srgb = {"normal": (TC.TC_NORMALMAP, False), "mask": (TC.TC_MASKS, False), "color": (TC.TC_DEFAULT, True)}[kind]
        x.set_editor_property("compression_settings", comp); x.set_editor_property("srgb", srgb)
        x.set_editor_property("never_stream", True)                     # a streamed set shows its low mips up close after a spawn
        if x.get_editor_property("compression_settings") != comp or x.get_editor_property("srgb") != srgb: fail("texture settings not applied: " + t)
        EAL.save_loaded_asset(x); out[t] = x
    return out


def fresh_material(path):
    if EAL.does_asset_exist(path):
        m = unreal.load_asset(path); MEL.delete_all_material_expressions(m)      # emptied, not deleted: a used material crashes on delete
    else:
        d, n = path.rsplit("/", 1); m = AT.create_asset(n, d, unreal.Material, unreal.MaterialFactoryNew())
    return m


def link(m, e, pin, prop):
    if not MEL.connect_material_property(e, pin, prop): fail("%s: cannot connect %s to %s" % (m.get_name(), pin or "output", prop))


def build_material(slot, tex):
    """Opaque, lit: base colour, normal and the packed mask from the slot's own textures; the grip's colour times GripColor."""
    m = fresh_material(names.SLOT_MATS[slot])
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE); m.set_editor_property("two_sided", False)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    ex = {}
    for i, (par, kind, sampler) in enumerate((("Diffuse", "D", ST.SAMPLERTYPE_COLOR), ("Normal", "N", ST.SAMPLERTYPE_NORMAL), ("Mask", "M", ST.SAMPLERTYPE_MASKS))):
        e = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -700, 300 * i)
        e.set_editor_property("parameter_name", par); e.set_editor_property("texture", tex[names.tex_name(slot, kind)]); e.set_editor_property("sampler_type", sampler)
        ex[par] = e
    if slot == "Grip":
        g = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -700, -300)
        g.set_editor_property("parameter_name", names.GRIP_PARAM)
        g.set_editor_property("default_value", unreal.LinearColor(names.GRIP_DEFAULT[0], names.GRIP_DEFAULT[1], names.GRIP_DEFAULT[2], 1.0))
        mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -450, -100)
        gain = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -250, -100)
        gain.set_editor_property("const_b", 1.0 / names.GRIP_TONE)
        for a_, pin, b_, to in ((ex["Diffuse"], "RGB", mul, "A"), (g, "", mul, "B"), (mul, "", gain, "A")):
            if not MEL.connect_material_expressions(a_, pin, b_, to): fail("grip material: cannot connect to " + to)
        link(m, gain, "", unreal.MaterialProperty.MP_BASE_COLOR)
    else:
        link(m, ex["Diffuse"], "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    link(m, ex["Normal"], "RGB", unreal.MaterialProperty.MP_NORMAL)
    link(m, ex["Mask"], "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION); link(m, ex["Mask"], "G", unreal.MaterialProperty.MP_ROUGHNESS)
    link(m, ex["Mask"], "B", unreal.MaterialProperty.MP_METALLIC)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    pars = sorted(str(n) for n in MEL.get_texture_parameter_names(m))
    if pars != ["Diffuse", "Mask", "Normal"]: fail("%s: texture parameters %s" % (slot, pars))
    for par, k in (("Diffuse", "D"), ("Normal", "N"), ("Mask", "M")):        # each parameter samples the slot's own texture
        got = ex[par].get_editor_property("texture")
        if not got or got.get_path_name() != tex[names.tex_name(slot, k)].get_path_name(): fail("%s: %s is %s" % (slot, par, got and got.get_path_name()))
    return m


def build_deck_material(tex):
    """M_DS_Deck: the picture through the fit (look.py), satin, opaque."""
    m = fresh_material(names.MAT_DECK)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE); m.set_editor_property("two_sided", False)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    fa, fb = L.deck_fit(*L.DECK_DEFAULT_PX)
    E = lambda cls, x, y: MEL.create_material_expression(m, cls, x, y)
    uv = E(unreal.MaterialExpressionTextureCoordinate, -1300, 0)
    one = E(unreal.MaterialExpressionConstant, -1300, 150); one.set_editor_property("r", 1.0)
    uv1 = E(unreal.MaterialExpressionAppendVector, -1100, 50)
    dots = []
    for i, (par, d) in enumerate(((names.FIT_A, fa), (names.FIT_B, fb))):
        p_ = E(unreal.MaterialExpressionVectorParameter, -1100, 250 + 200 * i); p_.set_editor_property("parameter_name", par)
        p_.set_editor_property("default_value", unreal.LinearColor(d[0], d[1], d[2], 0.0))
        dt = E(unreal.MaterialExpressionDotProduct, -850, 100 + 200 * i)
        for a_, pin, b_, to in ((uv1, "", dt, "A"), (p_, "", dt, "B")):
            if not MEL.connect_material_expressions(a_, pin, b_, to): fail("deck material: cannot connect %s to %s" % (pin or "output", to))
        dots.append(dt)
    img_uv = E(unreal.MaterialExpressionAppendVector, -650, 150)
    pic = E(unreal.MaterialExpressionTextureSampleParameter2D, -450, 0)
    pic.set_editor_property("parameter_name", names.DECK_PARAM); pic.set_editor_property("texture", tex[names.TEX_DECK_DEFAULT.rsplit("/", 1)[1]])
    pic.set_editor_property("sampler_type", ST.SAMPLERTYPE_COLOR)
    rough = E(unreal.MaterialExpressionConstant, -450, 300); rough.set_editor_property("r", DECK_ROUGH)
    for a_, pin, b_, to in ((uv, "", uv1, "A"), (one, "", uv1, "B"), (dots[0], "", img_uv, "A"), (dots[1], "", img_uv, "B"), (img_uv, "", pic, "UVs")):
        if not MEL.connect_material_expressions(a_, pin, b_, to): fail("deck material: cannot connect to " + to)
    link(m, pic, "RGB", unreal.MaterialProperty.MP_BASE_COLOR); link(m, rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    if [str(n) for n in MEL.get_texture_parameter_names(m)] != [names.DECK_PARAM]: fail("M_DS_Deck texture parameters %s" % list(MEL.get_texture_parameter_names(m)))
    if sorted(str(n) for n in MEL.get_vector_parameter_names(m)) != sorted([names.FIT_A, names.FIT_B]): fail("M_DS_Deck vector parameters %s" % list(MEL.get_vector_parameter_names(m)))
    return m


DECK_ROUGH = 0.45                         # as tools/blender/ds_board.py
tex = import_textures()
mats = {slot: build_material(slot, tex) for slot in names.TEX_SLOTS}
mats["Deck"] = build_deck_material(tex)
if names.GRIP_PARAM not in [str(n) for n in MEL.get_vector_parameter_names(mats["Grip"])]: fail("M_DS_Grip lacks the parameter " + names.GRIP_PARAM)

path = names.MESH_BOARD; name = path.rsplit("/", 1)[1]
if EAL.does_asset_exist(path) and not EAL.delete_asset(path): fail("cannot delete " + path)   # a reimport keeps old slot names
t = unreal.AssetImportTask()
for k, v in (("filename", os.path.join(OUT, name + ".fbx")), ("destination_path", names.MESH), ("destination_name", name),
             ("automated", True), ("save", False), ("replace_existing", True)):
    t.set_editor_property(k, v)
o = unreal.FbxImportUI()
o.set_editor_property("import_materials", False); o.set_editor_property("import_textures", False); o.set_editor_property("import_as_skeletal", False)
d = o.static_mesh_import_data
d.set_editor_property("combine_meshes", True); d.set_editor_property("auto_generate_collision", False)
d.set_editor_property("generate_lightmap_u_vs", False)
d.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
t.set_editor_property("options", o)
AT.import_asset_tasks([t])
mesh = unreal.load_asset(path)
if not mesh: fail("mesh not imported: " + name)
slots = [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("static_materials")]
if slots != names.SLOTS: fail("slots %s, want %s" % (slots, names.SLOTS))
for i, slot in enumerate(slots): mesh.set_material(i, mats[slot])
EAL.save_loaded_asset(mesh)
got_m = [mesh.get_material(i).get_path_name() for i in range(len(slots))]
if got_m != [mats[s].get_path_name() for s in slots]: fail("slot materials %s" % got_m)
bb = mesh.get_bounding_box()
got = ((bb.min.x, bb.max.x), (bb.min.y, bb.max.y), (bb.min.z, bb.max.z))
want = tuple((lo * 100.0, hi * 100.0) for lo, hi in B.bounds())
for axis, g, w in zip("xyz", got, want):
    if abs(g[0] - w[0]) > 0.5 or abs(g[1] - w[1]) > 0.5: fail("bounds %s %s, want %s (all: %s)" % (axis, g, w, got))
verts = unreal.EditorStaticMeshLibrary.get_number_verts(mesh, 0)
unreal.log_warning("EDTEST read-back ok: bounds %s, slots %s, %d vertices, %s = %s" % (got, slots, verts, names.GRIP_PARAM, names.GRIP_DEFAULT))
unreal.log_warning("EDTEST PASS")
