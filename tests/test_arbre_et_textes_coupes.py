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

Le deuxieme tour (2026-12-08, un testeur qui ne connait pas le code) : la
place donnee quand elle est la (la carte du savoir en cours, les bases des
nombres, une longue nouvelle, qui reste sous la souris) ; une bulle sur la
banniere d'un age, le « ou » des voies, la recherche, les filtres du
journal ; « Une idee neuve » et tout effet sans objet au moment ou l'on
repond ; « La bande se scinde » rangee sous Peuples.

Le troisieme tour (2026-12-08, le meme testeur) : le tutoriel laisse
regarder ce qu'il fait ouvrir (Suivant vient du joueur) et ne le cache pas ;
sa croix a une bulle et demande avant de fermer ; une carte qui parle d'une
bande la nomme et a un « Voir » ; un effet sans objet (le campement) ou
borne (une reserve pleine) le dit ; la fiche d'un lieu ne couvre jamais la
fiche de la bande ni le bas de l'ecran ; Tribu ne cache pas la bande
choisie ; la toile de l'arbre gardee d'une image a l'autre.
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

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple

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


def test_the_decision_subtitles_fit_their_line():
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
    # 2026-12-11, tour 8 bis (les deux testeurs : « Prestige 80 a… », « à
    # moins de 15 l… ») : chaque sous-titre tient sur sa ligne, sans « … »
    # (render_decisions.needs_line : les conditions sans parentheses, autant
    # qu'il en tient, puis « et 2 autres ») ; le detail est a droite.
    long = [line for _label, line in lay["list"].values() if f.size(line)[0] > render_decisions.LIST_W - 90]
    assert not long, long
    assert not any(line.endswith("…") for _label, line in lay["list"].values())
    assert any("autre" in line for _label, line in lay["list"].values()), "des conditions en plus se comptent"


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
    assert f"{chiefs.FAITHFUL:.0f}" in a and f"{chiefs.OBEY:.0f}" in a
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
    # Une bulle qui contient le mot l'explique a sa fin, d'un coup d'oeil
    # (lexique.brief, 2026-12-10, septieme tour : dix lignes avant).
    rows = theme.with_terms([("Écouter l'ancien : renommée du chef +5", theme.C.lin)])
    assert any(row[0] == lexique.brief("renommee") for row in rows)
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


# --- le deuxieme tour (2026-12-08, un testeur qui ne connait pas le code) ------------------


def _hover(play, at, n=2):
    pygame.mouse.set_pos(at)
    _frames(play, n)
    return [" ".join(lines) for _rect, lines in theme.tips_seen()]


def _first_tech(st):
    """Un savoir du premier palier, pas encore connu (au depart, aucun n'est
    disponible : ses conditions de vie manquent ; la recherche se pose a la
    main)."""
    from src.kora import tech
    tribe = st.tribes[st.viewer]
    return next(t.id for t in tech.TECHS.values() if t.tier == 1 and t.id not in tribe.knowledge)


def _learning(st, play):
    tid = _first_tech(st)
    st.tribes[st.viewer].learning = tid
    _frames(play, 2)
    return tid


@pytest.mark.parametrize("size", ((1024, 768), (1280, 720), (1536, 864)))
def test_the_current_card_says_its_progress_whole(size):
    """« 0 %  ·  encore environ 29… » : l'avancement coupe a 150 pixels, la
    carte du savoir en cours a moitie vide. Le nom et l'avancement entiers
    quand ils tiennent ensemble, jamais l'un sur l'autre."""
    from src.kora import tech
    st, play = _tree(size)
    tid = _learning(st, play)
    lay = play.renderer.side_hits["tech"]
    name, info = lay["current_name"], lay["current_info"]
    assert name[0] + name[2] + 10 <= info[0], (size, name, info, "le nom touche l'avancement")
    cx, _cy, cw, _ch = lay["current"]
    assert info[0] + info[2] <= cx + cw, (size, info, lay["current"])
    from src.kora import learning
    full = render_tech._fonts(play.renderer)[1].size(tech.TECHS[tid].name)[0]
    said = f"0 %  ·  encore environ {learning.weeks_left(st, st.viewer, tid)} sem."
    if size[0] >= 1280:
        assert name[2] == full, (size, "le nom est coupe")
        assert info[2] == play.renderer.tiny.size(said)[0], (size, info, "l'avancement est coupe")


@pytest.mark.parametrize("size", ((1024, 768), (1536, 864)))
def test_the_numbers_page_gives_each_base_its_room(size):
    """« Base soixante : ... Grain perdu au grenier (rats… » : coupee, la
    carte vide dessous. Chaque base entiere, a la ligne s'il le faut, a cote
    du bouton sans passer dessous."""
    st, play = _tree(size)
    play.ui["tech_tab"] = "nombres"
    _frames(play, 2)
    page = play.renderer.side_hits["tech"]["numbers"]
    rows = page["base_lines"]
    assert len(rows) == 4, rows
    btn = page["bases"][next(iter(page["bases"]))]["btn"]
    for base, parts, rect in rows:
        assert parts and not any(p.endswith("…") for p in parts), (size, base, parts)
        assert theme.overlap(rect, btn) == 0, (size, base, rect, btn, "sous le bouton")
    assert any("Grain perdu au grenier (rats, humidité)" in " ".join(parts) for _b, parts, _r in rows)


def test_a_long_news_is_two_lines_whole_under_the_mouse():
    """« ... Remplissez la réserve avant l'hiv… » : une nouvelle coupee a 6
    lignes, et partie en 4 secondes. Une nouvelle tient en deux lignes
    (2026-12-20 : dix couvraient la carte) ; sous la souris, sa bulle la dit en
    entier, et elle reste."""
    from src.kora.gamestate import note
    from src.kora.log import LogKind
    st, play = _play(size=(1536, 864))
    text = (
        "Le feu a pris dans les herbes sèches et le vent l'a poussé sur le camp de la bande d'Ilta. Les réserves "
        "de la saison ont brûlé en une nuit : il faudra hiverner sur une terre plus riche ou plus douce, ou "
        "scinder la bande ; les anciens disent que la terre, elle, en sera meilleure dans deux ou trois étés."
    )
    pygame.mouse.set_pos((5, 860))
    _frames(play, 2)
    play.toasts.clear()
    note(st, LogKind.SURVIE, text, to=st.viewer)
    _frames(play, 2)
    rect, toast, shown = play.renderer.toast_rects[-1]
    assert len(shown) <= 2 and rect[3] <= 56, (rect, shown)
    # Sous la souris : elle reste, et sa bulle dit tout.
    pygame.mouse.set_pos((rect[0] + rect[2] // 2, rect[1] + rect[3] // 2))
    _frames(play, 3)
    seen = " ".join(line for _box, lines in theme.tips_seen() for line in lines)
    assert text in seen, seen
    _frames(play, 400, dt=1 / 30)
    assert any(t is toast for t in play.toasts) and toast["age"] <= 3.0, toast["age"]
    # La souris partie, le temps qui passe : elle s'en va.
    pygame.mouse.set_pos((5, 860))
    for _ in range(20):
        st.clock.paused = False
        _frames(play, 15, dt=1 / 30)
    assert not any(t is toast for t in play.toasts)


def test_an_era_banner_and_the_fork_open_their_bubble(monkeypatch):
    """« Âge du bronze » et le « ou » entre les deux voies : la souris dessus
    ne disait rien."""
    from src.kora import tech
    st, play = _tree((1536, 864))
    lay = play.renderer.side_hits["tech"]
    play.ui["tech_cam"] = layout.clamp_cam((0, 0, layout.tree_zoom_min(lay["view"], lay["world"])), lay["view"], lay["world"])
    _frames(play, 2)
    lay = play.renderer.side_hits["tech"]
    assert set(lay["eras"]) == {0, 1, 2}, lay["eras"].keys()
    for era, (_fh, _parts, rect) in lay["eras"].items():
        seen = _hover(play, (rect[0] + 4, rect[1] + rect[3] // 2))
        name = tech.ERAS[era][0]
        assert any(s.startswith(name) and render_tech.ERA_WORDS[era].split(" :")[0] in s for s in seen), (era, seen)
        assert any("Savoirs connus" in s for s in seen), (era, seen)
    assert lay["fork"], "pas de « ou » à ce zoom"
    x, y, w, h = play.renderer.side_hits["tech"]["fork"][0]
    seen = _hover(play, (x + w // 2, y + h // 2))
    assert any(s.startswith("Ou : une seule des deux voies") and "ferme l'autre" in s for s in seen), seen
    # Les deux voies : Alt tenu (2026-12-20, six lignes au plus).
    monkeypatch.setattr(pygame.key, "get_mods", lambda: pygame.KMOD_ALT)
    seen = _hover(play, (x + w // 2, y + h // 2))
    for v in tech.VOIES.values():
        assert any(v.name in s for s in seen), (v.name, seen)


@pytest.mark.parametrize("tab", ("arbre", "nombres"))
def test_the_research_says_what_it_is_under_the_mouse(tab):
    """La barre du savoir en cours (en haut) et, dans l'arbre, la carte du
    savoir en cours et la ligne « Recherche : » : une bulle, avec les vrais
    nombres de la vitesse."""
    from src.kora import learning, tech
    st, play = _tree((1536, 864))
    play.ui["tech_tab"] = tab
    _frames(play, 2)
    lay = play.renderer.side_hits["tech"]
    for key in ("current", "pace"):
        x, y, w, h = lay[key]
        seen = _hover(play, (x + min(w // 2, 40), y + h // 2))
        assert any(s.startswith("Aucun savoir en cours") and "points par semaine" in s for s in seen), (key, seen)
    tid = _learning(st, play)
    rate = learning.learn_rate(st, st.viewer, tid)
    x, y, w, h = play.renderer.side_hits["tech"]["current"]
    seen = _hover(play, (x + w // 2, y + h // 2))
    want = f"En cours : {tech.TECHS[tid].name}"
    assert any(s.startswith(want) and f"{rate:.1f}".replace(".", ",") in s for s in seen), (want, seen)
    # La barre du haut, panneau ferme.
    play.side_panel = None
    _frames(play, 2)
    x, y, w, h = play.renderer.hud_hits["savoir"]
    seen = _hover(play, (x + w // 2, y + h // 2))
    assert any(s.startswith(want) and "l'arbre des savoirs" in s for s in seen), seen


def _event(st, event_id, band=None):
    from src.kora import partie_carte
    ev = events.EVENTS[event_id]
    bid = band if band is not None else partie_carte.first_player_band(st)
    inst = events._new_instance(st, ev, st.viewer, bid)
    assert events.fire(st, inst)
    return inst


def test_une_idee_neuve_never_wastes_its_idea():
    """« Une idée neuve » promettait « le savoir en cours avance de 30 % » et
    ce choix se faisait d'office, alors qu'aucun savoir n'etait plus en
    cours. Sans savoir en cours : le choix dit quoi faire et ne se fait pas
    d'office ; avec un savoir : la pastille le nomme, et il avance."""
    from src.kora import learning, tech
    st, play = _play(size=(1536, 864))
    me = st.viewer
    tribe = st.tribes[me]
    tid = _first_tech(st)
    tribe.learning = tid
    inst = _event(st, "enfant_prodige")
    opts = events.options_for(st, inst)
    assert not opts[0]["blocked"]
    assert opts[0]["chips"][0][0] == f"{tech.TECHS[tid].name} avance de 30 %", opts[0]["chips"]
    # Le savoir s'apprend avant la reponse.
    tribe.learning = None
    opts = events.options_for(st, inst)
    assert opts[0]["blocked"].startswith("Aucun savoir en cours : choisissez-en un dans l'arbre"), opts[0]
    assert events.default_index(st, inst) == 1
    # Ce que la carte dit (dessine) : le choix 2 sera fait d'office.
    play.ui["event_open"] = inst.uid
    _frames(play, 2)
    modal = play.renderer.event_hits["modal"]
    assert "le choix 2 (Qu'elle garde les récits de la tribu)" in modal["deadline"], modal["deadline"]
    before = tribe.prestige
    events.decide_default(st, inst.uid)
    assert tribe.prestige == before + 2 and events.find(st, inst.uid) is None
    # Avec un savoir en cours, l'idee le fait avancer.
    inst = _event(st, "enfant_prodige")
    tribe.learning = tid
    had = tribe.progress.get(tid, 0.0)
    events.choose(st, inst.uid, 0)
    assert tribe.progress[tid] == pytest.approx(min(tech.TECHS[tid].cost - 1.0, had + 0.3 * tech.TECHS[tid].cost))


def test_an_effect_on_something_gone_says_so_and_is_never_chosen_for_you():
    """La meme famille : un savoir deja appris (tech_progress_id), une bande
    partie (ses effets ne font rien), un peuple sans rien a apprendre."""
    from src.kora import tech
    st, _play_ = _play(size=(1280, 720))
    me = st.viewer
    tribe = st.tribes[me]
    inst = _event(st, "troupeau_familier")
    assert not any(o["blocked"] for o in events.options_for(st, inst))
    tribe.knowledge.add("troupeau")
    opts = events.options_for(st, inst)
    assert opts[0]["blocked"] == f"Sans effet aujourd'hui : {tech.TECHS['troupeau'].name} : déjà connu.", opts[0]
    assert events.default_index(st, inst) == 1
    # La bande est partie : l'autre choix (des vivres pour elle) n'a plus d'objet.
    inst.band_id = 999_999
    opts = events.options_for(st, inst)
    assert opts[1]["blocked"] == "Sans effet aujourd'hui : la bande n'est plus là.", opts[1]
    events.decide_default(st, inst.uid)
    assert events.find(st, inst.uid) is None, "une carte sans choix possible ne part jamais"
    assert any("plus rien à décider" in e.text for e in st.log.entries)
    # Un effet parmi d'autres : sa pastille dit qu'il ne fera rien.
    chip = events._chip_text(st, inst, ("tech_progress_id", "troupeau", 0.4))
    assert chip == f"sans effet : {tech.TECHS['troupeau'].name} : déjà connu", chip
    for kind in ("learn_boost", "tech_progress", "tech_progress_id", "steal_cache", "craft_bonus"):
        assert kind in events.VOID, kind
    # Le texte qu'un effet devait remplir, quand il n'a rien fait : jamais une
    # accolade nue (le robot de l'empreinte ecrivait « {savoir} avance »).
    for text, want in (
        ("Son idée fait son chemin : {savoir} avance.", "Son idée fait son chemin : un savoir avance."),
        ("Vous prenez les vivres ({butin}). Personne n'a rien vu.", "Vous prenez les vivres (rien). Personne n'a rien vu."),
    ):
        assert events._fmt(st, inst, text) == want, events._fmt(st, inst, text)


def test_a_band_that_splits_is_filed_under_peoples():
    """« La bande se scinde » etait rangee sous « Survie ». La regle
    (log.KIND_RULE) : vos clans, les autres peuples -> « Peuples » ; et la
    souris sur un filtre dit ce qu'il range."""
    from src.kora import bands, log, partie_carte
    st, play = _play(size=(1536, 864))
    band = st.bands[partie_carte.first_player_band(st)]
    assert bands.split_band(st, band.id) is not None
    play.side_panel = "journal"
    for filt, has in (("survie", False), ("politique", True)):
        play.log_filter = filt
        _frames(play, 2)
        shown = [row["entry"].text for row in log.log_of(st, st.viewer).__dict__["_ui_rows"][1]] if hasattr(log, "log_of") else None
        if shown is None:
            from src.kora.render import log_of
            shown = [row["entry"].text for row in log_of(st, st.viewer).__dict__["_ui_rows"][1]]
        assert any("La bande se scinde" in t for t in shown) is has, (filt, shown)
    rect = play.renderer.side_hits["items"]["filter_politique"]
    seen = _hover(play, (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2))
    assert any("se scinder" in s for s in seen), seen


# --- le troisieme tour (2026-12-08, le meme testeur) --------------------------------------


def _guided(step, size=(1536, 864)):
    """Une partie guidee (le tutoriel ouvert), arrivee a l'etape `step`."""
    from src.kora import app, partie, partie_carte, tutoriel
    from src.kora.render import Renderer
    from src.kora.types import Terrain
    from src.kora.world import make_filled_world
    pygame.init()
    renderer = Renderer(pygame.display.set_mode(size))
    # Une partie neuve : la souris au coin (un essai en ouvre parfois
    # plusieurs ; laissee sur le Suivant de la precedente, la fiche s'ouvrait
    # dessous et ne prenait pas son clic : fenetres.hold_still).
    pygame.mouse.set_pos((0, 0))
    st = sim.new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    st.clock.paused = True
    boot = app._start_view(st, partie_carte.first_player_band(st), *size)
    play = partie.Play(renderer, None, boot, tuto=True)
    tutoriel.guide_open(play, next(i for i, s in enumerate(tutoriel.STEPS) if s.key == step))
    _frames(play, 2)
    return st, play


def _press(play, key):
    for kind in (pygame.KEYDOWN, pygame.KEYUP):
        play._on_event(pygame.event.Event(kind, key=key, mod=0, unicode="", scancode=0))
        _frames(play)


def _click_at(play, rect):
    from test_corrections_testeur import _click
    _click(play, (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2))


@pytest.mark.parametrize("size", ((1280, 720), (1536, 864), (1920, 1080)))
def test_the_tutorial_card_never_hides_what_it_made_you_open(size):
    """Le testeur : « ouvrez les Savoirs » passait aussitot a l'etape
    suivante, et sa fiche cachait le titre, la legende et les onglets de
    l'arbre ; a Peuples, elle cachait le seul texte du panneau. Une etape qui
    fait ouvrir laisse regarder (Step.look : Suivant vient du joueur), et la
    fiche se pose la ou elle ne cache pas ce qu'elle montre."""
    from src.kora import tutoriel
    st, play = _guided("savoirs", size)
    _press(play, pygame.K_t)
    _frames(play, 8, dt=0.5)
    assert tutoriel.STEPS[play.ui["tuto"]["step"]].key == "savoirs", "l'etape n'attend pas le joueur"
    assert tutoriel.doing(play.ui) == "vu"
    card = play.renderer.tuto_hits["box"]
    tech = play.renderer.side_hits["tech"]
    bx, by, bw, _bh = tech["box"]
    seen = {
        "le titre": (bx, by, 260, 46), "les onglets": tech["strip"], "la recherche": tech["current"],
        "Apprendre": tech["learn"], "la fiche du savoir": tech["detail"],
    }
    seen.update({f"l'onglet {k}": r for k, r in tech["tabs"].items()})
    seen.update({f"la legende ({k})": r for k, _label, r, _c in tech["legend"]})
    for what, rect in seen.items():
        assert theme.overlap(card, rect) == 0, (size, what, card, rect)
    assert card[0] >= 0 and card[1] >= HUD_HEIGHT and card[0] + card[2] <= size[0] and card[1] + card[3] <= size[1]
    # Peuples : son texte (« Vous ne connaissez encore aucun autre peuple. »).
    st, play = _guided("peuples", size)
    _press(play, pygame.K_p)
    _frames(play, 8, dt=0.5)
    assert tutoriel.STEPS[play.ui["tuto"]["step"]].key == "peuples" and tutoriel.doing(play.ui) == "vu"
    box = play.renderer.side_hits["box"]
    text = (box[0] + 30, box[1] + 80, box[2] - 60, 56)
    assert theme.overlap(play.renderer.tuto_hits["box"], text) == 0, (size, play.renderer.tuto_hits["box"], text)
    # Suivant, clique, fait passer ; l'etape d'apres (les combats) se lit sur
    # la carte : le panneau se ferme. Le joueur y va : la souris bouge (la
    # partie s'est ouverte sous elle, restee la ou le test d'avant cliquait
    # « Suivant » : un clic sans bouger ne compte pas, tour 8 quater,
    # fenetres.hold_still).
    pygame.mouse.set_pos((5, size[1] // 2))
    _frames(play, 1)
    _click_at(play, play.renderer.tuto_hits["next"])
    assert tutoriel.STEPS[play.ui["tuto"]["step"]].key == "combats" and play.side_panel is None


def test_the_tutorial_cross_says_what_it_does_and_asks_before_closing():
    """Le testeur : la croix n'avait pas de bulle, un clic fermait tout sans
    rien demander ; « comment le rouvrir ? »."""
    from src.kora import tutoriel
    st, play = _guided("manger")
    close = play.renderer.tuto_hits["close"]
    seen = _hover(play, (close[0] + close[2] // 2, close[1] + close[3] // 2))
    assert any(s.startswith("Fermer le tutoriel") and "F1" in s for s in seen), seen
    _click_at(play, close)
    assert tutoriel.is_open(play.ui) and tutoriel.closing(play.ui), "un seul clic ferme"
    # Un clic ailleurs sur la fiche : on ne ferme pas.
    box = play.renderer.tuto_hits["box"]
    _click_at(play, (box[0] + 20, box[1] + 60, 4, 4))
    assert tutoriel.is_open(play.ui) and not tutoriel.closing(play.ui)
    _click_at(play, close)
    _click_at(play, close)
    assert not tutoriel.is_open(play.ui)
    _press(play, pygame.K_F1)
    assert tutoriel.is_open(play.ui) and tutoriel.STEPS[play.ui["tuto"]["step"]].key == "manger"


def _far_band(st, play):
    """Sa bande, la camera tournee loin d'elle (la carte arrive d'ailleurs)."""
    from src.kora import partie_carte
    band = st.bands[partie_carte.first_player_band(st)]
    play.selected = None
    play.globe_yaw += 2.4
    _frames(play, 2)
    return band


def _band_on_screen(st, play, band):
    from src.kora.globe import view_params
    sw, sh = play.screen.get_size()
    cx, cy, f, d = view_params(play.zoom, sw, sh, HUD_HEIGHT)
    spot = layout.band_screen_positions(st, *play.cam(), cx, cy, f, d).get(band.id)
    return None if spot is None else (round(spot[0]), round(spot[1]))


def test_a_card_about_a_band_names_it_and_its_see_button_goes_there():
    """« La source chaude » : « un campement ici », pres d'un clan loin de
    l'ecran ; apres le choix, le campement etait introuvable. La pastille
    nomme la bande ; « Voir » range la carte (le temps reste arrete) et pose
    la camera sur elle ; la nouvelle du choix mene au lieu."""
    from src.kora import francais
    st, play = _play(size=(1536, 864))
    st.tribes[st.viewer].knowledge.add("huttes")
    band = _far_band(st, play)
    inst = _event(st, "source", band.id)
    # La nouvelle « A decider » mene a la bande (un clic au journal).
    news = [e for e in st.log.entries if e.text == "À décider : La source chaude."]
    assert news and news[-1].hex == band.position, [(e.text, e.hex) for e in news]
    opts = events.options_for(st, inst)
    who = events.names(st, inst)["band"]
    assert opts[1]["chips"][0][0] == francais.relire(f"un campement là où est {who}"), opts[1]["chips"]
    assert "ici" not in opts[1]["chips"][0][0]
    play.ui["event_open"] = inst.uid
    _frames(play, 2)
    see = play.renderer.event_hits["modal"]["see"]
    assert see is not None
    tip = _hover(play, (see[0] + see[2] // 2, see[1] + see[3] // 2))
    assert any(s.startswith(f"Voir où : la caméra va sur {who}") for s in tip), tip
    _click_at(play, see)
    assert play.ui.get("event_open") is None and events.find(st, inst.uid) is not None
    assert st.clock.paused and play.selected == band.id
    _frames(play, 90)
    spot = _band_on_screen(st, play, band)
    sw, sh = play.screen.get_size()
    assert spot is not None and 0 < spot[0] < sw and HUD_HEIGHT < spot[1] < sh, spot
    for rect in play.renderer.hard_rects():
        assert not (rect[0] <= spot[0] <= rect[0] + rect[2] and rect[1] <= spot[1] <= rect[1] + rect[3]), (spot, rect)
    # Le choix : le campement est la ou est la bande, et la nouvelle y mene.
    events.choose(st, inst.uid, 1)
    camp = [s for s in st.sites.values() if s.kind == "camp" and s.tribe_id == st.viewer]
    assert camp and camp[0].hex == band.position
    news = [e for e in st.log.entries if "campement" in e.text.lower()]
    assert news and all(e.hex == band.position for e in news), [(e.text, e.hex) for e in news]


def test_hovering_see_keeps_the_band_line_whole(monkeypatch):
    """2026-12-11, tour 7 (joue, sa partie de l'an 6) : la souris sur « Voir »
    d'une carte, la ligne de la bande s'ecrivait lettre par lettre, une
    par ligne, jusque sous la carte (le nom de la bulle prenait la place
    des lignes de la bande). Survolee ou non, elle reste une ligne."""
    from src.kora import bands, render_panels
    st, play = _play(size=(1536, 864))
    band = _far_band(st, play)
    assert bands.split_band(st, band.id) is not None, "deux bandes : la carte nomme la sienne"
    inst = _event(st, "hiver_rude", band.id)
    assert events.who_line(st, inst), "la carte nomme sa bande"
    play.ui["event_open"] = inst.uid
    _frames(play, 2)
    see = play.renderer.event_hits["modal"]["see"]
    rows = []
    real = render_panels._who_row
    monkeypatch.setattr(render_panels, "_who_row", lambda r, state, b, line, x, y: (rows.append(line), real(r, state, b, line, x, y)))
    tip = _hover(play, (see[0] + see[2] // 2, see[1] + see[3] // 2))
    assert any(s.startswith("Voir où") for s in tip), tip
    assert rows, "la ligne de la bande est dessinée"
    assert all(line == events.who_line(st, inst) for line in rows), sorted(set(rows))


def test_a_camp_that_cannot_be_made_says_so_and_is_never_chosen():
    """La meme famille : « S'y installer pour l'hiver » ne faisait rien quand
    la bande ne pouvait pas camper (sans Huttes et campements), en silence."""
    st, _p = _play(size=(1280, 720))
    tribe = st.tribes[st.viewer]
    tribe.knowledge.discard("huttes")
    inst = _event(st, "source")
    opts = events.options_for(st, inst)
    assert opts[1]["blocked"] == "Sans effet aujourd'hui : il faut connaître Huttes et campements.", opts[1]
    assert events.default_index(st, inst) == 0
    # « En faire un abri » (la grotte) : le campement ne se fera pas, le
    # prestige si ; l'option reste, sa pastille le dit.
    chip = events._chip_text(st, inst, ("camp",))
    assert chip == "sans effet : il faut connaître Huttes et campements", chip
    tribe.knowledge.add("huttes")
    assert not events.options_for(st, inst)[1]["blocked"]


def test_a_gain_the_reserve_cannot_hold_says_so():
    """« +6 sem. de vivres », et la reserve passait de 237 a 240 : elle etait
    presque pleine. La pastille et le detail le disent, en nombre ; une
    reserve pleine : « rien », et la pastille devient neutre. (2026-12-10,
    septieme tour : un nombre, celui qui arrive, « +3 vivres (réserve
    presque pleine) » ; la phrase dans le detail.)"""
    from src.kora.bands import stock_max
    st, _p = _play(size=(1280, 720))
    inst = _event(st, "source")
    band = st.bands[inst.band_id]
    full = stock_max(band, st)
    opt = events.Option("Partager", effects=(("stock", 6),))
    band.stock = full - 3.2
    chips = events.summary_chips(st, inst, opt)
    # UN nombre, celui qui arrive, en vivres (2026-12-10, tour 7, le testeur :
    # "+6 sem. de vivres (... : +3 vivres seulement)") ; le pourquoi en deux
    # mots, la phrase dans la bulle sans la redire (l'arbre, tour 7 : une
    # pastille, pas une phrase).
    assert chips[0][0] == "+3 vivres (réserve presque pleine)", chips
    assert chips[0][1] == "gain", chips
    lines = events.details(st, inst, opt)
    assert "Sa réserve est presque pleine : elle n'en prendra pas plus." in lines, lines
    assert not any(chips[0][0] in d for d in lines[1:]), lines
    band.stock = full
    chips = events.summary_chips(st, inst, opt)
    assert chips[0][0] == "rien (réserve pleine)" and chips[0][1] == "neutre", chips
    # De la place, ou presque tout arrive (9 sur 10) : rien a dire.
    band.stock = 0.0
    assert events.summary_chips(st, inst, opt)[0][0] == f"+{6 * band.population} vivres"
    band.stock = full - 0.95 * 6 * band.population
    assert "→" not in events.summary_chips(st, inst, opt)[0][0], events.summary_chips(st, inst, opt)
    # Le jeu ne change pas : la reserve prend ce qu'elle peut.
    band.stock = full - 3.2
    events.apply(st, inst, ("stock", 6))
    assert band.stock == pytest.approx(full)


def test_the_great_hunt_says_what_the_reserve_will_take():
    """La grande chasse (une decision) : « Vivres : 4 a 8 semaines », et la
    reserve presque pleine n'en prenait que quelques-uns."""
    from src.kora import decisions
    from src.kora.bands import stock_max
    st, _p = _play(size=(1280, 720))
    site, band = decisions._seat(st, st.viewer)
    band.stock = stock_max(band, st)
    lines = " ".join(decisions._hunt_gain(st, st.viewer, None))
    assert "est pleine : rien n'y entrera" in lines, lines
    band.stock = stock_max(band, st) - 12
    lines = " ".join(decisions._hunt_gain(st, st.viewer, None))
    assert "presque pleine : 12 vivres au plus y entreront" in lines, lines


def test_the_place_card_never_covers_the_band_card_nor_the_bottom():
    """La fiche du lieu au survol recouvrait la fiche de la bande (quatre fois
    en dix minutes) et touchait le bas de l'ecran."""
    W_, H_ = 1536, 864
    band = (480, 540, 570, 310)
    for mx in range(300, 1300, 60):
        for my in range(360, 540, 30):
            # Le cas du testeur : une de vos bandes (keep) la ou la fiche se
            # serait posee au-dessus ; avant, « garder la bande » passait
            # avant « eviter la fiche de la bande ».
            keep = [(mx + 20, my - 120, 62, 42), (mx - 300, my - 120, 62, 42)]
            x, y = theme.place_near(380, 170, mx, my, W_, H_, (), keep, HUD_HEIGHT + 8, [band], theme.MAP_CARD_BOTTOM)
            assert theme.overlap((x, y, 380, 170), band) == 0, (mx, my, x, y)
            assert y + 170 <= H_ - theme.MAP_CARD_BOTTOM
            assert not (x <= mx < x + 380 and y <= my < y + 170), "la fiche couvre la souris"
    # Dans le jeu : la fiche d'une case tient la fiche de la bande (et celle
    # du tutoriel, les panneaux) pour ce qu'elle ne couvre jamais.
    from src.kora import partie_carte
    st, play = _play(size=(W_, H_))
    play.selected = partie_carte.first_player_band(st)
    _frames(play, 3)
    card = play.renderer.band_hits["box"]
    calls = []
    real = theme.place_near

    def spy(*a, **k):
        calls.append((a, k))
        return real(*a, **k)

    theme.place_near = spy
    try:
        _hover(play, (card[0] + card[2] // 2, card[1] - 24), n=40)
    finally:
        theme.place_near = real
    assert calls, "aucune fiche de case au survol"
    for a, k in calls:
        hard = k.get("hard", a[9] if len(a) > 9 else ())
        bottom = k.get("bottom", a[10] if len(a) > 10 else 4)
        assert tuple(card) in [tuple(r) for r in hard] and bottom >= theme.MAP_CARD_BOTTOM, (hard, bottom)


def test_opening_tribu_never_moves_the_camera():
    """Le panneau Tribu s'ouvrait par-dessus la bande choisie : la camera la
    ramenait dans la carte libre (2026-12-08). 2026-12-10, tour 7 : la camera
    ne bouge jamais seule ; ouvrir puis fermer Tribu (ou le Journal) laisse
    la vue ou elle etait, meme sur la bande choisie (le joueur deplace la
    fenetre)."""
    from src.kora import partie_carte
    st, play = _play(size=(1536, 864))
    band = st.bands[partie_carte.first_player_band(st)]
    play.selected = band.id
    _frames(play, 60)
    box = layout.side_layout(1536, 864, panel="tribu")["box"]
    # La camera pose la bande sous l'endroit du panneau.
    base = play.globe_yaw
    for k in sorted(range(-150, 151), key=abs):
        play.globe_yaw = base + 0.01 * k
        spot = _band_on_screen(st, play, band)
        if spot is not None and box[0] + 80 < spot[0] < box[0] + box[2] - 80:
            break
    _frames(play, 2)
    spot = _band_on_screen(st, play, band)
    assert spot is not None and box[0] < spot[0] < box[0] + box[2], (spot, box)
    for panel in ("tribu", "journal"):
        cam = (play.globe_yaw, play.globe_pitch, play.zoom)
        play.side_panel = panel
        _frames(play, 90)
        assert (play.globe_yaw, play.globe_pitch, play.zoom) == cam, (panel, "ouvert : la vue a bouge")
        play.side_panel = None
        _frames(play, 90)
        assert (play.globe_yaw, play.globe_pitch, play.zoom) == cam, (panel, "ferme : la vue a bouge")


def test_the_tree_keeps_its_canvas_and_stays_quick():
    """L'arbre apres « Apprendre » : 50 ms par image chez le testeur. La
    toile (noms, liens, cartes) est gardee tant que rien ne change ; elle est
    refaite quand un savoir change d'etat. Ce qui est dessine ne change pas :
    les noms, la carte choisie, les textes coupes."""
    import statistics
    import time
    st, play = _tree((1536, 864))
    painted = []
    real_paint, real_draw = render_tech._paint, render_tech.draw
    lay = play.renderer.side_hits["tech"]
    names = dict(lay["names"])
    assert names
    render_tech.forget()
    _frames(play, 1)
    assert play.renderer.side_hits["tech"]["names"] == names, "la toile refaite ne dit pas la même chose"
    tid = _first_tech(st)
    tribe = st.tribes[st.viewer]
    before = render_tech._fingerprint(st, tribe)
    tribe.learning = tid
    assert render_tech._fingerprint(st, tribe) != before, "un savoir mis à l'étude ne refait pas la toile"
    times = []

    def paint(*a, **k):
        painted.append(1)
        return real_paint(*a, **k)

    def draw(*a, **k):
        t0 = time.perf_counter()
        try:
            return real_draw(*a, **k)
        finally:
            times.append(1000 * (time.perf_counter() - t0))

    render_tech._paint, render_tech.draw = paint, draw
    try:
        _frames(play, render_tech.CANVAS_FRAMES - 2)
    finally:
        render_tech._paint, render_tech.draw = real_paint, real_draw
    # Une fois refaite (le savoir a l'etude), la toile sert aux images d'apres.
    assert len(painted) == 1, len(painted)
    assert play.renderer.side_hits["tech"]["names"] == names
    # L'arbre seul (sans la carte ni la barre) : bien moins qu'une image a 60
    # par seconde (3 a 4 ms ici, 9,5 avant la toile).
    assert statistics.median(times) < 17, times


def test_the_tree_dragged_past_its_canvas_is_painted_to_the_edges():
    """La toile de l'arbre deborde la vue de CANVAS_MARGIN. Deplace plus loin
    qu'elle, l'arbre se repeint : a chaque pas, la toile couvre toute la vue,
    et ce que l'ecran montre est ce qu'une toile neuve montrerait (2026-12-25 :
    la toile posee trop loin laissait une bande vide, aucun essai ne la
    voyait)."""
    from src.kora import layout
    st, play = _tree((1536, 864))
    lay = play.renderer.side_hits["tech"]
    vx, vy, vw, vh = lay["view"]
    x0, y0, z = layout.clamp_cam((0.0, 0.0, 1.0), lay["view"], lay["world"])
    far = max(0.6 * vw, 0.6 * vh)
    moved = 0
    for dx, dy in ((0, 0), (far, 0), (far, far), (0, far), (2 * far, 2 * far), (0, 0)):
        cam = layout.clamp_cam((x0 + dx, y0 + dy, z), lay["view"], lay["world"])
        play.ui["tech_cam"] = cam
        _frames(play, 2)
        placed = render_tech._CANVAS["toile"]
        ox, oy, _z = placed["wcam"]
        now = play.renderer.side_hits["tech"]["cam"]
        left, top = placed["cam"][0] - (now[0] - ox) * z, placed["cam"][1] - (now[1] - oy) * z
        w, h = placed["surf"].get_size()
        assert left <= vx + 1 and top <= vy + 1 and left + w >= vx + vw - 1 and top + h >= vy + vh - 1, ("la toile couvre la vue", now, (left, top, w, h))
        shown = play.screen.subsurface((vx, vy, vw, vh)).copy()
        render_tech.forget()
        _frames(play, 1)
        fresh = play.screen.subsurface((vx, vy, vw, vh)).copy()
        spots = [(px, py) for px in range(0, vw, 23) for py in range(0, vh, 23)]
        differ = sum(max(abs(p - q) for p, q in zip(shown.get_at(s)[:3], fresh.get_at(s)[:3])) > 40 for s in spots)
        assert differ / len(spots) < 0.03, ("la même image qu'une toile neuve", (dx, dy), differ, len(spots))
        moved += abs(now[0] - x0) + abs(now[1] - y0) > 100
    assert moved >= 3, "l'arbre s'est bien déplacé"


def test_the_time_step_stops_the_time_at_its_end_and_closing_says_so():
    """Joue (2026-12-08) : apres « Le temps » (deux semaines), l'etape a lire
    « Manger » laissait le temps courir ; puis, corrige, deux semaines de
    plus passaient pendant le « C'est fait ». Le temps s'arrete DES le
    « C'est fait » : une simple pause, la barre dit « En pause » (2026-12-20)."""
    from src.kora import tutoriel
    st, play = _guided("temps", (1280, 720))
    week = st.tick_count
    _press(play, pygame.K_SPACE)
    assert not st.clock.paused
    for _ in range(600):
        _frames(play, 1, dt=0.05)
        if tutoriel.doing(play.ui) == "fait":
            break
    assert tutoriel.doing(play.ui) == "fait"
    assert st.clock.paused and play.pause_why is None
    _frames(play, 1, dt=0.0)
    assert play.renderer.hud_hits["pause_head"] == ("En pause", ""), play.renderer.hud_hits["pause_head"]
    assert st.tick_count - week <= 3, st.tick_count - week
    # La fiche attend Suivant (2026-12-08, cinquieme tour : elle passait
    # seule a « Manger » deux secondes plus tard).
    _frames(play, 40, dt=0.05)
    assert tutoriel.current(play.ui).key == "temps" and tutoriel.doing(play.ui) == "fait" and st.clock.paused
    _click_at(play, play.renderer.tuto_hits["next"])
    assert tutoriel.current(play.ui).key == "manger" and st.clock.paused
    close = play.renderer.tuto_hits["close"]
    _click_at(play, close)
    _click_at(play, close)
    assert not tutoriel.is_open(play.ui) and play.pause_why is None and st.clock.paused


def test_the_camp_under_its_band_is_drawn_beside_the_token():
    """« Le campement est introuvable » : il nait au point de la bande, et son
    jeton le couvrait. Il se dessine a gauche du jeton."""
    from src.kora import partie_carte, render, sites
    st, play = _play(size=(1536, 864))
    st.tribes[st.viewer].knowledge.add("huttes")
    band = st.bands[partie_carte.first_player_band(st)]
    assert sites.make_camp(st, band.id) is not None
    drawn = []
    real = render._draw_camp

    def spy(surf, cx, cy, color, size):
        drawn.append((cx, cy, size))
        return real(surf, cx, cy, color, size)

    render._draw_camp = spy
    try:
        _frames(play, 2)
    finally:
        render._draw_camp = real
    spot = _band_on_screen(st, play, band)
    from src.kora.globe import view_params
    radius = layout.band_radius(band.population, view_params(play.zoom, 1536, 864, HUD_HEIGHT)[3])
    assert drawn and spot is not None
    x, _y, size = drawn[-1]
    assert x + size <= spot[0] - radius + 1, (drawn[-1], spot, radius)
