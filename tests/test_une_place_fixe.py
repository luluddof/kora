"""Une place fixe, rien de cache (2026-12-11, huitieme tour). Deux testeurs
qui ne connaissent pas le code ont rejoue la 0.35.0 (les deux parties du
joueur, une partie neuve et le tutoriel) :

  - la fiche de la bande changeait de place sous la souris : apres
    « Scinder », elle sautait du bas a gauche au milieu, et le second clic par
    reflexe envoyait la moitie du clan marcher six semaines ; elle changeait
    de cote a chaque bande choisie, et de 410 pixels pendant une marche. Elle
    a UNE place, ses boutons ne bougent jamais ; ce qui passe dessous (le
    jeton, le but, le repere du conseil) se voit au travers : elle s'efface ;
  - aller voir sa bande (Tab, « Voir », une ligne de Tribu, une alerte, la
    pastille du conseil) : de tres loin, le zoom de jeu revient ; la bande et
    ses reperes dans la carte libre, jamais sous une fenetre ;
  - la fiche du tutoriel garde sa forme, Passer et Suivant une place ;
  - les bulles disent ce que la chose ne dit pas, une ligne par chose ;
  - les nouvelles ne bougent pas avec la souris ;
  - de petits textes justes (le sol d'un jeton, « votre clan », le lieu
    promis sous la carte d'evenement).

Chaque test se juge sur ce que le joueur voit (l'ecran dessine, les gestes
joues par la vraie boucle)."""

import os
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import events, fenetres, figures, layout, theme
from test_corrections_testeur import W, H, _frames
from test_donnees_et_etiquettes import _pawn, _pawn_at, _two_bands

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


def _buttons(r):
    return {k: tuple(v) for k, v in (r.band_hits.get("buttons") or {}).items() if k != "halt"}


def _press(play, at):
    pygame.mouse.set_pos(at)
    for e in (
        pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=(0, 0, 0)),
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=1),
        pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=1),
    ):
        play._on_event(e)
    _frames(play, 1)


# --- I1 : la fiche de la bande a une place, ses boutons ne bougent jamais -------------------


def test_the_band_card_never_moves_whatever_happens():
    """Le testeur A (« trois places en deux secondes »), le testeur B (« elle
    passe de l'une a l'autre quand je glisse la carte ou quand la bande
    marche ») : le jeton qui traverse la fiche pixel apres pixel, dans les
    deux sens ; une autre bande choisie ; Scinder ; Tribu et le Journal
    ouverts : ses boutons ne bougent jamais d'un pixel."""
    st, play, band, other = _two_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2, 160))
    _frames(play, 2)
    home = tuple(r.band_hits["box"])
    buttons = _buttons(r)
    assert home[0] < 40, ("en bas à gauche", home)
    assert home[1] + home[3] <= H - layout.MAP_BUTTON_H - 12, "au-dessus du bouton des cartes"
    y = home[1] + 60
    for xs in (range(home[0] - 60, home[0] + home[2] + 120, 8), range(home[0] + home[2] + 120, home[0] - 60, -8)):
        for x in xs:
            _pawn_at(play, band, (max(20, x), y))
            assert _buttons(r) == buttons, ("la fiche a bouge", x)
    _pawn_at(play, band, (W // 2, 300))
    play.selected = other.id
    _frames(play, 2)
    assert _buttons(r) == buttons, "une autre bande choisie"
    play.selected = band.id
    _frames(play, 2)
    _press(play, buttons["split"][:2])
    _frames(play, 3)
    assert play.selected in st.bands
    assert _buttons(r) == buttons, "apres Scinder"
    for panel in ("tribu", "journal"):
        play.side_panel = panel
        _frames(play, 3)
        assert _buttons(r) == buttons, panel
    play.side_panel = None
    _frames(play, 2)
    assert _buttons(r) == buttons


def _band_color_near(r, play, band, pawn):
    """Le pixel au centre du jeton a-t-il la couleur du peuple ? (En figures,
    2026-12-22 : un pixel des etoffes ou de l'anneau, autour de ce centre ; au
    centre meme, il y a des tentes.)"""
    color = r._people_color(play.state, band.tribe_id)
    x, y = int(pawn[0]), int(pawn[1])
    around = [(dx, dy) for dx in range(-30, 31) for dy in range(-30, 31)] if figures.actif() else [(0, 0)]
    pixels = [r.screen.get_at((x + dx, y + dy))[:3] for dx, dy in around if r.screen.get_rect().collidepoint(x + dx, y + dy)]
    got = min(pixels, key=lambda p: sum(abs(a - b) for a, b in zip(p, color[:3])))
    return sum(abs(a - b) for a, b in zip(got, color[:3])) < 60, got, color


def test_a_band_under_its_card_has_its_marker_and_the_card_stays_whole():
    """Ce qui compte ne se cache jamais. DEPUIS LE TOUR 8 QUATER (2026-12-12 ;
    les deux testeurs : les fenetres rondes percees dans la fiche cachaient
    son texte et la moitie de ses boutons) : la fiche reste pleine, le pixel
    sous le jeton a la couleur de la fiche ; la bande choisie, passee
    dessous, a son repere (Tab) a cote de la fiche ; la fiche reste a sa
    place."""
    st, play, band, other = _two_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 200, 160))
    _frames(play, 2)
    home = tuple(r.band_hits["box"])
    corner = (home[0] + home[2] - 14, home[1] + home[3] - 6)
    plain = r.screen.get_at(corner)[:3]
    spot = (home[0] + 200, home[1] + 40)
    _pawn_at(play, band, spot)
    for mouse in ((W // 2 + 200, 160), (home[0] + 60, home[1] + home[3] - 30)):
        pygame.mouse.set_pos(mouse)
        _frames(play, 20)
        pawn = _pawn(play, band)
        seen, got, color = _band_color_near(r, play, band, pawn)
        assert not seen, ("la fiche est pleine, sans trou", mouse, got, color)
        assert r.finder is not None and r.finder[1] == band.id, "son repère"
        assert r.screen.get_at(corner)[:3] == plain, "la fiche reste pleine"
        assert tuple(r.band_hits["box"]) == home


def test_a_card_opening_under_the_mouse_takes_no_reflex_click():
    """Un clic sur une bande la ou la fiche s'ouvre : la fiche s'ouvre sous
    la souris ; le second clic d'un double clic ne donne aucun ordre ; la
    bande choisie sort de sous sa fiche (tour 8 quater) ; un clic plus tard,
    la souris bougee, si."""
    st, play, band, other = _two_bands()
    r = play.renderer
    home = tuple(r.band_hits["box"])
    buttons = _buttons(r)
    split = buttons["split"]
    at = (split[0] + 8, split[1] + 12)
    _pawn_at(play, band, at)
    play.selected = None
    _frames(play, 2)
    assert not r.band_hits
    # Plus tard (la fiche partie ne prend plus le clic : Play.ghost_click) ;
    # fermee depuis plus de STILL_GONE en temps vrai, comme dans le jeu : elle
    # se rouvrira donc sous la souris (fenetres.drawn). Sans l'attente, apres
    # les autres tests (des images rapides), la fiche passait pour jamais
    # fermee, le second clic allait a la carte et arretait la camera.
    play.now += 1.0
    time.sleep(fenetres.STILL_GONE + 0.05)
    _frames(play, 2)
    n = len(st.bands)
    _press(play, at)
    _frames(play, 2)
    assert play.selected == band.id, "le clic sur le jeton choisit la bande"
    assert tuple(r.band_hits["box"]) == home
    _press(play, at)
    assert len(st.bands) == n, "le second clic par reflexe ne scinde pas"
    # Choisie sous sa fiche, la camera la sort de dessous (tour 8 quater :
    # Play._chosen_band_free) : le jeton se voit.
    _frames(play, 120)
    assert _band_color_near(r, play, band, _pawn(play, band))[0], "le jeton se voit"
    play.now += 1.0
    # Plus tard, la souris bougee sur le bouton : il marche (la fiche
    # ouverte sous la souris immobile attendait qu'elle bouge).
    free = (split[0] + split[2] - 6, split[1] + split[3] // 2)
    pygame.mouse.set_pos(free)
    _frames(play, 3)
    _press(play, free)
    _frames(play, 3)
    assert len(st.bands) == n + 1, "plus tard, le bouton marche"


# --- I6, I7 : aller voir sa bande (une ligne de Tribu, Tab, « Voir ») ----------------------


def _settle(play, n=90):
    pygame.mouse.set_pos((W // 2, 120))
    _frames(play, n)


def _free_of(r, pawn, rects):
    from src.kora.layout import pawn_rect
    return not any(theme.overlap(pawn_rect(pawn), rect) for rect in rects if rect)


def test_a_click_on_a_tribe_line_shows_the_band():
    """Les deux testeurs : dans Tribu, un clic sur le NOM d'une ligne
    allumait la ligne, la carte ne bougeait pas ; il fallait le petit bouton
    « Voir ». Un clic sur la ligne la choisit et la camera y va : son jeton
    dans la carte libre, ni sous Tribu ni sous sa fiche."""
    st, play, band, other = _two_bands()
    r = play.renderer
    _pawn_at(play, other, (W - 300, H - 200))
    play.side_panel = "tribu"
    _frames(play, 3)
    row = r.side_hits["items"][f"tribe_row:{other.id}"]
    _press(play, (row[0] + 40, row[1] + row[3] // 2))
    assert play.selected == other.id
    _settle(play)
    pawn = _pawn(play, other)
    assert 0 < pawn[0] < W and 0 < pawn[1] < H
    assert _free_of(r, pawn, [r.side_hits["box"], r.band_hits.get("box")]), (pawn, r.side_hits["box"])


def test_tab_and_voir_from_far_come_close():
    """Le testeur B : toute la planete a l'ecran, Tab et « Voir » centraient
    la bande sans rapprocher, elle restait un point de 8 pixels ; le README
    dit « de tres loin, elle se rapproche ». De tres loin, le zoom de jeu
    revient ; de pres, Tab ne change pas le zoom."""
    from src.kora import partie_ecrans
    from src.kora.layout import focus_zoom_for
    for how in ("tab", "voir"):
        st, play, band, other = _two_bands()
        r = play.renderer
        play.zoom = play.zoom_goal = 0.7
        _frames(play, 3)
        assert partie_ecrans.too_far(play.zoom, W, H)
        if how == "tab":
            play.selected = other.id
            play.band_action("next")
        else:
            play.side_panel = "tribu"
            _frames(play, 3)
            see = r.side_hits["items"][f"tribe_see:{band.id}"]
            _press(play, (see[0] + 10, see[1] + 8))
        _settle(play, 120)
        assert abs(play.zoom - focus_zoom_for(st.world)) < 0.05, (how, play.zoom)
    zoom = play.zoom = play.zoom_goal = 2.4
    _frames(play, 3)
    play.band_action("next")
    _settle(play)
    assert abs(play.zoom - zoom) < 1e-6, "de près, Tab ne zoome pas"


def test_tab_and_voir_put_the_band_and_its_march_beside_an_open_window():
    """Le testeur A : Tribu ouverte, Tab posait la bande coincee sous la
    fenetre ; apres « Voir », le but de la marche restait cache sous Tribu.
    La bande, Tribu ouverte, marche vers l'est (sous Tribu) : Tab y va, et
    « Voir » aussi ; son jeton et le bout de sa marche se voient, a cote de
    la fenetre, ni sous la fiche ni sous la colonne."""
    from src.kora import bands as bands_
    from src.kora.world import axial_to_offset, offset_to_axial
    for how in ("tab", "voir"):
        st, play, band, other = _two_bands()
        r = play.renderer
        col, row = axial_to_offset(band.position)
        assert bands_.set_goto(st, band.id, offset_to_axial(col + 6, row))
        play.side_panel = "tribu"
        _frames(play, 3)
        box = r.side_hits["box"]
        _pawn_at(play, band, (box[0] + 200, box[1] + 120))
        assert play.band_unseen(band.id), "sous Tribu"
        if how == "tab":
            play.band_action("next")
            assert play.selected == band.id, "Tab va d'abord à la bande cachée"
        else:
            see = r.side_hits["items"][f"tribe_see:{band.id}"]
            _press(play, (see[0] + 10, see[1] + 8))
        _settle(play)
        pawn = _pawn(play, band)
        hide = [r.side_hits["box"], r.band_hits.get("box"), r.goal_box]
        assert _free_of(r, pawn, hide), (how, pawn, hide)
        assert r.card_things, (how, "le bout de la marche est dessine")
        for thing in r.card_things:
            assert not any(theme.overlap(thing, rect) for rect in hide if rect), (how, thing, hide)


# --- I4 : une bulle dit ce que la carte ne dit pas ----------------------------------------


def test_a_choice_bubble_never_repeats_its_card_nor_hides_the_next_choice(monkeypatch):
    """Le testeur A (« Le grand troupeau ») : la bulle du choix 1 faisait 5 a
    6 lignes, dont le nom et les etiquettes de la carte recopies ; seules
    « Vous connaissez Chasse a l'epieu : +10 % » et « Des suites possibles »
    apprenaient quelque chose ; elle cachait le choix 2. La bulle n'a plus
    ni le nom ni les pastilles que la carte montre, et elle ne couvre pas un
    autre choix."""
    from src.kora import theme as theme_
    from test_arbre_et_textes_coupes import _event
    st, play, band, other = _two_bands()
    r = play.renderer
    inst = _event(st, "troupeau", band.id)
    play.ui["event_open"] = inst.uid
    _frames(play, 3)
    lay = r.event_hits["modal"]
    opts = events.options_for(st, inst)
    drawn = []
    real = theme_.tooltip
    monkeypatch.setattr(theme_, "tooltip", lambda surf, lines, *a, **k: drawn.append((lines, real(surf, lines, *a, **k))) or drawn[-1][1])
    for i, opt in enumerate(opts):
        x, y, w, h = lay["options"][i]
        drawn.clear()
        monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + 120, y + 14))
        _frames(play, 2)
        if not drawn:
            continue  # rien a ajouter a la carte : pas de bulle
        lines, rect = drawn[-1]
        texts = [str(row[0]) for row in lines]
        assert opt["label"] not in texts, texts
        assert not any(len(row) > 2 and row[2] == "pastilles" for row in lines), texts
        assert len(lines) <= 3, texts
        for j in range(len(opts)):
            other_rect = lay["options"][j]
            if j != i:
                assert not theme_.overlap(rect, other_rect), (i, j, rect, other_rect, texts)


def test_the_food_bubble_of_the_bar_is_one_line_per_thing():
    """Le testeur B : la bulle des vivres de la barre du haut faisait huit
    lignes de phrases (« Les vivres de la bande d'Ilta seront epuises dans
    environ 31 semaines, en plein hiver, si elle reste ou elle est. Conseil
    : ... »), puis la meme chose, ligne par ligne. Chaque bande, son
    conseil, le total : une ligne chacun, dans la bulle telle qu'elle est
    dessinee."""
    import re
    from src.kora import render
    from test_nombres import _autumn
    st, play, band = _autumn()
    st.__dict__.pop("_objectifs", None)
    food = next(a for a in render.hud_accounts(st) if a["key"] == "vivres")
    width = food.get("tip_w", 340) - 26
    rows = theme.with_terms(food["tip"])
    for text, _col, role in rows:
        n = len(theme.wrap(theme.font(role), str(text), width))
        assert n == 1, (text, n)
    assert len(rows) <= 2 + render.HUD_FOOD_ROWS + 2, [r[0] for r in rows]
    assert not any(re.search(r"\(\d+ lieues", str(r[0])) for r in rows), "le détail du repère est dans la bulle de l'alerte"


# --- I5 : les nouvelles ne bougent pas avec la souris ------------------------------------


def test_the_news_never_move_with_the_mouse(monkeypatch):
    """Le testeur A : la souris en bas a droite, les nouvelles montaient. La
    cause : la fiche de la bande changeait de place (sa bande passait
    dessous : elle allait en bas a droite) et les nouvelles, posees au-dessus
    d'elle, montaient avec. Ou que soient la bande et la souris, les
    nouvelles restent a leur place."""
    st, play, band, other = _two_bands()
    r = play.renderer
    play.toast("Une nouvelle d'essai.")
    play.toast("Une autre nouvelle, un peu plus longue, pour voir.")
    _frames(play, 40)  # elles ont fini d'entrer (elles glissent en venant)
    seen = set()
    for at, spot in (((W // 2, 300), (W // 2, 300)), ((700, H - 110), (W - 120, H - 40)), ((700, H - 110), (W - 300, H - 120)),
                     ((W // 2, 300), (300, H - 60)), ((900, H - 110), (W // 2, H - 30))):
        _pawn_at(play, band, at)  # la bande en bas, au milieu : la ou l'ancienne fiche se posait
        monkeypatch.setattr(pygame.mouse, "get_pos", lambda spot=spot: spot)
        _frames(play, 2)
        seen.add(tuple(tuple(t[0]) for t in r.toast_rects))
    assert len(seen) == 1 and next(iter(seen)), seen


# --- I8 : des textes justes ---------------------------------------------------------------


def test_the_bubble_of_a_band_names_the_ground_its_card_names(monkeypatch):
    """Le testeur B, de tres loin : la bulle survolee sur deux bandes
    s'appelait « Savane » (la forme dessinee sous le point du jeton) et
    decrivait leur vallee (« Terre a cultiver », « Vous · 20 ») ; la fiche de
    la bande disait « Vallee ». Sur un jeton : le sol de sa case, celui de
    sa fiche et de ce que la bulle decrit. Hors des jetons (tour 8 bis) : le
    lieu ou mene un clic (partie_carte.place_under), de son nom : celui du
    sol dessine quand un lieu voisin l'a ; ici, aucun lieu n'est une savane
    (le sol dessine est truque) : la bulle ne dit pas « Savane » d'une
    vallee."""
    from src.kora import globe_draw, render as render_mod
    from src.kora.types import Terrain
    st, play, band, other = _two_bands()
    monkeypatch.setattr(globe_draw.Planet, "terrain_at", lambda self, lon, lat: Terrain.SAVANE)
    seen = []
    real = render_mod.Renderer.draw
    monkeypatch.setattr(render_mod.Renderer, "draw", lambda self, *a, **k: seen.append(a[12] if len(a) > 12 else k.get("hover_info")) or real(self, *a, **k))
    x, y, _r = _pawn(play, band)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (int(x), int(y)))
    _frames(play, 2)
    info = seen[-1]
    assert info is not None and info["hex"] == band.position, info
    assert info["terrain_fr"] == "Vallée", info["terrain_fr"]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (int(x) + 160, int(y) + 90))
    _frames(play, 2)
    assert seen[-1] is not None and seen[-1]["terrain_fr"] == "Vallée", "hors du jeton : le lieu où mène le clic, de son nom"


def test_the_marker_of_a_clan_says_clan(monkeypatch):
    """Le testeur B : le repere du clan de Maeeta, hors de vue, disait
    « votre bande » ; ailleurs, ce mot dit la bande du chef. Le repere dit
    ce que la fiche dit : « votre clan » ; sa bulle le nomme."""
    from src.kora import render as render_mod
    st, play, band, other = _two_bands()
    r = play.renderer
    play.selected = other.id
    yaw, pitch, roll = play.cam()
    play.set_cam((yaw + 3.14159, pitch, roll))
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (W // 2, 200))
    _frames(play, 3)
    assert r.finder is not None and r.finder[1] == other.id
    assert r.finder_word == "votre clan", r.finder_word
    assert render_mod.finder_word(st, band) == "votre bande"
    x, y, w, h = r.finder[0]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w // 2, y + h // 2))
    _frames(play, 2)
    assert r.finder_tip is not None and r.finder_tip[0][0][0].startswith("Le clan"), r.finder_tip


def test_a_place_under_the_event_card_is_shown_at_its_nearest_edge(monkeypatch):
    """Le testeur A (« Un hiver terrible », choix 2) : le lieu promis etait
    sous la carte de l'evenement ; sa pointe, collee au bord haut, « a peine
    visible ». Le lieu sous la dalle : au bord le plus proche, en face de
    lui, sur un fond sombre, « sous la fiche »."""
    from src.kora import events as ev_mod, render_panels
    from src.kora.globe import hex_to_globe_screen
    from src.kora.world import axial_to_offset, offset_to_axial
    from test_arbre_et_textes_coupes import _event
    st, play, band, other = _two_bands()
    r = play.renderer
    inst = _event(st, "hiver_rude", band.id)
    play.ui["event_open"] = inst.uid
    _frames(play, 3)
    lay = r.event_hits["modal"]
    bx, by, bw, bh = lay["box"]
    # Un lieu sous la dalle, pres de son bord gauche.
    yaw, pitch, roll, gcx, gcy, focal, dist = r.globe_view
    col, row = axial_to_offset(band.position)
    goal = None
    for dc in range(-60, 60):
        for dr in range(-40, 40):
            hx = offset_to_axial((col + dc) % 480, row + dr)
            at = hex_to_globe_screen(hx, st.world, yaw, pitch, roll, gcx, gcy, focal, dist)
            if at is not None and bx + 30 < at[0] < bx + 80 and by + bh * 0.4 < at[1] < by + bh * 0.6:
                goal = (hx, at)
                break
        if goal:
            break
    assert goal is not None
    monkeypatch.setattr(ev_mod, "march_aim", lambda *a, **k: {"hex": goal[0], "walk": 7, "band": band.id})
    opts = ev_mod.options_for(st, inst)
    i = next(i for i, o in enumerate(opts) if not o["blocked"])
    x, y, w, h = lay["options"][i]
    for o in opts:
        o["aim"] = {"hex": goal[0], "walk": 7, "band": band.id}
    r._event_reading = ((None,), opts, 0)
    monkeypatch.setattr(render_panels, "_event_reading", lambda *a: (opts, 0))
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: (x + w - 40, y + 12))
    _frames(play, 2)
    tag = r.aim_tag
    assert tag is not None
    assert not theme.overlap(tag, lay["box"]), (tag, lay["box"])
    assert tag[0] + tag[2] <= bx and abs((tag[1] + tag[3] / 2) - goal[1][1]) < 40, (tag, goal[1])


# --- I2 : le repere du conseil ------------------------------------------------------------


def test_the_advice_chip_shows_the_marker_and_its_band_in_the_free_map():
    """Le testeur A : le repere du conseil (« ½ · 3 sem. ») colle au bord bas
    de l'ecran, son trait sous la fiche. Un clic sur la pastille du conseil
    pose le repere et sa bande dans la carte libre : ni sous la fiche, ni
    sous la colonne, ni au bord, Tribu ouverte ou non."""
    from src.kora.globe import hex_to_globe_screen
    from src.kora.world import axial_to_offset, offset_to_axial
    for panel in (None, "tribu"):
        st, play, band, other = _two_bands()
        r = play.renderer
        play.side_panel = panel
        _frames(play, 3)
        col, row = axial_to_offset(band.position)
        where = offset_to_axial(col + 7, row + 5)
        # La bande et son repere en bas a gauche, sous la fiche.
        _pawn_at(play, band, (200, H - 60))
        play.look_advice_free(band.id, where)
        _settle(play)
        yaw, pitch, roll, gcx, gcy, focal, dist = r.globe_view
        at = hex_to_globe_screen(where, st.world, yaw, pitch, roll, gcx, gcy, focal, dist)
        pawn = _pawn(play, band)
        hide = [r.side_hits.get("box") if panel else None, r.band_hits.get("box"), r.goal_box]
        mark = (at[0] - 30, at[1] - 30, 120, 60)
        assert 0 <= mark[0] and mark[0] + mark[2] <= W and 60 <= mark[1] and mark[1] + mark[3] <= H - 8, (panel, at)
        assert not any(theme.overlap(mark, h) for h in hide if h), (panel, mark, hide)
        assert _free_of(r, pawn, hide), (panel, pawn, hide)


# --- I3 : la fiche du tutoriel garde sa forme ---------------------------------------------


def test_a_window_moved_near_the_tutorial_card_never_folds_it():
    """Le testeur B : une fenetre posee pres de la fiche du tutoriel la
    repliait (texte coupe, « Suivant » sautait de 84 pixels, la colonne de
    gauche montait). Peuples deplacee par le joueur tout contre elle : la
    fiche garde sa boite et son bouton ; Passer (le geste pas fait) est a la
    place de Suivant."""
    from test_arbre_et_textes_coupes import _guided
    st, play = _guided("bande")
    r = play.renderer
    _frames(play, 2)
    box, nxt = tuple(r.tuto_hits["box"]), tuple(r.tuto_hits["next"])
    column = r.goal_box
    play.side_panel = "peuples"
    _frames(play, 2)
    panel = r.side_hits["box"]
    # Le joueur la pose contre la fiche (fenetres.py : son decalage).
    play.win_moves["panel:peuples"] = (box[0] + box[2] - 40 - panel[0], box[1] + 20 - panel[1])
    _frames(play, 3)
    assert theme.overlap(r.side_hits["box"], box), (r.side_hits["box"], box)
    assert tuple(r.tuto_hits["box"]) == box, (r.tuto_hits["box"], box)
    assert tuple(r.tuto_hits["next"]) == nxt
    assert r.goal_box == column
