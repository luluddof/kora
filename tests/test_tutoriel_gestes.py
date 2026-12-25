"""Le tutoriel passe par LE GESTE QU'IL DEMANDE (2026-12-02, le testeur :
l'etape "Bienvenue" demande de glisser la planete, mais un glisser au clic
gauche ou droit ne la faisait pas passer, seule la molette y arrivait : elle
attendait 0,05 radian, et depuis la 0.34 le sol colle a la souris : de pres,
300 pixels de glisser n'en font que quelques centiemes).

Chaque etape qui attend un geste est jouee ici avec de VRAIS evenements
pygame dans la vraie boucle (Play._on_event, puis Play._frame), comme le
fait tests/test_controles.py : glisser (droit, gauche), les fleches, la
molette, + et -, un clic sur sa bande, un clic sur la carte, Espace, T,
l'onglet, S et le bouton Scinder, P, J, Z, R et le bouton Carte."""

import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import app, globe, partie, partie_carte, tutoriel
from src.kora.globe import view_params
from src.kora.layout import HUD_HEIGHT, band_screen_positions
from src.kora.render import Renderer
from src.kora.sim import new_game
from src.kora.types import Terrain
from src.kora.world import make_filled_world

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple

W, H = 1280, 720
# Un point de la carte libre de toute fiche (a droite du centre, en haut).
FREE = (W // 2 + 200, H // 2 - 120)


def _play(step: str):
    """Une partie guidee, arrivee a l'etape `step`."""
    pygame.init()
    renderer = Renderer(pygame.display.set_mode((W, H)))
    # Une partie neuve : la souris au coin (un essai en ouvre parfois deux ;
    # laissee sur le Suivant de la premiere, la fiche de la seconde s'ouvrait
    # dessous et ne prenait pas son clic : fenetres.hold_still).
    pygame.mouse.set_pos((0, 0))
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    st.clock.paused = True
    boot = app._start_view(st, partie_carte.first_player_band(st), W, H)
    play = partie.Play(renderer, None, boot, tuto=True)
    index = next(i for i, s in enumerate(tutoriel.STEPS) if s.key == step)
    tutoriel.guide_open(play, index)
    _frames(play, 2)
    return st, play


def _frames(play, n=1, dt=1 / 60):
    for _ in range(n):
        play.now += dt
        play._frame(dt)


def _send(play, *events):
    for e in events:
        play._on_event(e)
    _frames(play)


def _key(play, key, hold=1):
    _send(play, pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0))
    _frames(play, hold)
    _send(play, pygame.event.Event(pygame.KEYUP, key=key, mod=0, unicode="", scancode=0))


def _click(play, at, button=1):
    pygame.mouse.set_pos(at)
    _send(play, pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=(0, 0, 0)))
    _send(play, pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=at, button=button))
    _send(play, pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=button))


def _drag(play, a, b, button, steps=12):
    _send(play, pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=a, button=button))
    for i in range(1, steps + 1):
        at = (round(a[0] + (b[0] - a[0]) * i / steps), round(a[1] + (b[1] - a[1]) * i / steps))
        held = tuple(1 if k + 1 == button else 0 for k in range(3))
        _send(play, pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(0, 0), buttons=held))
    _send(play, pygame.event.Event(pygame.MOUSEBUTTONUP, pos=b, button=button))


def _passes(play, key: str) -> bool:
    """Le geste est reconnu ("C'est fait"), puis l'etape suivante vient.
    Une etape qui fait OUVRIR quelque chose (Step.look, 2026-12-08) : "C'est
    ouvert", elle attend (le joueur regarde) ; Suivant, cliquee, la fait
    passer."""
    before = play.ui["tuto"]["step"]
    assert tutoriel.STEPS[before].key == key
    _frames(play, 3)
    if tutoriel.STEPS[before].look:
        if tutoriel.doing(play.ui) != "vu":
            return False
        _frames(play, 6, dt=0.5)
        if play.ui["tuto"]["step"] != before:
            return False
        x, y, w, h = play.renderer.tuto_hits["next"]
        _click(play, (x + w // 2, y + h // 2))
        return play.ui["tuto"]["step"] == before + 1
    # Le geste fait : « C'est fait ! », et la fiche attend Suivant (2026-12-08,
    # cinquieme tour : elle passait seule deux secondes plus tard).
    if tutoriel.doing(play.ui) != "fait":
        return False
    _frames(play, 6, dt=0.5)
    if play.ui["tuto"]["step"] != before:
        return False
    x, y, w, h = play.renderer.tuto_hits["next"]
    _click(play, (x + w // 2, y + h // 2))
    return play.ui["tuto"]["step"] == before + 1


@pytest.mark.parametrize("button", [3, 1, 2])
def test_welcome_passes_by_dragging_the_planet(button):
    st, play = _play("bienvenue")
    yaw, pitch = play.globe_yaw, play.globe_pitch
    _drag(play, FREE, (FREE[0] - 150, FREE[1] + 30), button)
    play.spin = None
    # Le regime du defaut : le geste tourne la planete de moins de 0,05
    # radian (l'ancienne regle ne le voyait pas).
    assert abs(play.globe_yaw - yaw) + abs(play.globe_pitch - pitch) < 0.05
    assert _passes(play, "bienvenue"), "un glisser fait passer l'etape Bienvenue"


def test_welcome_passes_by_the_arrows():
    st, play = _play("bienvenue")
    _key(play, pygame.K_RIGHT, hold=30)
    assert _passes(play, "bienvenue")


def test_welcome_passes_by_the_wheel_and_by_plus():
    st, play = _play("bienvenue")
    pygame.mouse.set_pos(FREE)
    _send(play, pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=1, flipped=False, precise_x=0.0, precise_y=1.0))
    _frames(play, 20)
    assert _passes(play, "bienvenue")
    st, play = _play("bienvenue")
    _key(play, pygame.K_MINUS)
    _frames(play, 20)
    assert _passes(play, "bienvenue")


def test_welcome_does_not_pass_by_a_tremble():
    """Une main qui tremble (3 pixels) ne compte pas comme un geste."""
    st, play = _play("bienvenue")
    _drag(play, FREE, (FREE[0] + 3, FREE[1]), 3, steps=2)
    _frames(play, 5)
    assert tutoriel.doing(play.ui) != "fait"


def _band_spot(st, play):
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    band = st.bands[partie_carte.first_player_band(st)]
    _frames(play, 40)  # la camera a fini de glisser vers la bande
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    x, y = band_screen_positions(st, *play.cam(), cx, cy, f, d)[band.id][:2]
    return band, (round(x), round(y))


def test_pick_your_band_by_clicking_it():
    st, play = _play("bande")
    assert play.selected is None, "l'etape deselectionne la bande"
    band, spot = _band_spot(st, play)
    _click(play, spot)
    assert play.selected == band.id
    assert _passes(play, "bande")


def test_walk_by_a_left_click_on_the_map():
    st, play = _play("marcher")
    band, spot = _band_spot(st, play)
    play.selected = band.id
    _click(play, (spot[0] + 160, spot[1] - 60))
    assert _passes(play, "marcher")


def test_time_by_space_then_two_weeks():
    st, play = _play("temps")
    _key(play, pygame.K_SPACE)
    assert not st.clock.paused
    for _ in range(200):
        _frames(play, 1, dt=0.05)
        if tutoriel.doing(play.ui) == "fait":
            break
    assert _passes(play, "temps")
    assert tutoriel.STEPS[play.ui["tuto"]["step"]].key == "manger"


@pytest.mark.parametrize("how", ["key", "tab"])
def test_savoirs_by_t_or_the_tab(how):
    st, play = _play("savoirs")
    if how == "key":
        _key(play, pygame.K_t)
    else:
        x, y, w, h = play.renderer.side_hits["tabs"]["savoirs"]
        _click(play, (x + w // 2, y + h // 2))
    assert _passes(play, "savoirs")


@pytest.mark.parametrize("how", ["key", "button"])
def test_clans_by_s_or_the_split_button(how):
    st, play = _play("clans")
    band = st.bands[partie_carte.first_player_band(st)]
    play.selected = band.id
    _frames(play, 2)
    if how == "key":
        _key(play, pygame.K_s)
    else:
        x, y, w, h = play.renderer.band_hits["buttons"]["split"]
        _click(play, (x + w // 2, y + h // 2))
    assert _passes(play, "clans")


@pytest.mark.parametrize("step, key", [("peuples", pygame.K_p), ("journal", pygame.K_j)])
def test_tabs_by_their_key_and_their_tab(step, key):
    st, play = _play(step)
    _key(play, key)
    assert _passes(play, step)
    st, play = _play(step)
    x, y, w, h = play.renderer.side_hits["tabs"][step]
    _click(play, (x + w // 2, y + h // 2))
    assert _passes(play, step)


@pytest.mark.parametrize("key", [pygame.K_z, pygame.K_r])
def test_maps_by_their_keys(key):
    st, play = _play("cartes")
    _key(play, key)
    assert _passes(play, "cartes")


def test_maps_by_the_map_button():
    st, play = _play("cartes")
    x, y, w, h = play.renderer.mode_hits["button"]
    _click(play, (x + w // 2, y + h // 2))
    assert play.renderer.mode_menu_open
    _frames(play, 2)
    items = play.renderer.mode_hits["items"]
    other = next(k for k in items if k != play.renderer.map_mode)
    x, y, w, h = items[other]
    _click(play, (x + w // 2, y + h // 2))
    assert _passes(play, "cartes")


def test_every_gesture_step_is_tested_here():
    """Une etape nouvelle qui attend un geste doit avoir son test ici."""
    tested = {"bienvenue", "bande", "marcher", "temps", "savoirs", "clans", "peuples", "journal", "cartes"}
    assert {s.key for s in tutoriel.STEPS if s.done is not None} == tested
