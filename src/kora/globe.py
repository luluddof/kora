"""LA SPHERE A L'ECRAN : la planete (un cylindre de cases pour la
simulation) projetee sur un globe qu'on tourne et qu'on zoome.

Les cases (col, row) -> longitude / latitude -> xyz -> l'ecran
(hex_to_globe_screen, view_params, project_xyz) ; un clic -> la case
(pixel_to_hex_globe, lonlat_to_colrow : la case hexagonale la plus proche,
apres warp). warp : LE TERRAIN DEFORME (un bruit doux a deux echelles,
WARP_SCALES, periodique autour du monde, borne a WARP_MAX case) ; le MEME
pour le dessin (globe_draw) et pour le clic, toujours les deux ensemble.
La camera : yaw / pitch / roll (rotate_xyz : le lacet, l'inclinaison, puis le
ROULIS, l'image tournee sur elle-meme ; 2026-12-03 : elle regarde les poles,
PITCH_LIMIT a pi / 2), le zoom (dist_from_zoom, FOCUS_ZOOM), look_at_hex ;
ses gestes (2026-12-02) : le point saisi tenu sous la souris (ray_point,
lonlat_under, camera_holding : exact a toutes les latitudes, le nord ramene
vers le haut en douceur), le zoom par crans egaux (zoom_step, zoom_from_dist,
ZOOM_NOTCH) ; l'elan et les fleches (camera_spin, camera_spun,
camera_rotated, camera_level), les reperes d'un geste (camera_turned,
camera_moved, holding_pull, camera_toward). Toute projection prend le roulis
juste apres l'inclinaison. Le monde de la simulation reste un cylindre :
les deux se parlent ici, pas dans sim. N'importe pas pygame.
"""

from __future__ import annotations

import math

from src.kora.types import Hex
from src.kora.world import NEIGHBOR_DELTAS, axial_to_offset, offset_to_axial

HEX_SIZE = 8
# La latitude du centre de la vue, entre les deux poles (2026-12-03 : 1,25 avant,
# 72 degres ; la camera regarde maintenant les poles : camera_holding).
PITCH_LIMIT = math.pi / 2.0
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
    x: float, y: float, z: float, yaw: float, pitch: float, roll: float
) -> tuple[float, float, float]:
    """Un point du monde dans le repere de la camera : le lacet (yaw, autour
    de l'axe des poles), l'inclinaison (pitch, la latitude du centre de la
    vue), le roulis (roll, l'image tournee autour de son centre)."""
    cy, sy = math.cos(yaw), math.sin(yaw)
    x1 = x * cy + z * sy
    z1 = -x * sy + z * cy
    cp, sp = math.cos(pitch), math.sin(pitch)
    y2 = y * cp - z1 * sp
    z2 = y * sp + z1 * cp
    if roll:
        cr, sr = math.cos(roll), math.sin(roll)
        x1, y2 = x1 * cr - y2 * sr, x1 * sr + y2 * cr
    return x1, y2, z2


def inverse_rotate(
    x: float, y: float, z: float, yaw: float, pitch: float, roll: float
) -> tuple[float, float, float]:
    if roll:
        cr, sr = math.cos(roll), math.sin(roll)
        x, y = x * cr + y * sr, -x * sr + y * cr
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
    roll: float,
    cx: float,
    cy: float,
    focal: float,
    dist: float,
) -> tuple[float, float] | None:
    col, row = axial_to_offset(h)
    x, y, z = offset_to_xyz(col + (HEX_ROW_SHIFT if row & 1 else -HEX_ROW_SHIFT), row, world.width, world.height)
    x, y, z = rotate_xyz(x, y, z, yaw, pitch, roll)
    return project_xyz(x, y, z, cx, cy, focal, dist)


def colrow_of_lonlat(lon: float, lat: float, world) -> tuple[float, float]:
    """(colonne, rangee) a virgule d'un point du globe (sans le warp : un
    point, pas une forme ; l'inverse de lonlat_from_offset)."""
    col = (lon + math.pi) * (world.width / (2.0 * math.pi)) - 0.5
    row = (math.pi / 2.0 - lat) * ((world.height - 1) / math.pi) if world.height > 1 else 0.0
    return col, row


def point_to_globe_screen(
    col: float, row: float, world, yaw: float, pitch: float, roll: float, cx: float, cy: float, focal: float, dist: float
) -> tuple[float, float] | None:
    """Un point a virgule (colonne, rangee) a l'ecran (le glissement)."""
    x, y, z = offset_to_xyz(col, row, world.width, world.height)
    x, y, z = rotate_xyz(x, y, z, yaw, pitch, roll)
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
    dx: float, dy: float, yaw: float, pitch: float, roll: float, dist: float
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
    x, y, z = inverse_rotate(hx, hy, hz, yaw, pitch, roll)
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
    roll: float,
    cx: float,
    cy: float,
    focal: float,
    dist: float,
) -> Hex | None:
    if focal <= 1e-6:
        return None
    hit = hit_globe((mx - cx) / focal, (cy - my) / focal, yaw, pitch, roll, dist)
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
    """Le lieu au centre de la vue (le roulis ne le change pas : l'image
    tourne autour de lui)."""
    x, y, z = inverse_rotate(0.0, 0.0, 1.0, yaw, pitch, 0.0)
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


def lonlat_under(
    dx: float, dy: float, yaw: float, pitch: float, roll: float, dist: float, inside: float = 0.995
) -> tuple[float, float]:
    """La longitude et la latitude du point saisi sous (dx, dy) (ray_point :
    le bord du disque si la souris est a cote)."""
    x, y, z = inverse_rotate(*ray_point(dx, dy, dist, inside), yaw, pitch, roll)
    return math.atan2(x, z), math.asin(max(-1.0, min(1.0, y)))


def _wrap_angle(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def north_up_holding(lon: float, lat: float, point, yaw_now: float, pitch_now: float) -> tuple[float, float]:
    """La camera NORD EN HAUT (yaw, pitch ; roulis nul) qui pose le point (lon,
    lat) du monde sur `point` (un point de la planete dans le repere de la
    camera). Le pitch le plus pres de pitch_now ; le yaw suit sans saut de
    tour. Pres d'un pole, une camera nord en haut ne le peut pas toujours :
    le point vient alors au plus pres (le but d'une camera qui GLISSE vers un
    lieu : partie_ecrans.look_free ; les gestes, eux : camera_holding)."""
    qx, qy, qz = point
    y = math.sin(lat)
    z1 = math.sqrt(max(0.0, qy * qy + qz * qz - y * y))
    aim = math.atan2(qy, qz)
    pitch = min(
        (_wrap_angle(math.atan2(y, side) - aim) for side in (z1, -z1)),
        key=lambda p: abs(_wrap_angle(p - pitch_now)),
    )
    pitch = clamp_pitch(pitch)
    zz = -qy * math.sin(pitch) + qz * math.cos(pitch)
    yaw = math.atan2(qx, zz) - lon
    return yaw_now + _wrap_angle(yaw - yaw_now), pitch


# LA CAMERA QUI REGARDE LES POLES (2026-12-03 ; le zoom "derapait" pres des
# poles). Une camera NORD EN HAUT (yaw, pitch) a toujours le pole nord sur la
# ligne verticale du milieu de l'ecran : un point a la latitude lat ne peut
# venir sous une souris decalee de cote que si le cote du point sous la
# souris (qx, dans le repere de la camera) reste sous cos(lat). Pres d'un
# pole (cos(lat) presque nul), la souris un peu a droite suffit a l'empecher,
# quelle que soit la limite de l'inclinaison ; et quand le centre de la vue
# passe par-dessus le pole, garder le nord en haut demande un demi-tour d'un
# coup (la bascule). Il faut un TROISIEME angle : le ROULIS (roll), l'image
# tournee autour de son centre.
# camera_holding pose le point tenu EXACTEMENT sous la souris (la plus petite
# rotation de la planete qui l'y amene), puis tourne autour de ce point pour
# remettre l'AXE de la planete droit (la seule liberte qui reste : le point
# ne bouge pas) : le pole sur la verticale du milieu, au-dessus (le nord en
# haut) OU au-dessous, LE PLUS PROCHE ; si la souris est trop de cote pour
# qu'il y soit, le plus pres possible. Jamais de demi-tour : passe un pole
# (la main qui glisse par-dessus, un zoom de cote tout pres), la planete
# reste a l'envers. Remettre le nord en haut a ce moment, c'etait tourner
# l'image de 30 a 45 degres par cran de molette, ou, sous la main, renverser
# son sens (le glisser suivant ramenait la vue au pole : un mur). Deux
# testeurs qui ne connaissaient pas le code l'ont vu, 2026-12-03. Le nord
# revient en haut en repassant le pole, ou par la camera qui va a un lieu
# (Tab, "Voir" : partie_carte.MapInput.look_at).
# Ce tour est BORNE a chaque pas (NORTH_TURN_MAX), et d'autant plus que le
# pole est pres du point tenu (le sinus de leur ecart : autour du point, le
# pole ne bouge presque pas, l'axe n'y a guere de sens ; sans ce frein, la
# main pres d'un pole faisait tourner la planete comme une toupie, 1 degre
# par pixel). La molette : TURN_PER_MOVE fois ce qu'a tourne la planete, plus
# NORTH_SPEED par seconde. La main (le glisser) et les fleches : HAND_TURN
# fois ce qu'elles font tourner, jamais avec le temps (une main lente voyait
# l'image pivoter seule, de 70 a 110 degres d'un glisser a l'autre ; la
# planete lachee tournait seule : camera_level). L'elan ne redresse rien.
# Seule la molette garde le temps, loin des poles : le point reste sous la
# souris pendant qu'elle remet le nord en haut.
NORTH_SPEED = math.radians(150.0)
TURN_PER_MOVE = 2.0
NORTH_TURN_MAX = math.radians(8.0)
# Pres d'un pole (a moins de tant du centre de la vue), les fleches gauche et
# droite deplacent l'image selon l'ecran (partie_carte.MapInput._key_turn), et
# l'axe ne se redresse ni par la molette, ni par l'elan, ni par les fleches
# (camera_holding, camera_level) : seulement avec ce que la main fait tourner.
POLAR_VIEW = math.radians(25.0)
# Sous la main (et pour les fleches) : assez pour garder le nord en haut loin
# des poles, le frein du pole en plus.
HAND_TURN = 4.0

_Mat = tuple


def _mul(a: _Mat, b: _Mat) -> _Mat:
    return tuple(
        tuple(a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] for j in range(3)) for i in range(3)
    )


def _apply(m: _Mat, v) -> tuple[float, float, float]:
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def _cross(a, b) -> tuple[float, float, float]:
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _dot(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def camera_matrix(yaw: float, pitch: float, roll: float) -> _Mat:
    """La rotation du monde vers la camera (celle de rotate_xyz)."""
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    m = ((cy, 0.0, sy), (sp * sy, cp, -sp * cy), (-cp * sy, sp, cp * cy))
    return (
        tuple(cr * m[0][j] - sr * m[1][j] for j in range(3)),
        tuple(sr * m[0][j] + cr * m[1][j] for j in range(3)),
        m[2],
    )


def camera_angles(m: _Mat, yaw_now: float, roll_now: float) -> tuple[float, float, float]:
    """(yaw, pitch, roll) d'une rotation (l'inverse de camera_matrix) ; le
    yaw et le roulis suivent ceux d'avant sans saut de tour. Le regard pile
    sur un pole (pitch = +-pi/2) : yaw et roulis y font la meme chose, le
    roulis d'avant est garde."""
    v = m[2]
    pitch = math.asin(max(-1.0, min(1.0, v[1])))
    if math.cos(pitch) > 1e-9:
        yaw = math.atan2(-v[0], v[2])
        roll = math.atan2(-m[0][1], m[1][1])
    else:
        roll = roll_now
        turn = math.atan2(m[0][2], m[0][0])
        yaw = turn - roll if v[1] > 0 else turn + roll
    return yaw_now + _wrap_angle(yaw - yaw_now), pitch, roll_now + _wrap_angle(roll - roll_now)


def _axis_rotation(u, angle: float) -> _Mat:
    """La rotation d'angle `angle` autour de l'axe unitaire u."""
    c, s = math.cos(angle), math.sin(angle)
    x, y, z = u
    k = 1.0 - c
    return (
        (c + x * x * k, x * y * k - z * s, x * z * k + y * s),
        (y * x * k + z * s, c + y * y * k, y * z * k - x * s),
        (z * x * k - y * s, z * y * k + x * s, c + z * z * k),
    )


def _turn_between(a, b) -> tuple[_Mat, float]:
    """La plus petite rotation qui amene le point a sur le point b (de la
    sphere), et son angle."""
    axis = _cross(a, b)
    s = math.sqrt(_dot(axis, axis))
    angle = math.atan2(s, _dot(a, b))
    if s < 1e-15:
        return ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), angle
    return _axis_rotation((axis[0] / s, axis[1] / s, axis[2] / s), angle), angle


def _north_turn(m: _Mat, q) -> float:
    """L'angle dont tourner la camera m autour du point q (repere de la camera)
    pour remettre l'axe de la planete droit (voir plus haut : le pole sur la
    verticale du milieu, au-dessus ou au-dessous, le plus proche ; sinon au
    plus pres). Le pole dans la camera, tourne de t autour de q :
    n(t) = q k + a cos t + b sin t."""
    north = (m[0][1], m[1][1], m[2][1])
    k = _dot(q, north)
    a = (north[0] - k * q[0], north[1] - k * q[1], north[2] - k * q[2])
    b = _cross(q, north)
    c1, a1, b1 = q[0] * k, a[0], b[0]
    c2, a2, b2 = q[1] * k, a[1], b[1]
    # Le pole sur la verticale du milieu : n_x(t) = 0 (le tour le plus court).
    rho = math.hypot(a1, b1)
    if rho > 1e-12 and abs(c1) <= rho:
        phi = math.atan2(b1, a1)
        d = math.acos(max(-1.0, min(1.0, -c1 / rho)))
        return min((_wrap_angle(phi + d), _wrap_angle(phi - d)), key=abs)
    # Sinon, ou le roulis est le plus petit (ses deux extremes, la ou
    # A sin t + B cos t + C = 0).
    big_a = a2 * c1 - a1 * c2
    big_b = b1 * c2 - b2 * c1
    big_c = b1 * a2 - a1 * b2
    h = math.hypot(big_a, big_b)
    if h < 1e-15 or abs(big_c) > h:
        return 0.0
    phi = math.atan2(big_a, big_b)
    d = math.acos(max(-1.0, min(1.0, -big_c / h)))

    def tilt(t: float) -> float:
        roll = math.atan2(-(c1 + a1 * math.cos(t) + b1 * math.sin(t)), c2 + a2 * math.cos(t) + b2 * math.sin(t))
        return abs(math.sin(roll))

    return min((_wrap_angle(phi + d), _wrap_angle(phi - d)), key=lambda t: (round(tilt(t), 9), abs(t)))


def camera_holding(
    lon: float, lat: float, point, yaw: float, pitch: float, roll: float, dt: float = 0.0, hand: bool = False
) -> tuple[float, float, float]:
    """La camera (yaw, pitch, roll) qui pose EXACTEMENT le point (lon, lat) du
    monde sur `point` (un point de la planete dans le repere de la camera :
    ray_point sous la souris), l'axe de la planete redresse (le nord en haut,
    ou en bas passe un pole : jamais de demi-tour) d'au plus ce que permet ce
    pas (dt : son temps, en secondes). hand : la MAIN tient la planete (le
    glisser) : l'axe ne se redresse qu'avec ce qu'elle fait tourner, jamais
    avec le temps (voir plus haut)."""
    m = camera_matrix(yaw, pitch, roll)
    held = _apply(m, xyz_from_lonlat(lon, lat))
    turn, moved = _turn_between(held, point)
    m = _mul(turn, m)
    t = _north_turn(m, point)
    # Le tour est borne, d'autant plus que le pole est pres du point tenu (le
    # sinus de leur ecart : voir plus haut). La molette ne redresse l'axe que
    # loin des poles : un pole a moins de POLAR_VIEW du centre de la vue, la
    # direction de l'axe n'y a guere de sens, et la redresser faisait tourner
    # l'image autour de la souris pendant le zoom, sans que le zoom arriere
    # le defasse (une vue du pole penchee, six crans en avant puis en
    # arriere : la bande deplacee de 150 a 200 pixels). Sans, la molette ne
    # fait que tenir le point, et revient exactement : a souris fixe, les
    # points tenus sont sur un meme grand cercle (les rotations commutent).
    north = (m[0][1], m[1][1], m[2][1])
    near = math.sqrt(_dot(_cross(point, north), _cross(point, north)))
    if hand:
        pull = HAND_TURN * moved
    elif abs(north[2]) > math.cos(POLAR_VIEW):
        pull = 0.0
    else:
        pull = TURN_PER_MOVE * moved + NORTH_SPEED * dt
    cap = min(NORTH_TURN_MAX, pull) * near
    t = max(-cap, min(cap, t))
    if t:
        m = _mul(_axis_rotation(point, t), m)
    return camera_angles(m, yaw, roll)


def camera_level(pitch: float, roll: float, turn: float) -> float:
    """Le roulis apres un pas des fleches (un geste sans point tenu) qui a fait
    tourner la planete de `turn` radians : l'axe de la planete se redresse
    comme sous la main, d'au plus HAND_TURN fois ce pas (et NORTH_TURN_MAX),
    freine par l'ecart du centre de la vue au pole (cos(pitch)), en tournant
    l'image autour du centre de l'ecran, vers 0 (le nord en haut) ou un
    demi-tour (passe un pole), le plus proche ; jamais de demi-tour (voir
    camera_holding). Pas a moins de POLAR_VIEW d'un pole (le pole presque au
    centre, la direction de l'axe y change beaucoup pour un rien). JAMAIS avec
    le temps seul : la planete lachee, redressee a NORTH_SPEED par seconde,
    tournait seule ; l'elan qui sortait la vue de POLAR_VIEW (un glisser lent
    de 60 pixels pres du pole sud) la faisait tourner de 75 degres autour du
    centre, sa bande deplacee de 250 pixels (vu en rejouant les gestes du
    second testeur, 2026-12-03 ; l'elan ne redresse plus rien :
    partie_carte.MapInput._camera_step). Le roulis peut avoir fait des tours
    (camera_angles le suit sans saut) : seul compte l'angle de l'image,
    jamais un tour entier a defaire."""
    if abs(math.sin(pitch)) > math.cos(POLAR_VIEW):
        return roll
    r = _wrap_angle(roll)
    goal = 0.0
    if abs(r) > math.pi / 2:
        goal = math.copysign(math.pi, r)
    step = min(NORTH_TURN_MAX, HAND_TURN * abs(turn)) * math.cos(pitch)
    return roll + max(-step, min(step, goal - r))


def _axis_angle(d: _Mat):
    """L'axe (unitaire) et l'angle (0 a pi) d'une rotation, par son
    quaternion (methode de Shepperd : juste aussi pres d'un demi-tour, ou la
    partie antisymetrique s'annule)."""
    tr = d[0][0] + d[1][1] + d[2][2]
    if tr > 0.0:
        s = math.sqrt(tr + 1.0) * 2.0
        w, x, y, z = s / 4.0, (d[2][1] - d[1][2]) / s, (d[0][2] - d[2][0]) / s, (d[1][0] - d[0][1]) / s
    elif d[0][0] > d[1][1] and d[0][0] > d[2][2]:
        s = math.sqrt(max(1e-30, 1.0 + d[0][0] - d[1][1] - d[2][2])) * 2.0
        w, x, y, z = (d[2][1] - d[1][2]) / s, s / 4.0, (d[0][1] + d[1][0]) / s, (d[0][2] + d[2][0]) / s
    elif d[1][1] > d[2][2]:
        s = math.sqrt(max(1e-30, 1.0 + d[1][1] - d[0][0] - d[2][2])) * 2.0
        w, x, y, z = (d[0][2] - d[2][0]) / s, (d[0][1] + d[1][0]) / s, s / 4.0, (d[1][2] + d[2][1]) / s
    else:
        s = math.sqrt(max(1e-30, 1.0 + d[2][2] - d[0][0] - d[1][1])) * 2.0
        w, x, y, z = (d[1][0] - d[0][1]) / s, (d[0][2] + d[2][0]) / s, (d[1][2] + d[2][1]) / s, s / 4.0
    if w < 0.0:
        w, x, y, z = -w, -x, -y, -z
    n = math.sqrt(x * x + y * y + z * z)
    if n < 1e-15:
        return (0.0, 0.0, 1.0), 0.0
    return (x / n, y / n, z / n), 2.0 * math.atan2(n, w)


def _between(cam0, cam1):
    """La rotation qui mene de la camera cam0 a cam1 (repere de la camera) :
    son axe et son angle."""
    m0, m1 = camera_matrix(*cam0), camera_matrix(*cam1)
    return _axis_angle(_mul(m1, tuple(zip(*m0))))


def camera_toward(cam0, cam1, k: float) -> tuple[float, float, float]:
    """La camera a la fraction k du chemin le plus court de cam0 a cam1
    (chacune : yaw, pitch, roll)."""
    axis, angle = _between(cam0, cam1)
    if angle == 0.0:
        return cam1 if k >= 1.0 else cam0
    m = _mul(_axis_rotation(axis, angle * k), camera_matrix(*cam0))
    return camera_angles(m, cam0[0], cam0[2])


def camera_turned(cam0, cam1) -> float:
    """L'angle (radians) de la rotation qui mene de la camera cam0 a cam1."""
    return _between(cam0, cam1)[1]


def holding_pull(lon: float, lat: float, point, cam) -> float:
    """De combien (radians) la planete doit tourner pour amener le point
    (lon, lat) du monde sur `point` (repere de la camera) : ce que la main
    demande (camera_holding y ajoute le nord qui revient)."""
    return _turn_between(_apply(camera_matrix(*cam), xyz_from_lonlat(lon, lat)), point)[1]


def camera_moved(cam0, cam1) -> float:
    """De combien (radians de sol) le centre de la vue s'est deplace d'une
    camera a l'autre : l'angle entre les deux axes de visee (le roulis seul
    ne le deplace pas)."""
    a, b = camera_matrix(*cam0)[2], camera_matrix(*cam1)[2]
    return math.atan2(math.sqrt(_dot(_cross(a, b), _cross(a, b))), _dot(a, b))


def camera_rotated(cam, axis, angle: float) -> tuple[float, float, float]:
    """La camera dont l'image a tourne de `angle` autour d'un axe de la camera
    (x : vers la droite de l'ecran, y : vers le haut, z : vers l'oeil)."""
    m = _mul(_axis_rotation(axis, angle), camera_matrix(*cam))
    return camera_angles(m, cam[0], cam[2])


def camera_spin(cam0, cam1, seconds: float):
    """La vitesse de rotation (un vecteur du repere de la camera, en radians
    par seconde) qui mene de cam0 a cam1 en `seconds` (l'elan du glisser)."""
    axis, angle = _between(cam0, cam1)
    w = angle / max(1e-9, seconds)
    return axis[0] * w, axis[1] * w, axis[2] * w


def camera_spun(cam, spin, dt: float) -> tuple[float, float, float]:
    """La camera apres dt secondes de la vitesse de rotation `spin`."""
    w = math.sqrt(_dot(spin, spin))
    if w < 1e-15:
        return cam
    m = _mul(_axis_rotation((spin[0] / w, spin[1] / w, spin[2] / w), w * dt), camera_matrix(*cam))
    return camera_angles(m, cam[0], cam[2])


def ground_scale(dist: float, focal: float) -> float:
    """Pixels a l'ecran par radian de sol, au centre de la vue."""
    return focal / max(1e-6, dist - 1.0)
