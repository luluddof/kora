# -*- coding: utf-8 -*-
"""RACONTER. raconte4.py lecteur (LECTEUR4.txt et CLE4.txt) | peuple VARIANTE graine numero"""
import sys, pickle, random
from monde4 import *
def dire(x, clair=False):
    k, b, A, f = x; n = (lambda e: EFF[e].clair) if clair else (lambda e: EFF[e].nom)
    return n(b) + (' ; en plus, ' + ', et '.join(n(a) for a in A) if A else '') + ' ; ' + ('chacun le fait' if f == 0 else 'on le fait à tour de rôle' if f == 1 else 'tenu par ' + FORMES[f][0])
def ligne(d):
    q, a = d[1], d[2:]
    if q == 'craque': return 'CRAQUE : %s (on est %d, cela tient %d)' % (CHOSES[a[0]], a[1], a[2])
    if q == 'tient': return 'tient de nouveau : %s (%d personnes), par : %s' % (CHOSES[a[0]], a[1], dire(a[2]))
    if q == 'decouvre': return 'découvre : %s (%s)' % (EFF[a[0]].nom, a[1])
    if q == 'oublie': return 'OUBLIE : %s' % EFF[a[0]].nom
    if q == 'chute': return 'CHUTE (%s) : de %d à %d personnes' % a
    return q + ' ' + ' '.join(str(x) for x in a)
def charge(v, g, d='mesure'): return pickle.load(open('%s/%s_%d.pk' % (d, v, g), 'rb'))
def peuple(v, g, i, d='mesure'):
    ne, p, m, fin, D = charge(v, g, d)['dits'][i]; print('peuple', i, 'né en', ne, p, 'mère', m, 'fin', fin)
    for x in D: print('%5d  %s' % (x[0], ligne(x)))
def lecteur(d='mesure'):
    """quatre mondes, deux LOCAL et deux BROUILLE, graines differentes, tires au sort parmi les 20 ; ordre des mondes et des pays tire au sort ; seulement les quatre choses des gens, an 3000, le plus grand peuple de chaque pays"""
    r = random.Random('la raison locale'); g = r.sample(range(601, 621), 4); L = list(zip(['LOCAL', 'LOCAL', 'BROUILLE', 'BROUILLE'], g)); r.shuffle(L); T = []; K = []
    for i, (v, g) in enumerate(L):
        P = charge(v, g, d)['ph'][3000]['pays']; X = [p for p in PAYS if P[p]]; r.shuffle(X); a = 'ABCD'[i]; T.append('\nMONDE %s' % a); K.append('MONDE %s = %s, graine %d' % (a, v, g))
        for n, p in enumerate(X, 1):
            T.append('\n  Pays %s%d' % (a, n)); K.append('  %s%d = %s' % (a, n, p))
            for k in (SO, AC, BA, CO): T.append('    %-19s %s.' % (['Se souvenir', "S'accorder", 'Se battre', 'Se faire confiance'][k - 4], dire(P[p]['dom'][k], True)))
    open('LECTEUR4.txt', 'w', encoding='utf-8', newline='\n').write('QUATRE CHOSES DE CHAQUE PAYS, À L\'AN 3000. Le plus grand peuple de chaque pays. Quatre mondes, sans lien entre eux. Ordre tiré au sort. Les six pays sont chaque fois :\n' + ', '.join(PAYS) + '.\nQuel pays est lequel ? Les réponses sont dans CLE4.txt : ne pas l\'ouvrir avant.\n' + '\n'.join(T) + '\n')
    open('CLE4.txt', 'w', encoding='utf-8', newline='\n').write('LES RÉPONSES (ne pas ouvrir avant d\'avoir lu LECTEUR4.txt)\n' + '\n'.join(K) + '\n')
if __name__ == '__main__':
    a = sys.argv
    if a[1] == 'peuple': peuple(a[2], int(a[3]), int(a[4]))
    else: lecteur()
