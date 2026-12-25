"""Dessin de la planete avec numpy.

LE MONDE EN FORMES (0.27.0, le monde sans grille) : un lancer de rayons par
pixel a tous les zooms, plus aucun polygone de case. De tres loin (une case
fait moins de SHAPE_MIN_PX pixels), la case la plus proche ; plus pres, les
FORMES : chaque point vote avec les neuf centres voisins (_stencil, _vote :
l'eau, chaque sol, la plage le long du rivage, les zones d'influence) ; la
frontiere est une courbe. Ces formes sont CUITES par tuiles a la premiere
vue (_tile, au grain choisi selon le zoom, TILE_GRAINS) : la carte ne change
pas en jeu ; les saisons, le brouillard (adouci, _soft_fog) et les zones
(recuites quand l'influence change, _zone_tile) se posent par-dessus. Les
RIVIERES en traits par-dessus (draw_rivers). terrain_at : le sol de la
forme sous un point (le survol).
LE GALOP (2026-12-02) : on ne refait que ce qui change SOUS LES YEUX. Le fond
(texture_steps) garde ses sols par vue et ne recolore que les points dont la
saison change ; sa cle (base_key) est la saison des rangees QU'IL MONTRE
(view_season_gen), pas celle de la planete. Deux calques separes :
fog_steps (le brouillard ; _soft_fog ne refait que les rangees qui ont
bouge, et le calque que les points qui les lisent) et zone_steps (les
zones et les champs ; zone_key change avec les zones vues, jamais avec le
brouillard seul : sync_zones compare ce qu'il montrerait). Une tuile de
zones dont le coin change ne recuit que les sous-cases que la vue lit
(_zone_tile). Tout est calcule dans le meme ordre qu'en entier (_seq_sum :
une somme dans l'ordre, pas celle de numpy qui depend de la forme du
tableau) : l'image est la meme au pixel pres.
L'IMAGE QUI S'AFFINE (2026-12-02) : l'image nette se fait PAR MORCEAUX
(texture_steps, fog_steps, zone_steps : des generateurs, un yield entre deux
morceaux ; finish les mene d'une traite), les memes nombres qu'en une fois ;
les memoires ne changent qu'a la fin d'un calcul ; une tuile se cuit par
tranches de TILE_SLICE rangees (_tile_steps, _zone_tile_steps).
L'IMAGE QUI SUIT LA MAIN (2026-12-02) : pendant un geste, la derniere image
nette reprojetee (reproject_plan, plus bas) ; seuls ses trous (le neuf)
prennent quick_view : une image legere lue point par point (sol, zones,
champs, brouillard), adoucie d'un point (_tent) puis agrandie en lissant
(smoothscale) : un leger flou, jamais de gros pixels. Elle ne cuit jamais
une tuile entiere (_quick_codes : un autre grain, ou la case dessous ;
bake_deadline : un temps de cuisson pour toute l'image). Au repos, les
tuiles autour de la vue se cuisent d'avance (prefetch_steps).
Memes formules que l'ancien rendu Python pur (projection, ombrage
0.34 + 0.66 z, brouillard 0.45 / 0.55) ; le cout depend de l'ecran,
plus de la taille de la carte.
"""

from __future__ import annotations

import math
import time

import numpy as np
import pygame

from src.kora.globe import HEX_ROW_SHIFT, HEX_ROW_SQUASH, look_center, visible_hex_radius
from src.kora import globe, look
from src.kora.look import season_color
from src.kora.types import Season, Terrain
from src.kora.vision import vision_of
from src.kora.world import NEIGHBOR_DELTAS, axial_to_offset
from src.kora.resources import COLORS, NAMES
from src.kora.influence import CORE_MIN, ZONE_MIN
from src.kora.nappe import Nappe

FOG_UNEXPLORED = (8, 8, 10)
TERRAINS = tuple(Terrain)
TERRAIN_CODE = {t: i for i, t in enumerate(TERRAINS)}
SEASONS = (Season.PRINTEMPS, Season.ETE, Season.AUTOMNE, Season.HIVER)
# LE MONDE EN FORMES (0.27.0) : plus aucun polygone de case. Chaque point de
# l'ecran regarde les neuf centres de cases autour de lui, ponderes selon sa
# distance a chacun (une cloche de largeur SHAPE_SIGMA case) : chaque sol,
# l'eau, le brouillard, les zones "votent" ; la frontiere passe la ou les
# votes s'equilibrent - une courbe, plus le bord d'un hexagone. Une case
# seule (un etang, une tache de foret) garde son coeur.
SHAPE_SIGMA = 0.5
SHAPE_CHUNK = 400_000
# La cuisson par tuiles : TILE_SUB x TILE_SUB sous-cases ; le grain (sous-cases
# par case) selon la taille d'une case a l'ecran ; combien de tuiles gardees.
TILE_SUB = 128
TILE_GRAINS = (4, 8, 16, 32, 64)
# Une sous-case ne depasse pas tant de pixels (au-dela, un escalier se voit).
TILE_PX = 1.6
# L'image de la camera qui bouge (quick_view) se contente d'un grain plus gros.
TILE_PX_FAST = 4.0
TILE_CACHE = 1500
# Une tuile se cuit par tranches de tant de rangees (quelques millisecondes
# chacune) : un calcul par morceaux s'arrete entre deux (jamais une tuile
# entiere d'un bloc). L'image rapide ne cuit pas une tuile neuve (un nouveau
# zoom en demande des dizaines) : ses points prennent une tuile cuite d'un
# autre grain, ou la case dessous ; elle en cuit tant de secondes par image.
TILE_SLICE = 16
QUICK_BAKE = 0.003
# Au repos, les tuiles autour de la vue se cuisent d'avance (prefetch_steps) :
# l'ecran agrandi de tant de fois sa taille de chaque cote, lu en un point
# tous les tant de pixels.
PREFETCH_MARGIN = 0.5
PREFETCH_GRID = 32
# En dessous de tant de pixels par case, la case la plus proche suffit.
SHAPE_MIN_PX = 5.0
# La plage : la terre tout pres de l'eau, la ou la planete avait de la cote.
BEACH_WATER = 0.22
BEACH_COAST = 0.2
# Les rivieres en traits des que la case fait tant de pixels a l'ecran.
RIVER_LINE_PX = 5.0
# L'image de la camera qui bouge (quick_view) : tant de points, agrandis en
# douceur ; assez peu pour tenir une image fluide, meme en 1920 x 1080.
QUICK_SAMPLES = 36_000
# L'image rapide garde une tuile de zones tant que ses peuples n'ont pas
# change et que l'opacite dedans n'a pas bouge de plus de tant (5 sur 255) :
# l'influence qui grandit chaque semaine ne la recuit pas pendant un glisser.
# L'image nette, elle, est toujours exacte.
QUICK_ZONE_TOL = 0.02
# Les terres des villages (les champs) : leur teinte, leur opacite.
FIELD_COLOR = (206, 178, 92)
FIELD_ALPHA = 0.55
# Les calques (brouillard, zones) : peu de points, adoucis a l'agrandissement.
OVERLAY_SAMPLES = 360_000
FINE_SAMPLES = 600_000
_KEY = (255, 0, 255)
_PALETTE = np.array(
    [[season_color(t, s) for t in TERRAINS] for s in SEASONS], dtype=np.float32
)
# La meme, a plat (une couleur par saison x sol) : lue d'un coup (take).
_PALETTE_FLAT = _PALETTE.reshape(-1, 3)
_INFLATE = 1.12
RIVER_COLOR = np.array((62, 118, 196), dtype=np.float32)
# Les rivieres de loin : la part de bleu sur la case (ruisseau, riviere, fleuve).
RIVER_TINT = np.array((0.0, 0.0, 0.55, 0.8), dtype=np.float32)


def hex_screen_px(world, focal: float, dist: float) -> float:
    """Largeur d'un hexagone (a l'equateur, au centre de l'ecran), en pixels."""
    return focal * (2.0 * math.pi / max(1, world.width)) / max(1e-3, dist - 1.0)


def _rotate(x, y, z, yaw: float, pitch: float, roll: float):
    """globe.rotate_xyz sur des tableaux."""
    cyw, syw = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    x1 = x * cyw + z * syw
    z1 = -x * syw + z * cyw
    y2, z2 = y * cp - z1 * sp, y * sp + z1 * cp
    if roll:
        cr, sr = math.cos(roll), math.sin(roll)
        x1, y2 = x1 * cr - y2 * sr, x1 * sr + y2 * cr
    return x1, y2, z2


def _normalize(v):
    return v / np.sqrt((v * v).sum(axis=-1, keepdims=True))


def _seq_sum(x: np.ndarray) -> np.ndarray:
    """La somme des rangees de x, dans l'ordre (x[0] + x[1] + ...) : numpy
    change l'ordre de ses additions selon la forme du tableau (un point cuit
    seul n'aurait pas tout a fait la meme somme que dans sa tuile)."""
    acc = x[0].copy()
    for row in x[1:]:
        acc += row
    return acc


def _remember(cache: dict, key, value, size: int) -> None:
    """Une memoire bornee : au-dela de `size` entrees, la plus ancienne part."""
    while len(cache) >= size:
        cache.pop(next(iter(cache)))
    cache[key] = value


def _tent(g: np.ndarray) -> np.ndarray:
    """Un flou doux d'un point (1/4, 1/2, 1/4 en largeur puis en hauteur ;
    les bords repetes) sur une image (rangees, colonnes, canaux)."""
    q = np.float32(0.25)
    a = g * np.float32(0.5)
    a[:, 1:] += g[:, :-1] * q
    a[:, 0] += g[:, 0] * q
    a[:, :-1] += g[:, 1:] * q
    a[:, -1] += g[:, -1] * q
    b = a * np.float32(0.5)
    b[1:] += a[:-1] * q
    b[0] += a[0] * q
    b[:-1] += a[1:] * q
    b[-1] += a[-1] * q
    return b


def finish(steps):
    """Fait d'une traite un calcul par morceaux (un generateur de
    Planet.*_steps) et rend son resultat."""
    while True:
        try:
            next(steps)
        except StopIteration as done:
            return done.value


def band_order(count: int, first: int | None) -> list:
    """L'ordre des bandes d'une image qui s'affine : de la bande `first`
    (sous la souris, ou au milieu) vers les bords, une de chaque cote."""
    if first is None:
        return list(range(count))
    first = max(0, min(count - 1, first))
    out = [first]
    for d in range(1, count):
        if first + d < count:
            out.append(first + d)
        if first - d >= 0:
            out.append(first - d)
    return out


# L'IMAGE QUI SUIT LA MAIN (2026-12-02) : pendant un geste, la derniere image
# NETTE, reprojetee sur la nouvelle vue (reproject_plan). La correspondance
# entre les deux vues se calcule exactement, par la sphere, sur une grille de
# REPRO_STEP pixels ; l'image se pose par blocs (une copie de pixels nets,
# decalee) : 32 pixels ou la sphere est plate a l'ecran, 16 puis 8 la ou elle
# se courbe (l'ecart permis entre le decalage d'un bloc et la vraie
# projection, en pixels). Les bords de l'ancienne planete (REPRO_EDGE pixels)
# ne se reprennent pas ; un zoom au-dela de REPRO_SCALE remet d'abord l'image
# a l'echelle ; l'eclairage se corrige a part au-dela de REPRO_LIGHT. La ou
# aucun bloc ne tient (la sphere qui tourne au loin, ses bords), chaque pixel
# prend le sien dans l'image nette, un par un (gather) ; seul le neuf (ce que
# l'image nette n'avait pas) reste a l'image rapide.
REPRO_STEP = 8
REPRO_BLOCKS = ((32, 0.5), (16, 0.5), (8, 0.75))
REPRO_EDGE = 1.5
REPRO_SCALE = 0.02
REPRO_LIGHT = 0.003
REPRO_SMOOTH = 12.0
REPRO_BLOCK_EDGE = 2.0
REPRO_HOLE_CUTS = 3


def _world_under(px, py, view):
    """Les points de la planete sous les pixels (px, py) d'une vue (yaw,
    pitch, roll, cx, cy, focal, dist) : touche, x, y, z dans le repere du
    monde, et hz (l'eclairage : la hauteur du point vers la camera). Les
    memes formules que Planet._ray_rows et _view_steps."""
    yaw, pitch, roll, cx, cy, focal, dist = view
    lx = (px - cx) / focal
    ly = (cy - py) / focal
    inv = 1.0 / np.sqrt(lx * lx + ly * ly + 1.0)
    lx, ly, lz = lx * inv, ly * inv, -inv
    b = 2.0 * dist * lz
    disc = b * b - 4.0 * (dist * dist - 1.0)
    hit = disc >= 0.0
    t = (-b - np.sqrt(np.where(hit, disc, 0.0))) / 2.0
    hit &= t > 1e-4
    x, y, z = lx * t, ly * t, dist + lz * t
    if roll:
        cr, sr = math.cos(roll), math.sin(roll)
        x, y = x * cr + y * sr, -x * sr + y * cr
    cp, sp = math.cos(pitch), math.sin(pitch)
    wy = y * cp + z * sp
    z1 = -y * sp + z * cp
    cw, sw = math.cos(yaw), math.sin(yaw)
    return hit, x * cw - z1 * sw, wy, x * sw + z1 * cw, z


def _screen_of(wx, wy, wz, view):
    """Ou les points (wx, wy, wz) du monde tombent a l'ecran d'une vue
    (globe.rotate_xyz puis globe.project_xyz) ; et leur hauteur vers la
    camera (z : visible au-dela de 1 / dist)."""
    yaw, pitch, roll, cx, cy, focal, dist = view
    cw, sw = math.cos(yaw), math.sin(yaw)
    x1 = wx * cw + wz * sw
    z1 = -wx * sw + wz * cw
    cp, sp = math.cos(pitch), math.sin(pitch)
    y2 = wy * cp - z1 * sp
    z2 = wy * sp + z1 * cp
    if roll:
        cr, sr = math.cos(roll), math.sin(roll)
        x1, y2 = x1 * cr - y2 * sr, x1 * sr + y2 * cr
    depth = np.maximum(dist - z2, 1e-6)
    return cx + focal * x1 / depth, cy - focal * y2 / depth, z2


def _corners(how, a):
    """Les cases d'une grille de points : `how` (maximum, minimum, et, ou)
    de leurs quatre coins."""
    return how(how(a[:-1, :-1], a[1:, :-1]), how(a[:-1, 1:], a[1:, 1:]))


def _pool(how, a):
    """Des cases deux fois plus grandes : `how` de quatre cases voisines."""
    return how(how(a[0::2, 0::2], a[1::2, 0::2]), how(a[0::2, 1::2], a[1::2, 1::2]))


def reproject_plan(old, new, old_clip: pygame.Rect, clip: pygame.Rect) -> dict:
    """Comment poser l'image nette de la vue `old` (prise dans old_clip) sur
    la vue `new` (dans clip). Rend :
      blits : [(x, y, u, v, largeurs, hauteur)] en tableaux (la destination,
              la source, la largeur de chaque rectangle ; leur hauteur) ;
      scale : None, ou (le rectangle de l'image nette, sa taille remise a
              l'echelle) - la source des blocs est alors cette image-la ;
      gather : [(x, y, u, v)] les pixels pris un par un (la destination ; la
               source dans l'image nette d'origine, jamais remise a
               l'echelle), des tableaux a indexer ensemble ;
      holes : les rectangles des trous (le neuf, que l'image nette n'a pas :
              a prendre de l'image rapide), ou None ; hole_px : leur surface ;
      light : None, ou le rapport d'eclairage (nouveau / ancien) aux points
              d'une grille (1 la ou l'image nette ne voyait pas le point) ;
              origin : son premier point a l'ecran ; step : son pas.
    Le calcul ne depend que des deux vues : rien de la partie."""
    s = REPRO_STEP
    big = REPRO_BLOCKS[0][0]
    nx = -(-clip.width // big) * (big // s)
    ny = -(-clip.height // big) * (big // s)
    gx = clip.left + s * np.arange(nx + 1, dtype=np.float64)
    gy = clip.top + s * np.arange(ny + 1, dtype=np.float64)
    X, Y = np.meshgrid(gx, gy)
    hit, wx, wy, wz, hz = _world_under(X, Y, new)
    qx, qy, z0 = _screen_of(wx, wy, wz, old)
    cx, cy, focal, dist = new[3:]
    ocx, ocy, ofocal, odist = old[3:]
    rim = focal / math.sqrt(max(1e-9, dist * dist - 1.0))
    orim = ofocal / math.sqrt(max(1e-9, odist * odist - 1.0)) - REPRO_EDGE
    # Les points qui comptent : sur la planete, hors de son dernier pixel
    # (que le fond recouvre) ; ceux que l'image nette montre bien.
    # (Hors du cadre - la grille deborde en bas et a droite - : rien a poser.)
    inner = hit & ((X - cx) ** 2 + (Y - cy) ** 2 < (rim - 2.0) ** 2) & (X <= clip.right) & (Y <= clip.bottom)
    seen = inner & (z0 * odist > 1.0)
    rold = np.sqrt((qx - ocx) ** 2 + (qy - ocy) ** 2)
    ok = seen & (rold < orim)
    ok &= (qx >= old_clip.left + 1) & (qx <= old_clip.right - 1) & (qy >= old_clip.top + 1) & (qy <= old_clip.bottom - 1)
    # Un bloc s'ecarte un peu de la vraie projection : ses coins plus loin des
    # bords de l'image nette (il n'y prend jamais le lisere ni le bandeau).
    m = REPRO_BLOCK_EDGE
    okb = ok & (rold < orim - m)
    okb &= (qx >= old_clip.left + m) & (qx <= old_clip.right - m) & (qy >= old_clip.top + m) & (qy <= old_clip.bottom - m)
    plan = {"blits": [], "scale": None, "gather": [], "holes": None, "hole_px": 0, "light": None, "origin": (clip.left, clip.top), "step": s}
    covered = np.zeros((ny, nx), dtype=bool)
    src_x, src_y = qx, qy
    if ok.any():
        lit = (0.34 + 0.66 * np.clip(hz, 0.0, 1.0)) / (0.34 + 0.66 * np.clip(z0, 0.0, 1.0))
        light = np.where(seen, lit, 1.0)
        off = np.abs(light - 1.0) > REPRO_LIGHT
        if off.any():
            # Seulement la ou l'eclairage change (la planete) ; la grille d'un
            # demi-pas plus tot : agrandie, chaque point tombe sur son pixel.
            rows = np.nonzero(off.any(axis=1))[0]
            cols = np.nonzero(off.any(axis=0))[0]
            r0, r1 = max(0, int(rows[0]) - 1), min(ny, int(rows[-1]) + 1)
            c0, c1 = max(0, int(cols[0]) - 1), min(nx, int(cols[-1]) + 1)
            plan["light"] = light[r0:r1 + 1, c0:c1 + 1]
            plan["origin"] = (clip.left + c0 * s - s // 2, clip.top + r0 * s - s // 2)
        # Un zoom (seulement : une sphere qui tourne n'a pas d'echelle a elle) :
        # l'image nette remise a l'echelle d'abord (en douceur).
        pair = ok[:, 1:] & ok[:, :-1]
        stretch = np.hypot(np.diff(qx, axis=1), np.diff(qy, axis=1))[pair] / s
        stretch = float(np.median(stretch)) if stretch.size else 1.0
        if (focal, dist) != (ofocal, odist) and abs(stretch - 1.0) > REPRO_SCALE:
            x0 = max(old_clip.left, int(math.floor(float(qx[ok].min()))) - 2)
            x1 = min(old_clip.right, int(math.ceil(float(qx[ok].max()))) + 3)
            y0 = max(old_clip.top, int(math.floor(float(qy[ok].min()))) - 2)
            y1 = min(old_clip.bottom, int(math.ceil(float(qy[ok].max()))) + 3)
            if x1 > x0 and y1 > y0:
                size = (max(1, round((x1 - x0) / stretch)), max(1, round((y1 - y0) / stretch)))
                qx = (qx - x0) * (size[0] / (x1 - x0))
                qy = (qy - y0) * (size[1] / (y1 - y0))
                plan["scale"] = (pygame.Rect(x0, y0, x1 - x0, y1 - y0), size)
        # Les blocs : pour chaque case (puis deux fois, quatre fois plus
        # grande), l'ecart entre ses coins ; le decalage du bloc est le milieu
        # (l'erreur la plus petite : la moitie de l'ecart).
        dx = qx - X
        dy = qy - Y
        far = 1e9
        hows = (np.maximum, np.minimum, np.maximum, np.minimum, np.logical_and, np.logical_or)
        level = tuple(
            _corners(how, a) for how, a in zip(hows, (
                np.where(okb, dx, -far), np.where(okb, dx, far),
                np.where(okb, dy, -far), np.where(okb, dy, far),
                okb | ~inner, okb,
            ))
        )
        levels = {s: level}
        size = s
        while size < big:
            size *= 2
            level = tuple(_pool(how, a) for how, a in zip(hows, level))
            levels[size] = level
        for size, lim in REPRO_BLOCKS:
            k = size // s
            hx, lx, hy, ly, good, some = levels[size]
            free = ~covered.reshape(ny // k, k, nx // k, k).any(axis=(1, 3))
            take = free & some & good & (np.maximum(hx - lx, hy - ly) <= 2.0 * lim)
            bj, bi = np.nonzero(take)
            if len(bj):
                x = clip.left + bi * size
                y = clip.top + bj * size
                du = np.floor((hx[bj, bi] + lx[bj, bi]) * 0.5 + 0.5).astype(np.int64)
                dv = np.floor((hy[bj, bi] + ly[bj, bi]) * 0.5 + 0.5).astype(np.int64)
                # Les blocs voisins d'une rangee au meme decalage : un seul
                # rectangle (les memes pixels, bien moins de copies).
                start = np.ones(len(bj), dtype=bool)
                start[1:] = ~((bj[1:] == bj[:-1]) & (bi[1:] == bi[:-1] + 1) & (du[1:] == du[:-1]) & (dv[1:] == dv[:-1]))
                first = np.flatnonzero(start)
                runs = np.diff(np.append(first, len(bj)))
                x, y = x[first], y[first]
                plan["blits"].append((x, y, x + du[first], y + dv[first], runs * size, size))
                covered |= np.repeat(np.repeat(take, k, axis=0), k, axis=1)
    # Les cases de la grille sur la planete qu'aucun bloc ne couvre : pixel par
    # pixel, ceux que l'image nette montre ; les autres (les trous) a l'image
    # rapide. Loin des bords des deux planetes, la correspondance d'un pixel
    # s'interpole entre les quatre coins de sa case (la sphere y est lisse a
    # moins d'un centieme de pixel) ; pres d'eux, elle se calcule exactement.
    touch = _corners(np.logical_or, inner)
    holes = touch & ~covered
    if holes.any() and ok.any():
        safe = ok & (rold < orim - REPRO_SMOOTH)
        safe &= (X - cx) ** 2 + (Y - cy) ** 2 < (rim - REPRO_SMOOTH) ** 2
        smooth = _corners(np.logical_and, safe)
        # Une case qui deborde du cadre : calculee exactement (et rognee).
        smooth[(clip.top + s * np.arange(1, ny + 1)) > clip.bottom, :] = False
        smooth[:, (clip.left + s * np.arange(1, nx + 1)) > clip.right] = False
        rows, cols = np.nonzero(holes & smooth)
        if len(rows):
            f = ((np.arange(s) + 0.5) / s).astype(np.float32)
            fx, fy = f[None, None, :], f[None, :, None]
            out = []
            for g in (src_x, src_y):
                g = g.astype(np.float32)
                a = g[rows, cols]
                b = g[rows, cols + 1] - a
                c = g[rows + 1, cols] - a
                d = g[rows + 1, cols + 1] - a - b - c
                # Les sources sont dans l'image (positives) : tronquer, c'est
                # arrondir en dessous.
                out.append((a[:, None, None] + b[:, None, None] * fx + (c[:, None, None] + d[:, None, None] * fx) * fy).astype(np.int32))
            plan["gather"].append((
                (clip.left + cols * s).astype(np.int32)[:, None, None] + np.arange(s, dtype=np.int32)[None, None, :],
                (clip.top + rows * s).astype(np.int32)[:, None, None] + np.arange(s, dtype=np.int32)[None, :, None],
                out[0], out[1],
            ))
            holes[rows, cols] = False
        rows, cols = np.nonzero(holes & _corners(np.logical_or, ok))
        if len(rows):
            half = np.arange(s, dtype=np.float64) + 0.5
            px, py = np.broadcast_arrays(
                (clip.left + cols * s)[:, None, None] + half[None, None, :],
                (clip.top + rows * s)[:, None, None] + half[None, :, None],
            )
            hit2, wx, wy, wz, _hz = _world_under(px, py, new)
            qx2, qy2, z2 = _screen_of(wx, wy, wz, old)
            mine = hit2 & (px < clip.right) & (py < clip.bottom)
            val = mine & (z2 * odist > 1.0) & ((qx2 - ocx) ** 2 + (qy2 - ocy) ** 2 < orim * orim)
            val &= (qx2 >= old_clip.left) & (qx2 < old_clip.right) & (qy2 >= old_clip.top) & (qy2 < old_clip.bottom)
            if val.any():
                plan["gather"].append((
                    px[val].astype(np.int32), py[val].astype(np.int32),
                    qx2[val].astype(np.int32), qy2[val].astype(np.int32),
                ))
            # Une case dont un pixel de la planete n'a pas de source : un trou.
            inside = mine & ((px - cx) ** 2 + (py - cy) ** 2 < (rim - 1.0) ** 2)
            holes[rows, cols] = (inside & ~val).any(axis=(1, 2))
    if holes.any():
        rects = []
        for r0, r1, c0, c1 in _hole_rects(holes):
            rect = pygame.Rect(clip.left + c0 * s, clip.top + r0 * s, (c1 - c0) * s, (r1 - r0) * s).clip(clip)
            if rect.width > 0 and rect.height > 0:
                rects.append(rect)
        if rects:
            plan["holes"] = rects
            plan["hole_px"] = int(holes.sum()) * s * s
    return plan


def _hole_rects(holes, depth: int = 0) -> list:
    """Les trous (des cases de la grille) en quelques rectangles : leur cadre
    s'il est assez plein, sinon coupe en deux (le long du grand cote), au
    plus 2 ** REPRO_HOLE_CUTS rectangles. Un glisser en biais ouvre deux
    bandes au bord de l'ecran : deux rectangles, pas l'ecran entier."""
    out = []
    todo = [(0, holes.shape[0], 0, holes.shape[1], 0)]
    while todo:
        r0, r1, c0, c1, d = todo.pop()
        sub = holes[r0:r1, c0:c1]
        rows = np.flatnonzero(sub.any(axis=1))
        if not len(rows):
            continue
        cols = np.flatnonzero(sub.any(axis=0))
        r0, r1 = r0 + int(rows[0]), r0 + int(rows[-1]) + 1
        c0, c1 = c0 + int(cols[0]), c0 + int(cols[-1]) + 1
        area = (r1 - r0) * (c1 - c0)
        if d >= REPRO_HOLE_CUTS or area <= 16 or int(holes[r0:r1, c0:c1].sum()) * 2 >= area:
            out.append((r0, r1, c0, c1))
        elif r1 - r0 >= c1 - c0:
            m = (r0 + r1) // 2
            todo += [(r0, m, c0, c1, d + 1), (m, r1, c0, c1, d + 1)]
        else:
            m = (c0 + c1) // 2
            todo += [(r0, r1, c0, m, d + 1), (r0, r1, m, c1, d + 1)]
    return out


class Planet:
    """Etat de dessin d'un monde : terrains, saisons, brouillard, maillage."""

    def __init__(self, world) -> None:
        self.world = world
        self.width = world.width
        self.height = world.height
        self.terr = np.array(
            [[TERRAIN_CODE[t] for t in row] for row in world._terrains], dtype=np.uint8
        )
        self.fog = np.zeros((self.height, self.width), dtype=np.uint8)
        self.fog_gen = 0
        self._fog_known_n = -1
        # False : ce qui a ete decouvert attend (une semaine defaite, que la
        # pause a arretee : Renderer.week_undone ; elle se refait a la reprise).
        self.fog_grow = True
        self._fog_known: set = set()
        self._fog_lit: set = set()
        self._fog_lit_ref = None
        self._season = np.zeros((self.height, self.width), dtype=np.uint8)
        self._season_gen = None
        # LA SAISON DE LA SEMAINE MONTREE (2026-12-10, tour 7 ; le testeur : la
        # carte passait a l'automne juste avant la pause, puis revenait a
        # l'ete) : au milieu d'une semaine (Renderer : glisse.held), la carte
        # garde les saisons d'entre deux semaines (shown_seasons) ; la pause
        # qui defait la semaine ne la fait plus revenir en arriere.
        self.season_hold = False
        self._shown_lines = None
        # LE GALOP (2026-12-02) : la saison de chaque rangee (None : pas
        # uniforme), le numero de la derniere saison qui l'a changee
        # (_row_gen), et les rangees que montre le fond peint (_base_rows) :
        # une saison qui avance hors de la vue ne repeint pas le fond.
        self._season_rows = np.zeros(self.height, dtype=np.uint8)
        self._season_count = 0
        self._row_gen = np.zeros(self.height, dtype=np.int64)
        self._base_rows = None
        self._centers = None
        self._corners = None
        self._rays: dict = {}
        # Calque "Zones" : peuple dominant de chaque case (-1 : personne),
        # opacite de la teinte (plus forte au bord et au coeur).
        self.zones_on = True
        self.realm_on = False
        # La carte des grands tournants : le tournant montre (None : autre carte).
        self.turn_pick = None
        # Le style realiste : la nappe d'influence (nappe.py), sans vote de case.
        self.nappe = Nappe(self.width, self.height)
        self._zone_key = None
        self.zone_owner = np.full((self.height, self.width), -1, dtype=np.int16)
        self.zone_alpha = np.zeros((self.height, self.width), dtype=np.float32)
        # Pour les formes : le camp de la frontiere (le peuple, ou son pays sur
        # la carte des suzerains), l'opacite dedans, celle du bord.
        self.zone_group = np.full((self.height, self.width), -1, dtype=np.int16)
        self.zone_inner = np.zeros((self.height, self.width), dtype=np.float32)
        # Les rangees ou il y a une zone (triees) : ailleurs, les quatre cartes
        # ont leur valeur de rien (-1, 0) ; la carte graphique ne compare
        # qu'elles (globe_gpu._zones).
        self.zone_rows = np.zeros(0, dtype=np.int64)
        self.zone_edge = 0.36
        self.zone_colors = np.zeros((1, 3), dtype=np.float32)
        self._nb = None
        # Calque "Ressources" : couleur de la ressource la plus forte.
        self.res_on = False
        # Mode Commerce : le terrain s'efface, les routes ressortent.
        self.trade_on = False
        self._res_color = None
        self._res_alpha = None
        # Les ressources que le joueur ne reconnait pas encore (resources.hidden_for).
        self.res_hidden: frozenset = frozenset()
        self._res_key = None
        self._shape = None
        self._tiles: dict = {}
        # Les tuiles en cours de cuisson (_tile_steps) : (sols, rangees faites).
        self._tile_part: dict = {}
        self._codes_key = None
        self._codes = None
        self._views: dict = {}
        self._fields_key = None
        self._fields_gen = 0
        self._fields_soft = None
        self._group_cache: dict = {}
        self._fog_geo: dict = {}
        # L'image de la camera qui bouge, agrandie (une seule, refaite a
        # chaque image : quick_view).
        self._quick_out = None
        # Celles des trous de l'image qui suit la main, par taille (bornees).
        self._hole_out: dict = {}
        # L'heure (time.perf_counter) ou l'image rapide cesse de cuire des
        # tuiles, pour toute l'image (ses trous en font plusieurs appels) ;
        # None : QUICK_BAKE par appel.
        self.bake_deadline = None
        self._img_key = None
        self._img = None
        self._surf = None
        self._img_season = None
        self._zone_tiles: dict = {}
        # L'image rapide : une tuile de zones jugee assez proche des zones
        # du moment (_near_zones), par tuile : (zone_gen, oui ou non).
        self._zone_near: dict = {}
        # La cuisson de reference d'une tuile MELEE (_zone_tile, tol), bornee.
        self._zone_ref: dict = {}
        self._view_cells: dict = {}
        # Les zones VUES (sync_zones) : zone_gen ne change que si elles
        # changent vraiment (le brouillard qui bouge ne les recuit pas) ;
        # la carte vivante de l'influence, gardee tant qu'elle ne change pas.
        self.zone_gen = 0
        self._zone_seen = None
        self._live_key = None
        self._live = None
        # Le brouillard adouci, refait seulement sur les rangees qui changent.
        self._soft = None
        self._soft_gen = None
        self._soft_src = None
        self._soft_version = 0
        self._soft_dirty = None
        # Le calque du brouillard de la derniere vue : (vue, version du flou,
        # valeurs, surface) ; les points par rangee de la vue (_fog_rows).
        self._fog_cache = None
        self._fog_rows: dict = {}
        # Les rivieres : la taille de chaque case (0 : sans riviere).
        rivers = world.rivers
        self.river_size = (
            (np.frombuffer(rivers, dtype=np.uint8).reshape(self.height, self.width) >> 3)
            if rivers else np.zeros((self.height, self.width), dtype=np.uint8)
        )

    # --- les formes ----------------------------------------------------

    def _shape_codes(self):
        """Par case : l'eau (1/0), la cote, et le SOL de la forme (une case
        de cote prend le sol de l'interieur voisin : la cote n'est pas un
        sol, c'est la plage le long du rivage ; formes.py, meme regle)."""
        if self._shape is not None:
            return self._shape
        terr = self.terr
        water_code = TERRAIN_CODE[Terrain.EAU]
        coast_code = TERRAIN_CODE[Terrain.COTE]
        water = terr == water_code
        coast = terr == coast_code
        soil = terr.copy()
        todo = coast.copy()
        for _round in range(3):
            if not todo.any():
                break
            for nr, nc in self._neighbors():
                nb = soil[nr, nc]
                ok = todo & (nb != water_code) & (nb != coast_code)
                soil[ok] = nb[ok]
                todo &= ~ok
        soil[todo] = TERRAIN_CODE[Terrain.PLAINE]
        self._shape = (water.astype(np.float32), coast.astype(np.float32), soil)
        return self._shape

    def _stencil(self, xf, yf, seq: bool = False):
        """Les neuf centres autour de chaque point : rangees, colonnes, poids
        (la cloche de SHAPE_SIGMA, normalisee). seq : la somme des poids dans
        l'ordre (_seq_sum : le meme resultat pour un point, qu'on le cuise
        seul ou avec toute sa tuile ; les zones)."""
        height, width = self.height, self.width
        rc = np.rint(yf).astype(np.int64)
        rows, cols, ws = [], [], []
        k = np.float32(-0.5 / (SHAPE_SIGMA * SHAPE_SIGMA))
        for drow in (-1, 0, 1):
            r = np.clip(rc + drow, 0, height - 1)
            shift = np.where(r & 1, HEX_ROW_SHIFT, -HEX_ROW_SHIFT)
            cc = np.rint(xf - shift).astype(np.int64)
            dy = (yf - r) * HEX_ROW_SQUASH
            dy2 = dy * dy
            for dcol in (-1, 0, 1):
                c = cc + dcol
                dx = xf - (c + shift)
                ws.append(np.exp((dx * dx + dy2) * k).astype(np.float32))
                rows.append(r)
                cols.append(c % width)
        w = np.stack(ws)
        w /= (_seq_sum(w) if seq else w.sum(axis=0))[None, :]
        return np.stack(rows), np.stack(cols), w

    @staticmethod
    def _vote(codes, w, ncls: int):
        """Le code qui l'emporte en chaque point, son score, et le second."""
        n = codes.shape[1]
        scores = np.zeros((n, ncls), dtype=np.float32)
        idx = np.arange(n)
        for k in range(codes.shape[0]):
            scores[idx, codes[k]] += w[k]
        win = scores.argmax(axis=1)
        top = scores[idx, win]
        scores[idx, win] = -1.0
        second = scores.max(axis=1)
        return win, top, second

    def _bake_codes(self, xf, yf):
        """Le sol de la forme (indice de TERRAINS ; l'eau ; la plage) aux
        points (xf, yf), deja deplaces par globe.warp ; et leur pochoir."""
        water, coast, soil = self._shape_codes()
        rows, cols, w = self._stencil(xf, yf)
        wet = (water[rows, cols] * w).sum(axis=0)
        sea = wet > 0.5
        land_w = w * (1.0 - water[rows, cols])
        code, _top, _second = self._vote(soil[rows, cols].astype(np.int64), land_w, len(TERRAINS))
        shore = (coast[rows, cols] * w).sum(axis=0) / np.maximum(1e-6, land_w.sum(axis=0))
        beach = (~sea) & (wet > BEACH_WATER) & (shore >= BEACH_COAST)
        code = np.where(sea, TERRAIN_CODE[Terrain.EAU], np.where(beach, TERRAIN_CODE[Terrain.COTE], code))
        return code.astype(np.uint8), rows, cols, w

    def _bake_zones(self, rows, cols, w):
        """Les zones en surfaces : le peuple qui l'emporte en chaque point et
        l'opacite de sa teinte (la frontiere la ou deux camps - ou un camp et
        personne - sont presque a egalite : une bande douce le long d'une
        courbe)."""
        owner = self.zone_owner[rows, cols]
        n = rows.shape[1]
        own = np.full(n, -1, dtype=np.int16)
        alpha = np.zeros(n, dtype=np.uint8)
        # Seuls les points qu'une zone touche votent (ailleurs : personne).
        pts = np.flatnonzero((owner >= 0).any(axis=0))
        if not len(pts):
            return own, alpha
        rows, cols, w, owner = rows[:, pts], cols[:, pts], w[:, pts], owner[:, pts]
        group = self.zone_group[rows, cols]
        # Le coeur d'une zone (les neuf centres au meme peuple et au meme
        # camp) n'a pas a voter : ce peuple, pas de bord. Seuls les points
        # pres d'une frontiere votent (le meme resultat, moins de calcul).
        win = owner[0].copy()
        gid = group[0].copy()
        edge = np.zeros(len(pts), dtype=bool)
        mix = np.flatnonzero(~((owner == owner[0]).all(axis=0) & (group == group[0]).all(axis=0)))
        if len(mix):
            wm = w[:, mix]
            uniq, compact = self._compact(group[:, mix])
            _gwin, gtop, gsecond = self._vote(compact, wm, len(uniq))
            gid[mix] = uniq[_gwin]
            uo, oc = self._compact(owner[:, mix])
            owin, _ot, _os = self._vote(oc, wm, len(uo))
            win[mix] = uo[owin]
            edge[mix] = (gtop - gsecond) < 0.45
        inside = (gid >= 0) & (win >= 0)
        same = (owner == win[None, :]).astype(np.float32) * w
        inner = _seq_sum(self.zone_inner[rows, cols] * same) / np.maximum(1e-6, _seq_sum(same))
        a = np.where(edge, self.zone_edge, inner)
        own[pts[inside]] = win[inside]
        alpha[pts[inside]] = np.clip(a[inside] * 255.0, 0, 255).astype(np.uint8)
        return own, alpha

    @staticmethod
    def _compact(vals):
        """Les valeurs distinctes (triees) et l'indice de chacune : np.unique
        (return_inverse), par une table plutot qu'un tri (des numeros de
        peuple : peu de valeurs, toutes petites)."""
        lo, hi = int(vals.min()), int(vals.max())
        if hi - lo > 65536:
            uniq, inv = np.unique(vals, return_inverse=True)
            return uniq, inv.reshape(vals.shape)
        v = vals.astype(np.int64) - lo
        present = np.zeros(hi - lo + 1, dtype=bool)
        present[v.ravel()] = True
        uniq = (np.flatnonzero(present) + lo).astype(vals.dtype)
        return uniq, (np.cumsum(present) - 1)[v]

    def _tile_points(self, level: int, tx: int, ty: int, sy=None, sx=None):
        """Les points d'une tuile (TILE_SUB x TILE_SUB sous-cases de 1/level
        case), deplaces par globe.warp ; ou seulement ses sous-cases (sy, sx)
        (les memes nombres, point par point)."""
        n = TILE_SUB
        sub_ = (np.arange(n, dtype=np.float32) + np.float32(0.5)) / np.float32(level) - np.float32(0.5)
        xs = np.float32(tx * n / level) + sub_
        ys = np.float32(ty * n / level) + sub_
        if sy is None:
            xf, yf = np.meshgrid(xs, ys, indexing="xy")
            xf, yf = xf.ravel(), yf.ravel()
        else:
            xf, yf = xs[sx], ys[sy]
        yf = np.minimum(yf, np.float32(self.height - 1))
        dx, dy = globe.warp(xf, yf, self.width, np.sin, np.sqrt, np.minimum)
        return (xf + dx).astype(np.float32), (yf + dy).astype(np.float32)

    def _tile(self, level: int, tx: int, ty: int) -> np.ndarray:
        """Les sols d'une tuile, cuits a la premiere vue (la carte ne change
        pas en jeu ; les saisons, le brouillard et les zones se posent par-
        dessus)."""
        hit = self._tiles.get((level, tx, ty))
        if hit is not None:
            return hit
        return finish(self._tile_steps(level, tx, ty))

    def _tile_steps(self, level: int, tx: int, ty: int):
        """_tile par tranches de TILE_SLICE rangees, un yield entre deux ; une
        cuisson laissee en route reprend ou elle en etait (la carte ne change
        pas). Chaque point se cuit seul : les memes nombres qu'en un bloc."""
        key = (level, tx, ty)
        hit = self._tiles.get(key)
        if hit is not None:
            return hit
        part = self._tile_part.get(key)
        if part is None:
            part = [np.empty((TILE_SUB, TILE_SUB), dtype=np.uint8), 0]
            _remember(self._tile_part, key, part, 64)
        out = part[0]
        while part[1] < TILE_SUB:
            r0 = part[1]
            r1 = min(TILE_SUB, r0 + TILE_SLICE)
            sy = np.repeat(np.arange(r0, r1), TILE_SUB)
            sx = np.tile(np.arange(TILE_SUB), r1 - r0)
            xf, yf = self._tile_points(level, tx, ty, sy, sx)
            code, _r, _c, _w = self._bake_codes(xf, yf)
            out[r0:r1] = code.reshape(r1 - r0, TILE_SUB)
            part[1] = r1
            if r1 < TILE_SUB:
                yield
        self._tile_part.pop(key, None)
        if len(self._tiles) >= TILE_CACHE:
            for old in list(self._tiles)[: TILE_CACHE // 4]:
                del self._tiles[old]
        self._tiles[key] = out
        return out

    def _zone_region(self, level: int, tx: int, ty: int) -> bytes:
        """Le coin de carte d'une tuile (et deux cases autour) : ses peuples,
        ses camps, l'opacite dedans, celle du bord. S'il n'a pas change, la
        tuile non plus (le brouillard qui bouge ailleurs ne recuit pas tout ;
        les couleurs se posent apres, pas ici)."""
        span = TILE_SUB // level
        rows = np.clip(np.arange(ty * span - 2, (ty + 1) * span + 3), 0, self.height - 1)
        cols = np.arange(tx * span - 2, (tx + 1) * span + 3) % self.width
        return b"".join(
            a[np.ix_(rows, cols)].tobytes() for a in (self.zone_owner, self.zone_group, self.zone_inner)
        ) + np.float32(self.zone_edge).tobytes()

    def _near_zones(self, key, hit, tol: float) -> bool:
        """Pour l'image rapide : la tuile cuite (hit) montre-t-elle a peu pres
        les zones du moment ? Les memes peuples, les memes camps, le meme
        bord ; l'opacite dedans a moins de tol de celle de sa cuisson (l'ecart
        ne s'accumule pas : on compare toujours a la cuisson). Juge une fois
        par tuile et par zone_gen."""
        seen = self._zone_near.get(key)
        if seen is not None and seen[0] == self.zone_gen:
            return seen[1]
        now = self._zone_region(*key)
        was = hit[3] if hit[3] is not None else self._zone_ref.get(key)
        ok = was is not None and len(now) == len(was)
        if ok:
            n = self.zone_inner.itemsize
            cells = (len(now) - 4) // (self.zone_owner.itemsize + self.zone_group.itemsize + n)
            cut = cells * (self.zone_owner.itemsize + self.zone_group.itemsize)
            ok = now[:cut] == was[:cut] and now[-4:] == was[-4:]
            if ok:
                a = np.frombuffer(now, dtype=self.zone_inner.dtype, count=cells, offset=cut)
                b = np.frombuffer(was, dtype=self.zone_inner.dtype, count=cells, offset=cut)
                ok = float(np.abs(a - b).max(initial=0.0)) <= tol
        if len(self._zone_near) >= TILE_CACHE:
            self._zone_near.clear()
        self._zone_near[key] = (self.zone_gen, ok)
        return ok

    def _zone_tile(self, level: int, tx: int, ty: int, ly=None, lx=None, tol: float = 0.0, lazy: bool = False):
        """Les zones d'une tuile, recuites quand les zones vues changent
        (zone_gen) DANS son coin de carte. Cuite en entier a la premiere vue
        (la vue qui glisse la retrouve) ; quand son coin change (l'influence
        du mois), seules les sous-cases que la vue lit (ly, lx) se refont,
        les autres a la demande (valid : celles qui sont a jour). tol (l'image
        rapide seulement, QUICK_ZONE_TOL) : une tuile a peu pres a jour
        (_near_zones) se montre telle quelle, sans etre marquee a jour ; ses
        sous-cases qui manquent se cuisent aux zones du moment et la tuile
        devient MELEE (region None) : l'image nette (tol 0) ne s'y fie
        jamais, elle la juge et la recuit exactement. lazy (l'image rapide) :
        une tuile neuve ne cuit que les sous-cases lues (un nouveau zoom en
        demande des dizaines, d'un coup)."""
        key = (level, tx, ty)
        hit = self._zone_tiles.get(key)
        need = None
        if hit is not None and hit[0] == self.zone_gen:
            valid = hit[4]
            if valid is None or ly is None:
                return hit[1], hit[2]
            need = ~valid[ly, lx]
            if not need.any():
                return hit[1], hit[2]
        elif tol > 0.0 and hit is not None and self._near_zones(key, hit, tol):
            valid = hit[4]
            if valid is None or ly is None:
                return hit[1], hit[2]
            need = ~valid[ly, lx]
            if not need.any():
                return hit[1], hit[2]
            if hit[3] is not None:
                # Les sous-cases qui manquent se cuisent aux zones du moment,
                # pas a celles de sa cuisson : la tuile est MELEE (region
                # None), l'image nette ne s'y fie plus (elle la recuira) ;
                # l'image rapide compare toujours a la cuisson (_zone_ref).
                _remember(self._zone_ref, key, hit[3], TILE_CACHE)
                hit = self._zone_tiles[key] = (hit[0], hit[1], hit[2], None, valid)
        else:
            region = self._zone_region(level, tx, ty)
            if hit is not None and hit[3] == region:
                hit = self._zone_tiles[key] = (self.zone_gen, hit[1], hit[2], region, hit[4])
                if hit[4] is None or ly is None:
                    return hit[1], hit[2]
                need = ~hit[4][ly, lx]
                if not need.any():
                    return hit[1], hit[2]
            elif hit is not None and ly is not None:
                # Le coin a change : la tuile entiere est perimee, la vue ne
                # refait que ce qu'elle lit.
                hit = self._zone_tiles[key] = (self.zone_gen, hit[1], hit[2], region, np.zeros((TILE_SUB, TILE_SUB), dtype=bool))
                need = np.ones(len(ly), dtype=bool)
            elif lazy and ly is not None:
                if len(self._zone_tiles) >= TILE_CACHE:
                    for old in list(self._zone_tiles)[: TILE_CACHE // 4]:
                        del self._zone_tiles[old]
                hit = self._zone_tiles[key] = (
                    self.zone_gen, np.full((TILE_SUB, TILE_SUB), -1, dtype=np.int16),
                    np.zeros((TILE_SUB, TILE_SUB), dtype=np.uint8), region, np.zeros((TILE_SUB, TILE_SUB), dtype=bool),
                )
                need = np.ones(len(ly), dtype=bool)
            else:
                xf, yf = self._tile_points(level, tx, ty)
                rows, cols, w = self._stencil(xf, yf, seq=True)
                own, alpha = self._bake_zones(rows, cols, w)
                if len(self._zone_tiles) >= TILE_CACHE:
                    for old in list(self._zone_tiles)[: TILE_CACHE // 4]:
                        del self._zone_tiles[old]
                own, alpha = own.reshape(TILE_SUB, TILE_SUB), alpha.reshape(TILE_SUB, TILE_SUB)
                self._zone_tiles[key] = (self.zone_gen, own, alpha, region, None)
                return own, alpha
        # Les sous-cases a refaire (chacune une fois), cuites comme la tuile.
        own, alpha, valid = hit[1], hit[2], hit[4]
        cell = np.unique(ly[need].astype(np.int32) * TILE_SUB + lx[need])
        sy, sx = cell // TILE_SUB, cell % TILE_SUB
        xf, yf = self._tile_points(level, tx, ty, sy, sx)
        rows, cols, w = self._stencil(xf, yf, seq=True)
        o, a = self._bake_zones(rows, cols, w)
        own[sy, sx] = o
        alpha[sy, sx] = a
        valid[sy, sx] = True
        if valid.all():
            self._zone_tiles[key] = hit[:4] + (None,)
        return own, alpha

    def _zone_tile_steps(self, level: int, tx: int, ty: int):
        """Une tuile de zones neuve, cuite par tranches de TILE_SLICE rangees
        (un yield entre deux) : chaque sous-case comme dans la tuile entiere
        (_zone_tile). Les zones qui changent en route : la tuile garde la
        generation et le coin de son debut, _zone_tile la juge ensuite."""
        key = (level, tx, ty)
        region = self._zone_region(level, tx, ty)
        if len(self._zone_tiles) >= TILE_CACHE:
            for old in list(self._zone_tiles)[: TILE_CACHE // 4]:
                del self._zone_tiles[old]
        own = np.full((TILE_SUB, TILE_SUB), -1, dtype=np.int16)
        alpha = np.zeros((TILE_SUB, TILE_SUB), dtype=np.uint8)
        valid = np.zeros((TILE_SUB, TILE_SUB), dtype=bool)
        entry = self._zone_tiles[key] = (self.zone_gen, own, alpha, region, valid)
        for r0 in range(0, TILE_SUB, TILE_SLICE):
            if self._zone_tiles.get(key) is not entry:
                return
            r1 = min(TILE_SUB, r0 + TILE_SLICE)
            sy = np.repeat(np.arange(r0, r1), TILE_SUB)
            sx = np.tile(np.arange(TILE_SUB), r1 - r0)
            xf, yf = self._tile_points(level, tx, ty, sy, sx)
            rows, cols, w = self._stencil(xf, yf, seq=True)
            o, a = self._bake_zones(rows, cols, w)
            own[r0:r1] = o.reshape(r1 - r0, TILE_SUB)
            alpha[r0:r1] = a.reshape(r1 - r0, TILE_SUB)
            valid[r0:r1] = True
            if r1 < TILE_SUB:
                yield
        if self._zone_tiles.get(key) is entry:
            self._zone_tiles[key] = entry[:4] + (None,)

    def _groups(self, xf, yf, level: int, key=None) -> list:
        """Les points (xf, yf) groupes par tuile : [(tx, ty, indices, ly,
        lx)] ; gardes pour une vue (key) : ils ne dependent que d'elle."""
        if key is not None:
            hit = self._group_cache.get(key)
            if hit is not None:
                return hit
        n = TILE_SUB
        span_x = self.width * level
        # En entiers de 32 bits (comme _codes_steps : les memes valeurs).
        sx = np.floor((xf + 0.5) * level).astype(np.int32) % span_x
        sy = np.clip(np.floor((yf + 0.5) * level).astype(np.int32), 0, self.height * level - 1)
        ntx = -(-span_x // n)
        tid = (sy // n) * ntx + sx // n
        # Peu de tuiles : en 16 bits, le tri stable de numpy est un tri par
        # base (le meme ordre, plusieurs fois plus vite).
        order = np.argsort(tid.astype(np.uint16) if int(tid.max(initial=0)) < 65536 else tid, kind="stable").astype(np.int32)
        tids = tid[order]
        ly = (sy % n).astype(np.int16)[order]
        lx = (sx % n).astype(np.int16)[order]
        bounds = [0, *(np.flatnonzero(np.diff(tids)) + 1).tolist(), len(order)]
        out = []
        for c0, c1 in zip(bounds[:-1], bounds[1:]):
            if c1 <= c0:
                continue
            t = int(tids[c0])
            out.append((t % ntx, t // ntx, order[c0:c1], ly[c0:c1], lx[c0:c1]))
        if key is not None:
            # Les vues recentes (une vue par morceaux en fait plusieurs).
            _remember(self._group_cache, key, out, 48)
        return out

    def _codes_steps(self, xf, yf, level: int):
        """Les sols cuits sous les points (xf, yf) - les memes que tuile par
        tuile (_groups), lus d'un coup : les tuiles de la vue posees cote a
        cote, chaque point y lit sa sous-case (sans trier les points). Un
        yield apres chaque tuile a cuire."""
        span_x = self.width * level
        # En entiers de 32 bits (les memes valeurs : une planete tient
        # en quelques dizaines de milliers de sous-cases de large).
        sx = np.floor((xf + 0.5) * level).astype(np.int32) % span_x
        sy = np.clip(np.floor((yf + 0.5) * level).astype(np.int32), 0, self.height * level - 1)
        n = TILE_SUB
        ntx = -(-span_x // n)
        nty = -(-(self.height * level) // n)
        tid = (sy // n) * ntx + sx // n
        seen = np.zeros(ntx * nty, dtype=bool)
        seen[tid] = True
        tiles = np.flatnonzero(seen)
        slot = np.zeros(ntx * nty, dtype=np.int32)
        slot[tiles] = np.arange(len(tiles), dtype=np.int32)
        stack = np.empty((len(tiles), n, n), dtype=np.uint8)
        for i, t in enumerate(tiles.tolist()):
            a, b = t % ntx, t // ntx
            baked = (level, a, b) in self._tiles
            stack[i] = yield from self._tile_steps(level, a, b)
            if not baked:
                yield
        return stack.reshape(-1)[slot[tid] * (n * n) + (sy % n) * n + sx % n]

    def _tile_of(self, xf, yf, level: int):
        """Sous quels tuile et sous-case tombent les points (xf, yf) a ce
        grain : (numero de tuile, tuiles de large, rangee, colonne dans la
        tuile)."""
        span_x = self.width * level
        sx = np.floor((xf + 0.5) * level).astype(np.int32) % span_x
        sy = np.clip(np.floor((yf + 0.5) * level).astype(np.int32), 0, self.height * level - 1)
        n = TILE_SUB
        ntx = -(-span_x // n)
        return (sy // n) * ntx + sx // n, ntx, sy % n, sx % n

    def _quick_codes(self, xf, yf, level: int, nr, nc):
        """Les sols de l'image rapide sans jamais cuire une tuile entiere : les
        tuiles cuites de ce grain ; pour les autres points, une tuile cuite
        d'un grain voisin, sinon la case dessous (nr, nc). Les tuiles qui
        manquent se cuisent QUICK_BAKE secondes par image (la suivante
        les trouve)."""
        tid, ntx, ly, lx = self._tile_of(xf, yf, level)
        tiles = np.unique(tid).tolist()
        missing = [t for t in tiles if (level, t % ntx, t // ntx) not in self._tiles]
        if not missing:
            return finish(self._codes_steps(xf, yf, level))
        code = self.terr[nr, nc].copy()
        todo = np.ones(len(xf), dtype=bool)
        for k in sorted(TILE_GRAINS, key=lambda g: (abs(math.log2(g / level)), -g)):
            if not todo.any():
                break
            pts = np.flatnonzero(todo)
            t2, n2, y2, x2 = (tid, ntx, ly, lx) if k == level else self._tile_of(xf[pts], yf[pts], k)
            if k == level:
                t2, y2, x2 = t2[pts], y2[pts], x2[pts]
            for t in np.unique(t2).tolist():
                tile = self._tiles.get((k, t % n2, t // n2))
                if tile is None:
                    continue
                m = t2 == t
                code[pts[m]] = tile[y2[m], x2[m]]
                todo[pts[m]] = False
        deadline = self._deadline()
        for t in missing:
            if time.perf_counter() >= deadline:
                break
            for _ in self._tile_steps(level, t % ntx, t // ntx):
                if time.perf_counter() >= deadline:
                    break
        return code

    def _deadline(self) -> float:
        """Jusqu'a quand l'image rapide peut cuire des tuiles (bake_deadline,
        sinon QUICK_BAKE a partir de maintenant)."""
        if self.bake_deadline is not None:
            return self.bake_deadline
        return time.perf_counter() + QUICK_BAKE

    def _lookup_steps(self, xf, yf, level: int, zones: bool, key=None):
        """Les sols (et les zones) cuits sous les points (xf, yf), NON
        deplaces (la tuile garde le deplacement de chaque sous-case), par
        morceaux : un yield apres chaque tuile ou morceau de tuile a cuire."""
        if not zones:
            code = yield from self._codes_steps(xf, yf, level)
            return code, None, None
        code = np.empty(len(xf), dtype=np.uint8)
        own = np.full(len(xf), -1, dtype=np.int16) if zones else None
        alpha = np.zeros(len(xf), dtype=np.uint8) if zones else None
        groups = self._groups(xf, yf, level, key)
        yield
        for a, b, idx, ly, lx in groups:
            if not zones:
                code[idx] = self._tile(level, a, b)[ly, lx]
            else:
                if (level, a, b) not in self._zone_tiles:
                    # Une tuile neuve : cuite par tranches (d'un bloc, elle
                    # couterait plusieurs millisecondes).
                    yield from self._zone_tile_steps(level, a, b)
                zo, za = self._zone_tile(level, a, b, ly, lx)
                own[idx] = zo[ly, lx]
                alpha[idx] = za[ly, lx]
            yield
        return code, own, alpha

    def _soft_fog(self) -> np.ndarray:
        """Le brouillard adouci (un flou leger, refait quand il change) : pas
        de carres visibles entre ce qu'on a vu et le reste. Seules les
        rangees autour de ce qui a change se refont (les memes calculs, dans
        le meme ordre : le meme resultat qu'un flou de toute la planete)."""
        if self._soft_gen != self.fog_gen:
            fog = self.fog
            dirty = None
            if self._soft is None or self._soft_src is None or self._soft_src.shape != fog.shape:
                self._soft = self._soft_rows(0, self.height)
            else:
                rows = np.flatnonzero((fog != self._soft_src).any(axis=1))
                # Des paquets de rangees voisines : chacun refait les siennes
                # et deux autour (la largeur du flou).
                dirty = []
                if len(rows):
                    cuts = np.flatnonzero(np.diff(rows) > 5) + 1
                    for part in np.split(rows, cuts):
                        a = max(0, int(part[0]) - 2)
                        b = min(self.height, int(part[-1]) + 3)
                        self._soft[a:b] = self._soft_rows(a, b)
                        dirty.append((a, b))
            self._soft_src = fog.copy()
            self._soft_gen = self.fog_gen
            if dirty is None or dirty:
                # Les rangees refaites cette fois (None : toutes) : le
                # calque du brouillard ne refait que les points qui les lisent.
                self._soft_version += 1
                self._soft_dirty = dirty
        return self._soft

    def _soft_rows(self, a: int, b: int) -> np.ndarray:
        """Les rangees [a, b) du brouillard adouci (celui de _soften : bords
        de la planete repetes en haut et en bas, le tour du monde en
        largeur)."""
        k = np.array((0.08, 0.24, 0.36, 0.24, 0.08), dtype=np.float32)
        idx = np.clip(np.arange(a - 2, b + 2), 0, self.height - 1)
        g = self.fog[idx].astype(np.float32)
        n = b - a
        acc = np.zeros((n, self.width), dtype=np.float32)
        for i, w in enumerate(k):
            acc += w * g[i:i + n]
        g = np.pad(acc, [(0, 0), (2, 2)], mode="wrap")
        out = np.zeros_like(acc)
        for i, w in enumerate(k):
            out += w * g[:, i:i + self.width]
        return out

    def terrain_at(self, lon: float, lat: float) -> Terrain:
        """Le sol de la FORME sous un point (le survol dit ce qu'on voit, pas
        la case dessous)."""
        width, height = self.width, self.height
        xf = np.array([(lon + math.pi) * (width / (2.0 * math.pi)) - 0.5], dtype=np.float32)
        yf = np.array([(math.pi / 2.0 - lat) * ((height - 1) / math.pi)], dtype=np.float32)
        # Sa sous-case de la tuile de grain 16 : lue si la tuile est cuite,
        # sinon cuite seule (le meme nombre ; pas une tuile a chaque survol).
        tid, ntx, ly, lx = self._tile_of(xf, yf, 16)
        t = int(tid[0])
        tile = self._tiles.get((16, t % ntx, t // ntx))
        if tile is not None:
            return TERRAINS[int(tile[ly[0], lx[0]])]
        xw, yw = self._tile_points(16, t % ntx, t // ntx, ly, lx)
        code, _r, _c, _w = self._bake_codes(xw, yw)
        return TERRAINS[int(code[0])]

    def sync_fields(self, cells) -> tuple:
        """LES TERRES DES VILLAGES en surfaces : les champs vus (colonne,
        rangee, et la part qui en reste : des champs ravages palissent),
        adoucis comme le brouillard ; rend leur cle (les calques se refont
        quand elle change)."""
        key = tuple(sorted(tuple(c) for c in cells))
        if key != self._fields_key:
            grid = np.zeros((self.height, self.width), dtype=np.float32)
            for cell in key:
                col, row = cell[0], cell[1]
                if 0 <= row < self.height:
                    grid[row, col % self.width] = cell[2] if len(cell) > 2 else 1.0
            self._fields_soft = self._soften(grid)
            self._fields_key = key
            self._fields_gen += 1
        return self._fields_gen

    def _soften(self, f: np.ndarray) -> np.ndarray:
        k = np.array((0.08, 0.24, 0.36, 0.24, 0.08), dtype=np.float32)
        for axis in (0, 1):
            pad = [(0, 0), (0, 0)]
            pad[axis] = (2, 2)
            g = np.pad(f, pad, mode="wrap" if axis == 1 else "edge")
            acc = np.zeros_like(f)
            for i, w in enumerate(k):
                acc += w * (g[i:i + f.shape[0]] if axis == 0 else g[:, i:i + f.shape[1]])
            f = acc
        return f

    def _fog_geom(self, xf, yf, key=None) -> tuple:
        """Les cases et les poids de chaque point (gardes pour une vue : key)."""
        hit = self._fog_geo.get(key) if key is not None else None
        if hit is None:
            height, width = self.height, self.width
            x0 = np.floor(xf)
            y0 = np.floor(yf)
            fx = xf - x0
            fy = yf - y0
            fx = (fx * fx * (3.0 - 2.0 * fx)).astype(np.float32)
            fy = (fy * fy * (3.0 - 2.0 * fy)).astype(np.float32)
            c0 = (x0.astype(np.int64) % width).astype(np.int32)
            c1 = ((c0 + 1) % width).astype(np.int32)
            r0 = np.clip(y0.astype(np.int64), 0, height - 1).astype(np.int32)
            r1 = np.minimum(r0 + 1, height - 1).astype(np.int32)
            hit = (r0, r1, c0, c1, fx, fy)
            if key is not None:
                if len(self._fog_geo) >= 2:
                    self._fog_geo.clear()
                self._fog_geo[key] = hit
        return hit

    def _fog_geom_steps(self, xf, yf, key, chunk=None):
        """_fog_geom par morceaux de `chunk` points (un yield entre deux) :
        les memes nombres (chaque point se calcule seul)."""
        hit = self._fog_geo.get(key)
        if hit is not None or chunk is None or len(xf) <= chunk:
            return self._fog_geom(xf, yf, key)
        parts = []
        for a in range(0, len(xf), chunk):
            parts.append(self._fog_geom(xf[a:a + chunk], yf[a:a + chunk]))
            yield
        hit = tuple(np.concatenate([p[k] for p in parts]) for k in range(6))
        if len(self._fog_geo) >= 2:
            self._fog_geo.clear()
        self._fog_geo[key] = hit
        return hit

    def _fog_sample(self, hit, idx=None, grid=None) -> np.ndarray:
        """La grille (le brouillard adouci par defaut) lue aux points de hit
        (_fog_geom) ; idx : seulement ces points (indices ou tranche)."""
        r0, r1, c0, c1, fx, fy = hit if idx is None else (a[idx] for a in hit)
        f = self._soft_fog() if grid is None else grid
        top = f[r0, c0] * (1.0 - fx) + f[r0, c1] * fx
        bot = f[r1, c0] * (1.0 - fx) + f[r1, c1] * fx
        return (top * (1.0 - fy) + bot * fy).astype(np.float32)

    # --- saisons et brouillard ---------------------------------------

    def shown_seasons(self) -> tuple:
        """(les rangees de saisons, leur numero) que la carte montre : celles
        du monde entre deux semaines ; au milieu d'une semaine (season_hold),
        celles d'avant (world.spread_season remplace la liste d'une rangee,
        jamais sur place : une copie de la liste des rangees les garde)."""
        world = self.world
        held = self._shown_lines
        if held is None or (not self.season_hold and held[1] != world._season_gen):
            self._shown_lines = held = (list(world._hex_season), world._season_gen)
        return held

    def keep_seasons(self) -> None:
        """LA SEMAINE MONTREE PREND SES SAISONS (Renderer.week_shown ;
        2026-12-11, tour 8, le clignotement de couleur a la pause) : a la
        vitesse 5, les semaines se suivent sans image entre deux ; la carte ne
        les prenait qu'a une image d'entre deux semaines, et gardait au milieu
        du pas celles d'une semaine bien plus ancienne : la pause (la semaine
        defaite) montrait d'un coup celles de la semaine montree."""
        world = self.world
        held = self._shown_lines
        if held is None or held[1] != world._season_gen:
            self._shown_lines = (list(world._hex_season), world._season_gen)

    def seasons(self) -> np.ndarray:
        rows, gen = self.shown_seasons()
        if self._season_gen != gen:
            width = self.width
            old, old_rows = self._season, self._season_rows
            if all(line.count(line[0]) == width for line in rows):
                first = np.fromiter((line[0] for line in rows), np.uint8, len(rows))
                self._season = np.repeat(first[:, None], width, axis=1)
                self._season_rows = first
            else:
                self._season = np.array(rows, dtype=np.uint8)
                self._season_rows = None
            # Les rangees que cette saison a changees (la saison avance par
            # rangees entieres : world.spread_season).
            if old_rows is not None and self._season_rows is not None:
                changed = old_rows != self._season_rows
            elif old.shape == self._season.shape:
                changed = (old != self._season).any(axis=1)
            else:
                changed = np.ones(self.height, dtype=bool)
            self._season_count += 1
            self._row_gen[changed] = self._season_count
            self._season_gen = gen
        return self._season

    def season_gen(self) -> int:
        return self.shown_seasons()[1]

    def view_season_gen(self) -> int:
        """La derniere saison qui a change une rangee du fond peint (celle de
        toute la planete tant qu'aucun fond n'est peint)."""
        self.seasons()
        rows = self._base_rows
        if rows is None:
            return self._season_count
        r0, r1 = rows
        return int(self._row_gen[r0:r1 + 1].max()) if r1 >= r0 else 0

    def sync_fog(self, state) -> int:
        # 0 = inexplore, 1 = explore hors vue, 2 = en vue. Mise a jour par
        # differences : explored ne fait que grandir ; visible n'est un
        # nouvel objet que si une bande du joueur a bouge. La vue est celle
        # du joueur de cet ecran (multijoueur) ; le menu n'en a pas.
        vis = vision_of(state, state.viewer) if hasattr(state, "povs") else None
        if vis is None:
            return self.fog_gen
        fog = self.fog
        if self.fog_grow and len(vis.explored) != self._fog_known_n:
            if len(vis.explored) < self._fog_known_n:
                # Autre partie chargee sur la meme carte : on repart de zero.
                fog[:] = 0
                self._fog_known = set()
                self._fog_lit = set()
            fresh = vis.explored - self._fog_known
            if fresh:
                rows, cols = self._cells(fresh)
                seen = fog[rows, cols]
                fog[rows, cols] = np.where(seen == 0, 1, seen)
            # explored ne fait que grandir : ajouter le nouveau (pas recopier
            # tout ce qu'il a explore a chaque pas, 100 000 cases en fin de partie).
            if len(self._fog_known) + len(fresh) == len(vis.explored):
                self._fog_known.update(fresh)
            else:
                # Ce qu'on croyait connu n'est pas tout dans explored (une
                # autre vue) : repartir de la sienne.
                self._fog_known = set(vis.explored)
            self._fog_known_n = len(vis.explored)
            self._fog_lit_ref = None
            self.fog_gen += 1
        if vis.visible is not self._fog_lit_ref:
            left = self._fog_lit - vis.visible
            if left:
                rows, cols = self._cells(left)
                fog[rows, cols] = 1
            if vis.visible:
                rows, cols = self._cells(vis.visible)
                fog[rows, cols] = 2
            self._fog_lit = set(vis.visible)
            self._fog_lit_ref = vis.visible
            self.fog_gen += 1
        return self.fog_gen

    def _cells(self, hexes) -> tuple[np.ndarray, np.ndarray]:
        pairs = [axial_to_offset(h) for h in hexes]
        cols = np.fromiter((c for c, _r in pairs), np.int64, len(pairs))
        rows = np.fromiter((r for _c, r in pairs), np.int64, len(pairs))
        ok = (rows >= 0) & (rows < self.height) & (cols >= 0) & (cols < self.width)
        return rows[ok], cols[ok]

    def explored_at(self, col: int, row: int) -> bool:
        return bool(self.fog[row, col])

    # --- zones d'influence -------------------------------------------

    def _neighbors(self):
        """Pour chaque direction : la rangee du voisin (une colonne, diffusee)
        et sa colonne (int32) - peu de memoire sur une grande planete."""
        if self._nb is None:
            rows = np.arange(self.height, dtype=np.int32)[:, None]
            cols = np.arange(self.width, dtype=np.int32)[None, :]

            def half(r):
                return (r - (r & 1)) // 2

            out = []
            for dq, dr in NEIGHBOR_DELTAS:
                nr = rows + dr
                nc = ((cols + dq + half(nr) - half(rows)) % self.width).astype(np.int32)
                out.append((np.clip(nr, 0, self.height - 1), nc))
            self._nb = out
        return self._nb

    def sync_zones(self, state) -> tuple:
        """Refait le calque quand l'influence a change (une fois par mois), ou
        un lien entre peuples (un tributaire prend la couleur de son pays).
        realm_on (la carte des suzerains) : seuls les pays de plusieurs
        peuples, leurs frontieres entre pays."""
        world = self.world
        tids = sorted(state.tribes)
        # Le brouillard : les zones telles que le joueur les a vues (memory.py) ;
        # ce qu'il voit (le brouillard de sync_fog), jamais l'adresse d'un objet.
        vis = vision_of(state, state.viewer) if hasattr(state, "povs") else None
        fog_key = (vis.mem_gen, self.sync_fog(state)) if vis is not None else None
        turn = (self.turn_pick, state.tick_count // 4) if self.turn_pick else None
        ties = look._ties_key(state)[2]
        key = (getattr(world, "_influence_gen", 0), len(world._influence), tuple(tids), ties, self.realm_on, fog_key, turn)
        if key == self._zone_key:
            return key
        self._zone_key = key
        index = {tid: i for i, tid in enumerate(tids)}
        if self.turn_pick:
            # La carte des grands tournants : chaque peuple a la couleur de
            # la presence du tournant choisi chez lui (look.turning_color).
            colors = [look.turning_color(state, t, self.turn_pick) for t in tids]
        else:
            colors = [look.country_color(state, t) for t in tids]
        zone_colors = np.array(colors or [(0, 0, 0)], dtype=np.float32)
        shown = None
        realm_ix = np.zeros(max(1, len(tids)), dtype=np.int16)
        if self.realm_on:
            shown = {t for _root, m in look.great_realms(state) for t in m}
            for t, i in index.items():
                realm_ix[i] = look.realm_of(state, t)
        # La carte vivante (le peuple dominant, son influence arrondie comme
        # la memoire : une case qui sort de la vue ne change pas d'un
        # cheveu), gardee tant que l'influence et les peuples ne changent pas.
        live_key = (key[0], key[1], key[2], ties, self.realm_on)
        if self._live_key != live_key:
            owner = np.full((self.height, self.width), -1, dtype=np.int16)
            value = np.zeros((self.height, self.width), dtype=np.float32)
            lr, lc = [], []
            for (col, row), cell in world._influence.items():
                best_t, best_v = 0, 0.0
                for t, v in cell.items():
                    # Le meme peuple que influence.dominant (a egalite, le
                    # plus petit numero) : celui dont la memoire se souvient.
                    if v > best_v or (v == best_v and t < best_t):
                        best_t, best_v = t, v
                if best_v >= ZONE_MIN and best_t in index and (shown is None or best_t in shown):
                    owner[row, col] = index[best_t]
                    value[row, col] = round(best_v, 2)
                    lr.append(row)
                    lc.append(col % self.width)
            cells = self._zone_cells([lr], [lc], owner)
            self._live, self._live_key = (owner, value, cells), live_key
        owner, value, (ir, ic) = self._live
        if vis is not None and (vis.zones or vis.sites):
            seen_owner = np.full((self.height, self.width), -1, dtype=np.int16)
            seen_value = np.zeros((self.height, self.width), dtype=np.float32)
            mr, mc = [], []
            for (col, row), (t, v, *_others) in vis.zones.items():
                if v >= ZONE_MIN and t in index and (shown is None or t in shown) and 0 <= row < self.height:
                    seen_owner[row, col % self.width] = index[t]
                    seen_value[row, col % self.width] = v
                    mr.append(row)
                    mc.append(col % self.width)
            cand_r, cand_c = [mr], [mc]
            if vis.visible:
                rows, cols = self._cells(vis.visible)
                seen_owner[rows, cols] = owner[rows, cols]
                seen_value[rows, cols] = value[rows, cols]
                cand_r.append(rows)
                cand_c.append(cols)
            owner, value = seen_owner, seen_value
            # Les cases d'une zone : parmi celles dont on se souvient et
            # celles sous les yeux (pas toute la planete : np.nonzero sur un
            # grand monde coute 2 ms a chaque pas du brouillard).
            ir, ic = self._zone_cells(cand_r, cand_c, owner)
        # Seules les cases d'une zone comptent (ailleurs : ni teinte, ni bord).
        own = owner[ir, ic]
        group = own if shown is None else realm_ix[own]
        edge = np.zeros(len(ir), dtype=bool)
        half_r = (ir - (ir & 1)) // 2
        for dq, dr in NEIGHBOR_DELTAS:
            # Le voisin, comme _neighbors (la rangee bornee apres le decalage).
            nr = ir + dr
            nc = (ic + dq + (nr - (nr & 1)) // 2 - half_r) % self.width
            nb = owner[np.clip(nr, 0, self.height - 1), nc]
            if shown is None:
                edge |= nb != own
            else:
                # La frontiere d'un pays, pas celle de chacun de ses peuples.
                edge |= np.where(nb >= 0, realm_ix[np.maximum(nb, 0)], -1) != group
        strength = np.clip((value[ir, ic] - ZONE_MIN) / max(1e-6, CORE_MIN - ZONE_MIN), 0.0, 1.0)
        if self.turn_pick:
            inner, zone_edge = 0.5 + 0.12 * strength, 0.75
        elif shown is None:
            inner, zone_edge = 0.08 + 0.12 * strength, 0.36
        else:
            inner, zone_edge = 0.45 + 0.15 * strength, 0.8
        inner = inner.astype(np.float32)
        seen = (ir, ic, own, group, edge, inner, zone_edge, zone_colors)
        old = self._zone_seen
        if old is not None and old[6] == zone_edge and all(np.array_equal(a, b) for a, b in zip(old[:6], seen[:6])) and np.array_equal(old[7], zone_colors):
            # Les memes zones (le brouillard a bouge, pas elles) : rien a refaire.
            return key
        self._zone_seen = seen
        self.zone_gen += 1
        self.zone_colors = zone_colors
        self.zone_edge = zone_edge
        self.zone_owner = owner
        alpha = np.zeros((self.height, self.width), dtype=np.float32)
        alpha[ir, ic] = np.where(edge, np.float32(zone_edge), inner)
        self.zone_alpha = alpha
        zi = np.zeros((self.height, self.width), dtype=np.float32)
        zi[ir, ic] = inner
        self.zone_inner = zi
        if shown is None:
            self.zone_group = owner
        else:
            zg = np.full((self.height, self.width), -1, dtype=np.int16)
            zg[ir, ic] = group
            self.zone_group = zg
        self.zone_rows = np.unique(ir)
        return key

    def _zone_cells(self, rows: list, cols: list, owner: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Les cases d'une zone (owner >= 0) parmi ces candidates (des
        listes de rangees et de colonnes), sans doublon, dans l'ordre de
        np.nonzero (rangee par rangee) : le meme resultat que
        np.nonzero(owner >= 0) quand toute case d'une zone est candidate."""
        r = np.concatenate([np.asarray(x, dtype=np.int64) for x in rows])
        c = np.concatenate([np.asarray(x, dtype=np.int64) for x in cols])
        flat = np.unique(r * self.width + c)
        r, c = flat // self.width, flat % self.width
        keep = owner[r, c] >= 0
        return r[keep], c[keep]

    def zone_key(self) -> tuple:
        """Ce qui change le calque des zones : le mode de carte et les zones
        vues elles-memes (zone_gen), jamais le brouillard seul."""
        return (self.zones_on, self.realm_on, self.turn_pick, self.zone_gen, self.res_on, self.trade_on, self.res_hidden)

    def _resources(self):
        if self._res_color is None or self._res_key != self.res_hidden:
            world = self.world
            self._res_key = self.res_hidden
            color = np.zeros((self.height, self.width, 3), dtype=np.float32)
            best = np.zeros((self.height, self.width), dtype=np.float32)
            for name in NAMES:
                layer = world.resources.get(name)
                if not layer or name in self.res_hidden:
                    continue
                v = np.frombuffer(layer, dtype=np.uint8).reshape(self.height, self.width) / np.float32(255.0)
                win = (v > best) & (v >= 0.15)
                color[win] = COLORS[name]
                best = np.where(win, v, best)
            self._res_color = color
            self._res_alpha = np.where(best >= 0.15, 0.25 + 0.55 * best, 0.0).astype(np.float32)
        return self._res_color, self._res_alpha

    # --- couleurs ----------------------------------------------------

    def _colors(self, rows, cols) -> tuple[np.ndarray, np.ndarray]:
        base = _PALETTE[self.seasons()[rows, cols], self.terr[rows, cols]]
        size = self.river_size[rows, cols]
        if size.any():
            a = RIVER_TINT[size][:, None]
            base = base * (1.0 - a) + RIVER_COLOR * a
        if self.trade_on:
            grey = base.mean(axis=-1, keepdims=True)
            base = (base * 0.35 + grey * 0.65) * 0.55
        elif self.res_on and self.world.resources:
            color, alpha = self._resources()
            a = alpha[rows, cols][:, None]
            # Le terrain assombri dessous, la ressource par-dessus.
            base = base * (0.55 * (1.0 - a)) + color[rows, cols] * a
        elif self.zones_on:
            owner = self.zone_owner[rows, cols]
            mine = owner >= 0
            if self.realm_on or self.turn_pick:
                # Carte politique : le terrain en gris, les pays par-dessus.
                grey = base.mean(axis=-1, keepdims=True)
                base = (base * 0.3 + grey * 0.7) * 0.75
            if mine.any():
                a = self.zone_alpha[rows, cols][mine][:, None]
                tint = self.zone_colors[owner[mine]]
                base = base.copy()
                base[mine] = base[mine] * (1.0 - a) + tint * a
        return base, self.fog[rows, cols]

    # --- loin : lancer de rayons -------------------------------------

    def cells_at(self, lon: np.ndarray, lat: np.ndarray):
        """Case sous chaque point (lon, lat) : meme regle que
        globe.lonlat_to_colrow (le clic), en bloc."""
        width, height = self.width, self.height
        xf = (lon + math.pi) * (width / (2.0 * math.pi)) - 0.5
        yf = (math.pi / 2.0 - lat) * ((height - 1) / math.pi)
        # Le terrain sans nid d'abeille (globe.warp) : le meme que le clic.
        dx, dy = globe.warp(xf, yf, width, np.sin, np.sqrt, np.minimum)
        xf = xf + dx
        yf = yf + dy
        r0 = np.clip(np.floor(yf), 0, height - 1).astype(np.int64)
        r1 = np.minimum(r0 + 1, height - 1)
        best_c = None
        best_r = r0
        best_d = None
        for rr in (r0, r1):
            shift = np.where(rr & 1, HEX_ROW_SHIFT, -HEX_ROW_SHIFT)
            cc = np.floor(xf - shift + 0.5)
            dx = xf - (cc + shift)
            dy = (yf - rr) * HEX_ROW_SQUASH
            d = dx * dx + dy * dy
            cc = cc.astype(np.int64) % width
            if best_d is None:
                best_c, best_d = cc, d
            else:
                closer = d < best_d
                best_c = np.where(closer, cc, best_c)
                best_r = np.where(closer, rr, best_r)
        return best_r, best_c

    def _ray_rows(self, x0, y0, nx, ra, rb, step, cx, cy, focal, dist):
        """Les rayons des rangees [ra, rb) de la grille de la vue qui touchent
        la planete : (indices dans la grille, point touche x, y, z). Les
        memes nombres, point par point, quel que soit le decoupage."""
        px = x0 + (np.arange(nx, dtype=np.float64) + 0.5) * step
        py = y0 + (np.arange(ra, rb, dtype=np.float64) + 0.5) * step
        lx, ly = np.meshgrid((px - cx) / focal, (cy - py) / focal, indexing="xy")
        inv = 1.0 / np.sqrt(lx * lx + ly * ly + 1.0)
        lx, ly, lz = lx * inv, ly * inv, -inv
        b = 2.0 * dist * lz
        disc = b * b - 4.0 * (dist * dist - 1.0)
        hit = disc >= 0.0
        root = np.sqrt(np.where(hit, disc, 0.0))
        t1 = (-b - root) / 2.0
        t2 = (-b + root) / 2.0
        t = np.where(t1 > 1e-4, t1, t2)
        hit &= t > 1e-4
        flat = np.nonzero(hit.ravel())[0]
        t = t.ravel()[flat]
        return (
            (flat + ra * nx).astype(np.int32),
            (lx.ravel()[flat] * t).astype(np.float32),
            (ly.ravel()[flat] * t).astype(np.float32),
            (dist + lz.ravel()[flat] * t).astype(np.float32),
        )

    def _view_steps(self, yaw, pitch, roll, cx, cy, focal, dist, clip: pygame.Rect, samples, chunk=None, keep=True, rays_kept=True):
        """Les points de la vue (ou la sphere est vue a l'ecran, leurs
        longitude, latitude et eclairage), par morceaux de `chunk` points (un
        yield entre deux ; None : d'une traite) : les memes nombres en morceaux
        qu'en une fois. Les rayons ne dependent que du
        zoom (gardes : un glisser les retrouve) ; keep : la vue est gardee
        (pas celle de la camera qui bouge, neuve a chaque image) ; rays_kept :
        les rayons aussi (pas ceux des trous de l'image qui suit la main, un
        cadre neuf a chaque image : ils chasseraient ceux qui resservent)."""
        limb = focal / math.sqrt(max(1e-4, dist * dist - 1.0))
        x0 = max(clip.left, int(cx - limb) - 1)
        x1 = min(clip.right, int(cx + limb) + 2)
        y0 = max(clip.top, int(cy - limb) - 1)
        y1 = min(clip.bottom, int(cy + limb) + 2)
        if x1 <= x0 or y1 <= y0:
            return None
        area = (x1 - x0) * (y1 - y0)
        step = max(1, math.ceil(math.sqrt(area / samples)))
        nx = -(-(x1 - x0) // step)
        ny = -(-(y1 - y0) // step)
        vkey = (x0, y0, nx, ny, step, cx, cy, focal, dist, yaw, pitch, roll)
        hit = self._views.get(vkey)
        if hit is not None:
            return hit
        rkey = vkey[:9]
        rays = self._rays.get(rkey)
        if rays is None:
            rows = ny if chunk is None else max(1, chunk // max(1, nx))
            if rows >= ny:
                rays = self._ray_rows(x0, y0, nx, 0, ny, step, cx, cy, focal, dist)
                if chunk is not None:
                    yield
            else:
                # Par bandes, posees bout a bout dans des tableaux faits
                # d'avance (pas de grande copie d'un coup a la fin).
                full = (np.empty(nx * ny, dtype=np.int32),) + tuple(np.empty(nx * ny, dtype=np.float32) for _ in range(3))
                k = 0
                for ra in range(0, ny, rows):
                    part = self._ray_rows(x0, y0, nx, ra, min(ny, ra + rows), step, cx, cy, focal, dist)
                    m = len(part[0])
                    for dst, src in zip(full, part):
                        dst[k:k + m] = src
                    k += m
                    yield
                rays = tuple(a[:k] for a in full)
            if rays_kept:
                # Quatre jeux : le fond net et le rapide, les calques net et rapide.
                _remember(self._rays, rkey, rays, 4)
        flat, hx, hy, hz = rays
        cp, sp = np.float32(math.cos(pitch)), np.float32(math.sin(pitch))
        cr, sr = np.float32(math.cos(roll)), np.float32(math.sin(roll))
        cyw, syw = np.float32(math.cos(yaw)), np.float32(math.sin(yaw))
        n = len(flat)
        size = max(1, n if chunk is None else chunk)
        lon = np.empty(n, dtype=np.float32)
        lat = np.empty(n, dtype=np.float32)
        for a in range(0, max(1, n), size):
            b = a + size
            hy_, hz_, hx_ = hy[a:b], hz[a:b], hx[a:b]
            if roll:
                # Le roulis de la camera defait d'abord (globe.inverse_rotate).
                hx_, hy_ = hx_ * cr + hy_ * sr, -hx_ * sr + hy_ * cr
            y1r = hy_ * cp + hz_ * sp
            z1 = -hy_ * sp + hz_ * cp
            x2 = hx_ * cyw - z1 * syw
            z2 = hx_ * syw + z1 * cyw
            lon[a:b] = np.arctan2(x2, z2)
            lat[a:b] = np.arcsin(np.clip(y1r, -1.0, 1.0))
            if chunk is not None:
                yield
        out = (x0, y0, nx, ny, step, flat, lon, lat, hz)
        if keep:
            _remember(self._views, vkey, out, 2)
        return out

    def _xy(self, lon, lat):
        width, height = self.width, self.height
        xf = (lon + np.float32(math.pi)) * np.float32(width / (2.0 * math.pi)) - np.float32(0.5)
        yf = (np.float32(math.pi / 2.0) - lat) * np.float32((height - 1) / math.pi)
        return xf, yf

    def base_key(self) -> tuple:
        """Ce qui change le FOND (les sols et leurs couleurs) en dehors de la
        vue : la saison DES RANGEES QU'IL MONTRE (view_season_gen : une
        saison qui avance ailleurs sur la planete ne le repeint pas), le mode
        de carte."""
        return (self.view_season_gen(), *self.mode_key())

    def mode_key(self) -> tuple:
        """Le mode de carte : ce qui change les couleurs du sol partout."""
        return (self.trade_on, self.res_on, self.res_hidden, self.realm_on, bool(self.turn_pick), self.zones_on)

    def _ground(self, rows, cols, base):
        """Le mode de carte sur les couleurs du sol (commerce, ressources,
        carte politique) ; le brouillard et les zones sont des calques."""
        if self.trade_on:
            grey = base.mean(axis=-1, keepdims=True)
            return (base * 0.35 + grey * 0.65) * 0.55
        if self.res_on and self.world.resources:
            color, alpha = self._resources()
            a = alpha[rows, cols][:, None]
            return base * (0.55 * (1.0 - a)) + color[rows, cols] * a
        if self.zones_on and (self.realm_on or self.turn_pick):
            grey = base.mean(axis=-1, keepdims=True)
            return (base * 0.3 + grey * 0.7) * 0.75
        return base

    def _ground_colors(self, season, code, tint, nr, nc, lit) -> np.ndarray:
        """Les couleurs du sol de chaque point (la saison, le sol, la
        riviere de loin, le mode de carte, l'eclairage), en octets."""
        idx = season.astype(np.intp) * _PALETTE.shape[1]
        idx += code
        base = _PALETTE_FLAT.take(idx, axis=0)
        if tint is not None and tint.any():
            # Une case sans riviere garde sa couleur au bit pres (a = 0).
            a = RIVER_TINT[tint][:, None]
            base = base * (1.0 - a) + RIVER_COLOR * a
        base = self._ground(nr, nc, base)
        # Sur place (base est toujours un tableau neuf) : les memes nombres
        # que min(255, floor(base * lit)), sans tableaux intermediaires.
        if np.result_type(base.dtype, lit.dtype) == base.dtype:
            np.multiply(base, lit[:, None], out=base)
        else:
            base = base * lit[:, None]
        np.floor(base, out=base)
        np.minimum(base, 255.0, out=base)
        return base.astype(np.uint8)

    def texture_steps(
        self, state, yaw, pitch, roll, cx, cy, focal, dist, clip: pygame.Rect, samples=FINE_SAMPLES,
        chunk=None, first=None, show=False,
    ):
        """Le fond net (les sols eclaires) PAR MORCEAUX (L'IMAGE QUI S'AFFINE,
        2026-12-02) : environ
        `chunk` points par pas (None : d'une traite), par bandes de rangees
        de l'ecran, de la rangee `first` (la souris) vers les bords. show :
        chaque bande faite se rend (sa surface, sa position, son rectangle a
        l'ecran) pour etre montree aussitot. Les memoires du fond (les sols de
        la vue, l'image, ses saisons) ne changent qu'a la fin : un calcul
        abandonne en route ne laisse rien a moitie fait. Les memes nombres,
        point par point, qu'en une fois."""
        view = yield from self._view_steps(yaw, pitch, roll, cx, cy, focal, dist, clip, samples, chunk)
        if view is None:
            return None
        x0, y0, nx, ny, step, flat, lon, lat, hz = view
        n = len(flat)
        if not n:
            img = np.empty((ny * nx, 3), dtype=np.uint8)
            img[:] = _KEY
            return self._texture_surface(img, x0, y0, nx, ny, step)
        px = hex_screen_px(self.world, focal, dist)
        far = px < SHAPE_MIN_PX
        level = 0
        if not far:
            level = next((k for k in TILE_GRAINS if px / k <= TILE_PX), TILE_GRAINS[-1])
        # Les sols de cette vue, gardes (de pres comme de loin) : une
        # saison qui avance, un mode de carte ne refont que les couleurs.
        vkey = (x0, y0, nx, ny, step, yaw, pitch, roll, cx, cy, focal, dist, level)
        gkey = (vkey, self.trade_on, self.res_on, self.res_hidden, self.realm_on, bool(self.turn_pick), self.zones_on)
        known = self._codes_key == vkey
        if known:
            code, nr, nc, tint, lit = self._codes
        else:
            code = np.empty(n, dtype=np.uint8)
            nr = np.empty(n, dtype=np.int32)
            nc = np.empty(n, dtype=np.int32)
            tint = np.empty(n, dtype=np.uint8) if far else None
            lit = np.empty(n, dtype=np.float32)
        sel = None
        if known and self._img_key == gkey:
            # La meme vue, le meme mode : seuls les points dont la
            # saison a change sont recolores (aucun : l'image d'avant).
            season = self.seasons()[nr, nc]
            sel = np.nonzero(season != self._img_season)[0]
            if not len(sel) and self._surf is not None:
                return self._surf, (x0, y0)
            img = self._img if chunk is None else self._img.copy()
        else:
            season = np.empty(n, dtype=np.uint8)
            img = np.empty((ny * nx, 3), dtype=np.uint8)
            if chunk is None:
                img[:] = _KEY
        fill = sel is None and chunk is not None
        rows = ny if chunk is None else max(1, chunk // max(1, nx))
        count = -(-ny // rows)
        first_band = None if first is None else int((first - y0) // step) // rows
        height, width = self.height, self.width
        for k in band_order(count, first_band):
            ra, rb = k * rows, min(ny, (k + 1) * rows)
            if fill:
                # Par morceaux : le fond de chaque bande avec elle (les
                # bandes couvrent toutes les rangees, une fois chacune).
                img[ra * nx:rb * nx] = _KEY
            # Les bornes au type des indices : sinon numpy convertit les deux
            # millions d'indices a chaque bande (4 ms chacune).
            i0, i1 = (int(v) for v in np.searchsorted(flat, np.array((ra * nx, rb * nx), dtype=flat.dtype)))
            if i1 <= i0:
                continue
            part = slice(i0, i1)
            if not known:
                if far:
                    # De tres loin : la case la plus proche (une case < un
                    # pixel), teintee de ses rivieres.
                    rr, cc = self.cells_at(lon[part], lat[part])
                    code[part] = self.terr[rr, cc]
                    nr[part], nc[part] = rr, cc
                    tint[part] = self.river_size[rr, cc]
                else:
                    xf, yf = self._xy(lon[part], lat[part])
                    for a in range(0, i1 - i0, SHAPE_CHUNK):
                        b = a + SHAPE_CHUNK
                        got, _o, _a = yield from self._lookup_steps(xf[a:b], yf[a:b], level, False)
                        at = slice(i0 + a, i0 + a + len(got))
                        code[at] = got
                        nr[at] = np.clip(np.rint(yf[a:b]).astype(np.int32), 0, height - 1)
                        nc[at] = np.rint(xf[a:b]).astype(np.int32) % width
                lit[part] = np.float32(0.34) + np.float32(0.66) * np.clip(hz[part], 0.0, 1.0)
            if sel is None:
                pts = part
                season[part] = self.seasons()[nr[part], nc[part]]
            else:
                pts = sel[np.searchsorted(sel, i0):np.searchsorted(sel, i1)]
                if not len(pts):
                    continue
            img[flat[pts]] = self._ground_colors(
                season[pts], code[pts], None if tint is None else tint[pts], nr[pts], nc[pts], lit[pts]
            )
            if chunk is not None:
                yield self._band_surface(img, x0, y0, nx, ra, rb, step) if show else None
        if chunk is not None:
            # L'image entiere se fait a part (quelques millisecondes).
            yield None
        if not known:
            self._codes = (code, nr, nc, tint, lit)
            self._codes_key = vkey
            # Les rangees que montre ce fond (view_season_gen).
            self._base_rows = (int(nr.min()), int(nr.max()))
        self._img, self._img_season, self._img_key = img, season, gkey
        return self._texture_surface(img, x0, y0, nx, ny, step)

    def _texture_surface(self, img, x0, y0, nx, ny, step):
        surf = pygame.Surface((nx, ny))
        pygame.surfarray.blit_array(surf, img.reshape(ny, nx, 3).transpose(1, 0, 2))
        surf.set_colorkey(_KEY)
        if step > 1:
            surf = pygame.transform.scale(surf, (nx * step, ny * step))
        self._surf = surf
        return surf, (x0, y0)

    def _band_surface(self, img, x0, y0, nx, ra, rb, step):
        """Une bande de rangees de l'image du fond : (surface, position,
        rectangle a l'ecran)."""
        part = img[ra * nx:rb * nx].reshape(rb - ra, nx, 3)
        surf = pygame.Surface((nx, rb - ra))
        pygame.surfarray.blit_array(surf, part.transpose(1, 0, 2))
        surf.set_colorkey(_KEY)
        if step > 1:
            surf = pygame.transform.scale(surf, (nx * step, (rb - ra) * step))
        pos = (x0, y0 + ra * step)
        return surf, pos, pygame.Rect(pos, surf.get_size())

    @staticmethod
    def _fog_shade(fog) -> np.ndarray:
        """Le brouillard (0 a 2) en multiplicateur (0 a 1) : jamais vu,
        vu autrefois, sous les yeux."""
        seen = np.clip(fog - 1.0, 0.0, 1.0)
        known = np.clip((fog - 0.35) / 0.3, 0.0, 1.0)
        return known * (np.float32(0.55) + np.float32(0.45) * seen)

    def fog_steps(self, state, yaw, pitch, roll, cx, cy, focal, dist, clip: pygame.Rect, samples=OVERLAY_SAMPLES, chunk=None):
        """Le calque du brouillard, par morceaux de `chunk` points (None :
        d'une traite).
        Le flou du brouillard est fige au debut (un brouillard qui change en
        route se rattrape a l'image suivante, par ses seules rangees)."""
        self.sync_fog(state)
        view = yield from self._view_steps(yaw, pitch, roll, cx, cy, focal, dist, clip, samples, chunk)
        if view is None:
            return None
        x0, y0, nx, ny, step, flat, lon, lat, hz = view
        vkey = (x0, y0, nx, ny, step, yaw, pitch, roll, cx, cy, focal, dist)
        soft = self._soft_fog()
        version = self._soft_version
        cache = self._fog_cache
        if cache is not None and cache[0] == vkey and cache[1] == version:
            # Le flou n'a pas change sous cette vue : le meme calque.
            return cache[3], (x0, y0)
        if cache is not None and cache[0] == vkey and cache[1] == version - 1 and self._soft_dirty is not None:
            # La meme vue, quelques rangees du flou refaites (une bande qui
            # marche) : seuls les points qui les lisent se refont.
            sel = self._fog_points(vkey, self._soft_dirty)
            if sel is not None and not len(sel):
                # Les rangees refaites sont hors de la vue.
                self._fog_cache = (vkey, version, cache[2], cache[3])
                return cache[3], (x0, y0)
            fog_img = cache[2] if sel is not None else np.full((ny * nx, 3), 255, dtype=np.uint8)
            if sel is not None and chunk is not None:
                fog_img = fog_img.copy()
        else:
            fog_img = np.full((ny * nx, 3), 255, dtype=np.uint8)
            sel = None
        if chunk is not None:
            soft = soft.copy()
        n = len(flat) if sel is None else len(sel)
        if n:
            xf, yf = self._xy(lon, lat)
            geom = yield from self._fog_geom_steps(xf, yf, vkey, chunk)
            size = max(1, n if chunk is None else chunk)
            for a in range(0, n, size):
                part = slice(a, a + size) if sel is None else sel[a:a + size]
                fog = self._fog_sample(geom, None if size >= n and sel is None else part, soft)
                m = self._fog_shade(fog)
                fog_img[flat[part]] = np.clip(m * 255.0, 0, 255).astype(np.uint8)[:, None]
                if chunk is not None:
                    yield
        fog_surf = pygame.Surface((nx, ny))
        pygame.surfarray.blit_array(fog_surf, fog_img.reshape(ny, nx, 3).transpose(1, 0, 2))
        if step > 1:
            fog_surf = pygame.transform.smoothscale(fog_surf, (nx * step, ny * step))
        self._fog_cache = (vkey, version, fog_img, fog_surf)
        return fog_surf, (x0, y0)

    def _fog_points(self, vkey, dirty) -> np.ndarray:
        """Les points de la vue dont le brouillard lit une des rangees
        refaites (dirty : [(a, b)] ; un point lit ses rangees r0 et r0 + 1) ;
        None si la vue n'a plus ses indices (tout refaire)."""
        hit = self._fog_rows.get(vkey)
        if hit is None:
            geo = self._fog_geo.get(vkey)
            if geo is None:
                return None
            r0 = geo[0]
            order = np.argsort(r0, kind="stable").astype(np.int32)
            hit = (order, r0[order])
            if len(self._fog_rows) >= 2:
                self._fog_rows.clear()
            self._fog_rows[vkey] = hit
        order, rows = hit
        parts = [order[np.searchsorted(rows, a - 1):np.searchsorted(rows, b)] for a, b in dirty]
        return np.sort(np.concatenate(parts)) if parts else np.zeros(0, dtype=np.int32)

    def _zones_into(self, zone_img, at, xf, yf, lit, fa, own, alpha):
        """Les terres des villages puis les zones de ces points, posees dans
        zone_img (RGBA) aux places `at` (les memes calculs, point par point,
        pour le calque net et pour l'image de la camera qui bouge)."""
        if fa is not None:
            on = fa > 0.01
            if on.any():
                # Les terres des villages : un aplat dore, sillonne, aux bords doux.
                furrow = np.float32(0.82) + np.float32(0.18) * np.sin(xf[on] * np.float32(2.0 * math.pi * 2.5) + yf[on] * np.float32(4.0))
                color = np.array(FIELD_COLOR, dtype=np.float32)[None, :] * (lit[on] * furrow)[:, None]
                sel = at[on]
                zone_img[sel, :3] = np.clip(color, 0, 255).astype(np.uint8)
                zone_img[sel, 3] = (fa[on] * FIELD_ALPHA * 255.0).astype(np.uint8)
        if own is not None:
            mine = own >= 0
            if mine.any():
                color = self.zone_colors[own[mine]] * lit[mine][:, None]
                sel = at[mine]
                # La zone par-dessus les champs (composition alpha).
                az = alpha[mine].astype(np.float32)[:, None] / 255.0
                af = zone_img[sel, 3].astype(np.float32)[:, None] / 255.0
                under = zone_img[sel, :3].astype(np.float32)
                a = az + af * (1.0 - az)
                rgb = (color * az + under * af * (1.0 - az)) / np.maximum(a, 1e-6)
                zone_img[sel, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
                zone_img[sel, 3] = np.clip(a[:, 0] * 255.0, 0, 255).astype(np.uint8)
        return zone_img

    def prefetch_steps(self, yaw, pitch, roll, cx, cy, focal, dist, clip: pygame.Rect, quick_step: int):
        """LES TUILES AUTOUR DE LA VUE (2026-12-02), cuites d'avance au repos
        (un generateur : un yield entre deux tranches) : celles de l'ecran
        agrandi de PREFETCH_MARGIN de chaque cote, les plus proches d'abord -
        les sols et les zones au grain de l'image rapide (les trous d'un geste,
        quick_step : leur pas), puis a celui de l'image nette. Un geste vers
        elles trouve tout cuit : ses trous sont nets plus vite, sa reference
        se refait plus vite. Les memes nombres que cuites a la demande ; les
        tuiles deja cuites de cette zone sont rafraichies dans la memoire (la
        plus ancienne part : jamais celles de la vue)."""
        px = hex_screen_px(self.world, focal, dist)
        if px < SHAPE_MIN_PX:
            return
        mx, my = clip.width * PREFETCH_MARGIN, clip.height * PREFETCH_MARGIN
        gx = np.arange(clip.left - mx, clip.right + mx, PREFETCH_GRID, dtype=np.float64)
        gy = np.arange(clip.top - my, clip.bottom + my, PREFETCH_GRID, dtype=np.float64)
        X, Y = np.meshgrid(gx, gy)
        hit, wx, wy, wz, _hz = _world_under(X, Y, (yaw, pitch, roll, cx, cy, focal, dist))
        if not hit.any():
            return
        lon = np.arctan2(wx[hit], wz[hit]).astype(np.float32)
        lat = np.arcsin(np.clip(wy[hit], -1.0, 1.0)).astype(np.float32)
        xf, yf = self._xy(lon, lat)
        near = np.hypot(X[hit] - clip.centerx, Y[hit] - clip.centery)
        area = clip.width * clip.height
        quick = next((k for k in TILE_GRAINS if px / k <= max(TILE_PX_FAST, quick_step * 0.8)), TILE_GRAINS[-1])
        sharp = next((k for k in TILE_GRAINS if px / k <= TILE_PX), TILE_GRAINS[-1])
        zone = self._zone_level(px, max(1, math.ceil(math.sqrt(area / OVERLAY_SAMPLES))))
        jobs = [(quick, False), (quick, True), (sharp, False), (zone, True)]
        if not self.zones_on:
            jobs = [j for j in jobs if not j[1]]
        baked = 0
        for level, zones in jobs:
            tid, ntx, _ly, _lx = self._tile_of(xf, yf, level)
            # Chaque tuile une fois, la plus proche du centre de l'ecran d'abord.
            order = np.lexsort((tid, near))
            tid = tid[order]
            _u, first = np.unique(tid, return_index=True)
            cache = self._zone_tiles if zones else self._tiles
            todo = []
            for t in tid[np.sort(first)].tolist():
                key = (level, t % ntx, t // ntx)
                hit = cache.get(key)
                if hit is not None:
                    cache[key] = cache.pop(key)
                if hit is None or (zones and (hit[0] != self.zone_gen or hit[4] is not None)):
                    todo.append(key)
            yield
            for key in todo:
                if baked >= TILE_CACHE // 3:
                    return
                if zones:
                    hit = self._zone_tiles.get(key)
                    if hit is None:
                        yield from self._zone_tile_steps(*key)
                    else:
                        # Une tuile en partie cuite (l'image rapide), ou d'une
                        # autre generation : le reste par tranches de rangees.
                        for r0 in range(0, TILE_SUB, TILE_SLICE):
                            sy = np.repeat(np.arange(r0, min(TILE_SUB, r0 + TILE_SLICE)), TILE_SUB)
                            sx = np.tile(np.arange(TILE_SUB), len(sy) // TILE_SUB)
                            self._zone_tile(*key, sy, sx)
                            yield
                elif key not in self._tiles:
                    yield from self._tile_steps(*key)
                baked += 1
                yield

    def _zone_level(self, px: float, step: int) -> int:
        """Le grain des zones : celui de l'image (une sous-case par point du
        calque, ou un peu moins)."""
        return next((k for k in TILE_GRAINS if px / k <= step * 0.8), TILE_GRAINS[-1])

    def zone_steps(self, state, yaw, pitch, roll, cx, cy, focal, dist, clip: pygame.Rect, samples=OVERLAY_SAMPLES, chunk=None):
        """Le calque des zones d'influence et des champs, par morceaux de
        `chunk` points (None : d'une traite) ;
        les memes nombres, point par point."""
        view = yield from self._view_steps(yaw, pitch, roll, cx, cy, focal, dist, clip, samples, chunk)
        if view is None:
            return None
        x0, y0, nx, ny, step, flat, lon, lat, hz = view
        zone_img = None
        n = len(flat)
        if n:
            xf, yf = self._xy(lon, lat)
            vkey = (x0, y0, nx, ny, step, yaw, pitch, roll, cx, cy, focal, dist)
            lit = np.float32(0.34) + np.float32(0.66) * np.clip(hz, 0.0, 1.0)
            size = max(1, n if chunk is None else chunk)
            fa = None
            if self._fields_soft is not None and self._fields_key:
                fields = self._fields_soft
                geom = yield from self._fog_geom_steps(xf, yf, vkey, chunk)
                fa = np.empty(n, dtype=np.float32)
                for a in range(0, n, size):
                    part = slice(a, a + size)
                    fv = self._fog_sample(geom, None if size >= n else part, fields)
                    fa[part] = np.clip((fv - 0.22) / 0.3, 0.0, 1.0)
                    if chunk is not None:
                        yield
            own = alpha = None
            plain = self.zones_on and not self.trade_on and not (self.res_on and self.world.resources)
            if plain:
                px = hex_screen_px(self.world, focal, dist)
                if px < SHAPE_MIN_PX:
                    rows, cols = yield from self._cells_of_view_steps(lon, lat, vkey, chunk)
                    own = self.zone_owner[rows, cols]
                    alpha = (self.zone_alpha[rows, cols] * 255.0).astype(np.uint8)
                elif chunk is None:
                    level = self._zone_level(px, step)
                    _c, own, alpha = yield from self._lookup_steps(xf, yf, level, True, (vkey, level))
                else:
                    # Par morceaux de `chunk` points (le tri des points par
                    # tuile de tout l'ecran couterait 30 ms d'un bloc). La
                    # cle dit le debut ET la taille du morceau : la meme vue
                    # se fait aussi en morceaux plus gros (l'image nette).
                    level = self._zone_level(px, step)
                    own = np.empty(n, dtype=np.int16)
                    alpha = np.empty(n, dtype=np.uint8)
                    for a in range(0, n, size):
                        part = slice(a, a + size)
                        _c, own[part], alpha[part] = yield from self._lookup_steps(xf[part], yf[part], level, True, (vkey, level, a, size))
            if fa is not None or own is not None:
                for a in range(0, n, size):
                    part = slice(a, a + size)
                    if zone_img is None:
                        has = (fa is not None and (fa[part] > 0.01).any()) or (own is not None and (own[part] >= 0).any())
                        if has:
                            zone_img = np.zeros((ny * nx, 4), dtype=np.uint8)
                    if zone_img is not None:
                        self._zones_into(
                            zone_img, flat[part], xf[part], yf[part], lit[part],
                            None if fa is None else fa[part], None if own is None else own[part],
                            None if alpha is None else alpha[part],
                        )
                    if chunk is not None:
                        yield
        zone_surf = None
        if zone_img is not None:
            zone_surf = pygame.Surface((nx, ny), pygame.SRCALPHA)
            zi = zone_img.reshape(ny, nx, 4).transpose(1, 0, 2)
            pygame.surfarray.blit_array(zone_surf, zi[..., :3])
            pygame.surfarray.pixels_alpha(zone_surf)[...] = zi[..., 3]
            if step > 1:
                zone_surf = pygame.transform.smoothscale(zone_surf, (nx * step, ny * step))
        return zone_surf, (x0, y0)

    def _cells_of_view_steps(self, lon, lat, key, chunk=None):
        hit = self._view_cells.get(key)
        if hit is None:
            n = len(lon)
            size = max(1, n if chunk is None else chunk)
            parts = []
            for a in range(0, max(1, n), size):
                parts.append(self.cells_at(lon[a:a + size], lat[a:a + size]))
                if chunk is not None and a + size < n:
                    yield
            hit = parts[0] if len(parts) == 1 else (np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]))
            if len(self._view_cells) >= 2:
                self._view_cells.clear()
            self._view_cells[key] = hit
        return hit

    def quick_view(self, state, yaw, pitch, roll, cx, cy, focal, dist, clip: pygame.Rect, samples=QUICK_SAMPLES, hole=False):
        """L'IMAGE DE LA CAMERA QUI BOUGE (2026-12-02) : le sol, les terres
        des villages, les zones et le brouillard calcules sur peu de points
        (QUICK_SAMPLES : environ 15 ms a 1920 x 1080), melanges ici, adoucis
        d'un point (leurs bords ne font pas d'escalier), puis agrandis EN
        DOUCEUR (bilineaire : un leger flou, jamais de gros pixels). Une
        surface (transparente hors de la planete)
        et sa position, ou None. Rien n'est garde : la vue change a chaque
        image ; l'image nette se refait par morceaux quand elle s'arrete.
        hole : un trou de l'image qui suit la main (ses rayons ne sont pas
        gardes, son image agrandie non plus)."""
        self.sync_fog(state)
        view = finish(self._view_steps(yaw, pitch, roll, cx, cy, focal, dist, clip, samples, keep=False, rays_kept=not hole))
        if view is None:
            return None
        x0, y0, nx, ny, step, flat, lon, lat, hz = view
        n = len(flat)
        # Dans l'ordre des octets de l'ecran (bleu, vert, rouge, opacite) :
        # une image a un autre ordre se pose 30 fois plus lentement.
        bgra = np.empty((ny * nx, 4), dtype=np.uint8)
        bgra[:, :3] = FOG_UNEXPLORED[::-1]
        bgra[:, 3] = 0
        if n:
            px = hex_screen_px(self.world, focal, dist)
            lit = np.float32(0.34) + np.float32(0.66) * np.clip(hz, 0.0, 1.0)
            xf, yf = self._xy(lon, lat)
            zones = self.zones_on and not self.trade_on and not (self.res_on and self.world.resources)
            own = alpha = None
            if px < SHAPE_MIN_PX:
                nr, nc = self.cells_at(lon, lat)
                code = self.terr[nr, nc]
                tint = self.river_size[nr, nc]
                if zones:
                    own = self.zone_owner[nr, nc]
                    alpha = (self.zone_alpha[nr, nc] * 255.0).astype(np.uint8)
            else:
                # Un grain d'environ un point de l'image, le meme pour le sol
                # et les zones.
                level = next((k for k in TILE_GRAINS if px / k <= max(TILE_PX_FAST, step * 0.8)), TILE_GRAINS[-1])
                nr = np.clip(np.rint(yf).astype(np.int32), 0, self.height - 1)
                nc = np.rint(xf).astype(np.int32) % self.width
                code = self._quick_codes(xf, yf, level, nr, nc)
                tint = None
                if zones:
                    own = np.full(n, -1, dtype=np.int16)
                    alpha = np.zeros(n, dtype=np.uint8)
                    deadline = self._deadline()
                    for a, b, idx, ly, lx in self._groups(xf, yf, level):
                        hit = self._zone_tiles.get((level, a, b))
                        if (hit is None or hit[0] != self.zone_gen or hit[4] is not None) and time.perf_counter() >= deadline:
                            # Au-dela du temps de cuisson de l'image : ce que la
                            # tuile a deja (du moment), la case dessous ailleurs.
                            if hit is not None and hit[0] == self.zone_gen:
                                ok = hit[4][ly, lx]
                                own[idx[ok]] = hit[1][ly[ok], lx[ok]]
                                alpha[idx[ok]] = hit[2][ly[ok], lx[ok]]
                                idx = idx[~ok]
                            own[idx] = self.zone_owner[nr[idx], nc[idx]]
                            alpha[idx] = (self.zone_alpha[nr[idx], nc[idx]] * 255.0).astype(np.uint8)
                            continue
                        zo, za = self._zone_tile(level, a, b, ly, lx, QUICK_ZONE_TOL, lazy=True)
                        own[idx] = zo[ly, lx]
                        alpha[idx] = za[ly, lx]
            season = self.seasons()[nr, nc]
            color = self._ground_colors(season, code, tint, nr, nc, lit).astype(np.float32)
            geom = self._fog_geom(xf, yf)
            fa = None
            if self._fields_soft is not None and self._fields_key:
                fa = np.clip((self._fog_sample(geom, None, self._fields_soft) - 0.22) / 0.3, 0.0, 1.0)
            if fa is not None or own is not None:
                zi = self._zones_into(np.zeros((n, 4), dtype=np.uint8), np.arange(n), xf, yf, lit, fa, own, alpha)
                za = zi[:, 3:4].astype(np.float32) * np.float32(1.0 / 255.0)
                color = color * (np.float32(1.0) - za) + zi[:, :3].astype(np.float32) * za
            # Le sol et les zones, lus point par point, adoucis d'un point de
            # l'image : leurs bords ne font pas d'escalier (un leger flou).
            if n == nx * ny:
                color = _tent(color.reshape(ny, nx, 3)).reshape(-1, 3)
            else:
                grid = np.empty((ny * nx, 3), dtype=np.float32)
                grid[:] = FOG_UNEXPLORED
                grid[flat] = color
                color = _tent(grid.reshape(ny, nx, 3)).reshape(-1, 3)[flat]
            color *= self._fog_shade(self._fog_sample(geom))[:, None]
            bgra[flat, :3] = np.minimum(color, 255.0).astype(np.uint8)[:, ::-1]
            bgra[flat, 3] = 255
        surf = pygame.image.frombytes(bgra.tobytes(), (nx, ny), "BGRA")
        if step > 1:
            # Agrandie dans une image gardee (en creer une de la taille de
            # l'ecran a chaque image coute plus que l'agrandir).
            size = (nx * step, ny * step)
            out = self._hole_out.get(size) if hole else self._quick_out
            if out is None or out.get_size() != size:
                out = pygame.Surface(size, pygame.SRCALPHA, 32, masks=surf.get_masks())
                if hole:
                    _remember(self._hole_out, size, out, 8)
                else:
                    self._quick_out = out
            pygame.transform.smoothscale(surf, size, out)
            surf = out
        return surf, (x0, y0)

    # --- pres : polygones ------------------------------------------------

    def _centers_of(self, rr, cc) -> np.ndarray:
        """Le point de la sphere au centre des cases (rr, cc)."""
        shift = np.where(rr & 1, HEX_ROW_SHIFT, -HEX_ROW_SHIFT)
        lon = 2.0 * math.pi * (cc + shift + 0.5) / self.width - math.pi
        lat = (math.pi / 2.0) - (math.pi * rr / (self.height - 1)) if self.height > 1 else rr * 0.0
        cl = np.cos(lat)
        return np.stack([cl * np.sin(lon), np.sin(lat), cl * np.cos(lon)], axis=-1)

    def _neighbor_of(self, rr, cc, k: int):
        dq, dr = NEIGHBOR_DELTAS[k]
        raw = rr + dr
        half = lambda x: (x - (x & 1)) // 2  # noqa: E731
        return np.clip(raw, 0, self.height - 1), (cc + dq + half(raw) - half(rr)) % self.width

    def draw_rivers(self, screen, state, yaw, pitch, roll, cx, cy, focal, dist) -> None:
        """Les rivieres en traits par-dessus les formes (de pres) : les cases
        a l'ecran, leur cours."""
        if hex_screen_px(self.world, focal, dist) < SHAPE_MIN_PX or not self.world.rivers:
            return
        world = self.world
        sw, sh = screen.get_size()
        col_c, row_c = look_center(world, yaw, pitch)
        radius = visible_hex_radius(world, dist, sw, sh, focal)
        rad2 = radius * radius + 2
        r0 = max(0, int(row_c) - radius)
        r1 = min(self.height - 1, int(row_c) + radius)
        rr, dd = np.meshgrid(np.arange(r0, r1 + 1), np.arange(-radius, radius + 1), indexing="ij")
        rr = rr.ravel()
        dd = dd.ravel()
        keep = dd * dd + (rr - row_c) ** 2 <= rad2
        rr = rr[keep]
        cc = np.trunc(col_c + dd[keep]).astype(np.int64) % self.width
        fog = self.fog[rr, cc]
        seen = (fog != 0) & (self.river_size[rr, cc] > 0)
        rr, cc, fog = rr[seen], cc[seen], fog[seen]
        if len(rr):
            self._draw_rivers(screen, rr, cc, fog, yaw, pitch, roll, cx, cy, focal, dist)

    def _draw_rivers(self, screen, rr, cc, fog, yaw, pitch, roll, cx, cy, focal, dist) -> None:
        """Les rivieres des cases dessinees : un trait du centre de la case au
        centre de la case en aval (le terrain deforme, comme les cases)."""
        rivers = self.world.rivers
        if not rivers or not len(rr):
            return
        code = np.frombuffer(rivers, dtype=np.uint8).reshape(self.height, self.width)[rr, cc]
        on = code > 0
        if not on.any():
            return
        rr, cc, code, fog = rr[on], cc[on], code[on], fog[on]
        k = (code & 7).astype(np.int64) - 1
        nr = np.empty_like(rr)
        nc = np.empty_like(cc)
        for d in range(6):
            sel = k == d
            if sel.any():
                nr[sel], nc[sel] = self._neighbor_of(rr[sel], cc[sel], d)
        # La case en aval de l'aval (pour la courbe) : elle-meme si l'eau
        # s'arrete la (la mer, un lac).
        grid = np.frombuffer(rivers, dtype=np.uint8).reshape(self.height, self.width)
        down = grid[nr, nc]
        k2 = (down & 7).astype(np.int64) - 1
        nr2, nc2 = nr.copy(), nc.copy()
        for d in range(6):
            sel = (k2 == d) & (down > 0)
            if sel.any():
                nr2[sel], nc2[sel] = self._neighbor_of(nr[sel], nc[sel], d)
        hex_px = focal * (2.0 * math.pi / max(1, self.width)) / max(1e-3, dist - 1.0)
        widths = np.maximum(1, np.round(hex_px * np.array((0.0, 0.07, 0.13, 0.22))[code >> 3])).astype(np.int64)
        ends = []
        for r_, c_ in ((rr, cc), (nr, nc), (nr2, nc2)):
            p_ = self._warp_points(self._centers_of(r_, c_))
            x, y, z = _rotate(p_[:, 0], p_[:, 1], p_[:, 2], yaw, pitch, roll)
            depth = dist - z
            ok = (z * dist >= 0.98) & (depth > 0.04)
            depth = np.where(ok, depth, 1.0)
            ends.append((cx + focal * x / depth, cy - focal * y / depth, ok))
        (ax, ay, aok), (bx, by, bok), (qx, qy, qok) = ends
        color = tuple(int(c) for c in RIVER_COLOR)
        dim = tuple(int(c * 0.55) for c in RIVER_COLOR)
        lines = pygame.draw.lines
        # Les sources (personne ne s'y jette parmi les cases dessinees) : le
        # trait part de leur centre.
        fed = set(zip(nr.tolist(), nc.tolist()))
        ts = np.linspace(0.0, 1.0, 6)
        # LA RIVIERE EN COURBE : du milieu d'un pas au milieu du suivant, en
        # passant pres du centre de la case (une courbe, plus le zigzag des
        # centres).
        for i in np.nonzero(aok & bok & qok)[0].tolist():
            col_ = color if fog[i] == 2 else dim
            m1 = ((ax[i] + bx[i]) / 2, (ay[i] + by[i]) / 2)
            m2 = ((bx[i] + qx[i]) / 2, (by[i] + qy[i]) / 2)
            pts = [
                ((1 - t) ** 2 * m1[0] + 2 * (1 - t) * t * bx[i] + t * t * m2[0], (1 - t) ** 2 * m1[1] + 2 * (1 - t) * t * by[i] + t * t * m2[1])
                for t in ts
            ]
            if (int(rr[i]), int(cc[i])) not in fed:
                pts.insert(0, (ax[i], ay[i]))
            lines(screen, col_, False, pts, int(widths[i]))

    def _warp_points(self, p: np.ndarray) -> np.ndarray:
        """Des points de la sphere deplaces comme le terrain (globe.warp)."""
        width, height = self.width, self.height
        lon = np.arctan2(p[..., 0], p[..., 2])
        lat = np.arcsin(np.clip(p[..., 1], -1.0, 1.0))
        xf = (lon + math.pi) * (width / (2.0 * math.pi)) - 0.5
        yf = (math.pi / 2.0 - lat) * ((height - 1) / math.pi)
        dx, dy = globe.warp(xf, yf, width, np.sin, np.sqrt, np.minimum)
        lon = (xf - dx + 0.5) * (2.0 * math.pi / width) - math.pi
        lat = math.pi / 2.0 - (yf - dy) * (math.pi / max(1, height - 1))
        cl = np.cos(lat)
        return np.stack([cl * np.sin(lon), np.sin(lat), cl * np.cos(lon)], axis=-1)
