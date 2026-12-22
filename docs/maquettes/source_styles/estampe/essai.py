"""Un essai de la carte nue : python essai.py VUE [age] -> essais/VUE.png (1536x864)"""
import sys, estampe as M, pygame
n = sys.argv[1]; e = int(sys.argv[2]) if len(sys.argv) > 2 else 1; moi = (M.MOI / "vues" / f"{n}.npz").exists(); v = M.Vue(n, M.MOI if moi else None); s = M.carte(v, -1, e); print(n, v.ms, "ms"); pygame.image.save(pygame.transform.smoothscale(s, (v.size[0] // 2, v.size[1] // 2)), str(M.MOI / f"essais/{n}.png"))
