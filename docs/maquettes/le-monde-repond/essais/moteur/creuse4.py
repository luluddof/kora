# -*- coding: utf-8 -*-
"""APRES LE GEL : chercher les faux succes. Rien ne juge ici."""
import sys
from mesures4 import *
from raison import NOTES, coefs
G = list(range(601, 621)); R = charge('mesure', ['TAILLE', 'LOCAL', 'BROUILLE'])
P = lambda v, g, a: R[v][g]['ph'][a]['pays']; s4 = lambda x, y: m(sim(a, b) for a, b in zip(x, y))
print('1. LA DIVERSITE EST-ELLE ENTRE PAYS, OU ENTRE PEUPLES ? ressemblance des facons principales, quatre choses')
for v in R:
    for a in (3000, 6000):
        I = []; J = []; NJ = []; f1 = []; np = []
        for g in G:
            Q = P(v, g, a)
            for p in NP:
                L = [x for x in Q[p]['peuples'] if x[0] >= .03 * Q[p]['n']]; np.append(sum(1 for x in Q[p]['peuples'] if x[0] >= .05 * Q[p]['n'])); f1.append(Q[p]['peuples'][0][0] / Q[p]['n'])
                I += [s4(x[4], y[4]) for x, y in itertools.combinations(L, 2) if x[1] != y[1]]
            for p, q in C6:
                X = [x for x in Q[p]['peuples'] if x[0] >= .03 * Q[p]['n']]; Y = [x for x in Q[q]['peuples'] if x[0] >= .03 * Q[q]['n']]; J += [s4(x[4], y[4]) for x in X for y in Y if x[1] != y[1]]
        print('   %-8s an %d : deux peuples du MEME pays %.0f (%d paires) ; deux peuples de deux pays %.0f ; peuples a 5 %% ou plus par pays %.1f ; part du plus grand %.0f %%' % (v, a, 100 * m(I), len(I), 100 * m(J), m(np), 100 * m(f1)))
print('\n2. PETITS PEUPLES FIGES ? L1 de LOCAL selon le nombre de peuples du monde ; nouveautes des quatre choses')
for a in (3000, 6000):
    o = l1(R['LOCAL'], G, a); L = sorted((R['LOCAL'][g]['ph'][a]['n'], 100 * o[g][0] / o[g][1]) for g in G); print('   an %d, (peuples, ressemblance) :' % a, ' '.join('%d:%.0f' % x for x in L), '; lien %.2f' % st.correlation([math.log(x) for x, _ in L], [y for _, y in L]))
print('\n3. LES FACONS : combien de differentes, lesquelles, effets jamais pris (quatre choses, facon principale du plus grand peuple, 120 pays)')
for v in R:
    for a in (3000, 6000):
        for k in Q4:
            c = collections.Counter(P(v, g, a)[p]['dom'][k][1] for g in G for p in NP); f = collections.Counter(P(v, g, a)[p]['dom'][k] for g in G for p in NP); print('   %-8s an %d %-18s %d facons ; la plus courante %.0f %% ; corps : %s' % (v, a, CHOSES[k], len(f), 100 * f.most_common(1)[0][1] / 120, ', '.join('%s %.0f' % (EFF[e].nom, 100 * z / 120) for e, z in c.most_common(5))))
    vus = {(e[3], x) for g in G for e in R[v][g]['ev'] if e[3] in Q4 for x in (e[4][1],) + tuple(e[4][2])}; print('   %s : effets (usages) jamais pris par un pays en 6000 ans : %d sur 93 :' % (v, sum((k, e) not in vus for k in Q4 for e in SERT[k])), ' | '.join('%s (%s)' % (EFF[e].nom, CHOSES[k]) for k in Q4 for e in SERT[k] if (k, e) not in vus and (k, e) in NOTES['LOCAL']))
print('\n4. LOCAL PAR PAYS : le corps principal de chaque chose (sur 20 mondes)')
for a in (3000, 6000):
    for p in NP: print('   an %d %-20s' % (a, p), ' || '.join(', '.join('%s %d' % (EFF[e].nom, z) for e, z in collections.Counter(P('LOCAL', g, a)[p]['dom'][k][1] for g in G).most_common(3)) for k in Q4))
print('\n5. LES SIX NOMBRES par pays (plus grand peuple, moyenne de 20 mondes, LOCAL ; entre parentheses : ecart type)')
for a in (1000, 3000, 6000):
    for p in NP: print('   an %d %-20s' % (a, p), ' '.join('%s %.2f (%.2f)' % (n, m(P('LOCAL', g, a)[p]['vie'][i] for g in G), st.pstdev(P('LOCAL', g, a)[p]['vie'][i] for g in G)) for i, n in enumerate(NOMS)))
    print('   an %d : ecart moyen entre deux pays d\'un meme monde :' % a, ' '.join('%s %.2f' % (n, m(abs(P('LOCAL', g, a)[p]['vie'][i] - P('LOCAL', g, a)[q]['vie'][i]) for g in G for p, q in C6)) for i, n in enumerate(NOMS)))
print('\n6. POURQUOI LA RESSEMBLANCE REMONTE (LOCAL, paires de pays d\'un meme monde)')
for v in ('LOCAL', 'TAILLE'):
    for a in (3000, 6000):
        X = [(g, p, q, m(ressemble(P(v, g, a)[p]['mel'], P(v, g, a)[q]['mel'], k) for k in Q4)) for g in G for p, q in C6]; dv = lambda x: m(abs(u - w) for u, w in zip(P(v, x[0], a)[x[1]]['vie'], P(v, x[0], a)[x[2]]['vie'])); me = lambda x: P(v, x[0], a)[x[1]]['i'] == P(v, x[0], a)[x[2]]['i']
        c = [x[3] for x in X if not me(x) and CONTACT.get((x[1], x[2]), 0)]; d = [x[3] for x in X if not me(x) and not CONTACT.get((x[1], x[2]), 0)]; e = [x[3] for x in X if me(x)]
        print('   %-7s an %d : meme peuple %.0f (%d paires) ; pays qui se touchent %.0f (%d) ; qui ne se touchent pas %.0f (%d)' % (v, a, 100 * m(e), len(e), 100 * m(c), len(c), 100 * m(d), len(d)), end='')
        if v == 'LOCAL':
            Y = sorted((dv(x), x[3]) for x in X if not me(x)); n = len(Y) // 3; print(' ; vies proches %.0f (ecart %.2f), moyennes %.0f, eloignees %.0f (ecart %.2f) ; lien %.2f' % (100 * m(y for _, y in Y[:n]), m(x for x, _ in Y[:n]), 100 * m(y for _, y in Y[n:2 * n]), 100 * m(y for _, y in Y[2 * n:]), m(x for x, _ in Y[2 * n:]), st.correlation(*zip(*Y))))
        else: print()
print('\n7. LES FACONS SUIVENT-ELLES LA RAISON ? accord moyen de la facon principale (de -1 a +1), et part d\'ajouts sans note')
for v in ('LOCAL', 'BROUILLE'):
    for a in (3000, 6000):
        print('   %-8s an %d :' % (v, a), ', '.join('%s %+.2f' % (CHOSES[k], m(P(v, g, a)[p]['peuples'][0][5][k - 4] for g in G for p in NP)) for k in Q4), '; ajouts sans note : %.0f %%' % (100 * m((k, e) not in NOTES['LOCAL'] for g in G for p in NP for k in Q4 for e in P(v, g, a)[p]['dom'][k][2])))
A = charge('mesure_apres')
if A:
    print('\n8. ENLEVER LES NOMBRES UN PAR UN (LOCAL ; apres coup)'); A['LOCAL'] = R['LOCAL']; A['TAILLE'] = R['TAILLE']
    for v in ['LOCAL'] + ['sans_' + n for n in NOMS] + ['TAILLE']:
        if len(A.get(v, {})) < 20: continue
        t = [l2_val(l2_table(A[v], G, a)) for a in (3000, 6000)]; print('   %-15s L1 : %.1f a 3000, %.1f a 6000 | L2 : %.1f a 3000, %.1f a 6000 | nouveautes %.1f | peuples a 6000 (mediane) %d' % (v, moy(l1(A[v], G, 3000))(G), moy(l1(A[v], G, 6000))(G), t[0][0] - t[0][1], t[1][0] - t[1][1], sum(e[0] == 'n' for g in G for e in A[v][g]['ev']) / 120, st.median(A[v][g]['ph'][6000]['n'] for g in G)))
