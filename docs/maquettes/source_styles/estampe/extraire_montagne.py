"""Une vue de demonstration du vocabulaire du terrain : la meme planete, brouillard leve (ma copie du kit, mes dossiers)."""
import re, sys
from pathlib import Path
ICI = Path(__file__).resolve().parent; src = (ICI.parent / "kit/extraire.py").read_text(encoding="utf-8")
src = src.replace("ICI = Path(__file__).resolve().parent.parent", f"ICI = Path({str(ICI)!r})")
src = src.replace('cache = ICI / "vues"', 'cache = ICI.parent / "vues"')
src = src.replace('    got["cam"] = [float(x) for x in a]; got["planet"] = self\n', '    self.fog = np.full_like(self.fog, 2); got["cam"] = [float(x) for x in a]; got["planet"] = self\n')
if "--cherche" in sys.argv:
    sys.argv.remove("--cherche")
    src = src.split("# --- ce que le jeu dessine")[0] + '''
P = None
from src.kora import globe_draw
for _ in range(2): play._frame(1/60)
import gc
pl = next(o for o in gc.get_objects() if isinstance(o, globe_draw.Planet)); t = pl.terr; T = {x.name: globe_draw.TERRAIN_CODE[x] for x in globe_draw.TERRAINS}
hh, ww = t.shape; best = []
riv = np.frombuffer(st.world.rivers, np.uint8).reshape(hh, ww) > 0
for r in range(110, hh - 110, 6):
    for c in range(0, ww, 8):
        a = t[r - 12:r + 12].take(range(c - 24, c + 24), axis=1, mode="wrap"); f = lambda *n: float(np.isin(a, [T[x] for x in n]).mean())
        m, s, co, eau, fo, au = f("MONTAGNE", "SOMMET"), f("SOMMET"), f("COLLINE"), f("EAU"), f("FORET"), f("VALLEE", "PLAINE", "STEPPE")
        ri = float(riv[r - 12:r + 12].take(range(c - 24, c + 24), axis=1, mode="wrap").mean())
        sc = min(m, .22) * 2 + min(co, .2) + min(eau, .15) * 1.6 + min(fo, .25) * 1.2 + min(au, .3) * .6 + min(ri, .08) * 2 - abs(r - hh / 2) / hh * .2
        best.append((sc, r, c, round(m, 2), round(s, 2), round(co, 2), round(eau, 2), round(fo, 2), round(au, 2), round(ri, 2)))
best.sort(reverse=True)
seen = []
for b in best:
    if all(abs(b[1] - q[1]) + abs(b[2] - q[2]) > 60 for q in seen):
        seen.append(b); lon, lat = globe.lonlat_from_offset(b[2], b[1], ww, hh); print(b, "lon,lat", round(math.degrees(lon), 1), round(math.degrees(lat), 1))
    if len(seen) > 7: break
sys.exit()
'''
exec(compile(src, "extraire_montagne", "exec"))
