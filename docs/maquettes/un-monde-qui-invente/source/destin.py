"""LE DESTIN DES PEUPLES (2026-12-27). Ce que les objets changent au sort des gens : la terre que l'on prend ou que l'on
perd, les pouvoirs qui tombent, la terre qui s'use, les metiers qui naissent et ceux qui disparaissent, les objets que l'on
accuse. Rien n'est ecrit d'avance : tout vient des nombres de la situation, et du tirage. Personne ne choisit."""
import math

import essai_adaptation as E
import monde as W

ATT = ("tuer_au_loin", "rompre_une_ligne", "percer_l_armure", "marcher", "briser_un_mur")
DEF = ("tuer_au_loin", "arreter_les_cavaliers", "se_proteger", "tenir_un_mur", "percer_l_armure")
# Un usage qui occupe des gens toute l'annee, avec un objet trop cher ou trop long a apprendre pour une maison, fait un metier.
NES = {"moudre": "les meuniers", "copier_les_signes": "les copistes", "garder_les_signes": "les scribes", "passer_la_mer": "les marins", "scier": "les scieurs", "envoyer_un_message": "les messagers", "mesurer_le_temps": "les gens de l'heure", "voir_petit": "les tailleurs de verre",
       "monter_l_eau": "les gardes de l'eau", "porter_sur_terre": "les convoyeurs", "porter_sur_l_eau": "les bateliers", "briser_un_mur": "les gens des machines", "tirer_en_marche": "les tireurs légers", "filer": "les fileurs", "faire_tourner": "les gens de la roue", "avoir_un_feu_fort": "les maîtres du four",
       "tuer_au_loin": "les tireurs", "rompre_une_ligne": "les gens de choc"}
# D'ou vient la colere : (quand ce nombre monte, quand il baisse), et le fait de societe qui en parle.
COLERE = {"cout_partir": ("on ne peut plus partir sans tout perdre", "", "hierarchie"), "outil_par_tete": ("de bons outils que tous n'ont pas", "", "urbain_"), "terre_par_bouche": ("", "la terre nourrit plus, et quelques-uns la gardent", "hierarchie"),
          "alea_recolte": ("les récoltes sont moins sûres", "", ""), "conseil": ("", "le chef n'écoute plus personne", "conseil"), "nombre_decide": ("", "peu d'hommes suffisent à se battre, on n'a plus besoin de tous", "part_armee_"),
          "aise": ("", "les gens vivent moins bien", ""), "l_colere": ("RANCUNE", "", "dernier_malheur")}
ARMEE = ("briser_un_mur", "tirer_en_marche", "tuer_au_loin", "rompre_une_ligne")


def log1(x):
    return math.log1p(max(0.0, x))


class Destin:
    def naitre(self, p):
        p.etat.update(ordre=1.0, sous={}, prise={}, tribut=0.0, fertile=1.0, fert_avant=1.0, serre=0.0, colere=0.0, gout={}, nes={}, tombe=-999, mer=0.0, chutes=0, recents=[], memo=[], perce={})

    # --- la mer rapproche ceux qui savent la passer ------------------------------------------------------------
    def lien(self, p, o, ease):
        return ease * (1 + 1.5 * min(p.etat["mer"], o.etat["mer"]))

    @staticmethod
    def montes(o):
        """La part des gens d'armes qui viennent sur une bete (ou un char)."""
        L = [t for t in o.tenus.values() if t.modele.schema in ("monte", "char") and t.modele.variantes["bete"] != "boeuf"]
        return min(1.0, max((sum(t.part.get(f, 0) for t in L) for f in ("rompre_une_ligne", "tirer_en_marche")), default=0.0))

    # Une arme ne compte que contre ce qu'elle vise : un belier ne sert a rien devant un village sans mur.
    CONTRE = {"briser_un_mur": "tenir_un_mur", "percer_l_armure": "se_proteger"}

    def vue(self, p):
        """Les nombres de la guerre, a un moment donne."""
        e = p.etat
        return {"cov": {f: e["cov"].get(f, 0) for f in set(ATT + DEF)}, "pop": p.pop, "ordre": e["ordre"], "vivres": e["o"]["rayon_vivres"], "chefs": e["o"]["hierarchie"], "plusieurs": e["curs"]["plusieurs"], "cav": self.montes(p), "vie": {k: e["o"][k] for k in (*COLERE, "densite", "densite_permise")}, "val": dict(e["val"])}

    def _part(self, p, moi, lui, fs, cav=0.0):
        n = w = 0.0
        for f in fs:
            k = 1.5 * cav if f == "arreter_les_cavaliers" else min(1.0, 2 * lui["cov"][self.CONTRE[f]]) if f in self.CONTRE else 1.0
            n, w = n + k * moi["cov"][f], w + k
        return moi["pop"] ** .6 * (.1 + n / w)

    def forces(self, o, p, vo=None, vp=None):
        """Ce que o peut porter chez p, contre ce que p peut tenir chez lui."""
        vo, vp = vo or self.vue(o), vp or self.vue(p)
        loin = .25 + .75 * min(1.0, vo["vivres"] / 350)
        if vo["cav"] < .5:  # une armee a pied mange ce que le pays donne : dans un pays vide, elle a faim
            loin *= .4 + .6 * min(1.0, p.etat["o"]["densite"] / 6)
        uni = min(1.0, .35 + .3 * vo["chefs"]) * (1 - .5 * vo["plusieurs"])  # des villages chacun pour soi ne prennent pas un pays
        cav = vo["cav"]
        if o.etat["lieu"]["foin"] < .6:  # ou l'herbe est a tout le monde, chaque homme a sa monture ; un riche voisin affaibli les reunit
            uni = max(uni, cav * (.35 + .35 * min(1.5, vp["chefs"] / 2) + .5 * (1 - vp["ordre"])))
            cav *= 1.6
            vo = dict(vo, pop=vo["pop"] * (1 + 1.5 * vo["cav"]))  # le troupeau suit : presque chaque homme peut partir ; un paysan reste au champ
        a = self._part(o, vo, vp, ATT) * loin * uni * vo["ordre"] * (1 + .9 * cav)
        d = self._part(p, vp, vo, DEF, min(1.0, cav)) * (.45 + .55 * vp["ordre"]) * (1.15 + .35 * p.soc["lieu"]["relief"]) * (.75 + .25 * min(1.0, vp["chefs"] / 1.5))
        d *= .8 + .9 * (1 - p.etat["G"]["cout_partir"])  # qui peut partir avec ses betes ne se laisse pas gouverner
        return a, max(1e-6, d)

    def ensemble(self, mo):
        for p in mo.peuples.values():
            p.etat["memo"] = (p.etat["memo"] + [self.vue(p)])[-int(300 / W.PAS) - 1:]
        for p in mo.peuples.values():
            self._guerre(mo, p)
        for p in mo.peuples.values():
            self._pouvoir(mo, p)
            self._metiers(mo, p)
            for k, g in list(p.etat["gout"].items()):
                g[0] = 1 + (g[0] - 1) * math.exp(-W.PAS / 130)
                if abs(g[0] - 1) < .06:
                    del p.etat["gout"][k]

    # --- la guerre : on ne perd pas « une bataille », on perd de la terre, des gens et ses chefs --------------------
    def _guerre(self, mo, p):
        e = p.etat
        for nom, ease in p.voisins.items():
            o = mo.peuples[nom]
            a, d = self.forces(o, p)
            lien, s = min(1.0, self.lien(p, o, ease)), e["sous"].get(nom, 0.0)
            libre = 1 - sum(e["sous"].values())
            veut = .25 + 1.5 * max(0.0, min(1.0, self.plein(o)) - .5)
            veut += .6 * max(0.0, e["o"]["hierarchie"] - o.etat["o"]["hierarchie"])  # la ou des chefs ont amasse, il y a quelque chose a prendre
            vite = 1 + 1.5 * self.montes(o)  # des cavaliers prennent un pays en une saison
            x = a / d
            if x > 1.35 and nom not in e["perce"]:  # la cause est ce qui a change QUAND l'avantage est ne, pas quand le pays tombe
                e["perce"][nom] = (mo.an, self._par_quoi(mo, o, p))
            elif x < 1.05:
                e["perce"].pop(nom, None)
            if x > 1.35 and libre > .02 and not o.etat["sous"].get(p.nom, 0) > .2:
                ds = min(libre, .16 * W.PAS / 20 * lien * veut * min(1.5, x - 1.35) * vite * 2 * mo.h.random())
                s += ds
                e["densite"] *= math.exp(-.35 * ds)
                e["fuite"] = e.get("fuite", 0) + ds
            elif x < 1.05 and s > 0:
                s *= math.exp(-W.PAS / 45)
            if s > 0:
                e["sous"][nom] = s if s > .01 else 0.0
            was = e["prise"].get(nom, 0)
            now = 2 if s > .6 else 1 if s > (.25 if was == 0 else .12) else 0
            if now == was:
                continue
            e["prise"][nom] = now
            if was == 2 and now == 1:
                mo.dire(p, "destin", f"Ceux de {nom} ne tiennent plus qu'une part du pays. [{self._lache(mo, o)[0]}]", (self._lache(mo, o)[1],), ("lache", nom))
                continue
            quand, dit = e["perce"].get(nom, (-9999, None))
            f, objet, fait = dit if mo.an - quand <= 300 else self._par_quoi(mo, o, p)
            if now > was:
                if now == 1:
                    envie = "leur terre était pleine" if self.plein(o) > .8 else "il y avait ici des chefs riches à prendre" if e["o"]["hierarchie"] - o.etat["o"]["hierarchie"] > .4 else ""
                    objet = ", et ".join(x for x in ("" if envie and "on ne sait pas" in (objet or "") else objet, envie) if x)
                txt = f"Ceux de {nom} commandent presque tout le pays." if now == 2 else f"Ceux de {nom} tiennent une part du pays."
                n = mo.dire(p, "destin", txt + (f" [{objet}]" if objet else ""), (fait or e.setdefault("n_prise", {}).get(nom, 0),), ("prise", nom, now))
                e.setdefault("n_prise", {})[nom] = n
                e.setdefault("n_dit", {}).update(dernier_malheur=n, pouvoir=n)
                if now == 1:
                    mo.dire(o, "destin", f"Une part du pays de {p.nom} nous obéit." + (f" [{self.nous(objet)}]" if objet else ""), (n, fait), ("prend", p.nom))
                    self._honorer(mo, o, f, n)
                self._accuser(mo, p, n)
            elif now == 0:
                mo.dire(p, "destin", f"Le pays n'obéit plus à ceux de {nom}. [{self._lache(mo, o)[0]}]", (self._lache(mo, o)[1],), ("libre", nom))
                e.setdefault("n_prise", {}).pop(nom, None)  # libre : la prise suivante est une autre histoire
        for o in mo.peuples.values():
            o.etat["tribut"] = min(.6, sum(q.etat["sous"].get(o.nom, 0) * q.pop for q in mo.peuples.values()) / max(1.0, o.pop))

    @staticmethod
    def _lache(mo, o):
        return ("leur pouvoir est tombé chez eux", o.etat["n_chute"]) if o.etat.get("n_chute") and mo.an - o.etat["tombe"] <= 150 else ("on ne sait pas pourquoi", 0)

    MANQUE = {"tuer_au_loin": "plus rien pour les tenir au loin", "arreter_les_cavaliers": "plus rien contre leurs cavaliers", "se_proteger": "des protections devenues trop faibles", "tenir_un_mur": "des murs devenus trop faibles", "percer_l_armure": "plus rien contre leurs protections"}

    @staticmethod
    def nous(t):
        """La meme cause, dite par le vainqueur."""
        if ", et " in t:
            return ", et ".join(Destin.nous(x) for x in t.split(", et "))
        for a, b in (("ils ont toujours été plus nombreux", "nous avons toujours été plus nombreux"), ("ils sont bien plus nombreux qu'avant", "nous sommes bien plus nombreux qu'avant"), ("ils ne sont plus divisés", "nous ne sommes plus divisés"),
                     ("leurs chefs savent les réunir", "nos chefs savent nous réunir"), ("leur pouvoir s'est relevé", "notre pouvoir s'est relevé"), ("leurs vivres les suivent plus loin", "nos vivres nous suivent plus loin"), ("plus rien pour les tenir au loin", "ils n'ont plus rien pour nous tenir au loin"),
                     ("plus rien contre leurs cavaliers", "ils n'ont plus rien contre nos cavaliers"), ("plus rien contre leurs protections", "ils n'ont plus rien contre nos protections"), ("leur terre était pleine", "notre terre était pleine"), ("il y avait ici des chefs", "il y avait là-bas des chefs"), ("d'ici", "de là-bas"), ("leurs ", "nos "), ("leur ", "notre ")):
            if a in t:
                return t.replace(a, b, 1)
        return t

    def _colere(self, mo, p):
        """D'ou vient la colere : on remet chaque nombre a ce qu'il etait il y a trois cents ans, un seul a la fois."""
        now, vieux = self.vue(p)["vie"], p.etat["memo"][0]["vie"]

        def tension(v):
            gini = .17 + .12 * min(1, v["outil_par_tete"] / 150) + .42 * v["cout_partir"] / (1 + v["terre_par_bouche"])
            return gini * (1.1 + v["alea_recolte"]) * (1 - .3 * v["conseil"]) * (1 + .5 * max(0, .5 - v["nombre_decide"])) * 1.1 / (1 + v["aise"]) + v["l_colere"]
        ref, best = tension(now), (.03, None)
        for k, (haut, bas, _s) in COLERE.items():
            mot = haut if now[k] > vieux[k] else bas
            d = 1 - tension(dict(now, **{k: vieux[k]})) / ref
            if mot and d > best[0]:
                best = (d, k, mot)
        dit = p.etat.get("n_dit", {})
        if best[1] is None:  # rien n'a bouge ici : ce qui distingue ce pays des autres, compte de la meme facon
            autres = [self.vue(q)["vie"] for q in mo.peuples.values() if q is not p]
            for k, (haut, bas, _s) in COLERE.items():
                milieu = sorted(v[k] for v in autres)[len(autres) // 2]
                mot = haut if now[k] > milieu else bas
                d = 1 - tension(dict(now, **{k: milieu})) / ref
                if mot and d > best[0]:
                    best = (d, k, mot)
            if best[1] is None:
                return "l'écart entre riches et pauvres dure depuis longtemps", dit.get("hierarchie", 0)
            if best[1] == "l_colere":
                return self._rancune(p)
            return "depuis longtemps, et plus qu'ailleurs, " + best[2], dit.get(COLERE[best[1]][2], 0) or dit.get("hierarchie", 0)
        k = best[1]
        if k == "l_colere":
            return self._rancune(p)
        if k == "aise":  # plus de bouches, ou une terre qui donne moins ?
            bouches, terre = now["densite"] / max(1e-6, vieux["densite"]), vieux["densite_permise"] / max(1e-6, now["densite_permise"])
            return ("plus de bouches pour la même terre" if bouches > terre else "la terre nourrit moins de gens qu'avant"), 0
        t = self._objet(p, k, now[k] > vieux[k], p.etat["memo"][0]["val"]) if k in p.etat["G"] else None
        return best[2] + (f" : {t.nom}" if t else ""), t.fait if t else p.etat.get("n_dit", {}).get(COLERE[k][2], 0)

    @staticmethod
    def _rancune(p):
        """La rancune a deux sources : un voisin qui commande, ou des gens dont le metier vient de mourir. On nomme la plus forte."""
        e = p.etat
        chef = max(e["sous"], key=e["sous"].get, default=None)
        if chef and (.25 * sum(e["sous"].values()) >= .5 * e["colere"] or not e.get("ruine")):
            return f"obéir à ceux de {chef}", e.get("n_prise", {}).get(chef, 0) or e.get("n_dit", {}).get("dernier_malheur", 0)
        if e.get("ruine"):
            return f"{e['ruine'][0]} ont perdu leur métier", e["ruine"][1]
        return "le souvenir d'un voisin qui commandait", e.get("n_dit", {}).get("dernier_malheur", 0)

    def _par_quoi(self, mo, o, p):
        """La cause se calcule : on remet chaque nombre a ce qu'il etait il y a trois cents ans, un seul a la fois. Celui
        qui annule le plus l'avantage est la cause."""
        vo, vp = self.vue(o), self.vue(p)
        ao, ap = o.etat["memo"][0], p.etat["memo"][0]
        a, d = self.forces(o, p, vo, vp)
        base, C = a / d, []

        def perd(k, qui, f=None):
            v, vieux = (vo, ao) if qui is o else (vp, ap)
            w = dict(v, cov=dict(v["cov"], **{f: vieux["cov"][f]})) if f else dict(v, **{k: vieux[k]})
            a, d = self.forces(o, p, w if qui is o else vo, w if qui is p else vp)
            return 1 - a / d / base

        def voir(k, qui):
            f = max(ATT if qui is o else DEF, key=lambda f: perd(k, qui, f)) if k == "cov" else None  # toutes les armes ensemble, puis celle qui pese le plus
            C.append((perd(k, qui), k, f, qui))
        voir("cov", o)
        voir("cov", p)
        for k in ("pop", "ordre", "vivres", "chefs", "plusieurs", "cav"):
            voir(k, o)
        for k in ("pop", "ordre", "chefs"):
            voir(k, p)
        gain, k, f, qui = max(C, key=lambda x: x[0])
        if gain < .05:  # rien n'a change : ils etaient deja les plus forts. En quoi ? On compare aux gens d'ici.
            if len(o.etat["memo"]) > 1 and o.pop > 1.5 * p.pop:
                return None, "ils ont toujours été plus nombreux", 0
            return None, "on ne sait pas pourquoi", 0
        if k == "cov" and qui is o:
            t = self.tete(o, f)
            return f, f"leur{'s' if t.nom.split()[0][-1] in 'sx' else ''} {t.nom}" if t else "leurs armes", t.fait if t else 0
        if k == "cov":
            return None, self.MANQUE[f], o.etat["causes"].get("cavaliers", 0) if f == "arreter_les_cavaliers" else 0
        if k == "cav":
            t = next((t for g in ("rompre_une_ligne", "tirer_en_marche") for t in [self.tete(o, g)] if t and t.modele.schema in ("monte", "char")), None)
            return "rompre_une_ligne" if t else None, f"leurs cavaliers : {t.nom}" if t else "leurs cavaliers", t.fait if t else 0
        if k == "vivres":
            t = self.tete(o, "porter_sur_terre")
            return None, "leurs vivres les suivent plus loin" + (f" : {t.nom}" if t else ""), t.fait if t else 0
        if qui is p and k == "ordre" and mo.an - p.etat["tombe"] > 100:
            autres = sum(v for n, v in p.etat["sous"].items() if n != o.nom)
            return None, "un autre voisin tenait déjà une part du pays" if autres > .1 else "le pouvoir d'ici restait faible", p.etat.get("n_dit", {}).get("pouvoir", 0)
        if qui is p:
            return None, {"pop": "les gens d'ici sont moins nombreux qu'avant", "ordre": "le pouvoir d'ici venait de tomber", "chefs": "les chefs d'ici ont perdu la main"}[k], p.etat.get("n_chute", 0) if k == "ordre" else p.etat.get("n_dit", {}).get("dernier_malheur", 0)
        return None, {"pop": "ils sont bien plus nombreux qu'avant", "ordre": "leur pouvoir s'est relevé", "chefs": "leurs chefs savent les réunir", "plusieurs": "ils ne sont plus divisés"}[k], 0

    # --- un pouvoir s'use : la colere, les mauvaises annees, l'ennemi, la terre fatiguee ------------------------
    def _pouvoir(self, mo, p):
        e, o = p.etat, p.etat["o"]
        pris = min(1.0, sum(e["sous"].values()))
        but = 1 - .65 * pris
        e["ordre"] += (but - e["ordre"]) * (1 - math.exp(-W.PAS / 90))
        e["fert_avant"] += (e["fertile"] - e["fert_avant"]) * (1 - math.exp(-W.PAS / 250))
        e["colere"] = e["colere"] * math.exp(-W.PAS / 60) + .25 * pris * (1 - math.exp(-W.PAS / 60))
        if o["hierarchie"] < 1.1 or mo.an - e["tombe"] < 80 or mo.an < 300:
            return
        t = {"la colère": .5 * o["tension"], "les mauvaises années": 1.6 * (o["choc"] - 1), "l'ennemi": .8 * max(0.0, e["menace"] - .3), "la terre s'use": 5 * max(0.0, e["fert_avant"] - e["fertile"])}  # ce n'est pas une terre pauvre qui fait tomber, c'est une terre qui baisse
        if mo.h.random() > 1 - math.exp(-W.PAS / max(60.0, o["duree_etat"]) * .55 * sum(t.values())):
            return
        why = max(t, key=t.get)
        e.update(ordre=.25, tombe=mo.an, chutes=e["chutes"] + 1)
        mot, lien = why, 0
        if why == "l'ennemi":
            qui, arme, lien = e.get("pire", ("", "", 0))
            mot = ("les chefs du pays se font la guerre" if qui == p.nom else f"les attaques de ceux de {qui}") + (f" : {arme}" if arme else "")
        if why == "la colère":
            d_ou, lien = self._colere(mo, p)
            mot = f"la colère : {d_ou}"
        n = mo.dire(p, "destin", f"Le pouvoir tombe. [{mot}]", (lien,), ("chute", why))
        e["n_chute"] = n
        e.setdefault("n_dit", {}).update(dernier_malheur=n, pouvoir=n)
        # Ce qui vient apres n'est pas ce qu'il y avait avant : les vieux arrangements sont a refaire.
        c = e["curs"]
        c["plusieurs"] = max(c["plusieurs"], .8)
        c["conseil"] = .5 * c["conseil"] + .5 * mo.h.random()
        c["contrainte"] *= .4
        for q in p.tenus.values():
            if q.milieu in ("le temple", "les forgerons", "les scribes", "les copistes", "les gens de l'heure") or q.mes["cout"] > 4000:
                q.maitrise = max(.35, q.maitrise * .75)
        for nom, ease in p.voisins.items():
            s = mo.peuples[nom].etat["sous"]
            if s.get(p.nom, 0) > .05:
                s[p.nom] *= .3
        self._accuser(mo, p, n)

    # --- les idees : on accuse ce qui est venu juste avant le malheur ; on honore ce qui a fait gagner ---------------
    def neuf(self, mo, p, f, t):
        if t.mes["cout"] > 25:
            p.etat["recents"] = [x for x in p.etat["recents"] if mo.an - x[0] < 60][-5:] + [(mo.an, f, t.modele.schema, t.nom, t.fait)]

    def _accuser(self, mo, p, n):
        L = [x for x in p.etat["recents"] if mo.an - x[0] < 60 and x[2] not in p.etat["gout"]]
        if not L or mo.h.random() > .25 + .6 * p.etat["o"]["interdits"]:
            return
        x = mo.h.choice(L)
        k = mo.dire(p, "idee", f"On accuse : {x[3]}. Le malheur est venu juste après.", (n, x[4]), ("accuse", x[2]))
        p.etat["gout"][x[2]] = [.45, "accuse", k]
        p.etat["recents"] = []

    def _honorer(self, mo, o, f, n):
        t = self.tete(o, f) if f in ATT else None
        if t and t.modele.schema not in o.etat["gout"]:
            k = mo.dire(o, "idee", f"On honore : {t.nom}. Les vainqueurs n'en veulent plus d'autre.", (n, t.fait), ("honore", t.modele.schema))
            o.etat["gout"][t.modele.schema] = [1.5, "honore", k]

    def gout_de(self, p, t):
        g = p.etat["gout"].get(t.modele.schema)
        return g[0] if g else 1.0

    # --- les metiers naissent, se defendent, et disparaissent -----------------------------------------------------
    def _metiers(self, mo, p):
        e, o = p.etat, p.etat["o"]
        for f, nom in NES.items():
            t = self.tete(p, f)
            m = p.milieux.get(nom)
            if t is None:
                if m:
                    self._perdre(mo, p, nom, f, None)
                continue
            if f in ARMEE:
                gens = p.pop * .02 * min(1.0, e["effort"].get(f, 0) / .012) * (1.1 - o["part_armee"])
            else:
                gens = p.pop * self.PEINE[f](e["lieu"], o) / max(1.0, e["val"].get(f, 1)) ** .5
            long = t.mes.get("apprentissage", 0) > 150 or t.mes["cout"] > (2500 if f in ("briser_un_mur", "tenir_un_mur") else 400)
            if m is None:
                if long and gens > .03 and o["bras_libres"] > .12 and t.part.get(f, 0) > .55 and e["ordre"] > .6:
                    s = mo.N.SCH[t.modele.schema]
                    n = mo.dire(p, "metier", f"Un métier naît : {nom}. [{t.nom}]", (t.fait,), ("nait", nom))
                    p.milieux[nom] = W.Milieu(nom, tuple(s.metier), gens)
                    e["nes"][nom] = {"f": f, "schema": t.modele.schema, "nom": t.nom, "fait": n, "an": mo.an, "gens": gens}
                continue
            z = e["nes"][nom]
            z["gens"] = m.gens = gens
            if t.modele.schema != z["schema"] and t.part.get(f, 0) > .6:
                s = mo.N.SCH[t.modele.schema]
                if set(s.metier) & set(m.gestes) and long:  # ce sont les memes mains : ils changent d'outil
                    z.update(schema=t.modele.schema, nom=t.nom)
                else:
                    self._perdre(mo, p, nom, f, t)
            elif gens < .008:
                self._perdre(mo, p, nom, f, t)

    def _perdre(self, mo, p, nom, f, t):
        e, o = p.etat, p.etat["o"]
        z = e["nes"].pop(nom)
        p.milieux.pop(nom, None)
        ou = "Beaucoup prennent les armes." if e["menace"] > .55 or e["conquete"] > .5 else "Ils vont chercher du travail à la ville." if o["urbain"] > .1 else "Ils retournent à la terre."
        cause = f" [{t.nom}]" if t is not None and t.nom != z["nom"] else ""
        n = mo.dire(p, "metier", f"{nom[0].upper() + nom[1:]} perdent leur métier.{cause} {ou}", (t.fait if t else 0, z["fait"]), ("meurt", nom))
        e.setdefault("n_dit", {})["dernier_malheur"] = n
        e["ruine"] = (nom, n)
        e["colere"] = min(.6, e["colere"] + min(.3, 4 * z["gens"] / max(1.0, p.pop)))
        return n

    def tient_sa_place(self, p, f):
        """Un metier installe freine ce qui le remplacerait, d'autant plus qu'un chef le protege."""
        z = next((z for z in p.etat["nes"].values() if z["f"] == f), None)
        return 1.0 if z is None else 1 / (1 + .5 + .4 * min(2.5, p.etat["o"]["hierarchie"]))

    # --- ce que chaque usage change dans la vie ------------------------------------------------------------------
    def suites(self, p, q, B):
        """B : les grandeurs calculees. Chaque usage y laisse sa marque ; la terre s'use, puis se repose."""
        e, l = p.etat, p.etat["lieu"]
        v = lambda f: max(0.0, e["val"].get(f, 0) - 1)
        e["mer"] += (min(1.0, log1(v("passer_la_mer")) / 3 * (.6 + .4 * min(1, log1(v("garder_le_cap"))))) * min(1.0, 1.6 * l.get("en_mer", 0)) - e["mer"]) * (1 - math.exp(-W.PAS / 40))
        B["terre_par_bouche"] *= (1 - .28 * e["mer"]) / e["fertile"]  # la mer nourrit aussi
        B["vitesse_alerte"] *= 1 + .4 * log1(v("voir_loin")) + .3 * log1(v("voir_de_haut"))
        B["mois_reserve"] *= 1 + .1 * log1(v("garder_le_froid"))
        B["gisement_rare"] = min(1.0, B["gisement_rare"] + .06 * log1(v("percer_la_terre")))
        B["outil_par_tete"] *= 1 + .1 * log1(v("presser"))
        B["mise_decisive"] = max(B["mise_decisive"], .02 * e["o"]["pop_etat"] * max(4.0, B["prix_combattant"]))  # une guerre, c'est aussi une armee a equiper
        bois = .5 * min(1.0, log1(v("cuire_le_repas")) / 1.5) + .5 * min(1.0, log1(v("chauffer_la_maison")) / 1.5)
        B["usure_nature"] *= (1 + .5 * l["prix_feu"] * 5 * (1 - bois)) * (1 + .5 * e["serre"])
        B["bras_nourriture"] *= 1 - .3 * min(1.0, e["tribut"])
        u = B["usure_nature"] * min(1.0, self.plein(p)) * e["fertile"] - .9  # une terre fatiguee porte moins de gens, donc s'use moins
        if u > 0:
            e["fertile"] = max(.55, e["fertile"] - u * W.PAS / max(150, p.soc["lieu"]["reserve_nature"]) * .6)
        else:
            e["fertile"] = min(1.0, e["fertile"] + min(.4, -u) * W.PAS / 900)
        e["serre"] += (max(0.0, min(1.0, (self.plein(p) - .7) / .3)) - e["serre"]) * (1 - math.exp(-W.PAS / 60))
        return B
