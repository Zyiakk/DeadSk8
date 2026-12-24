"""The board's look (stage 2): the underside's picture and the grip's colour, per figure. Plain Python (the generators, the editor
scripts and the tests read it).

* Pictures: Saved/SaveGames/<PIC_FOLDER>/<PIC_PREFIX><n><ext> for n = 1..PIC_COUNT, ext in PIC_EXT (AltUI's Picture field offers
  exactly these); the value of a figure is the file name ("Deck_3.jpg"), "" = the built-in T_DS_DeckDefault.
* Fit ("fill"): the picture's long side runs along the deck (a portrait picture's top is the nose; a landscape one is turned so its
  right is the nose, seen from below with the nose to the right), its middle stays in the middle, what sticks out is cut off.
  M_DS_Deck samples the picture at (dot(FitA, (u, v, 1)), dot(FitB, (u, v, 1))) with (u, v) the underside's frame of model.under_uv
  (u 0 tail .. 1 nose, v 0 left .. 1 right, board axes) and the picture's UV as the engine has it (0, 0 top left).
* Figures: "" = Jodi, otherwise the id of AltUI's tag AltUI.Figure.<id> on the rider. A follower looks like Jodi unless OwnOf says
  otherwise; Jodi's own values are kept under "".
DS_DeckFitA, DS_DeckFitB and DS_FigureId are the Blueprint mirrors (assets/gen/ds_bp_look.py), checked in the kit with kit_cases()."""
from . import model as M, names as N

PIC_FOLDER = "DeadSk8/Decks"              # under Saved/SaveGames/
PIC_PREFIX = "Deck_"
PIC_COUNT = 100                           # owner 2026-12-19 (was 30); AltUI clamps PicCount to its PIC_MAX (100 since then)
PIC_EXT = [".png", ".jpg", ".jpeg"]
EXAMPLE_FILE = "DeadSk8_Example.png"      # written into the folder when it is missing (creates it): the built-in picture as a template
FIGURE_TAG = "AltUI.Figure."              # AltUI's tag on every figure it places (MOD_UI.md, "Settings per figure")
JODI = ""
GRIP_DEFAULT = N.GRIP_DEFAULT             # linear, almost black
DECK_DEFAULT_PX = (512, 2048)             # T_DS_DeckDefault: width, height (portrait, top = nose; aspect 4 against the frame's 3.96)
ASPECT = M.DECK_ASPECT


def pic_names():
    """Every file name AltUI's Picture field may hand over, in its order."""
    return [PIC_PREFIX + str(n) + e for n in range(1, PIC_COUNT + 1) for e in PIC_EXT]


def _crop(r):
    """(along, across): the share of the picture's long and short side the deck shows, for long / short = r >= 1."""
    return (ASPECT / r, 1.0) if r > ASPECT else (1.0, r / ASPECT)


def deck_fit(w, h):
    """(FitA, FitB) for a picture of w x h pixels (see the module text)."""
    w, h = max(float(w), 1.0), max(float(h), 1.0)
    if h >= w:                                   # portrait (and square): top = nose, the picture's right = the board's left
        along, across = _crop(h / w)
        return (0.0, -across, 0.5 + 0.5 * across), (-along, 0.0, 0.5 + 0.5 * along)
    along, across = _crop(w / h)                 # landscape: right = nose, top = the board's right
    return (along, 0.0, 0.5 - 0.5 * along), (0.0, -across, 0.5 + 0.5 * across)


def deck_fit_a(w, h): return deck_fit(w, h)[0]
def deck_fit_b(w, h): return deck_fit(w, h)[1]


def picture_uv(fit, u, v):
    """Where M_DS_Deck samples the picture for the frame point (u, v)."""
    a, b = fit
    return a[0] * u + a[1] * v + a[2], b[0] * u + b[1] * v + b[2]


def figure_id(tags):
    """The figure id of a rider by her actor tags: the rest of the last tag starting with FIGURE_TAG (AltUI puts one), else Jodi."""
    out = JODI
    for t in tags:
        if str(t).startswith(FIGURE_TAG): out = str(t)[len(FIGURE_TAG):]
    return out


def own(fig, own_of):
    """Has the figure a look of her own? Jodi always; a follower only when OwnOf says so (default: like Jodi)."""
    return fig == JODI or bool(own_of.get(fig, False))


def look_of(fig, pic_of, grip_of, own_of):
    """(picture file name, grip colour) the board of this figure shows."""
    k = fig if own(fig, own_of) else JODI
    return pic_of.get(k, ""), tuple(grip_of.get(k, GRIP_DEFAULT))


def pic_valid(name):
    """A value the caller loads from the folder: one of pic_names() (anything else, also "", is the built-in picture)."""
    return name in pic_names()


V, F, S = "vector", "float", "string"
BP_FUNCS = {
    "DS_DeckFitA": (deck_fit_a, [("W", F), ("H", F)], V),
    "DS_DeckFitB": (deck_fit_b, [("W", F), ("H", F)], V),
    "DS_FigureId": (lambda tags: figure_id(tags), [("Tags", "names")], S),
}


def kit_cases():
    """(function, args, expected) for scripts/test_ride_kit.py: portrait, landscape, square, both sides of the frame's aspect, extremes."""
    out = []
    for w, h in ((512, 2048), (600, 1800), (1800, 700), (1000, 1000), (300, 2400), (4000, 500), (1920, 1080), (1, 1), (0, 0), (1080, 1920)):
        for fn in ("DS_DeckFitA", "DS_DeckFitB"): out.append((fn, (float(w), float(h)), BP_FUNCS[fn][0](float(w), float(h))))
    for tags in ([], ["Foo"], ["AltUI.Figure.F12"], ["X", "AltUI.Figure.abc-1", "Y"], ["AltUI.Figure."], ["altui.figure.x"]):
        out.append(("DS_FigureId", (tags,), figure_id(tags)))
    return out
