"""L'essai de zoom : 16 images regulieres (partie an20, 1.6 -> 4.0), sans interface.
   python zoom.py [v1]   -> zoom_01.png .. zoom_16.png (v1 : l'ancien programme, dans essais/, pour comparer)
Mesure : chaque image est comparee a la precedente, RECALEE par la vraie camera ; un saut se voit comme un pic."""
import sys, estampe as M, pygame, numpy as np, math
v1 = "v1" in sys.argv; lire = M.Path.read_text
if v1: M.Path.read_text = lambda self, *a, **k: lire(M.MOI / "encre_v1.glsl", encoding="utf-8") if self.name == "encre.glsl" else lire(self, *a, **k)
def projeter(cam, w):
    cy, sy, cp, sp = math.cos(cam["yaw"]), math.sin(cam["yaw"]), math.cos(cam["pitch"]), math.sin(cam["pitch"]); x1 = w[..., 0] * cy + w[..., 2] * sy; z1 = -w[..., 0] * sy + w[..., 2] * cy; y2 = w[..., 1] * cp - z1 * sp; z2 = w[..., 1] * sp + z1 * cp; d = cam["dist"] - z2
    return (cam["cx"] + cam["focal"] * x1 / d) * 2, (cam["cy"] - cam["focal"] * y2 / d) * 2
av = None; out = []
for i in range(1, 17):
    v = M.Vue(f"zoom_{i:02d}", M.MOI); s = M.carte(v, -1, 1); a = pygame.surfarray.array3d(s).transpose(1, 0, 2).astype(np.int16)
    if av is not None:
        X, Y = projeter(av[1], v.c["monde"].astype(np.float64)); ix, iy = np.clip(X.astype(int), 0, a.shape[1] - 1), np.clip(Y.astype(int), 0, a.shape[0] - 1); d = np.abs(a - av[0][iy, ix]).mean(-1); out.append((round(v.case_px, 1), round(float(d.mean()), 2), round(float((d > 30).mean()) * 100, 1), v.ms)); print(i, *out[-1], flush=True)
    av = (a, v.obj["camera"]); im = pygame.transform.smoothscale(s, (960, 540)); pygame.image.save(im, str(M.MOI / (f"essais/v1_zoom_{i:02d}.png" if v1 else f"zoom_{i:02d}.png")))
