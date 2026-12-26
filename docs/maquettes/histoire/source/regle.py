"""regle.py SECONDES GRAINE_DE_RECHERCHE [depart.json] : cherche les vitesses GENERALES (aucune regle par region), sur 7 regions ; les 7 autres jugent."""
import sys, json, time, random, os, multiprocessing as mp
import moteur as M, juge, premiers
from monde_reel import corrige
CALE = {"croissant_fertile", "europe_ouest", "chine_nord", "steppe", "afrique_ouest", "mesoamerique", "australie"}
BORNES = dict(invente=(.00001, .004), voit=(.00003, .002), copie=(.0005, .2), adopte=(.002, .02), apprend=(.0005, .005), dur=(.05, 1.0), monde=(.1, 1.0), foule=(.5, 3), terre=(.7, 1.5), place=(.2, 1.6), rare=(.1, .6), idee=(.0005, .006), arme=(.4, 8), vif=(.05, .5))
D = None
def essai(a):
    global D
    if D is None: D = M.Donnees(corrige=corrige)
    r, g = a; M.R.update(r)
    try: m, d = juge.suit(D, g, dt=40)
    except Exception as e: return -1, -1, r, repr(e)
    a, b, f = juge.note(D, d, CALE), juge.note(D, d, set(D.region) - CALE), premiers.note(D, premiers.nees(m))
    c = juge.compare(D, d)[0]; c = {k: c[k] for k in ("dans_la_marge", "dans_deux", "ecart_median", "manque")}; c.update(reperes=round(a, 3), autres=round(b, 3), premieres=round(f, 3))
    return .55 * a + .45 * f, b, r, c
if __name__ == "__main__":
    fin = time.time() + float(sys.argv[1]); rng = random.Random(int(sys.argv[2])); L = json.load(open(sys.argv[3])) if len(sys.argv) > 3 and os.path.exists(sys.argv[3]) else []
    def tire():
        if L and rng.random() < .8:
            b = dict(rng.choice(L[:8])[2])
            for k in rng.sample(list(BORNES), 3): b[k] = min(BORNES[k][1], max(BORNES[k][0], b.get(k, M.R[k]) * 2 ** rng.gauss(0, .5)))
            return b
        b = dict(M.R)
        for k, (x, y) in BORNES.items(): b[k] = x * (y / x) ** rng.random()
        return b
    with mp.Pool(8) as P:
        faits = [P.apply_async(essai, ((tire(), rng.randrange(1, 4)),)) for _ in range(8)]; n = 0
        while faits:
            for f in list(faits):
                if f.ready():
                    faits.remove(f); x = f.get(); n += 1; L.append(x)
                    if x[0] < 0: print(x[3])
                    if time.time() < fin: L.sort(key=lambda x: -x[0]); faits.append(P.apply_async(essai, ((tire(), rng.randrange(1, 4)),)))
            time.sleep(.05)
    L.sort(key=lambda x: -x[0]); json.dump(L[:40], open(sys.argv[3] if len(sys.argv) > 3 else "regle.json", "w"))
    print(n, "essais")
    for x in L[:4]: print("reglage %.3f  jugement %.3f" % x[:2], {k: float("%.3g" % v) for k, v in x[2].items() if k in BORNES}, x[3])
