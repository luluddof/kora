"""LA SPHERE A L'ECRAN : la planete (un cylindre de cases pour la
simulation) projetee sur un globe qu'on tourne et qu'on zoome.

Les cases (col, row) -> longitude / latitude -> xyz -> l'ecran
(hex_to_globe_screen, view_params, project_xyz) ; un clic -> la case
(pixel_to_hex_globe, lonlat_to_colrow : la case hexagonale la plus proche,
apres warp). warp : LE TERRAIN DEFORME (un bruit doux a deux echelles,
WARP_SCALES, periodique autour du monde, borne a WARP_MAX case) ; le MEME
pour le dessin (globe_draw) et pour le clic, toujours les deux ensemble.
La camera : yaw / pitch (clamp_pitch, PITCH_LIMIT), le zoom (dist_from_zoom,
FOCUS_ZOOM), look_at_hex ; ses gestes (2026-12-02) : le point saisi tenu
sous la souris (ray_point, lonlat_under, camera_holding), le zoom par crans
egaux (zoom_step, zoom_from_dist, ZOOM_NOTCH). Le monde de la simulation reste un cylindre :
les deux se parlent ici, pas dans sim. N'importe pas pygame.
"""

from __future__ import annotations

import math

from src.kora.types import Hex
from src.kora.world import NEIGHBOR_DELTAS, axial_to_offset, offset_to_axial

HEX_SIZE = 8
PITCH_LIMIT = 1.25
NEAR_DIST = 1.32
FOCUS_ZOOM = 3.2


def land_draw_stride(dist: float) -> int:
    if dist >= 2.55:
        return 4
    if dist >= 1.95:
        return 3
    if dist > NEAR_DIST:
        return 2
    return 1


def lonlat_from_offset(col: float, row: float, width: int, height: int) -> tuple[float, float]:
    lon = (2.0 * math.pi * (col + 0.5) / max(1, width)) - math.pi
    if height <= 1:
        return lon, 0.0
    lat = (math.pi / 2.0) - (math.pi * row / (height - 1))
    return lon, lat


def xyz_from_lonlat(lon: float, lat: float) -> tuple[float, float, float]:
    cl = math.cos(lat)
    return cl * math.sin(lon), math.sin(lat), cl * math.cos(lon)


def offset_to_xyz(col: float, row: float, width: int, height: int) -> tuple[float, float, float]:
    lon, lat = lonlat_from_offset(col, row, width, height)
    return xyz_from_lonlat(lon, lat)


def rotate_xyz(
    x: float, y: float, z: float, yaw: float, pitch: float
) -> tuple[float, float, float]:
    cy, sy = math.cos(yaw), math.sin(yaw)
    x1 = x * cy + z * sy
    z1 = -x * sy + z * cy
    cp, sp = math.cos(pitch), math.sin(pitch)
    y2 = y * cp - z1 * sp
    z2 = y * sp + z1 * cp
    return x1, y2, z2


def inverse_rotate(
    x: float, y: float, z: float, yaw: float, pitch: float
) -> tuple[float, float, float]:
    cp, sp = math.cos(pitch), math.sin(pitch)
    y1 = y * cp + z * sp
    z1 = -y * sp + z * cp
    cy, sy = math.cos(yaw), math.sin(yaw)
    x2 = x * cy - z1 * sy
    z2 = x * sy + z1 * cy
    return x2, y1, z2


def dist_from_zoom(zoom: float) -> float:
    z = max(0.08, zoom)
    dist = 1.022 + 2.15 / (0.40 + (z**1.45) * 5.4)
    return max(1.028, min(3.20, dist))


def view_params(
    zoom: float, screen_w: int, screen_h: int, hud_height: int = 48
) -> tuple[float, float, float, float]:
    dist = dist_from_zoom(zoom)
    usable = min(screen_w, max(80, screen_h - hud_height))
    focal = 0.92 * usable
    cx = screen_w / 2.0
    cy = hud_height + (screen_h - hud_height) / 2.0
    return cx, cy, focal, dist


def project_xyz(
    x: float,
    y: float,
    z: float,
    cx: float,
    cy: float,
    focal: float,
    dist: float,
) -> tuple[float, float] | None:
    if z * dist < 0.98:
        return None
    depth = dist - z
    if depth <= 0.04:
        return None
    return cx + focal * x / depth, cy - focal * y / depth


def hex_to_globe_screen(
    h: Hex,
    world,
    yaw: float,
    pitch: float,
    cx: float,
    cy: float,
    focal: float,
    dist: float,
) -> tuple[float, float] | None:
    col, row = axial_to_offset(h)
    x, y, z = offset_to_xyz(col + (HEX_ROW_SHIFT if row & 1 else -HEX_ROW_SHIFT), row, world.width, world.height)
    x, y, z = rotate_xyz(x, y, z, yaw, pitch)
    return project_xyz(x, y, z, cx, cy, focal, dist)


def colrow_of_lonlat(lon: float, lat: float, world) -> tuple[float, float]:
    """(colonne, rangee) a virgule d'un point du globe (sans le warp : un
    point, pas une forme ; l'inverse de lonlat_from_offset)."""
    col = (lon + math.pi) * (world.width / (2.0 * math.pi)) - 0.5
    row = (math.pi / 2.0 - lat) * ((world.height - 1) / math.pi) if world.height > 1 else 0.0
    return col, row


def point_to_globe_screen(
    col: float, row: float, world, yaw: float, pitch: float, cx: float, cy: float, focal: float, dist: float
) -> tuple[float, float] | None:
    """Un point a virgule (colonne, rangee) a l'ecran (le glissement)."""
    x, y, z = offset_to_xyz(col, row, world.width, world.height)
    x, y, z = rotate_xyz(x, y, z, yaw, pitch)
    return project_xyz(x, y, z, cx, cy, focal, dist)


def _norm3(x: float, y: float, z: float) -> tuple[float, float, float]:
    inv = 1.0 / math.sqrt(max(1e-12, x * x + y * y + z * z))
    return x * inv, y * inv, z * inv


def hex_corner_xyz(col: int, row: int, width: int, height: int, inflate: float = 1.12):
    cx, cy, cz = offset_to_xyz(col, row, width, height)
    origin = offset_to_axial(col, row)
    nxyz = []
    for dq, dr in NEIGHBOR_DELTAS:
        nc, nr = axial_to_offset(Hex(origin.q + dq, origin.r + dr))
        nc %= max(1, width)
        nr = max(0, min(height - 1, nr))
        nxyz.append(offset_to_xyz(nc, nr, width, height))
    pts = []
    for i in range(6):
        ax, ay, az = nxyz[i]
        bx, by, bz = nxyz[(i + 1) % 6]
        vx, vy, vz = _norm3(cx + ax + bx, cy + ay + by, cz + az + bz)
        ix = cx + (vx - cx) * inflate
        iy = cy + (vy - cy) * inflate
        iz = cz + (vz - cz) * inflate
        pts.append(_norm3(ix, iy, iz))
    return pts


def hit_globe(
    dx: float, dy: float, yaw: float, pitch: float, dist: float
) -> tuple[float, float, float] | None:
    lx, ly, lz = dx, dy, -1.0
    inv = 1.0 / math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx * inv, ly * inv, lz * inv
    b = 2.0 * dist * lz
    c = dist * dist - 1.0
    disc = b * b - 4.0 * c
    if disc < 0:
        return None
    root = math.sqrt(disc)
    t = None
    t1 = (-b - root) / 2.0
    t2 = (-b + root) / 2.0
    if t1 > 1e-4:
        t = t1
    if t2 > 1e-4 and (t is None or t2 < t):
        t = t2
    if t is None:
        return None
    hx, hy, hz = lx * t, ly * t, dist + lz * t
    x, y, z = inverse_rotate(hx, hy, hz, yaw, pitch)
    lon = math.atan2(x, z)
    lat = math.asin(max(-1.0, min(1.0, y)))
    return lon, lat, hz


# Le centre d'un lieu est a col - 1/4 (rangee paire) ou col + 1/4 (rangee
# impaire) : une rangee sur deux decalee d'une demi-case (le plan des points,
# points.py). La case sous un point est la plus proche de ces centres parmi
# les deux rangees voisines ; globe_draw (les formes) et le clic suivent la
# meme regle ; tout ce qui est pose sur la carte aussi (hex_to_globe_screen).
HEX_ROW_SHIFT = 0.25
HEX_ROW_SQUASH = 0.87

# Un terrain sans nid d'abeille (sa maquette T1) : avant de chercher la case
# sous un point, on le deplace un peu, selon un bruit doux a deux echelles
# (de larges ondulations, une dentelure fine). Cotes, lisieres et zones
# deviennent organiques ; la partie, elle, reste sur sa grille. Le meme
# deplacement sert au dessin (globe_draw) et au clic (on clique ce qu'on
# voit). Il ne depasse jamais WARP_MAX case : le point ou se posent les
# villages et les bandes reste sur sa case.
# (frequence en cases, amplitude en cases, graine), trois ondes par echelle.
WARP_SCALES = ((0.45, 0.26, 1), (2.2, 0.24, 3))
WARP_WAVES = 3
WARP_MAX = 0.32
_WARP_TERMS: dict = {}


def _warp_terms(width: int) -> tuple:
    """Les ondes du bruit, pour une carte de cette largeur : leur pas en
    colonnes tombe juste sur le tour du monde (pas de couture)."""
    hit = _WARP_TERMS.get(width)
    if hit is not None:
        return hit
    out = []
    for axis in (0, 1):
        terms = []
        for freq, amp, seed in WARP_SCALES:
            rnd = _Lcg(seed * 7 + axis)
            for k in range(WARP_WAVES):
                a, b, p = rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0.0, 6.2832)
                f = freq * (1.6 ** k)
                cycles = round(a * f * width / (2.0 * math.pi))
                terms.append((2.0 * math.pi * cycles / max(1, width), b * f, p, amp / (1.6 ** k) / 1.6))
        out.append(tuple(terms))
    _WARP_TERMS[width] = tuple(out)
    return _WARP_TERMS[width]


class _Lcg:
    """Un petit hasard fixe (le meme sur toutes les machines)."""

    def __init__(self, seed: int) -> None:
        self.v = (seed * 2654435761 + 12345) & 0xFFFFFFFF

    def uniform(self, lo: float, hi: float) -> float:
        self.v = (self.v * 1664525 + 1013904223) & 0xFFFFFFFF
        return lo + (hi - lo) * self.v / 0xFFFFFFFF


def warp(xf, yf, width: int, sin=math.sin, sqrt=math.sqrt, minimum=min):
    """Le deplacement (dx, dy), en colonnes et en rangees, du point (xf, yf).
    Marche sur des nombres (math) ou des tableaux (numpy : sin=np.sin...)."""
    tx, ty = _warp_terms(width)
    dx = 0.0
    for ax, by, p, w in tx:
        dx = dx + w * sin(ax * xf + by * yf + p)
    dy = 0.0
    for ax, by, p, w in ty:
        dy = dy + w * sin(ax * xf + by * yf + p)
    m = sqrt(dx * dx + dy * dy) + 1e-9
    k = minimum(1.0, WARP_MAX / m)
    return dx * k, dy * k / HEX_ROW_SQUASH


def lonlat_to_colrow(
    lon: float, lat: float, width: int, height: int
) -> tuple[int, int]:
    width = max(1, width)
    xf = (lon + math.pi) * (width / (2.0 * math.pi)) - 0.5
    if height <= 1:
        return int(math.floor(xf + 0.5)) % width, 0
    yf = ((math.pi / 2.0) - lat) * ((height - 1) / math.pi)
    dx, dy = warp(xf, yf, width)
    xf, yf = xf + dx, yf + dy
    r0 = max(0, min(height - 1, int(math.floor(yf))))
    best = None
    for row in (r0, min(r0 + 1, height - 1)):
        shift = HEX_ROW_SHIFT if row & 1 else -HEX_ROW_SHIFT
        col = math.floor(xf - shift + 0.5)
        dx = xf - (col + shift)
        dy = (yf - row) * HEX_ROW_SQUASH
        d = dx * dx + dy * dy
        if best is None or d < best[0]:
            best = (d, col % width, row)
    return best[1], best[2]


def pixel_to_hex_globe(
    mx: float,
    my: float,
    world,
    yaw: float,
    pitch: float,
    cx: float,
    cy: float,
    focal: float,
    dist: float,
) -> Hex | None:
    if focal <= 1e-6:
        return None
    hit = hit_globe((mx - cx) / focal, (cy - my) / focal, yaw, pitch, dist)
    if hit is None:
        return None
    lon, lat, _z = hit
    col, row = lonlat_to_colrow(lon, lat, world.width, world.height)
    return offset_to_axial(col, row)


def look_at_offset(col: float, row: float, width: int, height: int) -> tuple[float, float]:
    lon, lat = lonlat_from_offset(col, row, width, height)
    return -lon, clamp_pitch(lat)


def look_at_hex(h: Hex, width: int, height: int) -> tuple[float, float]:
    """La camera sur le centre d'un lieu (decale d'un quart de case selon la
    rangee : HEX_ROW_SHIFT)."""
    col, row = axial_to_offset(h)
    return look_at_offset(col + (HEX_ROW_SHIFT if row & 1 else -HEX_ROW_SHIFT), row, width, height)


def look_center(world, yaw: float, pitch: float):
    x, y, z = inverse_rotate(0.0, 0.0, 1.0, yaw, pitch)
    lon = math.atan2(x, z)
    lat = math.asin(max(-1.0, min(1.0, y)))
    col = ((lon + math.pi) / (2.0 * math.pi)) * world.width - 0.5
    if world.height <= 1:
        row = 0.0
    else:
        row = ((math.pi / 2.0) - lat) / math.pi * (world.height - 1)
    return col % world.width, max(0.0, min(world.height - 1.0, row))


def visible_hex_radius(
    world,
    dist: float,
    screen_w: int = 1280,
    screen_h: int = 720,
    focal: float = 600.0,
) -> int:
    depth = max(0.05, dist - 1.0)
    px = focal / depth * (2.0 * math.pi / max(1, world.width))
    nx = screen_w / max(1.2, px)
    ny = max(80, screen_h - 48) / max(1.2, px * 0.87)
    rad = int(0.58 * max(nx, ny) + 6)
    cap = 28 if dist <= 1.28 else 42
    return max(6, min(rad, cap))


def globe_uses_texture(limb: float, screen_w: int, screen_h: int, hud_height: int = 48) -> bool:
    usable = min(screen_w, max(80, screen_h - hud_height))
    return limb < usable * 0.42


def clamp_pitch(pitch: float) -> float:
    return max(-PITCH_LIMIT, min(PITCH_LIMIT, pitch))


# LES GESTES DE LA CAMERA (2026-12-02 ; sa demande : "rendre les controles bien
# plus fluides", il perdait sa bande des le debut). Avant, glisser faisait
# tourner la planete d'un angle fixe par pixel (orbit_sensitivity) : de pres,
# le sol filait 20 fois plus vite que la souris ; la molette zoomait vers le
# centre de l'ecran, par crans inegaux (sept crans morts au plus loin).
# Maintenant : le point saisi reste SOUS la souris (camera_holding), la molette
# zoome VERS la souris, chaque cran change la hauteur au-dessus du sol du meme
# facteur (zoom_step, ZOOM_NOTCH) ; partie_carte.MapInput les anime.

# Les bornes de dist_from_zoom : la camera ne s'approche ni ne s'eloigne plus.
DIST_NEAR = 1.028
DIST_FAR = 3.20
# Un cran de molette : la hauteur de la camera au-dessus du sol (dist - 1)
# divisee (en avant) ou multipliee (en arriere) par tant. 1,4 (2026-12-03 ;
# sa remarque : "zoomer, dezoomer, c'est si lent") : 13 crans de tout pres
# a tout loin, au lieu de 24 a 1,2.
ZOOM_NOTCH = 1.4


def zoom_from_dist(dist: float) -> float:
    """Le zoom qui met la camera a cette distance (l'inverse de
    dist_from_zoom, entre DIST_NEAR et DIST_FAR)."""
    d = max(DIST_NEAR, min(DIST_FAR, dist))
    base = (2.15 / max(1e-9, d - 1.022) - 0.40) / 5.4
    return max(0.08, base) ** (1.0 / 1.45)


def zoom_step(zoom: float, notches: float, zmin: float, zmax: float) -> float:
    """Le zoom apres `notches` crans de molette (positif : plus pres). Chaque
    cran fait le meme effet a l'ecran, de tout pres comme de tres loin."""
    height = (dist_from_zoom(zoom) - 1.0) * ZOOM_NOTCH ** (-notches)
    return max(zmin, min(zmax, zoom_from_dist(1.0 + height)))


def limb_radius(dist: float) -> float:
    """Le rayon du disque de la planete a l'ecran, divise par la focale."""
    return 1.0 / math.sqrt(max(1e-9, dist * dist - 1.0))


def ray_point(dx: float, dy: float, dist: float, inside: float = 0.995) -> tuple[float, float, float]:
    """Le point de la planete (dans le repere de la camera) sous le decalage
    (dx, dy) de l'ecran (en focales) ; hors du disque, le point du bord le
    plus proche (on peut saisir la planete par son bord, ou au-dela)."""
    lim = limb_radius(dist) * inside
    n = math.hypot(dx, dy)
    if n > lim:
        dx, dy = dx * lim / n, dy * lim / n
    inv = 1.0 / math.sqrt(dx * dx + dy * dy + 1.0)
    lx, ly, lz = dx * inv, dy * inv, -inv
    b = 2.0 * dist * lz
    c = dist * dist - 1.0
    disc = max(0.0, b * b - 4.0 * c)
    t = (-b - math.sqrt(disc)) / 2.0
    return lx * t, ly * t, dist + lz * t


def lonlat_under(dx: float, dy: float, yaw: float, pitch: float, dist: float, inside: float = 0.995) -> tuple[float, float]:
    """La longitude et la latitude du point saisi sous (dx, dy) (ray_point :
    le bord du disque si la souris est a cote)."""
    x, y, z = inverse_rotate(*ray_point(dx, dy, dist, inside), yaw, pitch)
    return math.atan2(x, z), math.asin(max(-1.0, min(1.0, y)))


def _wrap_angle(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def camera_holding(lon: float, lat: float, point, yaw_now: float, pitch_now: float) -> tuple[float, float]:
    """La camera (yaw, pitch) qui pose le point (lon, lat) du monde sur
    `point` (un point de la planete dans le repere de la camera : ray_point
    sous la souris). Le pitch reste dans ses bornes (jamais de retournement
    aux poles) et le plus pres de pitch_now ; le yaw suit sans saut de tour."""
    qx, qy, qz = point
    y = math.sin(lat)
    z1 = math.sqrt(max(0.0, qy * qy + qz * qz - y * y))
    aim = math.atan2(qy, qz)
    pitch = min(
        (_wrap_angle(math.atan2(y, side) - aim) for side in (z1, -z1)),
        key=lambda p: abs(_wrap_angle(p - pitch_now)),
    )
    pitch = clamp_pitch(pitch)
    # Le pitch borne : le point revient au moins sous la souris de cote.
    zz = -qy * math.sin(pitch) + qz * math.cos(pitch)
    yaw = math.atan2(qx, zz) - lon
    return yaw_now + _wrap_angle(yaw - yaw_now), pitch


def ground_scale(dist: float, focal: float) -> float:
    """Pixels a l'ecran par radian de sol, au centre de la vue."""
    return focal / max(1e-6, dist - 1.0)
