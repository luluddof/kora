"""Ce qu'on voit et ce qu'on clique, quatrieme tour (2026-12-12, tour 8
quater). Deux testeurs qui ne connaissent pas le code ont rejoue la fusion du
tour 8 ter :

  - les fenetres rondes percees dans la fiche de la bande cachaient son texte
    (« 2 anciens », « hiver ici », la puce « Arrêter ici [Q] ») et la moitie
    du bouton « Arrêter Q » : un clic sur sa moitie cachee allait a la carte
    et n'arretait pas la marche. La fiche se lit en entier, ses boutons
    restent des boutons ; ce qui est a vous dessous a un onglet a son bord ;
    la bande choisie n'y reste jamais (la camera la pose dans la place
    libre, comme Tab) ;
  - une carte ouverte par E sous la souris immobile allumait un choix et
    prenait le clic donne sans bouger : tout ce qui s'ouvre sous une souris
    immobile (une fenetre, la fiche, le menu, les Reglages) attend qu'elle
    bouge, et le dit a la souris ;
  - ce qui cache autre chose (F3 sur l'arbre, la bulle d'une alerte sur les
    alertes, la bulle d'une jauge sur le titre de la fiche, la bulle du lieu
    sur la colonne, « Voir » du Journal sur vos bandes, le chemin qui frole
    un jeton) ; les lignes coupees par « … » ; et les petites choses (l'alerte
    collee a son icone, le detail de Tribu, Scinder sans conseil, l'aide
    restee apres le geste).

Chaque test se juge sur ce que le joueur voit et fait (l'ecran dessine, les
gestes joues par la vraie boucle), et echoue sur le code d'avant (4a2d555)."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import bands as bands_
from src.kora import fenetres, render_objectifs, theme
from src.kora.layout import card_covers
from test_ce_qu_on_voit import _click, _ev, _middle
from test_corrections_testeur import W, H, _frames, _play
from test_donnees_et_etiquettes import _pawn, _pawn_at, _two_bands

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


def _march(st, band, dcol=0, drow=6):
    from src.kora.world import axial_to_offset, offset_to_axial
    col, row = axial_to_offset(band.position)
    assert bands_.set_goto(st, band.id, offset_to_axial(col + dcol, row + drow))
    assert band.path


def _key(play, key, uni=""):
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=uni, scancode=0))


# --- 1 : la fiche se lit en entier, ses boutons restent des boutons -----------------------------


def test_a_band_under_the_halt_button_never_eats_the_click():
    """Le testeur B (et A) : une bande sous la fiche, sa fenetre posee sur la
    moitie du bouton « Arrêter Q » ; le clic sur cette moitie allait a la
    carte et la marche continuait, sans rien dire. Une de vos bandes sous le
    bouton : le clic sur lui arrete la marche."""
    st, play, band, other = _two_bands()
    r = play.renderer
    _march(st, band)
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    halt = r.band_hits["buttons"]["halt"]
    # L'autre bande sous le bouton (la camera tournee : la bande choisie,
    # elle, au-dessus de la fiche).
    _pawn_at(play, other, _middle(halt))
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 40)
    assert band.path, "elle marche encore"
    play.now += 2.0
    halt = r.band_hits["buttons"]["halt"]
    _click(play, _middle(halt))
    assert not band.path, "le bouton « Arrêter » arrête la marche"


def test_the_card_has_no_hole_and_your_band_under_it_has_a_tab():
    """Une de vos bandes sous la fiche : la fiche reste pleine (le pixel sous
    le jeton a la couleur de la fiche, pas celle du jeton) ; un onglet a son
    bord, hors d'elle, la montre ; un clic sur l'onglet la choisit et la
    camera la pose dans la place libre ; aucun ordre ne part."""
    st, play, band, other = _two_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.band_hits["box"]
    _pawn_at(play, other, (box[0] + box[2] // 2, box[1] + box[3] // 2))
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 4)
    pawn = _pawn(play, other)
    color = r._people_color(st, other.tribe_id)
    got = r.screen.get_at((int(pawn[0]), int(pawn[1])))[:3]
    assert sum(abs(a - b) for a, b in zip(got, color[:3])) > 60, ("pas de trou dans la fiche", got, color)
    tabs = [t for t in r.under_tabs if t[1] == "band" and t[2] == other.id]
    assert tabs, ("un onglet pour la bande sous la fiche", r.under_tabs)
    rect = tabs[0][0]
    assert not theme.overlap(rect, box), ("l'onglet est hors de la fiche", rect, box)
    paths = {b.id: list(b.path) for b in st.bands.values()}
    play.now += 2.0
    _click(play, _middle(rect), frames=3)
    assert play.selected == other.id, "le clic choisit la bande"
    assert play.cam_goal is not None, "la camera y va"
    assert {b.id: list(b.path) for b in st.bands.values()} == paths, "aucun ordre"
    _frames(play, 120)
    assert not card_covers(r.band_hits["box"], _pawn(play, other)), "elle est sortie de sous la fiche"


def test_your_band_under_the_news_has_a_tab_and_the_news_reads_whole():
    """Le testeur A : une nouvelle cachait sa bande. La nouvelle reste
    entiere (aucun trou) ; la bande dessous a un onglet a son bord."""
    st, play, band, other = _two_bands()
    r = play.renderer
    play.toasts.append({"text": "Une nouvelle d'essai, assez longue pour couvrir un jeton.", "age": 0.0, "seq": -1, "hex": band.position,
                        "combat": False, "kind": "survie", "key": None, "texts": ["x"], "life": 60.0})
    pygame.mouse.set_pos((W // 2, 160))
    _frames(play, 40)
    rect = r.toast_hits[0][0]
    _pawn_at(play, other, (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2))
    _frames(play, 10)
    assert any(t[1] == "band" and t[2] == other.id for t in r.under_tabs), r.under_tabs
    assert not hasattr(r, "toast_windows") or not r.toast_windows


def test_a_band_chosen_just_above_its_card_never_stays_under_it():
    """Le testeur A, deux fois sur deux : un clic sur une bande posee juste
    au-dessus de la fiche ; la fiche venait, la camera ne bougeait pas, la
    bande choisie passait dessous. Choisie sous sa fiche, la camera la pose
    dans la place libre (comme Tab)."""
    st, play, band, other = _two_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.band_hits["box"]
    play.selected = None
    _frames(play, 3)
    _pawn_at(play, other, (box[0] + 200, box[1] - 6))
    _frames(play, 3)
    pawn = _pawn(play, other)
    play.now += 2.0
    _click(play, (int(pawn[0]), int(pawn[1])), frames=3)
    assert play.selected == other.id
    assert play.cam_goal is not None, "la camera la sort de sous sa fiche"
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 120)
    assert not card_covers(r.band_hits["box"], _pawn(play, other)), ("plus sous sa fiche", _pawn(play, other), r.band_hits["box"])


def test_the_chosen_band_walked_under_its_card_has_its_marker():
    """Plus de fenetre dans la fiche : la bande choisie qui y passe (la
    camera ne bouge jamais seule) a son repere (Tab), a cote de la fiche."""
    st, play, band, other = _two_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.band_hits["box"]
    _pawn_at(play, band, (box[0] + box[2] // 2, box[1] + box[3] // 2))
    _frames(play, 4)
    assert r.finder is not None and r.finder[1] == band.id, "son repère"
    assert not theme.overlap(r.finder[0], r.band_hits["box"]), "à côté de la fiche"


# --- 2 : ce qui s'ouvre sous une souris immobile attend qu'elle bouge ---------------------------


def _event(st, play, band):
    from src.kora import events
    inst = events._new_instance(st, events.EVENTS["loups"], st.viewer, band.id)
    assert events.fire(st, inst)
    play.open_event(inst.uid)
    _frames(play, 3)
    lay = play.renderer.event_hits["modal"]
    play.close_event()
    play.ui["answered"].discard(inst.uid)
    _frames(play, 3)
    return inst.uid, lay


def test_a_card_opened_by_e_under_a_still_mouse_waits_for_it_to_move():
    """Le testeur A : une carte ouverte par la touche E, la souris immobile
    au milieu de l'ecran : un choix allume, le clic sans bouger pris. Ouverte
    sous la souris, par E aussi, rien ne s'allume et le clic sans bouger ne
    fait rien ; la note, a la souris, dit de la bouger ; la souris bougee,
    le clic est pour elle."""
    st, play, band, other = _two_bands()
    uid, lay = _event(st, play, band)
    at = _middle(lay["close"])
    pygame.mouse.set_pos(at)
    _frames(play, 2)
    _key(play, pygame.K_e, "e")
    _frames(play, 3)
    assert play.ui["event_open"] == uid, "E l'ouvre"
    _ev(play, pygame.MOUSEBUTTONDOWN, at)
    _ev(play, pygame.MOUSEBUTTONUP, at)
    _frames(play, 3)
    assert play.ui["event_open"] == uid, "le clic sans bouger ne la touche pas"
    assert theme.mouse_note_shown(), "la note dit de bouger la souris"
    note = theme.mouse_note_rect()
    assert note is not None and theme._gap(note, *at) <= 40, ("la note est à la souris", note, at)
    near = (at[0] + 10, at[1])
    _ev(play, "move", near)
    _frames(play, 2)
    _ev(play, pygame.MOUSEBUTTONDOWN, near)
    _frames(play, 2)
    assert play.ui["event_open"] != uid, "la souris bougée, « Plus tard » la ferme"


def test_a_menu_opened_under_a_still_mouse_takes_no_click():
    """Le menu (Echap) ouvert sous la souris immobile, posee sur un de ses
    boutons : le clic sans bouger ne fait rien ; la souris bougee, si."""
    st, play, band, other = _two_bands()
    play.selected = None
    _frames(play, 2)
    _key(play, pygame.K_ESCAPE)
    _frames(play, 3)
    assert play.menu_open
    resume = next(iter(play.renderer.menu_hits["items"].values()))
    _key(play, pygame.K_ESCAPE)
    _frames(play, 3)
    assert not play.menu_open
    at = _middle(resume)
    pygame.mouse.set_pos(at)
    _frames(play, 2)
    _key(play, pygame.K_ESCAPE)
    _frames(play, 2)
    assert play.menu_open
    before = (play.menu_open, play.settings.open)
    _ev(play, pygame.MOUSEBUTTONDOWN, at)
    _ev(play, pygame.MOUSEBUTTONUP, at)
    _frames(play, 2)
    assert (play.menu_open, play.settings.open) == before, "le clic sans bouger ne fait rien"
    assert theme.mouse_note_shown()


def test_a_window_opening_under_a_still_mouse_lights_nothing(monkeypatch):
    """Une fenetre (Tribu, par sa touche) ouverte sous la souris immobile :
    tant qu'elle n'a pas bouge, ce qui est dessous ne s'allume pas
    (fenetres.pointer : loin) et un clic dedans ne fait rien.
    Fermee depuis plus de STILL_GONE secondes, elle s'ouvre de nouveau : le
    test donne cette seconde a l'horloge des fenetres (fenetres._now) ; ses
    images ne prennent pas de temps reel (2026-12-13 : sur la machine de
    GitHub, plus rapide, 30 images duraient moins de 0,25 s et la fenetre
    rouverte comptait pour la meme)."""
    st, play, band, other = _two_bands()
    r = play.renderer
    clock = [100.0]
    monkeypatch.setattr(fenetres, "_now", lambda: clock[0])
    play.side_panel = "tribu"
    _frames(play, 3)
    box = r.side_hits["box"]
    play.side_panel = None
    _frames(play, 30)
    clock[0] += 1.0
    at = (box[0] + box[2] // 2, box[1] + box[3] // 2)
    pygame.mouse.set_pos(at)
    _frames(play, 2)
    play.side_panel = "tribu"
    _frames(play, 3)
    assert fenetres.pointer() == fenetres.FAR, "rien ne s'allume sous la souris immobile"
    assert fenetres.still_click(at), "un clic dedans ne fait rien"
    pygame.mouse.set_pos((at[0] + 12, at[1]))
    _frames(play, 2)
    assert fenetres.pointer() != fenetres.FAR, "la souris bougée : elle vise"
    # Fermee, rouverte, et regardee une seconde sans bouger : on l'a vue, le
    # clic est pour elle (2026-12-24 : « Apprendre » refuse onze secondes apres).
    play.side_panel = None
    _frames(play, 3)
    clock[0] += 1.0
    pygame.mouse.set_pos(at)
    play.side_panel = "tribu"
    _frames(play, 3)
    assert fenetres.still_click(at), "rouverte à l'instant"
    clock[0] += fenetres.STILL_SEEN + 0.1
    _frames(play, 2)
    assert not fenetres.still_click(at) and fenetres.pointer() != fenetres.FAR, "vue depuis une seconde : le clic vise"


def test_the_game_opening_under_a_still_mouse_lights_no_alert_and_takes_no_click():
    """Joue (partie_an6 rouverte, 1536 x 864) : la souris laissee sur
    « Continuer » tombait sur une alerte de la colonne, allumee des la
    premiere image ; un second clic par reflexe l'aurait prise. Tout l'ecran
    s'ouvre sous elle : rien ne s'allume, aucun clic n'est pris avant
    qu'elle bouge."""
    st, play, band, other = _two_bands()
    r = play.renderer
    _frames(play, 2)
    rect = (render_objectifs.COL_X, 300, render_objectifs.COL_W, 30)
    at = (rect[0] + 120, rect[1] + 15)
    pygame.mouse.set_pos(at)
    play.still_start(at)
    _frames(play, 2)
    assert not render_objectifs._hover(rect, r), "rien ne s'allume sous la souris restée là"
    assert fenetres.still_click(at), "le clic sans bouger ne fait rien"
    pygame.mouse.set_pos((at[0] + 12, at[1]))
    _frames(play, 2)
    assert render_objectifs._hover(rect, r), "bougée : elle s'allume"
    assert not fenetres.still_click((at[0] + 12, at[1]))


# --- 3 : ce qui cache autre chose --------------------------------------------------------------


def test_f3_never_lies_on_the_open_tree():
    """Le testeur B : F3 posee sur l'arbre des savoirs cachait « CE QU'IL
    DEMANDE ». Une fenetre ouverte : F3 ne se pose pas dessus."""
    st, play, band, other = _two_bands()
    play.side_panel = "savoirs"
    play.show_engine = True
    pygame.mouse.set_pos((W // 2, H - 4))
    _frames(play, 4)
    r = play.renderer
    box = r.side_hits["box"]
    eng = r.engine_box
    # F3 se voit (le joueur l'a demandee ; jouee en 1920 x 1080 : elle ne se
    # posait nulle part, l'arbre ouvert).
    assert eng is not None, "F3 demandée, rien à l'écran"
    if theme.overlap(eng, box):
        # L'arbre couvre tout l'ecran : F3 dans le coin de sa toile (qui se
        # glisse), jamais sur le detail du savoir (« CE QU'IL DEMANDE »).
        view = r.side_hits["tech"]["view"]
        assert view[0] <= eng[0] and eng[0] + eng[2] <= view[0] + view[2] and eng[1] + eng[3] <= view[1] + view[3], ("F3 hors de la toile", eng, view)


def test_the_gauge_bubble_never_covers_the_card_title():
    """Le testeur B : la bulle de la jauge des vivres se posait sur le titre
    de la fiche (« Bande · 40 personnes »), la colonne au-dessus ne lui
    laissant pas la place. Elle ne couvre rien d'autre de la fiche que la
    jauge : a cote de la fiche, a la hauteur de la souris."""
    st, play, band, other = _two_bands()
    r = play.renderer
    # La colonne de gauche juste au-dessus de la fiche (le cas du testeur :
    # le chemin du premier village, la fiche du tutoriel au-dessus) : la
    # bulle ne tient pas entre les deux.
    real_column = render_objectifs.draw_column

    def column(rr, state, ui):
        real_column(rr, state, ui)
        card = (getattr(rr, "band_hits", None) or {}).get("box") or (12, 472, 570, 338)
        rr.goal_box = (render_objectifs.COL_X, 70, render_objectifs.COL_W, card[1] - 6 - 70)

    render_objectifs.draw_column = column
    try:
        _gauge_tip_check(play, r)
    finally:
        render_objectifs.draw_column = real_column


def _gauge_tip_check(play, r):
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.band_hits["box"]
    gauge = r.band_hits["gauges"][0]
    at = (gauge[0] + 30, gauge[1] + gauge[3] // 2)
    pygame.mouse.set_pos(at)
    _frames(play, 3)
    seen = [rect for rect, _lines in theme.tips_seen()]
    assert seen, "la bulle de la jauge"
    title = (box[0], box[1], box[2], gauge[1] - box[1] - 2)
    below = (box[0], gauge[1] + gauge[3] + 2, box[2], box[1] + box[3] - gauge[1] - gauge[3] - 2)
    for rect in seen:
        assert not theme.overlap(rect, title), ("pas sur le titre de la fiche", rect, title)
        assert not theme.overlap(rect, below), ("pas sur le reste de la fiche", rect, below)


def test_an_alert_bubble_leaves_the_rest_of_the_column_alone():
    """Le testeur A : la bulle d'une alerte, tiree pres de la souris,
    couvrait les alertes du dessous, la carte libre a droite. Elle ne couvre
    rien d'autre de la colonne."""
    st, play, band, other = _two_bands()
    r = play.renderer
    _frames(play, 2)
    x = render_objectifs.COL_X
    # Le cas du testeur A (an6, image 3) : le chemin du premier village en
    # haut, l'alerte survolee entre deux autres.
    goal = (x, 60, render_objectifs.COL_W, 220)
    above = (x, 288, render_objectifs.COL_W, 30)
    first = (x, 322, render_objectifs.COL_W, 30)
    second = (x, 356, render_objectifs.COL_W, 30)
    third = (x, 390, render_objectifs.COL_W, 30)
    r.alert_hits = [(above, None), (first, None), (second, None), (third, None)]
    r.goal_box = goal
    r.event_hits = {}
    theme.set_slabs([goal, above, first, second, third])
    pygame.mouse.set_pos((x + 190, 334))
    rows = [("Le clan de Nearsen : vide dans 32 sem., en plein hiver", theme.C.os, "petit_gras")] + [("Cause : la collecte manque de 389 jusqu'au printemps (trop de bouches)", theme.C.lin)] * 2
    r.__dict__["_alert_tip"] = [(rows, first)]
    render_objectifs.draw_alert_tip(r)
    theme.end_frame(r.screen)
    rect = theme.tips_seen()[-1][0]
    for other_alert in (goal, above, second, third):
        assert not theme.overlap(rect, other_alert), ("pas sur les autres alertes", rect, other_alert)
    assert theme._gap(rect, x + 190, 334) <= render_objectifs.COL_W, "à côté de la colonne, à la hauteur de la souris"


def test_the_place_bubble_keeps_off_the_column():
    """Le testeur A : la souris posee la ou une alerte venait de partir, la
    bulle du lieu s'ouvrait sur les alertes restantes. La colonne est de ce
    qu'une fiche de la carte ne couvre jamais s'il y a une place."""
    st, play, band, other = _two_bands()
    r = play.renderer
    _frames(play, 2)
    goal = r.goal_box
    assert goal is not None
    assert tuple(goal) in [tuple(h) for h in r.hard_rects()], "la colonne est à éviter"
    x, y = theme.place_near(280, 160, goal[0] + goal[2] // 2, goal[1] + goal[3] + 30, W, H, (), (), 60, r.hard_rects(), theme.MAP_CARD_BOTTOM)
    assert not theme.overlap((x, y, 280, 160), goal), ((x, y), goal)


def test_voir_from_the_journal_pins_beside_your_bands_and_escape_unpins_first():
    """Le testeur B : « Voir » d'une ligne du Journal epinglait le lieu sur
    deux de ses trois bandes ; le premier Echap fermait le Journal, la fiche
    du lieu restait. La fiche epinglee ne couvre pas vos bandes s'il y a la
    place ; le premier Echap l'ote, le second ferme le Journal."""
    st, play, band, other = _two_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    play.side_panel = "journal"
    _frames(play, 3)
    play.show_place_free(band.position)
    _frames(play, 3)
    assert play.pinned_hex is not None
    pin = r.pin_rect
    # Vos bandes sous la place de depart de la fiche du lieu : elle glisse.
    _pawn_at(play, other, (pin[0] + 60, pin[1] + 40))
    _frames(play, 3)
    pin = r.pin_rect
    assert not any(theme.overlap(pin, k) for k in r.keep_rects), ("pas sur vos bandes", pin)
    _key(play, pygame.K_ESCAPE)
    _frames(play, 2)
    assert play.pinned_hex is None and play.side_panel == "journal", "le premier Échap ôte la fiche du lieu"
    _key(play, pygame.K_ESCAPE)
    _frames(play, 2)
    assert play.side_panel is None


def test_the_path_goes_around_another_token():
    """Le testeur A : le chemin de la moitie qui part frolait le jeton de
    celle qui reste, a deux pixels. Aucun point d'os a moins de PATH_CLEAR
    pixels du bord d'un autre jeton."""
    import src.kora.render as render_mod
    st, play, band, other = _two_bands()
    r = play.renderer
    # L'autre bande sur le chemin de la bande choisie.
    other.position = band.position
    other.fu, other.fv = band.fu, band.fv
    _march(st, band, dcol=0, drow=6)
    dots = []
    real = render_mod.pygame.draw.circle

    def spy(surf, color, center, radius, *a, **k):
        if radius == 2 and tuple(color[:3]) == tuple(theme.C.os[:3]):
            dots.append(center)
        return real(surf, color, center, radius, *a, **k)

    render_mod.pygame.draw.circle = spy
    try:
        _frames(play, 3)
    finally:
        render_mod.pygame.draw.circle = real
    spots = r.pawn_spots
    ox, oy, orad = spots[other.id]
    assert dots, "le chemin est dessiné"
    for x, y in dots:
        assert ((x - ox) ** 2 + (y - oy) ** 2) ** 0.5 >= orad + render_mod.PATH_CLEAR - 2, ("trop près de l'autre jeton", (x, y), (ox, oy, orad))


# --- 4 : les lignes coupees --------------------------------------------------------------------


def test_the_pause_bubble_says_the_whole_advice():
    """Le testeur B : « [Clic] y aller : La bande d'Ilta · Scinder : une
    moitié au r… » ; le conseil lui-meme coupe. La bulle le dit en entier."""
    st, play, band, other = _two_bands()
    r = play.renderer
    st.clock.paused = True
    _frames(play, 2)
    r.pause_why = "faim"
    r.pause_who = "La bande d'Ilta"
    r.pause_hint = "Scinder : une moitié au repère, l'autre reste ici"
    lay = dict(r.hud_hits)
    r._draw_pause_tag(st.clock, lay, W - 400, -100, -100)
    tag = lay["pause_tag"]
    got = r._draw_pause_tag(st.clock, dict(r.hud_hits), W - 400, tag[0] + 10, tag[1] + 10)
    assert got is not None
    words = " ".join(str(row[0]) for row in got[0])
    assert "l'autre reste ici" in words and "…" not in words, words


@pytest.mark.parametrize("size", ((1536, 864), (1920, 1080)))
def test_a_condition_under_a_tree_card_name_never_ends_in_dots(size):
    """Le testeur B : « Pêche au harpon · 4 sem. en côte, vallée ou… » ; et
    sa partie en 1536 x 864 : « Salaison · 10 sem. près du sel, ou… » ; une
    partie neuve en 1920 x 1080 : « Cueillette · 8 sem. en forêt, vallée
    ou… ». La ligne sous le nom d'une carte de l'arbre, coupee alors que la
    carte avait la place dessous. A l'ouverture de l'arbre, aucune carte ne
    coupe sa ligne : elle passe a la ligne (le nom garde sa police)."""
    st, play = _play(size=size)
    play.ui["tech_cam"] = None
    play.side_panel = "savoirs"
    pygame.mouse.set_pos((size[0] // 2, size[1] - 4))
    cut = []
    real = theme.end_frame

    def end(surf, *a, **k):
        cut[:] = [c for c in theme.cuts() if c[1]]
        return real(surf, *a, **k)

    theme.end_frame = end
    try:
        _frames(play, 3)
    finally:
        theme.end_frame = real
    names = play.renderer.side_hits["tech"]["names"]
    assert names
    inside = [
        (tid, full) for (cx, cy, _cw, _ch), full, _t in cut
        for tid, (_fh, _parts, (x, y, w, h)) in names.items()
        if x <= cx < x + w and y <= cy < y + h
    ]
    assert not inside, inside


def test_alert_text_keeps_air_before_its_edge():
    """Le testeur B : « réserve à la limite » touchait l'icone de droite (il
    n'y en a plus, 2026-12-20). Le texte d'une alerte s'arrete six pixels
    avant le bord."""
    assert 36 + render_objectifs.ALERT_TEXT_W + 6 <= render_objectifs.COL_W


# --- 5 : les petites choses --------------------------------------------------------------------


def test_split_without_advice_keeps_the_chosen_band(monkeypatch):
    """Le testeur B : Scinder (S) sans conseil, la fiche passait sur la
    nouvelle moitie, pas sur la bande du chef choisie. Aucune moitie ne
    part : la fiche garde la bande choisie."""
    from src.kora import partie_carte
    st, play, band, other = _two_bands()
    band.population = 80
    # Aucun conseil pour elle (Scinder sur place, a la main).
    monkeypatch.setattr(partie_carte.situations, "plan_of", lambda state, b: [])
    _frames(play, 2)
    before = set(st.bands)
    _key(play, pygame.K_s, "s")
    _frames(play, 3)
    assert set(st.bands) - before, "la bande s'est scindée"
    assert play.selected == band.id, "la bande choisie le reste"


def test_after_split_the_button_help_waits_for_the_mouse():
    """Le testeur B : apres Scinder, la souris restee sur le bouton, son aide
    disait encore « menez-en une ailleurs ». Le geste fait, l'aide du bouton
    se tait jusqu'a ce que la souris bouge."""
    st, play, band, other = _two_bands()
    r = play.renderer
    band.population = 80
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    play.now += 2.0
    split = r.band_hits["buttons"]["split"]
    at = _middle(split)
    _ev(play, "move", at)
    _frames(play, 3)
    _ev(play, pygame.MOUSEBUTTONDOWN, at)
    _ev(play, pygame.MOUSEBUTTONUP, at)
    _frames(play, 3)
    _frames(play, 2)
    assert theme.tips_held(), "les aides attendent que la souris bouge"
    assert not theme.tips_seen(), theme.tips_seen()
    # La souris bouge sur le bouton : l'aide revient.
    _ev(play, "move", (at[0] + 8, at[1] + 6))
    _frames(play, 2)
    assert theme.tips_seen()


def test_tribu_details_the_chosen_chief_band():
    """Le testeur B : la ligne d'Ilta (le chef) surlignee, le detail dessous
    parlait du « Clan de Maeeta ». La bande du chef choisie, le detail parle
    d'elle."""
    st, play, band, other = _two_bands()
    from src.kora import chiefs
    chief = band if chiefs.is_chief_band(st, band) else other
    play.selected = chief.id
    play.ui["tribe_pick"] = chief.id
    play.side_panel = "tribu"
    drawn = []
    real = theme.font
    _frames(play, 2)
    import src.kora.render_panels as rp
    real_text = rp._text

    def spy(r, f, text, *a, **k):
        drawn.append(str(text))
        return real_text(r, f, text, *a, **k)

    rp._text = spy
    try:
        _frames(play, 2)
    finally:
        rp._text = real_text
    assert real is theme.font
    assert any("(chef)" in t and "cœur de la tribu" in t for t in drawn), [t for t in drawn if "Clan" in t or "chef" in t]
    assert not any(t.startswith("Clan ") and "attachement" in t for t in drawn), "pas le détail d'un autre clan"
