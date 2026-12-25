"""Les textes et les bulles qui trompaient le joueur (les testeurs de la 0.34,
2026-12-03), chacun garde par un test sur ce qui est DESSINE (regle 4.10) :

  - une decision dont le cout est en vivres demande ces vivres : le conseil
    des clans etait "Possible" avec 0 vivre ("2 semaines de vivres pour
    chaque clan", payees par rien) ; la fete des morts et la dot du mariage
    de meme ;
  - la grande chasse dit ce qui manque : "Du gibier a moins de 6 lieues (0
    lieu)" se lisait "le gibier est a 0 lieue" ; maintenant le seuil, ce
    qu'on a, et ou est le gibier le plus proche ;
  - jamais "~" devant un nombre ("~3" se lisait "-3") : "environ 3" ;
  - une fiche de la carte ne cache ni la souris, ni vos bandes, ni les
    panneaux poses sur la carte s'il y a mieux (la fiche d'un lieu cachait
    la colonne Attachement de la bande ; apres un glisser, la fiche "Eau"
    s'ouvrait sur la bande) ;
  - un ordre de marche n'epingle pas la fiche du lieu ("Vallee" restait en
    bas a gauche), et la fiche epinglee dit comment l'oter ;
  - l'arbre des savoirs s'ouvre sur le savoir que l'objectif demande, la
    fiche le montre, son nom a la taille de ses voisins.
"""

import ast
import os
import pathlib
import re

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import (
    bands, decisions, francais, learning, objectifs, partie_carte, points, render, render_objectifs,
    render_tech, sim, theme,
)
from src.kora.globe import view_params
from src.kora.layout import HUD_HEIGHT, band_screen_positions
from src.kora.types import Terrain
from src.kora.world import make_filled_world, offset_to_axial
from test_corrections_testeur import W, H, _center, _click, _frames, _play

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple

SRC = pathlib.Path(__file__).resolve().parent.parent / "src" / "kora"


# --- les decisions ---------------------------------------------------------------------------


def _open_decision(play, did):
    # Les fiches de l'ecran se gardent une semaine (render_decisions._rows) :
    # l'etat vient de changer, elles se refont.
    play.state.__dict__.pop("_decisions_rows", None)
    decisions._MEMO.clear()
    play.ui["dec_filter"] = "toutes"
    play.ui["dec_pick"] = did
    play.open_screen("decisions")
    _frames(play, 2)
    lay = play.renderer.decisions_hits
    label, line = lay["list"][did]
    return label, line, lay["drawn"]


def _two_clans(st):
    band = st.bands[partie_carte.first_player_band(st)]
    other = bands.split_band(st, band.id)
    assert other is not None
    clans = decisions._clans(st, st.viewer)
    assert len(clans) >= 2
    return clans


def test_the_council_is_missing_its_food_when_the_clans_have_none():
    st, play = _play()
    clans = _two_clans(st)
    for b in clans:
        b.stock = 0.0
    loyalty = [b.loyalty for b in clans]
    label, line, drawn = _open_decision(play, "conseil_clans")
    # La liste : "Il manque 1", et ce qui manque, les vivres.
    assert label == "Il manque 1", label
    assert "vivres" in line, line
    # La fiche : la condition des vivres, rouge, et ce qu'on a.
    food = [(text, ok) for text, ok in drawn if "vivres" in text]
    assert food and not any(ok for _t, ok in food), drawn
    assert "dans chaque clan" in food[0][0] and "aucun vivre" in " ".join(t for t, _ok in food), food
    # Decider ne fait rien : personne ne paie avec rien.
    _click(play, _center(play.renderer.decisions_hits["buttons"]["ddecide:conseil_clans"]))
    _frames(play, 2)
    assert [b.loyalty for b in clans] == loyalty
    assert decisions.resting(st, st.viewer, "conseil_clans") == 0
    # Avec des vivres : possible.
    for b in clans:
        b.stock = 40.0 * b.population
    label, line, drawn = _open_decision(play, "conseil_clans")
    assert label == "Possible", (label, drawn)


def test_the_food_costs_of_the_other_decisions_are_conditions_too():
    """La meme famille : la fete des morts (des vivres au village) et la dot
    du mariage ; le seuil de la relation dit comme un seuil."""
    from test_ost_siege import _state, _village
    st = _state()
    band, _site = _village(st, 1, 1, pop=200, col=10)
    st.tribes[1].knowledge.add("ancetres")
    st.viewer = 1
    band.stock = 0.0
    for did in ("fete_morts", "mariage"):
        texts = [(c, ok) for c, ok in decisions.needs(st, 1, did, decisions.pick_target(st, 1, did)) if "vivres" in c]
        assert texts and not any(ok for _c, ok in texts), (did, decisions.needs(st, 1, did, decisions.pick_target(st, 1, did)))
    assert decisions.status(st, 1, "fete_morts")[0] == "manque"
    band.stock = 40.0 * band.population
    assert all(ok for c, ok in decisions.needs(st, 1, "fete_morts") if "vivres" in c)
    # Le mariage : "relation 20 au moins" (le seuil), jamais "(relation 20)"
    # seul, qu'on lisait comme la relation qu'on a.
    texts = " ".join(c for c, _ok in decisions.needs(st, 1, "mariage", decisions.pick_target(st, 1, "mariage")))
    assert "20 au moins" in texts, texts


def test_the_hunt_says_what_game_is_missing_and_where_it_is(monkeypatch):
    st, play = _play()
    monkeypatch.setattr(decisions, "_hunt_game", lambda state, where: 0)
    monkeypatch.setattr(decisions, "_nearest_game", lambda state, where: (9, "au nord-est"))
    # Le plus proche est garde d'un ordre a l'autre (decisions._NEAR) : les
    # images d'avant l'ont deja cherche sans le faux gibier.
    monkeypatch.setattr(decisions, "_NEAR", {})
    label, line, drawn = _open_decision(play, "grande_chasse")
    text = " ".join(t for t, _ok in drawn)
    assert label.startswith("Il manque"), label
    # « ici » ne disait pas ou (2026-12-08, troisieme tour) : la bande, nommee.
    assert "Du gibier dans 3 lieux au moins" in text and "(autour de la bande d" in text and ": aucun)" in text, text
    assert "le plus proche : à 9 lieues au nord-est" in text, text
    assert "0 lieu)" not in text and "(0 lieu" not in text
    # Un seul lieu a gibier : "1 seul", jamais "1 lieux".
    monkeypatch.setattr(decisions, "_hunt_game", lambda state, where: 1)
    _label, _line, drawn = _open_decision(play, "grande_chasse")
    assert ": 1 seul)" in " ".join(t for t, _ok in drawn)


def test_the_nearest_game_is_found_with_its_heading():
    st = sim.new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    band = st.bands[partie_carte.first_player_band(st)]
    near = decisions._nearest_game(st, band)
    assert near is None or (near[0] >= 0 and (near[1] == "" or near[1] in francais.CAPS))
    # Les caps : l'est, le nord (la rangee 0 est au nord), l'ouest, le sud.
    w = st.world
    here = offset_to_axial(10, 10)
    assert points.heading8(w, here, offset_to_axial(14, 10)) == 0
    assert points.heading8(w, here, offset_to_axial(10, 6)) == 2
    assert points.heading8(w, here, offset_to_axial(6, 10)) == 4
    assert points.heading8(w, here, offset_to_axial(10, 14)) == 6
    assert points.heading8(w, here, here) is None
    assert francais.au_cap(1) == "au nord-est" and francais.au_cap(None) == ""


# --- jamais "~" devant un nombre ------------------------------------------------------------


def _docstrings(tree) -> set:
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                out.add(id(first.value))
    return out


def test_no_tilde_before_a_number_anywhere_in_the_shown_texts():
    """Un texte du jeu ne met jamais "~" devant un nombre (on lisait "-3") :
    "environ 3" (francais.environ). Les docstrings et commentaires exceptes."""
    bad = []
    for path in sorted(SRC.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docs = _docstrings(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.JoinedStr):
                parts = node.values
                for a, b in zip(parts, parts[1:]):
                    if isinstance(a, ast.Constant) and isinstance(a.value, str) and re.search(r"~ ?$", a.value) and isinstance(b, ast.FormattedValue):
                        bad.append(f"{path.name}:{node.lineno}")
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                if re.search(r"~ ?[0-9]", node.value):
                    bad.append(f"{path.name}:{node.lineno}: {node.value[:60]}")
    assert not bad, " ; ".join(bad)


def test_the_tile_card_says_about_not_tilde():
    lines = sim.inspect_lines({"terrain_fr": "Vallée", "season_fr": "Été", "food": 3.0, "visible": False})
    assert "Nourriture : environ 3 (hors de vue)" in lines, lines
    assert not any("~" in line for line in lines)
    assert francais.environ(3.0) == "environ 3" and francais.environ(2, "semaine") == "environ 2 semaines"


# --- la place des fiches de la carte -----------------------------------------------------------


def test_a_card_near_the_mouse_never_covers_it_nor_what_it_keeps():
    sw, sh = 1536, 864
    for mx, my in ((5, 5), (sw - 3, sh - 3), (sw // 2, sh // 2), (sw - 100, 120), (60, sh - 40)):
        x, y = theme.place_near(300, 160, mx, my, sw, sh)
        assert not (x <= mx < x + 300 and y <= my < y + 160), (mx, my, x, y)
        assert 0 <= x and x + 300 <= sw and 0 <= y and y + 160 <= sh
    # Une bande juste a droite et dessous la souris : la fiche part ailleurs.
    band = (720, 440, 60, 60)
    x, y = theme.place_near(300, 160, 700, 420, sw, sh, keep=[band])
    assert theme.overlap((x, y, 300, 160), band) == 0
    # Un panneau a droite : la fiche va a gauche s'il y a la place.
    panel = (1100, 80, 436, 700)
    x, y = theme.place_near(300, 160, 1000, 300, sw, sh, shun=[panel])
    assert theme.overlap((x, y, 300, 160), panel) == 0


def _real_hover(play, at, frames=None):
    """La souris posee en `at` (la vraie boucle), le temps que la fiche vienne."""
    pygame.mouse.set_pos(at)
    real = pygame.mouse.get_pos
    pygame.mouse.get_pos = lambda: at
    try:
        play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=(0, 0, 0)))
        _frames(play, frames or int(render.HOVER_REST * 60) + 20)
    finally:
        pygame.mouse.get_pos = real
    return play.renderer.hover_rect


def test_the_tile_card_hides_neither_the_band_card_nor_the_band():
    st, play = _play()
    r = play.renderer
    box = r.band_hits["box"]
    # La souris juste au-dessus de la fiche de la bande, la ou la fiche du
    # lieu descendait sur sa colonne Attachement.
    at = (box[0] + box[2] - 60, box[1] - 24)
    rect = _real_hover(play, at)
    assert rect is not None, "la fiche du lieu se montre"
    assert theme.overlap(rect, box) == 0, (rect, box)
    assert not (rect[0] <= at[0] < rect[0] + rect[2] and rect[1] <= at[1] < rect[1] + rect[3])
    # La souris juste a gauche et au-dessus de la bande (apres un glisser) :
    # la fiche ne s'ouvre pas sur elle.
    band = st.bands[play.selected] if play.selected in st.bands else st.bands[partie_carte.first_player_band(st)]
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    bx, by = band_screen_positions(st, *play.cam(), cx, cy, f, d)[band.id][:2]
    at = (int(bx) - 30, int(by) - 30)
    rect = _real_hover(play, at)
    assert rect is not None, "la fiche du lieu se montre"
    assert r.keep_rects, "la bande est gardee"
    for keep in r.keep_rects:
        assert theme.overlap(rect, keep) == 0, (rect, keep)


def test_the_tile_card_leaves_the_side_panel_alone_when_it_can():
    st, play = _play()
    play.side_panel = "tribu"
    _frames(play, 3)
    panel = play.renderer.side_hits["box"]
    at = (panel[0] - 40, H // 2)
    rect = _real_hover(play, at)
    assert rect is not None, "la fiche du lieu se montre"
    assert theme.overlap(rect, panel) == 0, (rect, panel)



def test_the_tile_card_never_lands_on_an_open_panel():
    """2026-12-04 : la souris dans la mince marge de l'arbre des savoirs (la
    carte s'y voit sur quelques pixels) ouvrait la fiche "Vallee" PAR-DESSUS
    la fiche du savoir. Un panneau qui couvre l'ecran ne laisse pas de place :
    pas de fiche. Un panneau etroit (la tribu) en laisse : la fiche se pose a
    cote, jamais dessus."""
    st, play = _play()
    play.side_panel = "savoirs"
    _frames(play, 3)
    panel = play.renderer.side_hits["box"]
    for at in ((panel[0] - 4, H - 140), (panel[0] + panel[2] + 4, H // 2), (panel[0] - 4, H // 2)):
        if at[0] < 0 or at[0] >= W:
            continue
        rect = _real_hover(play, at)
        assert rect is None or theme.overlap(rect, panel) == 0, (at, rect, panel)
    play.side_panel = "tribu"
    _frames(play, 3)
    panel = play.renderer.side_hits["box"]
    rect = _real_hover(play, (panel[0] - 40, H // 2))
    assert rect is not None, "à côté d'un panneau étroit, la fiche se montre"
    assert theme.overlap(rect, panel) == 0, (rect, panel)

def _map_point(play, st):
    """Un point de la carte libre (sur le globe, sous aucune fiche), loin de la bande."""
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    for dx, dy in ((220, -120), (-220, -120), (260, 40), (-260, 40), (160, 160)):
        at = (W // 2 + dx, H // 2 + dy)
        if not play.renderer.covered(*at) and partie_carte.band_at_pixel(st, at[0], at[1], play.zoom, *play.cam(), W, H) is None:
            return at
    raise AssertionError("pas de point libre sur la carte")


def test_a_move_order_does_not_pin_the_place_and_the_pin_says_how_to_close(monkeypatch):
    st, play = _play()
    band = partie_carte.first_player_band(st)
    play.selected = band
    _frames(play, 2)
    at = _map_point(play, st)
    _click(play, at)
    _frames(play, 2)
    assert play.pinned_hex is None, "un ordre de marche n'epingle rien"
    assert play.renderer.pin_rect is None
    # Sans bande choisie, le clic examine le lieu : la fiche s'epingle, dit
    # comment l'oter, et un clic sur elle l'ote.
    play.selected = None
    _frames(play, 2)
    _click(play, at)
    _frames(play, 2)
    assert play.pinned_hex is not None
    pin = play.renderer.pin_rect
    assert pin is not None
    # Ce qui est ecrit dans la fiche epinglee : comment l'oter.
    written = []
    real = render.theme.text
    monkeypatch.setattr(render.theme, "text", lambda surf, s, *a, **k: written.append(s) or real(surf, s, *a, **k))
    _frames(play, 1)
    monkeypatch.setattr(render.theme, "text", real)
    assert any("un clic ou Échap" in s for s in written), written[-12:]
    _click(play, _center(pin))
    _frames(play, 2)
    assert play.pinned_hex is None and play.renderer.pin_rect is None


# --- l'arbre des savoirs et l'objectif ----------------------------------------------------------


def _open_tree(play):
    play.ui["tech_cam"] = None
    play.side_panel = "savoirs"
    _frames(play, 3)
    return play.renderer.side_hits["tech"]


def _inside(rect, view):
    x, y, w, h = rect
    return x >= view[0] - 1 and y >= view[1] - 1 and x + w <= view[0] + view[2] + 1 and y + h <= view[1] + view[3] + 1


def test_the_tree_opens_on_the_tech_the_goal_asks_for():
    st, play = _play()
    goal = objectifs.goal_tech(st)
    assert goal == objectifs.CAMP_TECH
    assert st.tribes[st.viewer].learning is None
    lay = _open_tree(play)
    names = lay["names"]
    assert goal in names, "la carte du savoir de l'objectif est dessinee"
    assert _inside(names[goal][2], lay["view"]), (names[goal][2], lay["view"])
    assert lay["detail_shown"] == goal, lay["detail_shown"]
    # Apprendre apprend ce savoir-la (des qu'on peut : un hiver traverse).
    st.tribes[st.viewer].practice["hivers"] = 1
    _frames(play, 2)
    assert learning.status(st, st.viewer, goal) == "disponible"
    _click(play, _center(play.renderer.side_hits["items"]["learn"]))
    _frames(play, 2)
    assert st.tribes[st.viewer].learning == goal


def test_the_goal_tech_name_has_the_size_of_its_neighbours():
    st, play = _play()
    lay = _open_tree(play)
    names = lay["names"]
    goal = objectifs.goal_tech(st)
    sizes = [size for tid, (size, _parts, _rect) in names.items() if not render_tech.tech.TECHS[tid].turning]
    common = max(set(sizes), key=sizes.count)
    assert names[goal][0] == common, (names[goal], common)
    # A tous les zooms de l'arbre, "Huttes et campements" a la taille commune.
    for z10 in range(40, 161, 5):
        play.ui["tech_cam"] = render_tech.clamp_cam((lay["cam"][0], lay["cam"][1], z10 / 100), lay["view"], lay["world"])
        _frames(play, 1)
        names = play.renderer.side_hits["tech"]["names"]
        if goal not in names:
            continue
        sizes = [size for tid, (size, _p, _r) in names.items() if not render_tech.tech.TECHS[tid].turning]
        common = max(set(sizes), key=sizes.count)
        assert names[goal][0] == common, (z10, names[goal], common)


def test_a_click_on_the_goal_step_opens_the_tree_on_its_tech():
    st, play = _play()
    play.side_panel = None
    # Le chemin est plie par defaut (2026-12-20) : un clic le deplie.
    _click(play, _center(play.renderer.goal_hits["toggle"]))
    _frames(play, 3)
    key = f"tech:{objectifs.CAMP_TECH}"
    hits = play.renderer.goal_hits
    assert key in hits, hits
    _click(play, _center(hits[key]))
    _frames(play, 3)
    assert play.side_panel == "savoirs"
    lay = play.renderer.side_hits["tech"]
    assert lay["detail_shown"] == objectifs.CAMP_TECH
    assert _inside(lay["names"][objectifs.CAMP_TECH][2], lay["view"])
    assert render_objectifs.goal_hit(play.renderer, *_center(hits[key])) == key


def test_the_card_shows_the_goal_before_any_other_tech():
    st, _play_ = _play()
    me = st.viewer
    goal = objectifs.goal_tech(st)
    assert learning.shown(st, me, None, goal) == goal
    assert learning.shown(st, me, "feu", goal) == "feu", "le savoir clique d'abord"
    st.tribes[me].knowledge.add(goal)
    assert objectifs.goal_tech(st) != goal


def test_the_tile_card_leaves_the_march_goal_visible():
    """Pres de la bande, la fiche cachait le but de la marche et sa duree
    ("2 semaines", ce qu'on venait d'ordonner) : il est garde comme la bande."""
    st, play = _play()
    play.selected = partie_carte.first_player_band(st)
    _frames(play, 2)
    at = _map_point(play, st)
    _click(play, at)
    _frames(play, 3)
    r = play.renderer
    band = st.bands[play.selected]
    assert band.path, "l'ordre de marche est donne"
    goals = [k for k in r.keep_rects if k[0] - 2 <= at[0] + 9 and abs(k[1] + 26 - at[1]) < 40]
    assert goals, (at, r.keep_rects)
    goal = goals[-1]
    rect = _real_hover(play, (goal[0] - 12, goal[1] + goal[3] + 10))
    assert rect is not None
    for keep in r.keep_rects:
        assert theme.overlap(rect, keep) == 0, (rect, keep)


def test_a_condition_that_is_a_tech_says_so():
    st = sim.new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    me = st.viewer
    texts = [c for c, _ok in decisions.needs(st, me, "mariage", decisions.pick_target(st, me, "mariage"))]
    assert "Mariages entre clans (savoir)" in texts, texts
    texts = [c for c, _ok in decisions.needs(st, me, "fete_morts")]
    assert "Culte des ancêtres (savoir)" in texts, texts


def test_the_card_goes_beside_the_token_under_the_mouse():
    """La souris SUR le jeton de la bande : toutes les places pres de la
    souris touchaient le jeton, et la fiche tombait sur la fiche de la bande
    (Collecte, Attachement) ou la colonne de l'objectif (le testeur,
    2026-12-03). Elle se pose maintenant a cote du jeton, hors des panneaux."""
    sw, sh = 1536, 864
    token = (770, 446, 60, 52)
    box = (560, 520, 520, 300)
    mx, my = 790, 470
    x, y = theme.place_near(300, 160, mx, my, sw, sh, shun=[box], keep=[token])
    rect = (x, y, 300, 160)
    assert theme.overlap(rect, token) == 0, rect
    assert theme.overlap(rect, box) == 0, rect
    assert not (x <= mx < x + 300 and y <= my < y + 160)


def test_hovering_your_band_token_describes_its_own_place():
    """Deux jetons serres se dessinent a cote de leur case : la fiche du
    chef decrivait la case voisine, sans "Vous" (le testeur, 2026-12-03)."""
    from src.kora.globe import pixel_to_hex_globe

    st, play = _play()
    clans = _two_clans(st)
    # De loin, les deux jetons serres debordent de leur case.
    play.zoom = 0.35
    _frames(play, 2)
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    spots = band_screen_positions(st, *play.cam(), cx, cy, f, d)
    neighbour = 0
    for band in clans:
        bx, by = spots[band.id][:2]
        for dx in range(-12, 13, 3):
            for dy in range(-12, 13, 3):
                at = (int(bx) + dx, int(by) + dy)
                hit = partie_carte.band_at_pixel(st, at[0], at[1], play.zoom, *play.cam(), W, H)
                if hit is None or hit.id != band.id:
                    continue
                under = pixel_to_hex_globe(at[0], at[1], st.world, *play.cam(), cx, cy, f, d)
                if under is not None and st.world.canonicalize(under) == st.world.canonicalize(band.position):
                    continue
                neighbour += 1
                _real_hover(play, at)
                card = play.renderer._hover_card
                assert card is not None, "la fiche se montre"
                info = card[0]
                assert info["hex"] == st.world.canonicalize(band.position), (info["hex"], band.position, at)
                assert info["band"] is not None and info["band"]["ally"], "la fiche dit Vous"
                if neighbour >= 4:
                    break
    assert neighbour, "un point du jeton est sur la case voisine (sinon le test ne garde rien)"
    me = partie_carte.first_player_band(st)
    bx, by = spots[me][:2]
    rect = _real_hover(play, (int(bx), int(by)))
    assert rect is not None
    for keep in play.renderer.keep_rects:
        assert theme.overlap(rect, keep) == 0, (rect, keep)
    box = play.renderer.band_hits.get("box")
    if box:
        assert theme.overlap(rect, box) == 0, (rect, box)


# --- ce que le testeur a vu ensuite (2026-12-03) -----------------------------------------------


def _detail_drawn(play, did):
    label, _line, drawn = _open_decision(play, did)
    lay = play.renderer.decisions_hits
    return label, " ".join(t for t, _ok in drawn), " ".join(lay.get("cost_drawn", [])), lay.get("effects_drawn", [])


def test_the_decisions_say_what_is_true_without_a_village():
    """Sans village : la razzia et le pillage des routes comptent aussi la
    cible qui manque ("Il manque 1" quand il en manquait 2) ; pas de "grenier
    vide" qui n'existe pas ; le risque n'est pas un gain ; le grain a un prix
    (pas "—"), la fete un cout (pas "0 vivres"), les eclaireurs disent d'ou
    ils comptent ; les recits ne coutent "rien"."""
    st, play = _play()
    assert decisions._village(st, st.viewer) == (None, None)
    for did in ("razzia", "piller_routes"):
        label, needs, cost, effects = _detail_drawn(play, did)
        assert label == "Il manque 2", (did, label, needs)
        assert "Un village" in needs and ("Un village à prendre" in needs or "Une route" in needs), needs
        assert "grenier" not in cost, cost
    _label, _needs, _cost, effects = _detail_drawn(play, "razzia")
    risks = [(e, tone) for e, tone in effects if "sortir la combattre" in e]
    assert risks and risks[0][1] == "perte", effects
    _label, _needs, cost, _effects = _detail_drawn(play, "acheter_grain")
    assert cost.strip() not in ("", "—") and "sicles" in cost, cost
    _label, _needs, cost, _effects = _detail_drawn(play, "grande_fete")
    assert not cost.startswith("0 "), cost
    _label, needs, cost, _effects = _detail_drawn(play, "eclaireurs")
    assert "Dans la bande du chef : 30 personnes au moins" in needs, needs
    assert "de la bande du chef" in cost, cost
    _label, _needs, cost, _effects = _detail_drawn(play, "recits")
    assert cost == "Rien", cost
    # Les textes d'ambiance ne decrivent pas un grenier ou des porteurs qui
    # ne sont pas la.
    assert not decisions.DECISIONS["rationner"].text.startswith("Le grenier ne tiendra pas")
    assert not decisions.DECISIONS["piller_routes"].text.startswith("Les porteurs des autres passent")


def test_a_second_click_on_decide_takes_nothing_else():
    """Apres Decider, la suivante se choisissait seule (filtre "Possibles"),
    son bouton sous la souris : un double-clic prenait deux decisions."""
    st, play = _play()
    clans = _two_clans(st)
    for b in clans:
        b.stock = 10.0 * b.population
    # Une seconde decision possible, juste apres dans la liste : les recits.
    tribe = st.tribes[st.viewer]
    tribe.knowledge.add("conte")
    tribe.practice["hivers"] = decisions.TALES_WINTERS
    play.state.__dict__.pop("_decisions_rows", None)
    decisions._MEMO.clear()
    play.ui["dec_filter"] = "possible"
    play.ui["dec_pick"] = "conseil_clans"
    play.open_screen("decisions")
    _frames(play, 2)
    possible = [d for d in decisions.DECISIONS if decisions.status(st, st.viewer, d, decisions.pick_target(st, st.viewer, d))[0] == "possible"]
    assert "conseil_clans" in possible and len(possible) >= 2, "une autre decision possible (sinon le test ne garde rien)"
    btn = play.renderer.decisions_hits["buttons"]["ddecide:conseil_clans"]
    at = (btn[0] + btn[2] // 2, btn[1] + btn[3] // 2)
    _click(play, at)
    _frames(play, 3)
    _click(play, at)
    _frames(play, 3)
    decided = set(st.tribes[st.viewer].decided)
    assert decided == {"conseil_clans"}, decided
    assert play.ui["dec_pick"] == "conseil_clans"


def test_the_food_tip_of_the_top_bar_gives_only_possible_gestures():
    """Sans village, la fiche des vivres de la barre du haut conseillait
    "rationnez, achetez du grain" (objectifs.food_state etait ecrit, pas
    branche)."""
    st, play = _play()
    for b in st.bands.values():
        if b.tribe_id == st.viewer:
            b.stock = 0.0
    st.__dict__.pop("_objectifs", None)
    # Courte : le total et les bandes en danger ; Alt tenu ("tip_all") :
    # toutes (2026-12-20).
    food_bar = next(a for a in render.hud_accounts(st) if a["key"] == "vivres")
    short = " ".join(line for line, _c, _r in food_bar["tip"])
    text = " ".join(line for line, _c, _r in food_bar["tip_all"])
    assert "rationnez" not in short and "achetez" not in short, short
    assert "rationnez" not in text and "achetez" not in text, text
    # Une ligne par bande, et sous chaque bande menacee ses morts et son geste
    # en peu de mots (2026-12-11, huitieme tour : la phrase entiere est dans
    # la bulle de l'alerte ; 2026-12-12, tour 8 ter, le testeur A : un seul
    # conseil, rien sur la pire).
    food = objectifs.food_state(st, st.viewer)
    assert all(row in text for row, _tone in food["rows"]), text
    for b in st.bands.values():
        if b.tribe_id != st.viewer:
            continue
        view = objectifs.band_food(st, b)
        gesture = next((c[1] for c in view["chips"] if c[2] == "conseil"), "")
        if view["verdict"] in ("faim", "vide", "juste") and gesture:
            assert gesture in text, (gesture, text)


def test_a_made_name_after_de_or_a_is_contracted():
    """"Les chasseurs de le clan d'Urraur" (un evenement) : "du clan"."""
    assert francais.relire("Les chasseurs de le clan d'Urraur") == "Les chasseurs du clan d'Urraur"
    assert francais.relire("Ils s'arrêtent à le clan d'Ilta.") == "Ils s'arrêtent au clan d'Ilta."
    assert francais.relire("Il faut de le faire.") == "Il faut de le faire."
    from src.kora.events import EVENTS

    bad = []
    for ev in EVENTS.values():
        for text in [ev.text] + [o.text for o in ev.options if o.text]:
            if "{band}" not in text:
                continue
            try:
                made = francais.relire(text.format_map(_Names(band="le clan d'Urraur")))
            except (KeyError, IndexError, ValueError):
                continue
            if re.search(r"\b(de|à) le ", made):
                bad.append(made[:80])
    assert not bad, bad


class _Names(dict):
    def __missing__(self, key):
        return "X"


def test_your_own_zone_in_the_fog_says_you():
    """"Zone des Utopie" : son propre peuple, comme un etranger."""
    from src.kora.vision import is_visible, vision_of

    st, _play_ = _play()
    me = st.viewer
    vis = vision_of(st, me)
    band = st.bands[partie_carte.first_player_band(st)]
    # Un lieu deja vu, hors de vue : la vue s'en va, la memoire reste.
    h = next(x for x in st.world.hexes_in_radius(band.position, 3) if st.world.canonicalize(x) is not None)
    h = st.world.canonicalize(h)
    vis.explored.add(h)
    vis.visible.discard(h)
    assert not is_visible(st, h, me)
    vis.zones[st.world._index(h)] = [me, 5.0]
    info = sim.hex_inspect(st, h)
    assert info["zone"] == ["Influence : vous (à votre dernière visite)"], info["zone"]


def test_the_event_card_says_which_choice_will_be_made():
    """"le choix par defaut sera fait" : lequel ?"""
    from src.kora import events
    from src.kora.events import EVENTS

    st, play = _play()
    band = st.bands[partie_carte.first_player_band(st)]
    inst = events._new_instance(st, EVENTS["visiteurs"], st.viewer, band.id)
    assert events.fire(st, inst)
    play.ui["event_open"] = inst.uid
    _frames(play, 2)
    said = play.renderer.event_hits["modal"]["deadline"]
    k = events.default_index(st, inst)
    label = events.options_for(st, inst)[k]["label"]
    assert f"le choix {k + 1} ({label})" in said and "par défaut" not in said, said


def test_a_locked_tech_button_says_locked():
    """Le badge "Verrouillé" et le bouton "Pas encore" sur la meme carte ;
    "disponible (en vert)" quand ses cartes sont bleu-vert."""
    st, play = _play()
    me = st.viewer
    from src.kora import tech

    locked = next(tid for tid in sorted(tech.TECHS) if learning.status(st, me, tid) == "verrouille")
    play.tech_pick = locked
    _open_tree(play)
    assert play.renderer.side_hits["tech"]["learn_label"] == STATE_LOCKED, play.renderer.side_hits["tech"].get("learn_label")
    assert "(en vert)" not in (SRC / "render_tech.py").read_text(encoding="utf-8")


STATE_LOCKED = render_tech.STATE_LABEL["verrouille"]


def test_a_clan_short_of_food_is_said_du_clan_and_il(monkeypatch):
    """Vu en jouant (2026-12-03) : la fiche des vivres de la barre disait
    "Les vivres de le clan d'Urraur ... si elle reste ou elle est"."""
    st, play = _play()
    clans = _two_clans(st)
    from src.kora import chiefs

    clan = next(b for b in clans if not chiefs.is_chief_band(st, b))
    assert clan.leader is not None
    real = objectifs.provisions
    # Un vrai manque (des morts prevues, plus que "a la limite" : bands.food_verdict).
    monkeypatch.setattr(objectifs, "provisions", lambda state, band, troops=False: {**real(state, band, troops), "out": 5, "short": 3 + clan.population} if band.id == clan.id else real(state, band, troops))
    monkeypatch.setattr(objectifs, "short_now", lambda band, warn: True)
    # Le plan d'hiver vient de la vraie prevision : sans lui (« gardez-le
    # ici » tairait le risque du clan, objectifs.waiting_on).
    from src.kora import situations
    monkeypatch.setattr(situations, "plan_of", lambda state, band: [])
    st.__dict__.pop("_objectifs", None)
    text = objectifs.food_state(st, st.viewer)["text"]
    assert "du clan" in text and "de le " not in text, text
    assert "s'il reste où il est" in text, text
    tip = next(a for a in render.hud_accounts(st) if a["key"] == "vivres")["tip"]
    assert "de le " not in " ".join(line for line, _c, _r in tip)



def test_the_decisions_tab_stays_once_it_came():
    """2026-12-04, le testeur : avant le premier village, l'onglet Decisions
    ne venait qu'avec une decision possible ; apres une famine a 0 vivre
    (le cout est une condition), plus rien ne l'etait et le bouton
    DISPARAISSAIT de la colonne. Venu, il reste : on le voit dessine."""
    from src.kora import render_decisions

    st, play = _play()
    real_rows = render_decisions._rows

    def rows_all(status):
        def fake(r, state, ui):
            out = real_rows(r, state, ui)
            return {did: dict(row, status=status) for did, row in out.items()}
        return fake

    _frames(play, 3)
    tabs = lambda: set((play.renderer.side_hits.get("tabs") or {}).keys())
    real = render_decisions._rows
    try:
        render_decisions._rows = rows_all("possible")
        _frames(play, 2)
        assert "decisions" in tabs(), "une decision possible : l'onglet vient"
        render_decisions._rows = rows_all("manque")
        _frames(play, 2)
        assert "decisions" in tabs(), "plus rien de possible : l'onglet reste"
    finally:
        render_decisions._rows = real
