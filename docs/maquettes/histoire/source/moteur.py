"""moteur.py : un moteur d'histoire (essai a cote du jeu ; rien ici n'est dans Kora).

Un PEUPLE vit d'une terre. Il produit par FILIERES ; chaque operation d'une filiere a plusieurs FACONS de faire, qui se
partagent les gens. Les facons fournissent des FONCTIONS (un feu a 1100 degres) dont les autres ont besoin. Le reste en
decoule : le goulot appelle l'invention, la facon la plus avantageuse ICI se repand, celui qui tient l'outil gagne du
poids, les problemes nes des solutions font naitre des idees, et les idees poussent ou bloquent des facons de faire.
Chaque evenement garde ses CAUSES : c'est ce qui permet de lire l'histoire et de rejouer un « et si »."""
import glob, math, os, random
from lire import lire
ICI = os.path.dirname(os.path.abspath(__file__))
FONC = "chaleur tranchant force rotation fil contenir conserver porter_terre porter_eau memoire compter mesurer coordonner batir extraire chimie echanger dresser".split()
GR = "maisons anciens guerriers pretres palais marchands maitres dependants ouvriers savants".split()
TENS = "nombre inegalite etrangers sol_epuise faim epidemie dette conquete succession bois_rare doute travail_force guerre_longue marche ville goulot eau".split()
MILIEU = "riviere crue mer steppe foret montagne desert pluie vent pierre".split()
BASE = dict(dresser=1, chaleur=1, tranchant=1, force=1, rotation=1, fil=1, contenir=1, conserver=1, porter_terre=1, porter_eau=1, memoire=1,
            compter=1, mesurer=1, coordonner=1, batir=1, extraire=1, chimie=0, echanger=1)
VIVRES = ("cueillette", "champ", "elevage", "peche")
PLANTES = "cereales_seches mil riz mais tubercules legumineuses".split()
BETES = "mouton_chevre porc volaille boeuf buffle cheval chameau lama".split()
COMMERCE = "obsidienne cuivre etain fer plomb_argent or sel salpetre_soufre soie coton charbon bois_haut".split()
EFFETS = "echelle ouverture travail guerre inegalite_admise epargne savoir natalite".split()


class Donnees:
    """Tous les fichiers de donnees/, reunis et prepares."""
    def __init__(self, dossier=None, corrige=None):
        self.brut = {}
        for p in sorted(glob.glob(os.path.join(dossier or os.path.join(ICI, "donnees"), "*.py"))):
            for k, v in lire(p).items():
                if isinstance(v, list): self.brut.setdefault(k, []).extend(v)
                elif isinstance(v, dict): self.brut.setdefault(k, {}).update(v)
        uni = lambda k: {x["id"]: dict(x) for x in self.brut.get(k, []) if isinstance(x, dict)}
        self.fil, self.tech, self.phen = uni("FILIERES"), uni("TECHNIQUES"), uni("PHENOMENES")
        self.arme, self.idee, self.quest = uni("ARMES"), uni("IDEES"), uni("QUESTIONS")
        self.region, self.repere = uni("REGIONS"), uni("REPERES")
        self.duel = {(a, b): v for a, b, v, *_ in self.brut.get("DUELS", [])}
        if corrige: corrige(self)
        self.op = {}                                             # (filiere, operation) -> [part de depart, [techniques]]
        for f in self.fil.values():
            for o in f["operations"]: self.op[f["id"], o[0]] = [o[2], []]
        self.trans = []
        self.facon = {f["id"]: f for f in self.brut.get("FACONS", [])}
        self.ailleurs, self.court, self.effets = self.brut.get("GOULOTS_AILLEURS", {}), self.brut.get("COURT_CIRCUITS", {}), self.brut.get("EFFETS_AILLEURS", {})
        self.goulots = [t for t in self.tech.values() if t.get("goulot")]
        for t in self.tech.values():
            c = (t["filiere"], t.get("operation"))
            if c in self.op: self.op[c][1].append(t["id"]); t["op"] = c
            else: self.trans.append(t["id"]); t["op"] = None
            t["mat"] = [l if isinstance(l, list) else [l] for l in t.get("matieres", [])]
            t["dem"] = [(f, v) for f, v in t.get("demande", {}).items() if v > 0]
            t["dur"] = sum(max(0, v - BASE[f]) ** 1.5 for f, v in t["dem"]) / 1.6
        for t in self.tech.values():
            g = t.get("goulot_ailleurs")
            for x in ([g] if isinstance(g, str) else g or []):
                f, _, o = x.partition(":")
                if (f, o) in self.op: self.ailleurs.setdefault(t["id"], (f, o, ""))
            L = t.get("supprime")
            for o in ([L] if isinstance(L, str) else L or []):
                f, _, q = o.partition(":"); c = (f, q) if q else (t["filiere"], f)
                if c in self.op: self.court.setdefault(t["id"], []).append(c)
        for a in self.arme.values():
            a["mat"] = [l if isinstance(l, list) else [l] for l in a.get("matieres", [])]
            a["dem"] = [(f, v) for f, v in a.get("demande", {}).items() if v > 0]
            a["dur"] = sum(max(0, v - BASE[f]) ** 1.5 for f, v in a["dem"]) / 1.6
        self.passage, self.sorties = {}, {}
        for p in self.brut.get("PASSAGES", []):
            if p["vers"] in self.arme: self.passage.setdefault(p["vers"], []).append(p); self.sorties.setdefault(p["de"], []).append(p)
        self.apres = {"epee_bronze": ["armes_fer_masse"], "panoplie_bronze": ["armes_fer_masse"], "massue_obsidienne": ["armes_fer_masse"], "massue": ["epee_bronze"]}
        for de, L in self.sorties.items(): self.apres.setdefault(de, []).extend(p["vers"] for p in L if p["vers"] != "tir_par_rangs")
        self.montre = {}                                         # technique -> phenomenes qu'elle laisse voir
        for p in self.phen.values():
            for t in p.get("vu_en", []): self.montre.setdefault(t, []).append(p["id"])


R = dict(invente=0.010, voit=0.0010, copie=0.006, adopte=0.010, apprend=0.0035, idee=0.003, poids=0.01, oubli=0.004, dur=0.22, monde=0.55, foule=1.0, terre=1.30, place=0.7, rare=0.3, arme=1.5, vif=0.28)
APPELLE = dict(gouvernement=("nombre", "conquete"), memoire=("nombre", "marche"), compte=("marche", "nombre"), echange=("marche", "etrangers"), soin=("epidemie",),
               combustible=("bois_rare",), mine=("eau",), support=("marche",), transport_terre=("marche",), transport_eau=("marche",), metal=("guerre_longue",))
BESOIN = [0.3, 0.6, 1.5, 4.0, 11.0, 24.0]                   # les gens (par rapport aux chasseurs) qu'il faut pour faire vivre une chose d'echelle 0 a 5


class Peuple:
    def __init__(s, D, nom, terre, isolement=0.3, taille=1.0):
        s.D, s.nom, s.terre, s.isol, s.taille = D, nom, dict(terre), isolement, taille
        s.arrive = {}; s.act = {}; s.poids = {}; s.dens = 1.0; s.rend = 1.0; s.part_champ = 0.8; s.P = taille; s.K = taille; s.surplus = 0.1; s.voisins = []
        s.W = {g: 0.02 for g in GR}; s.W["maisons"] = 0.6; s.W["anciens"] = 0.25
        s.X = {t: 0.0 for t in TENS}; s.eff = {e: 0.0 for e in EFFETS}
        s.phen, s.m, s.u, s.ut, s.a, s.ma = set(), {}, {}, {}, {}, {}
        s.idees = {}; s.F = dict(BASE); s.qui = {f: "" for f in FONC}; s.acces = dict(terre); s.chron = []; s.perdu = set()
        s.attente = {}; s.goulots = {}; s.inter = {}; s.fav = {}; s.libre = []; s.facons = {}; s.debout = 0; s.vif = 0.7; s.porte = {}; s.deja = set(); s.regne = {}; s.tic = 0; s.tac = False; s.sig = None; s.sigi = None; s.idlibre = {}; s.liens = {}; s.vassal = None; s.force = 1.0; s.menace = 0.0; s.choc = 0.0; s.connu = set()
        for c, (part, L) in D.op.items():
            ok = [t for t in L if s.possible(D.tech[t], depart=True)]
            if ok:
                s.u[c] = {t: 1.0 / len(ok) for t in ok}
                for t in ok: s.connu.add(t); s.m[t] = 0.5
        for t in D.trans:
            if s.possible(D.tech[t], depart=True): s.connu.add(t); s.ut[t] = 0.5; s.m[t] = 0.5
        for a in D.arme.values():
            if (not a["dem"] or any(q <= -9000 for _, q in a.get("premier") or ())) and not a.get("phenomenes") and s.mat(a) > 0.05: s.a[a["id"]] = 1.0; s.ma[a["id"]] = 0.5

    # ---- ce qui est possible ici
    def mat(s, t):
        r = 1.0
        for choix in t["mat"]: r = min(r, max(s.acces.get(x, 0.0) for x in choix))
        return r

    def possible(s, t, depart=False):
        if depart and (t.get("phenomenes") or t.get("travail", 1) != 1.0 and t["op"] or t.get("echelle", 1) > 1): return False
        for f, v in t["dem"]:
            if s.F[f] + 1e-6 < v: return False
        for p in t.get("phenomenes", []):
            if p not in s.phen and p in s.D.phen: return False
        return s.mat(t) > 0.04

    def manque(s, t):
        L = [(f, v) for f, v in t["dem"] if s.F[f] < v]
        return L, [p for p in t.get("phenomenes", []) if p not in s.phen], s.mat(t) <= 0.04

    def dit(s, an, genre, quoi, causes):
        """Une chose ne « nait » qu'une fois : la retrouver apres l'avoir perdue s'appelle retrouver."""
        if genre in ("invente", "copie", "pense", "adopte_idee", "arme", "arme_copiee"):
            if quoi in s.deja:
                if genre in ("invente", "copie"): s.chron.append((round(an), "retrouve", quoi, causes))
                return
            s.deja.add(quoi)
        s.chron.append((round(an), genre, quoi, causes))

    # ---- un pas de temps
    def fonctions(s):
        F, qui = dict(BASE), {f: "" for f in FONC}
        def met(t, u, m):
            if u < 0.10: return
            g = t.get("par_generation", {})
            for f, v in t.get("fournit", {}).items():
                n = v + g.get(f, 0) * m
                if n > F[f]: F[f] = n; qui[f] = t["id"]
        for c, d in s.u.items():
            x = s.act.get(c[0], 0)
            if x > 0.05:
                for t, u in d.items(): met(s.D.tech[t], u, s.m[t])
        for t, u in s.ut.items(): met(s.D.tech[t], u, s.m[t])
        s.F, s.qui = F, qui; s.loin = s.portee()
        for f in FONC:                                         # qui a ouvert la porte : la premiere technique qui a porte la capacite a ce niveau
            L = s.porte.setdefault(f, [])
            if qui[f] and F[f] > (L[-1][0] if L else BASE[f]) + 0.02: L.append((F[f], qui[f]))
    def ouvert(s, f, v): return next((t for n, t in s.porte.get(f, ()) if n >= v - 1e-6), s.qui[f])

    def apte(s, f):
        """Ce que ce sol donne a cette facon de vivre."""
        T = s.terre.get; eau = max(T("pluie", 0), T("riviere", 0), T("crue", 0))
        if f == "champ": return max([T(r, 0) for r in PLANTES]) * (0.2 + 0.8 * eau)
        if f == "elevage": return 1.7 * max([T(r, 0) for r in BETES]) * (0.4 + 0.6 * max(T("steppe", 0), T("pluie", 0), T("montagne", 0)))
        if f == "peche": return 0.15 + 1.2 * max(T("mer", 0), T("riviere", 0) * 0.8)
        return 0.5 + 0.5 * max(T("foret", 0), T("steppe", 0), T("pluie", 0)) + (0.3 if T("riviere", 0) > .6 else 0)

    def produit(s, dt):
        """Ce que coute chaque besoin, ce que porte la terre, et les bras qui restent libres."""
        D = s.D; s.cout = {}; rend = {}; aide = {}
        for i, L in D.court.items():
            u = s.usage(i)
            if u > 0.02:
                for f, o in L: aide[f, o] = aide.get((f, o), 1.0) * (1 - 0.9 * u)
        for i, L in D.effets.items():
            u = s.usage(i)
            if u > 0.02:
                for f, o, x in L: aide[f, o] = aide.get((f, o), 1.0) * (1 - (1 - x) * u)
        for f in D.fil.values():
            c, r, actif = 0.0, 1.0, True
            for o in f["operations"]:
                d = s.u.get((f["id"], o[0]))
                if not d: actif = False; break
                w = sum(u * D.tech[t].get("travail", 1) * (1 - 0.09 * s.m[t]) for t, u in d.items())
                w *= aide.get((f["id"], o[0]), 1.0); c += o[2] * w; s.cout[f["id"], o[0]] = o[2] * w
                r *= sum(u * D.tech[t].get("terre", 1.0) * (1 + 0.06 * s.m[t]) for t, u in d.items())
            if not actif: s.act.pop(f["id"], None); s.cout.pop(f["id"], None); continue
            s.cout[f["id"]] = c; rend[f["id"]] = r
            if f["id"] not in s.act: s.act[f["id"]] = 0.03 if f["id"] in VIVRES else 0.05
        V = [f for f in VIVRES if f in s.act]; presse = s.P / s.K
        port = {f: max(0.02, s.apte(f)) * rend[f] for f in V}
        if len(V) > 1:                                           # la ou l'on est nombreux, on choisit la terre qui rend ; sinon, le moindre effort
            fit = {f: min(1.3, presse) * math.log(port[f] * (1 - 0.92 * s.act[f])) - 0.8 * math.log(max(.05, s.cout[f])) for f in V}
            moy = sum(s.act[f] * fit[f] for f in V) / sum(s.act[f] for f in V)
            for f in V: s.act[f] = max(0.004, s.act[f] * math.exp(max(-.5, min(.5, 0.0035 * dt * (fit[f] - moy)))))
            if "elevage" in s.act and "champ" in s.act: s.act["elevage"] = max(s.act["elevage"], 0.17 * min(1, s.apte("elevage")) * s.act["champ"])
            z = sum(s.act[f] for f in V)
            for f in V: s.act[f] /= z
        s.rend = sum(s.act[f] * port[f] for f in V)
        s.K = max(0.3, s.taille * s.rend ** R["terre"]) * (1 - 0.35 * s.X["sol_epuise"]) * (1 - s.choc)
        cn = sum(s.act[f] * s.cout[f] for f in V)
        s.part_champ = min(0.93, 0.80 * cn ** 0.55 * (0.72 + 0.28 * min(1.5, presse)))
        s.surplus = max(0.03, 0.97 - s.part_champ)
        for f in s.act:
            if f not in VIVRES: s.act[f] += (1 - math.exp(-dt / 150)) * (min(1.0, 0.15 + 2.2 * s.surplus) - s.act[f])
        croit = 0.004 * (1 + 0.3 * s.eff["natalite"]) * (1 - presse) - 0.0008 * s.X["epidemie"]
        s.P = max(0.03, s.P * math.exp(max(-0.03, croit) * dt)); s.presse = presse; s.choc *= math.exp(-dt / 25)
        s.dens = s.P / s.taille; s.poids = {f: (s.part_champ * s.act[f] if f in VIVRES else 0.4 * s.act[f] * POIDS.get(f, 0.03)) for f in s.act}

    def tensions(s, dt):
        X, F, W = {}, s.F, s.W; nb = math.log2(1 + s.dens)
        sig = lambda x: 1 / (1 + math.exp(-3 * x))
        X["nombre"] = sig(nb - 0.9 * F["coordonner"] - 1.2 * s.eff["echelle"])
        tete = max(W.values()); grands = W["palais"] + W["guerriers"] + W["pretres"] + 0.7 * W["marchands"]; X["inegalite"] = max(0, min(1, 1.5 * grands * min(1, s.dens / 5) + W["dependants"] - 0.4 * s.eff["inegalite_admise"]))
        X["etrangers"] = min(1, 0.09 * (F["echanger"] + F["porter_terre"] + F["porter_eau"] - 3) * (1 - s.isol))
        X["sol_epuise"] = max(0, min(1, s.presse - 0.8)) * 0.6
        X["faim"] = min(1, s.choc * 1.5 + max(0, s.presse - 1) * 2)
        X["ville"] = min(1, max(0, s.surplus - 0.15) * 1.6 * (F["conserver"] - 1) / 2 * min(1.5, nb / 3))
        X["epidemie"] = max(0, min(1, 0.6 * X["ville"] + 0.4 * X["etrangers"] - 0.3 * ("contagion" in s.phen)))
        X["dette"] = min(1, max(0, F["echanger"] - 2.5) * 0.18 + 0.2 * X["inegalite"])
        X["conquete"] = max(0, s.X["conquete"] - 0.008 * dt); X["succession"] = 0.5 * sig(F["coordonner"] - 2.7) * W["palais"] * 3
        X["bois_rare"] = min(1, max(0, nb - 2) * 0.16 * max(0, F["chaleur"] - 1.5) * (1.1 - s.acces.get("foret", 0.4)))
        X["doute"] = min(1, 0.35 * X["epidemie"] + 0.3 * X["etrangers"] + 0.15 * max(0, F["memoire"] - 3) + 0.4 * X["conquete"])
        X["travail_force"] = min(1, 2 * W["dependants"]); X["guerre_longue"] = min(1, max(0, s.menace - 0.35))
        X["marche"] = min(1, max(0, F["echanger"] - 1.8) * 0.18 + 0.05 * (F["porter_eau"] - 1))
        X["eau"] = min(1, max(0, F["extraire"] - 2.9) * 0.4 + 0.5 * s.terre.get("crue", 0) * (nb > 2)); X["goulot"] = 0.3
        S = {}
        for c, d in list(s.u.items()) + [(None, s.ut)]:
            g = 1.0 if c is None else min(1.0, 4 * s.act.get(c[0], 0))
            for t, u in d.items():
                for k in s.D.tech[t].get("cree", []): S[k] = S.get(k, 0) + u * g
        for k, x in S.items(): X[k] = X.get(k, 0) + 0.30 * (1 - math.exp(-x / 3))
        for d in s.idees.values():
            for i, u in d.items():
                I = s.D.idee[i]
                for t, x in I.get("cree", {}).items(): X[t] = X.get(t, 0) + 0.45 * x * u
                for t, x in I.get("apaise", {}).items(): X[t] = X.get(t, 0) - 0.45 * x * u
        for t in X: X[t] = max(0.0, min(1.0, X[t]))
        k = 1 - math.exp(-dt / 40)
        for t in TENS: s.X[t] += k * (max(0, X[t]) - s.X[t])

    def pression(s, t):
        """Pourquoi chercherait-on cela ? Le cout de l'operation, la terre qui manque, les fonctions qu'on attend."""
        p = 0.25 + 0.22 * min(4, sum(s.attente.get(f, 0) for f in t.get("fournit", {})))
        if t["op"]:
            f, o = t["op"]; c = s.cout.get((f, o)); p += 1.0 * max([s.X[x] for x in APPELLE.get(f, ())] or [0])
            if c is None: return p
            p += 1.6 * c / max(0.02, s.cout.get(f) or 1.0) * min(1.0, 0.25 + 3 * s.poids.get(f, 0.02))
            if t.get("terre", 1) > 1: p += 1.2 * max(0, s.presse - 0.55)
            return p + 0.8 * (o in s.goulots.get(f, ()))
        return p + 0.1

    def cherche(s, an, dt, rng):
        D = s.D; esprit = (1 + 0.8 * s.eff["savoir"]) * (0.7 + 0.3 * s.F["memoire"]) * (0.8 + 0.2 * s.F["mesurer"]) * (0.5 + 1.5 * s.surplus)
        monde = (s.P + 0.5 * sum(v.P * s.lien(v) for v in s.voisins)) ** R["monde"]
        s.vif = 0.7 + R["vif"] * (s.F["memoire"] + s.F["echanger"] - 2)     # un pays qui lit et qui commerce trouve, apprend et change plus vite
        esprit *= s.vif
        # les phenomenes : on les voit en pratiquant
        for t in sorted(s.connu) + list(s.a):
            for p in D.montre.get(t, ()):
                if p in s.phen: continue
                q = D.phen[p]
                if any(s.F[f] < v for f, v in q.get("demande", {}).items()) or q.get("matieres") and max(s.acces.get(x, 0) for x in q["matieres"]) <= 0.04: continue
                if rng.random() < 1 - math.exp(-R["voit"] * dt * 25 * monde * esprit * s.usage(t) / 3.2 ** q.get("rarete", 2)):
                    s.phen.add(p); s.dit(an, "voit", p, [t])
        # ce qu'on attend : les fonctions qui bloquent des facons deja imaginables, et les goulots
        s.attente, s.goulots, faisables = {}, {}, []
        for t in D.goulots:
            if t["id"] in s.connu and s.usage(t["id"]) > 0.2: s.goulots.setdefault(t["filiere"], set()).add(t["goulot"])
        for i, (f, o, _) in D.ailleurs.items():
            if i in s.connu and s.usage(i) > 0.15: s.goulots.setdefault(f, set()).add(o)
        sig = (tuple(int(10 * v) for v in s.F.values()), len(s.phen), len(s.connu), tuple(int(8 * s.acces.get(r, 0)) for r in COMMERCE), len(s.arrive))
        if sig != s.sig:
            s.sig, s.libre, s.att0 = sig, [], {}
            for t in D.tech.values():
                if t["id"] in s.connu: continue
                if s.possible(t): s.libre.append(t)
                elif s.mat(t) > 0.04:
                    L = [f for f, v in t["dem"] if s.F[f] < v]
                    if len(L) == 1: s.att0[L[0]] = s.att0.get(L[0], 0) + 0.34
        faisables = [t for t in s.libre if t["id"] not in s.connu]; s.attente = dict(s.att0)
        for i, u in s.a.items():
            for f, x in (D.arme[i].get("pousse") or {}).items():
                if f in FONC: s.attente[f] = s.attente.get(f, 0) + 2 * x * min(1, 5 * u) * s.menace
        poids = []                                               # l'attention est limitee : elle va la ou le besoin presse et ou l'idee est proche
        for t in faisables:
            us = [s.usage(p) for p in t.get("parents", []) if p in D.tech]
            proche = 0.12 + (max(us) if us else 0.3); pr = s.pression(t); bloque = s.interdit(t)
            facile = 1 + min(1.0, min([s.F[f] - v for f, v in t["dem"]] or [0.5]))
            poids.append((t, pr * proche * facile * (1 - 0.8 * bloque) * s.taille_ok(t) + 1e-6, pr, bloque))
        tot = sum(x[1] for x in poids) + 1.5
        for t, w, pr, bloque in poids:
            r = R["invente"] * dt * monde * esprit * w / tot * math.exp(-R["dur"] * t["dur"]) * 6
            if rng.random() < 1 - math.exp(-r): s.recoit(an, t, "invente", s.causes(t, pr)); continue
            for v in s.voisins:
                uv = v.usage(t["id"])
                if uv > 0.04 and rng.random() < 1 - math.exp(-R["copie"] * dt * s.vif * s.lien(v) * uv * s.taille_ok(t) * (1 + 0.6 * s.eff["ouverture"]) * (1 - 0.7 * bloque)):
                    s.recoit(an, t, "copie", [v.nom]); break

    def portee(s):
        """Combien de gens une chose peut servir : un peuple a troupeaux est peu dense, mais il va loin et se rassemble."""
        return s.dens * (1 + 2.5 * s.act.get("elevage", 0) * max(0, s.F["porter_terre"] - 1))
    def taille_ok(s, t): return min(1.0, (s.loin / BESOIN[int(min(5, t.get("echelle", 1)))]) ** 1.5)

    def causes(s, t, pr):
        C = [f"{f} : {s.ouvert(f, v)} ({v:.1f})" for f, v in t["dem"] if s.qui[f] and v > BASE[f]]
        C += [p for p in t.get("phenomenes", []) if p in s.phen]
        if t["op"] and t["op"][1] in s.goulots.get(t["op"][0], ()): C.append("goulot : " + t["op"][1])
        if t.get("terre", 1) > 1 and s.presse > 0.85: C.append("la terre manque")
        return C

    def recoit(s, an, t, genre, causes):
        i = t["id"]; s.connu.add(i); s.m[i] = 0.0; s.perdu.discard(i)
        if t["op"]:
            d = s.u.setdefault(t["op"], {}); d[i] = 0.02 if d else 1.0
            z = sum(d.values()); 
            for k in d: d[k] /= z
            f = t["op"][0]
            if f not in s.act:
                for o in s.D.fil[f]["operations"]:
                    if (f, o[0]) not in s.u:
                        ok = [k for k in s.D.op[f, o[0]][1] if s.D.tech[k].get("travail", 1) == 1.0 and s.D.tech[k].get("echelle", 1) <= 1 and s.possible(s.D.tech[k])]
                        if ok: s.u[f, o[0]] = {k: 1.0 / len(ok) for k in ok}; s.connu.update(ok); s.m.update({k: 0.0 for k in ok})
                if all((f, o[0]) in s.u for o in s.D.fil[f]["operations"]): s.dit(an, "filiere", f, [i])
        else: s.ut[i] = 0.03
        s.dit(an, genre, i, causes)

    def usage(s, t):
        o = s.D.tech[t]["op"] if t in s.D.tech else None
        if o: return s.u.get(o, {}).get(t, 0.0) * min(1.0, 4 * s.act.get(o[0], 0.0))
        return s.ut.get(t, s.a.get(t, 0.0))

    def avis(s):
        """Ce que les idees du moment poussent ou bloquent (une fois par pas)."""
        s.inter, s.fav = {}, {}
        for d in s.idees.values():
            for i, x in d.items():
                I = s.D.idee[i]
                for k in I.get("interdit", ()): s.inter[k] = s.inter.get(k, 0) + x
                for k in I.get("favorise", ()): s.fav[k] = s.fav.get(k, 0) + x

    def interdit(s, t):
        if not s.inter: return 0.0
        return min(1, s.inter.get(t["id"], 0) + s.inter.get(t.get("filiere"), 0))

    def favori(s, t):
        if not s.fav: return 0.0
        return min(1, s.fav.get(t["id"], 0) + s.fav.get(t.get("filiere"), 0))

    def lien(s, v):
        x = s.liens.get(v.nom)
        if x is None: x = s.liens[v.nom] = s._lien(v)
        return x

    def _lien(s, v):
        b = (s.F["porter_terre"] + s.F["porter_eau"] + v.F["porter_terre"] + v.F["porter_eau"]) / 4
        return min(1, (0.12 + 0.13 * (b - 1) + 0.04 * (s.F["echanger"] - 1)) * (1 - max(s.isol, v.isol)))

    def apport(s, t):
        """La valeur, pour tout le peuple, des fonctions que cette facon donne (le besoin de tenir ensemble compte double quand on est nombreux)."""
        v, g, m = 0.0, t.get("par_generation", {}), s.m[t["id"]]
        for f, x in t.get("fournit", {}).items():
            n = x + g.get(f, 0) * m
            w = 0.16 + 0.10 * min(4, s.attente.get(f, 0))
            if f == "coordonner": w = 0.10 + 1.1 * s.X["nombre"] + 0.25 * min(1, s.menace)
            v += w * (n - 1)
        return v

    def avantage(s, t, cm, tm, am=0.0):
        m = s.m[t["id"]]; a = s.apport(t) - am + math.log(max(0.02, cm) / max(0.02, t.get("travail", 1) * (1 - 0.1 * m)))
        a += 1.3 * min(1.2, s.presse) * math.log(max(0.05, t.get("terre", 1) * (1 + 0.06 * m)) / tm)
        a += R["rare"] * math.log(max(0.03, s.mat(t))) - 0.10 * max(0, t.get("capital", 0) - 6 * s.surplus)
        a -= R["foule"] * max(0, math.log2(BESOIN[int(min(5, t.get("echelle", 1)))] / s.loin)) + 0.6 * max(0, t.get("echelle", 1) - 1 - s.F["coordonner"])
        a += 0.8 * sum(x * (s.W.get(g, 0) - 0.1) for g, x in t.get("tient", {}).items()) + 0.7 * s.favori(t) - 1.5 * s.interdit(t)
        for f, v in t["dem"]:
            if s.F[f] < v - 0.2: a -= 2
        return a

    def repand(s, an, dt):
        vif = s.vif
        D, k = s.D, 2 * R["adopte"] * dt * vif; s.tac = not s.tac      # chaque operation un pas sur deux
        for n, (c, d) in enumerate(s.u.items()):
            if len(d) > 1 and n % 2 == s.tac:
                cm = sum(u * D.tech[t].get("travail", 1) * (1 - 0.1 * s.m[t]) for t, u in d.items())
                tm = max(0.05, sum(u * D.tech[t].get("terre", 1) * (1 + 0.06 * s.m[t]) for t, u in d.items()))
                am = sum(u * s.apport(D.tech[t]) for t, u in d.items()); z2 = sum(u * u for u in d.values())
                av = {t: s.avantage(D.tech[t], cm, tm, am) + R["place"] * (z2 - d[t]) for t in d}; moy = sum(d[t] * av[t] for t in d)
                for t in d: d[t] = max(1e-4, d[t] * math.exp(max(-1.2, min(1.2, k * 1.4 * (av[t] - moy)))))
                z = sum(d.values())
                for t in d: d[t] /= z
        k /= 2
        for t, u in list(s.ut.items()):
            T = D.tech[t]; utile = 0.0
            for f, v in T.get("fournit", {}).items():
                n = v + T.get("par_generation", {}).get(f, 0) * s.m[t]
                if s.qui[f] == t or n > s.F[f]: utile += 0.6 + 0.5 * s.attente.get(f, 0)
                elif n > s.F[f] - 0.6: utile += 0.15
            if T.get("travail", 1) < 1: utile += 0.3
            a = utile - 0.25 + 0.4 * math.log(max(0.03, s.mat(T))) - 0.10 * max(0, T.get("capital", 0) - 6 * s.surplus)
            a -= R["foule"] * max(0, math.log2(BESOIN[int(min(5, T.get("echelle", 1)))] / s.loin)) + 0.6 * max(0, T.get("echelle", 1) - 1 - s.F["coordonner"])
            a += 0.6 * s.X["nombre"] * ("coordonner" in T.get("fournit", {})) + 0.7 * s.favori(T) - 1.5 * s.interdit(T)
            for f, v in T["dem"]:
                if s.F[f] < v - 0.2: a -= 2
            s.ut[t] = min(0.98, max(1e-3, u + k * max(-1, min(1, a)) * u * (1 - u) * 3))
        # la maitrise : on apprend en faisant, on oublie quand il ne reste presque personne
        s.tic += 1
        if s.tic % 2: return
        dt *= 2
        for t in sorted(s.connu):
            u = s.usage(t); bras = u * s.P
            if u >= 0.02 and s.m[t] >= 2.99 and s.F["mesurer"] <= 2.5: continue
            s.m[t] = min(3.0 + 0.5 * max(0, s.F["mesurer"] - 2.5), s.m[t] + R["apprend"] * dt * vif ** 0.7 * u ** 0.5 * min(2, bras ** 0.3) * (1 + 0.15 * s.F["memoire"]) * max(0.05, 3.4 + 0.5 * max(0, s.F["mesurer"] - 2.5) - s.m[t]) / 3)
            for n in (1, 2, 3):
                if s.m[t] >= n - 0.02 and (t, n) not in s.perdu and n > int(s.m.get("_" + t, 0)): s.m["_" + t] = n; s.dit(an, "generation", t, [n])
            if (D.tech[t].get("echelle", 1) >= 2 or D.tech[t]["dur"] > 1.5) and bras < 0.012 * D.tech[t].get("echelle", 1) and u < 0.02 and len(s.u.get(D.tech[t]["op"], {1: 1, 2: 2})) > 1:
                s.m[t] = max(0, s.m[t] - R["oubli"] * dt)
                if s.m[t] <= 0 and s.F["memoire"] < 4:
                    s.connu.discard(t); (s.u.get(D.tech[t]["op"]) or s.ut).pop(t, None); s.m.pop("_" + t, None); s.dit(an, "oublie", t, [])

    def societe(s, an, dt, rng):
        """Qui tient l'outil gagne du poids ; les problemes font naitre des reponses, et les reponses se combattent."""
        D = s.D; W = {g: 0.01 for g in GR}; W["maisons"] += 0.25
        for (f, o), d in s.u.items():
            p = D.op[f, o][0] * s.poids.get(f, 0.0) * 1.6
            for t, u in d.items():
                for g, x in D.tech[t].get("tient", {}).items(): W[g] += p * u * x
        for t, u in s.ut.items():
            for g, x in D.tech[t].get("tient", {}).items(): W[g] += 0.05 * u * x
        for a, u in s.a.items():
            for g, x in D.arme[a].get("tient", {}).items(): W[g] += (0.10 + 0.25 * min(1, s.menace)) * u * x
        for d in s.idees.values():
            for i, x in d.items():
                for g, v in D.idee[i].get("sert", {}).items(): W[g] += 0.07 * x * v
                for g, v in D.idee[i].get("dessert", {}).items(): W[g] = max(0.005, W[g] - 0.04 * x * v)
        org = max(0, s.F["coordonner"] - 1.5)
        for g in ("palais", "pretres", "guerriers"): W[g] *= 1 + 0.55 * org
        for g in ("marchands", "savants"): W[g] *= 1 + 0.25 * max(0, s.F["memoire"] - 2)
        z = sum(W.values()); k = 1 - math.exp(-R["poids"] * dt)
        for g in GR: s.W[g] += k * (W[g] / z - s.W[g])
        sig = (tuple(int(5 * v) for v in s.F.values()), sum(len(d) for d in s.idees.values()))
        if sig != s.sigi:
            s.sigi = sig; s.idlibre = {}
            for I in D.idee.values():
                if I["id"] in s.idees.get(I["question"], {}) or any(s.F[f] < v for f, v in I.get("demande", {}).items()): continue
                s.idlibre.setdefault(I["question"], []).append(I)
        s.facons = {}
        for f in D.facon.values():
            if all(s.F[k] >= v for k, v in f.get("signe", {}).items() if k in s.F):
                x = max([min(1.0, s.usage(i) * (4 if i in D.arme else 1.6)) for i in f.get("vu_par", ())] or [0.4])
                if x > 0.05: s.facons[f["id"]] = x
        def accord(I):
            a = [s.facons.get(k, 0) for k in I.get("porte_faire", ())]; b = [s.facons.get(k, 0) for k in I.get("contredit_faire", ())]
            return (sum(a) / len(a) if a else 0.2) - (sum(b) / len(b) if b else 0.0)
        for q in D.quest.values():
            poids = max([s.X.get(t, 0) for t in q.get("nait_de", [])] or [0.3])
            d = s.idees.get(q["id"], {})
            for I in s.idlibre.get(q["id"], ()):
                if I["id"] in d: continue
                faim = sum(v * s.X.get(t, 0) for t, v in I.get("tensions", {}).items()) + 0.15 * poids
                port = sum(v * s.W.get(g, 0) for g, v in I.get("porte_par", {}).items())
                pa = [max((e.get(p, 0) for e in s.idees.values()), default=0) for p in I.get("derive_de", [])]
                r = R["idee"] * dt * faim * max(0.05, 0.6 + 1.6 * accord(I)) * (0.2 + 2 * port) * (0.25 + (max(pa) if pa else 0.4)) * (1 + 0.4 * s.eff["ouverture"]) * min(2, s.P ** 0.25)
                ou, cause = None, [t for t, v in I.get("tensions", {}).items() if s.X.get(t, 0) > 0.25] + [k for k in I.get("porte_faire", ()) if s.facons.get(k, 0) > 0.2][:2]
                if rng.random() < 1 - math.exp(-r): ou = "pense"
                else:
                    for v in s.voisins:
                        x = v.idees.get(q["id"], {}).get(I["id"], 0)
                        if x > 0.1 and rng.random() < 1 - math.exp(-0.006 * dt * s.lien(v) * x * (1 + s.eff["ouverture"]) * (1 + 2 * (s.vassal is v))): ou, cause = "adopte_idee", [v.nom]; break
                if ou: s.idees.setdefault(q["id"], {})[I["id"]] = 0.05 if d else 1.0; d = s.idees[q["id"]]; s.dit(an, ou, I["id"], cause)
            if len(d) > 1:
                fit = {}
                for i in d:
                    I = D.idee[i]
                    fit[i] = (1.6 * accord(I) + sum(v * s.X.get(t, 0) for t, v in I.get("tensions", {}).items()) + 2.2 * sum(v * s.W[g] for g, v in I.get("porte_par", {}).items() if g in s.W)
                              + 1.2 * sum(v * s.W[g] for g, v in I.get("sert", {}).items() if g in s.W) - 1.6 * sum(v * s.W[g] for g, v in I.get("dessert", {}).items() if g in s.W)
                              + (0.12 if d[i] > 0.5 else 0) - (1 if any(s.F[f] < v - 0.4 for f, v in I.get("demande", {}).items()) else 0))
                moy = sum(d[i] * fit[i] for i in d); avant = max(d, key=d.get)
                for i in list(d):
                    d[i] *= math.exp(max(-1, min(1, 0.02 * dt * (fit[i] - moy))))
                    if d[i] < 0.004: del d[i]
                z = sum(d.values())
                for i in d: d[i] /= z
                ap = max(d, key=d.get)
                g = s.regne.get(q["id"]); 
                if g is None or g[0] != ap: s.regne[q["id"]] = g = [ap, an, g[2] if g else None]
                if g[2] != ap and an - g[1] >= 120:                # une idee « l'emporte » quand elle tient, pas quand elle passe
                    avant, g[2] = g[2] or avant, ap; s.dit(an, "domine", ap, [avant] + [k for k in D.idee[ap].get("porte_faire", ()) if s.facons.get(k, 0) > 0.2][:2] + sorted(D.idee[ap].get("porte_par", {}), key=lambda g: -s.W.get(g, 0))[:1])
        for e in EFFETS: s.eff[e] = max(-1, min(1, sum(x * D.idee[i].get("effets", {}).get(e, 0) for d in s.idees.values() for i, x in d.items()) / 2.5))

    def chute(s, an, dt, rng):
        """Un grand pouvoir tombe quand trois maux viennent ensemble. Ce que chaque maison sait faire reste ; ce qui dependait de lui se defait."""
        if s.F["coordonner"] < 4: s.debout = 0; return
        s.debout += dt; X = s.X; jeune = min(1.0, 0.25 + s.debout / 260)
        maux = 0.25 + 1.6 * max(0, s.presse - 0.72) + 0.5 * X["inegalite"] + 0.5 * X["guerre_longue"] + 0.4 * X["succession"] + 0.4 * X["dette"] + s.choc
        if rng.random() > 1 - math.exp(-0.0024 * dt * jeune * maux ** 2): return
        cause = [t for t in ("inegalite", "guerre_longue", "succession", "dette", "faim") if X[t] > 0.3] + (["la terre manque"] if s.presse > 0.85 else [])
        for c, d in s.u.items():
            if len(d) > 1:
                for t in d:
                    e = s.D.tech[t].get("echelle", 1)
                    if e >= 4 or c[0] == "gouvernement" and e >= 3: d[t] *= 0.12 if c[0] in ("gouvernement", "memoire") else 0.45
                z = sum(d.values())
                for t in d: d[t] /= z
        for t in s.ut:
            if s.D.tech[t].get("echelle", 1) >= 4: s.ut[t] *= 0.3
        d = s.idees.get("qui_commande", {})
        if len(d) > 1:
            h = max(d, key=d.get); d[h] *= 0.35; z = sum(d.values())
            for i in d: d[i] /= z
        s.choc = max(s.choc, rng.uniform(0.12, 0.35)); s.dit(an, "chute", f"{round(s.debout)} ans", cause); s.debout = 0

    def armee(s, an, dt, rng):
        """Ce que le peuple aligne contre les voisins qu'il a vraiment. Une armee est un MELANGE : on equipe d'abord les
        plus forts, jusqu'a ce que la societe peut payer, puis les suivants ; le reste vient en levee."""
        D = s.D; eux = {}
        for v in s.voisins:
            for b, u in v.a.items():
                if u > 0.03: eux[b] = eux.get(b, 0) + u * s.lien(v) * min(2, v.force / max(1e-6, s.force))
        zz = sum(eux.values()) or 1.0
        for b in eux: eux[b] /= zz
        def vaut(A, m):
            g = A.get("par_generation", {}); q = lambda k: A.get(k, 0) + g.get(k, 0) * m
            v = 1 + q("choc") + 0.9 * q("portee") + 0.6 * q("percee") + q("protection") + 0.6 * q("vitesse")
            for b, w in eux.items():
                x = D.duel.get((A["id"], b)); y = D.duel.get((b, A["id"]))
                if x: v *= x ** (1.5 * w)
                if y: v /= y ** (1.5 * w)
            for c in A.get("craint", ()):
                if c in MILIEU: v *= 1 - 0.3 * s.terre.get(c, 0)
            if s.F["coordonner"] < A.get("ordre", 1): v *= (0.35 + 0.65 * s.F["coordonner"] / A["ordre"])
            for f, x in A.get("plafond", {}).items() if isinstance(A.get("plafond"), dict) else (): v *= 0.6 if s.F[f] > x else 1
            return v * max(0.15, s.mat(A)) ** 0.35 * (1 + 0.08 * m) * (1 - 0.8 * s.interdit(A)) * (1 + 0.3 * s.favori(A))
        monde = s.P ** 0.45 * s.vif
        for A in D.arme.values():
            i = A["id"]
            if i in s.a: continue
            if A["dur"] and any(s.F[f] < v for f, v in A["dem"]) or any(p not in s.phen and p in D.phen for p in A.get("phenomenes", ())) or s.mat(A) <= 0.04: continue
            if A.get("sauf") and s.terre.get(A["sauf"], 0) > 0.3: continue
            if any(s.a.get(j, 0) > 0.05 for j in D.apres.get(i, ())): continue        # on n'invente pas l'ancetre de ce qu'on a deja en main
            if A.get("voisin") and not any(v.a.get(x, 0) > 0.02 for v in s.voisins for x in A["voisin"]): continue
            pa = 0.15; par = []
            for p in D.passage.get(i, ()):                       # N generations de l'une ouvrent l'autre, selon le lieu et l'ennemi
                de = p["de"]; m = s.ma.get(de, s.m.get(de, -1)); 
                if m < p.get("generations", 1) - 0.05: continue
                x = 0.7 * (0.3 + 0.7 * max([s.acces.get(l, 0) for l in p.get("lieu", [])] or [0.6])) * (1 + 1.5 * sum(eux.get(f, 0) for f in p.get("face", [])))
                if x > pa: pa = x; par = [f"{de} : {p['generations']} générations"] + [f for f in p.get("face", []) if eux.get(f, 0) > 0.05]
            if not D.passage.get(i): pa = 0.15 + max([s.a.get(p, 0) ** 0.5 if p in s.a else s.usage(p) for p in A.get("parents", [])] or [0.35])
            r = R["arme"] * R["invente"] * dt * monde * math.exp(-R["dur"] * A["dur"]) * (0.4 + 2.2 * s.menace) * pa * (1 + 0.5 * s.eff["guerre"]) * (1 - 0.8 * s.interdit(A))
            qui = None
            if rng.random() < 1 - math.exp(-r): qui = ("arme", par + [p for p in A.get("phenomenes", ()) if p in D.phen] + [f"{f} : {s.ouvert(f, v)} ({v:.1f})" for f, v in A["dem"] if s.qui[f] and v > BASE[f]])
            else:
                for v in s.voisins:
                    if v.a.get(i, 0) > 0.01 and rng.random() < 1 - math.exp(-0.02 * dt * s.lien(v) * min(1, v.a[i] * 5) * (0.4 + s.menace) * (1 - 0.7 * s.interdit(A))): qui = ("arme_copiee", [v.nom]); break
            if qui: s.a[i] = 0.002; s.ma[i] = 0.0; s.dit(an, qui[0], i, qui[1])
        par = {}
        for i in s.a:
            A = D.arme[i]; par.setdefault("marine" if A.get("famille") == "marine" else A.get("genre", "arme"), []).append(i)
        effort = s.surplus * (0.25 + 0.75 * min(1, s.menace)) * (1 + 0.4 * s.eff["guerre"]); k = 1 - math.exp(-dt / 60); Q = 1.0; s.valeur = {}
        for g, L in par.items():
            v = {i: vaut(D.arme[i], s.ma[i]) for i in L}; bourse, libres, but = effort, 1.0, {}
            for i in sorted(L, key=lambda i: -v[i]):
                A = D.arme[i]
                if g == "fortification" and s.dens < 3: v[i] = 0; but[i] = 0.0; continue
                prix = 0.02 + 0.012 * COUTS[int(min(10, A.get("cout", 1)))] + 0.03 * A.get("familles", 0)
                x = max(0.0, min(A.get("masse", 0.3), bourse / prix, libres))
                if x < 0.02 and s.ma[i] < 1 and s.menace > 0.25: x = max(0.0, min(0.02, bourse / prix, A.get("masse", 0.3)))     # une armee essaie toujours l'arme neuve
                but[i] = x; bourse -= x * prix; libres -= x
            for i in L:
                s.a[i] += k * (but[i] - s.a[i]); s.ma[i] = min(3.0, s.ma[i] + 0.0035 * dt * min(1, 4 * s.a[i]) ** 0.4 * (0.5 + s.menace))
                for n in (1, 2, 3):
                    if s.ma[i] >= n - 0.02 and n > int(s.ma.get("_" + i, 0)) and D.sorties.get(i): s.m["_" + i] = n
            moy = sum(s.a[i] * v[i] for i in L); s.valeur[g] = moy
            Q *= 1 + moy * dict(organisation=0.28, arme=0.10, protection=0.10, monture=0.04, fortification=0.05, siege=0.05, marine=0.05).get(g, 0.05)
        s.force = s.P ** 0.8 * (0.6 + 0.4 * s.F["coordonner"]) * (1 + 0.4 * s.eff["guerre"]) * Q


COUTS = [0, 1, 2.5, 4, 8, 16, 32, 52, 150, 250, 500]
def D_poids(f): return POIDS.get(f, 0.05)
POIDS = {}


class Monde:
    def __init__(m, D, peuples, graine=1, debut=-9000, dt=20):
        m.D, m.p, m.rng, m.an, m.dt = D, peuples, random.Random(graine), debut, dt; m.tour = 0
        POIDS.clear()
        for f in D.fil.values(): POIDS[f["id"]] = f.get("poids", 0.5 if f.get("besoin", "").startswith(("manger", "se nourrir", "nourr")) else 0.12 if f["id"] in ("textile", "tissu") else 0.05)
        for p in peuples: p.fonctions(); p.produit(0.01)

    def pas(m):
        dt, rng = m.dt, m.rng; m.an += dt
        for p in m.p:                                            # le commerce : ce qui vient des voisins (deux pas de distance)
            for r, (quand, x) in list(p.arrive.items()):
                if m.an >= quand: p.terre[r] = max(p.terre.get(r, 0), x); del p.arrive[r]
            A = dict(p.terre)
            for v in p.voisins:
                l = p.lien(v)
                for r, x in v.acces.items():
                    if r in COMMERCE and x * l * 0.85 > A.get(r, 0): A[r] = x * l * 0.85
            p.acces = A
        m.tour += 1
        for k, p in enumerate(m.p):
            if rng.random() < 1 - math.exp(-dt / 260): p.choc = max(p.choc, rng.uniform(0.05, 0.4)); p.choc > 0.3 and p.dit(m.an, "malheur", "grande famine", [])
            p.liens.clear(); p.avis(); p.fonctions(); p.produit(dt); p.tensions(dt); p.cherche(m.an, dt, rng); p.repand(m.an, dt)
            p.chute(m.an, dt, rng)
            if (m.tour + k) % 2: p.societe(m.an, 2 * dt, rng)
            else: p.armee(m.an, 2 * dt, rng)
        for p in m.p:
            p.menace += 0.3 * (min(1.2, max([v.force / max(1e-6, p.force) * (0.25 + 0.9 * p.lien(v)) * (1 + 0.5 * v.eff["guerre"]) for v in p.voisins] or [0])) - p.menace)
        for p in m.p:                                            # la guerre : le plus fort soumet, et transmet
            if p.vassal and (p.force > 0.7 * p.vassal.force or rng.random() < dt / 500): p.dit(m.an, "libre", p.vassal.nom, []); p.vassal = None
            for v in p.voisins:
                if p.vassal is None and v.vassal is not p and v.F["coordonner"] >= 3 and v.force > 1.8 * p.force and rng.random() < 1 - math.exp(-0.0015 * dt * p.lien(v) * 4 * (1 + v.eff["guerre"])):
                    p.vassal = v; p.X["conquete"] = 1.0; p.choc = max(p.choc, 0.25); p.dit(m.an, "soumis", v.nom, [max(v.a, key=v.a.get) if v.a else ""]); break

    def court(m, fin):
        while m.an < fin: m.pas()
        return m
