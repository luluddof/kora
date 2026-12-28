"""LA BONNE TAILLE. Aucun plafond n'est pose. Chaque chose a faire a une GEOMETRIE, et la geometrie dit ce que devient son prix PAR PERSONNE quand on est dix fois plus :
  AUTOUR (ce que l'on va chercher sur une surface : grain, bois)      x 3,2     (la distance grandit comme la racine)
  LA PEAU (un mur autour des maisons)                                 / 3,2     (un four, un grenier, une coque : / 2,2)
  POUR TOUS (un savoir, un calendrier, un pont : un seul sert a tous) / 10
  ENTRE TOUS (chacun doit s'entendre avec chacun)                     x 10 ; par ETAGES : + un etage
Le total a un creux : la taille ou l'on vit le mieux ICI, avec ce que l'on sait faire. Nombres d'entree tous ci-dessous, choisis avant de lire le resultat."""
import math, random
from taille import B0, PAYS, choix
BOIS = {'foret ouverte': .8, 'vallee du fleuve': .06, 'steppe': .04, 'hautes terres sans betes': .12, 'grand nord': .03, 'iles': .4}   # part du pays en bois
C0 = dict(brule=.6, repousse=300., mur_m=5.5, place=100., dispute=.02, etage=4., faire=37., speciale=.15, commun=1500.)
def prix(nom, N, sait, danger, B=B0, C=C0, detail=False):
    """journees par personne et par an (il y en a 125)"""
    p = PAYS[nom]; ok = lambda f: (('chemin' not in f) or 'chemin' in sait) and (('canal' not in f) or 'canal' in sait) and (('rouler' not in f) or 'roue' in sait) and (('betes' not in f) or 'betes' in sait)
    l = [x for x in choix(p, B, N) if ok(x[1])]; grain = l[0][0] * 125 if l else 999
    q = dict(p, dens=C['repousse'] * BOIS[nom] / C['brule']); l2 = [x for x in choix(q, dict(B, besoin=C['brule']), N) if ok(x[1])]; bois = l2[0][0] * 125 if l2 else 999
    mur = danger * C['mur_m'] * 2 * math.sqrt(math.pi * N * C['place']) / N
    parler = C['dispute'] * N; chefs = C['etage'] * math.log(max(N, 7), 7); accord = min(parler, chefs) if 'chefs' in sait else parler
    faire = C['faire'] * (N / 30) ** -C['speciale']; commun = min(12., C['commun'] / N)                # sous une certaine taille on s'en passe : cela coute 12 journees de vie moins bonne
    t = dict(grain=grain, bois=bois, mur=mur, accord=accord, faire=faire, commun=commun)
    return t if detail else sum(t.values())
NS = [30 * 1.12 ** i for i in range(100)]
def creux(nom, sait, danger, B=B0, C=C0):
    v = [(prix(nom, N, sait, danger, B, C), N) for N in NS]; m, N = min(v); bons = [n for x, n in v if x <= m + 3]          # a trois journees pres
    return N, m, min(bons), max(bons)
rond = lambda n: f"{float(f'{n:.1g}'):,.0f}"
if __name__ == '__main__':
    ETAPES = [('rien de special', ''), ('des chefs', 'chefs'), ('chefs, chemins, roue', 'chefs chemin roue'), ('tout cela et les canaux', 'chefs chemin roue canal betes')]
    for danger, t in ((.15, 'EN PAIX'), (1., 'DES VOISINS DANGEREUX')):
        print('\n' + t + ' : la taille ou l on vit le mieux (entre parentheses : de ... a ..., a trois journees pres)')
        for nom in PAYS: print(f'  {nom:26s}' + ' | '.join(f"{e}: {rond(c[0])} ({rond(c[2])} a {rond(c[3])})" for e, s in ETAPES for c in [creux(nom, s, danger)]))
    print('\nCE QUI PESE, foret ouverte, danger moyen, chefs :'); 
    for N in (30, 100, 300, 1000, 3000, 10000, 30000): print(f'  {N:7,d}', {k: round(x, 1) for k, x in prix('foret ouverte', N, 'chefs', .5, detail=True).items()}, 'total', round(prix('foret ouverte', N, 'chefs', .5), 1))
    r = random.Random(9); print('\nFRAGILE ? tous les nombres bouges au hasard de 20 % au plus, 200 fois, chefs, danger moyen : neuf fois sur dix entre')
    for nom in PAYS:
        v = sorted(creux(nom, 'chefs', .5, {a: x * r.uniform(.8, 1.2) for a, x in B0.items()}, {a: x * r.uniform(.8, 1.2) for a, x in C0.items()})[0] for _ in range(200)); print(f'  {nom:26s} {rond(v[10])} et {rond(v[189])}  (x{v[189] / v[10]:.1f})')
