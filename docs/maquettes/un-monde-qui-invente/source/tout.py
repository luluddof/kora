"""LE MONDE REUNI (2026-12-27) : la nature (matieres, procedes), les outils de la vie, les armes sans poudre, des
voisins, et une societe calculee par des grandeurs. Personne ne choisit : tout glisse. Aucune invention, aucune date
n'est ecrite. L'an 0 : des villages qui viennent d'apprendre a semer ; ils ont le feu, la pierre, le bois.
Lancer : tout.py recit [graine] [fin] | tout.py mesures """
import copy
import math
import os
import random
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import calcul as C  # noqa: E402
import destin as D  # noqa: E402
import essai_adaptation as E  # noqa: E402
import monde as W  # noqa: E402
import schemas_guerre as G  # noqa: E402
import schemas_vie as V  # noqa: E402
import voisins as X  # noqa: E402
from essai_matiere import ATELIER, PAYS  # noqa: E402
from essai_vie import LIEU  # noqa: E402
from nature import Nature  # noqa: E402
from poudre import FORMES  # noqa: E402

VIE = tuple(V.FONCTIONS)
# nom : (terres, lieu, terrain de guerre, modele de societe, voisins)
MONDE = {
    "Grand-Fleuve": (PAYS["grand fleuve sec"], LIEU["grand fleuve sec"], "desert", "fleuve", {"Steppe": .3, "Archipel": .5}),
    "Steppe": (PAYS["steppe"], LIEU["steppe"], "steppe", "herbe", {"Grand-Fleuve": .3, "Bambou": .6, "Chênes": .5, "Forêt froide": .3}),
    "Bambou": (PAYS["grande plaine au bambou"], LIEU["grande plaine au bambou"], "plaine", "fleuve", {"Steppe": .6, "Volcans": .3}),
    "Chênes": ({"foret_temperee", "plaine", "riviere", "cote", "troupeaux", "gibier", "calcaire", "granit", "silex", "gisement_fer", "gisement_cuivre", "gisement_plomb", "houille", "sel", "osier"},
               dict(prix_feu=.08, eau=.9, pente=.35, vent=.6, foin=2.0, pluie=.6, froid=.5, chaud=.15, sol_lourd=.8, terre_rare=.2, champs=6, voie_d_eau=.6, route=.3, profondeur=3, travail=1.2, neige=.1, gens=300, tonnes=200, betes={"boeuf", "cheval", "âne", "chien"}), "foret", "collines", {"Steppe": .5, "Forêt froide": .6, "Archipel": .5}),
    "Forêt froide": (PAYS["forêt froide"], LIEU["forêt froide"], "foret", "collines", {"Chênes": .6, "Steppe": .3}),
    "Archipel": ({"cote", "cote_seche", "marbre", "calcaire", "oleagineux", "troupeaux", "gisement_cuivre", "gisement_plomb", "riviere", "argile", "silex", "foret_temperee", "gisement_fer"},
                 dict(prix_feu=.2, eau=.3, pente=.7, vent=.8, foin=.6, pluie=.3, froid=.15, chaud=.6, sol_lourd=.3, terre_rare=.6, champs=2, voie_d_eau=1.0, vent_portant=.5, houle=.5, en_mer=.6, route=.2, profondeur=3, travail=.9, neige=0, gens=800, tonnes=400, betes={"boeuf", "âne", "chien"}), "ile", "iles", {"Grand-Fleuve": .5, "Chênes": .5}),
    "Volcans": (PAYS["île volcanique"], LIEU["île volcanique"], "jungle", "iles", {"Bambou": .3}),
    "Hautes-Terres": (PAYS["montagne des Andes"], LIEU["montagne des Andes"], "montagne", "plateau", {}),
}
BETES = {"boeuf": "boeuf", "cheval": "cheval", "chameau": "chameau", "renne": "renne"}
# Ce que chaque metier fait de ses mains, sa part des gens, et ce qui le fait grandir.
METIERS = {"les foyers": (("cuisiner", "saler", "fumer_viande", "brasser"), .30), "les laboureurs": (("cultiver", "nettoyer_l_etable"), .30), "les éleveurs": (("elever", "tanner"), .08), "les chasseurs": (("chasser",), .03),
           "les pêcheurs": (("pecher", "naviguer"), .03), "les potiers": (("potier", "charbonner", "verrier"), .015), "les forgerons": (("forger", "fondre"), .01), "les charpentiers": (("charpenter", "corder"), .02), "les maçons": (("macon", "miner"), .015),
           "les tisserandes": (("tisser", "teindre"), .10), "les gens d'armes": (("se_battre", "assieger"), .02), "le temple": (("offrir_au_feu", "observer_le_ciel", "compter", "jouer_de_la_musique"), .01)}
# Heures de peine par personne et par an, a mains nues, en part d'une annee de travail (2500 h). (ordres de grandeur)
PEINE = {
    "cultiver": lambda c, o: .24, "moudre": lambda c, o: .07, "filer": lambda c, o: .065, "tisser": lambda c, o: .016 + .02 * c["froid"], "cuire_le_repas": lambda c, o: .045 + .1 * c["prix_feu"], "chauffer_la_maison": lambda c, o: .06 * c["froid"],
    "avoir_un_feu_fort": lambda c, o: .012 + .02 * o["bras_libres"], "souffler": lambda c, o: .006 + .01 * o["bras_libres"], "monter_l_eau": lambda c, o: .05 * (1 - c["pluie"]) * min(1, c["eau"] * 1.4) + .004 * c["profondeur"], "faire_tourner": lambda c, o: .01 + .03 * o["urbain"],
    "battre": lambda c, o: .008, "scier": lambda c, o: .010 + .02 * o["urbain"], "tourner_juste": lambda c, o: .004 + .01 * o["bras_libres"], "presser": lambda c, o: .008, "porter_sur_terre": lambda c, o: .03 + .05 * o["marche"], "porter_sur_l_eau": lambda c, o: (.02 + .05 * o["marche"]) * c["voie_d_eau"],
    "passer_la_mer": lambda c, o: .04 * c.get("en_mer", 0), "garder_le_grain": lambda c, o: .05 * (.6 + .6 * o["choc_"]), "garder_la_viande": lambda c, o: .025 + .02 * c["chaud"], "garder_le_froid": lambda c, o: .004 * c["chaud"], "eclairer": lambda c, o: .012 + .02 * c["froid"],
    "voir_petit": lambda c, o: .001 + .006 * o["urbain"], "voir_loin": lambda c, o: .002 + .01 * o["pillage"], "mesurer_le_temps": lambda c, o: .002 + .02 * o["urbain"], "garder_le_cap": lambda c, o: .015 * c.get("en_mer", 0) * c.get("houle", .5), "garder_les_signes": lambda c, o: .05 * o["besoin_de_compter"],
    "copier_les_signes": lambda c, o: .06 * o["lecteurs"], "envoyer_un_message": lambda c, o: .05 * o["ordres"], "compter": lambda c, o: .02 * o["besoin_de_compter"], "s_abriter": lambda c, o: .03 + .03 * c["froid"], "passer_la_riviere": lambda c, o: .006 + .01 * o["marche"], "voir_de_haut": lambda c, o: .002 + .005 * o["pillage"],
    "percer_la_terre": lambda c, o: .003,
}
ARMES = ("tuer_au_loin", "rompre_une_ligne", "percer_l_armure", "tenir_un_mur", "briser_un_mur", "se_proteger", "se_vetir", "arreter_les_cavaliers", "marcher", "tirer_en_marche")
# L'an 0 : ce que des gens qui sement et qui chassent savent deja, partout.
DEJA = ("la_terre_ouverte_qui_donne", "la_pierre_qui_ecrase", "le_brin_qui_se_tord", "les_fils_qui_se_croisent", "le_mur_qui_garde_le_feu", "le_dos_qui_porte", "le_bois_qui_flotte", "la_coque_qui_flotte", "ce_qui_seche_se_garde", "la_meche_qui_boit", "la_marque_qui_reste", "le_mur_qui_garde_le_chaud",
        "la_pointe_qui_entre", "le_poids_au_bout_du_bras", "la_pointe_qui_vole", "la_pierre_qui_tourne", "le_bois_qui_se_detend", "la_masse_qui_ne_bouge_pas", "le_trou_qui_arrete", "le_pied_qui_porte", "la_peau_tendue_qui_gronde", "le_souffle_qui_porte")
# Ce que la societe montre, quand cela passe un seuil. (sortie, haut, bas, on monte, on redescend)
SIGNES = (
    ("hierarchie", 1.5, 1.1, "Un chef commande à d'autres chefs", "Les villages ne suivent plus de grand chef"),
    ("hierarchie", 2.6, 2.1, "Des gens du chef vivent partout, et lui rendent compte", "Le chef n'a plus ses gens dans les villages"),
    ("urbain_", .08, .05, "Une ville : des gens qui ne sèment plus", "La ville se vide"),
    ("urbain_", .22, .16, "Un quart des gens vit dans les villes", "Les villes maigrissent"),
    ("compte_", .5, .35, "Tout se compte et se garde écrit", "On ne tient plus les comptes"),
    ("monnaie", .5, .35, "On paie avec la même chose partout", "On troque de nouveau"),
    ("contrainte_", .6, .4, "Beaucoup travaillent sans être libres", "Le travail forcé recule"),
    ("conseil", .6, .4, "Le chef doit écouter un conseil", "Le chef décide seul"),
    ("plusieurs", .6, .4, "Le pays se partage entre plusieurs pouvoirs", "Un seul pouvoir tient presque tout le pays"),
    ("science", .6, .4, "On discute des causes, et l'on essaie pour voir", "On répète les anciens"),
    ("lecteurs", .15, .08, "Des gens du commun savent lire", "Seuls quelques-uns lisent encore"),
    ("part_armee_", .55, .4, "Chacun peut s'armer", "Les armes sont pour quelques-uns"),
)


# Ce que l'on regarde pour dire ce qu'un objet a change : le genre du nombre, le plus petit changement que l'on dit, et les mots.
EFFETS = {
    "densite_permise": ("fois", 3, "la terre peut nourrir {} plus de monde", "la terre peut nourrir {} moins de monde"),
    "bras_nourriture": ("part", 1.5, "{} bras de plus sur cent aux champs et au foyer", "{} bras sur cent libérés des champs et du foyer"),
    "urbain": ("part", 1, "{} personnes de plus sur cent vivent à la ville", "{} personnes de moins sur cent vivent à la ville"),
    "cout_tonne_km": ("fois", 8, "porter coûte {} plus cher", "porter coûte {} moins cher"),
    "marche": ("part", 2, "{} choses de plus sur cent s'achètent au lieu de se faire chez soi", "{} choses de moins sur cent s'achètent"),
    "mois_reserve": ("fois", 10, "les réserves durent {} plus longtemps", "les réserves durent {} moins longtemps"),
    "alea_recolte": ("fois", 8, "les récoltes sont {} moins sûres", "les récoltes sont {} plus sûres"),
    "rayon_tribut": ("fois", 10, "le chef commande {} plus loin", "le chef commande {} moins loin"),
    "gini": ("part", 1.5, "l'écart entre riches et pauvres grandit de {} points", "l'écart entre riches et pauvres baisse de {} points"),
    "prix_combattant": ("fois", 15, "un homme armé coûte {} plus cher", "un homme armé coûte {} moins cher"),
    "annees_combattant": ("fois", 15, "former un combattant est {} plus long", "former un combattant est {} plus court"),
    "part_armee": ("part", 5, "{} hommes de plus sur cent peuvent s'armer", "{} hommes de moins sur cent peuvent s'armer"),
    "mur_contre_assaut": ("fois", 6, "les murs protègent {} mieux", "les murs protègent {} moins bien"),
    "mise_decisive": ("fois", 15, "une guerre coûte {} plus cher", "une guerre coûte {} moins cher"),
    "prix_noter": ("fois", 15, "écrire coûte {} plus cher", "écrire coûte {} moins cher"),
    "prix_copie": ("fois", 15, "un livre copié coûte {} plus cher", "un livre copié coûte {} moins cher"),
    "temps_lire": ("fois", 15, "apprendre à lire est {} plus long", "apprendre à lire est {} plus court"),
    "vitesse_nouvelle": ("fois", 15, "un ordre entier arrive {} plus vite", "un ordre entier arrive {} moins vite"),
    "vitesse_alerte": ("fois", 15, "l'alerte va {} plus vite", "l'alerte va {} moins vite"),
    "precision_mesure": ("fois", 15, "on mesure {} moins bien", "on mesure {} mieux"),
    "usure_nature": ("fois", 6, "la terre s'use {} plus vite", "la terre s'use {} moins vite"),
    "outil_par_tete": ("fois", 20, "les outils de chacun coûtent {} plus cher", "les outils de chacun coûtent {} moins cher"),
}


class Monde(W.Monde):
    def mesurer(self, p, mod):
        b = mod.variantes.get("bete")
        s = self.N.SCH[mod.schema]
        if b and b not in p.etat["betes"] and b not in p.etat["lieu"]["betes"]:
            return None
        if any(m and m not in p.prix for m in mod.choix.values()):
            return None
        try:
            mes = s.mesures(mod.choix, {k: v[mod.dims[k]] for k, v in s.dims.items()}, mod.variantes, p.caps, self.N.M)
        except (ZeroDivisionError, OverflowError, ValueError, KeyError):
            return None
        if mes is None:
            return None
        mes = dict(mes)
        if "kg" in mes:
            mes["cout"] = V.cout_total(mes, mod.choix, p.prix)
            if mes.get("espece") and mes["espece"] not in p.etat["lieu"]["betes"]:
                return None
        else:
            ms = [m for m in mod.choix.values() if m]
            mes["cout"] = mes.get("cout", 1.0) + mes.get("poids", 1.0) * sum(p.prix[m] for m in ms) / max(1, len(ms))
            mes["vie"] = max(.05, mes.get("vie", 1) * self.soc.usure(self, p, ms))
        return mes

    def valeur(self, p, mi, f, mes, maitrise=1.0):
        v = max(0.0, self.N.F[f][0](mes, self.soc.contexte(self, p, f)) or 0.0) * (0.4 + 0.6 * maitrise)
        return v * mes["air"] if f == "souffler" and "air" in mes else v  # beaucoup d'air, mais aussi un air fort

    def _un_essai(self, p, mi, f):
        N = self.N
        mine = p.par_f.get(f) or []
        fresh = [s for s in N.SERT.get(f, ()) if s.principe in p.vus and not any(t.modele.schema == s.id for t in mine) and (set(s.metier) & set(mi.gestes) or self.h.random() < 0.15)]
        if fresh and (not mine or self.h.random() < 0.4):
            s = self.h.choice(fresh)
            mod, how, src = self._neuf(p, s), "neuf", None
        elif mine:
            src = self.h.choices(mine, [0.05 + t.part.get(f, 0.0) + 0.3 * (t.milieu == mi.nom) for t in mine])[0]
            mod, how = self._voisin(p, src.modele)
        else:
            return
        if mod is None or mod.cle() in p.tenus:
            return
        mes = self.mesurer(p, mod)
        if mes is None:
            return
        best = p.mieux.get(f)
        if best is None:
            best = p.mieux[f] = max((self.valeur(p, None, f, t.mes, t.maitrise) * t.reste for t in mine), default=0.0)
        skill = 0.35 if how == "neuf" else max(0.35, src.maitrise * (0.95 if how == "mieux" else 0.75))
        if f == "copier_les_signes" and p.etat["o"]["lecteurs"] * p.pop < .05:  # copier pour qui ? il faut assez de gens qui lisent
            return
        v = self.valeur(p, mi, f, mes, skill) * p.etat["gout"].get(mod.schema, (1.0,))[0]
        # Une lignee s'ameliore pour elle-meme : elle n'a pas a battre tout de suite la meilleure chose du pays.
        a_battre = 0.12 * best if how == "neuf" else max(0.12 * best, 1.04 * self.valeur(p, None, f, src.mes, src.maitrise) * src.reste)
        if v <= a_battre or v < 0.02:
            return
        t = self.adopter(p, mi, f, mod, mes, how, src, skill)
        if src is not None and src.modele.schema == mod.schema and src.modele.cle() in p.tenus and max(src.part.values(), default=0) < .3:
            t.part = {k: max(x, t.part.get(k, 0)) for k, x in src.part.items()} | t.part
            p.tenus.pop(src.modele.cle(), None)
        t.reste = 1.0
        p.mieux[f] = None
        self.soc.ranger(self, p)

    def _servir(self, p):
        self.soc.ranger(self, p)
        for f, mine in p.par_f.items():
            ctx = self.soc.contexte(self, p, f)
            fn = self.N.F[f][0]
            vals = [max(0.0, fn(t.mes, ctx) or 0.0) * (0.4 + 0.6 * t.maitrise) * t.reste * (t.mes["air"] if f == "souffler" else 1) * self.soc.gout_de(p, t) for t in mine]
            top = max(vals)
            p.etat["val"][f] = top
            if top <= 0:
                for t in mine:
                    t.part.pop(f, None)
                continue
            for t, v in zip(mine, vals):
                t.vaut = max(getattr(t, "vaut", 0) if getattr(t, "vu_an", 0) == self.an else 0, v / top)
                t.vu_an = self.an
            k = 0.11 * W.PAS * self.soc.frein(self, p, f) * self.soc.tient_sa_place(p, f)
            ws = [(t.part.get(f, 0.0) + 0.0005 * W.PAS) * math.exp(k * (v / top - 1.0)) for t, v in zip(mine, vals)]
            tot = sum(ws)
            for t, w in zip(mine, ws):
                old, t.part[f] = t.part.get(f, 0.0), w / tot
                if t.part[f] > 0.6 and p.etat["dom"].get(f) != t.nom:
                    self.soc.domine(self, p, f, t)
        for t in p.tenus.values():
            use = max(t.part.values(), default=0.0)
            t.maitrise = min(1.0, t.maitrise + 0.01 * use * (1.0 - t.maitrise) * W.PAS)


    def _oublier(self, p):
        """On oublie ce que personne ne fait plus. Une chose presque aussi bonne vit longtemps dans un coin."""
        for k, t in list(p.tenus.items()):
            if max(t.part.values(), default=0.0) < 0.015 and self.an - t.an > 60 and self.h.random() < (1.0 - math.exp(-0.015 * W.PAS)) * max(0.02, 1 - 1.3 * getattr(t, "vaut", 0)):
                del p.tenus[k]
                if t.fait and t.maitrise > .45:
                    self.dire(p, "perdu", f"Plus personne ne fait : {t.nom}.", (t.fait,), ("perdu", t.nom))


class Societe(D.Destin, X.Voisins):
    PEINE = PEINE

    def commencer(self, mo, p):
        terres, lieu, terrain, modele, _v = MONDE[p.nom]
        e = p.etat
        p.soc = copy.deepcopy(C.PEUPLES[modele])
        p.soc["lieu"]["cavaliers"] = 0
        # Un pays n'est pas un modele : sa pente, ses rivieres, son froid et sa pluie changent ce que la terre permet.
        L = p.soc["lieu"]
        L["relief"], L["eau"] = .5 * L["relief"] + .5 * min(1, 1.2 * lieu["pente"]), .4 * L["eau"] + .45 * lieu["voie_d_eau"]
        L["cultivable"] *= 1.2 - .5 * lieu["froid"] - .2 * lieu["sol_lourd"]
        L["opacite"] = min(1, L["opacite"] * (.8 + .5 * lieu["pente"]))
        for x in p.soc["S"]["nourrir"]:
            x["alea"] *= .75 + 1.1 * abs(lieu["pluie"] - .6)
            if x["ancre"] >= .15:
                x["kcal_ha"] *= .85 + .3 * lieu["chaud"] + .15 * min(1, lieu["pluie"] * 1.4) - .15 * lieu["froid"]
        S = p.soc["S"]  # l'an 0 : tout le monde part des memes mains nues ; seule la nourriture vient du pays
        S["garder"] = [{"nom": "panier et trou", "sec": 5, "humide": 1.5}]
        S["porter_terre"] = [{"nom": "dos", "charge": 23, "hommes": 1, "vitesse": 22, "capital": 0, "bete": 0}]
        S["porter_eau"] = [{"nom": "tronc", "charge": 90, "hommes": 1, "vitesse": 18, "capital": 10}] if lieu["voie_d_eau"] > .2 else []
        S["dire"] = [{"nom": "coureur", "vitesse": 40, "mots": 80}]
        S["frapper"] = [{"nom": "pieu et pierre", "prix": 4, "annees": .2, "nombre": 1.0, "puissance": .8}]
        S["murer"] = [{"nom": "haie", "batir": 60, "tenue": 200, "contact": True}]
        S["ouvrir"] = [{"nom": "feu", "force": 1, "mise": 600}]
        S["captif"], S["noter"], S["mesurer"] = [{"nom": "razzia", "prix": 350}], [{"nom": "memoire", "prix": 150}], [{"nom": "pas", "err": .15}]
        S["ouvrer"] = [{"nom": "maison", "part": 1, "gens": 2, "outil": 8, "visible": 4, "force": .35}]
        p.soc["savoir"], p.soc["cuisine"] = 60, max(.3, p.soc["cuisine"])
        self.naitre(p)
        e.update(lieu=dict(V.CTX, **lieu), betes=[BETES[b] for b in lieu["betes"] if b in BETES], sol={"terrain": terrain, "pluie": lieu["pluie"], "chaud": lieu["chaud"]}, absent=set(), val={}, signes_soc={}, G=None, snap=None)
        super().commencer(mo, p)
        p.par_f, p.mieux = {}, {}
        p.vus = {k: 0 for k in DEJA}
        p.milieux = {n: W.Milieu(n, g, 1.0) for n, (g, _k) in METIERS.items()}
        G0 = C.grandeurs(p.soc)
        o = C.juger(G0, p.soc["lieu"])
        et = {k: o[k] for k in C.ETATS + ["impot"]}
        for _ in range(40):
            o = C.juger(G0, p.soc["lieu"], et, dt=10, densite=o["densite_permise"] * .04)
            et = {k: o[k] for k in C.ETATS + ["impot"]}
        e.update(o=self._lire(o), curs=et, G=G0, densite=o["densite_permise"] * .04)
        p.pop = max(2.0, e["densite"] * p.soc["lieu"]["territoire"] / 1000 / 5)

    @staticmethod
    def face(p):
        """Un pays a plusieurs chefs : on se bat d'abord entre gens du meme pays."""
        return {p.nom: .5, **p.voisins}

    def plein(self, p):
        return p.etat["o"]["densite"] / max(1e-6, p.etat["o"]["densite_permise"])

    @staticmethod
    def _lire(o):
        o["choc_"] = min(1.5, o["choc"])
        o["part_armee_"] = o["part_armee"]
        o["contrainte_"] = o["contrainte"] * min(1.0, o["hierarchie"] / 1.5)  # sans chef ni gardes, on ne retient personne
        o["compte_"] = o["compte"] * o["besoin_de_compter"]
        o["ordres"] = C.besoins(o)["donner des ordres au loin"]
        o["urbain_"] = o["urbain"] * min(1.0, o["plus_grande_ville"] / 1500)  # une ville, c'est d'abord des gens au meme endroit
        return o

    def ranger(self, mo, p):
        p.par_f = {}
        for t in p.tenus.values():
            if not hasattr(t, "reste"):
                t.reste = 1.0
            for f in mo.N.SCH[t.modele.schema].sert:
                if f not in E.MER:
                    p.par_f.setdefault(f, []).append(t)

    def usure(self, mo, p, ms):
        """Le climat use les choses : la rouille, la colle qui lache, le bois et la corde qui pourrissent."""
        l = p.etat["lieu"]
        hum = l["pluie"] * (.4 + .6 * l["chaud"])
        k = 1.0
        for m in ms:
            fam = mo.N.M[m].famille
            k = min(k, 1 - 1.1 * hum if m in ("tendon", "corne", "boyau") else 1 - .7 * l["pluie"] if m in ("fer_doux", "acier") else 1 - .8 * hum if fam in ("fibre", "peau") else 1 - .5 * hum if fam == "bois" else 1.0)
        return max(.1, k)

    # --- un pas -----------------------------------------------------------------
    def vivre(self, mo, p):
        e = p.etat
        p.mieux = {}
        if mo.an > 100:
            self._voisins(mo, p)
        k = 1 - math.exp(-W.PAS / 22)
        # Peu d'hommes armes, nourris par un chef : chacun vaut cher, on lui donne ce qu'il y a de mieux.
        o = e["o"]
        e["vrai"]["prix_homme"] = E.G.ENNEMI["prix_homme"] * (.6 + 1.6 * min(1.0, o["hierarchie"] / 2.5) * (1.2 - o["part_armee"]))
        for c, v in e["vrai"].items():
            if isinstance(v, (int, float)):
                e["vu"][c] += (v - e["vu"][c]) * k
            else:
                e["vu"][c] = v
        self._capacites(mo, p)
        if p.a_refaire or mo.an % 100 == 0:
            mo._prix(p)
            for t in p.tenus.values():
                m = mo.mesurer(p, t.modele)
                t.sans = m is None
                t.mes = m or t.mes
        for t in p.tenus.values():
            t.reste = getattr(t, "reste", 1.0) * math.exp(-W.PAS / 12) if getattr(t, "sans", False) else 1.0
        self._societe(mo, p)
        self._peine(mo, p)
        o, l = e["o"], e["lieu"]
        for f, h in PEINE.items():
            d = max(0.0, h(l, o))
            v = max(1.0, e["val"].get(f, 0.0))
            e["mal"][f] = e["mal"].get(f, .01) + (d / v - e["mal"].get(f, .01)) * k
        libre = min(1.0, o["bras_libres"] / .4)
        for n, mi in p.milieux.items():
            if n not in METIERS:  # un metier ne d'un outil ne pense qu'a cet outil
                f = e["nes"][n]["f"]
                mi.soucis = {f: .02 + 1.5 * e["mal"].get(f, .005) * (1.0 if f in VIE else .2)}
                continue
            share = METIERS[n][1]
            if n not in ("les foyers", "les laboureurs", "les éleveurs", "les tisserandes"):
                share *= .3 + 2.0 * libre
            if n == "le temple":
                share *= .3 + o["hierarchie"]
            if n == "les pêcheurs":
                share *= 2 * l["voie_d_eau"]
            if n == "les forgerons":
                share *= 1.0 if any(self.metal(mo, p)) else .15
            mi.gens = p.pop * share
            # Ce qui fait mal, plus la curiosite de celui qui a l'objet en main tous les jours et un peu de temps.
            envie = .004 + .012 * o["bras_libres"]
            mi.soucis = {f: envie + e["mal"].get(f, .005) * (1.0 if f in VIE else .12) for f in mi_f(mo, mi)}

    @staticmethod
    def metal(mo, p):
        return [m for m in p.prix if mo.N.M[m].famille == "metal"]

    def essais(self, mo, p, mi):
        # L'attention croit lentement avec les gens et les contacts ; le manque la reveille.
        o = p.etat["o"]
        return W.PAS * self.k * .1 * math.log1p(mi.gens / 2) * (.6 + 1.2 * o["marche"]) * sum(sorted(mi.soucis.values())[-6:]) * (1 + .8 * o["science"])

    def regard(self, mo, p, mi):
        # Mille personnes au plus se parlent assez pour qu'une chose vue une fois soit retenue.
        return .06 * min(1.0, (3.0 / max(mi.gens, 1e-6)) ** .6) * (1 + .5 * p.etat["o"]["bras_libres"])

    # --- ce qu'un peuple sait atteindre -------------------------------------------------
    def _capacites(self, mo, p):
        c, o = p.caps, p.etat["o"]
        tete = lambda f: max((t for t in p.par_f.get(f, ()) if t.part.get(f, 0) > .1), key=lambda t: t.part[f], default=None)
        old = c["chaleur"]
        four, vent, tourne, juste = tete("avoir_un_feu_fort"), tete("souffler"), tete("faire_tourner"), tete("tourner_juste")
        lent = lambda k, x: c.__setitem__(k, c[k] + (max(x, c[k] * .97) - c[k]) * (1 - math.exp(-W.PAS / 40)))
        lent("chaleur", max(760.0, four.mes["chaleur"] * (.9 + .1 * four.maitrise) if four else 0))
        lent("air", max(.3, vent.mes.get("air", 0) if vent else 0))
        lent("coulee", min(1200.0, four.mes["contenance"] * .25 * max(0, min(1, (c["chaleur"] - 1000) / 250))) if four else 0)
        lent("force", max(.075, tourne.mes["puissance"] if tourne else 0))
        signes, compte, temps = (min(3.0, p.etat["val"].get(f, 0)) / 3 for f in ("garder_les_signes", "compter", "mesurer_le_temps"))
        if "la_poudre_qui_brule" in p.vus:
            use = sum(t.part.get(f, 0) * (.3 if f in ("feter", "effrayer", "signaler") else 1) for t in p.tenus.values() if t.modele.schema in FORMES for f in t.part)
            loin = max([mo.peuples[n].caps.get("poudre", 0) * .7 for n in p.voisins], default=0)
            q = c.get("poudre", 0)
            c["poudre"] = max(q, loin) + W.PAS * .009 * min(2.0, .25 + use) * (1 - q / 5) * (.6 + .6 * o["science"])
            c["prix_poudre"] = 25 if "terre_a_poudre" in p.terres else 120 - 60 * o["marche"]
        c["mesure"] += (.3 + 1.5 * signes + .8 * compte + .8 * temps + .8 * o["science"] - c["mesure"]) * (W.PAS / 700)
        lent("entente", max(30.0, min(3e4, o["pop_etat"] ** .7)))
        # La main : elle s'exerce, d'autant plus vite que des gens de metier nombreux se parlent.
        # De meilleurs outils font de meilleurs outils : ce qui coupe le mieux ici, a un prix d'artisan.
        coupe = max((min(1.15, mo.N.M[m].props.get("durete", 0) / 6) * min(1.0, (mo.N.M[m].props.get("choc", 0) / 60) ** .5) / (1 + c_ / 60) for m, c_ in p.prix.items() if mo.N.M[m].famille in ("metal", "pierre", "verre", "corne")), default=0)
        tranche = 1.1 * coupe
        art = p.pop * max(.02, o["bras_libres"]) * (.3 + o["marche"])
        for k, haut, plus in (("assemblage", 5.5, 0), ("precision", 5.5, .5 * juste.mes["juste"] if juste else 0), ("purete", 5.0, 0), ("finesse", 5.0, 0)):
            rang = min(haut, .36 * math.log10(1 + art * 6) + plus + tranche + .008 * len(p.tenus) + .25 * signes)
            c[k] += (rang - c[k]) * (W.PAS / (900 if rang > c[k] else 1500))
        if abs(c["chaleur"] - old) > 15 or mo.an % 100 == 0:
            p.a_refaire = True

    def venu_d_ailleurs(self, mo, p):
        """Le commerce : ce que le voisin a, plus la route. Un meilleur chariot ou une voile ouvre des matieres."""
        out, route = {}, p.etat["G"]["cout_tonne_km"] if p.etat["G"] else 2.0
        # Qui a ses propres bois ne fait venir de loin qu'un bois qui plie bien mieux que les siens (pour un arc), pas des planches.
        bois = [mo.N.M[m].props for m in p.ici if mo.N.M[m].famille == "bois"]
        plie = max((b.get("ressort", 0) for b in bois), default=0)
        assez = {m.id for m in mo.N.M.values() if m.famille == "bois" and m.props.get("ressort", 0) < 1.25 * plie} if len(bois) >= 3 else ()
        for nom, ease in p.voisins.items():
            o = mo.peuples[nom]
            for m, c in getattr(o, "prix", {}).items():
                if mo.N.M[m].famille not in ("terre", "liquide", "aliment", "poudre") and m not in assez:
                    x = c * 1.4 + route * 8 * 1500 / ease / 1000 + 5.0 / ease  # seul ce qui vaut son poids voyage
                    if x < 400 and x < out.get(m, 1e9):
                        out[m] = x
        return out

    def contexte(self, mo, p, f):
        if f in ARMES or f in ("effrayer", "signaler", "feter"):
            return p.etat["vu"]
        l, o = p.etat["lieu"], p.etat["o"]
        l["prix"] = p.prix
        ville = max(80.0, o["plus_grande_ville"])
        l["gens"] = min(20000.0, max(80.0, ville * .1))
        l["travail"] = 1.4 - .7 * min(1, o["densite"] / 40)
        l["distance"] = 30 + 200 * o["marche"]
        l["tonnes"] = 20 + 6000 * o["marche"] ** 3
        l["message_km"] = min(1500.0, 20 + o["rayon_tribut"])
        l["messages"] = 30 + 1500 * o["marche"] * o["hierarchie"] / 3
        # Qui veut cent fois le meme texte ? Ceux qui lisent ; le chef d'un grand pays, pour ses ordres ; le temple, pour ses fetes ; le marche, pour ses images.
        l["lecteurs"], l["exemplaires"] = o["lecteurs"], 1 + 300 * o["lecteurs"] * min(1.0, p.pop / 60) + 40 * min(1.0, o["pop_etat"] / 2e5) * o["compte_"] + 25 * o["dieu_juge"] * o["rite_frequent"] + 20 * o["marche"] ** 2
        four = max((t for t in p.par_f.get("avoir_un_feu_fort", ()) if t.part.get("avoir_un_feu_fort", 0) > .1), key=lambda t: t.part["avoir_un_feu_fort"], default=None)
        l["chaleur_voulue"] = 640 if four is None else max(640, four.mes["chaleur"] + 30)  # un peu plus chaud que ce que l'on a
        l["route"] = min(.9, .1 + .25 * o["hierarchie"])
        return l

    def _un_poids(self, p):
        return p.etat["o"]

    # --- des objets aux grandeurs : la societe ne lit que des faits physiques ----------------------
    def _ramasser(self, mo, p):
        """Ce que les usages de ce pays donnent a la societe."""
        e, S = p.etat, copy.deepcopy(p.soc["S"])
        val, o0 = e["val"], e["o"]
        g = lambda f: [t for t in p.par_f.get(f, ()) if t.part.get(f, 0) > .12 and t.reste > .3]
        q = dict(p.soc, S=S)
        w = lambda t, k: t.mes[k] * (.5 + .5 * t.maitrise)
        c = max(1.0, val.get("cultiver", 0))
        for f in S["nourrir"]:  # on ouvre mieux la terre : moins de jours, et des terres lourdes de plus
            if f["ancre"] >= .3:
                f["jours_ha"] = f["jours_ha"] * (.6 + .4 / c ** .8) * (1 + .5 * e["serre"])
                f["repos"] = f["repos"] + (1 - f["repos"]) * .75 * e["serre"] * min(1.0, .15 + (c - 1) / 6)  # quand la terre manque, elle se repose moins, si l'on sait la nourrir
                f["kcal_ha"] = f["kcal_ha"] * (1 + .35 * min(1, c / 8)) * (1 + .5 * min(1, max(0, val.get("monter_l_eau", 0) - 1) / 8) * (1 - e["lieu"]["pluie"]))
        # La terre lourde des vallees ne s'ouvre qu'a une charrue qui la retourne : des champs la ou il n'y en avait pas.
        p.soc["lieu"]["cultivable"] = min(.9, e.setdefault("cult0", p.soc["lieu"]["cultivable"]) * (1 + 1.1 * e["lieu"]["sol_lourd"] * min(1.0, max(0.0, c - 2) / 6)))
        sauve = sum(PEINE[f](e["lieu"], o0) * (1 - 1 / max(1.0, val.get(f, 0))) for f in ("moudre", "filer", "tisser", "cuire_le_repas"))
        q["cuisine"] = max(.06, p.soc["cuisine"] - sauve)
        S["garder"] += [{"nom": t.nom, "sec": 12 / max(.05, 6 * t.mes["perte_sec"] + .2), "humide": 2} for t in g("garder_le_grain")]
        S["garder"] += [{"nom": t.nom, "sec": 8, "humide": t.mes["garde_humide"] / 4.3 * .5, "seche": True} for t in g("garder_la_viande") if "garde_humide" in t.mes]
        for t in g("porter_sur_terre"):
            S["porter_terre"].append({"nom": t.nom, "charge": w(t, "charge"), "hommes": max(1, t.mes["equipe"]), "vitesse": t.mes["km_jour"], "capital": t.mes["cout"] / 8 / max(1, t.mes["vie"]), "bete": .5 * t.mes["betes"], "herbe": False})
        for t in g("porter_sur_l_eau"):
            S["porter_eau"].append({"nom": t.nom, "charge": w(t, "charge"), "hommes": max(1, t.mes["equipe"]), "vitesse": t.mes["km_jour"], "capital": t.mes["cout"] / 8 / max(1, t.mes["vie"])})
        q["cl"], q["ce"] = self._porter(mo, p)
        # Une tour a feu que l'on ne sert plus tous les jours donne encore l'alerte : ce que l'on sait refaire compte toujours.
        for t in p.par_f.get("envoyer_un_message", ()):
            if t.part.get("envoyer_un_message", 0) > .12 and "essai" not in e:
                t.a_servi = True
            if t is e.get("sans_lui") or t.reste <= .3 or not getattr(t, "a_servi", False):
                continue
            jour = (10 if t.mes["nuit"] else 6) * t.mes["sur"]
            entier = 200 / (200 / t.mes["kmh"] + 100 / t.mes["mots_min"] / 60)  # cent mots a deux cents kilometres : un feu file, mais il epelle lentement
            S["dire"].append({"nom": t.nom, "alerte": min(5000, t.mes["kmh"] * jour), "vitesse": min(5000, entier * jour), "mots": min(2000, t.mes["mots"] * t.mes.get("langue", 1))})
        for t in g("garder_les_signes"):
            S["noter"].append({"nom": t.nom, "prix": max(1.0, 9000 / max(20, t.mes["signes_h"]) + t.mes["kg_mille"] * .3)})
            S["lire"].append({"nom": t.nom, "jours": max(60, t.mes["apprentissage"])})
            if t.mes["langue"] >= 1:  # un scribe recopie un livre de deux cents pages : soixante-dix mille mots
                S["copier"].append({"nom": t.nom, "prix": 8.75 * (1000 / max(20, t.mes["signes_h"]) + t.mes["kg_mille"] * (.3 + p.prix.get(t.modele.choix.get("support"), 1.0)))})
        for t in g("copier_les_signes"):
            v = V.copier_les_signes(t.mes, self.contexte(mo, p, "copier_les_signes"))  # la meme valeur que celle du choix : la planche se paie, meme pour dix livres
            if v > 0:
                S["copier"].append({"nom": t.nom, "prix": 8.75 * max(.01, 1.5 * e["lieu"]["travail"] * t.mes["juste"] / v - .02 + t.mes["livre_kg"] * p.prix.get(t.modele.choix.get("support"), 1.0)) / (.4 + .6 * t.maitrise)})
        for t in g("mesurer_le_temps"):
            S["mesurer"].append({"nom": t.nom, "err": .02 + .08 * min(1, t.mes["erreur"] / 60)})
        for t in g("eclairer"):
            S["eclairer"].append({"nom": t.nom, "prix": .1 / max(1, val["eclairer"])})
        for t in g("s_abriter"):
            S["abriter"].append({"nom": t.nom, "perdus": max(.05, .14 / max(1, val["s_abriter"]) ** .5)})
        for f in ("moudre", "filer", "tisser", "faire_tourner", "avoir_un_feu_fort", "scier", "battre"):
            for t in g(f):
                S["ouvrer"].append({"nom": t.nom, "part": .04 * t.part[f], "gens": max(1, t.mes["equipe"] * 2), "outil": min(4000, t.mes["cout"] / 8 / max(1, t.mes["equipe"])), "visible": 40 if t.mes.get("moteur") in ("eau", "vent", "vapeur") else 7, "force": .3})
        # Un combattant, c'est une arme, PUIS une protection, puis une armure, si l'on peut les payer : un bouclier seul ne fait pas un homme d'armes.
        plus = lambda t, x, prix, an, nb: {"prix": prix + t.mes["cout"] / 8, "annees": an, "nombre": nb, "puissance": x * t.mes["couvre"], "nom": t.nom}
        garde = max((plus(t, .5 * min(2, t.mes["pare"]), 4, .4, 1.0) for t in g("se_proteger")), key=lambda x: x["puissance"], default=None)
        armure = max((plus(t, .6 * min(4, t.mes["pare"]), 12, .8, .85) for t in g("se_vetir")), key=lambda x: x["puissance"], default=None)
        for f in ("tuer_au_loin", "rompre_une_ligne", "percer_l_armure", "tirer_en_marche"):
            for t in g(f):
                if "couvre" in t.mes and "perce" not in t.mes and "allure" not in t.mes:
                    continue
                x = G.societe(t.mes)
                w_ = {"nom": t.nom, "prix": max(1, x["prix_par_homme"] / 8), "annees": max(.05, x["jours_pour_apprendre"] / 300), "nombre": 1.0 + .4 * (t.mes.get("portee", 0) > 40), "puissance": 1 + .35 * math.log1p(max(0, val.get(f, 0)) / E.REF[f])}
                S["frapper"].append(w_)
                for piece in (garde, armure):
                    if piece:
                        w_ = {"nom": w_["nom"], "prix": w_["prix"] + piece["prix"], "annees": max(w_["annees"], piece["annees"]), "nombre": w_["nombre"] * piece["nombre"], "puissance": w_["puissance"] + piece["puissance"]}
                        S["frapper"].append(w_)
        # Les murs : LA MEME valeur que celle dont les gens se servent pour choisir, chacun pour sa part. Une fosse en eau vaut 15.
        ctx, L = self.contexte(mo, p, "tenir_un_mur"), [t for t in p.par_f.get("tenir_un_mur", ()) if t.part.get("tenir_un_mur", 0) > .01]
        moyen = sum(t.part["tenir_un_mur"] * max(0.0, mo.N.F["tenir_un_mur"][0](t.mes, ctx) or 0.0) * (.4 + .6 * t.maitrise) * t.reste for t in L)
        vieux, grand = max(S["murer"], key=lambda x: x["tenue"] / x["batir"]), max(L, key=lambda t: t.part["tenir_un_mur"], default=None)
        r0 = .85 * vieux["tenue"] / vieux["batir"]
        S["murer"] = [{"nom": grand.nom if grand and 2.8 * moyen / 15 > r0 else vieux["nom"], "batir": 300, "tenue": 300 * max(r0, 2.8 * moyen / 15), "contact": grand.mes.get("hauteur", 0) < 5 if grand else vieux["contact"]}]
        for t in g("briser_un_mur"):
            S["ouvrir"].append({"nom": t.nom, "force": 1 + .35 * math.log1p(max(0, val.get("briser_un_mur", 0))), "mise": max(600, t.mes["cout"] / 8 * 20 + t.mes["equipe"] * 60)})
        for t in g("percer_la_terre"):
            if t.modele.schema == "roche_ouverte":
                S["creuser"].append({"nom": t.nom, "terre": .3, "roche": 12 / (1 + p.caps.get("poudre", 0))})
        q["ecrite"] = min(.6, .5 * min(1, max(0, val.get("garder_les_signes", 0) - .8) / 3))
        q["savoir"] = p.soc["savoir"] + 9 * len(p.tenus)
        p.soc["lieu"]["cavaliers"] = min(1, e["vrai"]["cavaliers"])
        return q

    def _societe(self, mo, p):
        e = p.etat
        o0, q = e["o"], self._ramasser(mo, p)
        B = C.grandeurs(q)
        e["Sq"], e["Bq"] = q, dict(B)
        B = self.suites(p, q, B)
        melange = sum(self.lien(p, mo.peuples[n], x) * (.4 + mo.peuples[n].etat["o"]["marche"]) for n, x in p.voisins.items())
        p.soc["lieu"].update(ordre=e["ordre"], colere=e["colere"], melange=min(1.0, .25 + .5 * melange * (.3 + o0["marche"])))
        k = 1 - math.exp(-W.PAS / 45)
        e["G"] = {n: math.exp((1 - k) * math.log(max(1e-4, e["G"][n])) + k * math.log(max(1e-4, B[n]))) for n in B}
        o = C.juger(e["G"], p.soc["lieu"], e["curs"], densite=e["densite"], dt=0)
        aise = o["densite_permise"] / e["densite"] - 1
        o = C.juger(e["G"], p.soc["lieu"], e["curs"], densite=e["densite"], aise=aise, dt=W.PAS)
        e["curs"] = {n: o[n] for n in C.ETATS + ["impot"]}
        top = C.plafond(o, e["G"])
        gr = min(1.2, max(.3, o["croissance"])) / 100 * .3
        e["densite"] *= math.exp((gr * (1 - e["densite"] / top) if e["densite"] < top else -.006 * min(1, 2 * (e["densite"] / top - 1))) * W.PAS)
        # Vivre sous la menace, ou d'une mauvaise annee a l'autre, coute des gens.
        e["densite"] *= math.exp(-(.0016 * max(0.0, e["menace"] - .25) + .0012 * max(0.0, o["choc"] - 1)) * W.PAS)
        e["fuite"] = e.get("fuite", 0) * math.exp(-W.PAS / 30)
        p.pop = max(1.0, e["densite"] * p.soc["lieu"]["territoire"] / 1000 / 5)
        self._raconter(mo, p, self._lire(o))
        e["o"] = o

    def _porter(self, mo, p):
        """Ce que coute une tonne sur un kilometre : LA MEME valeur que celle dont les gens se servent pour choisir."""
        ctx = self.contexte(mo, p, "porter_sur_terre")
        def moyen(L, seul):
            tot = sum(a for a, _x in L)
            return math.exp((sum(a * math.log(x) for a, x in L) + max(0.0, 1 - tot) * math.log(seul)) / max(1.0, tot))
        terre = [(t.part["porter_sur_terre"], min(5.0, .30 * x / (.4 + .6 * t.maitrise))) for t in p.par_f.get("porter_sur_terre", ()) if t.part.get("porter_sur_terre", 0) > .01 and (x := V._tkm_terre(t.mes, ctx))]
        eau = [(t.part["porter_sur_l_eau"], 1.03 / max(.5, x * (.4 + .6 * t.maitrise))) for t in p.par_f.get("porter_sur_l_eau", ()) if t.part.get("porter_sur_l_eau", 0) > .01 and (x := V.porter_sur_l_eau(t.mes, ctx))]
        gue = 1 - .15 * min(1.0, D.log1(p.etat["val"].get("passer_la_riviere", 0) - 1) / 3)
        return moyen(terre, 3.29) * gue, moyen(eau, 1.03)

    def _raconter(self, mo, p, o):
        """Un seuil passe : la cause se CALCULE. On remet chaque nombre comme il etait il y a trois cents ans, un a un ;
        celui qui annule le plus le changement est la cause. Puis on cherche l'objet dont le retrait l'annule aussi.
        Quand rien n'explique, on le dit."""
        e, lieu = p.etat, p.soc["lieu"]
        autres = {"ordre": e["ordre"], "melange": lieu["melange"], "densite": e["densite"], "colere": e["colere"]}
        photo_ = (mo.an, dict(e["G"]), autres, dict(e["val"]))
        if e["snap"] is None:
            e["snap"] = [photo_]
        for i, (s, haut, bas, monte, tombe) in enumerate(SIGNES):
            was = e["signes_soc"].get(i)
            if mo.an < 200:
                was = None
            now = True if o[s] > haut else False if o[s] < bas else was
            if was is None or now == was or now is None:
                e["signes_soc"][i] = bool(now) if was is None else was
                continue
            e["signes_soc"][i] = now
            avant = min(e["snap"], key=lambda x: abs(x[0] - (mo.an - 300)))
            dernier = e.setdefault("snap_s", {}).get(i)  # depuis le dernier changement, s'il est plus recent
            _an, G0, A0, V0 = dernier if dernier and dernier[0] > avant[0] else avant
            e["snap_s"][i] = photo_
            sens = 1 if now else -1
            def voir(G, a):
                return self._lire(C.juger(G, dict(lieu, ordre=a["ordre"], melange=a["melange"], colere=a["colere"]), None, densite=a["densite"]))[s]
            ref, best = voir(e["G"], autres), (0.0, None, None)
            for n, v in e["G"].items():
                if abs(math.log(max(1e-4, v) / max(1e-4, G0[n]))) > .08:
                    d = (ref - voir(dict(e["G"], **{n: G0[n]}), autres)) * sens
                    if d > best[0]:
                        best = (d, "G", n)
            for n, v in autres.items():
                if abs(math.log(max(1e-3, v) / max(1e-3, A0[n]))) > .08:
                    d = (ref - voir(e["G"], dict(autres, **{n: A0[n]}))) * sens
                    if d > best[0]:
                        best = (d, "A", n)
            t = None
            if s in C.ETATS and mo.an - e["tombe"] <= 100:
                mot = "le pouvoir est tombé, tout se refait"
            elif best[2] is None or best[0] < .02 * max(abs(ref), .1):
                mot = "on ne sait pas pourquoi"
            elif best[1] == "A":
                haut_ = autres[best[2]] > A0[best[2]]
                mot = {"ordre": ("le pouvoir se relève", "le pouvoir s'affaiblit"), "melange": ("des gens de partout se rencontrent", "on ne voit plus d'étrangers"), "densite": ("les gens sont plus nombreux", "les gens sont moins nombreux"), "colere": ("la colère monte", "la colère retombe")}[best[2]][not haut_]
            else:
                n = best[2]
                up = e["G"][n] > G0[n]
                t = self._objet(p, n, up, V0)
                mot = f"{NOMS.get(n, n)} {'monte' if up else 'baisse'}" + (f" : {t.nom}" if t else "")
            e.setdefault("n_dit", {})[s] = mo.dire(p, "societe", (monte if now else tombe) + f". [{mot}]", (t.fait if t else e.get("n_dit", {}).get("pouvoir", 0) if "pouvoir" in mot else 0,), ("societe", s))
        if mo.an % 100 == 0:
            e["snap"] = (e["snap"] + [photo_])[-6:]

    def _objet(self, p, n, up, V0):
        """L'objet dont le retrait annule le mouvement de ce nombre, dans le bon sens."""
        e, best = p.etat, (.04, None)
        q, B = e["Sq"], e["Bq"]
        for f in LIT.get(n, ()):
            for t in p.par_f.get(f, ()):
                if not t.fait or t.part.get(f, 0) < .1:
                    continue
                if f in ("porter_sur_terre", "porter_sur_l_eau") and n == "cout_tonne_km" or f in ("cultiver", "moudre", "filer", "tisser", "monter_l_eau"):
                    d = .3 * t.part[f] * math.log(max(.2, e["val"].get(f, 1)) / max(.2, V0.get(f, 1))) * (-1 if up else 1)  # mieux faire : moins de bras, moins de terre, moins cher
                else:
                    X = C.grandeurs(dict(q, S={k: [z for z in L if z.get("nom") != t.nom] or L for k, L in q["S"].items()}))
                    d = math.log(max(1e-4, B[n]) / max(1e-4, X[n])) * (1 if up else -1)
                if d > best[0]:
                    best = (d, t)
        return best[1]

    def ce_que_cela_change(self, mo, p, f, t):
        """Ce que l'objet change dans le pays, le jour ou il l'emporte : le meme pays, le meme jour, avec lui seul pour ce
        besoin, puis avec ce que l'on avait avant. Rien n'est ecrit d'avance : on compare les nombres."""
        e, L = p.etat, p.par_f.get(f, ())
        autres = [u for u in L if u is not t]
        ctx, fn = dict(self.contexte(mo, p, f)), mo.N.F[f][0]
        vaut = lambda us: max((max(0.0, fn(u.mes, ctx) or 0.0) * (.4 + .6 * u.maitrise) * u.reste for u in us), default=0.0)
        garde = {k: e[k] for k in ("mer", "fertile", "serre", "val")}, dict(p.soc["lieu"]), {id(u): u.part.get(f) for u in L}

        def monde(us, tot):
            for u in L:
                u.part[f] = (garde[2][id(u)] or 0) / tot if u in us else 0.0
            e["val"] = dict(garde[0]["val"], **{f: vaut(us)})
            B = self.suites(p, q := self._ramasser(mo, p), C.grandeurs(q))
            lieu = dict(p.soc["lieu"])
            e.update(garde[0]); p.soc["lieu"].clear(); p.soc["lieu"].update(garde[1])
            o = C.juger(B, lieu, e["curs"], densite=e["densite"], dt=0)
            return dict(o, **B)
        e["essai"] = True
        try:
            avec = monde([t], max(1e-6, garde[2][id(t)] or 0))
            e["sans_lui"] = t
            sans = monde(autres, max(1e-6, sum(garde[2][id(u)] or 0 for u in autres)))
        finally:
            e.pop("sans_lui", None), e.pop("essai", None)
            for u in L:
                if garde[2][id(u)] is None:
                    u.part.pop(f, None)
                else:
                    u.part[f] = garde[2][id(u)]
        out = []
        for k, (genre, seuil, plus, moins) in EFFETS.items():
            a, b = avec[k], sans[k]
            if genre == "part":  # sur cent
                d = 100 * (a - b)
                if abs(d) >= seuil and round(abs(d)) >= 1:
                    out.append((abs(d) / seuil, (plus if d > 0 else moins).format(f"{abs(d):.0f}").replace("1 personnes de plus sur cent vivent", "une personne de plus sur cent vit").replace("1 personnes de moins sur cent vivent", "une personne de moins sur cent vit").replace("1 choses de plus sur cent s'achètent au lieu de se faire", "une chose de plus sur cent s'achète au lieu de se faire").replace("1 choses de moins sur cent s'achètent", "une chose de moins sur cent s'achète")))
            else:
                r = max(1e-6, a) / max(1e-6, b)
                if abs(math.log(r)) >= math.log(1 + seuil / 100):
                    x = f"{max(r, 1 / r):.1f} fois".replace(".", ",").replace(",0 ", " ") if max(r, 1 / r) >= 2 else f"{abs(r - 1) * 100:.0f} %"
                    out.append((abs(math.log(r)) / math.log(1 + seuil / 100), (plus if r > 1 else moins).format(x)))
        return [x for _s, x in sorted(out, reverse=True)[:3]]

    def frein(self, mo, p, f):
        o = p.etat["o"]
        return max(.35, 1 - .35 * o["interdits"] - .25 * min(1, o["hierarchie"] / 4) + .5 * o["marche"])

    def cause_souci(self, mo, p, f):
        c = p.etat["causes"]
        return {"arreter_les_cavaliers": c.get("cavaliers", 0), "briser_un_mur": c.get("mur", 0), "percer_l_armure": c.get("armure", 0), "tuer_au_loin": c.get("armure", 0), "se_proteger": c.get("perce", 0), "se_vetir": c.get("perce", 0), "tenir_un_mur": c.get("coup", 0)}.get(f, 0)

    def ouvert(self, mo, o, p, quoi):
        tenu = max(p.etat["sous"].get(o.nom, 0), o.etat["sous"].get(p.nom, 0))  # celui qui commande et celui qui obeit se voient tous les jours
        return (.35 + 1.2 * o.etat["o"]["marche"] * p.etat["o"]["marche"]) * (1 + 1.5 * min(p.etat["mer"], o.etat["mer"])) * (1 + 2 * tenu + 3 * min(1.0, o.etat.get("fuite", 0)))

    def valeur_commune(self, mo, p, f, t):
        return mo.valeur(p, None, f, t.mes, t.maitrise) * getattr(t, "reste", 1.0)

    def domine(self, mo, p, f, t):
        vu = p.etat["vu"]
        if f == "arreter_les_cavaliers" and vu["cavaliers"] < .04 or f == "percer_l_armure" and vu["armure"] < .5 or f == "briser_un_mur" and vu["mur_h"] < 1:  # rien de tel en face : rien a raconter
            return
        old = p.etat["dom"].get(f)
        if old != t.nom:
            self.neuf(mo, p, f, t)
        p.etat["dom"][f] = t.nom
        if old != t.nom and p.etat["val"].get(f, 0) > (1.3 if f in VIE else 0):
            why, key = self.raison(mo, p, f, t, old)
            n = mo.dire(p, "usage", f"{mo.N.POUR.get(f, f).capitalize()} : {t.nom}" + (f" (avant : {old})." if old else ".") + why, (t.fait, self.cause_souci(mo, p, f)), ("usage", f, key, t.modele.schema))
            t.fait = t.fait or n
            if n and mo.an > 100:
                x = self.ce_que_cela_change(mo, p, f, t)
                if x:
                    mo.effets[n] = x

    @staticmethod
    def raison(mo, p, f, t, old):
        """Ce qui a DECIDE, calcule : on remet la situation au milieu, un trait a la fois. Si l'ancien objet gagne
        alors, ce trait est la raison. Sinon le neuf est meilleur partout."""
        o = max((u for u in p.par_f.get(f, ()) if u.nom == old), key=lambda u: u.part.get(f, 0), default=None)
        if o is None:
            return "", ""
        ctx, fn = dict(mo.soc.contexte(mo, p, f)), mo.N.F[f][0]
        val = lambda u, c: max(1e-9, fn(u.mes, c) or 0.0) * (0.4 + 0.6 * u.maitrise)
        base = val(t, ctx) / val(o, ctx)
        if self_gout(p, o) < .85 < base * self_gout(p, t) / self_gout(p, o):
            return " On n'en voulait plus : le malheur était venu avec.", "accuse"
        best = (0.97, "", "")
        for k, (neutre, haut, bas) in DECIDE.items():
            v = ctx.get(k)
            if not isinstance(v, (int, float)) or abs(v - neutre) < .12 * max(abs(neutre), .5):
                continue
            x = val(t, dict(ctx, **{k: neutre})) / val(o, dict(ctx, **{k: neutre}))
            if x < best[0]:
                best = (x, haut if v > neutre else bas, k)
        if best[1]:
            return f" Décidé par : {best[1]}.", best[2]
        if o.reste < .5:
            return " L'ancien ne peut plus se faire : une matière manque.", "manque"
        return (f" Vaut {base:.1f} fois l'ancien.".replace(".", ",", 1) if base < 10 else " Bien meilleur que l'ancien.", "mieux") if base > 1.08 else (" À peine différent : on prend ce que l'on a sous la main.", "pareil") if base > .95 else (" On ne sait pas pourquoi.", "")


# Ce qui peut decider : la valeur du milieu, puis ce que l'on dit quand il y en a plus, ou moins.
DECIDE = {
    "pluie": (.4, "la pluie", "le temps sec"), "froid": (.4, "le froid", "l'hiver doux"), "chaud": (.4, "la chaleur", "l'air frais"), "sol_lourd": (.4, "la terre lourde", "la terre légère"), "terre_rare": (.3, "le manque de terre", "la terre à volonté"),
    "eau": (.7, "les rivières fortes", "le manque de rivières"), "pente": (.4, "la pente", "le pays plat"), "vent": (.5, "le vent", "le manque de vent"), "foin": (1.0, "l'herbe rare pour les bêtes", "l'herbe partout"), "prix_feu": (.08, "le bois cher", "le bois partout"),
    "voie_d_eau": (.6, "l'eau qui porte partout", "le manque d'eau pour porter"), "route": (.35, "les bons chemins", "le manque de chemins"), "neige": (0.0, "la neige", ""), "houle": (.5, "la houle", "la mer calme"), "champs": (5.0, "les grands champs", "les petits champs"),
    "travail": (1.0, "les bras rares", "les bras nombreux"), "gens": (500, "les villes, qui achètent beaucoup", "les petits villages"), "tonnes": (300, "le commerce, qui charge beaucoup", "le peu à porter"), "distance": (60, "les longues routes", "les courts chemins"), "lecteurs": (.05, "les gens qui lisent", "le peu de lecteurs"),
    "message_km": (200, "le pays, trop grand pour la voix", "le petit pays"), "messages": (300, "les ordres nombreux", "le peu de messages"),
    "armure": (.8, "l'armure de l'ennemi", "l'ennemi sans armure"), "cavaliers": (.1, "les cavaliers d'en face", "l'absence de cavaliers"), "mur_h": (4.0, "les murs hauts d'en face", "les murs bas d'en face"), "mur_ep": (1.5, "les murs épais d'en face", "les murs minces d'en face"), "perce": (1.5, "les armes d'en face", "les armes faibles d'en face"),
    "coup": (100.0, "les coups contre nos murs", "l'ennemi qui ne casse pas les murs"), "prix_homme": (1500.0, "le petit nombre d'hommes armés, qui valent cher", "la foule d'hommes armés, à équiper pour peu"),
}
MOTS = {"bras_nourriture": "moins de bras aux champs", "terre_par_bouche": "la terre nourrit plus", "recolte_saisissable": "une récolte que l'on peut prendre", "mois_reserve": "des réserves", "cout_tonne_km": "le prix de porter", "rayon_vivres": "jusqu'où les vivres suivent", "vitesse_nouvelle": "la vitesse des nouvelles",
        "vitesse_alerte": "l'alerte", "prix_combattant": "le prix d'un homme armé", "annees_combattant": "le temps qu'il faut pour former un combattant", "avantage_nombre": "le nombre compte", "mur_contre_assaut": "les murs contre l'assaut", "mise_decisive": "ce que coûte une guerre", "atelier_min": "de grands ateliers", "outil_par_tete": "des outils qui coûtent",
        "savoir_a_porter": "trop à savoir pour un seul", "prix_noter": "le prix de noter", "prix_copie": "le prix d'une copie", "temps_lire": "le temps d'apprendre à lire", "precision_mesure": "la mesure", "part_ecrite": "ce qui s'écrit", "qui_peut_faire": "qui peut faire le travail", "travail_visible": "un travail que l'on voit", "alea_recolte": "les mauvaises années", "cout_partir": "ce que l'on perd en partant", "usure_nature": "la terre s'use"}
LIT = {"bras_nourriture": ("cultiver", "moudre", "filer", "tisser", "monter_l_eau"), "terre_par_bouche": ("cultiver", "monter_l_eau"), "mois_reserve": ("garder_le_grain", "garder_la_viande"), "recolte_saisissable": ("garder_le_grain",), "cout_tonne_km": ("porter_sur_terre", "porter_sur_l_eau"), "rayon_vivres": ("porter_sur_terre", "porter_sur_l_eau"),
       "vitesse_nouvelle": ("envoyer_un_message",), "mots_nouvelle": ("envoyer_un_message",), "vitesse_alerte": ("envoyer_un_message",), "prix_combattant": ("tuer_au_loin", "rompre_une_ligne", "percer_l_armure"), "annees_combattant": ("tuer_au_loin", "rompre_une_ligne", "tirer_en_marche"), "avantage_nombre": ("tuer_au_loin",), "mur_contre_assaut": ("tenir_un_mur", "briser_un_mur"),
       "mise_decisive": ("briser_un_mur",), "atelier_min": ("faire_tourner", "avoir_un_feu_fort"), "outil_par_tete": ("moudre", "filer", "tisser", "faire_tourner", "avoir_un_feu_fort"), "travail_visible": ("moudre", "faire_tourner"), "prix_noter": ("garder_les_signes",), "part_ecrite": ("garder_les_signes",), "temps_lire": ("garder_les_signes",), "prix_copie": ("copier_les_signes",), "precision_mesure": ("mesurer_le_temps",)}
_MF = {}


NOMS = {"bras_nourriture": "la part des bras aux champs", "terre_par_bouche": "la terre qu'il faut par bouche", "recolte_saisissable": "ce qu'un chef peut prendre de la récolte", "mois_reserve": "la durée des réserves", "alea_recolte": "le risque de mauvaise récolte", "cout_tonne_km": "le prix de porter", "rayon_vivres": "le chemin que font les vivres",
        "vitesse_nouvelle": "la vitesse des nouvelles", "mots_nouvelle": "ce qu'une nouvelle peut dire", "vitesse_alerte": "la vitesse de l'alerte", "prix_combattant": "le prix d'un homme armé", "annees_combattant": "le temps qu'il faut pour former un combattant", "avantage_nombre": "l'avantage du nombre", "mur_contre_assaut": "la force des murs",
        "mise_decisive": "le prix d'un siège", "atelier_min": "la taille des ateliers", "outil_par_tete": "le prix des outils", "savoir_a_porter": "tout ce qu'il faut savoir", "qui_peut_faire": "la part des gens qui peuvent faire le travail", "travail_visible": "le travail que l'on voit de loin", "prix_noter": "le prix de noter", "prix_copie": "le prix d'une copie",
        "temps_lire": "le temps d'apprendre à lire", "precision_mesure": "l'erreur des mesures", "part_ecrite": "la part de ce qui s'écrit", "cout_partir": "ce que l'on perd en partant", "usure_nature": "l'usure de la terre", "gisement_rare": "le prix de ce qui est rare", "ecart_naissances": "le temps entre deux enfants", "prix_verifier": "le prix de vérifier"}


def self_gout(p, t):
    g = p.etat["gout"].get(t.modele.schema)
    return g[0] if g else 1.0


def mi_f(mo, mi):
    if mi.gestes not in _MF:
        _MF[mi.gestes] = [f for f in mo.N.F if f not in E.MER and f in mo.N.SERT and any(set(s.metier) & set(mi.gestes) for s in mo.N.SERT[f])]
    return _MF[mi.gestes]


N = Nature(poudre=True)
N.POUR = {**E.N.POUR, **N.POUR}


def bifurquer(mo, graine, fin, change=None, voir=None):
    """Le meme passe, jusqu'a aujourd'hui ; puis un autre tirage, et peut-etre un seul fait change."""
    new = copy.deepcopy(mo, {id(N): N})
    new.h = random.Random(graine)
    if change:
        change(new)
    while new.an < fin:
        new.pas()
        if voir:
            voir(new)
        if new.an % 100 == 0:
            new.suite.append((new.an, {n: photo(new, q) for n, q in new.peuples.items()}))
    return new


def montrer_la_poudre(nom):
    """Ce peuple la voit bruler, un jour, au temple."""
    def f(mo):
        p = mo.peuples[nom]
        p.terres.add("terre_a_poudre")
        p.vus["la_poudre_qui_brule"] = mo.dire(p, "vu", "Un mélange du temple a brûlé d'un coup, avec un grand bruit.", (), ("vu", "la_poudre_qui_brule"))
    return f


def monde(graine, fin=6000, pas=20, peuples=None, k=1.0, seuls=False, poudre=()):
    W.PAS = pas
    ps = []
    for nom in peuples or MONDE:
        v = {} if seuls else {a: b for a, b in MONDE[nom][4].items() if a in (peuples or MONDE)}
        ps.append(W.Peuple(nom, MONDE[nom][0], 10, dict(ATELIER["feu de camp"]), {"menace": .15, "conquete": .05}, v))
    mo = Monde(N, Societe(k), ps, graine, debut=0)
    mo.suite = []
    for n in poudre:  # les pays ou cette terre se trouve
        mo.peuples[n].terres.add("terre_a_poudre")
    while mo.an < fin:
        mo.pas()
        if mo.an % 500 == 0:
            mo.suite.append((mo.an, {n: photo(mo, q) for n, q in mo.peuples.items()}))
    return mo


def photo(mo, q):
    o = q.etat["o"]
    return {"dom": {f: (t.modele.schema, t.nom, round(q.etat["val"].get(f, 0), 1), t.modele.schema + "|" + "|".join(str(v) for _k, v in sorted(t.modele.variantes.items())), "|".join(sorted({mo.N.M[m].famille for m in t.modele.choix.values() if m}))) for f in q.par_f if (t := max((t for t in q.par_f[f] if t.part.get(f)), key=lambda t: t.part[f], default=None))}, "caps": {k: round(v, 2) for k, v in q.caps.items()}, "pop": round(q.pop * 5), "ville": round(o["plus_grande_ville"]), "etat": round(o["pop_etat"]),
            "hier": round(o["hierarchie"], 2), "urbain": round(o["urbain"], 3), "impot": max(o["impot"], key=o["impot"].get), "curs": {k: round(o["contrainte_" if k == "contrainte" else k], 2) for k in C.ETATS}, "metaux": Societe.metal(mo, q), "tenus": len(q.tenus), "ordre": round(q.etat["ordre"], 2), "chutes": q.etat["chutes"], "sous": {n: round(x, 2) for n, x in q.etat["sous"].items() if x > .05}, "metiers": sorted(q.etat["nes"]), "fertile": round(q.etat["fertile"], 2), "menace": round(q.etat["menace"], 2), "mer": round(q.etat["mer"], 2), "lecteurs": round(o["lecteurs"], 2), "tension": round(o["tension"], 2)}


if __name__ == "__main__":
    a = sys.argv + ["", "", ""]
    if a[1] == "recit":
        import time
        t0 = time.time()
        mo = monde(int(a[2] or 1), int(a[3] or 3000))
        for f in mo.faits:
            if f.genre in ("usage", "societe", "matiere", "monde", "destin", "metier", "idee") and f.an > 40:
                print(f"{f.an:5d} {f.peuple:13s} {f.genre:8s} {f.texte}")
        for an, s in mo.suite[-1:]:
            for n, q in s.items():
                print(an, n, {k: v for k, v in q.items() if k != "dom"})
        print(round(time.time() - t0, 1), "s", len(mo.faits), "faits")
