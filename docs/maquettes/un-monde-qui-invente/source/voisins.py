"""SIX PEUPLES QUI S'ADAPTENT LES UNS AUX AUTRES (2026-12-27). Aucun evenement n'est ecrit : la situation de
chacun, c'est ce que ses voisins savent faire. Sans poudre, valeurs provisoires.
Lancer : voisins.py recit [graine] | mesures [sans_chevaux|sans_metal|normal] """
import math
import statistics as st
import sys

import essai_adaptation as E
import monde as W
import schemas_guerre as G

METAUX = {"cuivre", "bronze", "fer_doux", "acier", "acier_fin", "plomb"}
# nom : (terrain, pluie, chaud, betes, ce qui n'y est pas, combien de gens la terre porte, voisins)
PAYS = {
    "Steppe": ("steppe", .1, .3, ("cheval", "boeuf"), {"bambou", "teck", "palmier", "ebene", "osier", "coton", "soie", "if", "chene", "acier_fin", "calcaire"}, 12, {"Plaine": .8, "Montagne": .3, "Desert": .5}),
    "Plaine": ("plaine", .4, .3, ("boeuf", "cheval"), {"bambou", "teck", "palmier", "ebene", "coton", "soie", "obsidienne"}, 40, {"Steppe": .8, "Montagne": .5, "Iles": .4}),
    "Montagne": ("montagne", .4, .1, ("boeuf",), {"bambou", "teck", "palmier", "ebene", "coton", "soie", "terre_damee"}, 10, {"Plaine": .5, "Steppe": .3, "Desert": .2}),
    "Desert": ("desert", .02, .9, ("chameau",), {"bambou", "teck", "ebene", "pin", "chene", "if", "frene", "bouleau", "soie", "acier_fin", "chanvre"}, 12, {"Steppe": .5, "Montagne": .2, "Jungle": .3}),
    "Jungle": ("jungle", .9, .9, ("elephant",), {"pin", "chene", "if", "frene", "bouleau", "laine", "calcaire"} | METAUX, 18, {"Desert": .3, "Iles": .5}),
    "Iles": ("ile", .7, .5, (), {"if", "chene", "frene", "fer_doux", "acier", "acier_fin", "obsidienne", "granit"}, 14, {"Plaine": .4, "Jungle": .5}),
}


class Monde(W.Monde):
    def mesurer(self, p, mod):
        b = mod.variantes.get("bete")
        return None if b and b not in p.etat["betes"] else super().mesurer(p, mod)


class Voisins(E.Adapter):
    """La situation vient des voisins. Le nombre d'essais suit les gens et les contacts."""

    def __init__(self, k=4.0):
        super().__init__([])
        self.k = k

    def commencer(self, mo, p):
        super().commencer(mo, p)
        e = p.etat
        e["vrai"].update(e["sol"])
        e["vu"].update(e["sol"])
        e.update(cov={}, signes={})

    def vivre(self, mo, p):
        e = p.etat
        if mo.an > 60:
            self._voisins(mo, p)
        super().vivre(mo, p)
        K = PAYS[p.nom][5]
        p.pop += p.pop * W.PAS * (0.004 * (1 - p.pop / K) - 0.0012 * e["total"])
        for mi in p.milieux.values():
            mi.gens = E.MILIEUX[mi.nom][1] * p.pop / 15

    @staticmethod
    def tete(p, f, cle=None):
        """L'objet qui domine un usage (avec une mesure donnee)."""
        return max((t for t in p.tenus.values() if t.part.get(f) and (cle is None or cle in t.mes)), key=lambda t: t.part[f], default=None)

    @staticmethod
    def force(p, fs):
        c = p.etat["cov"]
        return p.pop ** 0.6 * (0.1 + sum(c.get(f, 0) for f in fs) / len(fs))

    def _voisins(self, mo, p):
        e, S = p.etat, []
        for nom, ease in self.face(p).items():
            o = mo.peuples[nom]
            eo, d = o.etat, {}
            plein = lambda f: min(1.0, eo["effort"].get(f, 0.004) / 0.012)  # l'ont-ils tous, ou quelques-uns ?
            a, w, m, b = self.tete(o, "se_proteger", "pare"), self.tete(o, "percer_l_armure", "perce") or self.tete(o, "rompre_une_ligne", "perce"), self.tete(o, "tenir_un_mur", "tient"), self.tete(o, "briser_un_mur")
            h = self.tete(o, "se_vetir", "pare")  # le bouclier ET ce que l'on porte sur soi
            pb = a.mes["pare"] * min(1, a.mes["couvre"] / 0.6) * plein("se_proteger") if a else 0
            ph = h.mes["pare"] * min(1, h.mes["couvre"] / 0.6) * plein("se_vetir") if h else 0
            d["armure"] = 0.1 + max(pb, ph) + 0.4 * min(pb, ph), h if ph > pb else a
            d["perce"] = 0.5 + (w.mes["perce"] * 0.6 * plein("percer_l_armure") if w else 0), w
            cav = [t for t in o.tenus.values() if t.modele.schema in ("monte", "char") and t.modele.variantes["bete"] != "boeuf"]
            part = max((sum(t.part.get(f, 0) for t in cav) for f in ("rompre_une_ligne", "tirer_en_marche")), default=0)
            d["cavaliers"] = part * 0.95, max(cav, key=lambda t: sum(t.part.values()), default=None)
            d["coup"] = max(40.0, min(4000.0, (b.mes.get("mur") or 0) if b else 0)), b
            if m and m.part["tenir_un_mur"] > 0.2:
                d["mur"] = (m.modele.choix.get("face") or m.modele.choix.get("pieux") or "terre_damee", m.mes["epaisseur"], m.mes["hauteur"]), m
            else:
                d["mur"] = ("pin", 0.3, 2.0), None
            r = lambda x, y: 1 / (1 + (y / max(1e-6, x)) ** 2)
            vient = ease * r(self.force(o, ("tuer_au_loin", "rompre_une_ligne", "percer_l_armure", "marcher", "briser_un_mur")), self.force(p, ("tuer_au_loin", "arreter_les_cavaliers", "se_proteger", "tenir_un_mur", "percer_l_armure")))
            va = ease * r(self.force(p, ("tuer_au_loin", "rompre_une_ligne", "percer_l_armure", "marcher", "briser_un_mur")), self.force(o, ("tuer_au_loin", "arreter_les_cavaliers", "se_proteger", "tenir_un_mur", "percer_l_armure")))
            S.append((vient, va, o, d))
        tot = sum(s[0] for s in S) or 1e-6
        tv = sum(s[1] for s in S) or 1e-6
        for c in ("armure", "perce", "cavaliers", "coup"):
            e["vrai"][c] = sum(s[0] * s[3][c][0] for s in S) / tot
            o = max(S, key=lambda s: s[0] * s[3][c][0])
            n = o[3][c][1].fait if o[3][c][1] else 0
            if n:
                e["causes"][c] = n
            self._signe(mo, p, c, e["vrai"][c], o[2], n)
        o = max(S, key=lambda s: s[1])  # on regarde le mur que l'on peut esperer prendre
        old = e["vrai"]["mur"]
        e["vrai"]["mur"], e["vrai"]["mur_ep"], e["vrai"]["mur_h"] = o[3]["mur"][0]
        if e["vrai"]["mur"] != old:
            e["depuis"]["mur"] = mo.an
        n = o[3]["mur"][1].fait if o[3]["mur"][1] else 0
        if n:
            e["causes"]["mur"] = n
        self._signe(mo, p, "mur", e["vrai"]["mur_h"] * e["vrai"]["mur_ep"], o[2], n)
        o = max(S, key=lambda s: s[0])[2]  # celui qui pese le plus, et l'arme dont il se sert le mieux
        t = max((x for f in ("tuer_au_loin", "rompre_une_ligne", "percer_l_armure", "briser_un_mur") for x in [self.tete(o, f)] if x), key=lambda x: max(x.part.get(f, 0) * o.etat["cov"].get(f, 0) for f in x.part), default=None)
        e["pire"] = (o.nom, t.nom if t else "", t.fait if t else 0)
        e["menace"] = min(1.0, 0.1 + 0.75 * sum(s[0] for s in S))
        e["conquete"] = min(0.8, 0.45 * tv + 0.25 * max(0, self.plein(p) - 0.6))

    @staticmethod
    def face(p):
        """Ceux que l'on peut avoir en face de soi."""
        return p.voisins

    def plein(self, p):
        """La part de ce que la terre peut porter."""
        return p.pop / PAYS[p.nom][5]

    SEUILS = {"armure": (0.9, 0.5, "Les gens de {} ont une armure que nos coups ne passent plus"), "perce": (2.6, 1.6, "Les armes de {} passent nos protections"), "cavaliers": (0.35, 0.15, "Ceux de {} viennent montés"),
              "coup": (300, 100, "Ceux de {} savent casser un mur"), "mur": (30, 12, "Ceux de {} dorment derrière un grand mur")}

    def _signe(self, mo, p, c, v, o, n):
        haut, bas, mot = self.SEUILS[c]
        was = p.etat["signes"].get(c, False)
        if v > haut and not was:
            p.etat["signes"][c] = True
            if o is not p:
                p.etat["causes"][c] = mo.dire(p, "monde", mot.format(o.nom) + ".", (n,), ("signe", c))
        elif v < bas and was:
            p.etat["signes"][c] = False

    def _peine(self, mo, p):
        super()._peine(mo, p)
        e, v = p.etat, p.etat["vrai"]
        for f in e["effort"]:
            # Tout ce qui sert compte, chacun pour sa part : un pays qui passe d'un mur a l'autre n'est pas sans mur.
            L = [(t.part[f], max(0.0, mo.N.F[f][0](t.mes, v)) * (0.4 + 0.6 * t.maitrise) * getattr(t, "reste", 1.0)) for t in p.tenus.values() if t.part.get(f, 0) > 0]
            tot = sum(a for a, _x in L)
            val = sum(a * x for a, x in L) / tot * min(1.0, tot) ** 0.5 if tot > 0 else 0.0
            if f == "arreter_les_cavaliers":
                val /= max(0.05, v["cavaliers"])
            e["cov"][f] = 1 - math.exp(-100 * e["effort"][f] * val / E.REF[f])

    def essais(self, mo, p, mi):
        return self.k * super().essais(mo, p, mi) * (0.5 + sum(p.voisins.values()) / 1.5)

    def ouvert(self, mo, o, p, quoi):
        return 1.0

    def qui_copie(self, mo, p, s, f):
        return max((m for m in p.milieux.values() if set(m.gestes) & set(s.metier)), key=lambda m: m.gens, default=None)


def monde(graine, fin=1200, variante="normal", k=4.0, debut=0):
    ps = []
    for nom, (ter, pl, ch, betes, absent, K, vois) in PAYS.items():
        betes = () if variante == "sans_chevaux" else betes
        absent = set(absent) | (METAUX if variante == "sans_metal" else set())
        ps.append(W.Peuple(nom, {nom}, K * 0.6, E.CAPS, {"absent": absent, "betes": betes, "sol": {"terrain": ter, "pluie": pl, "chaud": ch}, "menace": .2, "conquete": .1}, vois))
    mo = Monde(E.N, Voisins(k), ps, graine, debut=debut)
    mo.suite = []
    while mo.an < fin:
        mo.pas()
        if mo.an % 100 == 0:
            mo.suite.append((mo.an, {n: {"dom": {f: (t.modele.schema, t.nom) for f in E.GUERRE if (t := Voisins.tete(q, f))}, "effort": dict(q.etat["effort"]), "vrai": dict(q.etat["vrai"]), "menace": q.etat["menace"], "peine": q.etat["total"], "tous": q.etat["tous"], "pop": q.pop} for n, q in mo.peuples.items()}))
    return mo


def une(a):
    return monde(*a).suite


if __name__ == "__main__":
    if sys.argv[1] == "recit":
        mo = monde(int((sys.argv + ["1"])[2]))
        for f in mo.faits:
            if f.genre in ("monde", "usage", "societe", "copie", "effort") and f.an > 80 and (len(sys.argv) < 4 or f.peuple in sys.argv[3]):
                c = [mo.faits[x - 1] for x in f.causes]
                print(f"{f.an:5d} {f.peuple:9s} {f.genre:8s} {f.texte}" + (f"   <- {c[0].peuple} {c[0].an} : {c[0].texte}" if c and c[0].peuple != f.peuple else ""))
        for an, s in mo.suite[::3]:
            print(an, {n: (round(q["pop"]), round(q["menace"], 2), round(q["peine"], 2), "arm %.1f per %.1f cav %.2f mur %s %.0fx%.0f" % (q["vrai"]["armure"], q["vrai"]["perce"], q["vrai"]["cavaliers"], q["vrai"]["mur"], q["vrai"]["mur_h"], q["vrai"]["mur_ep"])) for n, q in s.items()})
    else:
        from multiprocessing import Pool
        n, V = 6, ("normal", "sans_chevaux", "sans_metal")
        with Pool(6) as pool:
            z = pool.map(une, [(g, 1000, v) for v in V for g in range(n)], chunksize=1)
        R = {v: [dict(x) for x in z[i * n:(i + 1) * n]] for i, v in enumerate(V)}
        L = list(PAYS)
        d = lambda a, b, i=0: 100 * sum(a["dom"].get(f, ("", ""))[i] != b["dom"].get(f, ("", ""))[i] for f in E.GUERRE) / 7
        X = [x[1000] for x in R["normal"]]
        for i, mot in ((0, "facons de faire"), (1, "objets")):
            print(f"{mot} : meme terre, autre tirage {st.mean(d(X[a][l], X[b][l], i) for l in L for a in range(n) for b in range(a)):.0f} % | autre terre, meme monde {st.mean(d(x[l], x[m], i) for x in X for l in L for m in L if l < m):.0f} %")
        for v in V:
            print(v)
            for an in (100, 300, 500, 700, 1000):
                q = [x[an][l] for x in R[v] for l in L]
                print(f"   an {an:4d} armure d'en face {st.mean(y['vrai']['armure'] for y in q):.2f} | perce {st.mean(y['vrai']['perce'] for y in q):.2f} | cavaliers {st.mean(y['vrai']['cavaliers'] for y in q):.2f} | effort contre eux {1000 * st.mean(y['effort']['arreter_les_cavaliers'] for y in q):.1f} pour mille | tous se battent {st.mean(y['tous'] for y in q):.2f} | fait mal {st.mean(y['peine'] for y in q):.2f}")
        for l in L:
            print(f"{l:9s}", {f: (max(set(k := [x[l]['dom'].get(f, ('', '-'))[1] for x in X]), key=k.count), k.count(max(set(k), key=k.count))) for f in ("tuer_au_loin", "percer_l_armure", "se_proteger", "tenir_un_mur", "briser_un_mur")}, "| cavaliers en face par monde", [round(x[l]["vrai"]["cavaliers"], 1) for x in X])
