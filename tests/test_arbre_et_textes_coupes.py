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


def test_a_long_news_shows_whole_and_stays_under_the_mouse():
    """« ... Remplissez la réserve avant l'hiv… » : une nouvelle coupee a 6
    lignes, le bloc vide au-dessus, et partie en 4 secondes. Elle prend la
    place du bloc ; sous la souris, elle reste."""
    st, play = _play(size=(1536, 864))
    text = (
        "Risque : la disette. Si la bande d'Ilta hiverne où elle est, ses vivres seront épuisés dans environ "
        "26 semaines : l'hiver d'ici (il vient dans environ 12 semaines, pour 12 semaines) n'y donne que 10 "
        "vivres par semaine pour 44 bouches ; il manquera environ 5 vivres. Remplissez la réserve avant l'hiver, "
        "hivernez sur une terre plus riche ou plus douce, ou scindez la bande (moins de bouches au même endroit)."
    )
    play.toasts.append({"text": text, "age": 0.0, "seq": -1, "hex": None, "combat": False})
    pygame.mouse.set_pos((5, 860))
    _frames(play, 2)
    rects = play.renderer.toast_rects
    assert rects, "pas de nouvelle dessinee"
    rect, toast, shown = rects[-1]
    assert len(shown) > 6 and not shown[-1].endswith("…"), shown
    assert " ".join(shown) == text, "la nouvelle n'est pas dite en entier"
    # Sous la souris : elle reste, entiere.
    pygame.mouse.set_pos((rect[0] + rect[2] // 2, rect[1] + rect[3] // 2))
    _frames(play, 400, dt=1 / 30)
    assert any(t is toast for t in play.toasts) and toast["age"] <= 3.0, toast["age"]
    # La souris partie : elle s'en va.
    pygame.mouse.set_pos((5, 860))
    _frames(play, 120, dt=1 / 30)
    assert not any(t is toast for t in play.toasts)


def test_an_era_banner_and_the_fork_open_their_bubble():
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
    assert any(s.startswith(want) and "Clic : l'arbre des savoirs" in s for s in seen), seen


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
