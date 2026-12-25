"""LE COURS DES RIVIERES DU STYLE REALISTE (2026-12-22) : les cases de riviere
du monde (world.rivers : le sens, la taille) en lignes courbes.

river_lines : pour chaque case de riviere, sa courbe (du milieu d'un pas au
milieu du suivant, en passant pres du centre de la case en aval, comme
globe_draw.Planet.draw_rivers), avec de petits meandres (meander), sa
demi-largeur et son chemin jusqu'a l'embouchure. Dans LE PLAN DES CASES
(colonnes et rangees, AVANT la deformation du terrain, globe.warp) : la
cuisson du relief (tools/cuire_relief.py) creuse les vallees sous les memes
lignes que le jeu dessine (reel_gl). Du numpy, pas de pygame.
"""

from __future__ import annotations

import math

import numpy as np

from src.kora.globe import HEX_ROW_SHIFT, _Lcg
from src.kora.world import NEIGHBOR_DELTAS

# La demi-largeur d'un ruisseau, d'une riviere, d'un fleuve, en cases.
HALF_WIDTH = (0.0, 0.034, 0.070, 0.130)
# Les points d'une courbe (assez pour ses meandres de pres).
STEPS = 13
# Un cours qui finit a terre va jusqu'a l'eau si elle est a tant de cases.
MOUTH_REACH = 5
# Les meandres : (longueur d'onde en cases, ampleur en cases, ondes).
MEANDERS = ((2.7, 0.13, 6), (1.15, 0.065, 6), (0.55, 0.030, 5))


def _meander_waves(width: int) -> list:
    out = []
    for axis in (0, 1):
        terms = []
        for n, (length, amp, count) in enumerate(MEANDERS):
            rnd = _Lcg(97 + 13 * n + axis)
            for _ in range(count):
                turn = rnd.uniform(0.0, 2.0 * math.pi)
                f = 2.0 * math.pi / (length * rnd.uniform(0.8, 1.3))
                # Un nombre entier d'ondes autour du monde : pas de couture.
                cycles = round(math.cos(turn) * f * width / (2.0 * math.pi))
                terms.append((2.0 * math.pi * cycles / max(1, width), math.sin(turn) * f, rnd.uniform(0.0, 6.2832), amp * math.sqrt(2.0 / count)))
        out.append(terms)
    return out


def meander(x: np.ndarray, y: np.ndarray, width: int) -> tuple[np.ndarray, np.ndarray]:
    """Le petit ecart (en cases) d'un point du cours : il ne depend que du
    lieu, deux cours qui se rejoignent restent donc joints."""
    wx, wy = _meander_waves(width)
    dx = sum(w * np.sin(a * x + b * y + p) for a, b, p, w in wx)
    dy = sum(w * np.sin(a * x + b * y + p) for a, b, p, w in wy)
    return dx, dy


def downstream(grid: np.ndarray):
    """Les cases de riviere (rangees, colonnes) et leur case en aval."""
    height, width = grid.shape
    rr, cc = np.nonzero(grid)
    k = (grid[rr, cc] & 7).astype(np.int64) - 1
    dq = np.array([d[0] for d in NEIGHBOR_DELTAS])[k]
    dr = np.array([d[1] for d in NEIGHBOR_DELTAS])[k]
    raw = rr + dr
    nr = np.clip(raw, 0, height - 1)
    nc = (cc + dq + (raw - (raw & 1)) // 2 - (rr - (rr & 1)) // 2) % width
    return rr, cc, nr, nc


def to_mouth(grid: np.ndarray, rr, cc, nr, nc) -> np.ndarray:
    """Pour chaque case de riviere, son chemin (en cases) jusqu'a la case qui
    recoit l'eau (la mer, un lac)."""
    height, width = grid.shape
    where = np.full((height, width), -1, dtype=np.int64)
    where[rr, cc] = np.arange(len(rr))
    to = where[nr, nc]
    left = np.ones(len(rr), dtype=np.float32)
    jump = to.copy()
    # Le saut de deux en deux (les plus longs cours en une douzaine de tours).
    for _ in range(24):
        on = jump >= 0
        if not on.any():
            break
        left[on] += left[jump[on]]
        jump[on] = jump[jump[on]]
    return left


def to_the_sea(grid: np.ndarray, water: np.ndarray) -> np.ndarray:
    """Les rivieres telles qu'on les DESSINE : la moitie des cours du monde
    s'arretent dans un marais ou sur la cote, a une ou deux cases de l'eau ;
    ils vont ici jusqu'a elle (MOUTH_REACH cases au plus, par le plus court
    chemin). Le jeu, lui, garde ses cases (world.rivers) : rien ne change."""
    height, width = grid.shape
    out = grid.copy()
    rr, cc, nr, nc = downstream(grid)
    last = (grid[nr, nc] == 0) & ~water[nr, nc]

    def step(a, k):
        r = a[0] + NEIGHBOR_DELTAS[k][1]
        return r, (a[1] + NEIGHBOR_DELTAS[k][0] + (r - (r & 1)) // 2 - (a[0] - (a[0] & 1)) // 2) % width

    def mouth(a):
        # La ou finit le cours qui passe par cette case.
        for _ in range(width):
            if not out[a]:
                break
            a = step(a, int(out[a] & 7) - 1)
        return a

    for r, c, size in sorted(zip(nr[last].tolist(), nc[last].tolist(), (grid[rr, cc][last] >> 3).tolist()), key=lambda e: -e[2]):
        if out[r, c]:
            continue  # deux cours finissaient ici : le plus grand l'a mene
        came = {(r, c): None}
        ring, goal = [(r, c)], None
        for _ in range(MOUTH_REACH):
            after = []
            for a in ring:
                for k in range(6):
                    b = step(a, k)
                    if b in came or not 0 <= b[0] < height:
                        continue
                    # Un autre cours qui, lui, va a l'eau, fait aussi l'affaire.
                    if out[b] and not water[mouth(b)]:
                        continue
                    came[b] = (a, k)
                    if water[b] or out[b]:
                        goal = b
                        break
                    after.append(b)
                if goal:
                    break
            if goal:
                break
            ring = after
        while goal and came[goal]:
            goal, k = came[goal]
            out[goal] = (size << 3) | (k + 1)
    return out


def river_lines(grid: np.ndarray) -> dict:
    """Les courbes : "x", "y" (n, STEPS), en cases ; "half" : la demi-largeur ;
    "turn" : la direction du cours, sans ses meandres ; "hold" : un
    affluent s'efface (1 a 0) sur les deux dernieres cases avant de se jeter ;
    "size" (n) ; "cell"
    (n, 2) : la case (rangee, colonne)."""
    height, width = grid.shape
    empty = np.zeros((0, STEPS), dtype=np.float32)
    if not grid.any():
        return {"x": empty, "y": empty, "half": empty, "turn": empty, "hold": empty, "size": np.zeros(0, np.uint8), "cell": np.zeros((0, 2), np.int64)}
    rr, cc, nr, nc = downstream(grid)
    size = (grid[rr, cc] >> 3).astype(np.int64)
    down = grid[nr, nc]
    nr2, nc2 = nr.copy(), nc.copy()
    flows = down > 0
    if flows.any():
        # La case en aval de l'aval (elle-meme si l'eau s'arrete la).
        look = np.full((height, width), -1, dtype=np.int64)
        look[rr, cc] = np.arange(len(rr))
        nxt = look[nr[flows], nc[flows]]
        nr2[flows], nc2[flows] = nr[nxt], nc[nxt]

    def near(x, ref):
        return ref + (x - ref + width / 2.0) % width - width / 2.0

    # LE LIT LISSE : le centre de chaque case tire vers le milieu de son
    # amont et de son aval (moins de zigzag), sans quitter la case.
    px = np.tile(np.arange(width, dtype=np.float64), (height, 1))
    py = np.repeat(np.arange(height, dtype=np.float64)[:, None], width, axis=1)
    px += np.where(np.arange(height)[:, None] & 1, HEX_ROW_SHIFT, -HEX_ROW_SHIFT)
    gx, gy = px.copy(), py.copy()
    up = np.full((height, width), -1, dtype=np.int64)
    order = np.argsort(size, kind="stable")
    up[nr[order], nc[order]] = order
    main = up[rr, cc]
    inner = (main >= 0) & flows
    here, over = (rr[inner], cc[inner]), (rr[main[inner]], cc[main[inner]])
    down_ = (nr[inner], nc[inner])
    for _ in range(3):
        sx = 0.5 * gx[here] + 0.25 * (near(gx[over], gx[here]) + near(gx[down_], gx[here]))
        sy = 0.5 * gy[here] + 0.25 * (gy[over] + gy[down_])
        gx[here] = np.clip(sx, px[here] - 0.42, px[here] + 0.42)
        gy[here] = np.clip(sy, py[here] - 0.42, py[here] + 0.42)

    def centre(r, c):
        return gx[r, c], gy[r, c]

    ax, ay = centre(rr, cc)
    bx, by = centre(nr, nc)
    qx, qy = centre(nr2, nc2)
    bx = near(bx, ax)
    qx = near(qx, bx)
    m1x, m1y = (ax + bx) / 2, (ay + by) / 2
    m2x, m2y = (bx + qx) / 2, (by + qy) / 2
    t = np.linspace(0.0, 1.0, STEPS)[None, :]
    x = (1 - t) ** 2 * m1x[:, None] + 2 * (1 - t) * t * bx[:, None] + t * t * m2x[:, None]
    y = (1 - t) ** 2 * m1y[:, None] + 2 * (1 - t) * t * by[:, None] + t * t * m2y[:, None]
    # Combien de cases avant de se jeter dans un cours plus grand (loin : 9).
    look = np.full((height, width), -1, dtype=np.int64)
    look[rr, cc] = np.arange(len(rr))
    ahead = np.where(flows, look[nr, nc], -1)
    gap = np.where(flows & (up[nr, nc] != np.arange(len(rr))), 0.0, 9.0)
    for _ in range(3):
        gap = np.minimum(gap, np.where(ahead >= 0, gap[ahead], 9.0) + 1.0)
    hold = np.clip((gap[:, None] - t) / 2.0, 0.0, 1.0)
    half_of = np.array(HALF_WIDTH)
    w0 = half_of[size]
    down_size = (down >> 3).astype(np.int64)
    w1 = np.where(flows, half_of[down_size], w0 * 1.25)
    half = w0[:, None] + (w1 - w0)[:, None] * t
    # Les sources (aucune case ne s'y jette) : un trait de leur centre.
    fed = np.zeros((height, width), dtype=bool)
    fed[nr, nc] = True
    src = ~fed[rr, cc]
    sx = ax[src, None] + (m1x - ax)[src, None] * t
    sy = ay[src, None] + (m1y - ay)[src, None] * t
    sh = w0[src, None] * (0.35 + 0.65 * t)
    x, y = np.concatenate([x, sx]), np.concatenate([y, sy])
    half, hold = np.concatenate([half, sh]), np.concatenate([hold, np.repeat(hold[src, :1], STEPS, axis=1)])
    size = np.concatenate([size, size[src]])
    cell = np.stack([np.concatenate([rr, rr[src]]), np.concatenate([cc, cc[src]])], axis=1)
    # La direction (l'angle dans le plan de la carte, une largeur en long comme
    # en large) : ce qu'un pays longe, ses meandres n'y changent rien.
    flat = np.maximum(0.12, np.cos(math.pi / 2.0 - cell[:, :1] * math.pi / max(1, height - 1)))
    turn = np.arctan2(np.gradient(y, axis=1), np.gradient(x, axis=1) * flat)
    dx, dy = meander(x, y, width)
    return {
        "x": (x + dx).astype(np.float32), "y": (y + dy).astype(np.float32), "half": half.astype(np.float32),
        "turn": turn.astype(np.float32), "hold": hold.astype(np.float32),
        "size": size.astype(np.uint8), "cell": cell,
    }
