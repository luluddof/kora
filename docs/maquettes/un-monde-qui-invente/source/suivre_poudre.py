"""Ce que devient la poudre : pour chaque pays, quand 5 % des gens s'en servent, la plus grande part atteinte, quand elle domine."""
import json, statistics as st
from collections import Counter, defaultdict
NOM = {"feter": "fête", "effrayer": "peur", "signaler": "signal", "percer_la_terre": "roche", "tirer_en_marche": "en marche", "tuer_au_loin": "de loin", "percer_l_armure": "armure", "rompre_une_ligne": "ligne", "se_vetir": "corps", "briser_un_mur": "mur"}
if __name__ == "__main__":
    dom = defaultdict(list)
    for q in ("tot", "leger", "lourd"):
        for z in json.load(open(f"sortie_poudres_{q}.json", encoding="utf-8")):
            n = z["peuple"]; print(f"== {n} {z['an']} {z['avant']['metaux']}")
            for x in z["avec"]:
                S = {k.split("|")[1]: v for k, v in x["suivi"].items() if k.split("|")[0] == n}
                print("   ", " ; ".join(f"{NOM.get(f, f)} +{v[0]} max {v[1]:.0%} {v[3]}" + (f" DOMINE +{v[4]}" if v[4] else "") for f, v in sorted(S.items(), key=lambda t: t[1][0]) if f not in ("feter", "signaler")))
                for f, v in S.items(): dom[NOM.get(f, f)].append(v[4])
    print({k: (len(v), sum(1 for a in v if a)) for k, v in dom.items()}, "sur 48 suites : (servent a 5 %, dominent)")
