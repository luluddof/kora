"""Assembler la page : page.py calcul (refait les mondes, deux minutes) ; page.py (réécrit la page avec les données déjà calculées)."""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
import exporter
import profondeurs
import texte as T
from nature import AXES, EFFETS, M, SOURCES

ICI = os.path.dirname(os.path.abspath(__file__))
DONNEES = os.path.join(ICI, "mondes.json")
GRAND = (313, "nôtre", ("sortir_ciel", "puce", "rail", "presse"))
TROIS = [(313, "nôtre", "Un pays comme les nôtres"), (314, "îles", "Un monde d'îles"), (315, "sec", "Un monde sec")]


COULEURS = {"la Lune grise": ("#8d8a86", 9), "la Planète rouge": ("#a2502f", 13), "la Lune de glace": ("#a9c6cf", 9), "les Pierres errantes": ("#6d5f4d", 7), "la Terre sœur": ("#3f7d5c", 17), "le Monde sombre": ("#4a3f5c", 15)}


def ports():
    P = set()
    for d in list(EFFETS.values()) + list(exporter.profondeurs.dessiner(GRAND[0])["effets"].values()):
        P |= {p for p, _, _ in d["prend"]} | {p for p, _, _ in d["rend"]}
    return {p: T.port_dit(p) for p in sorted(P) if p not in AXES}


def ciel(r):
    sep = {n: an for an, n, _, _ in r["separes"]}
    L, vu = [], set()
    for an, n, m in r["mondes"]:
        if n in vu:
            continue
        vu.add(n)
        c, ray = COULEURS[n]
        L.append(dict(n=n, c=c, r=ray, lien=n not in sep, etoile=n in ("la Terre sœur", "le Monde sombre")))
    return L


def lois(r):
    out = []
    for q, (question, non, oui) in profondeurs.QUESTIONS.items():
        c = r["constantes"][q]
        if c < .34:
            out.append((question, non + "."))
        elif c > .66:
            out.append((question, oui + "."))
    return out


def main():
    import recit
    if "calcul" in sys.argv or not os.path.exists(DONNEES):
        with ProcessPoolExecutor(4) as ex:
            g = ex.submit(exporter.grand, GRAND)
            t = [ex.submit(exporter.resume, x[:2]) for x in TROIS]
            f = [ex.submit(exporter.resume, x["monde"]) for x in recit.FUTURS]
            d = dict(grand=g.result(), trois=[x.result() for x in t], futurs=[x.result() for x in f])
        json.dump(d, open(DONNEES, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    d = json.load(open(DONNEES, encoding="utf-8"))
    d["ports"] = ports()
    for x, t in zip(d["trois"], TROIS):
        x["titre"] = t[2]
        x["lignes"] = [l for l in x["lignes"]]
        for k in ("profonds", "mondes", "separes", "fin", "chutes", "jamais", "premiers", "constantes", "pays"):
            x.pop(k, None)
    d["futurs"] = [dict(titre=x["titre"], texte=x["texte"], ciel=ciel(r), lois=lois(r)[:4]) for x, r in zip(recit.FUTURS, d["futurs"])]
    d["debut"] = recit.DEBUT
    d["joueur"], d["rate"] = recit.JOUEUR, recit.RATE
    page = open(os.path.join(ICI, "page.html"), encoding="utf-8").read()
    page = page.replace("/*DONNEES*/", json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    sortie = sys.argv[-1] if sys.argv[-1].endswith(".html") else os.path.join(ICI, "..", "technologie-universelle.html")
    open(sortie, "w", encoding="utf-8", newline="\n").write(page)
    print("page écrite", round(len(page.encode("utf-8")) / 1e6, 2), "Mo")


if __name__ == "__main__":
    main()
