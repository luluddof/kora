"""LA MEILLEURE FACON CHANGE-T-ELLE AVEC LA TAILLE, ET AVEC LA TERRE ?  Meme nature pour tous. On demande : N personnes vivent au meme endroit ;
quelle est la facon la moins chere d'apporter leur grain, en journees de travail, tout compris (gens, betes, engins, chemin a faire et a entretenir) ?
Ajoute apres avoir vu une betise de porter.py : LA PENTE (sans elle, la roue gagnait en montagne). Aucun autre nombre n'a change."""
import math, random, itertools
G = 9.81
B0 = dict(pousse_gens=110., pousse_bete=500., foin=12., v_dos=25., v_roue=20., v_eau=30., dos=25., barque=700.,
          g_boue=.55, g_foret=.45, g_herbe=.35, g_dur=.45, g_neige=.06, r_boue=.30, r_foret=.22, r_herbe=.08, r_dur=.035, r_neige=.20,
          luge=8., char=25., besoin=.25, rend=4., faire_char=40., faire_barque=60., chemin=120., tranchee=4000., marche=1.)
PAYS = {  # sol, pente, eau (km de riviere navigable), plat arrosable ?, betes ?, gens nourris au km2 par le surplus
  'foret ouverte': dict(sol='foret', pente=.04, eau=0, plat=0, bete=1, dens=1.6), 'vallee du fleuve': dict(sol='boue', pente=.005, eau=400, plat=1, bete=1, dens=18.),
  'steppe': dict(sol='herbe', pente=.02, eau=0, plat=0, bete=1, dens=1.), 'hautes terres sans betes': dict(sol='dur', pente=.20, eau=0, plat=0, bete=0, dens=3.8),
  'grand nord': dict(sol='neige', pente=.02, eau=0, plat=0, bete=1, dens=.12), 'iles': dict(sol='foret', pente=.08, eau=300, plat=0, bete=0, dens=4.2)}
def choix(p, B, N):
    """[(part des journees de travail, nom)] de la moins chere a la plus chere ; None si la nature dit non"""
    r = math.sqrt(N / (math.pi * p['dens'])); d = 2 / 3 * r; besoin = N * B['besoin'] * d; dispo = N * 125.; o = []       # tonnes-km par an ; journees par an (un sur deux travaille)
    for c, q, voie in itertools.product(('porter', 'glisser', 'rouler', 'flotter'), ('des gens', 'des betes'), ('', 'chemin', 'tranchee')):
        bete = q == 'des betes'
        if bete and (not p['bete'] or c == 'flotter'): continue
        if voie == 'tranchee' and (c != 'flotter' or not p['plat']): continue
        if voie == 'chemin' and c == 'flotter': continue
        pente = p['pente'] * (.6 if voie == 'chemin' else 1); fixe = 0.; dd = d; rr = r
        if c == 'flotter':
            if voie == '':
                if not p['eau'] or r * r * math.pi > 2 * p['eau'] * 8: continue                   # la riviere ne dessert que huit km de chaque cote
                dd = min(p['eau'] / 2, N / p['dens'] / 16 / 2) if r > 8 else d
            kg, v, foin = B['barque'], B['v_eau'], 0
        elif c == 'porter':
            kg = B['dos'] * (3 if bete else 1) * max(.3, 1 - 1.5 * pente); v, foin = B['v_dos'] * (.8 if bete else 1), B['foin'] * bete
        else:
            sol = 'dur' if voie == 'chemin' else p['sol']; mu = B[('g_' if c == 'glisser' else 'r_') + sol] + pente
            kg = B['pousse_bete' if bete else 'pousse_gens'] / (G * mu) - B['luge' if c == 'glisser' else 'char'] * (5 if bete else 1); v, foin = B['v_roue'] * (.8 if bete else 1), B['foin'] * bete
        if kg <= 2: continue
        t = besoin * dd / d; tkm = kg / 1000 * v / 2; jours = t / tkm
        if foin * 2 * dd / v > kg / 2: continue                                                   # la bete mange plus de la moitie de la charge
        engins = jours / 200
        cout = jours * (1 + foin / B['rend']) + 2 * dd / v * 0
        cout += engins * (B['faire_char'] if c == 'rouler' else B['faire_barque'] if c == 'flotter' else 5) * (3 if bete else 1) / 5
        if voie == 'chemin': cout += 4 * rr * B['chemin'] / 10                                    # quatre chemins, refaits tous les dix ans
        if voie == 'tranchee': cout += 2 * rr * B['tranchee'] / 25                                # deux canaux, recures : tout est refait en 25 ans
        o.append((cout / dispo, c + ' ' + ('avec ' + q if bete else 'a la main') + (', sur un chemin fait' if voie == 'chemin' else ', dans un canal creuse' if voie else '')))
    return sorted(o)
TAILLES = (30, 300, 3000, 30000, 300000)
if __name__ == '__main__':
    r = random.Random(5); suite = {}
    for nom, p in PAYS.items():
        print('\n' + nom.upper()); suite[nom] = []
        for N in TAILLES:
            l = choix(p, B0, N); w = {}; k = 0
            for _ in range(300):
                b = {a: x * r.uniform(.8, 1.2) for a, x in B0.items()}; q = dict(p, dens=p['dens'] * r.uniform(.8, 1.2), pente=p['pente'] * r.uniform(.8, 1.2)); m = choix(q, b, N)
                if m: w[m[0][1]] = w.get(m[0][1], 0) + 1; k += 1
            c, f = l[0]; dos = [x for x, y in l if y == 'porter a la main'][0]
            suite[nom].append(f)
            print(f"  {N:7,d} personnes, rayon {math.sqrt(N / math.pi / p['dens']):5.0f} km : {f:48s} {100 * c:6.1f} % du travail   (a dos d'homme : {100 * dos:6.1f} %)   garde la 1re place {100 * w.get(f, 0) // max(1, k):3d} fois sur 100")
    print('\nCombien de facons differentes en montant de 30 a 300 000 :', {n: len(set(s)) for n, s in suite.items()})
    for N, c in zip(TAILLES, zip(*suite.values())): print(f'A {N:,d} personnes, les six pays ont {len(set(c))} facons differentes')
