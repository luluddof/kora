"""LE GALOP DE LA CARTE (2026-12-02) : la carte ne se repeint que pour ce
qui change SOUS LES YEUX du joueur. Une saison qui avance ailleurs sur la
planete ne repeint pas le fond ; le brouillard qui bouge ne recuit pas les
zones d'influence ; et ce qu'on refait par morceaux (une partie d'une tuile
de zones, quelques rangees du brouillard adouci) est exactement ce qu'on
aurait refait en entier (l'image ne change pas d'un pixel).

L'IMAGE QUI S'AFFINE (2026-12-02) : tant que la main tient ou fait bouger la
camera, l'image reste rapide (jamais de repeinture nette au milieu d'un
geste) ; au repos, l'image nette se fait par morceaux, chacun petit, et finit
identique a l'image faite d'un coup."""

import os
import time
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import numpy as np
import pygame

from src.kora import memory, sim
from src.kora.app import _start_view
from src.kora.globe_draw import QUICK_ZONE_TOL, TILE_GRAINS, TILE_SUB, Planet, finish
from src.kora.partie_carte import PAN_KEYS, MapInput, first_player_band
from src.kora.render import Renderer
from src.kora.types import Terrain
from src.kora.vision import vision_of
from src.kora.world import axial_to_offset, make_filled_world

W, H = 800, 500


def _near_view():
    """Une petite partie et la vue de pres du joueur (comme il joue)."""
    st = sim.new_game(make_filled_world(120, 72, Terrain.VALLEE, wrap_x=True), setup={"seed": 3})
    pygame.init()
    r = Renderer(pygame.display.set_mode((W, H)))
    _s, _sel, _cx, _cy, zoom, yaw, pitch = _start_view(st, first_player_band(st), W, H)
    return st, r, (yaw, pitch, zoom)


def _settle(r, st, view, limit=3000):
    """Des images, la camera au repos, jusqu'a l'image nette finie (elle se
    fait par morceaux, quelques-uns par image)."""
    for _ in range(limit):
        r._draw_sphere(st, *view)
        if r._shown == "fine" and r._job is None and r._fade is None:
            return
    raise AssertionError("l'image nette ne finit pas")


def _count(monkeypatch, cls, name):
    calls = []
    real = getattr(cls, name)

    def spy(self, *a, **k):
        calls.append(name)
        return real(self, *a, **k)

    monkeypatch.setattr(cls, name, spy)
    return calls


def _turn_season(world, row):
    code = (world._hex_season[row][0] + 1) % 4
    world._hex_season[row] = [code] * world.width
    world._season_gen += 1


def test_a_season_out_of_view_does_not_repaint_the_ground(monkeypatch):
    st, r, view = _near_view()
    r.map_mode = "relief"
    _settle(r, st, view)
    planet = r._planet_for(st.world)
    r0, r1 = planet._base_rows
    assert r1 - r0 < st.world.height // 2, "la vue de près ne montre qu'une bande de rangees"
    painted = _count(monkeypatch, Renderer, "_paint_base")
    before = pygame.image.tobytes(r.screen, "RGB")
    # La saison avance tout au sud, loin de la vue : rien ne se repeint.
    far = st.world.height - 1 if r1 < st.world.height - 3 else 0
    _turn_season(st.world, far)
    r._draw_sphere(st, *view)
    assert painted == [], "une saison hors de la vue a repeint le fond"
    assert pygame.image.tobytes(r.screen, "RGB") == before
    # La saison qui entre dans la vue, elle, le repeint (une fois).
    _turn_season(st.world, (r0 + r1) // 2)
    _settle(r, st, view)
    assert painted == ["_paint_base"]
    _settle(r, st, view)
    assert painted == ["_paint_base"]


def _with_zones(st):
    """Une zone d'influence voisine en plein dans la vue (celle du mois),
    retenue par la memoire du joueur."""
    world = st.world
    band = st.bands[first_player_band(st)]
    col0, row0 = axial_to_offset(band.position)
    other = next(t for t in sorted(st.tribes) if t != st.viewer)
    world._influence = {}
    for row in range(row0 - 9, row0 + 10):
        for col in range(col0 - 2, col0 + 14):
            d = ((col - col0 - 6) ** 2 + (row - row0) ** 2) ** 0.5
            if d < 9:
                world._influence[(col % world.width, row)] = {other: round(0.9 - d * 0.08, 3)}
    world._influence_gen = getattr(world, "_influence_gen", 0) + 1
    memory.update(st)


def test_the_fog_alone_does_not_rebake_the_zones(monkeypatch):
    st, r, view = _near_view()
    r.map_mode = "zones"
    _with_zones(st)
    _settle(r, st, view)
    planet = r._planet_for(st.world)
    assert (planet.zone_owner >= 0).sum() > 100, "des zones dans la vue"
    gen, zones, fog_key = planet.zone_gen, r._zone_over, r._fog_key
    baked = _count(monkeypatch, Planet, "_bake_zones")
    # Le peuple marche : ce qu'il voit change (un autre ensemble, quelques
    # cases en moins) ; ces cases gardent les zones dont il se souvient.
    vis = vision_of(st, st.viewer)
    seen = sorted(vis.visible, key=lambda h: (h.q, h.r))
    vis.visible = set(seen[len(seen) // 3:])
    _settle(r, st, view)
    assert r._fog_key != fog_key, "le brouillard s'est bien refait"
    assert planet.zone_gen == gen and r._zone_over is zones, "le brouillard seul a refait les zones"
    assert baked == []
    # L'influence du mois, elle, refait les zones (le compteur marche).
    _with_zones(st)
    for cell in st.world._influence.values():
        for t in cell:
            cell[t] = round(cell[t] * 0.9, 3)
    st.world._influence_gen += 1
    memory.update(st)
    _settle(r, st, view)
    assert planet.zone_gen > gen and baked


def test_a_corner_rebaked_in_pieces_is_the_whole_tile():
    world = make_filled_world(80, 48, Terrain.PLAINE, wrap_x=True)
    rng = np.random.default_rng(5)
    planet = Planet(world)

    def zones(seed):
        g = np.random.default_rng(seed)
        owner = np.full((48, 80), -1, dtype=np.int16)
        owner[10:30, 5:40] = g.integers(0, 3, size=(20, 35))
        owner[14:26, 12:30] = 1
        planet.zone_owner = planet.zone_group = owner
        inner = np.where(owner >= 0, g.uniform(0.08, 0.2, size=owner.shape), 0).astype(np.float32)
        planet.zone_inner = inner
        planet.zone_edge = 0.36
        planet.zone_gen += 1

    zones(1)
    level, tx, ty = 4, 0, 0
    planet._zone_tile(level, tx, ty)
    zones(2)
    # La vue ne lit qu'une partie de la tuile : seules ces sous-cases se refont.
    ly = rng.integers(0, TILE_SUB, size=4000)
    lx = rng.integers(0, TILE_SUB, size=4000)
    own, alpha = planet._zone_tile(level, tx, ty, ly, lx)
    part_own, part_alpha = own[ly, lx].copy(), alpha[ly, lx].copy()
    whole = Planet(world)
    whole.zone_owner, whole.zone_group = planet.zone_owner, planet.zone_group
    whole.zone_inner, whole.zone_edge, whole.zone_gen = planet.zone_inner, planet.zone_edge, 1
    w_own, w_alpha = whole._zone_tile(level, tx, ty)
    assert np.array_equal(part_own, w_own[ly, lx])
    assert np.array_equal(part_alpha, w_alpha[ly, lx])
    # Le reste de la tuile se refait a la demande, pareil.
    own, alpha = planet._zone_tile(level, tx, ty, np.arange(TILE_SUB).repeat(TILE_SUB), np.tile(np.arange(TILE_SUB), TILE_SUB))
    assert np.array_equal(own, w_own) and np.array_equal(alpha, w_alpha)


def test_the_quick_image_keeps_zones_that_barely_moved():
    """Pendant un glisser, l'influence qui grandit un peu chaque semaine ne
    recuit pas les zones de l'image rapide ; un peuple qui change, ou un ecart
    accumule au-dela de QUICK_ZONE_TOL, les recuit ; l'image nette (sans
    tolerance) est toujours exacte."""
    world = make_filled_world(80, 48, Terrain.PLAINE, wrap_x=True)
    planet = Planet(world)
    owner = np.full((48, 80), -1, dtype=np.int16)
    owner[10:30, 5:40] = 1
    owner[14:26, 20:40] = 2
    base = np.where(owner >= 0, 0.12, 0).astype(np.float32)

    def zones(o, plus):
        planet.zone_owner = planet.zone_group = o
        planet.zone_inner = np.where(o >= 0, base + plus, 0).astype(np.float32)
        planet.zone_gen += 1

    level = 4
    ly, lx = np.arange(TILE_SUB).repeat(TILE_SUB), np.tile(np.arange(TILE_SUB), TILE_SUB)
    zones(owner, 0.0)
    planet._zone_tile(level, 0, 0)
    baked = []
    real = planet._bake_zones
    planet._bake_zones = lambda *a: baked.append(1) or real(*a)
    # Un peu plus d'influence : l'image rapide garde la tuile.
    zones(owner, 0.01)
    planet._zone_tile(level, 0, 0, ly, lx, QUICK_ZONE_TOL)
    assert baked == []
    # L'ecart se compte depuis la cuisson : au-dela de la tolerance, on recuit.
    zones(owner, 0.03)
    planet._zone_tile(level, 0, 0, ly, lx, QUICK_ZONE_TOL)
    assert baked
    # Un peuple qui change, meme d'une case, recuit la tuile.
    baked.clear()
    moved = owner.copy()
    moved[20, 25] = 1
    zones(moved, 0.03)
    planet._zone_tile(level, 0, 0, ly, lx, QUICK_ZONE_TOL)
    assert baked
    # A peine plus : l'image rapide garde ; l'image nette recuit, exacte.
    baked.clear()
    zones(moved, 0.035)
    planet._zone_tile(level, 0, 0, ly, lx, QUICK_ZONE_TOL)
    assert baked == []
    own, alpha = planet._zone_tile(level, 0, 0, ly, lx)
    assert baked
    whole = Planet(world)
    whole.zone_owner, whole.zone_group = planet.zone_owner, planet.zone_group
    whole.zone_inner, whole.zone_edge, whole.zone_gen = planet.zone_inner, planet.zone_edge, 1
    w_own, w_alpha = whole._zone_tile(level, 0, 0)
    assert np.array_equal(own, w_own) and np.array_equal(alpha, w_alpha)


def test_the_sharp_image_never_trusts_a_tile_the_quick_image_mixed():
    """Une tuile a moitie refaite que l'image rapide complete aux zones du
    moment (MELEE) ne repart pas a zero a chaque semaine ; et l'image nette ne
    s'y fie jamais, meme quand les zones reviennent a celles de sa cuisson."""
    world = make_filled_world(80, 48, Terrain.PLAINE, wrap_x=True)
    planet = Planet(world)
    owner = np.full((48, 80), -1, dtype=np.int16)
    owner[10:30, 5:40] = 1
    owner[14:26, 20:40] = 2

    def zones(o, inner):
        planet.zone_owner = planet.zone_group = o
        planet.zone_inner = np.where(o >= 0, inner, 0).astype(np.float32)
        planet.zone_gen += 1

    level = 4
    every_y, every_x = np.arange(TILE_SUB).repeat(TILE_SUB), np.tile(np.arange(TILE_SUB), TILE_SUB)
    zones(owner, 0.12)
    planet._zone_tile(level, 0, 0)
    # Un peuple change : la vue ne refait que la moitie haute de la tuile.
    moved = owner.copy()
    moved[20, 25] = 1
    zones(moved, 0.12)
    top = every_y < TILE_SUB // 2
    planet._zone_tile(level, 0, 0, every_y[top], every_x[top])
    # Un peu plus d'influence ; l'image rapide lit la moitie basse.
    zones(moved, 0.13)
    planet._zone_tile(level, 0, 0, every_y[~top], every_x[~top], QUICK_ZONE_TOL)
    assert planet._zone_tiles[(level, 0, 0)][3] is None, "la tuile est mêlée"
    # La semaine d'apres, encore un peu : rien ne repart a zero.
    zones(moved, 0.135)
    baked = []
    real = planet._bake_zones
    planet._bake_zones = lambda *a: baked.append(1) or real(*a)
    planet._zone_tile(level, 0, 0, every_y, every_x, QUICK_ZONE_TOL)
    assert baked == []
    # Les zones reviennent a celles de la cuisson du haut : l'image nette
    # recuit tout, exacte.
    planet._bake_zones = real
    zones(moved, 0.12)
    own, alpha = planet._zone_tile(level, 0, 0, every_y, every_x)
    whole = Planet(world)
    whole.zone_owner, whole.zone_group = planet.zone_owner, planet.zone_group
    whole.zone_inner, whole.zone_edge, whole.zone_gen = planet.zone_inner, planet.zone_edge, 1
    w_own, w_alpha = whole._zone_tile(level, 0, 0)
    assert np.array_equal(own, w_own) and np.array_equal(alpha, w_alpha)


def test_the_soft_fog_redone_by_rows_is_the_whole_blur():
    world = make_filled_world(90, 60, Terrain.PLAINE, wrap_x=True)
    planet = Planet(world)
    rng = np.random.default_rng(7)
    planet.fog = rng.integers(0, 3, size=(60, 90)).astype(np.uint8)
    planet.fog_gen += 1
    planet._soft_fog()
    for rows in ((0, 1), (30, 34), (58, 59), (10, 11)):
        planet.fog = planet.fog.copy()
        planet.fog[rows[0]:rows[1] + 1, 3:40] = rng.integers(0, 3, size=(rows[1] - rows[0] + 1, 37))
        planet.fog[45, 80:] = 2
        planet.fog_gen += 1
        soft = planet._soft_fog()
        assert planet._soft_dirty, "seules quelques rangees se refont"
        assert np.array_equal(soft, planet._soften(planet.fog.astype(np.float32)))


def test_the_camera_is_busy_while_the_hand_holds_or_it_glides():
    calm = dict(dragging=False, spin=None, cam_goal=None, zoom_goal=None, zoom=1.0, held=set())
    assert not MapInput.camera_busy(SimpleNamespace(**calm))
    for key, value in (
        ("dragging", True),
        ("spin", (0.02, 0.0)),
        ("cam_goal", (0.1, 0.2)),
        ("zoom_goal", 1.4),
    ):
        assert MapInput.camera_busy(SimpleNamespace(**{**calm, key: value})), key
    # Le zoom doux est arrive : plus rien ne bouge.
    assert not MapInput.camera_busy(SimpleNamespace(**{**calm, "zoom_goal": 1.0}))
    # Les fleches tenues bougent la vue (pas sous une fenetre).
    arrow = next(iter(PAN_KEYS))
    assert MapInput.camera_busy(SimpleNamespace(**{**calm, "held": {arrow}}, _keys_pan=lambda: True))
    assert not MapInput.camera_busy(SimpleNamespace(**{**calm, "held": {arrow}}, _keys_pan=lambda: False))


def test_no_sharp_repaint_while_the_hand_holds_the_camera(monkeypatch):
    st, r, (yaw, pitch, zoom) = _near_view()
    _settle(r, st, (yaw, pitch, zoom))
    # (L'image nette d'une vue recente se prepare en arriere-plan pendant le
    # geste, hors de l'ecran : Renderer._ref_steps ; l'affinage, lui, attend.)
    fine = _count(monkeypatch, Renderer, "_refine")
    bands = _count(monkeypatch, Renderer, "_show_band")
    r.camera_busy = True
    # La main glisse, hesite (la vue ne bouge pas une image sur quatre, le
    # bouton tenu), repart : toujours l'image qui suit la main.
    for i in range(16):
        if i % 4 != 3:
            yaw += 0.01
        r._draw_sphere(st, yaw, pitch, zoom)
        assert r._shown == "quick" and r._job is None
    assert fine == [] and bands == [], "une repeinture nette au milieu du geste"
    # La main lache : l'image nette revient, par morceaux (plusieurs images).
    r.camera_busy = False
    r._draw_sphere(st, yaw, pitch, zoom)
    assert r._job is not None and r._shown == "quick", "l'affinage a tout fait d'un coup"
    _settle(r, st, (yaw, pitch, zoom))
    assert fine and r._shown == "fine"


class _TickingClock:
    """Une horloge qui avance d'une milliseconde a chaque lecture : le
    dessin par morceaux (ses budgets, la duree des images) fait la meme
    chose sur une machine chargee ou calme (2026-12-09 : sous la charge de
    plusieurs agents, l'image par morceaux sautait des etapes et le test
    echouait deja sur le code de depart). Un test d'egalite ne depend pas
    de la vitesse de la machine."""

    def __init__(self):
        self.now = 1000.0

    def perf_counter(self):
        self.now += 0.001
        return self.now

    def __getattr__(self, name):
        return getattr(time, name)


def _sharp_image(st, view, budget, map_mode="zones"):
    """L'image nette d'une vue apres un glisser : d'un coup (budget None)
    ou par morceaux ; l'ecran et le nombre d'images qu'il a fallu. Le
    temps du dessin est celui de _TickingClock."""
    from src.kora import globe_draw, render

    clock = _TickingClock()
    real = render.time, globe_draw.time
    render.time = globe_draw.time = clock
    try:
        return _sharp_image_timed(st, view, budget, map_mode)
    finally:
        render.time, globe_draw.time = real


def _sharp_image_timed(st, view, budget, map_mode):
    pygame.init()
    r = Renderer(pygame.display.set_mode((W, H)))
    r.map_mode = map_mode
    yaw, pitch, zoom = view
    r.camera_busy = True
    for k in range(3):
        r._draw_sphere(st, yaw - 0.03 * (3 - k), pitch, zoom)
    r.camera_busy = False
    r.refine_budget = budget
    frames = 0
    while True:
        r._draw_sphere(st, *view)
        frames += 1
        if r._shown == "fine" and r._job is None:
            # (Puis le fondu depuis l'image du geste, jusqu'au bout.)
            while r._fade is not None:
                r._draw_sphere(st, *view)
            return pygame.image.tobytes(r.screen, "RGB"), frames
        assert frames < 5000


def test_the_sharp_image_in_pieces_is_the_whole_image():
    st, _r, view = _near_view()
    _with_zones(st)
    whole, frames = _sharp_image(st, view, None)
    # La premiere image au repos montre encore la vue d'avant (rapide) ;
    # la suivante, d'un coup, l'image nette.
    assert frames == 2
    pieces, frames = _sharp_image(st, view, 0.0)
    assert frames > 20, "l'image nette ne s'est pas faite par morceaux"
    assert pieces == whole, "l'image faite par morceaux differe de l'image faite d'un coup"


def test_each_piece_of_the_sharp_image_is_small():
    st, r, view = _near_view()
    _with_zones(st)
    r.map_mode = "zones"
    yaw, pitch, zoom = view
    r.camera_busy = True
    r._draw_sphere(st, yaw - 0.05, pitch, zoom)
    r.camera_busy = False
    r._draw_sphere(st, *view)
    # L'image suivante lance l'affinage ; ses morceaux se mesurent un a un.
    r._advance = lambda *a, **k: None
    r._draw_sphere(st, *view)
    del r._advance
    assert r._job is not None
    pieces = []
    while r._job is not None:
        t = time.perf_counter()
        try:
            next(r._job)
        except StopIteration:
            r._job = None
        pieces.append(time.perf_counter() - t)
    assert r._shown == "fine"
    # Le travail est coupe fin : aucun morceau n'est une grosse part du tout
    # (un morceau tient dans le budget d'une image, le tout non).
    assert len(pieces) > 30
    assert max(pieces) < sum(pieces) / 5


def test_the_soils_read_at_once_are_those_read_tile_by_tile():
    st, _r, _view = _near_view()
    planet = Planet(st.world)
    rng = np.random.default_rng(11)
    n = 20_000
    for level in TILE_GRAINS[:3]:
        xf = rng.uniform(-0.5, planet.width - 0.5, n).astype(np.float32)
        yf = rng.uniform(0, planet.height - 1, n).astype(np.float32)
        xf[:10] = np.float32(-0.5)
        yf[:10] = np.float32(planet.height - 1)
        old = np.empty(n, dtype=np.uint8)
        for a, b, idx, ly, lx in planet._groups(xf, yf, level):
            old[idx] = planet._tile(level, a, b)[ly, lx]
        assert np.array_equal(finish(planet._codes_steps(xf, yf, level)), old)
