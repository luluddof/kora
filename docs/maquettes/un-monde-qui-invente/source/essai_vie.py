"""ESSAI DES OBJETS DE LA VIE.   python essai_vie.py [controle|reel|pays|rares]

controle : tire des milliers d'objets au hasard dans chaque schema (erreurs, temps, noms, places vides).
reel     : des objets que l'on connait, la valeur du code a cote de la vraie, l'ecart.
pays     : cinq pays, un atelier ; pour chaque usage, l'objet que CE lieu choisit.
"""
import itertools
import math
import random
import re
import sys
import time

import schemas_vie as V
from base import CAPS, GESTES, cout_matieres
from essai_matiere import ATELIER, PAYS
from matieres import MATIERES
from procedes import PROCEDES

M = {m.id: m for m in MATIERES}
S = {s.id: s for s in V.SCHEMAS}
HAUT = dict(ATELIER["pays de hauts fours"], precision=3.6, mesure=3.5, force=50)


_OK = {}


def possibles(s, mats=None):
    """{place: matieres possibles} pour ce schema, avec ces matieres (calcule une fois)."""
    k = (s.id, mats)
    if k not in _OK:
        _OK[k] = {}
        for pl in s.places:
            ok = [m for m in (mats or M) if M[m].famille in pl.familles and (pl.test is None or pl.test(M[m].props))]
            _OK[k][pl.nom] = sorted(ok + [""] * max(1, len(ok) // 3) if pl.vide else ok)
    return _OK[k]


def tirer(s, h, mats=None):
    """Un objet au hasard dans ce schema : (choix, dims, variantes) ou None."""
    ok = possibles(s, mats)
    if not all(ok.values()):
        return None
    c = {k: h.choice(v) for k, v in ok.items()}
    return c, {k: h.choice(v) for k, v in s.dims.items()}, {k: h.choice(v) for k, v in s.variantes.items()}


def controle(n=6000):
    h, bad, tot = random.Random(3), [], 0
    for s in V.SCHEMAS:
        if s.principe not in V.PRINCIPES:
            bad.append(f"{s.id} : principe inconnu {s.principe}")
        bad += [f"{s.id} : usage sans valeur {f}" for f in s.sert if f not in V.FONCTIONS]
        bad += [f"{s.id} : geste inconnu {g}" for g in s.metier if g not in GESTES]
        bad += [f"{s.id} : organe inconnu {o}" for o in s.organes if o not in V.ORGANES]
    for i, (_p, ge, co) in V.PRINCIPES.items():
        bad += [f"{i} : geste inconnu {g}" for g in ge if g not in GESTES] + [f"{i} : capacite inconnue {k}" for k in co.get("caps", {}) if k not in CAPS]
    for (sid, var, val), org in V.PREND.items():
        if var in S[sid].variantes and val not in S[sid].variantes[var] or var not in S[sid].variantes or org not in V.ORGANES:
            bad.append(f"PREND : {sid}, {var}, {val}")
        if not any(org in s.organes for s in V.SCHEMAS):
            bad.append(f"organe que personne ne donne : {org}")
    print(f"{'schema':18}{'possibles':>10}{'modeles':>9}{'noms':>7}{'us':>7}   un exemple")
    for s in V.SCHEMAS:
        ok, names = [], {}
        for _ in range(n):
            x = tirer(s, h)
            if x is None:
                bad.append(f"{s.id} : une place ne se remplit jamais")
                break
            try:
                m = s.mesures(*x, HAUT, M)
            except Exception as e:  # noqa: BLE001
                bad.append(f"{s.id} : {type(e).__name__} {e} {x}")
                break
            if m is None:
                continue
            ok.append((x, m))
            nom = s.nom(x[0], x[1], x[2], m, M)
            names[nom] = names.get(nom, 0) + 1
            for k, v in m.items():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)) or k in ("cout", "vie", "poids", "debit", "equipe") and v < 0:
                    bad.append(f"{s.id} : {k} = {v} {x}")
            for f in s.sert:
                v = V.FONCTIONS[f][0](m, {})
                if not isinstance(v, (int, float)) or math.isnan(v) or v < 0:
                    bad.append(f"{s.id} : {f} vaut {v}")
        vides = [x for x in names if re.search(r"  |\bde [aeiouyhéèêîô]|\bau [aeiouyhéèêîô]|\bd'à|^ | $", x)]
        bad += [f"{s.id} : nom bizarre « {x} »" for x in vides[:2]]
        # Combien d'objets differents : la part possible, fois toutes les combinaisons.
        comb = 1
        for pl in s.places:
            comb *= len([1 for m in M.values() if m.famille in pl.familles and (pl.test is None or pl.test(m.props))]) + pl.vide
        for v in itertools.chain(s.dims.values(), s.variantes.values()):
            comb *= len(v)
        tot += comb * len(ok) / n
        lot, us = [x for x, _m in ok[:300]], 1e9
        for _ in range(15):  # le meilleur de quinze passages : la machine fait autre chose en meme temps
            t = time.perf_counter()
            for x in lot:
                s.mesures(*x, HAUT, M)
            us = min(us, (time.perf_counter() - t) / max(1, len(lot)) * 1e6)
        if us > 20:
            bad.append(f"{s.id} : trop lent, {us:.0f} us")
        if len(names) < 5 and s.id not in ("cage",):
            bad.append(f"{s.id} : seulement {len(names)} noms")
        print(f"{s.id:18}{len(ok) / n:10.0%}{comb * len(ok) / n:9.0f}{len(names):7}{us:7.1f}   {h.choice(sorted(names)) if names else '-'}")
    print(f"\n{len(V.SCHEMAS)} schemas, {len(V.PRINCIPES)} principes, {len(V.FONCTIONS)} usages, {tot / 1e6:.1f} millions d'objets possibles")
    print("tout colle" if not bad else "A CORRIGER :\n  " + "\n  ".join(bad[:40]))
    return bad


# --- LES OBJETS REELS -------------------------------------------------------------------------------------------
C = lambda **k: dict(dict(chaleur=1200, air=1.5, coulee=30, finesse=2, purete=1.5, precision=1.5, mesure=1.5, force=1, assemblage=2.2, entente=2000), **k)  # noqa: E731 : l'atelier antique
REEL = [  # nom, schema, choix, dims, variantes, caps, mesure lue, transformation, vraie valeur (bas, haut), unite, d'ou vient le vrai nombre
    ("houe de fer, un hectare", "outil_de_terre", dict(tranchant="fer_doux", manche="frene"), dict(largeur=.16, profondeur=.08), {}, C(), "debit", lambda x: 1e4 / x, (200, 500), "h", "FAO, labour a la main : 30 a 60 journees"),
    ("bâton à fouir, un hectare", "outil_de_terre", dict(tranchant="chene", manche="chene"), dict(largeur=.05, profondeur=.08), {}, C(), "debit", lambda x: 1e4 / x, (500, 1200), "h", "ordre de grandeur"),
    ("araire, deux boeufs, un hectare", "laboureuse", dict(soc="fer_doux", corps="chene"), dict(profondeur=.12, betes=2), {"forme": "pointe", "trait": "boeufs"}, C(), "debit", lambda x: 1e4 / x, (25, 40), "h", "un jugere (0,25 ha) par jour, un passage"),
    ("charrue lourde, huit boeufs, un jour", "laboureuse", dict(soc="fer_doux", corps="chene"), dict(profondeur=.16, betes=8), {"forme": "à versoir", "trait": "boeufs"}, C(), "debit", lambda x: x * 8 / 1e4, (.3, .5), "ha", "une acre par jour (0,4 ha)"),
    ("pierre à moudre plate", "meule", dict(pierre="granit", axe="chene"), dict(diametre=.4), {"geste": "va-et-vient", "moteur": "bras"}, C(), "debit", None, (.5, 1.5), "kg/h", "essais ; 4,3 fois moins que la meule tournante (J. Arch. Sci. 72)"),
    ("meule à main tournante", "meule", dict(pierre="basalte", axe="chene"), dict(diametre=.4), {"geste": "tournante", "moteur": "bras"}, C(), "debit", None, (2, 6), "kg/h", "4,3 fois la pierre plate"),
    ("moulin d'âne de Pompéi", "meule", dict(pierre="basalte", axe="chene"), dict(diametre=.65), {"geste": "tournante", "moteur": "bêtes"}, C(), "debit", None, (7, 25), "kg/h", "estimations de 7 (un ane) a 25 kg/h"),
    ("moulin à eau romain (Barbegal, une roue)", "meule", dict(pierre="basalte", axe="fer_doux"), dict(diametre=.9), {"geste": "tournante", "moteur": "eau"}, C(), "debit", None, (12, 65), "kg/h", "4,5 a 25 t par jour pour 16 roues"),
    ("fuseau", "filoir", dict(fibre="laine", corps="chene"), dict(broches=1), {"moteur": "doigts"}, C(), "debit", None, (35, 90), "m/h", "essais de Lejre, 35 a 60 ; fileuses expertes 90"),
    ("rouet à pédale", "filoir", dict(fibre="lin", corps="chene"), dict(broches=1), {"moteur": "pédale"}, C(), "debit", None, (200, 400), "m/h", "ordre de grandeur"),
    ("mule de 48 broches, un jour", "filoir", dict(fibre="coton", corps="chene"), dict(broches=60), {"moteur": "roue"}, C(precision=2.5), "debit", lambda x: x * 12 * 48 / 60 / 1000, (45, 60), "km", "une livre de fil n°60 par jour (Wikipedia) : 46 km"),
    ("métier vertical à poids", "metier", dict(cadre="chene", fil="fil"), dict(largeur=.9), {"forme": "droit à poids", "moteur": "bras"}, C(), "debit", None, (.08, .25), "m2/h", "ordre de grandeur, essais"),
    ("métier à pédales", "metier", dict(cadre="chene", fil="fil"), dict(largeur=.9), {"forme": "couché à pédales", "moteur": "bras"}, C(), "debit", None, (.35, .8), "m2/h", "quatre a huit metres par jour"),
    ("foyer à trois pierres, cinq personnes", "foyer", dict(paroi="granit", feu="bois_sec"), dict(masse=20), {"forme": "trois pierres"}, C(), "mange_bois", None, (4, 7), "kg/j", "un kilo de bois par personne et par jour"),
    ("bas fourneau", "four", dict(paroi="argile", feu="charbon_de_bois"), dict(volume=.3, hauteur=1.2), {"air": "soufflet"}, C(), "chaleur", None, (1150, 1350), "C", "essais de Cleere, 1969"),
    ("cuisson en fosse", "four", dict(paroi="argile", feu="bois_sec"), dict(volume=1, hauteur=0), {"air": "tirage"}, C(), "chaleur", None, (650, 900), "C", "manuels de potiers"),
    ("four de potier à tirage", "four", dict(paroi="brique_cuite", feu="bois_sec"), dict(volume=3, hauteur=1.2), {"air": "tirage"}, C(), "chaleur", None, (900, 1100), "C", "four romain"),
    ("four-dragon, terre blanche", "four", dict(paroi="terre_refractaire", feu="bois_sec"), dict(volume=30, hauteur=5), {"air": "tirage"}, C(), "chaleur", None, (1250, 1350), "C", "porcelaine"),
    ("haut fourneau au bois", "four", dict(paroi="gres", feu="charbon_de_bois"), dict(volume=10, hauteur=5), {"air": "soufflerie d'eau"}, C(air=2.5, force=3), "chaleur", None, (1400, 1550), "C", "la fonte coule vers 1200, le laitier vers 1400"),
    ("chadouf, 2,5 m", "balancier", dict(bras="palmier", seau="cuir", corde="corde"), dict(hauteur=2.5, litres=12), {"forme": "perche à contrepoids", "moteur": "bras"}, C(), "debit", None, (2, 4), "m3/h", "ordre de grandeur ; portee 1 a 4 m (FAO)"),
    ("roue persane, 6 m, une bête", "chaine_a_eau", dict(godet="terre_cuite", bati="chene"), dict(hauteur=6, force=.35), {"forme": "chaîne de godets", "moteur": "bêtes"}, C(), "debit", None, (10, 12), "m3/h", "FAO, Irrigation 43"),
    ("la même à 3 m (3,5 dans le code)", "chaine_a_eau", dict(godet="terre_cuite", bati="chene"), dict(hauteur=3.5, force=.35), {"forme": "chaîne de godets", "moteur": "bêtes"}, C(), "debit", None, (14, 17), "m3/h", "FAO, Irrigation 43"),
    ("grande noria de Hama, 21 m", "chaine_a_eau", dict(godet="chene", bati="chene"), dict(hauteur=18, force=5), {"forme": "grande roue", "moteur": "courant"}, C(assemblage=3), "debit", None, (150, 220), "m3/h", "200 000 litres par heure (Wikipedia)"),
    ("vis d'eau à main", "vis_d_eau", dict(corps="chene", lame="chene"), dict(diametre=.3, longueur=2), {"moteur": "bras"}, C(), "debit", None, (8, 18), "m3/h", "ordre de grandeur"),
    ("pompe à main, 7 m", "tube_a_eau", dict(tube="fonte", piston="cuir", clapet="cuir"), dict(diametre=.07, hauteur=7), {"forme": "qui aspire", "moteur": "bras"}, C(precision=2.5), "debit", None, (1.4, 2.2), "m3/h", "pompe n° 6 (Akvopedia : 0,4 a 0,6 l/s a 7 m)"),
    ("roue de moulin, par-dessus, 3,2 m", "roue_d_eau", dict(aubes="chene", axe="chene"), dict(diametre=3.2, largeur=.6), {"eau": "par-dessus"}, C(), "puissance", None, (1.5, 4), "kW", "moulin medieval, deux a cinq chevaux"),
    ("petite roue couchée", "roue_d_eau", dict(aubes="chene", axe="chene"), dict(diametre=.8, largeur=.3), {"eau": "couchée"}, C(), "puissance", None, (.3, .8), "kW", "moulin des Shetland"),
    ("moulin à vent, 20 m, vent 6 m/s", "ailes", dict(voile="toile", bati="chene"), dict(envergure=20), {"axe": "couché, qui se tourne"}, C(assemblage=3, precision=2), "puissance", None, (5, 10), "kW", "10 a 15 kW a 7 m/s, soit 6 a 9 a 6 m/s"),
    ("machine à vide de 1712 (41 cm)", "boite_a_vapeur", dict(chaudiere="cuivre", cylindre="laiton", joint="cuir", feu="houille"), dict(diametre=.5, pression=.2), {"forme": "vide"}, C(precision=2.3, coulee=300), "puissance", None, (3, 5), "kW", "5,5 chevaux (EBSCO) pour 41 a 53 cm"),
    ("la même, rendement", "boite_a_vapeur", dict(chaudiere="cuivre", cylindre="laiton", joint="cuir", feu="houille"), dict(diametre=.5, pression=.2), {"forme": "vide"}, C(precision=2.3, coulee=300), "rendement", lambda x: 100 * x, (.3, 1), "%", "0,3 a 1 % selon les calculs"),
    ("portefaix", "portage", dict(harnais="cuir"), dict(charge=1.0), {"porteur": "dos"}, C(), "cout_tkm", lambda x: 1 / x * 8, (.25, .75), "t.km/j", "25 kg sur 25 km, retour a vide"),
    ("brouette à roue au milieu", "chariot", dict(roue="chene", cercle="fer_doux", essieu="fer_doux"), dict(charge=220, diametre=.7), {"roues": "1", "roue": "à rayons", "trait": "homme"}, C(assemblage=2.5), "charge", None, (100, 250), "kg", "Chine : 100 a 250 kg"),
    ("charrette à deux boeufs", "chariot", dict(roue="chene", cercle="fer_doux", essieu="chene"), dict(charge=1000, diametre=1.4), {"roues": "2", "roue": "à rayons", "trait": "deux boeufs"}, C(assemblage=2.5), "charge", None, (400, 900), "kg", "ordre de grandeur"),
    ("pirogue de 9 m", "coque", dict(coque="pin", lien="", joint="", voile=""), dict(longueur=9), {"forme": "creusée", "pousse": "rames"}, C(), "charge", None, (400, 1200), "kg", "ordre de grandeur"),
    ("barque du Nil, 18 m, à voile", "coque", dict(coque="chene", lien="corde", joint="resine", voile="toile"), dict(longueur=18), {"forme": "à tenons", "pousse": "voile droite"}, C(assemblage=2.5), "charge", lambda x: x / 1000, (15, 40), "t", "barques de charge, ordre de grandeur"),
    ("navire marchand du Nord, 16 m (18 dans le code)", "coque", dict(coque="chene", lien="fer_doux", joint="poix", voile="toile"), dict(longueur=18), {"forme": "clouée", "pousse": "voile droite"}, C(assemblage=2.5), "charge", lambda x: x / 1000 * (16 / 18) ** 3, (18, 26), "t", "Skuldelev 1 : 24 t"),
    ("long navire de 30 m, travail", "coque", dict(coque="chene", lien="fer_doux", joint="poix", voile="toile"), dict(longueur=34), {"forme": "clouée", "pousse": "voile droite"}, C(assemblage=2.5), "cout", lambda x: x * (30 / 34) ** 2, (24000, 40000), "h", "Skuldelev 2 : 27 000 h, 40 000 tout compris"),
    ("fosse à grain, pays sec", "reserve", dict(paroi="terre_damee", bouchon="argile"), dict(volume=3), {"lieu": "sous terre"}, C(), "perte_sec", lambda x: 100 * x, (2, 6), "%", "essais de Butser : quelques pour cent"),
    ("grenier de paille", "reserve", dict(paroi="paille", bouchon=""), dict(volume=3), {"lieu": "au sol"}, C(), "perte_humide", lambda x: 100 * x, (15, 40), "%", "ordre de grandeur"),
    ("lampe à huile", "lampe", dict(feu="huile", corps="terre_cuite", abri=""), dict(meches=1), {"air": "libre", "renvoi": "rien"}, C(), "lumiere", None, (4, 13), "lumens", "une bougie : 12,6"),
    ("lampe à mèche creuse", "lampe", dict(feu="huile", corps="laiton", abri="verre_clair"), dict(meches=1), {"air": "tirage", "renvoi": "rien"}, C(), "lumiere", None, (60, 130), "lumens", "six a dix bougies"),
    ("horloge à barre", "horloge", dict(roues="fer_doux", ressort=""), dict(roues=6, taille=2.0), {"bat": "barre à poids", "tire": "poids"}, C(), "erreur", None, (15, 60), "min/j", "horloge de beffroi"),
    ("horloge à pendule", "horloge", dict(roues="laiton", ressort=""), dict(roues=6, taille=.6), {"bat": "pendule", "tire": "poids"}, C(precision=3.5), "erreur", None, (.2, 1), "min/j", "dix a soixante secondes"),
    ("scribe sur papyrus", "signes", dict(support="papyrus", encre="encre"), dict(mille_mots=10), {"signe": "tracé"}, C(), "signes_h", None, (400, 900), "mots/h", "ordre de grandeur"),
    ("planche de bois, un imprimeur", "marque", dict(forme="chene", support="papier", encre="encre"), dict(mots=300), {"forme": "planche d'un bloc", "presse": "main"}, C(), "signes_h", lambda x: x / 300 * 10, (1000, 2000), "feuilles/j", "mille a deux mille par jour"),
    ("presse à vis, deux hommes", "marque", dict(forme="plomb", support="papier", encre="encre"), dict(mots=1200), {"forme": "signes que l'on range", "presse": "vis"}, C(precision=2), "signes_h", lambda x: x * 2 / 1200, (200, 250), "feuilles/h", "Francfort 1573 : 240"),
    ("relais de coureurs", "relais", dict(sac="cuir"), dict(etape=4), {"qui": "coureur"}, C(), "kmh", lambda x: x * 24, (200, 260), "km/j", "Andes : 240 km par jour"),
    ("tours à bras mobile, une ligne de 230 km", "signal", dict(corps="chene"), dict(hauteur=10, signes=90), {"forme": "bras mobile", "oeil": "avec lunette"}, C(precision=2.5, mesure=2.5), "portee", lambda x: 230 / x, (15, 22), "stations", "Paris-Lille : 15 a 22"),
    ("la même, 36 signes", "signal", dict(corps="chene"), dict(hauteur=10, signes=90), {"forme": "bras mobile", "oeil": "avec lunette"}, C(precision=2.5, mesure=2.5), "mots_min", lambda x: 36 / 4 / x, (12, 32), "min", "32 min ; 2 a 3 signes par minute"),
    ("pont de corde d'herbe", "pont", dict(corps="corde_d_herbe"), dict(portee=35), {"forme": "suspendu"}, C(mesure=.7), "portee", None, (28, 45), "m", "Andes : 28 a 45 m"),
    ("puits de sel à la tige de bambou, 1000 m", "trepan", dict(tete="fer_doux", tige="bambou"), dict(profondeur=1000), {"moteur": "bêtes"}, C(mesure=4), "jours", lambda x: x / 330, (4, 14), "ans", "Zigong ; 10 a 30 cm par jour"),
    ("lanterne qui vole", "sac_de_chaleur", dict(toile="papier", enduit=""), dict(diametre=1), {"feu": "emporté"}, C(), "charge", lambda x: x * 1000, (10, 80), "g", "ordre de grandeur"),
    ("ballon de toile et papier, 15 m", "sac_de_chaleur", dict(toile="toile", enduit="colle"), dict(diametre=15), {"feu": "emporté"}, C(), "charge", None, (150, 500), "kg", "1783 : 14 a 16 m, deux hommes, leur foyer et leur paille"),
]


# Les TEMOINS : fourchettes ecrites AVANT de lancer le code, apres le reglage des formules sur REEL. Rien n'a ete regle dessus.
TEMOIN = [
    ("pompe profonde, 15 m", "tube_a_eau", dict(tube="fonte", piston="cuir", clapet="cuir"), dict(diametre=.07, hauteur=15), {"forme": "qui pousse", "moteur": "bras"}, C(precision=3), "debit", None, (1.1, 1.5), "m3/h", "India Mark II : 21,7 l/min a 15 m"),
    ("échelle à eau, 1 m, deux hommes", "chaine_a_eau", dict(godet="chene", bati="chene"), dict(hauteur=1, force=.15), {"forme": "palettes dans une auge", "moteur": "bras"}, C(), "debit", None, (18, 28), "m3/h", "King vers 1909 : 257 m3 en dix heures"),
    ("scierie à vent contre deux scieurs", "scie", dict(lame="acier", cadre="chene"), dict(lames=4), {"moteur": "vent"}, C(assemblage=3, precision=2), "debit", lambda x: x / 1.46, (20, 30), "fois", "60 poutres en 4-5 jours au lieu de 120"),
    ("pont pendu de bambou", "pont", dict(corps="bambou"), dict(portee=60), {"forme": "suspendu"}, C(mesure=2), "portee", None, (55, 65), "m", "Anlan : travee de 61 m (Structurae)"),
    ("grande glacière à la paille", "glaciere", dict(autour="paille", glace="glace"), dict(volume=200, epaisseur=.3), {"lieu": "sous terre"}, C(), "perte", lambda x: 100 * x, (10, 30), "%", "10 a 30 % (HistoryNet)"),
    ("machine à vide, atelier juste, rendement", "boite_a_vapeur", dict(chaudiere="fer_doux", cylindre="fonte", joint="chanvre", feu="houille"), dict(diametre=.9, pression=.2), {"forme": "vide, le froid à part"}, C(precision=3.3, coulee=800), "rendement", lambda x: 100 * x, (1.5, 3), "%", "Watt : le quart du charbon de Newcomen"),
    ("cheval sur rails de fer", "rail", dict(rail="fer_doux", roue="fonte"), dict(charge=2500, wagons=3), {"trait": "cheval"}, C(precision=2.5), "charge", lambda x: x / 1000, (6, 12), "t", "ordre de grandeur, chemins de mine vers 1800"),
    ("grande tente de feutre", "maison", dict(mur="feutre", toit="feutre"), dict(epaisseur=.05, surface=20, etages=1), {"pente": "en pente"}, C(), "poids", None, (150, 350), "kg", "yourte de 5 m, ordre de grandeur"),
    ("fil de fer de 5 mm, isolé au verre", "fil_qui_porte", dict(fil="fer_doux", plaque="zinc", contre_plaque="cuivre", isole="verre"), dict(km=150, mm=5), {"lit": "marteau", "pose": "sur poteaux"}, C(precision=3.3, mesure=3), "portee", None, (150, 500), "km", "lignes de 1850, sans relais"),
    ("clepsydre à niveau constant", "goutte_a_goutte", dict(coule="eau", vase="bronze"), dict(litres=20), {"niveau": "trop-plein"}, C(mesure=2), "erreur", None, (5, 30), "min/j", "ordre de grandeur"),
    ("traîneau de six à huit chiens", "traineau", dict(patin="os", caisse="pin"), dict(charge=300), {"trait": "chiens"}, C(), "charge", None, (180, 400), "kg", "ordre de grandeur"),
    ("sac de grain en jarre scellée", "reserve", dict(paroi="terre_cuite", bouchon="poix"), dict(volume=.15), {"lieu": "au sol"}, C(), "perte_humide", lambda x: 100 * x, (1, 8), "%", "ordre de grandeur"),
]

# Seconde serie, ecrite apres les corrections que la premiere a demandees ; rien n'a ete regle dessus non plus.
TEMOIN2 = [
    ("machine à vapeur, 0,9 m, 9 bars", "boite_a_vapeur", dict(chaudiere="acier", cylindre="fonte", joint="fonte", feu="houille"), dict(diametre=.9, pression=9), {"forme": "pousse le piston"}, C(precision=4.2, coulee=3000), "puissance", None, (300, 700), "kW", "Corliss 1876 : 1000 kW pour deux cylindres de 1 m"),
    ("un métier mécanique", "metier", dict(cadre="fonte", fil="coton"), dict(largeur=.9), {"forme": "navette lancée", "moteur": "vapeur"}, C(precision=3.3, assemblage=3, coulee=300), "debit", None, (2.5, 5), "m2/h", "120 coups par minute vers 1830"),
    ("très grande roue par-dessus, 10 m sur 3", "roue_d_eau", dict(aubes="fer_doux", axe="fer_doux"), dict(diametre=10, largeur=3.0), {"eau": "par-dessus"}, C(assemblage=3.5), "puissance", None, (40, 75), "kW", "roues de filature vers 1830"),
    ("lampe à huile de pierre, verre", "lampe", dict(feu="petrole", corps="laiton", abri="verre_clair"), dict(meches=1), {"air": "tirage", "renvoi": "rien"}, C(precision=2), "lumiere", None, (100, 200), "lumens", "dix a quinze bougies"),
    ("bougie de cire", "lampe", dict(feu="cire", corps="terre_cuite", abri=""), dict(meches=1), {"air": "libre", "renvoi": "rien"}, C(), "kg_h", lambda x: 1000 * x, (6, 9), "g/h", "ordre de grandeur"),
    ("relais de chevaux, 15 km", "relais", dict(sac="cuir"), dict(etape=15), {"qui": "cheval"}, C(), "kmh", lambda x: x * 24, (250, 400), "km/j", "Pony Express 300, relais mongols jusqu'a 400"),
    ("cogue de 23 m (25 dans le code)", "coque", dict(coque="chene", lien="fer_doux", joint="poix", voile="toile"), dict(longueur=25), {"forme": "clouée", "pousse": "voile droite"}, C(assemblage=2.8), "charge", lambda x: x / 1000 * (23.3 / 25) ** 3, (80, 130), "t", "cogue de Breme, 1380 : 90 a 125 t"),
    ("cheval et traîneau sur la neige", "traineau", dict(patin="fer_doux", caisse="pin"), dict(charge=800), {"trait": "cheval"}, C(), "charge", None, (700, 1500), "kg", "ordre de grandeur"),
]


def reel(liste=None):
    out, faux = [], 0
    REEL = liste or globals()["REEL"]
    for nom, sid, c, d, v, caps, k, tr, (a, b), u, src in REEL:
        s = S[sid]
        m = s.mesures(c, d, v, caps, M)
        if m is None:
            out.append(f"{nom[:46]:48}{'IMPOSSIBLE':>12}   vrai {a} a {b} {u} ({src})")
            faux += 1
            continue
        x = float(m[k])
        x = tr(x) if tr else x
        mid = math.sqrt(max(a, 1e-9) * b) if a > 0 else (a + b) / 2
        ok = a <= x <= b
        ec = 0 if ok else (x / b - 1 if x > b else x / a - 1)
        faux += not ok
        out.append(f"{nom[:46]:48}{x:10.2f} {u:11} vrai {a:g} a {b:g}   {'juste' if ok else f'{ec:+.0%} hors de la fourchette'}   ({x / mid if mid else 0:.2f} fois le milieu) ; {src}")
    print("\n".join(out))
    print(f"\n{len(REEL)} objets, {len(REEL) - faux} dans la fourchette")
    return faux


# --- CINQ PAYS --------------------------------------------------------------------------------------------------
LIEU = {
    "grand fleuve sec": dict(prix_feu=.35, eau=1.0, pente=.05, vent=.6, foin=1.5, pluie=.03, froid=.05, chaud=.9, sol_lourd=.3, terre_rare=.8, champs=2, voie_d_eau=1.0, vent_portant=1.0, route=.3, profondeur=2.5, travail=.6, neige=0, tonnes=3000, gens=3000, betes={"boeuf", "âne", "chameau"}),
    "steppe": dict(prix_feu=.4, eau=.3, pente=.1, vent=.9, foin=.25, pluie=.2, froid=.9, chaud=.4, sol_lourd=.5, terre_rare=0, champs=8, voie_d_eau=.1, route=.4, profondeur=8, travail=1.5, neige=.35, bouge=1.0, gens=80, tonnes=30, mer=0, betes={"cheval", "boeuf", "chameau", "chien"}),
    "île volcanique": dict(prix_feu=.08, eau=.6, pente=.8, vent=.8, foin=2.5, pluie=.8, froid=0, chaud=.7, sol_lourd=.4, terre_rare=.6, champs=1.5, voie_d_eau=.8, vent_portant=.6, route=.1, profondeur=1.5, travail=1.0, en_mer=.7, houle=.8, gens=150, tonnes=20, betes={"chien"}),
    "forêt froide": dict(prix_feu=.05, eau=.8, pente=.4, vent=.5, foin=1.5, pluie=.6, froid=1.0, chaud=.05, sol_lourd=.7, terre_rare=0, champs=4, voie_d_eau=.6, route=.15, profondeur=1.5, travail=1.6, neige=.45, gens=120, tonnes=40, betes={"renne", "chien", "cheval", "boeuf"}),
    "grande plaine au bambou": dict(prix_feu=.25, eau=.9, pente=.3, vent=.35, foin=2.5, pluie=.6, froid=.4, chaud=.6, sol_lourd=.5, terre_rare=.95, champs=1, voie_d_eau=.8, route=.4, profondeur=2.5, travail=.45, gens=8000, tonnes=8000, signes_differents=5000, lecteurs=.08, exemplaires=200, betes={"boeuf", "cheval", "âne", "mulet"}),
    "montagne des Andes": dict(prix_feu=.4, eau=.7, pente=1.0, vent=.5, foin=.4, pluie=.4, froid=.7, chaud=.1, sol_lourd=.4, terre_rare=.7, champs=1.5, voie_d_eau=0, route=.15, profondeur=1.5, travail=.8, gens=1500, tonnes=60, largeur=35, betes={"lama", "chien"}),
}


def meilleur(f, prix, ctx, caps, h, tours=14, sans=()):
    """L'objet que ce lieu choisit pour cet usage : des essais au hasard, puis un changement a la fois."""
    val, best = V.FONCTIONS[f][0], []
    ctx = dict(ctx, prix=prix)
    mats = frozenset(m for m in prix if m not in sans)

    def note(s, x):
        m = s.mesures(*x, caps, M)
        if m is None:
            return 0.0, None
        m = dict(m, cout=V.cout_total(m, x[0], prix))
        return val(m, ctx), m
    for s in V.SCHEMAS:
        if f not in s.sert:
            continue
        top = (0.0, None, None)
        for _ in range(tours):
            x = tirer(s, h, mats)
            if x is None:
                break
            for _ in range(25):
                v, m = note(s, x)
                if v > 0:
                    break
                x = tirer(s, h, mats)
            for _ in range(140):
                y = ({**x[0]}, {**x[1]}, {**x[2]})
                z = tirer(s, h, mats)
                i = h.choice([i for i in (0, 1, 2) if x[i]])
                k = h.choice(sorted(x[i]))
                y[i][k] = z[i][k]
                w, m2 = note(s, y)
                if w > v or v <= 0:
                    x, v, m = y, w, m2
            if v > top[0]:
                top = (v, x, m)
        if top[1]:
            best.append((top[0], s.nom(*top[1], top[2], M), s.id, top[1], top[2]))
    return sorted(best, key=lambda b: -b[0])


def pays(ateliers=("village de potiers", "royaume de fer", "pays de hauts fours")):
    for at in ateliers:
        print(f"\n===== {at}")
        for f in V.FONCTIONS:
            print(f"-- {V.POUR[f]}")
            for nom, ctx in LIEU.items():
                pr = cout_matieres(M, PROCEDES, PAYS[nom], ATELIER[at])
                h = random.Random(7)
                got = meilleur(f, pr, ctx, ATELIER[at], h, 6)
                print(f"   {nom[:23]:24}" + ("rien" if not got else " | ".join(f"{b[1]} ({b[0]:.1f})" for b in got[:2])))


if __name__ == "__main__":
    quoi = sys.argv[1] if len(sys.argv) > 1 else "tout"
    if quoi in ("tout", "controle"):
        controle()
    if quoi in ("tout", "reel"):
        print("\nLES OBJETS REELS")
        reel()
        print("\nLES TEMOINS (rien n'a ete regle dessus)")
        reel(TEMOIN)
        print("\nSECONDE SERIE DE TEMOINS")
        reel(TEMOIN2)
    if quoi == "pays":
        pays(tuple(sys.argv[2:]) or ("village de potiers", "royaume de fer", "pays de hauts fours"))
