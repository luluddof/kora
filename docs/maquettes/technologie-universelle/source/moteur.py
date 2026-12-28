"""Le petit moteur : une seule règle, du premier feu aux étoiles.

Une invention est le CHEMIN LE MOINS CHER entre ce que l'on a et ce qui manque, avec les blocs que l'on connaît.
Rien ici ne tire au sort pendant que le monde vit : la graine ne sert qu'à dessiner le monde (pays, climat, profondeurs).
"""
import math
import random
from nature import AXES, BESOINS, QUALITE, EFFETS, M, TROUVEES, SOURCES
from pays import TYPES, LOIN, MONDES

INF = float("inf")
CHER = 15.0          # au-delà de ce prix, personne ne peut le faire tenir
L10 = math.log10
# ce que coûte un jour de charge : la pierre et le bois ne voyagent guère, l'étain et la gomme oui
LOURD = dict(bois=2.5, charbon_terre=2.2, charbon_bois=2.0, argile=4, sable=4, pierre=4, calcaire=3.5, brique=3, mortier=3, terre_cuite=1.2, minerai_fer=2, minerai_cuivre=1.4,
             terre_grise=1.6, huile_terre=1.2, herbe=1.5, fonte=1.0, verre=.8, minerai_etain=.35, bronze=.3, cuivre=.35, gomme=.35, pierre_aimant=.15, terres_rares=.2,
             tissu=.25, papier=.25, fil_metal=.3, pierre_signes=.05, aimant_fort=.1, peau=.5, sel=.5)
AXE = set(AXES)
# une rivière et le vent ont un DÉBIT : les bons endroits pour une roue manquent quand le pays se remplit (la source, combien de gens au km² elle sert avant de manquer)
DEBIT = dict(roue_eau=("riviere", 300), moulin_vent=("vent", 700))


def tirage(*cle):
    """Un nombre entre 0 et 1, toujours le même pour la même clé : le relief du monde, jamais un dé pendant la partie."""
    return random.Random("|".join(map(str, cle))).random()


# ------------------------------------------------------------------------------------------------ un peuple
class Peuple:
    def __init__(s, id, nom, lieu, pop, an=0):
        s.id, s.nom, s.lieu, s.pop, s.ne = id, nom, lieu, pop, an
        s.connu = {e: 1.0 for e, d in EFFETS.items() if d["depart"]}     # effet -> maîtrise (0 : à peine, 1 : on ne peut plus mieux)
        s.quand = {e: an for e in s.connu}
        s.prem, s.depuis_age = dict(s.quand), 0                          # la première fois
        s.essai = {}                                                     # effet pas encore trouvé -> avancement
        s.perdu = {}                                                     # effet -> (an, cause) : les ruines
        s.retient, s.permis = {}, {}
        s.sol, s.stock = 1.0, {m: 1.0 for m in TROUVEES}
        s.semis = {}                                                     # ce que les voisins ont apporté (bêtes, grain)
        s.E, s.tension, s.moy_libre, s.moy_sol = .2, 0.0, None, 1.0
        s.tutelle, s.mere = None, None
        s.v, s.sale = None, True
        s.tetes, s.age, s.vieux = {}, None, 0
        s.chutes, s.ages, s.repit, s.casse, s.vendeurs = 0, set(), 0, -1, {}
        s.prudent = 0.0                                                  # ce qu'une famine a appris : on reste sous la limite du pays
        s.vendu = {}                                                     # ce que les voisins ont pris chez nous depuis la dernière fois
        s.fait = {}                                                      # ce que l'on faisait hier, et son prix
        s.libre, s.vitesse, s.trajet, s.aide = .2, 0, 0, {}


class Vue:
    """Ce qu'un peuple sait faire à un moment : le prix de chaque chose, et par quel chemin."""


# ------------------------------------------------------------------------------------------------ le monde
class Monde:
    def __init__(w, graine, genre="nôtre", pays=None, profondeurs=None, sans=None, fin=16000, fixe=None):
        """sans : ce que l'on retire pour vérifier une cause. fixe : {n° de pays: type}. """
        w.graine, w.genre, w.fin = graine, genre, fin
        w.sans = sans or {}
        w.effets = dict(EFFETS)
        if profondeurs is None:
            import profondeurs as P
            profondeurs = P.dessiner(graine)
        w.prof = profondeurs
        w.effets.update(profondeurs["effets"])
        w.evts, w.an, w.peuples, w.histo = [], 0, [], []
        types, habites = MONDES[genre]
        types = list(pays or types)
        for i, t in (fixe or {}).items():
            types[i] = t
        w.lieux = []
        n = len(types)
        for i, t in enumerate(types):
            base = dict(TYPES[t])
            x = {k: v for k, v in base.items() if k in ("nom", "aire", "riche", "fragile")}
            ab = {}
            meme = (fixe or {}).get(i) is not None
            for k, v in base.items():
                if k in x:
                    continue
                f = 1.0 if meme else .7 + .6 * tirage(graine, "ab", i, k)
                ab[k] = min(1.0, v * f)
            ang = 2 * math.pi * (i + .5 * tirage(graine, "ang", i)) / n
            r = 18 + 34 * tirage(graine, "ray", i)
            w.lieux.append(dict(x, type=t, ab=ab, x=r * math.cos(ang), y=r * math.sin(ang), n=i, astre=False, ile=t == "iles",
                                prof={m: M[m]["prof"] + .5 * tirage(graine, "prof", i, m) for m in TROUVEES}))
        noms = {}
        for l in w.lieux:                       # deux pays du même genre ne portent pas le même nom
            noms.setdefault(l["nom"], []).append(l)
        for nom, ls in noms.items():
            if len(ls) > 1:
                for l, q in zip(ls, ("du Levant", "du Couchant", "du Sud", "du Nord", "du Milieu")):
                    l["nom"] = nom + " " + q
        w.ciel = w._ciel()
        for i in range(habites):
            w._naitre(w.lieux[i], 45 + 40 * tirage(graine, "pop", i))
        w.pas = 0

    def _ciel(w):
        """Les autres mondes : à quelle vitesse on y va, en combien de temps la réponse revient (en jours)."""
        g = w.graine
        L = [("lune", 3.9, 4, .0001)]
        reste = ["rouge", "ceinture", "glace"]
        reste.sort(key=lambda k: tirage(g, "ordre", k))
        for i, k in enumerate(reste):
            L.append((k, 4.2 + .45 * i + .2 * tirage(g, "vit", k), 200 * (i + 1), .03 * (i + 1) ** 2))
        for i, k in enumerate(sorted(["soeur", "sombre"], key=lambda k: tirage(g, "et", k))):
            al = 4 + 9 * tirage(g, "al", k) + 5 * i
            L.append((k, 6.6, al, al * 2 * 365))
        out = []
        for k, v, d, rep in L:
            b = dict(LOIN[k])
            x = {q: b.pop(q) for q in ("nom", "aire", "riche", "fragile")}
            ab = {q: min(1.0, u * (.6 + .8 * tirage(g, "ciel", k, q))) for q, u in b.items()}
            out.append(dict(x, type=k, ab=ab, vitesse=v, dist=d, reponse=rep, etoile=k in ("soeur", "sombre"), astre=True, ile=False,
                            x=0, y=0, n=100 + len(out), prof={m: M[m]["prof"] * .6 + .5 * tirage(g, "prof", k, m) for m in TROUVEES}))
        return out

    def _naitre(w, lieu, pop, mere=None):
        p = Peuple(len(w.peuples), lieu["nom"], lieu, pop, round(w.an))
        lieu["occupe"] = p.id
        w.peuples.append(p)
        if mere is not None:
            p.mere = mere.id
            p.connu = {e: m if w.effets[e]["depart"] else m * .8 for e, m in mere.connu.items()}
            p.quand = {e: w.an for e in p.connu}
            p.perdu, p.prem = dict(mere.perdu), dict(mere.prem)
            p.E, p.libre = min(mere.E, L10(max(31, pop) / 30)), mere.libre
            p.semis = {k: v for k, v in mere.semis.items()}
        return p

    # -------------------------------------------------------------------------------------------- les voisins
    def lien(w, a, b):
        """0 : on ne s'est jamais vu ; 1 : le même marché. La distance se mesure en jours de charge."""
        if a is b:
            return 1.0
        if w.sans.get("paire") and {a.id, b.id} == set(w.sans["paire"]):
            return 0.0
        la, lb = a.lieu, b.lieu
        if la["astre"] or lb["astre"]:
            loin = lb if lb["astre"] else la
            v = max(a.v.haut.get("vitesse", 0) if a.v else 0, b.v.haut.get("vitesse", 0) if b.v else 0)
            if v < loin["vitesse"] and not (loin.get("etoile") and (a.v and a.v.haut.get("long_voyage"))):
                return 0.0
            return .03 if loin.get("etoile") else .18
        d = math.hypot(la["x"] - lb["x"], la["y"] - lb["y"])
        c = max(a.v.tete_niv.get("S:charge", 0) if a.v else 0, b.v.tete_niv.get("S:charge", 0) if b.v else 0)
        if la["ile"] or lb["ile"]:
            f = max(a.v.haut.get("flotte", -1) if a.v else -1, b.v.haut.get("flotte", -1) if b.v else -1)
            if f < 0:
                return .0
            c *= min(1, .4 + .3 * f)
        k = 1 / (1 + d / (2.2 * 10 ** (.55 * c)))
        return 0.0 if w.sans.get("liens") and (a.id in w.sans["liens"] or b.id in w.sans["liens"]) else k

    # -------------------------------------------------------------------------------------------- le climat, écrit dans la graine
    def climat(w, l):
        t, g, n = w.an, w.graine, l["n"]
        if l["astre"]:
            return 1.0
        f = 0
        for i, (per, amp) in enumerate(((1700, .10), (610, .09), (190, .07), (67, .05))):
            per *= .8 + .4 * tirage(g, "per", n, i)
            f += amp * math.sin(2 * math.pi * (t / per + tirage(g, "ph", n, i)))
        return 1 + f * l["fragile"]

    # -------------------------------------------------------------------------------------------- LA RECHERCHE DU CHEMIN LE MOINS CHER
    def abonde(w, p, m):
        a = max(p.lieu["ab"].get(m, 0), p.semis.get(m, 0))
        if m in w.sans.get("matiere", ()) and p.id in w.sans.get("qui", (p.id,)):
            return 0
        return a

    def voir(w, p, imports=None):
        v = Vue()
        N, prix, besoin, prov = [], [], [], {}

        def noeud(cle, px, req, outs):
            i = len(N)
            N.append(cle), prix.append(px), besoin.append(req)
            for port, l in outs:
                prov.setdefault(port, []).append((l, i))
            return i
        for s in SOURCES:
            a = w.abonde(p, s)
            if a > .05:
                noeud(("s", s), .05 / a ** 1.5, (), ((s, 0),))
        eau = max(w.abonde(p, "mer"), .6 * w.abonde(p, "riviere"))
        if eau > .2:
            noeud(("s", "eau_ouverte"), .04 / eau, (), (("eau_ouverte", 0),))
        for m in TROUVEES:
            a = w.abonde(p, m)
            if a <= .02:
                continue
            st = p.stock[m]
            fond = p.lieu["prof"][m] if M[m]["prof"] else 0
            if M[m]["prof"]:
                a, fond = a * (.35 + .65 * st), fond + 2.6 * (1 - st)
            else:
                a *= st
            if a <= .015:
                continue
            noeud(("m", m), M[m]["prix"] / a ** .8, (("creuse", fond, .25),) if fond > .1 else (), [(m, 0)] + list(M[m]["q"].items()))
        for m, (c, j) in (imports or {}).items():
            noeud(("i", m, j), c, (), [(m, 0)] + list(M[m]["q"].items()))
        idx = {}
        for e, mu in p.connu.items():
            d = w.effets[e]
            outs = []
            for port, a, b in d["rend"]:
                outs.append((port, a + (b - a) * mu))
                if port in M:
                    outs += list(M[port]["q"].items())
            px = d["prix"] * 10 ** (.5 * (1 - mu))
            if e in DEBIT:
                a = max(.05, w.abonde(p, DEBIT[e][0]))
                px += .05 / a ** 1.5 * (p.pop / (p.lieu["aire"] * a * DEBIT[e][1])) ** 1.2
            idx[e] = noeud(("e", e), px, d["prend"], outs)
        n = len(N)
        # un effet ne se sert pas de lui-même pour exister
        choix = [[(q, [j for l, j in prov.get(port, ()) if l >= niv - 1e-9 and j != i]) for port, niv, q in besoin[i]] for i in range(n)]
        cout = [INF] * n
        rang, rg = [0] * n, 0                       # l'ordre où chaque chose devient possible : personne ne se sert d'une chose venue après elle
        vif = [i for i in range(n)]
        for tour in range(1, 40):
            bouge = False
            for i in vif:
                c = prix[i]
                for q, js in choix[i]:
                    b = INF
                    for j in js:
                        x = cout[j]
                        if x < b:
                            b = x
                    if b >= CHER:
                        c = INF
                        break
                    c += q * b
                if c < cout[i] * .9995:
                    if cout[i] == INF:
                        rang[i] = rg = rg + 1
                    cout[i] = c
                    bouge = True
            if not bouge:
                break
        # ce que l'on faisait hier se refait avec les outils d'hier (jusqu'à la chute : après, il faut repartir de rien)
        arret = [i for i in range(n) if cout[i] == INF and N[i][0] == "e" and N[i][1] in p.fait]
        if arret:
            for i in arret:
                rg += 1
                cout[i], rang[i] = p.fait[N[i][1]] * 1.2, rg
            vieux = set(arret)
            for tour in range(60):
                bouge = False
                for i in range(n):
                    c = prix[i]
                    for q, js in choix[i]:
                        b = min((cout[j] for j in js), default=INF)
                        if b >= CHER:
                            c = INF
                            break
                        c += q * b
                    if c < cout[i] * .999 or (i in vieux and c > cout[i] * 1.001):
                        if cout[i] == INF:
                            rang[i] = rg = rg + 1
                        cout[i] = c if c < CHER else INF
                        bouge = True
                if not bouge:
                    break
        p.fait = {N[i][1]: cout[i] for i in range(n) if N[i][0] == "e" and cout[i] < CHER}
        v.N, v.cout, v.rang, v.idx, v.prov, v.choix, v.besoin = N, cout, rang, idx, prov, choix, besoin
        v.haut = {port: max((l for l, j in L if cout[j] < CHER), default=-9) for port, L in prov.items()}
        v.tete, v.tete_niv, v.util = {}, {}, {}
        v.four = [None] * n
        return v

    def fournisseurs(w, v, i):
        """Pour chaque demande du nœud i : (quantité, le moins cher, port)."""
        f = v.four[i]
        if f is None:
            f, cout = [], v.cout
            for (q, js), (port, _, _) in zip(v.choix[i], v.besoin[i]):
                b, k = CHER, None
                for j in js:
                    if cout[j] < b:
                        b, k = cout[j], j
                f.append((q, k, port))
            v.four[i] = f
        return f

    def fournisseur(w, v, i, r, sens=False):
        """Le moins cher pour la r-ième demande du nœud i ; sens=True : seulement ceux que l'on savait faire avant (pas de cercle)."""
        if not sens:
            return w.fournisseurs(v, i)[r][1]
        js = [j for j in v.choix[i][r][1] if v.cout[j] < CHER and v.rang[j] < v.rang[i]]
        return min(js, key=lambda j: (v.cout[j], j)) if js else None

    def options(w, v, i, e, gain):
        """Les ajouts facultatifs qui valent leur prix. gain(port, niveau) en puissances de dix."""
        c, plus, pris = v.cout[i], 0.0, []
        for port, q in w.effets[e]["options"]:
            best, qui = 0, None
            for l, j in v.prov.get(port, ()):
                if v.cout[j] < CHER:
                    g = gain(port, l) - L10((c + q * v.cout[j]) / c)
                    if g > best:
                        best, qui = g, (l, j, q)
            if qui:
                plus += gain(port, qui[0])
                c += qui[2] * v.cout[qui[1]]
                pris.append((qui[1], qui[2]))
        return c, plus, pris

    def choisir(w, p, v, clim):
        """Pour chaque besoin, la meilleure chaîne d'aujourd'hui."""
        l = p.lieu
        f = l["riche"] * p.sol * clim
        ab = lambda m: w.abonde(p, m)
        # ce que chaque façon de se nourrir demande à la terre
        terre = {"grain": f * min(1, .25 + ab("grain")), "herbage": 2.0 * ab("herbe") * ab("betes") * clim * (.5 + .5 * p.sol), "poisson": 2.2 * ab("poisson"),
                 "arbres": f * ab("cueillette") * 1.1, None: f}
        mort = l["astre"] and l["type"] != "soeur" and v.haut.get("doux", 0) < 1      # pas d'air dehors : rien ne pousse sans un toit et une lampe
        if l["astre"] and v.haut.get("doux", 0) >= 1:            # un monde réchauffé
            f = max(f, .35 * v.haut["doux"])
        p.aire = l["aire"] * (1 + (10 ** (.6 * v.haut["place"] - .5) if v.haut.get("place", 0) > 0 else 0))
        seul = 1 - .28 * min(3, max(0, v.haut.get("bras_seul", 0)))   # les machines qui travaillent sans nous
        dens = p.pop / p.aire
        trop = .3 * max(0, p.Mt / max(1, p.T) - .85)                  # quand les métiers manquent, on prend la chose plus simple
        for b in BESOINS:
            best = None
            for niv, i in v.prov.get(b, ()):
                if v.cout[i] >= CHER:
                    continue
                e = v.N[i][1]
                if mort and b == "S:nourrir" and not w.effets[e].get("hors_sol"):
                    continue
                if w.effets[e]["options"]:
                    c, plus, pris = w.options(v, i, e, (lambda q, x: x * (.35 if q == "flotte" else 1)) if b == "S:nourrir" else (lambda q, x: .33 * x))
                else:
                    c, plus, pris = v.cout[i], 0, ()
                if b == "S:nourrir":
                    y = 10 ** (niv + plus) * (1.0 if w.effets[e].get("hors_sol") else max(.001, terre[w.effets[e].get("sur")]))
                    c *= seul
                    u = -trop * w.effets[e]["metiers"] - L10(c + .5 * dens / y + (3 * (dens / y - 1) if dens > y else 0))
                    r = (u, i, c, y, pris, niv + plus)
                else:
                    u = -trop * w.effets[e]["metiers"] + QUALITE.get(b, 1.0) * (niv + plus) - (.35 if b in AXE else 1.0) * L10(c)
                    r = (u, i, c, niv + plus, pris, niv + plus)
                if best is None or r[0] > best[0] + 1e-9:
                    best = r
            if best:
                v.tete[b] = best
                v.tete_niv[b] = best[5]
                v.util[b] = best[0]
            else:
                v.util[b] = -1.0
        # ce qui sert vraiment, et où se perd la peine
        v.actifs, v.part, v.use, v.role, v.dehors, v.vendeurs, v.achats = set(), {}, {}, {}, {}, {}, {}
        for b, t in v.tete.items():
            part, tot = {b: (1.0, None)}, max(1e-9, t[2])
            for port, _ in w.effets[v.N[t[1]][1]]["options"]:           # ce qui aiderait, même si on ne l'a pas encore
                part[port] = (.45, None)
            pile = [(t[1], 1.0, 0)] + [(j, q, 1) for j, q in t[4]]
            vu = set()
            while pile:
                i, q, prof = pile.pop()
                cle = v.N[i]
                if cle[0] == "m":
                    v.use[cle[1]] = v.use.get(cle[1], 0) + q * BESOINS[b]["poids"]
                if cle[0] == "i":                                # ce que l'on achète use la terre de celui qui vend
                    v.achats[cle[1:]] = v.achats.get(cle[1:], 0) + q * BESOINS[b]["poids"]
                    v.dehors[b] = v.dehors.get(b, 0) + q * v.cout[i] / tot
                    v.vendeurs[cle[2]] = v.vendeurs.get(cle[2], 0) + BESOINS[b]["poids"] * min(1, 2.5 * q * v.cout[i] / tot)
                if cle[0] == "e":
                    v.actifs.add(cle[1])
                    v.role.setdefault(cle[1], set()).add(b)
                neuf = i not in vu
                vu.add(i)
                for r, (qq, j, port) in enumerate(w.fournisseurs(v, i)):
                    if j is None:
                        continue
                    a = q * qq
                    poids = a * v.cout[j] / tot
                    if poids > .004:
                        s0, n0 = part.get(port, (0, 0))
                        n1 = v.besoin[i][r][1]
                        part[port] = (min(1.0, s0 + poids), None if n0 is None else max(n0, n1))
                    if (neuf and prof < 12) or (poids > .02 and prof < 6):
                        pile.append((j, a, prof + 1))
            v.part[b] = part
        return v

    # -------------------------------------------------------------------------------------------- ce qui manque
    def manques(w, p, v):
        q = {b: max(-1, v.util[b]) for b in BESOINS}
        moy = sum(q[b] for b in q if b not in ("ensemble", "S:nourrir")) / (len(q) - 2)
        L = {}
        seul = L10(max(30, p.pop) / 30)
        for b, d in BESOINS.items():
            if b == "ensemble":
                x = d["veut"] + .8 * max(0, min(seul, 9) - v.haut.get("ensemble", 0))
            elif b == "S:nourrir":
                x = d["veut"] + 1.2 * max(0, p.charge - .5) + .4 * max(0, .5 - p.libre)
            else:
                x = d["veut"] + d["ens"] * p.E + d["autres"] * max(0, moy) - q[b]
            L[b] = min(2.0, max(0.0, x)) if not (b in w.sans.get("besoin", ()) and p.id in w.sans.get("qui", (p.id,))) else 0
        return L

    def tirer(w, p, v):
        """Le manque tire ce qui rendrait la chose la plus chère de la chaîne."""
        L = w.manques(p, v)
        v.manque = L
        t = {}                                                   # port -> [(combien, pour quel besoin, à quel niveau, pour quelle chose)]
        for b, l in L.items():
            if l <= 0:
                continue
            for port, (s, niv) in v.part.get(b, {b: (1.0, None)}).items():
                t.setdefault(port, []).append((l * s * BESOINS[b]["poids"], b, niv, None))
        if p.E > 4.5:                                            # quand le pays est plein, on cherche de la place ailleurs
            x = .15 + 1.2 * max(0, p.charge - .5)
            for port in ("place", "orbite", "long_voyage", "doux"):
                t.setdefault(port, []).append((x, "S:place", None, None))
        v.tire = t
        return v

    def attrait(w, p, v, e):
        """Combien cet effet est attendu : (force, port, (force, besoin, niveau, pour quoi)). Ce qui dépasse de trop loin ce qu'on demande n'est pas attendu."""
        best = (0, None, None)
        for port, a, b in w.effets[e]["rend"]:
            L = [(port, a, b, 1)]
            if port in M:
                L += [(q, l, l, 1 if l > v.haut.get(q, 0) else .35) for q, l in M[port]["q"].items()]
            for q, bas, haut, f in L:
                cs = [c for c in v.tire.get(q, ()) if c[2] is None or bas <= c[2] + 1.0]
                x = sum(c[0] for c in cs)
                for c in p.aide.get(q, ()):                      # ce qui brille au bord, et le chaînon qui y manque
                    if bas - 1.0 <= c[2] <= haut + 1e-9 and c[3] != e:
                        x += c[0]
                        cs.append(c)
                        break
                if x * f > best[0]:
                    best = (x * f, port, max(cs, key=lambda c: c[0]))
        return best

    # -------------------------------------------------------------------------------------------- ce qui retient
    def manque_pour(w, v, e):
        out = []
        for r, (port, niv, q) in enumerate(w.effets[e]["prend"]):
            h = v.haut.get(port, -9)
            if h < niv - 1e-9:
                out.append((port, niv, h))
        return out

    # -------------------------------------------------------------------------------------------- un pas de temps
    def imports(w, p):
        """Ce qu'un voisin vend moins cher que chez nous."""
        out = {}
        for o in w.peuples:
            if o is p or o.v is None or o.pop < 1:
                continue
            k = w.lien(p, o) * (.45 if w.an < o.casse else 1)
            p.liens[o.id] = k
            if k < .15:
                continue
            for m, c in o.v.vend.items():
                x = c * 1.1 + .05 + LOURD.get(m, .5) * (1 / k - 1)
                if x < CHER and x < out.get(m, (INF,))[0]:
                    out[m] = (x, o.id)
        return out

    def noter(w, p, genre, **k):
        d = dict(n=len(w.evts), an=round(w.an), p=p.id, genre=genre, **k)
        w.evts.append(d)
        return d

    def avancer(w):
        dt = w.dt = w._duree()
        w.an += dt
        w.pas += 1
        for p in list(w.peuples):
            if p.pop >= 1:
                w._vivre(p, dt)
        if w.pas % 4 == 0:
            w._essaimer()
        if w.pas % 2 == 0:
            w._photo()

    def _duree(w):
        s = sum(p.vitesse for p in w.peuples if p.pop >= 1 and p.vitesse) if w.pas else 0
        return max(4.0, min(40.0, 3.0 / s)) if s > 0 else 30.0

    def _photo(w):
        for p in w.peuples:
            if p.pop < 1 or p.v is None:
                continue
            w.histo.append((round(w.an), p.id, round(p.pop), round(p.E, 2), [round(max(0, p.v.haut.get(a, 0)), 2) for a in AXES], w.nombres(p), p.age))

    # les dix nombres : ce que les techniques changent dans la vie (la « signature »)
    NOMBRES = ["monde par champ", "bras libres", "force par personne", "gens qui s'entendent", "chemin en un mois", "vitesse des nouvelles",
               "savoir gardé", "dépendance", "usure du pays", "bruit de guerre"]

    def nombres(w, p):
        v = p.v
        y = v.tete["S:nourrir"][3] if "S:nourrir" in v.tete else .1
        return [round(x, 3) for x in (L10(max(.01, y)), p.libre, max(0, v.haut.get("force", 0)), p.E, max(0, v.tete_niv.get("vitesse", 0)),
                                      max(0, v.tete_niv.get("S:dire", 0)), max(0, v.haut.get("signes", 0)), p.dep, p.usure, p.guerre)]

    def _vivre(w, p, dt):
        an, l = w.an, p.lieu
        clim = w.climat(l)
        p.clim = clim
        if p.v is None:
            p.liens, p.charge, p.guerre, p.dep, p.usure, p.vitesse, p.T, p.Mt = {}, .3, 0, 0, 0, 0, 5, 0
        mere = w.peuples[p.tutelle] if p.tutelle is not None else None
        if mere is not None:                       # un monde tenu de loin apprend ce que sait la mère
            for e, m in mere.connu.items():
                if p.connu.get(e, -1) < m * .9:
                    p.connu[e] = m * .9
                    p.quand.setdefault(e, an)
                    p.prem.setdefault(e, an)
        p.vieux += 1
        if p.pop < 30:                             # plus personne : le pays est vide
            w.noter(p, "eteint", raison=max(p.peines, key=p.peines.get) if getattr(p, "peines", None) else None)
            p.pop, p.tutelle = 0, None
            l.pop("occupe", None)
            l["ruines"] = p.id
            return
        if p.sale or p.v is None or p.vieux >= 4:
            imp = w.imports(p)
            v = w.voir(p, imp)
            w.choisir(p, v, clim)
            w.tirer(p, v)
            v.chez, v.vend = {}, {}
            for m in M:
                c = min((v.cout[i] for _, i in v.prov.get(m, ()) if v.N[i][0] != "i"), default=INF)
                if c < CHER:
                    v.chez[m] = c
                    v.vend[m] = c
            p.v, p.sale, p.vieux = v, False, 0
            w._apres(p, v, dt)
        v = p.v
        # --- nourriture et nombre
        if "S:nourrir" not in v.tete:
            p.pop *= math.exp(-.03 * dt)
            p.charge = 2
        else:
            _, i, c, y, _, _ = v.tete["S:nourrir"]
            garde = 1 + .06 * max(0, v.util.get("S:garder", 0))
            K = y * p.aire * garde
            p.K = K
            x = p.pop / K
            riche = max(0, p.libre - .75) * 4
            p.prudent *= math.exp(-dt / 900)                              # la mémoire des famines s'efface en un millier d'années
            plafond = .90 - .30 * min(1, riche)
            plafond = min(plafond, .90 - p.prudent)
            g = .0055 * (1 - .4 * min(1, riche)) * (1 + .5 * max(0, v.util.get("S:abri", 0)) / 2)
            if x < plafond:
                r = (p.pop / (plafond * K))
                p.pop = plafond * K / (1 + (1 / r - 1) * math.exp(-g * dt))
            else:
                p.pop = max(K * plafond, p.pop * math.exp(-(.012 + .06 * min(1, max(0, x - 1))) * dt))
            p.charge = p.pop / K
            manger = min(.97, c * (1 + .5 * max(0, p.charge - .6)))
            p.libre = max(.03, 1 - manger - .10 * p.guerre)
        # --- qui s'entend avec qui
        seul = L10(max(30, p.pop) / 30)
        cap = max(.2, v.haut.get("ensemble", .2))
        voisins = sum(k * w.peuples[j].pop for j, k in p.liens.items() if k > .15)
        if cap > 5.8:                               # au-delà d'un pays : les peuples s'accordent entre eux
            seul = L10((p.pop + voisins) / 30)
        but = min(seul, cap)
        p.E += (but - p.E) * (1 - math.exp(-dt / 70))
        groupe = 30 * 10 ** p.E
        ech = 1 + .35 * min(2, sum(k for k in p.liens.values()))
        p.T = metiers_possibles(p.libre * groupe * ech)
        if mere is not None:
            p.T = max(p.T, mere.T * .8)
        p.Mt = sum(metier(w.effets[e], p.connu.get(e, 0)) for e in sorted(v.actifs))
        # --- la guerre : un seul nombre
        gu = pk = 0
        for j, k in p.liens.items():
            o = w.peuples[j]
            if k > .15 and o.pop >= 1 and o.v is not None:
                gu += k * (.5 * max(0, p.charge - .7) + .5 * max(0, o.charge - .7) + .05 * min(3, abs(p.E - o.E)) + .15 * p.dep)
                pk += k
        gu = 3.0 * gu / (.5 + pk) * (.5 if cap > 5.8 else 1)
        p.guerre += (min(1, gu) - p.guerre) * (1 - math.exp(-dt / 40))
        # --- la terre, la forêt, les mines
        w._user(p, v, dt)
        # --- ce que l'on cherche
        w._chercher(p, v, dt)
        # --- ce qui se tend
        w._tenir(p, v, dt)

    def _user(w, p, v, dt):
        l = p.lieu
        us = .25 + sum(w.effets[e]["use"].get("sol", 0) for e in sorted(v.actifs))
        ds = -.0011 * max(0, us) * p.charge ** 2 * l["fragile"] + .0016 * (1 - p.sol) * (1.4 - min(1.2, p.charge))
        p.sol = min(1, max(.45, p.sol + ds * dt))
        us_tot = 0
        niv = 10 ** (.28 * max(0, sum(v.util.values()) / len(v.util)))
        for (m, o), q in v.achats.items():
            d = w.peuples[o].vendu
            d[m] = d.get(m, 0) + q * niv * p.pop * dt
        vendu, p.vendu = p.vendu, {}
        tout = {m: v.use.get(m, 0) * niv * p.pop + vendu.get(m, 0) / dt for m in list(v.use) + [m for m in vendu if m not in v.use]}
        for m, q in tout.items():
            if m in ("argile", "sable", "pierre", "calcaire", "sel", "silex") or m not in p.stock or m not in p.lieu["ab"]:
                continue                                     # il y en aura toujours
            a = w.abonde(p, m)
            if not a:
                continue
            q /= l["aire"] * a
            if m in ("bois", "herbe", "peau", "gomme"):
                s = p.stock[m]
                pousse = {"bois": .010, "herbe": .08, "peau": .05, "gomme": .02}[m]
                s2 = s + dt * (pousse * (1 - s) - .00015 * q)
                s2 = max(s2, .25 if m == "herbe" and "champ" in p.connu else .10 if "champ" in p.connu else .02)     # on en plante
                if m == "bois":
                    us_tot += (1 - s) * .5
            else:
                if m in ("charbon_terre", "huile_terre"):
                    s2 = p.stock[m] - dt * q * 5e-6                   # brûlé, c'est fini
                else:
                    s2 = p.stock[m] - dt * (q * 5e-7 - .0004 * (1 - p.stock[m]))    # le métal se refond : on en perd un peu à chaque fois
            s2 = min(1, max(.02, s2))
            if int(s2 * 12) != int(p.stock[m] * 12):
                p.sale = True
            p.stock[m] = s2
        for m in ("bois", "herbe", "peau", "gomme"):
            if m not in tout:
                p.stock[m] = min(1, p.stock[m] + .008 * dt * (1 - p.stock[m]))
        fos = [p.stock[m] for m in ("charbon_terre", "huile_terre", "minerai_fer", "minerai_cuivre") if p.lieu["ab"].get(m)]
        p.usure = min(1, (1 - p.sol) * .9 + (1 - p.stock["bois"]) * .4 + .4 * (1 - sum(fos) / len(fos) if fos else 0))

    def _chercher(w, p, v, dt):
        """Les gens essaient ce qui est à leur portée ; ils essaient plus là où cela manque."""
        groupe = 30 * 10 ** p.E
        cerv = (max(1, p.libre * groupe)) ** .17 * 10 ** (.08 * max(0, v.haut.get("signes", 0))) * (1 + .5 * max(0, v.haut.get("methode", 0)))
        serre = max(.04, 1 - (p.Mt / max(1, p.T)) ** 3)
        p.cerveaux = cerv
        tot = 0
        v.lueurs = []
        aide = {}
        cand = []
        for e, d in w.effets.items():
            if e in p.connu:
                continue
            if e in w.sans.get("effet", ()) and p.id in w.sans.get("qui", (p.id,)):
                continue
            man = w.manque_pour(v, e)
            att, port, pq = w.attrait(p, v, e)
            if man:
                p.retient[e] = man
                p.permis.pop(e, None)
                loin = sum(n - max(h, 0) if h > -9 else 1.2 for _, n, h in man)
                if len(man) <= 2 and loin <= 1.6:
                    v.lueurs.append((loin, e))
                    for a, n, h in man:
                        aide.setdefault(a, []).append((min(1.2, .8 * att / (1 + loin) / len(man)), pq[1] if pq else None, n, e))
                continue
            if e not in p.permis:
                p.permis[e] = w._qui_permet(p, v, e, p.retient.get(e))
            cand.append((e, d, att, port, pq))
        p.aide = {a: sorted(L, key=lambda c: (-c[0], c[3])) for a, L in aide.items()}
        for e, d, att, port, pq in cand:
            if mere_tient(p):
                break
            vus = 0
            for j, k in p.liens.items():
                if k > .12 and e in w.peuples[j].connu:
                    vus += k ** 1.7 * w.peuples[j].connu[e]
            vus = min(1.5, vus)
            ruine = 1.2 if e in p.perdu else 0
            cur = .05 + .025 * max(0, v.haut.get("signes", 0))
            r = .00050 * cerv * serre * (cur + min(1.6, att) * (1 + 3 * vus)) * w.sous_les_yeux(p, v, d) * (1 + ruine * (1 + max(0, v.haut.get("signes", 0)) * .3)) / (d["dif"] * (1 + .10 * d["metiers"]))
            tot += r
            x = p.essai.get(e, 0) + r * dt
            if x < 1:
                p.essai[e] = x
                continue
            p.essai.pop(e, None)
            p.connu[e] = .0
            p.quand[e] = w.an
            p.prem.setdefault(e, w.an)
            p.sale = True
            besoin = pq[1] if pq and att > cur else None
            w.noter(p, "reprise" if e in p.perdu else "trouve", e=e, besoin=besoin, port=port, manque=round(v.manque.get(besoin, 0), 2) if besoin else 0,
                    permis=p.permis.get(e), voisin=max(((k * w.peuples[j].connu.get(e, 0), j) for j, k in p.liens.items()), default=(0, None))[1] if vus > .25 else None,
                    ruine=p.perdu.get(e, (None,))[0], vus=round(vus, 2), pull=round(att, 2), pour=pq[3] if besoin else None)
            p.perdu.pop(e, None)
        p.vitesse = tot
        # --- la lignée : vite, puis de moins en moins
        for e, mu in p.connu.items():
            if mu >= .995:
                continue
            d = w.effets[e]
            sert = 1.0 if e in v.actifs else .12
            t = max((sum(c[0] for c in v.tire.get(port, ()) if c[2] is None or c[2] > lo + (hi - lo) * mu - .3) for port, lo, hi in d["rend"]), default=0)
            m2 = mu + (1 - mu) * (1 - math.exp(-.00045 * cerv * (sert + min(1.5, t)) * dt))
            if int(m2 * 10) != int(mu * 10):
                p.sale = True
                if m2 >= .8 > mu and e in v.actifs and len(v.role.get(e, ())) >= 2:
                    w.noter(p, "bloc", e=e, sert=len(v.role[e]))
            p.connu[e] = m2

    def sous_les_yeux(w, p, v, d):
        """On trouve d'abord ce que l'on a sous les yeux : la pierre verte qui coule dans le foyer, le sable qui brille, la voile qui claque."""
        x = 1.0
        for port, _, _ in d["prend"]:
            if port in SOURCES or port in p.stock:
                x *= max(.06, w.abonde(p, port)) ** .8
        return .15 + 1.25 * x

    def _qui_permet(w, p, v, e, avant):
        """La dernière chose qui manquait, et ce qui l'a apportée."""
        if not avant:
            return None
        port, niv, h = max(avant, key=lambda x: x[1] - x[2])
        js = [(v.cout[j], j) for l, j in v.prov.get(port, ()) if l >= niv - 1e-9 and v.cout[j] < CHER]
        if not js:
            return None
        neufs = [(-p.quand.get(v.N[j][1], 0) if v.N[j][0] == "e" else 0, c, j) for c, j in js]
        j = min(neufs)[2]
        return dict(port=port, niv=niv, par=v.N[j][:3], an=round(w.an))

    # -------------------------------------------------------------------------------------------- la chute
    def _tenir(w, p, v, dt):
        lib = p.libre
        if p.moy_libre is None:
            p.moy_libre = lib
        perte = max(0, p.moy_libre - lib)
        p.moy_libre += (lib - p.moy_libre) * (1 - math.exp(-dt / 150))
        p.moy_sol += (p.sol - p.moy_sol) * (1 - math.exp(-dt / 400))       # on s'habitue à une terre plus pauvre, pas à une terre qui s'en va
        trop = p.Mt / max(1, p.T)
        h = {"faim": min(.9, 2.6 * max(0, p.charge - .93) + 1.5 * max(0, .24 - lib) * (1 - 2.4 * p.prudent)), "pauvre": 2.0 * perte, "terre": 2.4 * max(0, p.moy_sol - p.sol - .03), "guerre": .35 * max(0, p.guerre - .25),
             "metiers": .9 * max(0, trop - .90), "sec": 1.4 * max(0, .93 - p.clim),
             "voisin": 1.6 * sum(x for j, x in p.vendeurs.items() if w.an < w.peuples[j].casse)}
        if p.E < 1.4:
            h["faim"] *= .4
        som = sum(h.values()) * min(1, .25 + .3 * p.E)
        cede = .09 + .05 * min(2, max(0, v.util.get("S:garder", 0))) + .02 * min(4, max(0, v.haut.get("signes", 0)))
        p.h, p.som, p.cede = h, som, cede
        for k, x in h.items():
            p.peines = getattr(p, "peines", {})
            p.peines[k] = p.peines.get(k, 0) * math.exp(-dt / 80) + x * dt / 80
        p.tension = min(1.5, max(0, p.tension + (som - cede) * dt / 45))
        if w.an < p.repit:
            p.tension = min(p.tension, .8)
        if p.tension >= 1 and p.E > 2 and p.tutelle is None:
            w._tomber(p, v)
        elif trop > 1.2 and w.an > 400 and w.an > p.repit:
            p.repit = w.an + 60
            w._oublier(p, v)

    def _tomber(w, p, v):
        cause = max(p.peines, key=p.peines.get)
        E0, pop0 = p.E, p.pop
        p.chutes += 1
        p.pop *= .55 if p.E < 5 else .7
        cible = max(1.0, p.E - (1.6 if p.E < 5 else 1.0))
        if cause in ("faim", "sec", "pauvre"):
            p.prudent = min(.35, p.prudent + .10)                         # une famine apprend : on garde des vivres, on a moins d'enfants
        perdus = []
        for e in list(p.connu):
            d = w.effets[e]
            niv = max((a + (b - a) * p.connu[e] for port, a, b in d["rend"] if port == "ensemble"), default=0)
            if niv > cible + .8 and not d["depart"]:
                perdus.append(e)
        p.E = cible
        for m in ("minerai_cuivre", "minerai_etain", "minerai_fer", "terre_grise", "terres_rares"):
            p.stock[m] += .3 * (1 - p.stock[m])            # le métal des ruines se ramasse
        p.repit, p.casse = w.an + 220, w.an + 120
        for o in w.peuples:
            if p.id in o.vendeurs:
                o.sale = True
        p.fait = {}
        d = w.noter(p, "chute", cause=cause, de=round(E0, 2), vers=round(cible, 2), pop0=round(pop0), pop1=round(p.pop), perdus=[], tenait=w._ce_qui_tenait(p, v, cause))
        for e in perdus:
            w._perdre(p, e, "chute", d)
        groupe = 30 * 10 ** p.E
        T = metiers_possibles(.8 * p.libre * groupe) * 1.15
        w._alleger(p, v, T, d)
        p.tension, p.peines = 0, {}
        p.sale = True
        for o in w.peuples:                        # les mondes tenus de loin n'ont plus de réponse
            if o.tutelle == p.id:
                w._separer(o, p, "chute")

    def _ce_qui_tenait(w, p, v, cause):
        if cause == "metiers":
            return max(v.actifs, key=lambda e: (w.effets[e]["metiers"], p.quand.get(e, 0), e), default=None)      # à égalité, le métier le plus neuf
        if cause == "pauvre":
            return min(((p.stock[m], m) for m in v.use if m in p.stock and w.abonde(p, m)), default=(1, None))[1]
        if cause == "voisin":
            return max((j for j in p.vendeurs if w.an < w.peuples[j].casse), key=lambda j: p.vendeurs[j], default=None)
        if cause == "terre":
            return max((e for e in v.actifs if w.effets[e]["use"].get("sol", 0) > 0), key=lambda e: (w.effets[e]["use"]["sol"], p.quand.get(e, 0), e), default=None)
        return None

    def _perdre(w, p, e, cause, d):
        if e not in p.connu:
            return
        mu = p.connu.pop(e)
        livres = p.v.haut.get("signes", 0)
        p.essai[e] = .15 + .10 * min(6, max(0, livres))
        p.perdu[e] = (round(w.an), cause)
        p.retient.pop(e, None)
        d["perdus"].append(e)

    def _alleger(w, p, v, T, d):
        """Trop de métiers pour si peu de monde : les blocs du dessus tombent les premiers."""
        actifs = {e for e in v.actifs if e in p.connu}
        Mt = sum(metier(w.effets[e], p.connu[e]) for e in actifs)
        vital = ("S:nourrir", "S:chaud", "S:abri")
        poids = {e: sum(BESOINS[b]["poids"] * (4 if b in vital else 1) for b in v.role[e]) for e in actifs}
        ordre = sorted((e for e in actifs if w.effets[e]["metiers"]), key=lambda e: (poids[e] / w.effets[e]["metiers"], -v.rang[v.idx[e]], e))
        for e in ordre:
            if Mt <= T:
                break
            x = metier(w.effets[e], p.connu[e])
            if x < .45:                            # ce que chaque maison sait faire ne se perd pas
                continue
            Mt -= x
            w._perdre(p, e, "métiers", d)

    def _oublier(w, p, v):
        d = dict(perdus=[])
        w._alleger(p, v, p.T * 1.02, d)
        if d["perdus"]:
            w.noter(p, "oubli", perdus=d["perdus"], T=round(p.T, 1), Mt=round(p.Mt, 1))
            p.sale = True

    # -------------------------------------------------------------------------------------------- partir, se séparer
    def _essaimer(w):
        for p in list(w.peuples):
            if p.pop < 1 or p.v is None:
                continue
            if p.charge > .75 and p.pop > 150 and not p.lieu["astre"]:
                vides = [(math.hypot(l["x"] - p.lieu["x"], l["y"] - p.lieu["y"]), l["n"], l) for l in w.lieux if "occupe" not in l and (not l["ile"] or p.v.haut.get("flotte", -1) >= 0)]
                if vides:
                    d, _, l = min(vides)
                    if d < 14 * 10 ** (.5 * p.v.tete_niv.get("S:charge", 0) + .25):
                        part = min(p.pop * .15, 4000)
                        p.pop -= part
                        q = w._naitre(l, part, p)
                        w.noter(q, "separe", mere=p.id, raison="place", jours=round(d))
                        continue
            if p.v.haut.get("orbite", -1) >= 1 and p.E > 5 and p.tutelle is None:
                for l in w.ciel:
                    if "occupe" in l:
                        continue
                    v = p.v.haut.get("vitesse", 0)
                    if l["etoile"]:
                        ok = v >= 7.3 or (v >= l["vitesse"] and p.v.haut.get("long_voyage", -1) >= 1)
                    else:
                        ok = v >= l["vitesse"]
                    if not ok or not w._vivable(p, l):
                        continue
                    n = 2000 if not l["etoile"] else 5000
                    p.pop -= n
                    q = w._naitre(l, n, p)
                    q.tutelle = p.id
                    q.connu = dict(p.connu)
                    trajet = l["dist"] / 10 ** (v - 8.33) if l["etoile"] else l["dist"] / 365
                    q.trajet = trajet
                    w.noter(q, "monde", mere=p.id, ans=round(trajet, 1), avec=w._porteur(p))
                    break
        for q in w.peuples:
            if q.tutelle is None or q.pop < 1:
                continue
            m = w.peuples[q.tutelle]
            cap = m.v.haut.get("ensemble", 0)
            jours = q.lieu["reponse"] + .05 * q.trajet * 365
            obeit = cap - .85 * L10(1 + jours)
            if L10(max(30, q.pop) / 30) > obeit:
                w._separer(q, m, "loin")

    def _porteur(w, p):
        return max(((l, p.v.N[i][1]) for l, i in p.v.prov["vitesse"] if p.v.cout[i] < CHER), default=(0, None))[1]

    def _vivable(w, p, l):
        """Peut-on y manger, s'y abriter, s'y chauffer ? La même recherche, avec ce que ce monde donne."""
        q = Peuple(-1, "", l, 2000, w.an)
        q.connu, q.liens = dict(p.connu), {}
        imp = {m: ((c + .3) * 3, p.id) for m, c in p.v.vend.items() if (c + .3) * 3 < CHER} if not l["etoile"] else {}
        v = w.voir(q, imp)
        toit = l["type"] == "soeur"
        return any(v.cout[i] < 8 and (toit or w.effets[v.N[i][1]].get("hors_sol")) for _, i in v.prov.get("S:nourrir", ())) and all(any(v.cout[i] < 8 for _, i in v.prov.get(b, ())) for b in ("S:abri", "S:chaud"))

    def _separer(w, q, m, raison):
        q.tutelle = None
        q.libre = m.libre * .8
        q.E = min(m.E, L10(max(31, q.pop) / 30))
        q.sale = True
        w.noter(q, "separe", mere=m.id, raison=raison, reponse=round(q.lieu["reponse"] / 365, 1), trajet=round(q.trajet, 1))

    # -------------------------------------------------------------------------------------------- ce que l'on raconte
    def _apres(w, p, v, dt):
        """Compare aux chaînes d'avant : ce qui a changé de forme est une invention."""
        dep = tot = 0
        for b, t in v.tete.items():
            pd = BESOINS[b]["poids"]
            dep += pd * min(1, 2.5 * v.dehors.get(b, 0))
            tot += pd
        p.dep = dep / max(1e-9, tot)
        ven = {j: x / max(1e-9, tot) for j, x in v.vendeurs.items()}
        p.vendeurs = {j: max(ven.get(j, 0), p.vendeurs.get(j, 0) * .8 if w.an < w.peuples[j].casse else 0) for j in {*ven, *p.vendeurs}}
        for b, t in v.tete.items():
            e = v.N[t[1]][1]
            cle = (e,) + w.source(v, t[1], t[4])
            av = p.tetes.get(b)
            if av is None:
                p.tetes[b] = (cle, t[0])
            elif av[0] != cle and p.vieux >= 0:
                if t[0] > av[1] + .04 or av[0][0] != e:
                    w.noter(p, "usage", besoin=b, e=e, source=cle[1:], avant=av[0][0], gain=round(t[0] - av[1], 2), n=0) if False else None
                    d = dict(n=len(w.evts), an=round(w.an), p=p.id, genre="usage", besoin=b, e=e, source=cle[1:], avant=av[0][0], source_avant=av[0][1:], gain=round(t[0] - av[1], 2))
                    w.evts.append(d)
                p.tetes[b] = (cle, t[0])
            else:
                p.tetes[b] = (cle, max(t[0], av[1]) if av[0] == cle else t[0])
        # l'âge : l'effet (ou la source) qui porte le plus de vie
        poids = {}
        for b, t in v.tete.items():
            if b in AXE:
                continue
            g = BESOINS[b]["poids"] * max(.2, min(3, t[0] + .5))
            for e in {v.N[t[1]][1]} | {v.N[j][1] for j in w._touche(v, t) if v.N[j][0] == "e"}:
                if not w.effets[e]["depart"]:
                    poids[e] = poids.get(e, 0) + g
        if poids:
            total = sum(BESOINS[b]["poids"] for b in v.tete if b not in AXE)
            v.poids = poids
            # le plus JEUNE de ceux qui portent un tiers de la vie donne son nom à l'âge
            gros = [e for e in poids if poids[e] > .34 * total * 1.6 and w.effets[e].get("age")]
            if gros:
                e = max(gros, key=lambda e: (p.prem.get(e, 0), poids[e], e))
                if p.age != e and (p.age is None or p.age not in p.connu or (p.prem.get(e, 0) > p.prem.get(p.age, 0) and w.an > p.depuis_age + 60)):
                    w.noter(p, "age", e=e, avant=p.age, sert=sorted(b for b, t in v.tete.items() if b not in AXE and (v.N[t[1]][1] == e or e in v.role and b in v.role[e])))
                    p.age, p.depuis_age = e, w.an
                    p.ages.add(e)
        # ce que les voisins apportent sans le savoir
        for s in ("betes", "grain", "gomme"):
            if w.abonde(p, s) < .3:
                for j, k in p.liens.items():
                    o = w.peuples[j]
                    if k > .3 and w.abonde(o, s) >= .4 and ({"betes": "troupeau", "grain": "champ", "gomme": "navire"}[s] in o.connu):
                        p.semis[s] = .4
                        p.sale = True
                        w.noter(p, "arrive", quoi=s, de=j)
                        break

    def _touche(w, v, t):
        """Tous les nœuds d'une chaîne."""
        vu, pile = set(), [t[1]] + [j for j, _ in t[4]]
        while pile:
            i = pile.pop()
            if i in vu:
                continue
            vu.add(i)
            for _, j, _ in w.fournisseurs(v, i):
                if j is not None and j not in vu:
                    pile.append(j)
        return vu

    POUSSE = ("force", "force_legere", "courant", "brule", "reseau")
    CORPS = ("terre_ouverte", "coupe", "tient", "leger", "clair", "commute")

    def source(w, v, i, opts=()):
        """(ce qui le pousse, ce qui le fait) : le fournisseur de force et la matière qui compte."""
        pousse = corps = None
        for r, (port, niv, q) in enumerate(v.besoin[i]):
            if port in w.POUSSE and pousse is None and q > 0:
                j = w.fournisseur(v, i, r)
                if j is not None:
                    pousse = v.N[j][1]
                    if pousse in ("vapeur", "turbine_vapeur"):               # d'où vient sa chaleur ? un feu d'étoile n'est pas du charbon
                        k = next((w.fournisseur(v, j, x) for x, d in enumerate(v.besoin[j]) if d[0] == "brule"), None)
                        if k is not None and v.N[k][0] == "e":
                            pousse = v.N[k][1]
            if port in w.CORPS and corps is None and q > 0:
                j = w.fournisseur(v, i, r)
                if j is not None:
                    corps = v.N[j][1]
        for j, q in opts:
            if any(l_ and p_ == "coupe" for p_ in ("coupe",) for l_, jj in v.prov.get("coupe", ()) if jj == j):
                corps = v.N[j][1]
        return (pousse, corps)

    def origine(w, v, i):
        """D'où vient la force, au tout début de la chaîne : une bête, une rivière, du charbon, le soleil, une étoile."""
        vus = {i}
        while True:
            r = next((r for r, (port, _, q) in enumerate(v.besoin[i]) if port in w.POUSSE and q > .03), None)
            j = w.fournisseur(v, i, r) if r is not None else None
            if j is None or j in vus:
                return v.N[i]
            vus.add(j)
            i = j

    def vivre(w, fin=None):
        fin = fin or w.fin
        while w.an < fin:
            w.avancer()
        return w


def metiers_possibles(gens_libres):
    """Combien de métiers un groupe peut faire vivre : dix fois plus de gens, un peu moins de deux fois plus de métiers."""
    return 3.0 * max(1, gens_libres) ** .18


def metier(d, mu):
    """Le métier qu'il faut nourrir à part. Un savoir simple et bien tenu devient un geste de la maison : il ne coûte presque plus rien."""
    return d["metiers"] * (1 - (.85 if d["metiers"] <= 1 else .55) * mu)


def mere_tient(p):
    return p.tutelle is not None
