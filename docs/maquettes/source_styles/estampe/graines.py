"""Choisir la graine des betes : une planche de 12 graines pour une vue."""
import sys, estampe as M, pygame, math
n, e, deb = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); moi = (M.MOI / "vues" / f"{n}.npz").exists(); v = M.Vue(n, M.MOI if moi else None); src = (M.MOI / "encre.glsl").read_text(encoding="utf-8"); lire = M.Path.read_text; LG = [230,8835,9064,12212,13057,14689,16411,16601,17716,17774,18799,19452,230,230,230,230]; x0 = int(sys.argv[4]); w = 1536 - x0; N = 16; q = 1900 / 8 / w; tw, th = int(w * q), int(864 * q); P = pygame.Surface((8 * tw, 2 * th))
for k in range(N):
    M.Path.read_text = lambda self, *a, k=k, **z: src.replace("GB=6039", f"GB={LG[k]}") if self.name == "encre.glsl" else lire(self, *a, **z)
    s = pygame.transform.smoothscale(M.carte(v, -1, e).subsurface((x0 * 2, 0, w * 2, 1728)), (tw, th)); P.blit(s, (k % 8 * tw, k // 8 * th)); P.blit(M.theme.font("h2").render(str(LG[k]), True, (255, 80, 60)), (k % 8 * tw + 6, k // 8 * th + 4))
pygame.image.save(P, str(M.MOI / f"essais/graines_{n}.png"))
