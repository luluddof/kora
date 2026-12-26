"""change.py ETSI.json... : retirer UNE chose change-t-il la facon de vivre des peuples, sans les tuer ? Compare chaque monde aux temoins ; l'ecart entre deux temoins donne le bruit."""
import sys, json, statistics as st, itertools
S = [s for f in sys.argv[1:] for s in json.load(open(f))]; T = [F for c, _, F in S if c == "temoin"]
def traits(x): a = x["age"]; return (a["matiere"], a["vie"], a["force"], a["ordre"], a["memoire"], x["idees"].get("qui_commande", ""), x["idees"].get("a_qui_la_terre", ""), x["idees"].get("qui_se_bat", ""))
def ecart(A, B): return {n: sum(p != q for p, q in zip(traits(A[n]), traits(B[n]))) for n in A if n in B}
def part(L): return sum(v >= 4 for v in L) / max(1, len(L))
bruit = [v for A, B in itertools.combinations(T, 2) for v in ecart(A, B).values()]; print(f"entre deux temoins : {part(bruit):.0%} des peuples vivent autrement (4 traits sur 8), ecart moyen {st.mean(bruit):.1f}")
for c in dict.fromkeys(s[0] for s in S):
    if c == "temoin": continue
    L = [F for k, _, F in S if k == c]; E = [v for A in L for B in T for v in ecart(A, B).values()]; d = [A[n]["dens"] / max(.1, st.median(B[n]["dens"] for B in T)) for A in L for n in A]; t = [len(A[n]["connu"]) / max(1, st.median(len(B[n]["connu"]) for B in T)) for A in L for n in A]
    print(f"{c:22} vivent autrement {part(E):.0%}, ecart moyen {st.mean(E):.1f} ; gens x{st.median(d):.2f} (pire dixieme x{sorted(d)[len(d) // 10]:.2f}) ; techniques connues x{st.median(t):.2f}")
