"""UN PEUPLE QUI S'ADAPTE, sans que personne choisisse (2026-12-26).

Le monde change autour de lui ; il ne voit que ce qui lui arrive, avec du retard ; ses gens
essaient, copient ce qui marche, et ceux qui vivent de l'ancien freinent. Pas de poudre, valeurs
provisoires. Lancer : essai_adaptation.py [recit|mesures]
"""
import math
import sys

import guerre_matieres
import monde as W
import schemas_guerre as G
from nature import Nature

W.PAS = 5


class NatureGuerre(Nature):
    def __init__(self):
        self.M = {m.id: m for m in guerre_matieres.MATIERES}
        self.P, self.PROC, self.PROC_PAR_GESTE = [], {}, {}
        self.S = G.SCHEMAS
        self.SCH = {s.id: s for s in self.S}
        self.PRI, self.F = G.PRINCIPES, G.FONCTIONS
        self.POUR = {"tuer_au_loin": "tuer de loin", "percer_l_armure": "percer l'armure", "arreter_les_cavaliers": "arrêter les cavaliers", "rompre_une_ligne": "rompre une ligne",
                     "tenir_un_mur": "tenir un lieu", "briser_un_mur": "prendre un lieu muré", "tirer_en_marche": "tirer en marche", "se_proteger": "se protéger", "se_vetir": "se couvrir le corps au combat", "marcher": "partir loin", "signaler": "se faire entendre", "effrayer": "effrayer", "feter": "fêter"}
        self.SERT, self.PAR_GESTE = {}, {}
        for s in self.S:
            for f in s.sert:
                self.SERT.setdefault(f, []).append(s)
        for pid, (phrase, gestes, cond) in self.PRI.items():
            for g, freq in gestes.items():
                self.PAR_GESTE.setdefault(g, []).append((pid, (phrase, freq, self._cond(cond))))


MILIEUX = {"les chasseurs": (("chasser",), 0.8), "les charpentiers": (("charpenter",), 0.4), "les forgerons": (("forger",), 0.3), "les éleveurs": (("elever", "tanner"), 2.0), "les maçons": (("macon", "potier", "miner"), 0.5),
           "les laboureurs": (("cultiver",), 9.0), "les tisserandes": (("tisser", "corder", "teindre"), 1.2), "les gens d'armes": (("se_battre", "assieger", "jouer_de_la_musique"), 0.6)}
MER = {"couler_un_navire", "marcher_en_mer"}
GUERRE = ("tuer_au_loin", "percer_l_armure", "arreter_les_cavaliers", "rompre_une_ligne", "se_proteger", "tenir_un_mur", "briser_un_mur")


class Adapter:
    """La societe, reduite a ce qu'il faut pour voir l'adaptation."""

    def __init__(self, evenements, fige=None):
        self.fige = fige  # temoin : a partir de cet an, ce peuple n'essaie plus rien et ne bouge plus
        self.evts = evenements  # [(an, phrase, changements de la situation, matieres perdues ou rendues)]

    def commencer(self, mo, p):
        p.etat.update(vrai=dict(G.ENNEMI), vu=dict(G.ENNEMI), depuis={}, causes={}, manque=set(), tous=0.9, guerriers=0.1, mots={}, dom={}, histo=[], mal={}, peine={}, effort={}, part_effort={}, dit={})
        for n, (g, k) in MILIEUX.items():
            p.milieux[n] = W.Milieu(n, g, k)

    def vivre(self, mo, p):
        e = p.etat
        for an, phrase, ctx, mats in self.evts:
            if mo.an - W.PAS < an <= mo.an:
                n = mo.dire(p, "monde", phrase, (), ("monde",))
                e["vrai"].update({k: v for k, v in ctx.items() if k in G.ENNEMI})
                e.update({k: v for k, v in ctx.items() if k not in G.ENNEMI})
                for k in ctx:
                    e["causes"][k] = n
                    e["depuis"][k] = mo.an
                for m, la in mats.items():
                    (e["manque"].discard if la else e["manque"].add)(m)
                    e["causes"]["matiere"] = n
                p.a_refaire = True
        # On ne voit que ce que l'on a vecu : la memoire des guerres dure une generation.
        k = 1 - math.exp(-W.PAS / 22)
        for c, v in e["vrai"].items():
            if isinstance(v, (int, float)):
                e["vu"][c] += (v - e["vu"][c]) * k
            elif mo.an - e["depuis"].get(c, -9999) >= 15:
                e["vu"][c] = v
        if p.a_refaire:
            mo._prix(p)
            for t in p.tenus.values():
                m = mo.mesurer(p, t.modele)
                t.sans = m is None  # on n'en refait plus : on use ce qui reste
                t.mes = m or t.mes
        for t in p.tenus.values():
            t.reste = getattr(t, "reste", 1.0) * (math.exp(-W.PAS / 12) if getattr(t, "sans", False) else 1.0)
            if not getattr(t, "sans", False):
                t.reste = 1.0
        self._peine(mo, p)
        for mi in p.milieux.values():
            mi.soucis = {f: e["mal"].get(f, 0.02) for f in mo.N.F if f not in MER and f in mo.N.SERT and any(set(s.metier) & set(mi.gestes) for s in mo.N.SERT[f])}
        self._etat(mo, p)

    def _peine(self, mo, p):
        """CE QUI FAIT MAL n'est pas ecrit : c'est ce que la situation demande, moins ce que
        l'on sait faire et ce que l'on y met. Resoudre un mal laisse voir le suivant."""
        e, v = p.etat, p.etat["vrai"]
        me, co, ar, ca = e.get("menace", 0.3), e.get("conquete", 0.1), v["armure"], v["cavaliers"]
        dem = {"tuer_au_loin": 0.5 * me, "percer_l_armure": me * ar / (1 + ar), "arreter_les_cavaliers": 1.4 * me * ca, "rompre_une_ligne": 0.5 * me, "se_proteger": 0.45 * me, "se_vetir": 0.35 * me, "tenir_un_mur": 0.6 * me,
               "briser_un_mur": co, "tirer_en_marche": 0.3 * co, "marcher": 0.5 * co}
        tot = 0.0
        for f, d in dem.items():
            val = max((max(0.0, mo.N.F[f][0](t.mes, v)) * (0.4 + 0.6 * t.maitrise) * getattr(t, "reste", 1.0) * t.part.get(f, 0) ** 0.5 for t in p.tenus.values() if f in mo.N.SCH[t.modele.schema].sert), default=0.0)
            if f == "arreter_les_cavaliers":
                val /= max(0.05, ca)
            c = 1 - math.exp(-100 * e["effort"].get(f, 0.004) * val / REF[f])
            e["peine"][f] = d * (1 - c)
            tot += d * (1 - c)
            # On s'en souvient une generation.
            e["mal"][f] = e["mal"].get(f, 0.02) + (d * (1 - c) - e["mal"].get(f, 0.02)) * (1 - math.exp(-W.PAS / 22))
        e["total"] = tot
        if self.fige is not None and mo.an > self.fige:
            return
        # L'effort glisse vers ce qui fait mal ; ce qui sert encore ne se lache pas d'un coup.
        s = sum(e["mal"].values())
        budget = min(0.16, 0.015 + 0.09 * s)
        need = {f: (e["mal"][f] + 0.35 * dem[f]) for f in dem}
        t2 = sum(need.values()) or 1.0
        for f in dem:
            old = e["effort"].get(f, 0.004)
            e["effort"][f] = old + (budget * need[f] / t2 - old) * (1 - math.exp(-W.PAS / 18))
            was = e["dit"].setdefault(f, e["effort"][f])
            if mo.an > 150 and (e["effort"][f] > 1.8 * was and e["effort"][f] > 0.008 or e["effort"][f] < 0.5 * was and was > 0.008):
                mo.dire(p, "effort", f"{'On travaille plus' if e['effort'][f] > was else 'On travaille moins'} pour {mo.N.POUR[f]} : {1000 * was:.0f} -> {1000 * e['effort'][f]:.0f} journées sur mille.", (self.cause_souci(mo, p, f),), ("effort", f))
                e["dit"][f] = e["effort"][f]

    def _etat(self, mo, p):
        """Qui se bat, qui pese : cela GLISSE vers ce que les armes en usage demandent."""
        e = p.etat
        prix = jours = poids = 0.0
        for f in GUERRE[:5]:
            b = mo.N.F[f][1](p, mo)
            for t in p.tenus.values():
                w = t.part.get(f, 0) * b
                if w and "cout" in t.mes:
                    s = G.societe(t.mes)
                    prix += w * s["prix_par_homme"]
                    jours += w * s["jours_pour_apprendre"]
                    poids += w
        if not poids:
            return
        prix, jours = prix / poids, jours / poids
        # Un homme du commun a environ 250 heures et 40 jours libres dans l'annee.
        but = 1 / (1 + (prix / 500) ** 1.3 + (jours / 160) ** 1.3)
        vite = W.PAS / (30 if but > e["tous"] else 45) * (1 - 0.6 * e["guerriers"] if but > e["tous"] else 1)
        e["tous"] += (but - e["tous"]) * min(1, vite)
        but2 = min(1, (1 - e["tous"]) * (0.5 + e.get("menace", 0.3)))
        e["guerriers"] += (but2 - e["guerriers"]) * W.PAS / 60
        e["histo"].append((mo.an, round(prix), round(jours), round(e["tous"], 2), round(e["guerriers"], 2)))
        top = max((t for t in p.tenus.values()), key=lambda t: sum(t.part.get(f, 0) for f in GUERRE[:4]) * (t.mes["cout"] + 3 * t.mes["apprentissage"]), default=None)
        for cle, haut, monte, descend in (("tous", 0.6, "Chaque maison sort son homme et son arme", "Les laboureurs ne partent plus en guerre : l'arme coûte trop, ou s'apprend trop longtemps"),
                                          ("guerriers", 0.4, "Ceux qui vivent de la guerre décident au conseil", "Les gens de guerre ne décident plus seuls")):
            was, now = e["mots"].get(cle, cle == "tous"), e[cle]
            if was and now < haut - 0.12 or not was and now > haut + 0.02:
                e["mots"][cle] = not was
                mo.dire(p, "societe", (monte if not was else descend) + f" (une arme : {prix:.0f} heures de travail, {jours:.0f} jours pour l'apprendre).", (top.fait if top else 0,), ("societe", cle))

    # --- ce que demande le moteur
    def regard(self, mo, p, mi):
        return 1.0

    def venu_d_ailleurs(self, mo, p):
        return {m.id: m.heures for m in mo.N.M.values() if m.id not in p.etat["manque"] and m.id not in p.etat["absent"]}

    def contexte(self, mo, p, f):
        return p.etat["vu"]

    def gout(self, mo, p, mi, f, mes, v):
        return v

    def seuil(self, mo, p, mi, f):
        return 0.02

    def essais(self, mo, p, mi):
        # Plus la situation fait mal, plus on essaie.
        if self.fige is not None and mo.an > self.fige:
            return 0.0
        return W.PAS * 0.9 * math.sqrt(mi.gens) * sum(mi.soucis.values())

    def cause_souci(self, mo, p, f):
        c = p.etat["causes"]
        return {"arreter_les_cavaliers": c.get("cavaliers", 0), "briser_un_mur": c.get("mur", 0), "percer_l_armure": c.get("armure", 0), "tuer_au_loin": c.get("armure", 0), "se_proteger": c.get("perce", 0), "tenir_un_mur": c.get("coup", 0)}.get(f, 0) or c.get("matiere", 0)

    def cause_geste(self, mo, p, g):
        return 0

    def valeur_commune(self, mo, p, f, t):
        return max(0.0, mo.N.F[f][0](t.mes, p.etat["vu"])) * (0.4 + 0.6 * t.maitrise) * getattr(t, "reste", 1.0)

    def frein(self, mo, p, f):
        """Ceux qui vivent de l'ancienne facon la defendent ; la peur les fait taire."""
        return max(0.25, 1.0 - 0.7 * p.etat["guerriers"] + 0.4 * mo.N.F[f][1](p, mo))

    def domine(self, mo, p, f, t):
        old = p.etat["dom"].get(f)
        p.etat["dom"][f] = t.nom
        if old and old != t.nom:
            mo.dire(p, "usage", f"Pour {mo.N.POUR.get(f, f)} : {t.nom} (avant : {old}).", (t.fait, self.cause_souci(mo, p, f)), ("usage", f))

    def apprendre(self, mo, p, t, use):
        pass

    def compte(self, t):
        return True

    def ensemble(self, mo):
        pass


REF = {"tuer_au_loin": 30, "percer_l_armure": 8, "arreter_les_cavaliers": 11, "rompre_une_ligne": 8, "se_proteger": 10, "se_vetir": 9, "tenir_un_mur": 20, "briser_un_mur": 12, "tirer_en_marche": 40, "marcher": 3}
CAPS = {"chaleur": 1250, "coulee": 50, "finesse": 2, "purete": 1, "precision": 2, "mesure": 1, "force": 0.35, "assemblage": 3, "entente": 200}
CAVALIERS = ("Des cavaliers viennent de la steppe.", {"cavaliers": 0.85, "menace": 0.6, "menace_cavaliers": 0.8, "perce": 1.6, "armure": 0.3}, {})
PAIX = ("Les cavaliers repartent.", {"cavaliers": 0.1, "menace": 0.25, "menace_cavaliers": 0.05, "perce": 1.2}, {})
MURS = ("Les voisins s'enferment derrière des murs de terre épais.", {"mur": "terre_damee", "mur_ep": 12.0, "mur_h": 11.0, "conquete": 0.6}, {})
FER = ("L'ennemi porte du fer.", {"armure": 2.0, "menace": 0.5}, {})
SANS = ("La route du métal est coupée.", {}, {m: False for m in ("cuivre", "bronze", "fer_doux", "acier", "acier_fin", "plomb")})
AVEC = ("Le métal revient.", {}, {m: True for m in ("cuivre", "bronze", "fer_doux", "acier", "acier_fin", "plomb")})


# Trois terres : ce qui n'y pousse pas n'y est pas.
TERRES = {"plaine": {"bambou", "teck", "palmier", "ebene", "coton", "soie", "obsidienne"}, "pays de bambou": {"if", "frene", "chene", "palmier", "ebene", "laine", "obsidienne"},
          "pays sans métal": {"cuivre", "bronze", "fer_doux", "acier", "acier_fin", "plomb", "bambou", "teck", "soie", "if"}}


def monde(evts, graine, fin=1500, terre="plaine", fige=None):
    p = W.Peuple("Our", {"plaine"}, 15, CAPS, {"absent": TERRES[terre], "menace": 0.25, "menace_cavaliers": 0.05, "conquete": 0.1, "surplus": 0.1})
    mo = W.Monde(N, Adapter([(an, *e) for an, e in evts], fige), [p], graine, debut=0)
    p.photos = {}
    while mo.an < fin:
        mo.pas()
        p.photos[mo.an] = {f: max(((t.part.get(f, 0), t.nom, t.modele.schema) for t in p.tenus.values()), default=(0, "", ""))[1:] for f in GUERRE}
        p.photos[mo.an] |= {"tous": p.etat["tous"], "peine": p.etat["total"], "effort": dict(p.etat["effort"])}
    return mo, p


N = NatureGuerre()


def une(job):
    """Une partie, dans un autre processus : seulement ce qui se compte."""
    evts, g, fin, terre, fige = job
    return monde(evts, g, fin, terre, fige)[1].photos


A = [(400, CAVALIERS), (650, PAIX), (700, MURS), (950, FER), (1150, SANS), (1350, AVEC)]


def mesures(n=16):
    import statistics as st
    from multiprocessing import Pool
    EV = {"cavaliers": CAVALIERS, "murs de terre épais": MURS, "ennemi en fer": FER, "métal coupé": SANS}
    H = {"cavaliers, puis murs": [(300, CAVALIERS), (600, PAIX), (700, MURS), (900, CAVALIERS)], "murs, puis cavaliers": [(300, MURS), (900, CAVALIERS)], "tout en 900": [(900, MURS), (900, CAVALIERS)]}
    jobs, cle = [], []
    for g in range(n):
        for k, ev in EV.items():
            jobs += [([(500, ev)], g, 800, "plaine", None), ([(500, ev)], g, 800, "plaine", 500)]
            cle += [(k, "vit", g), (k, "fige", g)]
        jobs += [([], g, 800, "plaine", None)] + [(h, g, 1200, "plaine", None) for h in H.values()] + [([(400, CAVALIERS), (700, MURS), (950, FER)], g, 1200, te, None) for te in TERRES]
        cle += [("rien", "vit", g)] + [("H", k, g) for k in H] + [("T", te, g) for te in TERRES]
    with Pool(6) as pool:
        R = dict(zip(cle, pool.map(une, jobs, chunksize=4)))
    print("1. CE QUI FAIT MAL, avant et apres (moyenne de", n, "mondes) : celui qui s'adapte / celui qui ne bouge plus")
    for k in EV:
        f = lambda m, a: st.mean(R[k, m, g][a]["peine"] for g in range(n))
        print(f"  {k:20s} avant {f('vit', 500):.2f} | +10 ans {f('vit', 510):.2f}/{f('fige', 510):.2f} | +50 {f('vit', 550):.2f}/{f('fige', 550):.2f} | +100 {f('vit', 600):.2f}/{f('fige', 600):.2f} | +300 {f('vit', 800):.2f}/{f('fige', 800):.2f}")
    print("2. CE QUI CHANGE 300 ans apres, contre le meme monde ou rien n'arrive")
    for k in EV:
        eff = {f: st.mean(R[k, "vit", g][800]["effort"][f] for g in range(n)) / st.mean(R["rien", "vit", g][800]["effort"][f] for g in range(n)) for f in GUERRE}
        obj = {f: sum(R[k, "vit", g][800][f][0] != R["rien", "vit", g][800][f][0] for g in range(n)) for f in GUERRE}
        pri = {f: sum(R[k, "vit", g][800][f][1] != R["rien", "vit", g][800][f][1] for g in range(n)) for f in GUERRE}
        print(f"  {k:20s} effort :", ", ".join(f"{N.POUR[f]} x{v:.1f}" for f, v in sorted(eff.items(), key=lambda x: -abs(math.log(x[1])))[:3]), "| autre objet :", ", ".join(f"{N.POUR[f]} {v}/{n} (principe {pri[f]})" for f, v in sorted(obj.items(), key=lambda x: -x[1])[:3]))
    print("3. LE CHEMIN COMPTE-T-IL ? la meme situation en 1200, par des histoires differentes")
    d = lambda a, b, i: round(100 * sum(a[1200][f][i] != b[1200][f][i] for f in GUERRE) / len(GUERRE))
    for k in list(H)[:2]:
        print(f"  {k} / tout en 900 : objets differents", round(st.mean(d(R['H', k, g], R['H', 'tout en 900', g], 0) for g in range(n))), "%, principes", round(st.mean(d(R['H', k, g], R['H', 'tout en 900', g], 1) for g in range(n))), "%")
    print("  le hasard seul (meme histoire, autre tirage) : objets", round(st.mean(d(R['H', 'tout en 900', g], R['H', 'tout en 900', (g + 1) % n], 0) for g in range(n))), "%, principes", round(st.mean(d(R['H', 'tout en 900', g], R['H', 'tout en 900', (g + 1) % n], 1) for g in range(n))), "%")
    print("4. TROIS TERRES, la meme histoire : ce qui domine le plus souvent, et dans combien de mondes")
    for te in TERRES:
        q = [R["T", te, g][1200] for g in range(n)]
        print("  " + te, "| tous se battent", round(st.mean(x["tous"] for x in q), 2), "|", "; ".join(f"{N.POUR[f]} : {(m := max(set(z), key=z.count))} ({z.count(m)})" for f in GUERRE if (z := [x[f][0] for x in q])))
    print("  terres differentes : principes", round(st.mean(d(R['T', 'plaine', g], R['T', 'pays sans métal', g], 1) for g in range(n))), "%")


N = NatureGuerre()
if __name__ == "__main__":
    if (sys.argv + ["recit"])[1] == "recit":
        mo, p = monde(A, int((sys.argv + ["", "3"])[2] or 3))
        for f in mo.faits:
            if f.genre in ("monde", "usage", "societe", "effort") and f.an > 150:
                print(f"{f.an:5d}  {'>>> ' if f.genre == 'monde' else '    '}{f.texte}  [ce qui fait mal : {p.photos[f.an]['peine']:.2f}]")
    else:
        mesures()
