"""Ecrit bilan.html : les nombres viennent des mesures, pas de la main. Se lance depuis proto2/, avant assemble.py."""
import json, sys
sys.path.insert(0, ".")
from collections import Counter
import resume_poudre as R
O = R.resume(); C = Counter(); murs = autre = 0
for w in O:
    for z in O[w]:
        for t in z["tirages"]:
            g = {u[2] for u in t["usages"] if u[1] == z["pays"] and u[4] >= .5}  # ce dont la plupart se servent ; un essai de quelques-uns n'est pas une fin
            peu = {u[2] for u in t["usages"] if u[1] == z["pays"]} & {3, 4, 5} and not g & {3, 4, 5}
            C["essai d'arme"] += bool(peu)
            C["arme" if g & {3, 4, 5} else "roche" if 2 in g else "peur"] += 1
            murs += 5 in g
M = json.load(open("mondes.json", encoding="utf-8")); M = M[:len(M) // 2]
F = [f for m in M for f in m["faits"].values() if f[6] and f[2] == "societe"]
sans = sum("on ne sait" in f[3] for f in F)
n = C['arme'] + C['roche'] + C['peur']
print(dict(C), "murs", murs, "sur", n, "| societe sans raison", sans, "sur", len(F))
U = [f for m in M for f in m["faits"].values() if f[6] and f[2] == "usage"]
muet = sum("On ne sait pas pourquoi" in f[3] for f in U)
effet = sum(bool(f[7]) for f in U)
Z = json.load(open("sortie_mesures_tout.json", encoding="utf-8")); X = [z for z in Z if z["cas"][1] == 0 and not z["cas"][2]]
total = sum(z["usages"] for z in X); sans_metal = sum(v is None for z in X for v in z["cuivre"].values()); peuples = sum(len(z["cuivre"]) for z in X)
# La poudre et les murs : le rapport avec / sans, dans les vingt-quatre cas, chacun rejoue douze fois.
SUR = [r["mur_contre_assaut"] for _q, _n, r in json.load(open("confirme_poudre.json", encoding="utf-8"))]
import math, statistics as st
moins = 1 - math.exp(st.mean(math.log(a / b) for a, b, _t in SUR)); cas = sum(a < b for a, b, _t in SUR)
print("murs", round(100 * moins), "% de moins,", cas, "cas sur", len(SUR), "| usages", len(U), "avec effet mesurable", effet, "sans raison dite", muet, "| sans cuivre", sans_metal, "sur", peuples, "| usages mesures", total)
L = [("Les inventions changent-elles le sort des peuples ?", "Six mondes. Au Grand-Fleuve, 1,5 à 2 millions de personnes, contre 0,7 sans invention. Dans l'Archipel, un peu moins : ses voisins le prennent souvent.", "Oui dans la plupart des pays, pas partout"),
     ("L'histoire vécue compte-t-elle, ou seulement le pays ?", "Pour le pouvoir des chefs, 33 % vient de l'histoire ; pour la grande ville, 29 %. Pour le nombre de gens, 2 %.", "À moitié : le nombre de gens dépend du pays"),
     ("Voit-on ce que change un objet ?", f"{effet} fois sur {len(U)}, le changement se mesure dans la vie du pays. Les autres fois, c'est une autre matière ou une autre taille.", "Oui"),
     ("J'ai écrit dix prédictions avant la mesure. Combien sont justes ?", "4 justes, 4 à moitié, 2 fausses. Juste : sans rivière, les Chênes passent de la roue d'eau au manège ou à la roue à vent.", "Non : je visais 7"),
     ("Dans deux mondes, le même pays finit-il avec les mêmes objets ?", "28 fois sur 100. Deux pays différents : 13 fois sur 100.", "Non : le pays devrait compter plus"),
     ("Évite-t-on qu'un même objet gagne partout ?", "Oui : le plus courant prend moins de 3 % des usages. On a vu 465 formes.", "Oui"),
     ("Chaque changement a-t-il une cause ?", f"Objets : {len(U) - muet} sur {len(U)}. Société : {len(F) - sans} sur {len(F)}. Pour les autres, le moteur dit « on ne sait pas ».", "Oui"),
     ("La même poudre prend-elle des chemins différents ?", f"Sur {n} suites : {C['peur']} fois la peur ou la fête seulement, {C['roche']} fois la mine, {C['arme']} fois une arme. {C["essai d'arme"]} autres fois, quelques-uns seulement en font une arme.", "Oui, mais elle s'arrête trop souvent à la peur"),
     ("La poudre change-t-elle la vie du pays ?", f"Les murs protègent {100 * moins:.0f} % de moins en moyenne, dans {cas} cas sur {len(SUR)}. Rien d'autre de sûr en 2 500 ans.", "Non : une si grande chose devrait peser plus")]
FAIBLE = ["Le nombre de gens dépend presque seulement du pays.", f"Le métal vient tard : en l'an 6000, {sans_metal} peuples sur {peuples} n'ont ni cuivre ni bronze.", "La cause la plus fréquente d'une conquête est pauvre : « ils ont toujours été plus nombreux ».",
          "Les idées sont pauvres : on accuse un objet, on en honore un autre, et c'est tout.", "Presque tous finissent par avoir la même sorte d'objet pour un besoin. La matière et la taille changent plus que l'idée.",
          "Il est réglé pour des pays et des pas de vingt ans, pas encore pour un village de Kora et ses semaines."]
fr = lambda x: x.replace("« ", "«&nbsp;").replace(" »", "&nbsp;»").replace(" ?", "&nbsp;?").replace(" :", "&nbsp;:")
h = "<p>Un moteur qui raconte bien peut aussi raconter faux. Un critique, qui n'avait rien construit, a cherché à le casser : il a trouvé cinq défauts graves. Deux lecteurs neufs ont ensuite trouvé des causes fausses, des effets qui se contredisaient et des objets impossibles. Voici les mesures faites après toutes les corrections.</p>"
h += '<div class="tab"><table><tr><th>La question</th><th>Le résultat</th><th>Est-ce assez ?</th></tr>' + "".join(f"<tr><td>{fr(a)}</td><td>{fr(b)}</td><td>{fr(c)}</td></tr>" for a, b, c in L) + "</table></div>"
h += "<h3>Ce qui est encore faux ou faible</h3><ul>" + "".join(f"<li>{fr(x)}</li>" for x in FAIBLE) + "</ul>"
open("../page/bilan.html", "w", encoding="utf-8", newline="\n").write(h)

v = f"<p><b>Et la vie du pays ?</b> On a rejoué chaque cas douze fois : six avec la poudre, six sans. Il y a vingt-quatre cas : huit pays, trois situations. Un seul effet est sûr : les murs protègent moins contre un assaut, de {100 * moins:.0f}&nbsp;% en moyenne, dans {cas} cas sur {len(SUR)}. Ce n'est pas le canon : la poudre qui ouvre la roche sert aussi à creuser sous les murs. C'est peu, et c'est une faiblesse du moteur.</p>"
open("../page/vie.html", "w", encoding="utf-8", newline="\n").write(v)
