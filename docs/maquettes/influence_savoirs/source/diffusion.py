"""L'ESSAI : la diffusion et la maitrise, calculees A COTE d'une partie relevee (mesures/NOM.jsonl).
Le jeu n'est pas touche : ses gens, leurs metiers, leurs voisins, leurs routes sont ceux du releve.
  Essai(nom, "calendrier")  les savoirs arrivent quand ils sont arrives dans la vraie partie
  Essai(nom, "nouveau")     la regle proposee choisit elle-meme ce qui vient (maitres, voisins, percees)
Python pur (la regle tournerait telle quelle dans le jeu)."""
import json, math, os, random, sys, zlib
from collections import defaultdict
from pathlib import Path
ICI = Path(__file__).resolve().parent; JEU = ICI.parents[2] / "essai-gens"
if str(JEU) not in sys.path: sys.path.insert(0, str(JEU))
if str(ICI) not in sys.path: sys.path.insert(0, str(ICI))
from src.kora import tech  # noqa: E402
import lignees as LG  # noqa: E402
TE = tech.TECHS
AN = 52.0
LIG = {k: g for k, g in ((k, (v[0], v[1])) for k, v in LG.S.items())}
QUI = {k: (v[2] or next((l[3] for l in LG.LIGNEES if l[0] == v[0]), "adultes")) for k, v in LG.S.items()}
MAITRES = {l[0]: l[4] for l in LG.LIGNEES}
KEYS = [l[0] for l in LG.LIGNEES]
COUT = {k: (TE[k].cost if k in TE else LG.NEUFS[k][3]) or 20 for k in LG.S}
CHOIX = {k: v[5].split(":")[0] for k, v in LG.S.items() if v[5]}
PERC = {p[0]: p[2] for p in LG.PERCEES}
TOURS = {k for k, v in LG.S.items() if v[0] == LG.T}
CHANTIER = {"greniers", "maisons", "palissade", "enceintes", "megalithes", "briques", "campement", "dolmens", "kourganes", "temple", "canaux", "irrigation", "four", "grenier_temple"}
VIVRES = {"chasse", "champs", "betes", "reserves", "eau"}
TIRES = {k for k, t in TE.items() if t.drawn}
# Ce qu'il faut vraiment avoir a portee : l'eau, le sel, les minerais, l'argile.
DUR = {"peche", "pirogue", "filets", "voile", "salaison", "poterie", "cuivre", "fonte", "bronze", "etain", "argent_pese", "cheval"}


def h01(*a): return (zlib.crc32("|".join(map(str, a)).encode()) % 100000) / 100000


# --- les reglages (tous ici) ------------------------------------------------------------
class R:
    PENTE = 3.0        # vitesse de l'imitation, en « temps d'apprentissage d'aujourd'hui »
    QMIN, QMAX = 0.30, 2.2   # par an
    APRES = 0.4        # une fois que le chef pousse autre chose
    PREMIERS = 0.5     # la part du cout avant les premieres mains
    LACHE = 0.5        # la part des gens ou le chef passe a autre chose : la suite va toute seule
    LIEN = {"peuple": 0.20, "route": 0.10, "pays": 0.10, "voisin": 0.05}
    LIEN_MAX = 0.35
    ANS_MAITRE = 8.0   # annees de pratique pour devenir maitre
    MORT = 0.025       # part des maitres qui meurt par an
    INVENTER = 3       # maitres dans un village pour trouver la suite
    PART = 0.0         # ... ou cette part des gens de l'art (le plus grand des deux)
    CROISER = 3        # maitres de chaque art, dans le meme village, pour une percee
    VOCATION = 3.5     # le gout propre a chaque peuple pour certains arts (les robots)
    SEUL = 0.02        # ce qui murit sans que le chef pousse
    INVITE = 0.05      # ce qu'apporte un peuple lie (route, meme pays, freres) qui le sait deja
    OUBLI_G = 3        # une generation 3 ou plus peut se perdre
    NOVICE, MAITRE = 0.85, 1.15   # ce que rend un debutant, un maitre (la place de Tribe.efficiency, 1,0 a 1,30)
    LOIN = 0.4         # un lieu qui ne s'y prete pas : seulement quand il n'y a plus rien d'autre, et lentement


class Bande:
    __slots__ = ("id", "peuple", "s", "J", "M", "rec", "vide")

    def __init__(self, i, p): self.id, self.peuple, self.s, self.J, self.M, self.rec, self.vide = i, p, {}, dict.fromkeys(KEYS, 0), dict.fromkeys(KEYS, 0), None, {}


def concernes(rec, q):
    men, wom, ch, cu, fi, me = rec[3], rec[4], rec[5], rec[6], rec[7], rec[8]
    ad = men + wom; mini = max(1, ad // 12)
    if q == "adultes": return max(1, ad)
    if q in ("hommes", "guerriers"): return max(1, men)
    if q == "chasseurs": return max(mini, ch)
    if q == "champs": return max(mini, fi or cu)
    if q == "cueilleurs": return max(mini, cu or fi)
    if q == "bergers": return max(mini, ch + cu)
    if q == "pecheurs": return max(mini, me.get("pecheurs", 0) or (ch + cu) // 4)
    if q == "porteurs": return max(1, -(-ad // 10))
    if q == "compteurs": return max(1, me.get("calculateurs", 0) + -(-ad // 10))
    raise KeyError(q)


def faiseurs(rec, lig):
    m = MAITRES[lig]; ad = rec[3] + rec[4]
    if m[0] == "groupe": return concernes(rec, next(l[3] for l in LG.LIGNEES if l[0] == lig))
    if m[0] == "part": return max(1, ad // m[1])
    return max(max(1, ad // m[2]), sum(rec[8].get(c, 0) for c in m[1].split(",")))


def equipe(rec, lig):
    m = MAITRES.get(lig, ("", 0, 0))
    return lig == "eau" and rec[8].get("pecheurs", 0) > 0 or m[0] == "metier" and any(rec[8].get(c, 0) for c in m[1].split(","))


class Essai:
    def __init__(self, nom, regle="calendrier", graine=1, reglage=None, trace=None, choix=None):
        self.choix = choix or {}      # {peuple: [savoirs que le joueur encourage, dans l'ordre]}
        self.nom, self.regle, self.rng, self.R = nom, regle, random.Random(graine), reglage or R
        self.lignes = open(ICI / "mesures" / f"{nom}.jsonl", encoding="utf-8")
        tete = json.loads(next(self.lignes)); self.tete = tete
        self.bandes, self.sait, self.info = {}, defaultdict(dict), {}
        self.cours, self.duree = {}, {}
        self.eveil, self.pousse = defaultdict(dict), {}
        self.evts, self.hist, self.trace = [], [], trace
        self.t = tete["etat"]["t"]; self.vrai = {}
        self.quand = {}          # (bande, savoir) -> [debut, moitie, 90 %]
        self.pertes, self.nouvelles, self.herite = [], defaultdict(list), set()
        self.t0 = self.t; self.dits, self.ne = set(), {}
        self._etat(tete["etat"], premier=True)

    # --- lire le releve ---------------------------------------------------------------
    def _etat(self, e, premier=False):
        self.t, self.an, self.sem = e["t"], e["an"], e["sem"]
        for tid, p in e["peuples"].items():
            tid = int(tid)
            if p["sait"] is not None:
                i = self.info.setdefault(tid, {}); i.update({k: p[k] for k in ("nom", "culture", "civ", "prestige", "couleur", "voisins", "pays", "freres", "contacts", "pret", "eff")})
                if tid not in self.vrai: self.vrai[tid] = {k: self.t for k in p["sait"]}
            i = self.info.setdefault(tid, {"nom": "", "culture": "", "civ": 0, "prestige": 0, "couleur": [150, 150, 150], "voisins": [], "pays": [], "freres": [], "contacts": [], "pret": []})
            i["eff"] = p["eff"]; i["cherche"] = p["cherche"]
        if "routes" in e:
            self.routes = [(a, b) for a, b, *_ in e["routes"]]; self.guerres = {x for g in e["guerres"] for x in g}; self.lieux = e["lieux"]
        vus = set(); pops = defaultdict(int)
        for rec in e["bandes"]: pops[rec[1]] += rec[2]
        self.pops = pops
        for rec in e["bandes"]:
            if rec[10] == "armee": continue
            b = self.bandes.get(rec[0]); vus.add(rec[0])
            if b is None:
                b = self.bandes[rec[0]] = Bande(rec[0], rec[1])
                freres = [x for x in self.bandes.values() if x.peuple == rec[1] and x is not b and x.rec]
                if freres:   # un clan qui se separe : la part de ses parents
                    f = max(freres, key=lambda x: x.rec[2])
                    b.s = dict(f.s); part = rec[2] / max(1, rec[2] + f.rec[2])
                    for l in KEYS: b.M[l] = round(f.M[l] * part); b.J[l] = round(f.J[l] * part); f.M[l] -= b.M[l]; f.J[l] -= b.J[l]
                b.rec = rec
                if premier or not freres: self._passe(b, premier)
            b.rec, b.peuple = rec, rec[1]
        for i in [i for i in self.bandes if i not in vus]: del self.bandes[i]
        self.par = defaultdict(list)
        for b in self.bandes.values(): self.par[b.peuple].append(b)
        for tid in self.par: self.ne.setdefault(tid, self.t)
        if premier:
            for tid in self.par:
                for k in self.vrai.get(tid, {}): self.sait[tid][k] = self.t
        for tid in self.par:     # un peuple ne d'un autre garde ce que savent ses gens
            if tid not in self.sait: self.sait[tid] = {k: self.t for b in self.par[tid] for k in b.s}

    def _passe(self, b, premier):
        """Une copie commence en l'an 20 ou 48 : on SUPPOSE que ses savoirs sont venus un par un, dans l'ordre des paliers."""
        k0 = sorted(self.vrai.get(b.peuple, {}), key=lambda k: (TE[k].tier if k in TE else 9, k)); an = self.t / AN
        n = len(k0)
        for i, k in enumerate(k0):
            age = an * (1 - (i + 1) / (n + 1)); q = 0.9
            b.s[k] = 1.0 if k in ("feu", "outils") else 1 / (1 + math.exp(-q * age))
        for l in KEYS:
            g = [k for k in b.s if LIG[k][0] == l and LIG[k][1] >= 1]
            if not g: continue
            i = min(k0.index(k) for k in g); age = an * (1 - (i + 1) / (n + 1)); K = faiseurs(b.rec, l) * max(b.s[k] for k in g)
            m = K * max(0.0, 1 - math.exp(-age / 9)) * 0.72; b.M[l] = int(m); b.J[l] = int(min(K - b.M[l], K * .3))

    def mois(self):
        """Un mois du releve ; False a la fin."""
        for raw in self.lignes:
            e = json.loads(raw)
            if "bandes" in e:
                dt = (e["t"] - self.t) / AN; self._etat(e); self._avance(dt); return True
            if "appris" in e:
                tid, k = e["peuple"], e["appris"]; self.vrai.setdefault(tid, {}).setdefault(k, e["t"])
                if e["ne"]: self.herite.add((tid, k))
                if self.regle == "calendrier" and k not in self.sait[tid]:
                    self.sait[tid][k] = e["t"]; self.cours.pop((tid, k), None); self._seme(tid, k)
            elif "debut" in e and self.regle == "calendrier":
                tid, k = e["peuple"], e["debut"]; self.cours[(tid, k)] = e["t"]
                if self.R.PREMIERS < 1: self._seme(tid, k)
        return False

    def _seme(self, tid, k):
        """Les premieres mains : deux personnes, la ou l'on s'y connait le mieux."""
        bs = self.par.get(tid) or []
        if not bs or any(k in b.s for b in bs): return
        l = LIG[k][0]; b = max(bs, key=lambda b: (b.M.get(l, 0), b.rec[2]))
        for x in bs: x.s[k] = 0.0
        b.s[k] = min(0.5, 2 / concernes(b.rec, QUI[k])); self.quand[(b.id, k)] = [self.t, None, None]

    # --- la regle ---------------------------------------------------------------------
    def rythme(self, tid): return AN * (1 + self.pops[tid] / 120)

    def besoin(self, b, k):
        """Ce qui pousse ou freine, dans CE village : les faits du releve."""
        l, g = LIG[k]; x = 1.0; r = b.rec
        if l in VIVRES and r[14] > 0: x *= 1.4
        if equipe(r, l): x *= 1.5
        elif MAITRES.get(l, ("",))[0] == "metier" and g >= 2: x *= 0.8
        if l == "guerre": x *= 1.6 if b.peuple in self.guerres else 0.75
        if k in CHANTIER: x *= 0.75
        if g <= 1: x *= 1.6
        return x

    def liens(self):
        """bande -> [(autre bande, poids)] : les siens, son pays, ses voisins, ses routes (une fois par an)."""
        out = defaultdict(list); self._lies = {}; L = self.R.LIEN; routes = defaultdict(set)
        for a, b in self.routes: routes[a].add(b); routes[b].add(a)
        for tid, bs in self.par.items():
            i = self.info.get(tid, {}); w = {}
            for o in i.get("voisins", ()): w[o] = w.get(o, 0) + L["voisin"]
            for o in list(i.get("pays", ())) + list(i.get("freres", ())):
                if o != tid: w[o] = w.get(o, 0) + L["pays"]
            for o in routes.get(tid, ()): w[o] = w.get(o, 0) + L["route"]
            loin = []
            for o, x in w.items():
                v = self.par.get(o)
                if v: loin.append((max(v, key=lambda b: b.rec[2]), x))
            self._lies[tid] = (set(i.get("pays", ())) | set(i.get("freres", ())) | routes.get(tid, set())) - {tid}
            for b in bs: out[b.id] = [(x, L["peuple"]) for x in bs if x is not b] + loin
        return out

    def _avance(self, dt):
        if self.t % 52 == 0 or not hasattr(self, "_liens"): self._liens = self.liens()
        P = self.R
        if self.regle == "nouveau": self._nouveau(dt)
        self.gagnes = defaultdict(float)
        for tid, bs in self.par.items():
            ryt = self.rythme(tid)
            for b in bs:
                liens = self._liens.get(b.id, ())
                for k in list(b.s):
                    s = b.s[k]
                    if s >= 0.995: continue
                    if self.regle == "calendrier" and k not in self.sait[tid] and (tid, k) not in self.cours: continue
                    pousse = (tid, k) in self.cours or self.pousse.get(tid) == k
                    q = P.PENTE * ryt / COUT[k] / (1 - (P.PREMIERS if self.regle == "nouveau" else 0.12))
                    q = min(P.QMAX, max(P.QMIN, q)) * self.besoin(b, k) * (1 if pousse else P.APRES)
                    net = 0.0
                    for o, w in liens:
                        so = o.s.get(k)
                        if so: net += w * so
                    net = min(P.LIEN_MAX, net)
                    ds = dt * (net + q * s) * (1 - s); self.gagnes[tid] += ds * concernes(b.rec, QUI[k])
                    s = min(1.0, s + ds); b.s[k] = s
                    w = self.quand.get((b.id, k))
                    if w is None: w = self.quand[(b.id, k)] = [self.t, None, None]
                    if w[1] is None and s >= .5: w[1] = self.t; self._moitie(b, k)
                    if w[2] is None and s >= .9: w[2] = self.t
                self._maitres(b, dt)
        if self.t % 52 < 4: self._oubli()
        if self.trace: self.trace(self)

    def _moitie(self, b, k):
        """La nouvelle facon a pris : la moitie des maitres doit reapprendre."""
        l, g = LIG[k]
        if l in b.M and g >= 2: d = b.M[l] // 2; b.M[l] -= d; b.J[l] += d
        self._dire(b.peuple, "moitie", k)

    def _dire(self, tid, quoi, k):
        """Une nouvelle que le joueur verrait (une fois par peuple)."""
        if (tid, quoi, k) not in self.dits: self.dits.add((tid, quoi, k)); self.nouvelles[tid].append((self.t, quoi, k))

    def _maitres(self, b, dt):
        pas = dt * 2 / self.R.ANS_MAITRE; mort = dt * self.R.MORT; rnd = self.rng.random
        haut = {}
        for k, s in b.s.items():
            l, g = LIG[k]
            if g >= 1 and (l not in haut or haut[l] < s): haut[l] = s
        for l, s in haut.items():
            if l not in b.M: continue
            n = round(faiseurs(b.rec, l) * s); J, M = b.J[l], b.M[l]; A = max(0, n - J - M); lent = 1.0 if MAITRES[l][0] == "groupe" or equipe(b.rec, l) else 0.6
            up = sum(rnd() < pas * lent for _ in range(J)) if J < 40 else round(J * pas * lent + rnd() - .5)
            a = sum(rnd() < pas * lent for _ in range(A)) if A < 40 else round(A * pas * lent + rnd() - .5)
            d = sum(rnd() < mort for _ in range(M)) if M < 40 else round(M * mort + rnd() - .5)
            M2, J2 = max(0, M + up - d), max(0, J + a - up)
            if M2 + J2 > n:      # moins de gens a l'ouvrage : on perd la main, un sur cinq par an
                trop = M2 + J2 - n; x = sum(rnd() < dt * .2 for _ in range(trop)); y = min(J2, x); J2 -= y; M2 -= x - y
            if M2 and not M: self._dire(b.peuple, "maitre", l)
            b.M[l], b.J[l] = M2, J2

    def _oubli(self):
        """L'effet Tasmanie : plus un seul maitre depuis trois ans, nulle part chez soi, et aucun lien avec qui le sait."""
        for tid, bs in self.par.items():
            for l in KEYS:
                if any(b.M[l] for b in bs):
                    for b in bs: b.vide.pop(l, None)
                    continue
                ks = [k for k in self.sait[tid] if LIG[k][0] == l and LIG[k][1] >= self.R.OUBLI_G and max((b.s.get(k, 0) for b in bs), default=0) >= .5]
                if not ks: continue
                b = bs[0]; b.vide[l] = b.vide.get(l, 0) + 1
                if b.vide[l] < 3: continue
                k = max(ks, key=lambda k: LIG[k][1])
                if any(o.s.get(k, 0) > .5 for o, _w in self._liens.get(b.id, ())): continue
                self.pertes.append((self.t, tid, k)); self.nouvelles[tid].append((self.t, "perdu", k))
                if self.regle == "nouveau":
                    self.sait[tid].pop(k, None)
                    for x in bs: x.s.pop(k, None)
                b.vide[l] = 0

    # --- la regle nouvelle : ce qui devient possible -------------------------------------
    def generation(self, tid, l, seuil=.5):
        return max((LIG[k][1] for k in self.sait[tid] if LIG[k][0] == l and max((b.s.get(k, 0) for b in self.par[tid]), default=0) >= seuil), default=0)

    def possible(self, tid, k, gen, voisins):
        """(oui, pourquoi pas, appris d'un voisin ?)"""
        l, g = LIG[k]; sait, bs, i = self.sait[tid], self.par[tid], self.info[tid]; loin = False
        chez = [o for o in voisins if k in self.sait[o] and max((b.s.get(k, 0) for b in self.par[o]), default=0) >= .5]
        if k in TE:
            t = TE[k]
            if tech.closed(FauxPeuple(sait), t): return False, "autre voie", False
            for p in tours_de(k):
                if p not in sait: return False, "tournant " + p, False
            if not (k in i["pret"] or k in self.vrai.get(tid, ()) or chez):
                if k in DUR or self.R.LOIN <= 0: return False, "le lieu", False
                loin = True
            if k in TIRES and not chez and not (h01(self.nom, k) < t.world and h01(self.nom, tid, k) < max(t.chance, .5)): return False, "le sort", False
            if k in TOURS: return all(p in sait for p in t.prereqs), "parents", "loin" if loin else bool(chez)
        elif not any(b.rec[9] for b in bs) and k != "lames": return False, "un village", False
        autre = [x for x in sait if CHOIX.get(x) and CHOIX.get(x) == CHOIX.get(k)]
        if autre and not (chez and gen[l] > g): return False, "l'autre style", False
        par = PERC.get(k)
        if chez: return (gen[l] >= g - 2 or bool(par), "trop loin", True)
        avant = [x for x in LIG if LIG[x][0] == l and 1 <= LIG[x][1] < g and x not in TIRES and x not in PERC and not (x in TE and TE[x].voie)]
        besoin = max((LIG[x][1] for x in avant), default=0)
        if not par and gen[l] < besoin: return False, "la generation d'avant", False
        if par:
            for b in bs:
                if all(gen[a] >= min(n, g if a == l else n) and b.M[a] >= self.R.CROISER for a, n in par): return True, "", "loin" if loin else False
            return False, "les parents", False
        if g >= 2 and not any(b.M[l] >= max(self.R.INVENTER, self.R.PART * faiseurs(b.rec, l)) for b in bs): return False, "des maitres", False
        return True, "", "loin" if loin else False

    def _nouveau(self, dt):
        for tid, bs in self.par.items():
            i = self.info.get(tid)
            if not i: continue
            sait = self.sait[tid]; ryt = self.rythme(tid); gen = {l: self.generation(tid, l) for l in KEYS}
            voisins = [o for o in set(i.get("voisins", ())) | (set(i.get("pays", ())) - {tid}) if o in self.par]
            cand = {}
            for k in LIG:
                if k in sait: continue
                ok, _why, chez = self.possible(tid, k, gen, voisins)
                if ok: cand[k] = chez
            if any(v != "loin" for v in cand.values()): cand = {k: v for k, v in cand.items() if v != "loin"}
            i["cand"] = cand; lies = {o for o in self._lies.get(tid, ()) if o in self.par}
            p = self.pousse.get(tid)
            if p and (p in sait and max(b.s.get(p, 0) for b in bs) >= self.R.LACHE or p not in sait and p not in cand): p = None
            if not p and cand:
                gout = tech.culture_of(FauxPeuple(sait, i["culture"], tid)).taste
                faim = any(b.rec[14] for b in bs)
                def note(k):
                    l = LIG[k][0]; v = -COUT[k] / 400 + h01(tid, l) * self.R.VOCATION + h01(tid, k) * .5
                    if k in TOURS: v += 3
                    if k in gout: v += 1.2
                    if k in PERC: v += .8
                    if faim and l in VIVRES: v += .8
                    if any(equipe(b.rec, l) for b in bs): v += .6
                    if l == "guerre" and tid in self.guerres: v += .8
                    if cand[k] == "loin": v -= 1.5
                    return v
                veut = [k for k in self.choix.get(tid, ()) if k in cand]
                p = veut[0] if veut else max(sorted(cand), key=note)
            self.pousse[tid] = p
            for k, chez in cand.items():
                e = self.eveil[tid]; loin = chez == "loin"; chez = chez is True
                f = (1.0 if k == p else 0.0) + self.R.SEUL + (self.R.INVITE if chez and any(k in self.sait[o] for o in lies) else 0)
                e[k] = e.get(k, 0) + dt * ryt * f * (1.4 if chez else self.R.LOIN if loin else 1) / (self.R.PREMIERS * COUT[k])
                if e[k] >= 1:
                    sait[k] = self.t; del e[k]; self._seme(tid, k); self._dire(tid, "premiers", k)
                    self.evts.append((self.t, tid, k, "voisin" if chez else "chez soi"))

    # --- ce que ca vaut -------------------------------------------------------------------
    def maitrise(self, tid, l):
        """La part des gens de cet art qui sont maitres."""
        n = m = 0
        for b in self.par.get(tid, ()): n += faiseurs(b.rec, l); m += b.M.get(l, 0)
        return min(1.0, m / n) if n else 0.0

    def rendu(self, tid, k):
        """Ce que rend un savoir : la part des gens, x 0,85 (debutants) a 1,15 (tous maitres)."""
        l, g = LIG[k]; m = self.maitrise(tid, l) if l in MAITRES else .5
        if g <= 1: m = max(m, .5)      # les gestes de toujours : un debutant les fait deja bien
        return self.part(tid, k) * (self.R.NOVICE + (self.R.MAITRE - self.R.NOVICE) * m)

    def part(self, tid, k):
        """La part des gens concernes du peuple qui s'en servent."""
        a = b_ = 0.0
        for b in self.par.get(tid, ()):
            n = concernes(b.rec, QUI[k]); a += n * b.s.get(k, 0.0); b_ += n
        return a / b_ if b_ else 0.0


class FauxPeuple:
    def __init__(self, sait, culture="", tid=0): self.knowledge, self.culture, self.id, self.is_player, self.minor, self.origin = set(sait), culture, tid, False, False, 0


_TOURS = {}


def tours_de(k):
    """Les grands tournants qu'il faut, de prerequis en prerequis (dans l'arbre d'aujourd'hui)."""
    if k not in _TOURS:
        vus, todo = set(), list(TE[k].prereqs)
        while todo:
            p = todo.pop()
            if p in vus: continue
            vus.add(p); todo += TE[p].prereqs if p in TOURS or LIG[p][0] == LIG[k][0] else ()
        _TOURS[k] = [p for p in vus if p in TOURS]
    return _TOURS[k]
