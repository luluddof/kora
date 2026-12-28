# -*- coding: utf-8 -*-
"""APRES LE GEL : chercher, dans les 20 mondes LOCAL, deux pays qui prennent dans le meme siecle deux corps differents pour la meme chose ; et dire si la raison locale y est pour quelque chose.
Pour chaque peuple : ce que tient SA facon et ce que tiendrait celle de l'autre, avec sa vie ; puis avec la vie de l'autre."""
import sys, pickle
from mesures4 import *
def note(s, x, vie=None):
    """(taille tenue, accord, ce que cela vaut) de la facon x pour ce peuple, avec sa vie ou une autre"""
    v0 = s.vie; k = x[0]
    if vie: s.vie = vie
    s._ac = {}; z = s.statique(x); o = z if isinstance(z, str) else (s.ici[0] / s.x_de(k, z, *s.ici), s.accord(z[5]), s.gain(k, z)[1] + s.pli_de(k, x[3]), s.ici[0] / s.x_de(k, z, *s.ici) / 10 ** s.accord(z[5])); s.vie = v0; s._ac = {}; return o
def un(g):
    w = Monde(g, table='LOCAL'); dom = {}; ev = []; o = []
    while w.an < 6000:
        w.pas()
        if w.an % 20 or w.an < 400: continue
        for p in NP:
            L = gens_du_pays(w, p)
            if not L: continue
            s = max(L, key=lambda a: (a[1], a[0].i))[0]
            for k in Q4:
                x = max(s.p[k], key=s.p[k].get)
                if s.p[k][x] < .5: continue
                a = dom.get((s.i, k)); dom[s.i, k] = x[1]
                if a is None or a == x[1] or s.src.get(x) == 'gens': continue
                for an, p2, i2, x2, a2, n2 in ev:
                    if x2[0] != k or w.an - an > 100 or p2 == p or i2 == s.i or x2[1] == x[1]: continue
                    t = w.par_id[i2]
                    if t.mort or t.p[k].get(x2, 0) < .3: continue
                    o.append(dict(g=g, k=k, an=(an, w.an), p=(p2, p), i=(i2, s.i), N=(int(n2), int(s.N)), x=(x2, x), avant=(a2, a), src=(t.src.get(x2), s.src.get(x)), vie=(t.vie, s.vie), T=(dict(t.T), dict(s.T)), lui=(note(t, x2), note(t, x), note(t, x2, s.vie), note(t, x, s.vie)), moi=(note(s, x), note(s, x2), note(s, x, t.vie), note(s, x2, t.vie))))
                ev.append((w.an, p, s.i, x, a, s.N))
    return o
if __name__ == '__main__':
    with Pool(int(sys.argv[1])) as p: O = [x for o in p.map(un, range(601, 621), chunksize=1) for x in o]
    pickle.dump(O, open('histoires.pk', 'wb')); ok = [o for o in O if not any(isinstance(z, str) for z in o['lui'] + o['moi'])]; print(len(O), 'paires dans le meme siecle ;', len(ok), 'ou chacun pouvait prendre la facon de l\'autre')
    juste = [o for o in ok if o['lui'][0][2] > o['lui'][1][2] and o['moi'][0][2] > o['moi'][1][2]]; print(len(juste), 'ou chacun a pris la meilleure des deux pour lui')
    rai = [o for o in juste if o['lui'][0][1] > o['lui'][1][1] and o['moi'][0][1] > o['moi'][1][1]]; fl = [o for o in juste if o['lui'][2][2] < o['lui'][3][2] or o['moi'][2][2] < o['moi'][3][2]]; print(len(rai), 'ou l\'accord pousse chacun vers sa facon ;', len(fl), 'ou, avec la vie de l\'autre, l\'un des deux aurait choisi comme lui')
    fort = sorted([o for o in fl if o in rai] or rai, key=lambda o: -(o['lui'][0][1] - o['lui'][1][1] + o['moi'][0][1] - o['moi'][1][1]))
    from raconte4 import dire
    for o in fort[:8]:
        print('\nmonde %d, %s' % (o['g'], CHOSES[o['k']]))
        for j, c in ((0, 'lui'), (1, 'moi')):
            print('  an %d %s, peuple %d, %d personnes : %s   [%s ; avant : %s]' % (o['an'][j], o['p'][j], o['i'][j], o['N'][j], dire(o['x'][j]), o['src'][j], EFF[o['avant'][j]].nom)); print('      vie', ' '.join('%s %.2f' % z for z in zip(NOMS, o['vie'][j])), '| terre', {p: int(t) for p, t in o['T'][j].items()}); q = o[c]
            print('      sa facon tient %d (accord %+.2f, vaut %.1f) ; celle de l\'autre %d (%+.2f, %.1f) | avec la vie de l\'autre : la sienne %d (%.1f), l\'autre %d (%.1f)' % (*q[0][:3], *q[1][:3], q[2][0], q[2][2], q[3][0], q[3][2]))
