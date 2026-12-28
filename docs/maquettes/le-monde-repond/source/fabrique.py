"""Fabrique la page le-monde-repond.html : les nombres viennent de taille.py et bonne_taille.py, jamais ecrits a la main."""
import json, math, os, itertools
from taille import B0, PAYS, choix
from bonne_taille import prix, C0, BOIS
ici = os.path.dirname(os.path.abspath(__file__))
NS = [round(30 * 1.25 ** i) for i in range(48)]
SAIT = ['chemin', 'roue', 'betes', 'canal']
NOMS = {'foret ouverte': 'Forêt ouverte', 'vallee du fleuve': 'Vallée du fleuve', 'steppe': 'Steppe', 'hautes terres sans betes': 'Hautes terres, sans bêtes', 'grand nord': 'Grand nord', 'iles': 'Îles'}
d = dict(ns=NS, pays=[], sait=SAIT); facons = []
def facon(nom, N, s):
    ok = lambda f: (('chemin' not in f) or 'chemin' in s) and (('canal' not in f) or 'canal' in s) and (('rouler' not in f) or 'roue' in s) and (('betes' not in f) or 'betes' in s)
    f = [x for x in choix(PAYS[nom], B0, N) if ok(x[1])][0][1]
    if f not in facons: facons.append(f)
    return facons.index(f)
for nom in PAYS:
    q = dict(nom=NOMS[nom], g=[], b=[], f=[])
    for k in range(16):
        s = ' '.join(x for i, x in enumerate(SAIT) if k >> i & 1); t = [prix(nom, N, s, 1., detail=True) for N in NS]
        q['g'].append([round(x['grain'], 1) for x in t]); q['b'].append([round(x['bois'], 1) for x in t]); q['f'].append([facon(nom, N, s) for N in NS])
    d['pays'].append(q)
t = [prix('foret ouverte', N, 'chefs', 1., detail=True) for N in NS]; u = [prix('foret ouverte', N, '', 1., detail=True) for N in NS]
d.update(mur=[round(x['mur'], 1) for x in t], faire=[round(x['faire'], 1) for x in t], commun=[round(x['commun'], 1) for x in t], chefs=[round(x['accord'], 1) for x in t], parole=[round(min(x['accord'], 9999), 1) for x in u], facons=facons)
from porter import facons as fp, BASE, PAYS as PP
d['roue'] = []
for s, n in (('boue', 'dans la boue'), ('foret', 'en forêt'), ('neige', 'dans la neige'), ('herbe', "dans l'herbe"), ('dur', 'sur un sol dur')):
    l = {f[0]: f[1] for f in fp(dict(PP['la foret ouverte'], sol=s), BASE)}; d['roue'].append([n, round(l.get('rouler', 0))])
G = 9.81
def charge(p, c, bete, route):
    """kg que porte un homme (ou une bete), memes formules que taille.py"""
    pente = p['pente'] * (.6 if route else 1); sol = 'dur' if route else p['sol']; B = B0
    if c == 'porter': return B['dos'] * (3 if bete else 1) * max(.3, 1 - 1.5 * pente)
    mu = B[('g_' if c == 'glisser' else 'r_') + sol] + pente
    return max(0, B['pousse_bete' if bete else 'pousse_gens'] / (G * mu) - B['luge' if c == 'glisser' else 'char'] * (5 if bete else 1))
d['charge'] = [dict(nom=NOMS[n], eau=bool(p['eau']), kg=[[[round(charge(p, c, b, r)) for c in ('porter', 'glisser', 'rouler')] for r in (0, 1)] if (p['bete'] or not b) else [None, None] for b in (0, 1)]) for n, p in PAYS.items()]
for x in d['charge']: print(x)
h = open(os.path.join(ici, 'page.html'), encoding='utf-8').read().replace('/*DONNEES*/', 'const D=' + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + ';')
open(os.path.join(ici, '..', 'le-monde-repond.html'), 'w', encoding='utf-8', newline='\n').write(h); print(len(h), facons)
