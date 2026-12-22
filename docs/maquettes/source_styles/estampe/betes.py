"""Les betes gravees dans la planche (l'inconnu) : leurs contours viennent du style voisin (../paroi/tampons.py, BETES),
ranges en champs de distance pour que le trait garde la meme finesse a tous les zooms.
Une image de 4 cases : mammouth, aurochs, cheval, spirale. R : distance au contour ; G : aux traits de l'interieur (unite : la boite de 100)."""
import sys, importlib.util
from pathlib import Path
import numpy as np
MOI = Path(__file__).resolve().parent
def donnees():
    src = (MOI.parent / "paroi/tampons.py").read_text(encoding="utf-8"); a = src.index("BETES = {"); b = src.index("\ndef gravure("); g = {}; exec(src[a:b], g); return g["BETES"]
def courbe(p, ferme=False, n=8):
    """Une courbe douce (Catmull-Rom) par les points."""
    p = np.array(p, float); q = np.vstack([p[-1:], p, p[:2]]) if ferme else np.vstack([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]]); out = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, n, endpoint=False)[:, None]; a, b, c, d = q[i - 1:i + 3]; out.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(out + [q[-2:-1]])
def segs(p): p = np.asarray(p, float); return np.hstack([p[:-1, :2], p[1:, :2]])
def dist(S, X, Y, r=None):
    d = np.full(X.shape, 1e9)
    for i, (x0, y0, x1, y1) in enumerate(S):
        ex, ey = x1 - x0, y1 - y0; t = np.clip(((X - x0) * ex + (Y - y0) * ey) / (ex * ex + ey * ey + 1e-9), 0, 1); q = np.hypot(X - x0 - t * ex, Y - y0 - t * ey); d = np.minimum(d, q - (0 if r is None else r[i]))
    return d
def dedans(P, X, Y):
    c = np.zeros(X.shape, bool)
    for (x0, y0), (x1, y1) in zip(P, np.roll(P, -1, 0)):
        if y0 != y1: c ^= ((y0 > Y) != (y1 > Y)) & (X < (x1 - x0) * (Y - y0) / (y1 - y0) + x0)
    return c
def signe(b, pattes, corps, X, Y):
    d = np.full(X.shape, 1e9)
    if corps: P = courbe(b["corps"], True); q = dist(segs(P), X, Y); d = np.where(dedans(P[:-1], X, Y), -q, q)
    for i in pattes: p = courbe(b["pattes"][i]); d = np.minimum(d, dist(segs(p), X, Y, p[:-1, 2]))
    return d
def atlas(G=320):
    f = MOI / "betes.npz"
    if f.exists(): return np.load(f)["a"]
    B = donnees(); Y, X = np.mgrid[0:G, 0:G]; X = (X + .5) / G * 120 - 10; Y = (Y + .5) / G * 120 - 25; out = []; r = np.random.default_rng(4)
    for nom in ("mammouth", "auroch", "cheval"):
        b = B[nom]; pres = signe(b, (0, 2), True, X, Y); loin = signe(b, (1, 3), False, X, Y)
        R = np.minimum(np.abs(pres), np.where(pres > .8, np.abs(loin), 1e9)); T = []; W = []
        for t in b["traits"] + ([b["defense"]] if "defense" in b else []): p = courbe(t); T.append(segs(p)); W.append(p[:-1, 2] * .55)
        g = dist(np.vstack(T), X, Y, np.concatenate(W)); x, y = b["oeil"]; g = np.minimum(g, np.hypot(X - x, Y - y) - .7)
        P = courbe(b["corps"], True); my = np.median(P[:, 1]); H = []   # le ventre et l'echine : des hachures, comme un coup de gouge
        for x, y in P[P[:, 1] > my + 2][::3]: H.append((x + r.uniform(-1, 1), y - 1.2, x + 1.6 + r.uniform(0, 1.5), y - r.uniform(4, 9)))
        for x, y in P[P[:, 1] < my - 6][::4]: H.append((x, y + 1.4, x + r.uniform(1, 2.6), y + r.uniform(3.5, 7)))
        g = np.minimum(g, np.where(pres < 0, dist(H, X, Y), 1e9)); out.append((R, g, pres))
    a = np.arctan2(Y - 35, X - 50); q = np.hypot(X - 50, Y - 35); sp = np.abs((q / 7.2 - a / (2 * np.pi)) % 1 - .5) * 7.2; R = np.where(q < 37, sp, 1e9); R = np.minimum(R, np.abs(q - 41)); g = np.abs(q - 45.5); out.append((R, g, q - 45.5))
    im = np.hstack([np.stack([np.clip(k, -30, 30) for k in o], -1) for o in out]).astype(np.float32); np.savez_compressed(f, a=im); return im
if __name__ == "__main__":
    a = atlas(); print(a.shape); import pygame
    v = np.clip(1 - np.abs(a[..., 0]) / .8, 0, 1) * 255; w = np.clip(1 - a[..., 1] / .5, 0, 1) * 180; m = np.maximum(v, w); s = pygame.Surface((a.shape[1], a.shape[0])); pygame.surfarray.blit_array(s, np.repeat(m.T[..., None], 3, 2).astype(np.uint8)); pygame.image.save(s, str(MOI / "essais/betes.png"))
