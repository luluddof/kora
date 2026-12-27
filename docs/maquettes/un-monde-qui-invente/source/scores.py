"""Pourquoi un curseur reste colle au bout : les termes de sa loi, par pays, a plusieurs dates. scores.py GRAINE"""
import sys
sys.dont_write_bytecode = True
import tout as T
mo = T.monde(int(sys.argv[1]), 20)
while mo.an < 8000:
    mo.pas()
    if mo.an in (500, 2000, 4000, 6000, 8000):
        print("==", mo.an)
        for n, p in mo.peuples.items():
            o, l = p.etat["o"], p.soc["lieu"]
            print(f"{n:13s} plus {o['p_plusieurs']:+.2f} (mur {o['mur_contre_assaut']:.0f} mise {o['mise_decisive']:.0f}) ver {o['p_verites']:+.2f} sci {o['p_science']:+.2f} | copie {o['prix_copie']:.2f} lire {o['temps_lire']:.0f} lect {o['lecteurs']:.2f} marche {o['marche']:.2f} mel {l['melange']:.2f} err {o['precision_mesure']:.3f} interd {o['interdits']:.2f} hier {o['hierarchie']:.1f} ordre {l['ordre']:.2f} usure {o['usure_nature']:.2f} fert {p.etat['fertile']:.2f} plein {T.Societe.plein(None, p):.2f} menace {p.etat['menace']:.2f} dens {o['densite']:.1f} conf {p.etat['conquete']:.2f}")
