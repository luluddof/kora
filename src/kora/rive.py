"""LA RIVE : un camp ne se dessine pas dans l'eau (le style reel, 2026-12-22).

Une bande campe a son point ; le terrain realiste y peint parfois un cours
d'eau, et les tentes etaient posees dessus. Ici : de combien ecarter le DESSIN
d'une unite arretee (ou d'un lieu), et de quel cote, pour qu'elle soit au bord
de l'eau. Le jeu n'en sait rien : la place de la bande ne change pas, et les
clics suivent le dessin (layout.band_screen_positions, la seule source des
places, s'en sert).

  - `preparer` (render, sous l'ecran de chargement) garde sur la partie les
    lits de la carte (reel.ribbons, ceux que la carte graphique peint) ;
  - `cote` : pour un point du monde, une fois : de quel cote aller (jamais
    dans la mer), et la place seche que l'on y trouve, de plus en plus loin ;
  - `ecart` : pour une figure de tant de pixels, de combien de cases : ce
    qu'il faut pour qu'elle tienne au sec, pas plus. Vue de plus haut, la
    figure couvre tout le pays : l'ecart s'efface (de FIN_PRES a FIN_LOIN),
    sans saut ;
  - `suivre` : une bande qui part ou qui s'arrete rejoint son bord en DUREE
    secondes.
Sans pygame. N'existe pas dans le style ancien (rien n'est prepare).
"""

from __future__ import annotations

import math
import time

import numpy as np

from src.kora import points
from src.kora.world import is_passable

_clock = time.perf_counter

# Ce qu'une figure couvre autour de son point (son pied est un peu plus bas,
# ses tentes montent : a peu pres un cercle), en part de sa demi-largeur.
COUVRE = 0.95
# Au plus tant de pixels d'ecart : la bande reste chez elle.
PLUS = 38.0
FIN_PRES, FIN_LOIN = 1.17, 1.32
DUREE = 0.35
# On cherche les lits a tant de cases du point, et une place au sec a tant de
# cases au plus, par pas de PAS cases.
PORTEE = 3.2
LOIN = 1.5
PAS = 0.075


def preparer(state, planet, lits_de) -> None:
    """Les lits de cette carte (une fois : un tiers de seconde ; `lits_de` :
    reel.ribbons)."""
    if "_lits" in state.__dict__:
        return
    lits = planet.__dict__.get("_lits")
    if lits is None:
        lits = planet.__dict__["_lits"] = lits_de(planet)
    state.__dict__["_lits"] = lits
    state.__dict__["_rives"] = {}


def _autour(state, col: float, row: float):
    """Les lits pres d'un point, en cases (x a l'est, y au SUD) : (les
    debuts, les bouts, les demi-largeurs)."""
    w, h = state.world.width, state.world.height
    lon, lat = (col + 0.5) * (2 * math.pi / w) - math.pi, math.pi / 2 - row * (math.pi / max(1, h - 1))
    cl, sl, co, so = math.cos(lat), math.sin(lat), math.cos(lon), math.sin(lon)
    lits, pas = state.__dict__["_lits"], 2 * math.pi / w
    p = np.array((cl * so, sl, cl * co), np.float32)
    pres = lits[lits[:, :3] @ p > math.cos(PORTEE * pas)]
    est, sud = np.array((co, 0.0, -so)), np.array((sl * so, -cl, sl * co))
    a = np.stack([(pres[:, :3] - p) @ est, (pres[:, :3] - p) @ sud], -1) / pas
    b = np.stack([(pres[:, 3:6] - p) @ est, (pres[:, 3:6] - p) @ sud], -1) / pas
    return a, b, (pres[:, 6] + pres[:, 7]) * 0.5


def _au_sec(a, b, demi, q) -> np.ndarray:
    """La distance de chaque point de q (n, 2) a l'eau la plus proche."""
    ab, x, y = b - a, q[:, :1] - a[:, 0], q[:, 1:] - a[:, 1]
    t = np.clip((x * ab[:, 0] + y * ab[:, 1]) / np.maximum((ab * ab).sum(1), 1e-9), 0.0, 1.0)
    return (np.hypot(x - t * ab[:, 0], y - t * ab[:, 1]) - demi).min(1)


def _sec(state, col: float, row: float) -> bool:
    world = state.world
    h = world.canonicalize(points.cell_of(world, *points.from_colrow(col, row)))
    return h is not None and is_passable(world.terrain(h))


def cote(state, col: float, row: float):
    """None (pas d'eau pres d'ici), ou (la direction (est, sud), la place
    seche a 0, PAS, 2 PAS... cases de ce cote : jamais moins qu'avant)."""
    memo = state.__dict__.get("_rives")
    if memo is None:
        return None
    cle = (round(col, 2), round(row, 2))
    if cle in memo:
        return memo[cle]
    if len(memo) > 4000:
        memo.clear()
    out = None
    a, b, demi = _autour(state, col, row)
    if len(a) and _au_sec(a, b, demi, np.zeros((1, 2)))[0] < 1.0:
        cl = max(0.2, math.cos(math.pi / 2 - row * math.pi / max(1, state.world.height - 1)))
        ou = np.arange(0, LOIN + PAS / 2, PAS)
        best = None
        tours = np.arange(16) * math.pi / 8
        dirs = np.stack([np.cos(tours), np.sin(tours)], -1)
        places = np.maximum.accumulate(_au_sec(a, b, demi, (dirs[:, None] * ou[:, None]).reshape(-1, 2)).reshape(16, -1), 1)
        for v, place in zip(dirs, places):
            # Le chemin qu'il faut pour des figures de trois tailles ; un peu
            # moins bien au sud : le haut des tentes y cache l'eau.
            cout = sum(float(ou[np.argmax(place >= r)]) if place[-1] >= r else LOIN + r - float(place[-1]) for r in (0.35, 0.6, 0.85)) + 0.12 * float(v[1])
            if (best is None or cout < best) and all(_sec(state, col + v[0] * t / cl, row + v[1] * t) for t in (0.4, 0.8)):
                best, out = cout, (float(v[0]), float(v[1]), place)
    memo[cle] = out
    return out


def _pente(x: float, a: float, b: float) -> float:
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def ecart(state, col: float, row: float, rx: float, case: float, dist: float) -> tuple:
    """(colonnes, rangees) dont ecarter une figure de demi-largeur `rx`
    pixels, a `case` pixels par case, vue de `dist`."""
    force = 1.0 - _pente(dist, FIN_PRES, FIN_LOIN)
    c = cote(state, col, row) if force > 0 else None
    if c is None:
        return 0.0, 0.0
    vx, vy, place = c
    # Le premier endroit ou elle tient au sec ; nulle part : le plus sec.
    veut = min(rx * COUVRE / case, float(place[-1]))
    i = int(np.argmax(place >= veut - 1e-6))
    t = float(i)
    if i and place[i] > place[i - 1]:
        t -= (float(place[i]) - veut) / float(place[i] - place[i - 1])
    t = min(t * PAS, PLUS / case) * force
    w, h = state.world.width, state.world.height
    lat = math.pi / 2 - row * (math.pi / max(1, h - 1))
    return t * vx / max(0.2, math.cos(lat)), t * vy * 2.0 * (h - 1) / w


def suivre(state, cle, col: float, row: float, arretee: bool) -> tuple:
    """(la part de l'ecart a prendre (0..1), le point dont on suit la rive).
    Une unite deja la a la premiere image est a sa place."""
    if "_lits" not in state.__dict__:
        return 0.0, col, row
    livre = state.__dict__.setdefault("_rive_unites", {})
    now = _clock()
    vieux = livre.get(cle)
    if vieux is None:
        livre[cle] = (arretee, now - DUREE, col, row)
        return (1.0 if arretee else 0.0), col, row
    etait, quand, c, r = vieux
    if arretee != etait:
        # Elle change d'avis en chemin : elle repart d'ou elle en est.
        fait = min(1.0, (now - quand) / DUREE)
        quand = now - DUREE * (1.0 - fait)
    if arretee:
        c, r = col, row
    livre[cle] = (arretee, quand, c, r)
    u = _pente(now - quand, 0.0, DUREE)
    return (u if arretee else 1.0 - u), c, r


def lieu(state, col: float, row: float, rx: float, case: float, dist: float) -> tuple:
    """Le point ou dessiner un lieu (un campement, un village dont on se
    souvient) : ecarte comme l'unite qui y est."""
    if "_lits" not in state.__dict__:
        return col, row
    dc, dr = ecart(state, col, row, rx, case, dist)
    return col + dc, row + dr


def echelle(dist: float) -> float:
    """La taille des figures a ce recul (figures.niveaux) : un peu plus grandes
    quand on se penche, plus petites des que l'on monte ; le monde reste
    grand, et les nombres (qui ne changent pas) lisibles."""
    return 1.0 + 0.20 * (1.0 - _pente(dist, 1.032, 1.075)) - 0.42 * _pente(dist, 1.082, 1.235) - 0.14 * _pente(dist, 1.235, 1.40)


def rayon(village: bool, gens: int, dist: float) -> float:
    """La demi-largeur d'une figure arretee, a peu pres (figures.rayon : ce
    module n'a pas les images)."""
    base = 40.0 if village else (24.0 if gens < 36 else 30.0)
    return base * echelle(dist)


# L'ellipse d'une figure au sol : sa hauteur pour sa largeur (figures.APLAT).
PLAT = 0.67
# Le recul ou les figures deviennent des points (figures.BORNES).
POINTS = 1.40


def actif(state) -> bool:
    """Le style reel dessine-t-il cette partie ? (preparer est passe.)"""
    return "_lits" in state.__dict__


def ecarter(vrai: dict, spots: dict, poses: dict, tailles: dict) -> dict:
    """LES FIGURES ARRETEES SE RANGENT AUTOUR DU VILLAGE, DU COTE OU ELLES SONT
    (2026-12-22, le testeur : "la troupe est a l'est, puis au sud-est, puis au
    nord", en pause, rien qu'en zoomant : les jetons ne s'ecartaient que vers
    le haut ou le bas). Une figure recule le long de la droite qui la joint a
    l'autre, assez pour ne pas la cacher ; un village ne bouge pas.

    vrai : {bande: (x, y)} a leurs points ; spots : {bande: (x, y, rayon)}
    sorties de l'eau (ecart) ; poses : la part posee de chacune (suivre ; un
    village : 1) ; tailles : sa demi-largeur, negative pour un village. Rend
    {bande: (x, y, rayon)}."""
    ids = [k for k in spots if poses.get(k, 0.0) > 0.0]
    if len(ids) < 2 or len(ids) > 300:
        return spots
    pos = {k: [spots[k][0], spots[k][1]] for k in ids}
    ids.sort(key=lambda k: (vrai[k][1], k))
    loin = 2.0 * max(abs(tailles[k]) for k in ids) + 6.0
    for _ in range(5):
        bouge = False
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                if vrai[b][1] - vrai[a][1] > loin:
                    break
                if abs(vrai[b][0] - vrai[a][0]) > loin:
                    continue
                ux, uy = vrai[b][0] - vrai[a][0], vrai[b][1] - vrai[a][1]
                if math.hypot(ux, uy) < 1.0:
                    ux, uy = 0.86, 0.50   # au meme point : devant, a droite
                    if tailles[b] < 0 <= tailles[a]:
                        ux, uy = -ux, -uy
                n = math.hypot(ux, uy)
                ux, uy = ux / n, uy / n
                # Ce que l'ellipse des deux occupe dans cette direction.
                large = 0.86 * (abs(tailles[a]) + abs(tailles[b])) / math.hypot(ux, uy / PLAT) + 4.0
                ici = (pos[b][0] - pos[a][0]) * ux + (pos[b][1] - pos[a][1]) * uy
                manque = large - ici
                if manque <= 0.5:
                    continue
                fixe_a, fixe_b = tailles[a] < 0, tailles[b] < 0
                pa = 0.0 if fixe_a and not fixe_b else (1.0 if fixe_b and not fixe_a else 0.5)
                pos[a][0] -= ux * manque * pa
                pos[a][1] -= uy * manque * pa
                pos[b][0] += ux * manque * (1.0 - pa)
                pos[b][1] += uy * manque * (1.0 - pa)
                bouge = True
        if not bouge:
            break
    out = dict(spots)
    for k in ids:
        out[k] = (pos[k][0], pos[k][1], spots[k][2])
    return out


def case_px(world, focal: float, dist: float) -> float:
    """Les pixels d'une case au milieu de la vue."""
    return focal * (2 * math.pi / world.width) / max(0.03, dist - 1.0)

