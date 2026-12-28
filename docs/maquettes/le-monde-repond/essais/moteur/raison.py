# -*- coding: utf-8 -*-
"""LA RAISON LOCALE : lire la table (ecrite par quelqu'un qui ne connait ni les pays ni le but), la melanger pour BROUILLE, et en faire un accord. Aucune note n'est changee ici.
accord d'un effet = moyenne, sur ses notes non nulles, de  note x (2 x nombre - 1) / 2 ;  accord d'une facon = moyenne des accords, le corps comptant double ;  effet absent de la table = 0."""
import json, os, random
from nature3 import *
NOMS = ['GARDE', 'PARTIR', 'SERRES', 'ETRANGERS', 'OUVERT', 'EAU']
OUVERT = {p: (P['herbe'] + 5 - P['bois'] + 5 - P['pente']) / 15 for p, P in PAYS.items()}
FLOTTE = {e.n for e in EFF if 'flot' in e.tags}                          # ce qui porte en flottant
EAU_MANGE = {e.n for e in EFF if MA in e.sert and ('eau' in e.tags or 'lagune' in e.pays)}      # filet, maree, jardin sur l'eau
_l = lambda s: s.replace('’', "'").strip().lower()
_ici = os.path.dirname(os.path.abspath(__file__)); BRUT = json.load(open(os.path.join(_ici, 'table', 'table.json'), encoding='utf-8'))
_R = {'cueillir des plantes sauvages': 'la plante sauvage se cueille', 'guetter et chasser le gibier': 'la bête se guette et se frappe', 'pêcher au filet': 'le filet retient', 'semer et récolter du grain': 'la graine en rend dix',
      'élever des bêtes qui marchent': "la bête douce suit l'homme", 'des bassins que la marée remplit': 'la marée remplit et vide', "des jardins posés sur l'eau": "la terre posée sur l'eau verdit", 'ce qui flotte porte des hommes': 'ce qui est léger flotte'}
_N = {_l(e.nom): e.n for e in EFF}; _num = lambda s: _N[_l(_R.get(s, s))]                      # seuls huit noms avaient ete dits autrement a l'autre agent
REPAS = {_num(s): (d['GARDE'], d['PARTIR']) for s, d in BRUT['manger'].items()}                 # manger : (part qui se garde sous cle, part qui marche avec nous)
assert set(REPAS) == set(BASES[MA])
LIGNES = {k: [(_num(s), tuple(d[a] for a in NOMS)) for s, d in BRUT[CHOSES[k]].items()] for k in (SO, AC, BA, CO)}
for k, L in LIGNES.items():
    for e, _ in L: assert k in EFF[e].sert, (CHOSES[k], EFF[e].nom)
def brouille(j):
    """la meme table, les lignes melangees au hasard entre effets de la meme chose (quatre melanges ; le monde de graine g prend le melange g % 4)"""
    r = random.Random(4000 + j); o = {}
    for k, L in LIGNES.items():
        n = [x for _, x in L]; r.shuffle(n)
        for (e, _), x in zip(L, n): o[k, e] = x
    return o
NOTES = {'LOCAL': {(k, e): n for k, L in LIGNES.items() for e, n in L}, **{'BROUILLE%d' % j: brouille(j) for j in range(4)}}
_c = {}
def coefs(table, c, ote=None):
    """l'accord d'une facon est une somme : constante + coefficient x nombre. On calcule ces sept nombres une fois. ote = le nombre enleve (apres coup) : ses notes comptent zero"""
    q = _c.get((id(table), c, ote))
    if q is None:
        k, b, A = c; a = 0.; v = [0.] * 6; tot = 2 + len(A)
        for e, p in [(b, 2)] + [(e, 1) for e in A]:
            n = table.get((k, e)) or (0,) * 6; n = [0 if i == ote else x for i, x in enumerate(n)]; m = sum(x != 0 for x in n)
            if m:
                for i, x in enumerate(n): a -= p * x / 2 / m / tot; v[i] += p * x / m / tot
        q = _c[id(table), c, ote] = (a, v)
    return q
if __name__ == '__main__':
    print({EFF[e].nom: v for e, v in REPAS.items()}); print({p: round(v, 2) for p, v in OUVERT.items()}); print([EFF[e].nom for e in sorted(FLOTTE)], [EFF[e].nom for e in sorted(EAU_MANGE)])
    for k in LIGNES: print(CHOSES[k], ':', len(LIGNES[k]), 'effets notes sur', len(SERT[k]), '; absents (accord 0) :', ', '.join(EFF[e].nom for e in SERT[k] if (k, e) not in NOTES['LOCAL']))
    # preuve sur un exemple : la regle ecrite a la main et les coefficients donnent le meme accord
    vie = (.9, .1, .8, .3, .7, .2); f = lambda e: (lambda L: sum(L) / len(L) if L else 0.)([n * (2 * x - 1) / 2 for n, x in zip(NOTES['LOCAL'].get((AC, e), (0,) * 6), vie) if n])
    b, A = NUM['chacun a un dessus et un dessous'], (NUM['le serment lie'], NUM['un signe vaut un son']); q = coefs(NOTES['LOCAL'], (AC, b, A)); print('controle : %.6f = %.6f' % ((2 * f(b) + sum(map(f, A))) / 4, q[0] + sum(x * y for x, y in zip(q[1], vie))))
