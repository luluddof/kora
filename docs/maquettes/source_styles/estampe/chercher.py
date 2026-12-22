"""Chercher la graine qui pose une bete bien visible dans les vues finales."""
import numpy as np, json, math
from pathlib import Path
MOI = Path(__file__).resolve().parent; M32 = np.uint64(0xFFFFFFFF); u = lambda x: np.asarray(x).astype(np.int64).astype(np.uint64) & M32
def hh(i, j, g):
    a, b, c = (u(i + 9001) * np.uint64(0x9E3779B1)) & M32, (u(j + 7001) * np.uint64(0x85EBCA77)) & M32, (u(g + 31) * np.uint64(0xC2B2AE3D)) & M32
    x = ((a + b) & M32) ^ c; x ^= x >> np.uint64(15); x = (x * np.uint64(0x2C1B3C6D)) & M32; x ^= x >> np.uint64(12); x = (x * np.uint64(0x297A2D39)) & M32; return x ^ (x >> np.uint64(15))
CASE = 2 * math.pi / 1536; dl = 27 * CASE; G = np.arange(0, 60000)
def cases(vue, boite, OA, OB):
    c = json.loads((MOI.parent / "vues" / f"{vue}.json").read_text(encoding="utf-8"))["camera"]; ok = np.zeros(len(G), bool); q = np.zeros(len(G)); de = np.zeros(len(G))
    for i in range(-20, 20):
        lc = (i + .5) * dl; oa, ob = OA * CASE, OB * CASE; n = max(1, int(math.floor(2 * math.pi * max(math.cos(lc), .05) / dl + .5)))
        for j in range(n):
            lo = (j + .5) / n * 2 * math.pi - math.pi
            def ec(la, lo):
                w = (np.cos(la) * np.sin(lo), np.sin(la), np.cos(la) * np.cos(lo)); cy, sy, cp, sp = math.cos(c["yaw"]), math.sin(c["yaw"]), math.cos(c["pitch"]), math.sin(c["pitch"]); x1 = w[0] * cy + w[2] * sy; z1 = -w[0] * sy + w[2] * cy; y2 = w[1] * cp - z1 * sp; z2 = w[1] * sp + z1 * cp; d = c["dist"] - z2; return c["cx"] + c["focal"] * x1 / d, c["cy"] - c["focal"] * y2 / d, z2
            x, y, z = ec(lc - oa, lo - ob)
            if z < .8 or not (300 < x < 2000 and -300 < y < 1200): continue
            r = hh(np.full(len(G), i), np.full(len(G), j), G); h = [((r >> np.uint64(k)) & np.uint64(1023)).astype(float) / 1023 for k in (0, 10, 20)]
            X, Y, _ = ec(lc - oa + (h[0] - .5) * 12 * CASE, lo - ob + (h[1] - .5) * 10 * CASE / math.cos(lc)); la = h[2] < .36; dans = la & (X > boite[0]) & (X < boite[2]) & (Y > boite[1]) & (Y < boite[3]); ok |= dans; de += la & (X > boite[0] - 330) & (Y > -100) & (Y < 960) & ~dans
    return ok, de
for OA in range(0, 27, 3):
    for OB in range(0, 27, 3):
        a, da = cases("pays", (1395, 330, 1425, 560), OA, OB); b, db = cases("debut", (1240, 330, 1320, 470), OA, OB); s = np.nonzero(a & b & (da <= 0) & (db <= 0))[0]
        if len(s) > 7: print(OA, OB, a.sum(), b.sum(), len(s), G[s][:12])
