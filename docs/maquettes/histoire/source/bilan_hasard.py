"""bilan_hasard.py FICHIERS : dans des mondes tires au sort, qu'est-ce qui arrive toujours, parfois, presque jamais ? Et a cause de quoi ?"""
import sys, json, statistics as st
L = [w for f in sys.argv[1:] for w in json.load(open(f))]; N = len(L); print(N, "mondes,", sum(len(w["d"]) for w in L), "peuples")
NOM = dict(agriculture="vivre des champs", elevage="troupeaux", cuivre="cuivre fondu", bronze="bronze", fer="fer", fonte="fonte", roue="chariot", char="char de guerre", cavalerie="cavalerie", etrier="etrier", voile="voile", haute_mer="haute mer", boussole="boussole", moulin_eau="moulin a eau", ecriture="ecriture", alphabet="alphabet", quipu="cordes a noeuds", monnaie="monnaie", papier="papier", imprimerie="livre imprime", ville="ville", etat="Etat", empire="empire", loi_ecrite="loi ecrite", poudre="armes a poudre", vapeur="vapeur", horloge="horloge", inoculation="inoculation", rouet="rouet", papier_monnaie="billet de banque")
T = []
for k, n in NOM.items():
    m = [min((d[k] for d in w["d"].values() if k in d), default=None) for w in L]; v = [x for x in m if x is not None]; p = sum(k in d for w in L for d in w["d"].values()) / sum(len(w["d"]) for w in L)
    q = sorted(v); T.append((len(v) / N, p, n, (round(st.median(v)), round(q[len(q) // 10]), round(q[-1 - len(q) // 10])) if v else None))
print(f"{'':20}{'mondes':>8}{'peuples':>9}   premiere fois : milieu (9 fois sur 10 entre)")
for a, p, n, v in sorted(T, reverse=True): print(f"{n:20}{a:8.0%}{p:9.0%}   {v and f'{v[0]} ({v[1]} a {v[2]})'}")
P = [(w, i) for w in L for i in w["d"]]
def part(k, f): Z = [k in w["d"][i] for w, i in P if f(w["terre"][i], w["d"][i], w, i)]; return f"{sum(Z) / max(1, len(Z)):.0%} ({len(Z)})"
trait = lambda t: max(t.get(b, 0) for b in ("boeuf", "buffle", "ane", "cheval", "chameau"))
print("chariot : avec bete de trait", part("roue", lambda t, d, w, i: trait(t) > .3), "| sans, nulle part dans le monde", part("roue", lambda t, d, w, i: max(trait(x) for x in w["terre"].values()) < .1))
print("bronze : etain dans le monde", part("bronze", lambda t, d, w, i: max(x.get("etain", 0) for x in w["terre"].values()) > .3), "| sans etain", part("bronze", lambda t, d, w, i: max(x.get("etain", 0) for x in w["terre"].values()) < .1))
print("fer sans avoir eu le bronze :", f"{sum('fer' in w['d'][i] and 'bronze' not in w['d'][i] for w, i in P) / max(1, sum('fer' in w['d'][i] for w, i in P)):.0%}")
print("Etat : champs de grain", part("etat", lambda t, d, w, i: max(t.get(x, 0) for x in ("cereales_seches", "riz", "mil", "mais")) > .4), "| racines seulement", part("etat", lambda t, d, w, i: t.get("tubercules", 0) > .4 and max(t.get(x, 0) for x in ("cereales_seches", "riz", "mil", "mais")) < .1))
O = {}
for w, i in P:
    if w["commande"][i]: O[w["commande"][i]] = O.get(w["commande"][i], 0) + 1
print("qui commande en 1850 :", ", ".join(f"{k} {v / len(P):.0%}" for k, v in sorted(O.items(), key=lambda x: -x[1])))
S = {}
for w, i in P:
    s = " > ".join(m for _, m in w["matiere"][i]); S[s] = S.get(s, 0) + 1
print(len(S), "suites de matieres differentes ; les plus courantes :"); [print(f"   {v / len(P):5.1%} {k}") for k, v in sorted(S.items(), key=lambda x: -x[1])[:7]]
D = [int(c[1].split()[0]) for w in L for v in w["chutes"].values() for c in v]; print("chutes de grands pouvoirs :", len(D), "; duree moyenne", round(st.mean(D)) if D else None, "ans ; mediane", st.median(D) if D else None)
E = [max(w["nb"].values()) / max(1, min(w["nb"].values())) for w in L]; print("dans un meme monde, le peuple le plus savant connait", round(st.median(E), 1), "fois plus de techniques que le moins savant")
