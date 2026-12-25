"""Les reperes et les onglets au bord montrent leur chose, quoi qu'il change
autour (2026-12-13, la non-regression de la 0.36.0 contre la 0.35.0).

Le testeur aveugle, partie_an6 : Scinder, la carte glissee pour mettre les
quatre bandes et le but sous la fiche ; le repere « Tab votre clan » de la
bande choisie, sous la fiche, etait juste (en bas, sa pointe vers le haut).
Apres un clic sur « Arrêter », il a SAUTE au coin en haut a gauche de l'ecran,
sa pointe vers le haut-gauche, a 450 pixels de la bande : on la croyait hors
de l'ecran. La cause : sous une dalle, le repere n'essayait que quatre places
(une par bord, en face de la bande ; celles de cote toujours sur la fiche, le
repere plus large que l'ecart) ; l'arret a pose le repere du conseil et son
« 2 sem. » sur la place du bas, l'onglet de l'autre moitie tenait celle du
haut : aucune place, et le repere prenait celle d'une bande HORS DE L'ECRAN
(au bord, dans la direction vue du milieu de la planete), pour une bande
qui etait a l'ecran, sous la fiche.

Chaque test se juge sur l'ecran dessine par la vraie boucle, et echoue sur le
code d'avant (24327c9)."""

import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import bands as bands_
from src.kora import glisse, points, theme
from src.kora.globe import colrow_of_lonlat, lonlat_under, view_params
from src.kora.layout import HUD_HEIGHT
from src.kora.theme import C
from test_corrections_testeur import W, H, _frames
from test_donnees_et_etiquettes import _pawn, _pawn_at, _two_bands

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


def _put(play, band, spot):
    """La bande posee a l'ecran en `spot`, la camera immobile (son point fin
    sous ce pixel, sa case celle de ce point)."""
    st = play.state
    cx, cy, focal, dist = view_params(play.zoom, W, H, HUD_HEIGHT)
    lon, lat = lonlat_under((spot[0] - cx) / focal, (cy - spot[1]) / focal, *play.cam(), dist)
    col, row = colrow_of_lonlat(lon, lat, st.world)
    band.fu, band.fv = points.from_colrow(col, row)
    band.position = points.cell_of(st.world, band.fu, band.fv)
    band.path = []
    # Posee, pas marchee : sans glissement (le temps en pause le figerait a
    # son depart).
    track, glides = glisse._books(st)[:2]
    track.pop(band.id, None)
    glides.pop(band.id, None)


def _three_bands():
    """Votre bande (choisie) et deux clans qui s'en sont detaches."""
    st, play, band, other = _two_bands()
    band.population = max(band.population, 60)
    third = st.bands[bands_.split_band(st, band.id)]
    play.selected = band.id
    _frames(play, 2)
    return st, play, band, other, third


def _drawn_marker(r):
    """Le repere tel qu'il est DESSINE : (x, y) de son jeton, (ux, uy) la
    direction de sa pointe, lue sur les pixels de l'ecran (la pointe est de la
    couleur C.os, entre 13 et 21 pixels du milieu du jeton ; l'etiquette « Tab
    votre bande » est dessus quand la pointe descend, dessous sinon)."""
    rect = r.finder[0]
    above = rect[3] > 50
    mx, my = rect[0] + rect[2] / 2, rect[1] + (40 if above else 16)
    sx = sy = 0.0
    for a in range(0, 360, 3):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        for rad in (16, 17, 18):
            x, y = int(round(mx + rad * ca)), int(round(my + rad * sa))
            if not above and y - my > 9:
                continue
            if 0 <= x < W and 0 <= y < H and tuple(r.screen.get_at((x, y))[:3]) == tuple(C.os[:3]):
                sx, sy = sx + ca, sy + sa
    n = math.hypot(sx, sy)
    assert n > 0, "une pointe dessinée"
    return (mx, my), (sx / n, sy / n)


def _shows(r, pawn, box):
    """Le repere de la bande cachee sous sa fiche : hors d'elle, CONTRE elle
    (a moins de 70 pixels de son bord), sa pointe dessinee SUR la bande.
    Rend la distance de son jeton a la bande."""
    rect = r.finder[0]
    assert not theme.overlap(rect, box), ("à côté de la fiche", rect, box)
    gap_x = max(box[0] - (rect[0] + rect[2]), rect[0] - (box[0] + box[2]), 0)
    gap_y = max(box[1] - (rect[1] + rect[3]), rect[1] - (box[1] + box[3]), 0)
    assert max(gap_x, gap_y) < 70, ("contre la fiche, pas au bord de l'écran", rect, box)
    (mx, my), (ux, uy) = _drawn_marker(r)
    vx, vy = pawn[0] - mx, pawn[1] - my
    d = math.hypot(vx, vy) or 1.0
    assert (ux * vx + uy * vy) / d > 0.9, ("la pointe montre la bande", rect, (round(ux, 2), round(uy, 2)), (round(vx / d, 2), round(vy / d, 2)))
    return d


@pytest.mark.parametrize("at", [(300, 60), (300, -50), (150, 70), (370, 60)])
def test_the_chosen_band_under_its_card_keeps_a_marker_beside_it_when_its_places_are_taken(at):
    """La bande choisie sous sa fiche ; vos deux autres bandes, a l'ecran,
    juste au-dessus et juste au-dessous de la fiche, en face d'elle (les
    places du haut et du bas sont prises, comme l'onglet de l'autre moitie et
    le repere du conseil chez le testeur). Son repere reste A COTE DE LA
    FICHE, pres d'elle, et sa pointe la montre ; jamais au bord de l'ecran
    dans une autre direction."""
    st, play, band, other, third = _three_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.band_hits["box"]
    y = box[1] + at[1] if at[1] > 0 else box[1] + box[3] + at[1]
    _pawn_at(play, band, (box[0] + at[0], y))
    pawn = _pawn(play, band)
    _put(play, other, (pawn[0], box[1] - 22))
    _put(play, third, (pawn[0], box[1] + box[3] + 20))
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 30)
    box = r.band_hits["box"]
    pawn = _pawn(play, band)
    assert theme.overlap(box, (pawn[0] - 1, pawn[1] - 1, 2, 2)), ("la bande est sous sa fiche", pawn, box)
    assert r.finder is not None and r.finder[1] == band.id, "son repère"
    d = _shows(r, pawn, box)
    # Pres d'elle : jamais plus loin que la traversee de la fiche.
    assert d < box[3] + 60, ("près de sa bande", d, r.finder[0], pawn)
    # Et ses voisines n'ont pas bouge (elles sont a l'ecran, sans onglet).
    assert not any(t[1] == "band" and t[2] in (other.id, third.id) for t in r.under_tabs)


def _key(play, key, uni):
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=uni, scancode=0))
    play._on_event(pygame.event.Event(pygame.KEYUP, key=key, mod=0, unicode=uni, scancode=0))


def test_the_marker_shows_its_band_after_each_change_of_state():
    """La meme famille, apres chaque changement d'etat que le testeur peut
    faire la bande sous sa fiche (la camera ne bougeant jamais seule) : une
    marche donnee, « Arrêter » (Q), Scinder (S), Réunir (F). A chaque fois, si
    la bande choisie est sous sa fiche, son repere est contre la fiche et sa
    pointe dessinee la montre ; chaque onglet d'une de vos bandes sous la
    fiche est a son bord, en face d'elle (a moins de UNDER_TAB_REACH)."""
    from src.kora.layout import UNDER_TAB_REACH
    from src.kora.world import axial_to_offset, offset_to_axial
    st, play, band, other, third = _three_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.band_hits["box"]
    _pawn_at(play, band, (box[0] + 340, box[1] + 50))
    pawn = _pawn(play, band)
    _put(play, other, (pawn[0] - 4, pawn[1] + 40))
    _put(play, third, (W - 300, 200))
    col, row = axial_to_offset(band.position)
    steps = [("marche", lambda: bands_.set_goto(st, band.id, offset_to_axial(col - 1, row + 8))),
             ("Arrêter", lambda: _key(play, pygame.K_q, "q")),
             ("Scinder", lambda: _key(play, pygame.K_s, "s")),
             ("Réunir", lambda: _key(play, pygame.K_f, "f"))]
    shown = []
    for name, act in steps:
        play.now += 2.0
        act()
        pygame.mouse.set_pos((W // 2 + 300, 160))
        _frames(play, 30)
        box = r.band_hits.get("box")
        chosen = st.bands.get(play.selected)
        if not box or chosen is None:
            continue
        spots = r.pawn_spots
        if chosen.id in spots and theme.overlap(box, (spots[chosen.id][0] - 1, spots[chosen.id][1] - 1, 2, 2)):
            assert r.finder is not None and r.finder[1] == chosen.id, name
            _shows(r, spots[chosen.id], box)
            shown.append(name)
        for rect, kind, what in r.under_tabs:
            if kind != "band":
                continue
            x, y = spots[what][:2]
            assert not theme.overlap(rect, box), (name, rect)
            assert rect[0] - UNDER_TAB_REACH <= x <= rect[0] + rect[2] + UNDER_TAB_REACH, (name, rect, x)
    assert shown, "la bande choisie est passée sous sa fiche au moins une fois"


def _chosen_under_its_card():
    """La bande choisie sous sa fiche, son repere « Tab votre clan » dessine,
    ses deux voisines a l'ecran."""
    st, play, band, other, third = _three_bands()
    r = play.renderer
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 3)
    box = r.band_hits["box"]
    _pawn_at(play, band, (box[0] + 300, box[1] + 70))
    _put(play, other, (W // 2 + 200, 200))
    _put(play, third, (W // 2 + 260, 260))
    pygame.mouse.set_pos((W // 2 + 300, 160))
    _frames(play, 30)
    assert r.finder is not None and r.finder[1] == band.id, "le repère de la bande cachée sous sa fiche"
    return st, play, band


def test_next_on_the_card_chooses_the_next_band_even_when_the_chosen_one_is_under_its_card():
    """« Suivante » quand la bande choisie est sous sa fiche (2026-12-13, le
    testeur de la 0.36.0, deux fois sur deux) : un clic sur le bouton faisait
    glisser la camera vers ELLE (son repere dit « Tab ») et la fiche restait
    la sienne ; il fallait un second clic. En 0.35.0 un clic suffisait. Le
    bouton dit « la bande suivante » : un clic la choisit."""
    from test_corrections_testeur import _click

    st, play, band = _chosen_under_its_card()
    x, y, w, h = play.renderer.band_hits["buttons"]["next"]
    _click(play, (x + w // 2, y + h // 2))
    assert play.selected is not None and play.selected != band.id, "un clic sur Suivante choisit la bande suivante"


def test_tab_keeps_the_promise_of_the_marker():
    """Le repere dit « Clic ou Tab : y aller » : Tab va a la bande cachee
    sous sa fiche (elle reste choisie et la camera la sort de dessous)."""
    st, play, band = _chosen_under_its_card()
    _key(play, pygame.K_TAB, "\t")
    _frames(play, 60)
    assert play.selected == band.id, "Tab va à la bande du repère"
    assert play.renderer.finder is None or play.renderer.finder[1] != band.id, "elle n'est plus cachée sous sa fiche"
