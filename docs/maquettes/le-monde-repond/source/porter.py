"""UNE CHAINE ENTIERE, CALCULEE DE BOUT EN BOUT : porter -> combien vivent ensemble -> quels metiers tiennent.
Rien n'est ecrit pour une technique : on combine COMMENT (porter, glisser, rouler, flotter) x QUI POUSSE (des gens, des betes) x LE SOL D'ICI. Les noms viennent apres.
Nombres d'entree (tous la) : frottements, pousse d'un homme et d'une bete, ce qu'ils mangent, vitesse. Le reste se calcule."""
import math, random, itertools
G = 9.81
BASE = dict(
    pousse=dict(gens=110., bete=500.),            # newtons tenus toute la journee
    mange=dict(gens=1.0, bete=12.),               # kg de grain par jour (une bete broute la moitie)
    vit=dict(porter=25., glisser=20., rouler=20., flotter=30.),   # km par jour
    dos=25.,                                      # kg sur un dos
    glisse=dict(boue=.55, foret=.45, herbe=.35, dur=.45, neige=.06),
    roule=dict(boue=.30, foret=.22, herbe=.08, dur=.035, neige=.20),
    engin=dict(porter=0, glisser=8., rouler=25., flotter=0),       # kg d'engin a trainer par homme ou x5 pour une bete
    besoin=250., bras_porteurs=.05, jours=250.)   # kg de grain par an ; part des gens qui portent ; jours de travail
PAYS = {  # sol, eau qui porte (part du pays pres d'une riviere, km), betes ?, surplus kg/ha cultive, part cultivable
  'la foret ouverte':       dict(sol='foret', eau=0,   bete=1, surplus=40,  cult=.10),
  'la vallee du fleuve':    dict(sol='boue',  eau=400, bete=1, surplus=150, cult=.30),
  'la steppe':              dict(sol='herbe', eau=0,   bete=1, surplus=25,  cult=.10),
  'les hautes terres sans betes': dict(sol='dur', eau=0, bete=0, surplus=80, cult=.12),
  'le grand nord':          dict(sol='neige', eau=0,   bete=1, surplus=6,   cult=.05),
  'les iles':               dict(sol='foret', eau=300, bete=0, surplus=70,  cult=.15)}
def facons(p, B):
    """toutes les facons de porter que la nature permet ici : (nom, kg par homme, tonnes-km par jour d'homme, kg de grain manges par tonne-km)"""
    o = []
    for c, q in itertools.product(('porter', 'glisser', 'rouler', 'flotter'), ('gens', 'bete')):
        if q == 'bete' and (not p['bete'] or c == 'flotter'): continue
        if c == 'flotter' and not p['eau']: continue
        if c == 'porter': kg = B['dos'] * (3 if q == 'bete' else 1)
        elif c == 'flotter': kg = 700.                                          # par homme a bord : un radeau, une barque
        else:
            mu = B['glisse' if c == 'glisser' else 'roule'][p['sol']]
            kg = B['pousse'][q] / (G * mu) - B['engin'][c] * (5 if q == 'bete' else 1)
        if kg <= 0: continue
        v = B['vit'][c] * (.8 if q == 'bete' else 1)
        tkm = kg / 1000 * v / 2                                                 # retour a vide
        mange = B['mange']['gens'] + (B['mange']['bete'] if q == 'bete' else 0)
        o.append((c + (' avec une bete' if q == 'bete' else ''), kg, tkm, mange / tkm))
    return o
def lieu(p, B, f):
    """combien de gens un seul lieu peut nourrir avec cette facon de porter : la terre d'abord, les bras ensuite. (gens, rayon km, ce qui bute)"""
    nom, kg, tkm, pertes = f
    demi = 500 / pertes                                                         # la moitie du grain est mangee en route
    dens = p['cult'] * 100 * p['surplus'] / B['besoin']                         # gens nourris ailleurs, par km2
    best = 0, 0, ''
    long = p['eau'] if nom.startswith('flotter') else 1e9
    r = 1.
    while r < min(3 * demi, 2500):
        s = math.pi * r * r if r < long else math.pi * long * r                 # le long de l'eau : une bande
        if nom.startswith('flotter'): s = min(math.pi * r * r, 2 * r * 8)        # huit km de chaque cote de l'eau
        d = r * 2 / 3
        n = s * dens * max(0, 1 - d / (2 * demi))
        bras = B['bras_porteurs'] * B['jours'] * tkm * 1000 / (B['besoin'] * d) # part de N que les porteurs peuvent nourrir
        n2 = n if bras >= 1 else 0
        if n2 > best[0]: best = n2, r, 'la terre'
        if bras < 1: return best[0], best[1], 'les bras'
        r *= 1.03
        if nom.startswith('flotter') and r > long: return best[0], best[1], "l'eau s'arrete"
    return best[0], best[1], 'le chemin mange tout'
def tout(p, B=BASE):
    l = [(lieu(p, B, f), f) for f in facons(p, B)]
    return sorted(l, key=lambda x: -x[0][0])
if __name__ == '__main__':
    for nom, p in PAYS.items():
        l = tout(p); (n, r, b), f = l[0]
        print(f"\n{nom.upper()} : un lieu peut nourrir {n:,.0f} personnes ; rayon {r:.0f} km ; ce qui bute : {b}")
        for (n2, r2, b2), g in l: print(f"     {g[0]:24s} {g[1]:6.0f} kg par homme   {g[2]:6.2f} t.km/jour   lieu de {n2:9,.0f}   ({b2})")
        print(f"     metiers a plein temps, si un forgeron veut 550 clients : {int(n / 550)} forgeron(s)" + ("" if n >= 550 else " : personne ne forge toute l'annee, chacun un peu"))
    print("\nLA MEME ROUE, SUR CINQ SOLS (kg par homme ; un dos = 25)")
    for s in BASE['roule']:
        q = dict(PAYS['la foret ouverte'], sol=s); d = {f[0]: f for f in facons(q, BASE)}
        print(f"     {s:6s} rouler a la main {d.get('rouler', (0, 0))[1]:5.0f}    glisser a la main {d.get('glisser', (0, 0))[1]:5.0f}    rouler avec une bete {d['rouler avec une bete'][1]:6.0f}")
    print("\nFRAGILE ? Tous les nombres bouges au hasard de 20 % au plus, 400 fois : neuf fois sur dix entre")
    r = random.Random(3)
    def bouge(x):
        if isinstance(x, dict): return {k: bouge(v) for k, v in x.items()}
        return x * r.uniform(.8, 1.2)
    for nom, p in PAYS.items():
        v = []; w = {}
        for _ in range(400):
            q = dict(p, surplus=p['surplus'] * r.uniform(.8, 1.2), cult=p['cult'] * r.uniform(.8, 1.2)); t = tout(q, bouge(BASE))[0]
            v.append(t[0][0]); w[t[1][0]] = w.get(t[1][0], 0) + 1
        v.sort(); print(f"     {nom:30s} {v[20]:9,.0f} et {v[380]:9,.0f}  (x{v[380] / max(1, v[20]):.1f})   facon gagnante : {', '.join(f'{k} {100 * n // 400} %' for k, n in sorted(w.items(), key=lambda x: -x[1]))}")
