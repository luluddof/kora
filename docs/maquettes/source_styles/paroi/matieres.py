"""LES TROIS SUPPORTS (la paroi, l'enduit, le bronze) : des textures qui se repetent sans couture,
fabriquees une fois (numpy) et gardees dans matiere_*.npz.
Chaque support = deux images 2048 x 2048 a quatre voies :
  A : relief (hauteur 0..1), grain fin, tache (grandes zones claires ou sombres), trait (coups de main)
  B : fente (fissures), veine (coulures blanches, eclats), point (mouchetis), relief fin"""
from pathlib import Path
import numpy as np
ICI = Path(__file__).resolve().parent
N = 2048


def onde(rng, lo, hi, beta=1.0, ax=1.0, ay=1.0, n=N):
    """Un bruit qui se repete, fait d'ondes : de lo a hi tours par image ; ax, ay : etire."""
    fy = np.fft.fftfreq(n, 1 / n)[:, None] * ay
    fx = np.fft.rfftfreq(n, 1 / n)[None] * ax
    f = np.sqrt(fx * fx + fy * fy)
    amp = np.where(f > 0, np.maximum(f, 1e-3) ** -beta, 0) / (1 + (f / hi) ** 8) * (1 - np.exp(-((f / lo) ** 4)))
    s = amp * np.exp(2j * np.pi * rng.random(amp.shape))
    a = np.fft.irfft2(s, s=(n, n))
    a -= a.mean()
    return (a / a.std()).astype(np.float32)


def cellules(rng, k, warp=None, n=N, lignes=False):
    """Worley qui se repete : F1, F2 et le numero de la cellule. warp : (dx, dy) en parts de cellule."""
    pts = rng.random((k, k, 2)).astype(np.float32)
    ids = rng.random((k, k)).astype(np.float32)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) * (k / n)
    if warp is not None:
        x, y = x + warp[0], y + warp[1]
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    f1 = np.full((n, n), 9.0, np.float32); f2 = f1.copy(); who = np.zeros((n, n), np.float32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            cx, cy = ix + ox, iy + oy
            p = pts[cy % k, cx % k]
            d = np.hypot(cx + p[..., 0] - x, cy + p[..., 1] - y)
            near = d < f1
            f2 = np.where(near, f1, np.minimum(f2, d)); who = np.where(near, ids[cy % k, cx % k], who); f1 = np.where(near, d, f1)
    return f1, f2, who


def lisse(a, r):
    """Un flou qui se repete (gaussien, en pixels)."""
    n = a.shape[0]
    fy = np.fft.fftfreq(n)[:, None]; fx = np.fft.rfftfreq(n)[None]
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * r) ** 2 * (fx * fx + fy * fy)), s=a.shape).astype(np.float32)


def fissures(rng, combien, long, larg, n=N, branche=0.012, vire=0.22):
    """Des fissures : une ligne qui hesite, qui s'amincit, qui se ramifie. Rend 0..1 (1 : le fond)."""
    out = np.zeros((n, n), np.float32)
    pile = []
    for _ in range(combien):
        pile.append((rng.random() * n, rng.random() * n, rng.random() * 2 * np.pi, long * rng.uniform(.6, 1.3), larg * rng.uniform(.7, 1.2)))
    while pile:
        x, y, a, reste, w = pile.pop()
        a0 = a; total = reste; saut = 0
        while reste > 0 and w > .35:
            if saut <= 0:
                a = a0 + rng.normal() * vire * 2.2; saut = rng.uniform(8, 60)
            saut -= 1
            a += rng.normal() * .10
            x += np.cos(a); y += np.sin(a); reste -= 1
            ww = w * (.35 + .65 * min(1, reste / total * 2.2)) * (0.75 + .25 * np.sin(reste * .11))
            r = int(ww + 2)
            X, Y = int(x), int(y)
            for j in range(-r, r + 1):
                for i in range(-r, r + 1):
                    d = np.hypot(X + i - x, Y + j - y)
                    v = min(1.0, max(0.0, ww - d + .5))
                    if v > 0:
                        q = ((Y + j) % n, (X + i) % n)
                        if v > out[q]: out[q] = v
            if rng.random() < branche:
                pile.append((x, y, a + rng.choice([-1, 1]) * rng.uniform(.5, 1.1), reste * rng.uniform(.25, .6), ww * .7))
    return out


def n01(a, k=2.2):
    return np.clip(a / (2 * k) + .5, 0, 1)


def paroi():
    """Calcaire de grotte : des bosses rondes (mamelons), des cupules, des coulures de calcite, des fissures."""
    r = np.random.default_rng(7)
    w = (onde(r, 2, 14, 1.2) * .34, onde(r, 2, 14, 1.2) * .34)
    f1, f2, _ = cellules(r, 6, w)
    bosse = 1 - np.clip(f1, 0, 1) ** 1.6
    w2 = (onde(r, 6, 40, 1.2) * .3, onde(r, 6, 40, 1.2) * .3)
    g1, g2, _ = cellules(r, 19, w2)
    cupule = np.clip(g1, 0, 1) ** 1.5          # des creux ronds, des aretes entre eux
    grand = n01(onde(r, 1.5, 7, 1.6))
    moyen = n01(onde(r, 10, 60, 1.3))
    fin = n01(onde(r, 60, 420, .7))
    drap = n01(onde(r, 8, 60, 1.0, ax=1.0, ay=9.0))   # des plis verticaux
    zone_drap = np.clip((n01(onde(r, 1.5, 5, 1.5)) - .5) * 5, 0, 1)
    h = .46 * lisse(bosse, 9) + .13 * lisse(cupule, 2.5) + .30 * grand + .11 * moyen + .10 * drap * zone_drap
    fe = fissures(r, 9, 620, 2.6)
    trous = np.clip((n01(onde(r, 30, 150, 1.2)) - .86) * 9, 0, 1) * np.clip((n01(onde(r, 2, 9, 1.2)) - .48) * 5, 0, 1)
    h = h - .055 * lisse(fe, 1.0) - .05 * lisse(trous, 1.5)
    h = (h - h.min()) / (h.max() - h.min())
    grain = n01(onde(r, 90, 900, .35), 2.4)
    tache = n01(onde(r, 1.5, 24, 1.45), 2.0)
    trait = n01(onde(r, 12, 160, .8, ax=1.0, ay=.16), 2.2)       # coups de main, presque horizontaux
    veine = np.clip((n01(onde(r, 5, 90, 1.0, ax=1.0, ay=14.0)) - .60) * 4.2, 0, 1) * np.clip((n01(onde(r, 1.5, 7, 1.4)) - .52) * 5, 0, 1)
    point = np.clip((n01(onde(r, 220, 900, .1)) - .70) * 6, 0, 1)
    return np.stack([h, grain, tache, trait], -1), np.stack([np.clip(fe + .5 * trous, 0, 1), veine, point, fin], -1)


def enduit():
    """Mur de maison : dessous la brique crue et la paille ; dessus l'enduit lisse, ses coups de paume, son fin craquele."""
    r = np.random.default_rng(23)
    # la paume : des arcs larges qui se recouvrent
    h = np.zeros((N, N), np.float32)
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    for i in range(150):
        cx, cy, R = r.random() * N, r.random() * N, r.uniform(260, 620); a0 = r.uniform(0, 2 * np.pi); L = r.uniform(80, 170); da = r.uniform(.3, .6)
        mx, my = cx + R * np.cos(a0), cy + R * np.sin(a0)      # le milieu de l'arc : la fenetre autour
        s = int(R * da + L) + 4
        ys = (np.arange(int(my) - s, int(my) + s)); xs = (np.arange(int(mx) - s, int(mx) + s))
        ys = ys[:N]; xs = xs[:N]
        Y, X = np.meshgrid(ys.astype(np.float32), xs.astype(np.float32), indexing="ij")
        d = np.hypot(X - cx, Y - cy) - R; an = np.angle(np.exp(1j * (np.arctan2(Y - cy, X - cx) - a0)))
        m = np.clip(1 - (d / L) ** 2, 0, 1) * np.clip((da - np.abs(an)) * 5, 0, 1)
        q = np.ix_(ys % N, xs % N); prof = .5 + .5 * d / L + .035 * np.sin(d * .16 + r.random() * 6)
        h[q] = h[q] * (1 - .8 * m) + .8 * m * prof
    h = lisse(h, 5)
    grand = n01(onde(r, 1.2, 5, 1.6)); grain = n01(onde(r, 120, 900, .3), 2.4)
    f1, f2, _ = cellules(r, 13, (onde(r, 6, 60, 1.1) * .22, onde(r, 6, 60, 1.1) * .22))
    craq = np.clip(1 - (f2 - f1) * 34, 0, 1) * np.clip((n01(onde(r, 2, 9, 1.2)) - .50) * 5, 0, 1)
    fe = np.clip(fissures(r, 5, 520, 1.9) + .75 * craq, 0, 1)
    relief = .26 * h + .60 * grand + .11 * n01(onde(r, 8, 40, 1.2)) - .03 * lisse(fe, 1)
    relief = (relief - relief.min()) / (relief.max() - relief.min())
    tache = n01(onde(r, 1.5, 18, 1.5), 2.0)
    trait = n01(onde(r, 14, 260, .7, ax=.12, ay=1.0), 2.2)      # les poils du pinceau, horizontaux
    # la brique crue (vue dans l'ombre) : des assises, la paille
    K = 12; by = (y / N * K); rang = np.floor(by); bx = x / N * 6 + .5 * (rang % 2) + .022 * onde(r, 3, 20, 1.2)
    jy = np.abs(by - rang - .5 + .022 * onde(r, 3, 20, 1.2)); jx = np.abs(bx - np.floor(bx) - .5)
    brique = np.clip((.5 - jy) * 11, 0, 1) * np.clip((.5 - jx) * 22, 0, 1)
    brique = lisse(brique, 5) * .8 + .2 * n01(onde(r, 6, 60, 1.1))
    point = np.clip((n01(onde(r, 60, 900, .1, ax=.25, ay=1.6)) - .73) * 7, 0, 1)
    return np.stack([relief, grain, tache, trait], -1), np.stack([fe, brique, point, n01(onde(r, 60, 420, .7))], -1)


def bronze():
    """Bronze battu : des coups de marteau, des rayures, une patine vert-de-gris par plaques."""
    r = np.random.default_rng(41)
    f1, f2, who = cellules(r, 58, (onde(r, 6, 40, 1.2) * .20, onde(r, 6, 40, 1.2) * .20))
    coup = np.clip(f1, 0, 1) ** 2 + .25 * who
    grand = n01(onde(r, 1.2, 5, 1.6)); grain = n01(onde(r, 120, 900, .3), 2.4)
    h = .19 * lisse(coup, 6.5) + .62 * grand + .10 * n01(onde(r, 8, 60, 1.2))
    h = (h - h.min()) / (h.max() - h.min())
    ray = n01(onde(r, 60, 900, .2, ax=.05, ay=1.0), 2.3)
    tache = n01(onde(r, 2, 60, 1.25), 2.0)
    fe = fissures(r, 14, 260, 1.0, vire=.05, branche=0)
    patine = np.clip((n01(onde(r, 2, 120, 1.05)) - .50) * 4, 0, 1)
    point = np.clip((n01(onde(r, 160, 900, .1)) - .72) * 7, 0, 1)
    return np.stack([h, grain, tache, ray], -1), np.stack([fe, patine, point, n01(onde(r, 60, 420, .7))], -1)


def charger(nom, refaire=False):
    f = ICI / f"matiere_{nom}.npz"
    if refaire or not f.exists():
        a, b = {"paroi": paroi, "enduit": enduit, "bronze": bronze}[nom]()
        np.savez_compressed(f, a=a.astype(np.float16), b=(np.clip(b, 0, 1) * 255).astype(np.uint8))
    z = np.load(f)
    return z["a"], z["b"]


if __name__ == "__main__":
    import sys, time, os
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    import pygame
    for nom in sys.argv[1:] or ("paroi", "enduit", "bronze"):
        t = time.time(); a, b = charger(nom, True)
        h = a[..., 0].astype(np.float32); gx = np.roll(h, -2, 1) - np.roll(h, 2, 1); gy = np.roll(h, -2, 0) - np.roll(h, 2, 0)
        l = np.clip(.62 - (gx + gy) * 14, 0, 1)
        im = np.concatenate([np.repeat((l * 255)[..., None], 3, -1)[::2, ::2], (np.stack([a[..., 2], a[..., 3], b[..., 0] / 255], -1) * 255)[::2, ::2], (b[..., 1:4])[::2, ::2]], 1).astype(np.uint8)
        pygame.image.save(pygame.surfarray.make_surface(im[:700].transpose(1, 0, 2)), str(ICI / f"voir_{nom}.png")); print(nom, round(time.time() - t, 1), "s")
