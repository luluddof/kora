"""LA CAMERA QUI REGARDE LES POLES (2026-12-03 ; le zoom « derapait » pres des
poles : au-dela de 72 degres de latitude, la camera nord en haut lachait le
point vise, jusqu'a 1000 pixels de la souris, et la vue basculait d'un
demi-tour d'une image a l'autre). La camera a un troisieme angle, le roulis
(globe.camera_holding) : le point vise reste SOUS la souris a toutes les
latitudes, le nord revient vers le haut en douceur, jamais d'un coup.
Ces tests regardent ce qui est DESSINE : la planete peinte (le processeur et
la carte graphique) tourne avec le roulis comme les jetons ; et dans la vraie
boucle du jeu, a la taille de son ecran (1536 x 864), une tache de mer pres
du pole reste sous la souris pendant les crans de molette."""

import math
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from types import SimpleNamespace

import numpy as np
import pygame
import pytest

from src.kora import globe, globe_gpu, partie, partie_carte, sim
from src.kora.globe import NORTH_TURN_MAX, camera_matrix, view_params
from src.kora.layout import HUD_HEIGHT, band_screen_positions, max_zoom_for, min_zoom_for
from src.kora.mapgen import generate_world
from src.kora.render import Renderer
from src.kora.types import Terrain
from src.kora.world import World

# Son ecran (1920 x 1080 a 125 %).
W, H = 1536, 864
BIG = SimpleNamespace(width=1536, height=768)


class _Cam(partie_carte.MapInput):
    """La camera seule, sans dessin (les gestes de MapInput), a son ecran."""

    def __init__(self, zoom, yaw, pitch):
        self.state = SimpleNamespace(world=BIG)
        self.sw, self.sh = W, H
        self.zoom, self.globe_yaw, self.globe_pitch = zoom, yaw, pitch
        self.now = 0.0
        self.dragging, self.drag_button, self.last_mouse = False, 0, (0, 0)
        self.menu_open, self.side_panel, self.chat_text = False, None, None
        self.ui = {"event_open": None, "found": None, "situation_open": None}
        self.cam_init()

    def _land_in_view(self, yaw, pitch, roll):
        return True

    def where(self, lonlat):
        cx, cy, f, d = view_params(self.zoom, W, H, HUD_HEIGHT)
        return globe.project_xyz(*globe.rotate_xyz(*globe.xyz_from_lonlat(*lonlat), *self.cam()), cx, cy, f, d)


def _image_spin(c0, c1) -> float:
    """De combien l'image a tourne sur elle-meme (degres) d'une camera a
    l'autre : la rotation autour de l'axe de la vue."""
    m0, m1 = camera_matrix(*c0), camera_matrix(*c1)
    d = globe._mul(m1, tuple(zip(*m0)))
    return abs(math.degrees(math.atan2(d[1][0] - d[0][1], d[0][0] + d[1][1])))


def test_le_point_vise_reste_sous_la_souris_a_toutes_les_latitudes():
    """Des crans de molette en avant puis en arriere, la souris a divers
    endroits de la planete, de -90 a +90 degres : a chaque image, le point
    vise est sous la souris (le point du rayon : la souris elle-meme, ou le
    bord de la planete de tres loin) a moins de 3 pixels ; l'image ne tourne
    jamais de plus de NORTH_TURN_MAX d'une image a l'autre (pas de bascule)."""
    zmin, zmax = min_zoom_for(BIG, W, H), max_zoom_for(BIG)
    mice = [(300, 200), (768, 456), (1236, 700), (500, 650), (1100, 250)]
    worst, spin, frames = 0.0, 0.0, 0
    for lat in (-90, -88, -80, -72, -60, 0, 45, 60, 72, 80, 85, 88, 90):
        for z0 in (zmin, 2.0):
            for at in mice:
                cam = _Cam(z0, 0.3, math.radians(lat))
                for sense in (1, -1):
                    for _ in range(5):
                        cam.wheel_zoom(sense, at)
                        for _f in range(60):
                            before, aim, zoom = cam.cam(), cam.zoom_anchor, cam.zoom
                            cam.now += 1 / 60
                            cam.camera_step(1 / 60)
                            spin = max(spin, _image_spin(before, cam.cam()))
                            if cam.zoom == zoom:
                                break
                            if aim is None:
                                continue
                            cx, cy, f, d = view_params(cam.zoom, W, H, HUD_HEIGHT)
                            q = globe.ray_point((at[0] - cx) / f, (cy - at[1]) / f, d, 0.9)
                            target = globe.project_xyz(*q, cx, cy, f, d)
                            shown = cam.where((aim[2], aim[3]))
                            gap = math.inf if shown is None else math.hypot(shown[0] - target[0], shown[1] - target[1])
                            assert gap < 3.0, (lat, z0, at, sense, gap)
                            worst = max(worst, gap)
                            frames += 1
    assert frames > 2000
    assert spin <= math.degrees(NORTH_TURN_MAX) + 0.5, spin


def test_glisser_par_dessus_le_pole_sans_bascule():
    """Le glisser saisit le sol et le garde sous la souris en passant
    par-dessus un pole (nord et sud) ; l'image ne bascule jamais."""
    for pole in (1, -1):
        cam = _Cam(1.2, 0.3, pole * math.radians(78))
        at = (760, 456 - pole * 356)
        cx, cy, f, d = view_params(cam.zoom, W, H, HUD_HEIGHT)
        grab = globe.lonlat_under((at[0] - cx) / f, (cy - at[1]) / f, *cam.cam(), d)
        cam.start_drag(3, at)
        pole_at = [cam.where((0.0, pole * math.pi / 2))]
        for i in range(1, 140):
            nxt = (at[0] + (2 if i % 3 else -1), at[1] + pole * 5)
            before = cam.cam()
            cam.now += 1 / 60
            cam.drag_to(nxt)
            assert _image_spin(before, cam.cam()) <= math.degrees(NORTH_TURN_MAX) + 0.5, (pole, i)
            shown = cam.where(grab)
            assert shown is not None and math.hypot(shown[0] - nxt[0], shown[1] - nxt[1]) < 1.0, (pole, i, shown, nxt)
            at = nxt
        pole_at.append(cam.where((0.0, pole * math.pi / 2)))
        cx, cy, f, d = view_params(cam.zoom, W, H, HUD_HEIGHT)
        # Le pole etait au-dessus du centre (au-dessous pour le sud), il est
        # passe de l'autre cote : la vue est passee par-dessus.
        assert pole * (cy - pole_at[0][1]) > 50 and pole * (pole_at[-1][1] - cy) > 50, pole_at
        cam.end_drag(fling=False)


def _center_lat(cam) -> float:
    """La latitude (degres) du centre de la vue."""
    v = camera_matrix(*cam.cam())[2]
    return math.degrees(math.asin(max(-1.0, min(1.0, v[1]))))


def _main_lente(cam, x1, y1, x2, y2, rng) -> None:
    """Un glisser de main lente, comme tools/partie_pilotee.py (des pas de 5
    pixels qui hesitent, une image par pas), puis la main lachee, et vingt
    images ou la souris va ailleurs."""
    cam.left_press = {"at": (x1, y1), "shift": False}
    n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 5.0))
    k, pts = 0, []
    while k < n:
        k = min(n, k + (1 if rng.random() < 0.8 else 2))
        f = k / n
        pts.append((x1 + (x2 - x1) * f + rng.uniform(-1, 1), y1 + (y2 - y1) * f + rng.uniform(-1, 1)))
    for p in pts + [(x2, y2)]:
        cam.now += 1 / 60
        if cam.dragging:
            cam.drag_to(p)
        else:
            cam.press_moved(p)
        cam.camera_step(1 / 60)
    cam.end_drag()
    cam.left_press = None
    for _ in range(20):
        cam.now += 1 / 60
        cam.camera_step(1 / 60)


def test_la_planete_suit_la_main_par_dessus_les_poles():
    """Le testeur qui ne connait pas le code (2026-12-03), le monde entier a
    l'ecran, des glissers de 50 pixels repetes : vers le pole nord, "la
    planete se bloque" (le centre de la vue revenait au pole) ; vers le pole
    sud, de cote, "elle pivote d'un coup" (70 a 110 degres d'un glisser a
    l'autre : le nord revenait avec le temps, et par un demi-tour passe le
    pole). Maintenant elle suit la main : le centre de la vue passe le pole et
    redescend jusque dans l'autre hemisphere ; l'image ne tourne jamais de
    plus de 20 degres en un glisser (mesure : 15,6 au pire, en passant le
    pole de cote ; la camera d'avant : 83 a 111)."""
    import random

    zmin = min_zoom_for(BIG, W, H)
    for x1, y1, x2, y2, way in ((768, 330, 768, 380, 1), (900, 360, 900, 310, -1)):
        rng = random.Random(4)
        cam = _Cam(zmin, 0.3, 0.0)
        lats, worst = [], 0.0
        for _ in range(30):
            before = cam.cam()
            _main_lente(cam, x1, y1, x2, y2, rng)
            worst = max(worst, _image_spin(before, cam.cam()))
            lats.append(_center_lat(cam))
        # (Le glisser de cote passe a une dizaine de degres du pole.)
        peak = next(i for i, lat in enumerate(lats) if way * lat > 75)
        # Passe le pole, la vue continue : elle atteint l'autre hemisphere.
        assert min(way * lat for lat in lats[peak:]) < -20, [round(x) for x in lats]
        assert worst <= 20.0, worst


def _molette(cam, at, crans) -> float:
    """Des crans de molette, la souris en `at` ; la plus grande rotation de
    l'image d'une image a l'autre (degres)."""
    spin = 0.0
    for _ in range(abs(crans)):
        cam.wheel_zoom(1 if crans > 0 else -1, at)
        for _f in range(60):
            before, zoom = cam.cam(), cam.zoom
            cam.now += 1 / 60
            cam.camera_step(1 / 60)
            spin = max(spin, _image_spin(before, cam.cam()))
            if cam.zoom == zoom:
                break
    return spin


def test_la_main_pres_du_pole_ne_fait_pas_tourner_la_planete_comme_une_toupie():
    """Le second testeur (2026-12-03) : la vue sur le pole sud, la main a 30
    pixels du pole glisse de cote de 60 pixels ; sa bande, a 220 pixels de la
    main, en faisait 220 a 380 (la planete tournait comme une toupie : l'axe
    redresse autour du centre de l'ecran, le pole presque au centre). Elle
    suit maintenant a peu pres la main (mesure : 81)."""
    import random

    cam = _Cam(min_zoom_for(BIG, W, H), -0.6, math.radians(-80))
    pole = cam.where((0.0, -math.pi / 2))
    band = (0.6, math.radians(-37))
    b0 = cam.where(band)
    _main_lente(cam, pole[0] - 30, pole[1] - 15, pole[0] + 30, pole[1] - 15, random.Random(1))
    b1 = cam.where(band)
    assert b1 is not None and math.dist(b0, b1) < 130.0, (b0, b1)


def test_la_molette_ne_redresse_pas_une_planete_a_l_envers_par_a_coups():
    """Le second testeur : passe le pole sud a la main, la planete a l'envers,
    chaque cran de molette la faisait pivoter de 30 a 45 degres autour de la
    souris (le nord ramene en haut). Elle reste maintenant a l'envers (Tab la
    remet a l'endroit) : la molette ne la tourne pas."""
    import random

    rng = random.Random(4)
    cam = _Cam(min_zoom_for(BIG, W, H), -0.6, math.radians(-60))
    for _ in range(4):
        _main_lente(cam, 768, 380, 768, 300, rng)
    assert abs(math.cos(cam.globe_roll) + 1.0) < 0.01, cam.globe_roll
    assert abs(_center_lat(cam)) < 40.0
    for _ in range(6):
        before = cam.cam()
        _molette(cam, (760, 430), 1)
        assert _image_spin(before, cam.cam()) < 5.0


def test_la_molette_pres_du_pole_revient_ou_elle_etait():
    """Le second testeur : la souris au-dela du pole, des crans en avant puis
    autant en arriere ; la planete tournait autour du pole a chaque
    aller-retour (150 a 200 pixels, la vue du pole penchee). Pres d'un pole,
    la molette ne redresse plus l'axe : elle tient le point, et revient au
    pixel pres (le point sous la souris reste sur un grand cercle)."""
    for tilt in (0.0, 40.0, -70.0):
        cam = _Cam(min_zoom_for(BIG, W, H), -0.6, math.radians(-75))
        cam.globe_roll = math.radians(tilt)
        pole = cam.where((0.0, -math.pi / 2))
        band = (0.6, math.radians(-37))
        b0 = cam.where(band)
        mouse = (pole[0] - 20, pole[1] + 85)
        _molette(cam, mouse, 6)
        _molette(cam, mouse, -6)
        assert math.dist(b0, cam.where(band)) < 1.0, tilt


def test_loin_des_poles_le_nord_reste_en_haut():
    """Loin des poles, le nord reste en haut : la molette vers une souris de
    cote, et le glisser de cote (le nord ne revient pas que pres des poles)."""
    import random

    rng = random.Random(4)
    for lat in (30.0, 45.0, 60.0):
        for at in ((300, 250), (1200, 650), (1100, 300)):
            cam = _Cam(min_zoom_for(BIG, W, H), 0.3, math.radians(lat))
            _molette(cam, at, 8)
            assert abs(math.sin(cam.globe_roll)) < 0.02, (lat, at, cam.globe_roll)
        cam = _Cam(min_zoom_for(BIG, W, H) * 2, 0.3, math.radians(lat))
        for _ in range(4):
            _main_lente(cam, 600, 456, 900, 456, rng)
            assert abs(math.sin(cam.globe_roll)) < 0.02, (lat, cam.globe_roll)


def test_l_axe_ne_se_redresse_qu_avec_un_mouvement_sans_se_retourner():
    """Les fleches (sans point tenu) redressent l'axe avec ce qu'elles font
    tourner, vers le plus proche ; passe un pole, la planete reste a l'envers
    (un demi-tour ramenerait le glisser suivant vers le pole : le mur du
    premier testeur). Jamais avec le temps seul : la planete lachee tournait
    seule (le rejeu des gestes du second testeur, 2026-12-03)."""

    def level(pitch, roll, turn, steps):
        for _ in range(steps):
            roll = globe.camera_level(pitch, roll, turn)
        return roll

    assert level(0.0, 2.0, 0.02, 200) == pytest.approx(math.pi)
    assert level(0.0, 0.5, 0.02, 200) == pytest.approx(0.0)
    # Sans mouvement, rien ne tourne.
    assert globe.camera_level(0.0, 0.5, 0.0) == 0.5
    # Un petit pas, un petit redressement (au plus HAND_TURN fois le pas).
    assert abs(globe.camera_level(0.0, 0.5, 0.01) - 0.5) <= globe.HAND_TURN * 0.01 + 1e-12
    # Pres d'un pole, l'axe n'est pas redresse (il ferait tourner toute l'image).
    assert globe.camera_level(1.5, 0.5, 1.0) == 0.5
    # Le roulis qui a fait des tours : seul l'angle de l'image compte.
    assert level(0.0, 4 * math.pi + 0.1, 0.02, 200) == pytest.approx(4 * math.pi)


def test_la_planete_lachee_pres_du_pole_ne_tourne_pas_seule():
    """Le rejeu des 194 gestes du second testeur (2026-12-03), apres la
    correction de la toupie : la vue pres du pole sud, penchee, un glisser
    lent de 60 pixels a cote du pole ; l'elan sortait la vue de POLAR_VIEW et
    la planete lachee se redressait alors seule de 75 degres autour du
    centre : sa bande, a 250 pixels, en faisait 250 APRES le lacher (pire du
    balayage : 299 en tout). L'elan ne redresse plus rien : lachee, elle ne
    fait que la suite de la main (mesure : au plus 130 en tout, dont 60 de
    l'elan seul)."""
    import random

    band = (0.6, math.radians(-37))
    worst = 0.0
    for lat in (-70.0, -75.0, -80.0):
        for roll in (60.0, 90.0, 120.0):
            for dy in (-40, 0, 40):
                cam = _Cam(min_zoom_for(BIG, W, H), -0.6, math.radians(lat))
                cam.globe_roll = math.radians(roll)
                pole = cam.where((0.0, -math.pi / 2))
                b0 = cam.where(band)
                _main_lente(cam, pole[0] - 30, pole[1] + dy, pole[0] + 30, pole[1] + dy, random.Random(1))
                for _ in range(90):
                    cam.now += 1 / 60
                    cam.camera_step(1 / 60)
                b1 = cam.where(band)
                assert b1 is not None
                worst = max(worst, math.dist(b0, b1))
    assert worst < 150.0, worst


@pytest.fixture(scope="module")
def monde():
    """Un vrai monde (des cotes : une image qui a des bords), tout vu."""
    pygame.init()
    pygame.display.set_mode((800, 500))
    st = sim.new_game(generate_world(seed=5, width=192, height=96), setup={"seed": 3})
    return st


def _drawer(st, gpu=False):
    r = Renderer(pygame.display.set_mode((800, 500)))
    r._gpu = gpu
    r.refine_budget = None
    r.map_mode = "relief"
    planet = r._planet_for(st.world)
    planet.sync_fog = lambda state, p=planet: p.fog_gen
    planet.fog[:] = 2
    planet.fog_gen += 1
    return r


def _painted(r, st, yaw, pitch, zoom, roll):
    for _ in range(2):
        r._draw_sphere(st, yaw, pitch, zoom, roll)
    return pygame.surfarray.array3d(r._layer).astype(np.int16)


def test_la_planete_dessinee_tourne_avec_le_roulis(monde):
    """La planete peinte avec un roulis est la meme image que sans roulis,
    tournee autour du centre de la planete : chaque pixel (au milieu du
    disque) porte la couleur du pixel tourne ; et un jeton (layout) tourne
    avec son sol. (D'assez pres pour que les noms des mers et des terres ne
    se dessinent pas : eux restent droits, lisibles.)"""
    st = monde
    r = _drawer(st)
    yaw, pitch, zoom = 0.8, 1.2, 1.0
    sw, sh = 800, 500
    cx, cy, f, d = view_params(zoom, sw, sh, HUD_HEIGHT)
    flat = _painted(r, st, yaw, pitch, zoom, 0.0)
    for roll in (0.6, -2.2, math.pi):
        rolled = _painted(r, st, yaw, pitch, zoom, roll)
        limb = f * globe.limb_radius(d)
        xs, ys = np.meshgrid(np.arange(0, sw, 3), np.arange(HUD_HEIGHT, sh, 3), indexing="ij")
        dx, dy = xs - cx, cy - ys
        inside = np.hypot(dx, dy) < 0.85 * limb
        cr, sr = math.cos(roll), math.sin(roll)
        ux = np.rint(cx + dx * cr + dy * sr).astype(int)
        uy = np.rint(cy - (-dx * sr + dy * cr)).astype(int)
        ok = inside & (ux >= 0) & (ux < sw) & (uy >= HUD_HEIGHT) & (uy < sh)
        a = rolled[xs[ok], ys[ok]]
        # Le pixel tourne tombe entre quatre pixels de l'image sans roulis :
        # sa couleur doit etre celle de l'un de ses voisins (un bord de sol).
        near = np.full(len(a), 10**6)
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                b = flat[np.clip(ux[ok] + ox, 0, sw - 1), np.clip(uy[ok] + oy, 0, sh - 1)]
                near = np.minimum(near, np.abs(a - b).max(axis=1))
        differ = (near > 24).mean()
        assert ok.sum() > 2000
        assert differ < 0.005, f"roulis {roll:.2f} : {100 * differ:.2f} % des pixels ne suivent pas"
    # Les jetons : la ou la projection (avec roulis) les pose, le sol peint
    # est celui de leur case (la meme couleur que dans l'image sans roulis).
    roll = 0.6
    rolled = _painted(r, st, yaw, pitch, zoom, roll)
    spots = band_screen_positions(st, yaw, pitch, roll, cx, cy, f, d)
    flat_spots = band_screen_positions(st, yaw, pitch, 0.0, cx, cy, f, d)
    for bid, spot in spots.items():
        if bid not in flat_spots:
            continue
        x0, y0 = flat_spots[bid][:2]
        x1, y1 = spot[:2]
        # Le jeton tourne avec la planete.
        dx, dy = x0 - cx, cy - y0
        want = (cx + dx * math.cos(roll) - dy * math.sin(roll), cy - (dx * math.sin(roll) + dy * math.cos(roll)))
        assert math.hypot(x1 - want[0], y1 - want[1]) < 0.5


def test_la_carte_graphique_suit_le_roulis_comme_le_processeur(monde):
    """La carte graphique peint la meme planete que le processeur avec un
    roulis (le rayon defait le roulis avant l'inclinaison, comme
    globe.inverse_rotate)."""
    try:
        import moderngl

        ctx = moderngl.create_standalone_context(require=330)
    except Exception as exc:
        pytest.skip(f"pas de carte graphique utilisable ({exc})")
    gpu = globe_gpu.GpuGlobe(ctx)
    st = monde
    for yaw, pitch, zoom, roll in ((0.8, 1.2, 0.6, 0.6), (2.0, -1.4, 0.9, -2.5), (0.3, 1.5707963, 0.5, math.pi)):
        parts = []
        for r_ in (0.0, roll):
            a = _painted(_drawer(st, gpu), st, yaw, pitch, zoom, r_)
            b = _painted(_drawer(st, False), st, yaw, pitch, zoom, r_)
            parts.append((np.abs(a - b).max(axis=2)[:, HUD_HEIGHT:] > 24).mean())
        # Les bords de forme (test_carte_graphique : moins de 1,5 % sans
        # roulis) ; le roulis n'y ajoute rien.
        assert parts[1] < max(0.015, parts[0] + 0.003), f"roulis {roll:.2f} : {100 * parts[1]:.2f} % des pixels different (sans roulis : {100 * parts[0]:.2f} %)"


def _polar_world(width=768, height=384, lon=0.9, lat=math.radians(80.0), radius=0.03):
    """Une planete de vallees, une tache de mer ronde (sur la sphere) pres
    du pole nord : la ou elle est peinte, on la voit."""
    grid = [[Terrain.VALLEE for _ in range(width)] for _ in range(height)]
    centre = globe.xyz_from_lonlat(lon, lat)
    for row in range(height):
        for col in range(width):
            p = globe.offset_to_xyz(col, row, width, height)
            if sum(a * b for a, b in zip(p, centre)) > math.cos(radius):
                grid[row][col] = Terrain.EAU
    return World(grid, wrap_x=True), (lon, lat)


def _sea(pixels):
    """Les pixels de mer : le bleu l'emporte."""
    return (pixels[..., 2] > pixels[..., 1] + 10) & (pixels[..., 2] > pixels[..., 0] + 20)


def test_la_molette_au_pole_dans_la_vraie_boucle(monkeypatch):
    """Dans la vraie boucle du jeu, a son ecran : la souris sur une tache de
    mer pres du pole nord, DE COTE (la ou la camera nord en haut lachait le
    point : au-dela de 72 degres), six crans en avant puis neuf en arriere.
    A chaque image, la planete peinte montre la mer sous la souris ; quand la
    tache tient a l'ecran, son centre peint reste pres de la souris (moins de
    15 % de son rayon : la tache ne glisse pas) ; la vue a du tourner
    (le roulis) pour la garder la."""
    world, spot = _polar_world()
    pygame.init()
    renderer = Renderer(pygame.display.set_mode((W, H)))
    renderer._gpu = False
    st = sim.new_game(world)
    st.clock.paused = True
    play = partie.Play(renderer, None, (st, partie_carte.first_player_band(st), 0.0, 0.0, 1.0, 0.0, 0.0))
    play._frame(1 / 60)
    renderer.map_mode = "relief"
    planet = renderer._planet_for(world)
    planet.sync_fog = lambda state, p=planet: p.fog_gen
    planet.fog[:] = 2
    planet.fog_gen += 1
    # La vue au sud de la tache, la tache a droite du centre ; la souris sur elle.
    play.set_cam((-spot[0] + 1.2, math.radians(80.0), 0.0))
    play.zoom = play.zoom_goal = play.zoom_left = 1.0
    play._frame(1 / 60)
    cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
    at = globe.project_xyz(*globe.rotate_xyz(*globe.xyz_from_lonlat(*spot), *play.cam()), cx, cy, f, d)
    at = (int(round(at[0])), int(round(at[1])))
    assert at[0] - cx > 150, "la tache est de côté"
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: at)
    seen, slid, rolled = 0, [], 0.0
    for sense, notches in ((1, 6), (-1, 9)):
        for _ in range(notches):
            play._on_event(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=sense, flipped=False, precise_x=0.0, precise_y=float(sense)))
            for _f in range(40):
                play.now += 1 / 60
                play._frame(1 / 60)
                rolled = max(rolled, abs(math.degrees(math.remainder(play.globe_roll, 2 * math.pi))))
                img = pygame.surfarray.array3d(renderer._layer).astype(np.int16)
                # Le point vise : sous la souris ; de tres loin, la souris
                # pres du bord, au bord de la planete (globe.ray_point).
                cx, cy, f, d = view_params(play.zoom, W, H, HUD_HEIGHT)
                aim = globe.project_xyz(*globe.ray_point((at[0] - cx) / f, (cy - at[1]) / f, d, 0.9), cx, cy, f, d)
                ax, ay = int(round(aim[0])), int(round(aim[1]))
                assert _sea(img[ax - 1:ax + 2, ay - 1:ay + 2]).any(), (sense, play.zoom, aim, at)
                seen += 1
                # La mer de la tache (pas le lisere bleu du bord de la planete).
                gx, gy = np.meshgrid(np.arange(W), np.arange(H), indexing="ij")
                disk = np.hypot(gx - cx, gy - cy) < 0.93 * f * globe.limb_radius(d)
                xs, ys = np.nonzero(_sea(img) & disk)
                if len(xs) and xs.min() > 0 and ys.min() > HUD_HEIGHT and xs.max() < W - 1 and ys.max() < H - 1:
                    radius = math.sqrt(len(xs) / math.pi)
                    # Le centre peint de la tache, a moins de 4 pixels du point
                    # vise, ou de 15 % de son rayon quand elle est grande (la
                    # perspective et les bords des cases la deforment un peu).
                    slid.append(math.hypot(xs.mean() - aim[0], ys.mean() - aim[1]) / max(4.0, 0.15 * radius))
                if play.zoom == play.zoom_goal:
                    break
    assert seen > 40
    assert slid, "la tache tient à l'écran de loin"
    assert max(slid) < 1.0, max(slid)
    assert rolled > 10.0, f"la vue n'a pas eu à tourner ({rolled:.1f} degres) : le test ne regarde pas le cas difficile"
