# -*- coding: utf-8 -*-
"""LA SANTE seulement (graines 1 a 6) : combien de peuples, combien de gens, ou en est la terre. Aucune mesure T1 a T8 ici."""
import sys, time, collections, statistics as st
from monde4 import *
from raison import NOMS
if __name__ == '__main__':
    mode = sys.argv[1]; G = [int(x) for x in sys.argv[2].split(',')]; fin = int(sys.argv[3]) if len(sys.argv) > 3 else 6000
    for g in G:
        t = time.time(); w = Monde(g, table=None if mode == 'TAILLE' else mode + str(g % 4) if mode == 'BROUILLE' else mode, pas10=float(sys.argv[4]) if len(sys.argv) > 4 else 10.); print('=== graine', g, mode)
        while w.an < fin:
            w.pas()
            if w.an in (500, 1000, 2000, 3000, 4000, 5000, 6000):
                N = sorted((s.N for s in w.P), reverse=True); Z = sum(N) or 1
                print('an %d : %d peuples, %.0f milliers ; plus grands %s ; median %d | pays %s | libre %s | K moyen %s | cap max %s' % (w.an, len(N), Z / 1000, ' '.join('%.0f' % x for x in N[:3]), st.median(N) if N else 0, ' '.join('%.0f' % (sum(s.N * s.T.get(p, 0) / sum(s.T.values()) for s in w.P) / 1000) for p in PAYS),
                      ' '.join('%.0f' % (100 * w.libre[p] / SURFACE[p]) for p in PAYS), ' '.join('%.2f' % (sum(s.N * s.K[k] for s in w.P) / Z) for k in range(8)), ' '.join('%.1f' % max(s.caps[c] for s in w.P) for c in range(5))))
                if w.an in (1000, 3000, 6000): L = [s for s in w.P if s.N >= 50]; print('    LA VIE (dixieme le plus bas, milieu, dixieme le plus haut des peuples) :', ' | '.join('%s %.2f %.2f %.2f' % (n, *(lambda X: (X[len(X) // 10], X[len(X) // 2], X[-1 - len(X) // 10]))(sorted(s.vie[i] for s in L))) for i, n in enumerate(NOMS)))
        c = collections.Counter(x[1] for s in w.P + w.morts for x in s.chutes); f = collections.Counter(s.fin[1] if isinstance(s.fin[1], str) else s.fin[1][0] for s in w.morts)
        print('   guerres %d (ratees %d, soumis %d, prises %d), scissions %d, colons %d, borne %d ; chutes %s ; fins %s ; %.1f s' % (w.guerres, w.defaites, w.soumis, w.prises, w.scissions, w.colons, w.borne, dict(c), dict(f), time.time() - t), flush=True)
