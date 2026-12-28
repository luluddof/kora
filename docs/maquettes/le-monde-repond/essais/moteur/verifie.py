# -*- coding: utf-8 -*-
"""Meme graine = meme partie ; et TAILLE du moteur 4 = TAILLE du moteur 3, au bit pres."""
import sys, hashlib
if sys.argv[1] == '3': sys.path.insert(0, '../grandir/moteur3'); sys.path = [p for p in sys.path if p not in ('', '.')]; from monde3 import Monde
else: from monde4 import Monde
def h(w, fin):
    x = hashlib.md5()
    while w.an < fin:
        w.pas()
        if w.an % 100 == 0: x.update(repr([(s.i, s.N, sorted(s.T.items()), [sorted(d.items()) for d in s.p], sorted((e, tuple(v)) for e, v in s.E.items())) for s in w.P]).encode())
    return x.hexdigest()
if sys.argv[1] in '34': print(sys.argv[1], 'TAILLE', [h(Monde(g), 6000) for g in (1, 2)])
else: print('LOCAL', h(Monde(1, table='LOCAL'), 6000), 'BROUILLE', h(Monde(2, table='BROUILLE2'), 6000))
