"""Jusqu'a combien vit-on bien ici ? (a M journees pres du mieux.) Le resultat tient-il si TOUS les nombres d'entree sont faux de 35 % au plus, et si l'on change M ?
On compte des PHRASES vraies ou fausses, jamais des tailles exactes."""
import random
from taille import B0, PAYS
from bonne_taille import C0, prix, rond
NS = [30 * 1.25 ** i for i in range(42)]
def haut(nom, sait, danger, M=5, B=B0, C=C0):
    v = [(prix(nom, N, sait, danger, B, C), N) for N in NS]; m = min(v)[0]; return max(N for x, N in v if x <= m + M)
R = 'chefs chemin roue'
PH = {
 "vallee : des chefs repoussent la limite (x5 au moins)": lambda h: h('vallee du fleuve', 'chefs') >= 5 * h('vallee du fleuve', ''),
 "iles : pareil (x5 au moins)": lambda h: h('iles', 'chefs') >= 5 * h('iles', ''),
 "steppe : des chefs la repoussent peu (moins de x5)": lambda h: h('steppe', 'chefs') < 5 * h('steppe', ''),
 "foret : peu aussi (moins de x5)": lambda h: h('foret ouverte', 'chefs') < 5 * h('foret ouverte', ''),
 "vallee bien plus loin que la foret, avec des chefs (x5)": lambda h: h('vallee du fleuve', 'chefs') >= 5 * h('foret ouverte', 'chefs'),
 "foret : chemins et roue la repoussent (x3)": lambda h: h('foret ouverte', R) >= 3 * h('foret ouverte', 'chefs'),
 "avec chemins et roue, la foret va plus loin que la montagne (x2)": lambda h: h('foret ouverte', R) >= 2 * h('hautes terres sans betes', R)}
if __name__ == '__main__':
    print("JUSQU'A COMBIEN VIT-ON BIEN, en paix (a 5 journees pres du mieux ; a 3 ; a 8)")
    for nom in PAYS: print(f'  {nom:26s}' + ' | '.join(f"{e} : {rond(haut(nom, s, .15, 5))} ({rond(haut(nom, s, .15, 3))} ; {rond(haut(nom, s, .15, 8))})" for e, s in (('rien', ''), ('chefs', 'chefs'), ('+ chemins et roue', R), ('+ canaux', R + ' canal'))))
    r = random.Random(33); T = 200; n = {k: 0 for k in PH}
    for _ in range(T):
        b = {a: x * r.uniform(.65, 1.35) for a, x in B0.items()}; c = {a: x * r.uniform(.65, 1.35) for a, x in C0.items()}; M = r.uniform(3, 8); memo = {}
        def h(nom, s):
            if (nom, s) not in memo: memo[nom, s] = haut(nom, s, .15, M, b, c)
            return memo[nom, s]
        for k, f in PH.items(): n[k] += bool(f(h))
    print(f'\nTous les nombres faux de 35 % au plus, et M entre 3 et 8, {T} tirages :')
    for k, v in n.items(): print(f'{100 * v // T:4d} fois sur 100 : {k}')
