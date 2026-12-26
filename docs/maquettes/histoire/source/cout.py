"""cout.py : ce que coute un pas du moteur pour un peuple, a trois moments de l'histoire (PC au calme)."""
import time, json, statistics as st, moteur as M
from monde_reel import corrige, monde
r = json.load(open("final.json"))[0][2]; D = M.Donnees(corrige=corrige); M.R.update(r)
m = monde(D, 5, dt=40); T = {}
while m.an < 1840:
    t = time.perf_counter(); m.pas(); T.setdefault("avant -4000" if m.an < -4000 else "-4000 a -1000" if m.an < -1000 else "apres -1000", []).append((time.perf_counter() - t) * 1000 / len(m.p))
for k, v in T.items(): print(k, "ms par peuple et par pas : milieu %.2f, pire dixieme %.2f" % (st.median(v), sorted(v)[int(.9 * len(v))]))
