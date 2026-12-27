import json, sys
sys.path.insert(0, ".")
import recits as RE
import resume_poudre as R
import tournants as TO
import tout as T
Z = json.load(open("mondes.json", encoding="utf-8"))
n = len(Z) // 2
for z, t in zip(Z[:n], Z[n:]):
    z["temoin"] = t["cours"]
Z = Z[:n]
SAUF = {"voir_de_haut"}
bes = sorted(((f, T.N.POUR.get(f, f).capitalize()) for f in T.N.F if any(f in q for z in Z for d in z["dom"].values() for q in d.values()) and f not in SAUF), key=lambda x: x[1])
D = {"poudre": R.resume(), "mondes": [{"faits": z["faits"], "dom": z["dom"], "cours": z["cours"], "temoin": z["temoin"], "tour": {p: TO.tournants(z, p) for p in T.MONDE}} for z in Z], "pays": list(T.MONDE), "sujets": ["Nourrir", "Atelier", "Porter et dire", "Savoir", "Se battre", "Vivre", "Société", "Destin", "Métiers", "Idées"], "besoins": bes, "annees": [1000, 3000, 5000, 6000, 8000]}
# Trois recits : les meilleures chaines, jamais deux fois le meme besoin de depart, ni la meme fin.
def coupe(t):
    a, _, b = t.partition(" [")
    b, _, fin = b.partition("]")
    return a + (" " + fin.strip() if fin.strip() else ""), b
tous = [(s, i, F, u, c) for i, m in enumerate(Z) for F, L in [RE.chaines(m)] for s, u, c in L]
D["recits"], pris, montre = [], set(), []
for s, i, F, u, c in sorted(tous, key=lambda x: -x[0]):
    besoin, forme = F[u][8]
    guerre = besoin in T.ARMES or any(" tiennent une part" in F[k][3] for k in c)
    if {("b", besoin), ("f", forme)} & pris or guerre and ("guerre", 2) in pris or not guerre and (("paix", 1) in pris or not F[u][7]):
        continue
    pris.add(("paix", 1) if not guerre else ("guerre", 2) if ("guerre", 1) in pris else ("guerre", 1))
    pris |= {("b", besoin), ("f", forme)}
    objet = F[u][3].split(" : ", 1)[1].split(" (avant")[0].split(". ")[0].rstrip(".")
    montre += [(i, F[k][1], k, F[k][0]) for k in (u, *c[:5])]
    pas = [[F[u][0], F[u][1], "On s'en sert " + T.N.POUR.get(besoin, besoin).join(["pour ", "."]).replace("pour pour", "pour"), F[u][7], ""]]
    for k in c[:5]:
        a, b = coupe(F[k][3])
        pas.append([F[k][0], F[k][1], a, [], b])
    D["recits"].append({"titre": objet[0].upper() + objet[1:], "monde": i, "pays": F[u][1], "n": u, "pas": pas})
    if len(D["recits"]) == 3:
        break
for i, p, k, an in montre:  # ce qu'un recit raconte se retrouve toujours dans les tournants du pays
    L = D["mondes"][i]["tour"][p]
    if not any(k == n or k in suite for n, suite, _m in L):
        L.append([k, [], []])
        L.sort(key=lambda x: (Z[i]["faits"][str(x[0])][0], x[0]))
import re
ACCENTS = [(r"\ba (fut|semelles|ecailles|selle|tours|balles|laniere|coeur|cordes|treuil|caisse|angles|main|boulets)\b", r"à \1"), (r"\bfut\b", "fût"), (r"\becailles\b", "écailles"), (r"\blaniere\b", "lanière"), (r"\bcoeur\b", "cœur"), (r"\betriers\b", "étriers"), (r"\bechelle\b", "échelle"), (r"\bEchelle\b", "Échelle"), (r"\betendard\b", "étendard"), (r"\bdouble de (tendon|soie|boyau|chanvre|lin|ortie|crin)", r"doublé de \1"), (r"^boeuf\b", "bœuf"), (r"\bboeufs?\b", lambda m: m.group(0).replace("oe", "œ")), (r"\boeil\b", "œil"), (r"\bnoeuds\b", "nœuds"), (r"\bferre\b", "ferré"), (r"les tireurs montés", "les tireurs légers"), (r"Les tireurs montés", "Les tireurs légers"), (r"\bde Archipel\b", "de l'Archipel"), (r"\bde Steppe\b", "de la Steppe"), (r"\bde Volcans\b", "des Volcans"), (r"\bde Chênes\b", "des Chênes"), (r"\bde Bambou\b", "du Bambou"), (r"\bde Grand-Fleuve\b", "du Grand-Fleuve"), (r"\bde Hautes-Terres\b", "des Hautes-Terres"), (r"\bde Forêt froide\b", "de la Forêt froide"), (r"\bchez (Steppe|Forêt froide)\b", r"chez ceux de la \1")]
def accents(x):
    if isinstance(x, str):
        for p, r in ACCENTS: x = re.sub(p, r, x)
        return x
    if isinstance(x, list): return [accents(v) for v in x]
    if isinstance(x, dict): return {k: accents(v) for k, v in x.items()}
    return x
D = accents(D)
s = open("../page/modele.html", encoding="utf-8").read()
s = s.replace("__VIE__", open("../page/vie.html", encoding="utf-8").read()).replace("__BILAN__", open("../page/bilan.html", encoding="utf-8").read()).replace("__DONNEES__", json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
open("../page/un-monde-qui-invente.html", "w", encoding="utf-8", newline="\n").write(s)
print(len(s) // 1024, "Ko", len(bes), "besoins")
