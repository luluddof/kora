"""L'arbre de loin, les textes coupes, le voile du titre et les mots du jeu
(2026-12-04, le joueur), chacun garde par un test sur ce qui est DESSINE :

  - l'arbre a 22-27 % : les noms des paliers se chevauchaient, les noms des
    savoirs se collaient, la legende (verrouille, ne viendra pas, autre voie)
    ne se lisait presque pas. Maintenant, a TOUS les crans du zoom et a
    quatre tailles d'ecran : chaque palier dans sa rangee, une seule taille
    par zoom, les mots d'un nom separes, la legende lisible (contraste) et
    jamais sous la carte du savoir en cours ;
  - un texte coupe se lit en entier, ou une bulle le donne : "et 1 autre,
    deja la (une fenetre plus grande les montre)", les sous-titres des
    decisions, les lignes perdues en silence ([:2], [:3], un break) ;
  - le voile du titre n'a plus de bord net, a aucune taille ;
  - les mots du jeu se comprennent (stabilite, renommee, attachement : une
    bulle), et la fiche d'un lieu dit la marche et le courant en mots.
"""

import os
import pathlib
import re

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import numpy as np
import pygame
import pytest

from src.kora import (
    battle, chiefs, events, globe, layout, lexique, planets, render_decisions, render_menu, render_tech, sim,
    theme, villages,
)
from src.kora.layout import HUD_HEIGHT
from src.kora.world import offset_to_axial
from test_corrections_testeur import _frames, _play

SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "kora"
SIZES = ((1024, 768), (1280, 720), (1536, 864), (1920, 1080))


# --- l'arbre, a tous les zooms --------------------------------------------------------------


def _tree(size):
    st, play = _play(size=size)
    play.ui["tech_cam"] = None
    play.side_panel = "savoirs"
    pygame.mouse.set_pos((size[0] // 2, size[1] - 4))
    _frames(play, 3)
    return st, play


def _zooms(lay):
    z = layout.tree_zoom_min(lay["view"], lay["world"])
    out = []
    while z < layout.TREE_ZOOM_MAX * 1.05:
        out.append(z)
        z *= 1.12
    return out


@pytest.mark.parametrize("size", SIZES)
def test_the_tier_labels_stay_in_their_rows_at_every_zoom(size):
    _st, play = _tree(size)
    lay = play.renderer.side_hits["tech"]
    seen = 0
    for z in _zooms(lay):
        play.ui["tech_cam"] = layout.clamp_cam((lay["cam"][0], lay["cam"][1], z), lay["view"], lay["world"])
        _frames(play, 1)
        got = play.renderer.side_hits["tech"]
        tiers = got.get("tiers", {})
        vx, vy, vw, vh = got["view"]
        # UNE taille par zoom : des paliers voisins ne changent pas de police.
        assert len({t["font"] for t in tiers.values()}) <= 1, (size, round(z, 3), {k: t["font"] for k, t in tiers.items()})
        lines = []
        for key, t in tiers.items():
            bx, by, bw, bh = t["box"]
            assert bx >= vx - 1, (size, z, key, "le palier sort de la vue à gauche")
            for rect in t["lines"]:
                x, y, w, h = rect
                assert by - 1 <= y and y + h <= by + bh + 1, (size, round(z, 3), key, rect, t["box"], "hors de sa rangee")
                assert bx - 1 <= x and x + w <= bx + bw + 1, (size, round(z, 3), key, rect, t["box"], "deborde")
                lines.append((key, rect))
                seen += 1
        for i, (ka, a) in enumerate(lines):
            for kb, b in lines[i + 1:]:
                assert theme.overlap(a, b) == 0, (size, round(z, 3), ka, kb, "deux noms de paliers se chevauchent")
    assert seen > 20


@pytest.mark.parametrize("size", ((1024, 768), (1536, 864)))
def test_the_legend_reads_and_never_hides_under_the_current_card(size):
    _st, play = _tree(size)
    lay = play.renderer.side_hits["tech"]
    legend = lay["legend"]
    keys = {k for k, _label, _rect, _c in legend}
    assert {"verrouille", "absent", "ferme"} <= keys, keys
    cur = lay["current"]
    for key, label, rect, color in legend:
        assert theme.contrast(color, render_tech.LEGEND_BG) >= 4.5, (key, label, color)
        assert theme.overlap(rect, cur) == 0, (key, label, rect, cur)
        assert rect[0] + rect[2] <= cur[0], (key, "la legende passe sous la carte du savoir en cours")
    rects = [r for _k, _l, r, _c in legend]
    for i, a in enumerate(rects):
        for b in rects[i + 1:]:
            assert theme.overlap(a, b) == 0


@pytest.mark.parametrize("px", (8, 9, 10, 11, 12, 14, 16))
def test_the_words_of_a_name_never_stick_together(px):
    """Un nom de savoir, meme resserre : au moins 3 colonnes vides entre ses
    mots (« Outils de pierre » ne se lit pas « Outilsdepierre »)."""
    pygame.init()
    font = theme.font_file("sans", px)
    for name in ("Outils de pierre", "Peintures des cavernes", "Grandes chasses collectives"):
        natural = render_tech._name_w(font, name)
        for width in (natural + 20, int(natural * 0.9)):
            surf, shown = render_tech._name_surface(font, name, (240, 230, 210), width)
            alpha = pygame.surfarray.array_alpha(surf)
            empty = alpha.max(axis=1) == 0
            runs, run = [], 0
            inside = False
            for col in empty:
                if not col:
                    if inside and run:
                        runs.append(run)
                    inside, run = True, 0
                else:
                    run += 1
            words = len([w for w in shown.replace("…", "").split(" ") if w])
            big = sorted(runs, reverse=True)[: words - 1]
            assert len(big) == words - 1 and min(big, default=3) >= 3, (px, name, width, runs)


# --- un texte coupe se lit en entier ---------------------------------------------------------


def test_the_tree_fiche_never_drops_lines_in_silence():
    """La colonne de la fiche qui n'a pas la place : « … et N autres lignes :
    survolez pour les lire », et la souris dessus les donne toutes."""
    pygame.init()
    screen = pygame.display.set_mode((800, 600))

    class R:
        pass

    r = R()
    r.screen = screen
    r.tiny = theme.font_file("sans", 13)
    rows = [(f"Effet numéro {k} : quelque chose de long à lire", "effet") for k in range(12)]
    lay = {}
    theme._CUTS.clear()
    render_tech._column(r, (20, 20, 300, 120), "CE QU'IL FAIT", rows, lay)
    col = lay["columns"]["CE QU'IL FAIT"]
    assert "survolez" in col["more"]
    hidden = col["rest"] if isinstance(col["rest"], str) else "\n".join(col["rest"])
    assert "Effet numéro 11" in hidden
    x, y, w, h = col["at"]
    shown = theme.end_frame(screen, (x + 2, y + h // 2))
    assert shown is not None, "la souris sur « … et N autres » ouvre la bulle"


def test_the_decision_subtitles_and_long_lines_open_a_bubble():
    _st, play = _play(size=(1536, 864))
    play.ui["dec_filter"] = "toutes"
    play.open_screen("decisions")
    pygame.mouse.set_pos((2, 2))
    _frames(play, 2)
    lay = play.renderer.decisions_hits
    f = theme.font("mini")
    # Redessiner sans fin d'image : les coupes de cette image se lisent.
    theme._CUTS.clear()
    render_decisions.draw_decisions(play.renderer, play.state, play.ui)
    cuts = theme.cuts()
    long = [line for _label, line in lay["list"].values() if f.size(line)[0] > render_decisions.LIST_W - 90]
    assert long, "il y a des sous-titres trop longs à cette taille"
    for line in long:
        hit = [c for c in cuts if c[1] == line]
        assert hit, ("un sous-titre coupe sans bulle", line)
    rect = next(c[0] for c in cuts if c[1] == long[0])
    shown = theme.end_frame(play.renderer.screen, (rect[0] + 5, rect[1] + rect[3] // 2))
    assert shown is not None


def test_lines_and_rest_never_lose_text():
    pygame.init()
    screen = pygame.display.set_mode((600, 400))
    theme._CUTS.clear()
    text = "Un très long texte qui ne tient pas sur deux lignes étroites, et dont la fin doit pourtant se lire."
    parts = theme.lines(screen, text, "mini", theme.C.lin, (10, 10), 120, 2, 16)
    assert len(parts) == 2 and parts[-1].endswith("…")
    assert any(c[1] == text for c in theme.cuts())
    theme._CUTS.clear()
    rect = theme.rest(screen, ["un", "deux", "trois"], 10, 100, 300)
    assert theme.cuts()[-1][1] == "un\ndeux\ntrois"
    assert theme.end_frame(screen, (rect[0] + 3, rect[1] + 3)) is not None


def test_no_screen_slices_its_wrapped_lines_in_silence():
    """Garde : plus de « wrap(...)[:2] » dans l'interface (les lignes de trop
    perdues sans rien dire) ; theme.lines les coupe avec « … » et une bulle."""
    bad = []
    for path in sorted(SRC.glob("*.py")):
        for k, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"wrap\([^#]*\)\[:\d+\]", line):
                bad.append(f"{path.name}:{k}")
    assert not bad, bad


# --- le voile du titre -------------------------------------------------------------------------


@pytest.mark.parametrize("size", SIZES + ((900, 600),))
def test_the_title_veil_has_no_sharp_edge(size):
    w, h = size
    pygame.init()
    pygame.display.set_mode((16, 16))
    veil = render_menu.title_veil(w, h)
    alpha = pygame.surfarray.array_alpha(veil).astype(int)
    rgb = pygame.surfarray.array3d(veil).astype(int)
    # Ni en largeur ni en hauteur, un saut d'une colonne (ou ligne) a l'autre.
    assert np.abs(np.diff(alpha, axis=0)).max() <= 3, (size, "un bord vertical dans le voile")
    assert np.abs(np.diff(alpha, axis=1)).max() <= 3, (size, "un bord horizontal dans le voile")
    # Le voile finit a rien : pas de bord la ou il s'arrete.
    assert alpha[-1].max() == 0
    # Ce qu'il donne a l'ecran sur un fond clair : la lumiere ne saute pas.
    seen = alpha[:, :, None] / 255.0 * rgb + (1 - alpha[:, :, None] / 255.0) * 200
    lum = seen.sum(axis=2)
    assert np.abs(np.diff(lum, axis=0)).max() <= 12, size
    assert np.abs(np.diff(lum, axis=1)).max() <= 12, size
    # Plein sous le menu.
    col = render_menu.title_layout(w, h)["panel"][2]
    assert alpha[: int(col * 0.5)].min() >= 200


@pytest.mark.parametrize("size", SIZES + ((900, 600),))
def test_the_title_planet_stays_whole_and_right_of_the_menu(size):
    w, h = size
    shift = render_menu.title_shift(w, h)
    _cx, _cy, focal, dist = globe.view_params(render_menu.TITLE_ZOOM, w, h, HUD_HEIGHT)
    radius = focal / (dist * dist - 1) ** 0.5
    assert w / 2 + shift + radius <= w - 4, (size, "la planete sort de la fenetre")
    assert shift >= int(w * render_menu.TITLE_SHIFT) or w / 2 + shift + radius >= w - 20


# --- les mots du jeu ---------------------------------------------------------------------------


def test_the_lexicon_says_the_true_numbers():
    s = lexique.define("stabilite")
    assert f"{villages.UNREST:.0f}" in s and f"{villages.STABILITY_BASE:.0f}" in s and "x0,85" in s and "x1,15" in s
    r = lexique.define("renommee")
    assert str(battle.RENOWN_STEP) in r and str(events.RIVAL_RENOWN) in r
    a = lexique.define("attachement")
    assert f"{chiefs.LEAVE:.0f}" in a and f"{chiefs.OBEY:.0f}" in a
    assert lexique.find("renommée du chef +5, attachement +10") == ("renommee", "attachement")
    assert lexique.find("Stabilité de vos villages : +3") == ("stabilite",)
    assert lexique.find("Emprise du chef : 20 lieues") == ("emprise",)
    for key, _word in lexique.WORDS:
        assert lexique.define(key).split(" : ")[0].lower() in _word or _word in lexique.define(key).lower()


def test_a_game_word_on_screen_opens_its_definition():
    pygame.init()
    screen = pygame.display.set_mode((900, 600))
    theme._CUTS.clear()
    theme._FRAME["tip"] = None
    w = theme.text(screen, "Stabilité +6 pendant un an", "petit", theme.C.lin, (40, 40))
    shown = theme.end_frame(screen, (40 + w // 2, 48))
    assert shown is not None, "la souris sur « Stabilité » ouvre sa definition"
    # Une pastille d'evenement (« renommée du chef +5 ») de meme.
    theme._CUTS.clear()
    cw = theme.effect_chip(screen, 40, 200, "renommée du chef +5", "gain")
    assert theme.end_frame(screen, (40 + cw // 2, 206)) is not None
    # Une bulle qui contient le mot l'explique a sa fin.
    rows = theme.with_terms([("Écouter l'ancien : renommée du chef +5", theme.C.lin)])
    assert any(row[0] == lexique.define("renommee") for row in rows)
    # La fiche d'un lieu (sur la carte) reste courte : pas de definition.
    theme._CUTS.clear()
    before = theme.tooltip(screen, [("Village : stabilité 60", theme.C.lin)], 0, 0, near=(300, 300))
    assert before[3] < 60


def test_the_place_card_says_the_walk_and_the_current_in_words():
    st, _play_ = _play(size=(1024, 768))
    band = next(b for b in st.bands.values() if b.tribe_id == st.viewer)
    line = sim.walk_line(st, band.position)
    assert re.fullmatch(r"Marche : environ \d+(,5)? lieues? par semaine \((comme d'ordinaire|plus facile que d'ordinaire|plus pénible que d'ordinaire) sur ce terrain\)", line), line
    # Le courant : en mots, jamais « aval x0,7 ».
    world = planets.load("velmire")
    river = bank = None
    for row in range(world.height):
        for col in range(world.width):
            h = offset_to_axial(col, row)
            if river is None and world.river(h) is not None:
                river = sim.river_line(world, h)
            elif bank is None and world.river(h) is None and world.flow_at(col, row):
                bank = sim.river_line(world, h)
    assert river is not None and bank is not None
    for found in (river, bank):
        assert "plus vite" in found and "moins vite" in found and " x0" not in found and " x1" not in found, found
    assert "à gué coûte 25 % de marche en plus" in river or "à gué coûte 60 % de marche en plus" in river, river


def test_every_line_of_a_tree_card_bubble_reads():
    """La bulle d'une carte de l'arbre : « Verrouillé », « Ne viendra pas »,
    « Autre voie » etaient dans la couleur du bord de la carte (brun sur
    brun). Chaque ligne a 4,5 de contraste."""
    st, play = _tree((1536, 864))
    from src.kora import tech
    for state_key in render_tech.STATE_LABEL:
        if state_key == "ferme":
            continue  # il faut une voie prise (l'age du bronze)
        tid = next(iter(tech.TECHS))
        render_tech._hover_tip(play.renderer, st, tid, state_key, 300, 300)
        for text, color in play.renderer.tip_drawn:
            assert theme.contrast(color, render_tech.TIP_BG) >= 4.5, (state_key, text, color)
