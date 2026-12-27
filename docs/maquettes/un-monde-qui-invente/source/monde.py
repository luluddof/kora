"""LE MONDE QUI INVENTE, le moteur (prototype, 2026-12-26).

Un pas = PAS annees. Pour chaque peuple :
  1. ON REMARQUE    un geste de tous les jours montre un phenomene, ou change une
                    matiere, par accident. Celui qui le voit appartient a un MILIEU
                    (la forge, le temple, la mine...) : il y cherche une reponse a SES soucis.
  2. ON ESSAIE      un milieu qui a un souci part de ce qu'il connait et change UNE chose :
                    une dimension (refaire mieux), une matiere, un support, un organe pris
                    ailleurs (deriver), ou un principe neuf. Il garde ce qui vaut mieux ICI.
  3. ON S'EN SERT   les usages glissent vers ce qui vaut mieux ; un objet neuf est mal fait :
                    sans une niche ou il sert deja, on l'oublie.
  4. ON COPIE       le voisin voit l'objet, ou en entend seulement parler (l'idee sans l'objet).
  5. ON OUBLIE      ce que trop peu de gens font se perd.
Le hasard decide QUAND et QUI ; le lieu decide QUOI. Chaque fait garde ses causes.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from base import CAPS, Modele, cherche, cout_matieres

PAS = 20


@dataclass
class Fait:
    n: int
    an: int
    peuple: str
    genre: str  # vu, matiere, essai, mieux, derive, copie, perdu, societe, guerre
    texte: str
    causes: tuple = ()
    cle: tuple = ()


@dataclass
class Milieu:
    nom: str
    gestes: tuple  # ce que ces gens font de leurs mains
    gens: float = 0.0  # milliers
    moyens: float = 0.0  # part du surplus dont ils disposent
    secret: float = 0.0  # 0 : tout se dit ; 1 : rien ne sort
    soucis: dict = field(default_factory=dict)  # fonction -> poids
    juge: dict = field(default_factory=dict)  # ce qui compte pour lui : cout, eclat, danger, controle


@dataclass
class Tenu:
    """Un modele tel qu'un peuple le tient : bien ou mal fait, par qui, depuis quand."""
    modele: Modele
    mes: dict
    nom: str
    milieu: str
    an: int
    maitrise: float = 0.35  # 0,35 : les premiers sont mal faits ; 1 : on sait faire
    part: dict = field(default_factory=dict)  # fonction -> part des usages
    fait: int = 0


class Peuple:
    def __init__(self, nom, terres, pop, caps, etat, voisins=()):
        self.nom, self.terres, self.pop = nom, set(terres), pop
        self.caps = {k: 0.0 for k in CAPS} | caps
        self.etat = etat  # les grandeurs de la societe (societe.py)
        self.voisins = dict(voisins)  # nom -> facilite du contact 0..1
        self.vus: dict[str, int] = {}  # principe -> fait
        self.procedes: dict[str, int] = {}  # procede -> fait
        self.tenus: dict[tuple, Tenu] = {}
        self.milieux: dict[str, Milieu] = {}
        self.prix: dict[str, float] = {}
        self.a_refaire = True
        self.derniers: dict[str, int] = {}


class Monde:
    """nature : N avec .M (matieres), .P (procedes), .S (schemas), .PRI (principes),
    .F (fonction -> (valeur(mes, ctx), besoin(peuple, monde))) ; societe : le module
    qui fait vivre les peuples (milieux, contexte, grandeurs, lois)."""

    def __init__(self, nature, societe, peuples, graine=1, debut=-8000):
        self.N, self.soc, self.h = nature, societe, random.Random(graine)
        self.peuples = {p.nom: p for p in peuples}
        self.an, self.faits, self.effets = debut, [], {}
        for p in peuples:
            societe.commencer(self, p)

    # --- la memoire ------------------------------------------------------------
    def dire(self, p, genre, texte, causes=(), cle=()):
        f = Fait(len(self.faits) + 1, self.an, p.nom, genre, texte, tuple(dict.fromkeys(c for c in causes if c)), cle)
        self.faits.append(f)
        return f.n

    # --- un pas -----------------------------------------------------------------
    def pas(self):
        self.an += PAS
        for p in self.peuples.values():
            self.soc.vivre(self, p)
            if p.a_refaire:
                self._prix(p)
            self._remarquer(p)
            self._essayer(p)
            self._servir(p)
            self._oublier(p)
        self._copier()
        self.soc.ensemble(self)

    def courir(self, fin):
        while self.an < fin:
            self.pas()
        return self

    # --- la matiere ---------------------------------------------------------------
    def _prix(self, p):
        """Ce que coute chaque matiere ici, avec les gestes que l'on connait et ce
        que l'on fait venir."""
        known = [x for x in self.N.P if x.id in p.procedes]
        p.prix = cout_matieres(self.N.M, known, p.terres, p.caps)
        p.ici = set(p.prix)
        for m, c in self.soc.venu_d_ailleurs(self, p).items():
            p.prix[m] = min(p.prix.get(m, 1e18), c)
        p.a_refaire = False

    def a(self, p, sel):
        return [m for m in cherche(sel, self.N.M) if m in p.prix]

    # --- remarquer -----------------------------------------------------------------
    def _remarquer(self, p):
        for mi in p.milieux.values():
            if mi.gens <= 0:
                continue
            eye = self.soc.regard(self, p, mi)  # celui qui note, celui qui a le temps
            for g in mi.gestes:
                # Un phenomene.
                for pid, (_, freq, cond) in self.N.PAR_GESTE.get(g, ()):
                    if pid in p.vus or not cond(self, p):
                        continue
                    if self.h.random() < 1.0 - math.exp(-freq * mi.gens * PAS * eye):
                        p.vus[pid] = self.dire(p, "vu", f"{self.N.PRI[pid][0]} ({mi.nom}).", self._d_ou(p, g), ("vu", pid))
                        p.derniers["vu:" + pid] = self.an
                # Une matiere neuve.
                for x in self.N.PROC_PAR_GESTE.get(g, ()):
                    if x.id in p.procedes or any(p.caps.get(k, 0) < v for k, v in x.demande.items()) or not all(self.a(p, s) for s, _k in x.entree):
                        continue
                    if self.h.random() < 1.0 - math.exp(-self.N.FREQ_PROC * mi.gens * PAS * eye):
                        self._savoir_faire(p, x, mi, g)

    def _savoir_faire(self, p, x, mi, g, causes=None):
        neuf = x.sortie not in p.prix
        m = self.N.M[x.sortie]
        p.procedes[x.id] = self.dire(p, "matiere", f"{x.signe or x.geste} : {m.nom} ({mi.nom if mi else 'les gens'}).", causes if causes is not None else self._d_ou(p, g, x), ("proc", x.id)) if neuf else -1
        p.a_refaire = True

    def _d_ou(self, p, g, x=None):
        """Les causes d'une remarque : d'ou viennent le geste et les matieres."""
        out = [self.soc.cause_geste(self, p, g)]
        if x is not None:
            for sel, _k in x.entree:
                for m in self.a(p, sel)[:3]:
                    out += [n for pid, n in p.procedes.items() if n > 0 and self.N.PROC[pid].sortie == m]
        return out

    # --- essayer ----------------------------------------------------------------------
    def valeur(self, p, mi, f, mes, maitrise=1.0):
        """Ce que vaut un objet pour ce milieu, ici, pour cet usage : ce qu'il fait,
        contre ce qu'il coute, selon ce que ces gens regardent."""
        v = self.N.F[f][0](mes, self.soc.contexte(self, p, f))
        if v <= 0:
            return 0.0
        return self.soc.gout(self, p, mi, f, mes, v * (0.4 + 0.6 * maitrise))

    def mesurer(self, p, mod):
        s = self.N.SCH[mod.schema]
        if any(m and m not in p.prix for m in mod.choix.values()):
            return None
        dims = {k: v[mod.dims[k]] for k, v in s.dims.items()}
        try:
            mes = s.mesures(mod.choix, dims, mod.variantes, p.caps, self.N.M)
        except (ZeroDivisionError, OverflowError, ValueError):
            return None
        if mes is None:
            return None
        poids = mes.get("poids", 1.0)
        mes = dict(mes)
        mes["cout"] = mes.get("cout", 1.0) + poids * sum(p.prix[m] for m in mod.choix.values() if m) / max(1, len([m for m in mod.choix.values() if m]))
        return mes

    def _voisin(self, p, mod):
        """UN changement, un seul : c'est ainsi que l'on invente."""
        s = self.N.SCH[mod.schema]
        new = Modele(mod.schema, dict(mod.choix), dict(mod.dims), dict(mod.variantes), (mod.n,))
        r = self.h.random()
        if r < 0.55 and s.dims:
            k = self.h.choice(sorted(s.dims))
            new.dims[k] = max(0, min(len(s.dims[k]) - 1, new.dims[k] + self.h.choice((-1, 1, 1))))
            how = "mieux"
        elif r < 0.85 or not s.variantes:
            pl = self.h.choice(s.places)
            got = self.places(p, pl)
            if not got:
                return None, ""
            new.choix[pl.nom] = self.h.choice(got)
            how = "derive"
        else:
            k = self.h.choice(sorted(s.variantes))
            new.variantes[k] = self.h.choice(s.variantes[k])
            how = "derive"
        return (new, how) if new.cle() != mod.cle() else (None, "")

    def places(self, p, pl):
        out = [m for m in p.prix if self.N.M[m].famille in pl.familles and (pl.test is None or pl.test(self.N.M[m].props))]
        return sorted(out) + ([""] if pl.vide else [])

    def _neuf(self, p, s):
        """Un premier objet sur un principe qu'on vient de voir : au plus simple."""
        choix = {}
        for pl in s.places:
            got = self.places(p, pl)
            if not got:
                return None
            got.sort(key=lambda m: p.prix.get(m, 0.0))
            choix[pl.nom] = got[min(len(got) - 1, int(abs(self.h.gauss(0, 1.2))))]
        dims = {k: min(len(v) - 1, int(abs(self.h.gauss(0, 1.3)))) for k, v in s.dims.items()}
        return Modele(s.id, choix, dims, {k: self.h.choice(v) for k, v in s.variantes.items()})

    def _essayer(self, p):
        for mi in p.milieux.values():
            if mi.gens <= 0 or not mi.soucis:
                continue
            tries = self.soc.essais(self, p, mi)
            n = int(tries) + (self.h.random() < tries % 1)
            fs, ws = zip(*sorted(mi.soucis.items()))
            for _ in range(n):
                f = self.h.choices(fs, ws)[0]
                self._un_essai(p, mi, f)

    def _un_essai(self, p, mi, f):
        mine = [t for t in p.tenus.values() if f in self.N.SCH[t.modele.schema].sert]
        fresh = [s for s in self.N.SERT.get(f, ()) if s.principe in p.vus and not any(t.modele.schema == s.id for t in mine)
                 and (set(s.metier) & set(mi.gestes) or self.h.random() < 0.15)]
        if fresh and (not mine or self.h.random() < 0.4):
            s = self.h.choice(fresh)
            mod, how, src = self._neuf(p, s), "neuf", None
        elif mine:
            src = self.h.choices(mine, [0.05 + t.part.get(f, 0.0) + 0.5 * (t.milieu == mi.nom) for t in mine])[0]
            mod, how = self._voisin(p, src.modele)
        else:
            return
        if mod is None or mod.cle() in p.tenus:
            return
        mes = self.mesurer(p, mod)
        if mes is None:
            return
        best = max((self.valeur(p, mi, f, t.mes, t.maitrise) for t in mine), default=0.0)
        skill = 0.35 if how == "neuf" else max(0.35, src.maitrise * (0.95 if how == "mieux" else 0.75))
        v = self.valeur(p, mi, f, mes, skill)
        # Une chose toute neuve n'a pas a etre la meilleure : il lui faut UNE niche.
        if v <= (0.25 if how == "neuf" else 1.04) * best or v < self.soc.seuil(self, p, mi, f):
            return
        self.adopter(p, mi, f, mod, mes, how, src, skill)

    def adopter(self, p, mi, f, mod, mes, how, src, skill, causes=()):
        s = self.N.SCH[mod.schema]
        name = s.nom(mod.choix, {k: v[mod.dims[k]] for k, v in s.dims.items()}, mod.variantes, mes, self.N.M)
        mod.n = len(self.faits) + 1
        # Ce qui ressemble a son parent ne fait pas un fait : l'histoire retient les seuils.
        big = src is None or name != src.nom
        why = list(causes) + [p.vus.get(s.principe, 0), src.fait if src else 0, self.soc.cause_souci(self, p, f)]
        why += [n for m in mod.choix.values() if m for pid, n in p.procedes.items() if n > 0 and self.N.PROC[pid].sortie == m][:2]
        t = Tenu(mod, mes, name, mi.nom, self.an, skill, {f: 0.02}, src.fait if src else 0)
        if big:
            t.fait = self.dire(p, how, f"{name}, pour {self.N.POUR.get(f, f)} ({mi.nom}).", why, ("objet", mod.schema, name, f))
        if src is not None and not big:
            # Refaire mieux remplace.
            t.part, t.milieu = dict(src.part), src.milieu
            p.tenus.pop(src.modele.cle(), None)
        p.tenus[mod.cle()] = t
        return t

    # --- s'en servir ----------------------------------------------------------------------
    def _servir(self, p):
        for f in self.N.F:
            mine = [t for t in p.tenus.values() if f in self.N.SCH[t.modele.schema].sert]
            if not mine:
                continue
            vals = [self.soc.valeur_commune(self, p, f, t) for t in mine]
            top = max(vals)
            if top <= 0:
                for t in mine:
                    t.part.pop(f, None)
                continue
            tot, news = 0.0, []
            for t, v in zip(mine, vals):
                w = (t.part.get(f, 0.0) + 0.0005 * PAS) * math.exp(0.11 * PAS * self.soc.frein(self, p, f) * (v / top - 1.0))
                news.append(w)
                tot += w
            for t, w in zip(mine, news):
                old = t.part.get(f, 0.0)
                t.part[f] = w / tot
                if old < 0.5 <= t.part[f] and t.fait and len(mine) > 1:
                    self.soc.domine(self, p, f, t)
        for t in p.tenus.values():
            use = max(t.part.values(), default=0.0)
            t.maitrise = min(1.0, t.maitrise + 0.10 * use * (1.0 - t.maitrise) * PAS / 10)
            self.soc.apprendre(self, p, t, use)

    def _oublier(self, p):
        for k, t in list(p.tenus.items()):
            use = max(t.part.values(), default=0.0)
            if use < 0.015 and self.an - t.an > 60 and self.h.random() < 1.0 - math.exp(-0.015 * PAS):
                del p.tenus[k]
                if t.fait and self.soc.compte(t):
                    self.dire(p, "perdu", f"Plus personne ne fait : {t.nom}.", (t.fait,), ("perdu", t.nom))

    # --- copier -----------------------------------------------------------------------------
    def _d_ici(self, p, s, mod, mes, f):
        """On copie la forme, pas le bois du voisin : ce qui vient de loin ne reste que s'il vaut nettement mieux."""
        for pl in s.places:
            m = mod.choix.get(pl.nom)
            if not m or m in p.ici:
                continue
            fam = self.N.M[m].famille
            got = sorted((x for x in self.places(p, pl) if x in p.ici), key=lambda x: (self.N.M[x].famille != fam, p.prix[x], x))[:3]
            v = 1.15 * self.valeur(p, None, f, mes, 0.6) if mes else 0.0
            for x in got:
                new = Modele(mod.schema, dict(mod.choix, **{pl.nom: x}), dict(mod.dims), dict(mod.variantes), mod.parents)
                q = self.mesurer(p, new)
                if q is not None and self.valeur(p, None, f, q, 0.6) > v:
                    mod, mes, v = new, q, self.valeur(p, None, f, q, 0.6)
        return mod, mes

    def _copier(self):
        for p in self.peuples.values():
            for nom, ease in p.voisins.items():
                o = self.peuples[nom]
                for pid, n in o.vus.items():
                    if pid not in p.vus and self.h.random() < 0.05 * ease * PAS / 20 * self.soc.ouvert(self, o, p, pid):
                        p.vus[pid] = self.dire(p, "vu", f"Des gens de {o.nom} en parlent : {self.N.PRI[pid][0][:1].lower() + self.N.PRI[pid][0][1:]}.", (n,), ("vu", pid))
                for pid, n in o.procedes.items():
                    x = self.N.PROC[pid]
                    if pid not in p.procedes and all(p.caps.get(k, 0) >= v for k, v in x.demande.items()) and all(self.a(p, s) for s, _k in x.entree) \
                            and self.h.random() < 0.06 * ease * PAS / 20 * self.soc.ouvert(self, o, p, pid):
                        self._savoir_faire(p, x, None, "", (n,) if n > 0 else ())
                for t in list(o.tenus.values()):
                    if max(t.part.values(), default=0) < 0.15 or t.modele.cle() in p.tenus or self.h.random() > 0.10 * PAS / 20 * ease * self.soc.ouvert(self, o, p, t.milieu):
                        continue
                    s = self.N.SCH[t.modele.schema]
                    if s.principe not in p.vus:
                        p.vus[s.principe] = self.dire(p, "vu", f"On a vu chez {o.nom} : {t.nom}.", (t.fait,), ("vu", s.principe))
                    mod = Modele(t.modele.schema, dict(t.modele.choix), dict(t.modele.dims), dict(t.modele.variantes), (t.modele.n,))
                    for pl in s.places:  # ce qui manque ici se remplace par ce qu'on a
                        if mod.choix.get(pl.nom) and mod.choix[pl.nom] not in p.prix:
                            got = [m for m in self.places(p, pl) if m]
                            if not got:
                                mod = None
                                break
                            mod.choix[pl.nom] = min(got, key=lambda m: p.prix[m])
                    mes = self.mesurer(p, mod) if mod is not None else None
                    f = max(t.part, key=t.part.get)
                    if mod is not None:
                        mod, mes = self._d_ici(p, s, mod, mes, f)
                    if mes is None or mod.cle() in p.tenus:
                        continue
                    mi = self.soc.qui_copie(self, p, s, f)
                    if mi is None:
                        continue
                    best = max((self.soc.valeur_commune(self, p, f, u) for u in p.tenus.values() if f in self.N.SCH[u.modele.schema].sert), default=0.0)
                    if self.valeur(p, mi, f, mes, 0.6) > 0.6 * best:
                        self.adopter(p, mi, f, mod, mes, "copie", None, 0.5, (t.fait,))


def causes(monde, n, prof=6, vu=None):
    """L'arbre des causes d'un fait."""
    f = monde.faits[n - 1]
    vu = vu if vu is not None else set()
    vu.add(n)
    return (f, [causes(monde, c, prof - 1, vu) for c in f.causes if c not in vu] if prof > 0 else [])
