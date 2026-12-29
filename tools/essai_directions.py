"""LA DIRECTION DU JOUEUR SE VOIT-ELLE DANS SON ARBRE ? La meme partie, le meme temps, cinq encouragements, plusieurs hasards.

    python tools/essai_directions.py jouer PARTIE.json ANS DOSSIER [HASARDS=2] [ENSEMBLE=5]
    python tools/essai_directions.py lire DOSSIER...

Des peuples qui different entre eux ne prouvent rien : leur terre et leur passe different aussi (2026-12-29 : cette mesure-la disait « deux
fois le hasard », et la vraie disait 1,1). Ici, tout est pareil sauf la direction ; le hasard se mesure entre deux parties de la meme direction.
"""
import itertools
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
METIERS = ("pecher", "cultiver", "elever", "frapper", "rien")


def une(partie: str, ans: int, sortie: str, metier: str, hasard: int) -> None:
    from src.kora import arbre, arbre_lu, persist, planets, sim
    from src.kora.gestes import USAGES
    st = persist.loads_game(Path(partie).read_text(encoding="utf-8"), planets.load("ondesie"))[0]
    arbre.allumer(st)
    st.research["seed"] = st.research.get("seed", 1) + 1000 * hasard
    moi = st.tribes[1]
    moi.encourage = metier.replace("rien", "")
    d0 = arbre.date_de(st)
    for _ in range(52 * ans):
        sim.tick(st)
    s = moi.savoir
    tous = [*s.techniques, *s.passees, *(f for lot in s.facons.values() for f in lot.values())]
    Path(sortie).write_text(json.dumps({
        "quoi": metier, "h": hasard, "parts": {u: round(100 * x, 1) for u, x in s.direction.items()}, "effet": {m.id: str(m.effet) for m in arbre_lu.lire(st, 1).metiers},
        "progres": {u: round(arbre.progres(s, u), 2) for u in USAGES}, "nes": [(x.usage, round((x.ne - d0) / arbre.AN, 1)) for x in tous if x.ne > d0],
        "maitrise": {k: round(x, 2) for k, x in s.maitrise.items()}, "gens": arbre.gens_de(st, 1)}, ensure_ascii=False), encoding="utf-8")


def _gestes(a, b) -> float:
    m = [(min(3, a["maitrise"].get(x, 0)), min(3, b["maitrise"].get(x, 0))) for x in set(a["maitrise"]) | set(b["maitrise"])]
    return sum(abs(x - y) for x, y in m) / max(0.01, sum(max(x, y) for x, y in m))


def _nombres(a, b) -> float:
    return sum(abs(x - b["progres"][u]) for u, x in a["progres"].items()) / len(a["progres"])


def _naissances(a, b) -> float:
    x, y = ({u: sum(m == u for m, _an in d["nes"]) / max(1, len(d["nes"])) for u in d["progres"]} for d in (a, b))
    return sum(abs(x[u] - y[u]) for u in x) / 2


def lire(dossier: str) -> None:
    lot = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(Path(dossier).glob("*_*.json"))]
    print("==", dossier, len(lot), "parties")
    for a in lot:
        u = a["quoi"]
        if u in a["parts"]:
            n = sorted(y for m, y in a["nes"] if m == u)
            print(f"  {u:9s} {a['h']}  {a['gens']:4d} gens  {a['parts'][u]:3.0f} % des efforts  {a['effet'][u]:34s} ses inventions, l'an : {n}")
    for nom, f in (("les gestes sus", _gestes), ("les nombres du jeu", _nombres), ("ou naissent les inventions", _naissances)):
        paires = list(itertools.combinations(lot, 2))
        hasard = statistics.mean(f(a, b) for a, b in paires if a["quoi"] == b["quoi"])
        dirs = statistics.mean(f(a, b) for a, b in paires if a["quoi"] != b["quoi"] and a["h"] != b["h"])
        juste = sum(min((b for b in lot if b["h"] != a["h"]), key=lambda b: f(a, b))["quoi"] == a["quoi"] for a in lot)
        print(f"  {nom:28s} le hasard {hasard:.3f}, la direction {dirs:.3f} : {dirs / hasard:.2f} fois ; la partie la plus proche a la meme direction {juste} fois sur {len(lot)} (au hasard : {len(lot) / len(METIERS):.0f})")


def jouer(partie: str, ans: str, dossier: str, hasards: str = "2", ensemble: str = "5") -> None:
    Path(dossier).mkdir(parents=True, exist_ok=True)
    a_faire = [(m, h) for m in METIERS for h in range(int(hasards))]
    env, en_cours = {**os.environ, "OPENBLAS_NUM_THREADS": "1", "SDL_VIDEODRIVER": "dummy"}, []
    while a_faire or en_cours:
        while a_faire and len(en_cours) < int(ensemble):
            m, h = a_faire.pop(0)
            en_cours.append(subprocess.Popen([sys.executable, __file__, "une", partie, ans, f"{dossier}/{m}_{h}.json", m, str(h)], env=env))
        en_cours[0].wait()
        en_cours = [p for p in en_cours if p.poll() is None]
    lire(dossier)


if __name__ == "__main__":
    ordre, reste = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if ordre == "une":
        une(reste[0], int(reste[1]), reste[2], reste[3], int(reste[4]))
    elif ordre == "jouer" and len(reste) >= 3:
        jouer(*reste)
    elif ordre == "lire" and reste:
        for d in reste:
            lire(d)
    else:
        print(__doc__)
