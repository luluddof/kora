"""LE STYLE REALISTE (reel, reel_eau, reel_gl, 2026-12-22 ; sa demande : « un
style plus realiste pour simuler un vrai monde ») : chaque planete a son
relief cuit, le nuage de l'inconnu ne trahit rien, les rivieres vont a l'eau,
tous les modes de carte se dessinent, et KORA_STYLE=ancien garde la carte
d'avant. Sans carte graphique, les essais du dessin se sautent."""

import os
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import numpy as np
import pygame
import pytest

from src.kora import globe_gpu, partie, planets, reel, reel_eau, render_menu
from src.kora.clock import Clock
from src.kora.gamestate import GameState
from src.kora.globe import view_params
from src.kora.globe_draw import TERRAIN_CODE, Planet
from src.kora.layout import HUD_HEIGHT
from src.kora.mapgen import generate_world
from src.kora.types import Terrain, Tribe

W, H = 640, 400


@pytest.fixture(scope="module")
def gpu():
    try:
        import moderngl

        ctx = moderngl.create_standalone_context(require=330)
    except Exception as exc:
        pytest.skip(f"pas de carte graphique utilisable ({exc})")
    return globe_gpu.GpuGlobe(ctx)


@pytest.fixture(autouse=True)
def immobile():
    """Deux dessins se comparent : l'eau et les nuages ne bougent pas, sauf
    dans les essais qui le demandent."""
    was = reel.moves()
    reel.set_moves(False)
    yield
    reel.set_moves(was)
    reel.refuse(False)


def _planet(seed=5):
    pygame.init()
    planet = Planet(generate_world(seed=seed, width=192, height=96))
    planet.fog[:] = 2
    return planet


def _shot(gpu, planet, yaw=0.0, pitch=0.2, zoom=1.0):
    cx, cy, focal, dist = view_params(zoom, W, H, HUD_HEIGHT)
    layer = pygame.Surface((W, H), 0, 32)
    gpu.draw(layer, planet, yaw, pitch, 0.0, cx, cy, focal, dist, HUD_HEIGHT)
    return pygame.surfarray.array3d(layer).astype(np.int16)


def test_chaque_planete_a_son_relief():
    root = Path(planets.__file__).parents[2] / "data" / "planetes"
    for pid in [*planets.ids(), planets.LEGACY]:
        path = root / f"{pid}.relief"
        assert path.exists(), f"{pid} : python tools/cuire_relief.py {pid}"
        assert path.stat().st_size <= 2_000_000


def test_les_rivieres_vont_a_l_eau():
    planet = Planet(planets.load("velmire"))
    grid = np.frombuffer(planet.world.rivers, dtype=np.uint8).reshape(planet.height, planet.width)
    water = planet._shape_codes()[0] > 0.5
    drawn = reel_eau.to_the_sea(grid, water)
    # Les cases du jeu ne bougent pas ; presque tous les cours finissent a l'eau.
    assert (drawn[grid > 0] == grid[grid > 0]).all()
    rr, cc, nr, nc = reel_eau.downstream(drawn)
    last = drawn[nr, nc] == 0
    assert (last & ~water[nr, nc]).sum() <= 0.05 * last.sum()
    # Et l'eau ne tourne jamais en rond.
    assert reel_eau.to_mouth(drawn, rr, cc, nr, nc).max() < planet.width


def test_le_nuage_ne_trahit_rien(gpu, monkeypatch):
    """Changer un pays jamais vu ne change pas l'image."""
    monkeypatch.setenv("KORA_STYLE", "reel")
    shots = []
    for swap in (False, True):
        planet = _planet()
        planet.fog[:] = 0
        if swap:
            planet.terr = np.full_like(planet.terr, TERRAIN_CODE[Terrain.MONTAGNE])
        shots.append(_shot(gpu, planet))
    assert np.abs(shots[0] - shots[1]).max() <= 1


def test_les_modes_et_les_saisons(gpu, monkeypatch):
    monkeypatch.setenv("KORA_STYLE", "reel")
    planet = _planet()
    seen = []
    for trade, res_on, realm in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)):
        planet.trade_on, planet.res_on, planet.zones_on, planet.realm_on = bool(trade), bool(res_on), bool(realm), bool(realm)
        for zoom in (0.1, 1.0, 5.0):
            image = _shot(gpu, planet, zoom=zoom)
            assert image[:, HUD_HEIGHT:].std() > 3
            seen.append(image)
    assert not np.array_equal(seen[1], seen[4])


def test_le_style_se_choisit(gpu, monkeypatch):
    planet = _planet()
    monkeypatch.setenv("KORA_STYLE", "ancien")
    assert not reel.on()
    old = _shot(gpu, planet)
    monkeypatch.setenv("KORA_STYLE", "reel")
    assert reel.on()
    new = _shot(gpu, planet)
    monkeypatch.setenv("KORA_STYLE", "ancien")
    assert np.array_equal(old, _shot(gpu, planet))
    assert not np.array_equal(old, new)


def test_l_eau_et_les_nuages_bougent_a_peine(gpu, monkeypatch):
    """Au repos, l'image change un peu avec le temps, jamais d'un saut ; le
    reglage a non : elle ne change plus."""
    monkeypatch.setenv("KORA_STYLE", "reel")
    planet = _planet()
    planet.fog[:, : planet.width // 2] = 0
    first = _shot(gpu, planet, zoom=5.0)
    assert gpu.beat() == 0
    gpu.realistic.born -= 60.0
    assert np.array_equal(first, _shot(gpu, planet, zoom=5.0))
    reel.set_moves(True)
    assert gpu.beat() != 0
    a = _shot(gpu, planet, zoom=5.0)
    gpu.realistic.born -= 0.1
    soon = np.abs(_shot(gpu, planet, zoom=5.0) - a)
    gpu.realistic.born -= 30.0
    late = np.abs(_shot(gpu, planet, zoom=5.0) - a)
    assert soon.max() <= 6 and 0.0 < late.mean() < 4.0


def test_l_image_qu_on_n_attend_pas(gpu, monkeypatch):
    """draw(later=True) ne touche pas la surface ; take() y met la meme image
    que draw(), quand elle a eu le temps d'arriver."""
    monkeypatch.setenv("KORA_STYLE", "reel")
    planet = _planet()
    want = _shot(gpu, planet, yaw=0.4)
    cx, cy, focal, dist = view_params(1.0, W, H, HUD_HEIGHT)
    layer = pygame.Surface((W, H), 0, 32)
    gpu.draw(layer, planet, 0.4, 0.2, 0.0, cx, cy, focal, dist, HUD_HEIGHT, later=True)
    assert pygame.surfarray.array3d(layer).max() == 0 and not gpu.take(layer)
    gpu.mail_at -= 1.0
    assert gpu.take(layer) and not gpu.take(layer)
    assert np.array_equal(want, pygame.surfarray.array3d(layer).astype(np.int16))


def test_une_saison_glisse(gpu, monkeypatch):
    """Toute la planete passe de l'ete a l'hiver : la premiere image est celle
    d'avant, la derniere celle de l'hiver, et aucune marche entre les deux."""
    monkeypatch.setenv("KORA_STYLE", "reel")
    planet = _planet()

    def season(k):
        rows = [[k] * planet.width for _ in range(planet.height)]
        monkeypatch.setattr(planet, "shown_seasons", lambda: (rows, k + 10))
        monkeypatch.setattr(planet, "season_gen", lambda: k + 10)

    season(3)
    planet_winter = _shot(gpu, planet, pitch=0.8, zoom=2.0)
    season(1)
    gpu.realistic.year = None
    gpu.realistic.year_lines = None
    shots = [_shot(gpu, planet, pitch=0.8, zoom=2.0)]
    season(3)
    gpu.realistic.year_moved -= 60.0   # le temps va doucement : un long fondu
    for _ in range(400):
        shots.append(_shot(gpu, planet, pitch=0.8, zoom=2.0))
        gpu.realistic.year_at -= 0.05
        if gpu.realistic.year is gpu.realistic.year_goal:
            break
    whole = np.abs(planet_winter - shots[0]).mean()
    steps = [np.abs(b - a).mean() for a, b in zip(shots, shots[1:])]
    assert np.array_equal(shots[-1], planet_winter) and whole > 4.0
    assert steps[0] < 0.1 * whole and max(steps) < 0.2 * whole
    # Le temps qui file : le fondu tient en deux semaines du jeu.
    season(1)
    gpu.realistic.year_moved = time.perf_counter() - 0.1
    _shot(gpu, planet, pitch=0.8, zoom=2.0)
    assert 0.15 <= gpu.realistic.ease < 0.5


def test_une_carte_graphique_lente(gpu, monkeypatch):
    """La mesure du chargement : assez vite, rien ne change ; trop lente, la
    qualite reduite ; encore trop lente, la carte d'avant ; et la partie
    suivante reverifie."""
    monkeypatch.setenv("KORA_STYLE", "reel")
    monkeypatch.delenv("KORA_FINESSE", raising=False)
    planet = _planet()
    _shot(gpu, planet)
    R = gpu.realistic
    took = {False: 0.004, True: 0.002}
    monkeypatch.setattr(R, "_time", lambda *a: took[R.fast])
    R.measured.clear()
    gpu.prepare(planet, (W, H))
    assert not R.fast and reel.on()
    full = _shot(gpu, planet, zoom=3.0)
    R.measured.clear()
    took[False] = 0.030
    gpu.prepare(planet, (W, H))
    assert R.fast and reel.on()
    # La meme image, a peu pres.
    assert np.abs(_shot(gpu, planet, zoom=3.0) - full).mean() < 8.0
    took[True] = 0.050
    gpu.prepare(planet, (W, H))
    assert not reel.on()
    took[False] = 0.004
    gpu.prepare(planet, (W, H))
    assert reel.on() and not R.fast


def test_le_reglage_du_mouvement(monkeypatch):
    """Reglages : un clic arrete l'eau et les nuages, et le choix se garde."""
    from src.kora.music import Director

    monkeypatch.setenv("KORA_STYLE", "reel")
    kept = {}
    monkeypatch.setattr(partie, "load_prefs", lambda: dict(kept))
    monkeypatch.setattr(partie, "save_prefs", lambda prefs: (kept.clear(), kept.update(prefs)))
    reel.set_moves(True)
    settings = partie.Settings(Director({}))
    settings.open = True

    class Screen:
        settings_hits = render_menu.settings_layout(1024, 640)

    x, y, w, h = Screen.settings_hits["monde"]
    for want in (False, True):
        settings.handle(Screen, pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(x + w // 2, y + h // 2)))
        assert reel.moves() is want and kept[reel.MOVES_PREF] is want


def test_la_frontiere_de_deux_voisins(gpu, monkeypatch):
    """Deux territoires qui se touchent : chacun a sa couleur (la nappe,
    nappe.py ; le reste : test_nappe.py)."""
    monkeypatch.setenv("KORA_STYLE", "reel")
    planet = _planet()
    planet.terr = np.full_like(planet.terr, TERRAIN_CODE[Terrain.PLAINE])
    h, w = planet.height, planet.width
    planet.zones_on = True
    cells = {}
    for row in range(h // 2 - 8, h // 2 + 8):
        for col in range(w // 2 - 8, w // 2 + 8):
            cells[(col, row)] = {1: 0.8} if col < w // 2 else {2: 0.8}
    planet.world._influence, planet.world._influence_gen = cells, 1
    tribes = {1: Tribe(1, "a", 20, False, color=(220, 50, 50)), 2: Tribe(2, "b", 20, False, color=(60, 90, 220))}
    planet.nappe.sync(GameState(world=planet.world, clock=Clock(), tribes=tribes, bands={}), planet)
    image = _shot(gpu, planet, pitch=0.0, zoom=5.0)
    red = ((image[..., 0] - image[..., 2] > 90) & (image[..., 0] - image[..., 1] > 70)).sum()
    blue = ((image[..., 2] - image[..., 0] > 60) & (image[..., 2] - image[..., 1] > 40)).sum()
    assert red > 100 and blue > 100
