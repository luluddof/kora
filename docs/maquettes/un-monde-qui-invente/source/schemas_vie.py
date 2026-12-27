"""LES OBJETS DE LA VIE (2026-12-26) : cultiver, moudre, filer, tisser, chauffer, lever l'eau, faire tourner,
porter, garder, eclairer, voir, compter le temps, noter, dire au loin, batir.

Aucun objet n'est ecrit ici. Un schema = un principe + des places + des dimensions ; la physique donne le reste.
  « cout »  : heures de TRAVAIL seulement. monde.mesurer ajoute le prix des matieres.
  « kg »    : {place: kilos}, en plus du contrat : le vrai poids de chaque matiere (voir cout_total).
  « debit » : unites par heure de marche ; « rend » : unites par heure de travail d'une personne ; « unite » : laquelle.
Les capacites (caps) disent ce que l'atelier sait ajuster : sans elles, l'objet est impossible (None) ou mauvais.
Tous les nombres : ordres de grandeur, regles sur les objets reels de essai_vie.py.
"""
import math

from base import Place, Schema

G = 9.81
_SEC = 3600.0


def _de(nom):
    return ("d'" if nom[0].lower() in "aeiouyhéèêîô" else "de ") + nom


def _n(M, i):
    return _de(M[i].nom)


def _p(M, i):
    return M[i].props if i else {}


def _g(p, k):
    return p.get(k, 0.0)


def _fini(**m):
    b = {"equipe": 1, "apprentissage": 5, "pluie": 1.0, "danger": 0.0, "bruit": 0.05, "vie": 5, "echelle": 100, "cout": 1.0, "poids": 1.0}
    b.update(m)
    if "kg" in b and "poids" not in m:
        b["poids"] = sum(b["kg"].values())
    if "debit" in b and "rend" not in m:
        b["rend"] = b["debit"] / max(0.05, b["equipe"])
    return b


def cout_total(mes, choix, prix):
    """Heures pour en faire un, matieres comprises, place par place (mieux qu'un prix moyen)."""
    kg = mes.get("kg")
    if not kg:
        return mes["cout"]
    return mes["cout"] + sum(k * prix.get(choix.get(pl, pl), 0.0) for pl, k in kg.items())


# --- LES FORCES : qui fait tourner la machine ------------------------------------------------------------------
# homme 75 W sur trois heures ; boeuf 300-500 W, cheval 500-900 W, ane 75-200 W (FAO, Irrigation 43, tables 11 et 13).
KW_HOMME, KW_BETE = 0.075, 0.38
MOTEURS = ("bras", "bêtes", "eau", "vent", "vapeur")
PAR = {"bras": "à bras", "bêtes": "tourné par les bêtes", "eau": "tourné par l'eau", "vent": "tourné par le vent", "vapeur": "tourné par la vapeur"}


def _moteur(qui, kw, caps):
    """Ce qu'il faut pour donner « kw » a l'arbre : (gens, betes, heures pour le faire, kilos, kilos de feu par heure, annees) ou None."""
    a, p = caps.get("assemblage", 0), caps.get("precision", 0)
    if qui == "bras":
        n = math.ceil(kw / KW_HOMME - 0.15)
        return (max(1, n), 0, 0.0, 0.0, 0.0, 9.0) if n <= 6 else None
    kw = kw / 0.75  # ce que mangent les engrenages de bois
    if qui == "bêtes":
        n = math.ceil(kw / KW_BETE - 0.2)
        return (0.5, max(1, n), 60 + 60 * kw, 250 + 250 * kw, 0.0, 10.0) if a >= 1.5 and n <= 10 else None
    if qui == "eau":
        return (0.5, 0, 300 + 900 * kw ** 0.75, 400 + 450 * kw, 0.0, 12.0) if a >= 2 and kw <= 3.0 * a ** 1.3 else None
    if qui == "vent":
        return (0.8, 0, 700 + 1100 * kw ** 0.75, 1500 + 1200 * kw, 0.0, 15.0) if a >= 2.5 and p >= 1 and kw <= 3.0 * a else None
    if p < 3 or caps.get("coulee", 0) < 100 or kw < 0.5:
        return None
    eff = min(0.12, 0.004 * 4.5 ** (p - 3))
    return (1.0, 0, 1200 + 700 * kw ** 0.7, 1500 + 500 * kw, 3.6 * kw / (eff * 27), 15.0)


# --- LES ORGANES : ce qu'un objet peut prendre a un autre ------------------------------------------------------
ORGANES = {
    "vis": "la vis qui serre ou qui monte", "tube": "le tube droit et étanche", "piston": "le bouchon qui glisse juste", "soupape": "le clapet qui ne s'ouvre que d'un côté",
    "engrenage": "les roues dentées", "manivelle": "le bras qui fait tourner", "ressort": "la lame qui revient", "lentille": "le verre bombé", "tampon": "la forme qui marque",
    "roue": "la roue sur son axe", "voile": "la toile au vent", "came": "la bosse qui soulève et lâche", "aube": "la palette dans le courant", "corde": "la corde et sa poulie", "pendule": "le poids qui bat",
    "chaudiere": "le pot fermé qui pousse", "bouchon": "le pot scellé", "conduit": "le tuyau qui emporte la fumée",
}
# (schema, variante, valeur) -> organe qu'il faut avoir VU ailleurs. Le moteur peut l'exiger (derivee) ou le conseiller.
PREND = {}
for _s in ("meule", "chaine_a_eau", "vis_d_eau", "tube_a_eau", "marteau", "scie", "tour", "metier", "souffle", "trepan", "filoir"):
    PREND |= {(_s, "moteur", "eau"): "aube", (_s, "moteur", "vent"): "voile", (_s, "moteur", "vapeur"): "chaudiere", (_s, "moteur", "bêtes"): "engrenage"}
PREND |= {("chaine_a_eau", "moteur", "courant"): "aube", ("presse", "force", "vis"): "vis", ("presse", "force", "eau poussée"): "piston", ("marque", "presse", "vis"): "vis", ("marque", "presse", "rouleau"): "engrenage",
          ("souffle", "forme", "caisse à piston"): "piston", ("tour", "guide", "vis"): "vis", ("horloge", "bat", "pendule"): "pendule", ("horloge", "bat", "ressort"): "ressort", ("horloge", "tire", "ressort"): "ressort", ("horloge", "tire", "eau"): "aube",
          ("signal", "forme", "bras mobile"): "corde", ("oeil", "montage", "deux en ligne"): "tube", ("filoir", "moteur", "roue"): "roue", ("filoir", "moteur", "pédale"): "manivelle", ("chariot", "trait", "voile"): "voile",
          ("rail", "trait", "vapeur"): "chaudiere", ("compteur", "forme", "roues dentées"): "engrenage", ("conserve", "forme", "bouillir et fermer"): "bouchon", ("boite_a_vapeur", "forme", "pousse le piston"): "piston"}
# Ce qu'un bon objet donne a l'atelier : le moteur peut lire la capacite dans l'objet au lieu de la faire monter seule.
DONNE_CAP = {"four": ("chaleur", "chaleur"), "roue_d_eau": ("force", "puissance"), "ailes": ("force", "puissance"), "manege": ("force", "puissance"), "boite_a_vapeur": ("force", "puissance"), "tour": ("precision", "juste"), "souffle": ("air", "air")}


# === CULTIVER ==================================================================================================
# Terre moyenne : 40 kJ pour ouvrir un metre cube (araire ~40 kN/m2 de section ; terre legere 25, lourde 80).
def _outil(c, d, v, caps, M):
    t, w, z = _p(M, c["tranchant"]), d["largeur"], d["profondeur"]
    if w * z > 0.012 + 0.006 * math.sqrt(_g(t, "choc")) * math.sqrt(_g(t, "traction") / 100):  # une lame fragile reste petite
        return None
    metal = M[c["tranchant"]].famille == "metal"
    eff = 0.35 * (0.45 + 0.55 * min(1.0, _g(t, "durete") / 4.0)) * min(1.0, w / 0.16) ** 0.5
    kg = {"tranchant": _g(t, "densite") * w * 0.18 * (0.006 if metal else 0.018), "manche": 0.7}
    rend = KW_HOMME * _SEC * eff / (40 * z)
    return _fini(debit=rend, unite="m2 de terre ouverte", profondeur=z, retourne=min(0.8, w / 0.18), marge=9.0, betes=0, prix_bete=0.0, passes=1, kg=kg, cout=1.5 + 3 * w * 10 * (0.4 if not metal else 0.7),
                 vie=0.3 + _g(t, "choc") * _g(t, "durete") / 90, apprentissage=3, sol="ouvre peu, brule peu")


ATTELAGES = {  # newtons par bete, metres par seconde, prix en heures, ce qu'elle mange
    "gens": (170, 0.7, 0, 0.0), "boeufs": (650, 0.65, 400, 1.0), "chevaux": (680, 1.0, 900, 1.6), "chameaux": (800, 0.95, 800, 0.8)}


def _labour(c, d, v, caps, M):
    s, z, n = _p(M, c["soc"]), d["profondeur"], d["betes"]
    verse = v["forme"] == "à versoir"
    if verse and caps.get("assemblage", 0) < 2 or v["trait"] == "gens" and n > 6:
        return None
    w = 0.3 if verse else 0.24
    fam = M[c["soc"]].famille
    frot = {"metal": 1.0, "pierre": 1.15, "corne": 1.2}.get(fam, 1.3)
    if fam != "metal" and z > 0.12 or fam in ("pierre", "corne") and verse:
        return None
    F = 40e3 * w * z * (1.0 if verse else 0.55) * frot
    fb, vit, prix, foin = ATTELAGES[v["trait"]]
    tire = n * fb * 0.95 ** (n - 1)
    marge = tire / F
    if marge < 0.45:
        return None
    gens = n + 1 if v["trait"] == "gens" else (1 if n <= 2 else 2)
    kg = {"soc": (3 + 60 * z * (1.6 if verse else 0.7)) if fam == "metal" else 2.0, "corps": 14 + 9 * n + (35 if verse else 0)}
    return _fini(debit=w * vit * min(1.0, marge) * _SEC * 0.7, equipe=gens, unite="m2 de terre ouverte", profondeur=z, retourne=1.0 if verse else 0.2, marge=marge, betes=n if prix else 0, espece=v["trait"].rstrip("sx") if prix and v["trait"] != "chevaux" else "cheval" if prix else None, foin=foin, prix_bete=n * prix,
                 passes=1 if verse else 2, kg=kg, cout=25 + (90 if verse else 0) + 4 * n, vie=1.0 + _g(s, "choc") / 25, apprentissage=20, sol="tasse sous la semelle, brule l'humus" if verse else "gratte")


# === MOUDRE ====================================================================================================
def _meule(c, d, v, caps, M):
    p, D, tourne = _p(M, c["pierre"]), d["diametre"], v["geste"] == "tournante"
    mord = 0.55 + 0.45 * min(1.0, _g(p, "durete") / 6.0)
    rho = _g(p, "densite")
    metal = M[c["pierre"]].famille == "metal"
    if tourne:
        if caps.get("assemblage", 0) < 1 or metal and caps.get("precision", 0) < 2.5 or D > 1.0 and caps.get("assemblage", 0) < 2:
            return None
        kw, wh = 2.0 * D ** 3, 35.0 / mord  # 30-50 Wh par kilo pour une farine a pain
        kg = {"pierre": rho * 0.785 * D * D * 0.22 * D * 2, "axe": 6 * D}
    else:
        if v["moteur"] != "bras" or D > 0.6:
            return None
        kw, wh = KW_HOMME, 85.0 / mord / min(1.0, D / 0.4) ** 0.5  # on perd l'elan a chaque retour
        kg = {"pierre": rho * D * D * 0.5 * 0.08, "axe": 0.0}
    mo = _moteur(v["moteur"], kw, caps)
    if mo is None:
        return None
    gens, betes, h, masse, feu, vie = mo
    return _fini(debit=kw * 1000 / wh, equipe=gens if v["moteur"] == "bras" else gens + 0.5, unite="kg de farine", puissance=kw, betes=betes, prix_bete=betes * 400, feu_h=feu, moteur=v["moteur"], kg=kg, poids=kg["pierre"] + masse,
                 cout=4 + 0.12 * kg["pierre"] * (0.5 + _g(p, "durete") / 6) + h, vie=min(vie, 3 + _g(p, "durete") * 2), usure_dents=0.4 * (1 - min(1, _g(p, "durete") / 6)) + 0.1, echelle=40 + 60 * kw, bruit=0.2 if kw < 1 else 0.5, apprentissage=2 if kw < 0.5 else 200)


# === FILER, TISSER =============================================================================================
def _filoir(c, d, v, caps, M):
    f, n, mo, p = _p(M, c["fibre"]), d["broches"], v["moteur"], caps.get("precision", 0)
    tient = min(1.0, 0.55 + 0.45 * _g(f, "traction") / 400)
    if mo == "doigts":  # le fuseau qui pend : 50 a 90 m par heure
        if n > 1:
            return None
        r, gens, h, kg, feu, betes = 80.0, 1, 0.5, {"corps": 0.05}, 0.0, 0
    elif mo in ("roue", "pédale"):  # 200 a 400 m par heure ; a plusieurs broches, 100 m chacune
        if p < 1.3 or caps.get("assemblage", 0) < 1.7 or n > 2 and p < 2 or mo == "pédale" and (n > 2 or p < 0.9 + 0.6 * n) or n > 120:
            return None
        r, gens, h, feu, betes = (250.0 if mo == "roue" else 330.0) if n <= 2 else 100.0, 1 + n // 60, 30 + 9 * n, 0.0, 0
        kg = {"corps": 8 + 1.5 * n}
        r *= 0.75 if n == 2 else 1.0
    else:
        if n < 8 or p < 2.4:
            return None
        got = _moteur(mo, 0.05 + 0.006 * n, caps)
        if got is None:
            return None
        gens, betes, h, _kg, feu, _vie = got
        gens = max(gens, n / (8 * 2.0 ** p))
        r, h, kg = 280.0 * min(1.0, 0.35 + 0.16 * p), h + 14 * n, {"corps": 3.0 * n}
    if n > 1 and M[c["corps"]].famille not in ("bois", "metal"):
        return None
    return _fini(debit=n * r * tient, equipe=gens, unite="m de fil", puissance=0.006 * n, betes=betes, prix_bete=betes * 400, feu_h=feu, moteur=mo if mo in MOTEURS else "bras", kg=kg, cout=h, vie=10, apprentissage=60 if n < 3 else 25, echelle=50 + 20 * n)


COUPS = {"tendu au corps": (9, 0.55, 0, 0.0), "droit à poids": (9, 0.6, 0.6, 0.0), "couché à pédales": (28, 0.5, 2, 1.0), "navette lancée": (60, 0.55, 2.5, 2.0)}  # passages par minute, part du temps, assemblage, precision


def _metier(c, d, v, caps, M):
    w, forme, mo = d["largeur"], v["forme"], v["moteur"]
    cpm, part, a, p = COUPS[forme]
    if caps.get("assemblage", 0) < a or caps.get("precision", 0) < p or forme == "tendu au corps" and w > 0.7:
        return None
    gens = 1 if w <= 1.0 or forme == "navette lancée" else 2
    h, feu, betes, extra = 6 + 45 * a * w, 0.0, 0, 0.0
    if mo != "bras":
        if forme != "navette lancée" or caps.get("precision", 0) < 3:
            return None
        got = _moteur(mo, 1.5 * w, caps)  # une rangee de six metiers
        if got is None:
            return None
        _x, betes, h2, extra, feu, _vie = got
        cpm, part, gens, feu, h, extra = 130, 0.75, 0.4, feu / 6, h * 4 + h2 / 6, extra / 6
    kg = {"cadre": (3 if a == 0 else 25 + 60 * w * (a > 1)) + (180 if mo != "bras" else 0), "fil": 0.2}
    fin = 0.6 + 0.4 * min(1.0, _g(_p(M, c["fil"]), "traction") / 350)
    return _fini(debit=cpm * 60 / 1200 * w * part * fin, equipe=gens, unite="m2 de toile", feu_h=feu, betes=betes, prix_bete=betes * 400, moteur=mo, kg=kg, poids=kg["cadre"] + extra, cout=h, vie=15, apprentissage=90 if mo == "bras" else 20, largeur=w, echelle=60 if mo == "bras" else 1500)


# === LE FEU ====================================================================================================
FOYERS = {  # part de la chaleur qui va au pot, a la maison, fumee dans la piece, assemblage
    "trois pierres": (0.13, 0.55, 1.0, 0), "muret fermé": (0.22, 0.58, 0.7, 0), "âtre à conduit": (0.12, 0.17, 0.15, 1.0), "poêle à conduit": (0.24, 0.62, 0.05, 1.5), "sous le plancher": (0.10, 0.50, 0.03, 1.5)}


def _foyer(c, d, v, caps, M):
    p, b, kgm = _p(M, c["paroi"]), _p(M, c["feu"]), d["masse"]
    cuit, chauffe, fumee, a = FOYERS[v["forme"]]
    if caps.get("assemblage", 0) < a or v["forme"] != "trois pierres" and kgm < (15 if M[c["paroi"]].famille == "metal" else 60) or v["forme"] == "sous le plancher" and kgm < 700:
        return None
    met = M[c["paroi"]].famille == "metal"
    chauffe += (0.10 if v["forme"] in ("poêle à conduit", "sous le plancher") else 0.03) * min(1.0, kgm / 1000) + (0.05 if met and v["forme"] == "poêle à conduit" else 0)
    sale = {"charbon_de_bois": 0.3, "coke": 0.4, "houille": 1.4, "bouse": 1.5, "tourbe": 1.2}.get(c["feu"], 1.0)
    e = _g(b, "energie")
    return _fini(cuit=cuit, chauffe=chauffe, fumee=min(1.0, fumee * sale), energie=e, feu=c["feu"], mange_bois=9.0 / (cuit * e), garde_chaud=kgm * 0.9 / 3600 * 60 / 4, unite="kg de bois par jour pour les repas de cinq personnes",
                 kg={"paroi": kgm, "feu": 0.0}, cout=0.5 + kgm * (0.03 if v["forme"] != "trois pierres" else 0.005) * (4 if met else 1), vie=2 + min(20, _g(p, "tient_chaud") / 60), danger=0.0004 if fumee > 0.5 else 0.0001)


FLAMME = {"charbon_de_bois": 1600, "coke": 1710, "houille": 1580, "bois_sec": 1400, "huile": 1500, "petrole": 1580}  # C a la charge, foyer parfait (la flamme vraie est plus chaude)


def _four(c, d, v, caps, M):
    p, V, H, b = _p(M, c["paroi"]), d["volume"], d["hauteur"], c["feu"]
    air = v["air"]
    tire = 0.25 + 0.36 * math.sqrt(H)
    if H > 12 * V ** (1 / 3) or H < 0.4 * V ** (1 / 3) - 0.45 or H > 2.5 and caps.get("assemblage", 0) < 1.5:
        return None
    if air == "soufflet":
        if caps.get("air", 0) < 0.8:
            return None
        tire += 0.95 / max(1.0, V / 0.4) ** 0.5
    elif air == "soufflerie d'eau":
        if caps.get("air", 0) < 1.8 or caps.get("force", 0) < 0.7:
            return None
        tire += 2.6 / max(1.0, V / 12) ** 0.5
    if b == "charbon_de_bois" and H > 13:  # trop haut, le charbon s'ecrase sous la charge
        return None
    mur = 0.30 * V ** (-1 / 3) * (1.15 if _g(p, "densite") > 2100 else 1.0)
    T = 20 + FLAMME.get(b, 1050 + 9 * _g(_p(M, b), "energie")) * tire / (tire + mur)
    tc = _g(p, "tient_chaud")
    fond = T > tc + 60
    T = min(T, tc + 120)
    charge = 550 * V
    eff = 0.035 * (1 + V) ** 0.38 * (0.75 if air != "tirage" else 1.0)
    feu = charge * 1.05e-3 * T / (eff * max(1.0, _g(_p(M, b), "energie")))
    ep = 0.12 + 0.12 * V ** (1 / 3)
    kg = {"paroi": _g(p, "densite") * ep * 6 * V ** (2 / 3) * 1.3, "feu": 0.0}
    return _fini(chaleur=T, contenance=charge, feu_fournee=feu, mange_bois=feu / charge, feu=b, unite="kg de charge par fournée", equipe=1 + V / 6 + (1.5 if air == "soufflet" else 0), heures_fournee=6 + 7 * V ** (1 / 3),
                 kg=kg, cout=4 + 0.012 * kg["paroi"] + (1200 if air == "soufflerie d'eau" else 0) + (10 if air == "soufflet" else 0), vie=0.7 if fond else 4, danger=0.002, apprentissage=60 + 40 * (T > 1100), echelle=150 + 60 * V)


SOUFFLE = {"outre": (1.2, 0.35, 0, 0), "soufflet à planches": (2.0, 0.5, 1, 0.5), "caisse à piston": (3.5, 0.65, 1.5, 1.5), "eau qui tombe dans un tube": (3.0, 0.12, 1.8, 0)}  # kPa, rendement, assemblage, precision


def _souffle(c, d, v, caps, M):
    kpa, eff, a, p = SOUFFLE[v["forme"]]
    L, mo, b = d["litres"], v["moteur"], _p(M, c["corps"])
    if caps.get("assemblage", 0) < a or caps.get("precision", 0) < p or v["forme"] == "outre" and (_g(b, "souplesse") < 0.4 or L > 80) or v["forme"] != "outre" and _g(b, "module") < 5 and M[c["corps"]].famille not in ("terre", "pierre") or v["forme"] == "soufflet à planches" and M[c["corps"]].famille not in ("bois", "metal") or v["forme"] != "outre" and _g(b, "traction") < 5:
        return None
    chute = v["forme"] == "eau qui tombe dans un tube"
    if chute != (mo == "eau") and chute:
        return None
    m3min = L * 30 * (L / 20) ** -0.25 / 1000 * (0.6 + 0.4 * _g(_p(M, c["peau"]), "etanche"))
    kw = m3min / 60 * kpa / eff
    if chute:
        got = (0.1, 0, 60 + 2 * L, 200 + 3 * L, 0.0, 20)
    else:
        got = _moteur(mo, kw, caps)
    if got is None:
        return None
    gens, betes, h, kgm, feu, vie = got
    kg = {"corps": 0.25 * L ** 0.9 * (_g(b, "densite") / 600) ** 0.5, "peau": 0.03 * L ** 0.8}
    return _fini(debit=m3min * 60, equipe=gens, unite="m3 d'air", kpa=kpa, chute=6.0 if chute else None, m3_min=m3min, air=min(3.0, 0.6 * kpa ** 0.6 * (1 + 0.35 * math.log10(1 + 10 * m3min))), puissance=kw, betes=betes, prix_bete=betes * 400, feu_h=feu, moteur=mo,
                 kg=kg, poids=sum(kg.values()) + kgm, cout=2 + 0.5 * L ** 0.7 + 15 * a + h, vie=min(vie, 4), echelle=80 + 100 * kw)


# === LEVER L'EAU ===============================================================================================
def _leve(m3h, h, gens, **m):
    return _fini(debit=m3h, equipe=gens, monte=h, unite="m3 d'eau levés à cette hauteur", **m)


def _balancier(c, d, v, caps, M):
    h, L, b, mo = d["hauteur"], d["litres"], _p(M, c["bras"]), v["moteur"]
    s = _p(M, c["seau"])
    if v["forme"] == "perche à contrepoids":  # une personne : 2 a 3 m3 par heure a 2,5 m
        if h > 5.5 or mo != "bras" or L > 40:
            return None
        cyc, eff, haut = 14 / (1 + 0.55 * h), 0.30, 0.0
    else:
        cyc, eff, haut = 6 / (1 + 0.12 * h), 0.42 if caps.get("assemblage", 0) > 1 else 0.28, 1.0
    kw = KW_HOMME if mo == "bras" else min(0.76, L * cyc / 60 * G * h / 1000 / eff)
    q = min(kw * eff * _SEC / (G * h), L * cyc * 0.06) * (0.6 + 0.4 * _g(s, "etanche") if M[c["seau"]].famille != "bois" else 0.92)
    got = _moteur(mo, kw, caps)
    if got is None or mo not in ("bras", "bêtes"):
        return None
    kg = {"bras": 0.02 * _g(b, "densite") * (1 + 0.4 * h), "seau": 0.12 * L, "corde": 0.15 * h * (1 + haut)}
    return _leve(q, h, got[0], betes=got[1], prix_bete=got[1] * 400, moteur=mo, puissance=kw, kg=kg, cout=6 + 2 * h + 0.2 * L + got[2] * 0.4 * (mo != "bras"), vie=3, apprentissage=1)


def _chaine(c, d, v, caps, M):
    h, forme, mo = d["hauteur"], v["forme"], v["moteur"]
    a = caps.get("assemblage", 0)
    D = h + 1.5
    if a < {"grande roue": 1.8, "chaîne de godets": 1.6, "palettes dans une auge": 1.4}[forme] or forme == "grande roue" and (h > 22 or h > 4 * a ** 1.5) or forme == "chaîne de godets" and h > 14 * a or forme == "palettes dans une auge" and h > 5.5:
        return None
    eff = {"grande roue": 0.6, "chaîne de godets": 0.55, "palettes dans une auge": 0.5}[forme]
    if mo == "courant":  # la roue porte ses godets et ses palettes : la riviere fait tout
        if forme != "grande roue":
            return None
        kw = 0.045 * D * D * min(1.0, _g(_p(M, c["bati"]), "traction") / 60)
        gens, betes, hh, feu, vie = 0.15, 0, 0.0, 0.0, 12
    else:
        kw = d["force"]
        got = _moteur(mo, kw, caps)
        if got is None:
            return None
        gens, betes, hh, _k, feu, vie = got
        kw = kw if mo != "bras" else gens * KW_HOMME
    q = kw * eff * _SEC / (G * (h + (0.2 if forme == "palettes dans une auge" else 0.9)))  # les godets montent plus haut que l'eau ne sort
    god = _p(M, c["godet"])
    kg = {"godet": (2.0 if M[c["godet"]].famille == "metal" else 1.2) * q ** 0.7 * h ** 0.5, "bati": (4.5 * D ** 2.2 if forme == "grande roue" else 40 + 14 * h)}
    return _leve(q, h, gens, betes=betes, prix_bete=betes * 400, feu_h=feu, moteur=mo, puissance=kw, kg=kg, cout=30 + 0.35 * kg["bati"] + 0.5 * kg["godet"] + hh, vie=min(vie, 2 + 3 * _g(god, "etanche") + _g(god, "choc") / 10 + 4 * (M[c["godet"]].famille == "bois")), echelle=60)


def _vis(c, d, v, caps, M):
    D, L, mo = d["diametre"], d["longueur"], v["moteur"]
    if caps.get("precision", 0) < 1 or caps.get("assemblage", 0) < 1.8 or L > 14 * D + 1.5:
        return None
    h, q = 0.52 * L, 540 * D ** 3 * (0.85 if M[c["lame"]].famille == "metal" else 0.75)
    kw = q * G * h / _SEC / 0.6
    got = _moteur(mo, kw, caps)
    if got is None:
        return None
    gens, betes, hh, _k, feu, vie = got
    kg = {"corps": _g(_p(M, c["corps"]), "densite") * 0.785 * D * D * L * 0.16, "lame": _g(_p(M, c["lame"]), "densite") * 5 * D * L * (0.012 if M[c["lame"]].famille != "metal" else 0.002)}
    return _leve(q, h, gens, betes=betes, prix_bete=betes * 400, feu_h=feu, moteur=mo, puissance=kw, kg=kg, cout=40 + 90 * D * L + hh, vie=min(vie, 6), echelle=300)


def _tube(c, d, v, caps, M):
    D, h, mo, t = d["diametre"], d["hauteur"], v["moteur"], _p(M, c["tube"])
    pousse, p = v["forme"] == "qui pousse", caps.get("precision", 0)
    if p < 1 or not pousse and h > 8.5:  # l'air ne porte pas l'eau plus haut
        return None
    if G * h / 1000 * 5 > 0.35 * _g(t, "traction") * (0.35 if M[c["tube"]].famille == "bois" else 1):  # le tube s'ouvre
        return None
    fuite = min(0.97, 0.30 + 0.14 * p + 0.12 * _g(_p(M, c["clapet"]), "souplesse") + 0.1 * _g(_p(M, c["piston"]), "souplesse")) * (1 - min(0.5, h / 400) * (p < 4))
    q = 0.785 * D * D * 0.18 * _SEC * fuite
    kw = q * G * h / _SEC / (0.45 + 0.07 * p)
    if mo == "bras":
        if KW_HOMME < kw < 2.2 * KW_HOMME:  # une personne seule pompe plus lentement
            q, kw = q * KW_HOMME / kw, KW_HOMME
        kw = max(kw, KW_HOMME * 0.3)
    got = _moteur(mo, kw, caps)
    if got is None:
        return None
    gens, betes, hh, _k, feu, vie = got
    kg = {"tube": _g(t, "densite") * math.pi * D * (h + 1) * (0.004 if M[c["tube"]].famille == "metal" else 0.02 if D < 0.12 else 0.04), "piston": 0.5 + 120 * D * D, "clapet": 0.1}
    return _leve(q, h, gens, betes=betes, prix_bete=betes * 400, feu_h=feu, moteur=mo, puissance=kw, kpa=G * h, kg=kg, cout=20 + 25 * p + 6 * h + hh, vie=min(vie, 5), apprentissage=2, echelle=400, jet=pousse)


# === FAIRE TOURNER =============================================================================================
def _cage(c, d, v, caps, M):
    n, forme = d["gens"], v["forme"]
    a = {"manivelle": 0.8, "roue où l'on marche": 1.5}[forme]
    if caps.get("assemblage", 0) < a or forme == "manivelle" and n > 4:
        return None
    kw = n * (KW_HOMME if forme == "manivelle" else 0.095)
    return _fini(puissance=kw, debit=kw, equipe=n, unite="kWh à l'arbre", kg={"roue": 10 + 160 * n * (forme != "manivelle"), "axe": 5 + 6 * n}, cout=8 + 90 * n * (forme != "manivelle"), vie=15, moteur="bras", danger=0.0003, regulier=0.9)


BETES_MANEGE = {"âne": (0.15, 200, 0.6), "boeuf": (0.38, 400, 1.0), "cheval": (0.6, 900, 1.6), "chameau": (0.5, 800, 0.8)}


def _manege(c, d, v, caps, M):
    n = d["betes"]
    kwb, prix, foin = BETES_MANEGE[v["bete"]]
    if caps.get("assemblage", 0) < 1:
        return None
    kw = n * kwb * 0.96 ** (n - 1) * (0.6 + 0.2 * min(1.0, caps.get("precision", 0) / 2))
    return _fini(puissance=kw, debit=kw, equipe=0.5 + n / 8, betes=n, espece=v["bete"], prix_bete=n * prix, foin=foin, unite="kWh à l'arbre", kg={"bras": 60 + 50 * n, "axe": 25 + 10 * n}, cout=50 + 45 * n, vie=12, moteur="bêtes", regulier=0.8)


EAUX = {  # rendement, part du diametre qui sert de chute, chute minimale
    "par-dessous": (0.22, 0.0, 0.0), "de côté": (0.5, 0.45, 0.8), "par-dessus": (0.65, 0.95, 1.2), "couchée": (0.3, 0.0, 2.0)}


def _roue_eau(c, d, v, caps, M):
    D, w, forme = d["diametre"], d["largeur"], v["eau"]
    eff, part, _ch = EAUX[forme]
    a = caps.get("assemblage", 0)
    if a < 1.5 or D > 3.2 * a or forme == "couchée" and D > 2 or w > D:
        return None
    if forme == "par-dessous":  # le courant seul, 2 m/s ; la roue donne ce que donne sa palette
        chute, q = 0.3, w * 0.16 * D * 2.0
        kw = 0.5 * 2.2 ** 3 * w * 0.16 * D * eff * 1.4
    elif forme == "couchée":
        chute, q = 3.0, 0.05 + 0.05 * w
        kw = G * q * chute * eff
    else:
        chute, q = part * D, 0.22 * w * min(1.5, D / 3) ** 0.5
        kw = G * q * chute * eff
    ab, ax = _p(M, c["aubes"]), _p(M, c["axe"])
    kw *= 0.9 if _g(ax, "traction") < 90 else 1.0
    kg = {"aubes": _g(ab, "densite") * 0.05 * D * (1.2 + w) * (0.12 if M[c["aubes"]].famille == "metal" else 1.0), "axe": _g(ax, "densite") * 0.12 * (0.6 + w) * (0.05 * D) * (0.35 if M[c["axe"]].famille == "metal" else 1.0)}
    return _fini(puissance=kw, debit=kw, equipe=0.3, unite="kWh à l'arbre", chute=chute, eau_m3s=q, kg=kg, cout=120 + 110 * D * (0.5 + w) + (250 * chute if forme != "par-dessous" else 60), vie=8 + 10 * (M[c["aubes"]].famille == "metal"), moteur="eau", regulier=0.95, echelle=500)


def _ailes(c, d, v, caps, M):
    D, forme = d["envergure"], v["axe"]
    a, vo = caps.get("assemblage", 0), _p(M, c["voile"])
    if a < 1.5 or D > 7.5 * a or forme != "debout" and caps.get("precision", 0) < 1:
        return None
    if M[c["voile"]].famille == "papier" and D > 8:
        return None
    cp = {"debout": 0.07, "couché, face au vent": 0.15, "couché, qui se tourne": 0.17}[forme] * (0.8 + 0.25 * min(1.0, caps.get("precision", 0) / 4))
    kw = 0.6 * 6.0 ** 3 * 0.785 * D * D * cp / 1000  # vent de 6 m/s
    kg = {"voile": 0.3 * D * D * 0.3 * _g(vo, "densite") / 900 if M[c["voile"]].famille != "bois" else 2.2 * D * D, "bati": 9.0 * D ** 2.1 * (0.5 if forme == "debout" else 1.0)}
    return _fini(puissance=kw, debit=kw, equipe=0.7, unite="kWh à l'arbre", kg=kg, cout=(6 if forme == "debout" else 11) * D ** 1.9 + 60, vie=10, moteur="vent", tourne=forme == "couché, qui se tourne", debout=forme == "debout", regulier=0.35, danger=0.0005, echelle=600)


# « jet » : le pot qui tourne en soufflant ; « vide » : la vapeur que l'on refroidit et l'air qui pousse ; « pousse » : elle pousse elle-meme.
def _vapeur(c, d, v, caps, M):
    D, bar, forme = d["diametre"], d["pression"], v["forme"]
    p, t, cy = caps.get("precision", 0), _p(M, c["chaudiere"]), _p(M, c["cylindre"])
    if caps.get("assemblage", 0) < 1.5 or forme != "souffle et tourne" and (p < 2 or caps.get("coulee", 0) < 700 * D * D + 20):
        return None
    tire = bar * 0.1 * 75  # MPa dans une chaudiere de tole : le rayon vaut soixante-quinze epaisseurs
    lim = _g(t, "traction") * (0.5 if _g(t, "choc") < 20 else 1.0)
    if tire > 0.7 * lim or forme.startswith("vide") and bar > 0.5 or not forme.startswith("vide") and bar < 0.8 or forme == "vide, le froid à part" and p < 2.8:
        return None
    joint = min(1.0, 0.15 + 0.14 * p + 0.2 * _g(_p(M, c["joint"]), "souplesse"))
    aire = 0.785 * D * D
    if forme == "souffle et tourne":
        kw, eff = 0.7 * aire * bar * 10, 0.002 + 0.001 * p
    elif forme.startswith("vide"):  # refroidir la vapeur dans un autre pot : le cylindre reste chaud, le quart du charbon
        a_part = forme != "vide"
        kw, eff = (70 if a_part else 58) * joint * aire * 0.45, 0.0075 * (3.2 if a_part else 1.0) * joint * (1 + 0.3 * max(0.0, p - 2.5)) * min(1.0, 0.6 + D)
    else:
        kw = 62 * bar ** 0.85 * joint * aire * (0.6 + 0.12 * p)
        eff = min(0.14, (0.016 + 0.011 * math.log(max(1.0, bar)) * joint) * (0.6 + 0.2 * p) * min(1.0, 0.55 + 1.2 * D))
    feu = 3.6 * kw / (eff * max(1.0, _g(_p(M, c["feu"]), "energie")))
    kg = {"chaudiere": 60 + 90 * kw ** 0.8 * (1 + bar / 4), "cylindre": 900 * D * D * (1 + bar / 10) + 5, "joint": 1 + 3 * D, "feu": 0.0}
    return _fini(puissance=kw, debit=kw, equipe=1 if kw < 20 else 2, unite="kWh à l'arbre", feu=c["feu"], feu_h=feu, mange_bois=feu / kw, rendement=eff, kg=kg, cout=(80 if forme == "souffle et tourne" else 900 + 300 * kw ** 0.7), vie=12 if forme != "souffle et tourne" else 5,
                 danger=0.00002 * (tire / (0.2 * lim)) ** 3, moteur="vapeur", regulier=0.95, bruit=0.5, apprentissage=60, echelle=3000 if kw > 1 else 200)


# === FRAPPER, SCIER, TOURNER JUSTE, PRESSER ====================================================================
def _marteau(c, d, v, caps, M):
    m, mo, t = d["masse"], v["moteur"], _p(M, c["tete"])
    if mo == "bras" and m > 8 or mo != "bras" and (m < 10 or caps.get("assemblage", 0) < 2):
        return None
    got = _moteur(mo, KW_HOMME if mo == "bras" else m * G * 0.5 * 1.2 / 1000 / 0.6, caps)
    if got is None:
        return None
    gens, betes, h, _k, feu, vie = got
    kjh = KW_HOMME * _SEC * 0.35 if mo == "bras" else m * G * 0.5 * 1.2 * _SEC / 1000
    return _fini(debit=kjh / 1000, equipe=gens + (0.5 if mo != "bras" else 0), unite="MJ de coups", coup=m * G * 0.5 if mo != "bras" else m * 18, dur=_g(t, "durete"), betes=betes, prix_bete=betes * 400, feu_h=feu, moteur=mo, kg={"tete": m, "manche": 0.5 if mo == "bras" else 3 * m},
                 cout=2 + 0.6 * m + h, vie=min(vie, 1 + _g(t, "choc") / 10), bruit=0.8, echelle=60 if mo == "bras" else 800)


def _scie(c, d, v, caps, M):
    n, mo, l = d["lames"], v["moteur"], _p(M, c["lame"])
    if _g(l, "durete") < 3.4 or _g(l, "choc") < 20 and M[c["lame"]].famille != "pierre" or M[c["lame"]].famille == "pierre" and (n > 1 or mo != "bras") or mo == "bras" and n > 1 or n > 2 and caps.get("precision", 0) < 1.8:
        return None
    mord = min(1.0, _g(l, "durete") / 6) * (0.35 if M[c["lame"]].famille == "pierre" else 1.0)
    kw = 2 * KW_HOMME if mo == "bras" else 1.6 * n ** 0.8
    got = _moteur(mo, kw, caps)
    if got is None:
        return None
    gens, betes, h, _k, feu, vie = got
    # Deux scieurs de long : dix a quinze metres carres de planche par jour ; deux cent cinquante a quatre cents kJ le metre carre.
    return _fini(debit=kw * _SEC / 370 * mord, equipe=gens + (0.6 if mo != "bras" else 0), unite="m2 de planche", betes=betes, prix_bete=betes * 400, feu_h=feu, moteur=mo, kg={"lame": 3.0 * n, "cadre": 12 + (600 if mo != "bras" else 0)}, cout=8 + 6 * n + h * 1.1, vie=min(vie, 6), bruit=0.5, echelle=80 if mo == "bras" else 700)


def _tour(c, d, v, caps, M):
    mo, guide, o, b = v["moteur"], v["guide"], _p(M, c["outil"]), _p(M, c["bati"])
    if _g(o, "durete") < 3.4 or caps.get("assemblage", 0) < 1:
        return None
    met = M[c["bati"]].famille == "metal"
    if guide == "vis" and (caps.get("precision", 0) < 2.2 or not met):
        return None
    got = _moteur(mo, {"bras": 0.06, "bêtes": 0.3}.get(mo, 0.7), caps)
    if got is None:
        return None
    gens, betes, h, _k, feu, vie = got
    juste = min(5.0, 0.8 + 0.6 * min(1.0, _g(o, "durete") / 6) + 0.45 * met + (1.5 if guide == "vis" else 0.0) + 0.25 * (mo != "bras") + 0.25 * caps.get("mesure", 0))
    return _fini(juste=juste, debit={"bras": 1.0}.get(mo, 3.0) * (1.5 if guide == "vis" else 1.0) * min(1.0, _g(o, "durete") / 6), equipe=gens + (1 if mo != "bras" else 0), unite="pièces rondes", betes=betes, prix_bete=betes * 400, feu_h=feu, moteur=mo,
                 kg={"outil": 0.5, "bati": 40 + 260 * met}, cout=30 + 250 * (guide == "vis") + h, vie=min(vie, 12), apprentissage=300, echelle=400)


def _presse(c, d, v, caps, M):
    b, forme, L, p = _p(M, c["corps"]), v["force"], d["bras"], caps.get("precision", 0)
    need = {"poids au bout du bras": (0.5, 0), "coins que l'on frappe": (0.8, 0), "vis": (1.5, 1.6), "eau poussée": (2, 3)}[forme]
    if caps.get("assemblage", 0) < need[0] or p < need[1]:
        return None
    kn = {"poids au bout du bras": 6.0 * L, "coins que l'on frappe": 45 + 6 * L, "vis": (18 + 14 * p) * (0.6 + 0.15 * L), "eau poussée": 150 + 120 * L}[forme]
    kn = min(kn, _g(b, "traction") * 1.1 + 5)  # le bati casse avant
    serre = kn / (kn + 35)
    cyc = {"poids au bout du bras": 0.5, "coins que l'on frappe": 1.0, "vis": 1.3, "eau poussée": 2.5}[forme]
    return _fini(force=kn, tire=0.25 + 0.6 * serre, debit=30 * cyc * (0.5 + serre), equipe=2 if forme != "eau poussée" else 1.5, unite="kg de graines pressées", kg={"corps": 60 + 80 * L}, cout=15 + 12 * L + 60 * need[1], vie=20, echelle=200)


# === PORTER SUR TERRE ==========================================================================================
PORTEURS = {  # charge kg, km par jour, prix en heures, gens par porteur, foin en heures par jour
    "dos": (25, 26, 0, 1.0, 0.0), "tête": (22, 27, 0, 1.0, 0.0), "âne": (65, 25, 200, 0.3, 0.6), "boeuf": (100, 18, 400, 0.3, 1.0), "mulet": (120, 32, 800, 0.25, 1.4), "chameau": (180, 33, 800, 0.17, 0.8), "lama": (30, 20, 150, 0.08, 0.2), "renne": (40, 30, 250, 0.3, 0.3), "chien": (12, 25, 40, 0.3, 0.4)}


def _roule(cout_jour, charge, km, vide=0.65):
    """Heures de travail pour une tonne sur un kilometre ; « vide » : la part du chemin faite charge."""
    return cout_jour / max(1e-6, charge / 1000 * km * vide)


def _portage(c, d, v, caps, M):
    q0, km, prix, gens, foin = PORTEURS[v["porteur"]]
    f, s = d["charge"], _p(M, c["harnais"])
    aide = 1.15 if v["porteur"] in ("dos", "tête") and M[c["harnais"]].famille == "bois" else 1.0  # la hotte ou la palanche
    q, km = q0 * f * aide, km * (1.4 - 0.4 * f)
    jour = 8 * gens + foin + prix * 0.15 / 250
    return _fini(charge=q, km_jour=km, cout_tkm=_roule(jour, q, km), equipe=gens, betes=0 if v["porteur"] in ("dos", "tête") else 1, espece=None if v["porteur"] in ("dos", "tête") else v["porteur"], prix_bete=prix, mode="pas", passe=1.0, kg={"harnais": 1 + q * 0.06 * (_g(s, "densite") / 900) ** 0.5}, cout=2 + q * 0.04, vie=2, unite="t.km", apprentissage=1)


TRAITS = {  # newtons, km par jour, prix, gens, foin
    "homme": (190, 24, 0, 1.0, 0.0), "chiens": (400, 45, 250, 1.0, 1.5), "renne": (250, 40, 250, 0.5, 0.3), "deux boeufs": (1250, 17, 800, 1.0, 2.0), "cheval": (680, 32, 900, 1.0, 1.6), "quatre chevaux": (2400, 34, 3600, 1.3, 6.4), "chameau": (800, 30, 800, 0.6, 0.8), "voile": (190, 26, 0, 1.0, 0.0)}


ESPECE = {"chiens": "chien", "renne": "renne", "deux boeufs": "boeuf", "cheval": "cheval", "quatre chevaux": "cheval", "chameau": "chameau"}


PAR_QUI = {"cheval": "un cheval", "chameau": "un chameau", "renne": "un renne", "chiens": "des chiens"}


def _glisse(p):
    return min(1.0, 0.55 + 0.45 * _g(p, "durete") / 4)


def _traineau(c, d, v, caps, M):
    q, (F, km, prix, gens, foin) = d["charge"], TRAITS[v["trait"]]
    if v["trait"] == "voile":
        return None
    lisse = _glisse(_p(M, c["patin"]))
    mu_n, mu_t, tare = 0.065 / lisse, 0.42, 0.18 * q + 6
    neige, terre = min(q, F / (G * mu_n) - tare), min(q, F / (G * mu_t) - tare)
    if neige < 0.4 * q:
        return None
    jour = 8 * gens + foin + prix * 0.15 / 250
    return _fini(charge=neige, km_jour=km, charge_neige=neige, charge_terre=max(0.0, terre), jour=jour, cout_tkm=_roule(jour, neige, km), equipe=gens, betes=1 if prix else 0, espece=ESPECE.get(v["trait"]), prix_bete=prix, mode="glisse", kg={"patin": 0.03 * q + 1, "caisse": tare}, cout=5 + 0.05 * q, vie=4, unite="t.km", apprentissage=3)


def _crr(route, R):
    """Resistance d'une roue : boue 0,14 ; terre battue 0,07 ; pave 0,025."""
    return (0.14 - 0.115 * route) * (0.6 / R) ** 0.5


def _chariot(c, d, v, caps, M):
    q, n, D, plein = d["charge"], int(v["roues"]), d["diametre"], v["roue"] == "pleine"
    a = caps.get("assemblage", 0)
    r, cer = _p(M, c["roue"]), _p(M, c["cercle"])
    if a < (0.9 if plein else 2.3) or n == 4 and a < 1.3 or n == 1 and q > 260 or q / n > 900 * _g(r, "traction") / 100 * (1.3 if c["cercle"] else 1.0):
        return None
    F, km, prix, gens, foin = TRAITS[v["trait"]]
    if v["trait"] == "voile" and n != 1 or n == 1 and v["trait"] not in ("homme", "voile") or v["trait"] == "chiens":
        return None
    kgr = n * _g(r, "densite") * 0.785 * D * D * (0.07 if plein else 0.022) * (0.3 if M[c["roue"]].famille == "metal" else 1.0)
    tare = 0.16 * q + 8 * n + kgr
    k = _crr(0.5, D / 2) * (0.75 if _g(cer, "ressort") > 2000 else 1.0) + 0.006 * (1.0 if M[c["essieu"]].famille == "metal" else 1.7)
    porte = min(q, F / (G * k) - tare)
    if porte < 0.35 * q:
        return None
    jour = 8 * gens + foin + prix * 0.15 / 250
    kg = {"roue": kgr, "cercle": n * D * 3.1 * (2.2 if M[c["cercle"]].famille == "metal" else 0.8) if c["cercle"] else 0.0, "essieu": 4 * n, "caisse": tare - kgr}
    kg = {k2: x for k2, x in kg.items() if k2 != "caisse"} | {"roue": tare}
    return _fini(charge=porte, km_jour=km, voulue=q, tare=tare, traction=F, axe=0.006 * (1.0 if M[c["essieu"]].famille == "metal" else 1.7), rayon=D / 2, mou=0.75 if _g(cer, "ressort") > 2000 else 1.0, jour=jour, voile=v["trait"] == "voile", cout_tkm=_roule(jour, porte, km), equipe=gens,
                 betes=1 if prix else 0, espece=ESPECE.get(v["trait"]), prix_bete=prix, mode="roue", passe={1: 0.12, 2: 0.3, 4: 0.4}[n], kg=kg, cout=(6 + 10 * D) * n * (1 if plein else 2.5) + 0.06 * q + 10, vie=3 + 5 * bool(c["cercle"]), unite="t.km", apprentissage=4)


def _rail(c, d, v, caps, M):
    q, n, r, tr = d["charge"], d["wagons"], _p(M, c["rail"]), v["trait"]
    fam = M[c["rail"]].famille
    tenu = {"bois": 1200, "pierre": 3000, "metal": 60 * _g(r, "traction") * (0.5 if _g(r, "choc") < 20 else 1.0)}.get(fam, 0)
    if q > tenu or caps.get("assemblage", 0) < 1.5 or q > 2500 and caps.get("precision", 0) < 2:
        return None
    k = {"bois": 0.016, "pierre": 0.02, "metal": 0.006}[fam] + 0.003
    t = 1.35 * q * n
    F, kmj, prix, gens, foin, feu, h = {"homme": (190, 24, 0, 1, 0, 0, 0), "cheval": (680, 28, 900, 1, 1.6, 0, 0), "pente": (1e9, 60, 0, 1, 0, 0, 200), "vapeur": (0, 150, 0, 3, 0, 1, 12000)}[tr]
    if tr == "vapeur":
        if caps.get("precision", 0) < 3 or fam != "metal" or caps.get("coulee", 0) < 300:
            return None
        F = 9000.0 * min(4.0, caps["precision"] - 2)
    porte = min(1.0, F / (G * k * t))
    if porte < 0.6:
        return None
    kgkm = {"bois": 60e3, "pierre": 300e3, "metal": 2000 * (12 + q / 160)}[fam]
    jour = 8 * gens + foin + prix * 0.15 / 250 + (30 * kmj * 27 / 27 * 0.02 * 10 if feu else 0)
    return _fini(charge=q * n * porte, km_jour=kmj, jour=jour, cout_tkm=_roule(jour, q * n * porte, kmj, 0.55), voie_km={"bois": 1500, "pierre": 9000, "metal": 4000}[fam], voie_kg=kgkm, voie_mat=c["rail"], descend=tr == "pente", vie_voie={"bois": 5, "pierre": 60, "metal": 20}[fam], equipe=gens, betes=1 if prix else 0, espece=ESPECE.get(tr), prix_bete=prix,
                 feu_km=8 * feu, mode="rail", kg={"rail": kgkm, "roue": 0.35 * q * n}, cout={"bois": 1500, "pierre": 9000, "metal": 4000}[fam] + h + 0.1 * q * n, vie=20, unite="t.km", echelle=3000)


# === PORTER SUR L'EAU ==========================================================================================
def _radeau(c, d, v, caps, M):
    m, S = M[c["corps"]], d["surface"]
    rho = {"peau": 90, "terre": 420, "fibre": 260}.get(m.famille, _g(m.props, "densite"))  # outres gonflees, pots retournes et scelles, gerbes
    if rho > 900 or m.famille == "terre" and (_g(m.props, "etanche") < 0.35 or _g(m.props, "traction") < 7) or m.id in ("boyau", "parchemin"):
        return None
    ep = 0.35 if m.famille in ("bois", "peau") else 0.3
    q = 0.55 * (1000 - rho) * S * ep
    gens = 1 + S / 25
    return _fini(charge=q, km_jour=30, cout_tkm=_roule(8 * gens, q, 30, 0.45), equipe=gens, tirant=ep * 0.9, houle=0.12, mode="eau", descend=True, km_mer=0.0, voile=False, kg={"corps": rho * S * ep, "lien": 0.4 * S}, cout=1.5 * S + (4 * S if m.famille == "peau" else 0), vie={"peau": 0.4, "fibre": 0.5, "terre": 1.0}.get(m.famille, 2), unite="t.km", danger=0.002)


COQUES = {"creusée": (0.0, 9.0), "peau tendue": (0.3, 7.0), "cousue": (1.2, 22.0), "à tenons": (2.4, 34.0), "clouée": (2.2, 27.0)}  # assemblage, heures par metre carre de longueur


def _coque(c, d, v, caps, M):
    L, forme, b, lien = d["longueur"], v["forme"], M[c["coque"]], c["lien"]
    a, hL = COQUES[forme]
    A = caps.get("assemblage", 0)
    fl, met = M[lien].famille if lien else "", b.famille == "metal"
    if A < a or (forme == "peau tendue") != (b.famille == "peau") or forme == "cousue" and fl not in ("fibre", "peau") or forme == "clouée" and fl != "metal" or met and (forme != "clouée" or caps.get("precision", 0) < 2.8 or caps.get("force", 0) < 30):
        return None
    if L > {"creusée": 20, "peau tendue": 14, "cousue": 18 + 4 * A, "à tenons": 14 + 9 * A, "clouée": 15 + 10 * A}[forme] * (2.0 if met else 1.0):
        return None
    roseau = b.id == "roseau"
    if b.id in ("boyau", "parchemin", "osier") or b.id == "bambou" and forme == "creusée":
        return None
    if roseau and (forme != "cousue" or L > 20):
        return None
    B = min(1.15, 0.11 * L) if forme == "creusée" else L / (3.6 if L > 6 else 3.0)
    T = 0.30 * B if forme != "creusée" else 0.38 * B
    depl = 0.45 * L * B * T * 1025 if not roseau else 0.3 * L * B * T * 1025
    joint = 1.0 if forme == "creusée" else min(1.0, 0.45 + 0.55 * _g(_p(M, c["joint"]), "etanche") + (0.25 if forme == "à tenons" else 0) + 0.3 * met)
    q = depl * (0.54 if forme != "creusée" else 0.62) * (0.6 + 0.4 * joint)
    pousse, vo = v["pousse"], _p(M, c["voile"])
    if pousse.startswith("voile"):
        if not c["voile"] or _g(vo, "souplesse") < 0.2 or L < 5 or pousse == "voile en biais" and A < 1:
            return None
        tiss = {"fibre": 1.0, "papier": 0.75, "peau": 0.8}.get(M[c["voile"]].famille, 0.9)
        noeuds = 1.05 * math.sqrt(L) * tiss * (0.75 if pousse == "voile en biais" else 0.6)
        gens, km = 1.5 + 0.022 * L ** 1.75, noeuds * 1.85 * (11 if L < 14 else 15)
    elif pousse == "rames":
        gens, km = 1 + 0.025 * L * L, 40.0  # les barques de charge ont peu de rameurs
        q -= 90 * gens
    else:  # tiree de la rive, ou poussee a la perche
        gens, km = 2 + L / 12, 22.0
    if q <= 40:
        return None
    houle = min(1.0, (L / 26) ** 0.8 * {"creusée": 0.55, "peau tendue": 1.1, "cousue": 0.8, "à tenons": 1.0, "clouée": 1.1}[forme] * joint)
    cout = hL * L * L * (0.35 if forme == "peau tendue" else 1.0) * (0.35 if roseau else 1.0) + (6 * L if pousse.startswith("voile") else 0)
    vie = {"creusée": 8, "peau tendue": 3, "cousue": 8, "à tenons": 20, "clouée": 18}[forme] * (0.4 + 0.6 * joint) * (0.12 if roseau else 1)
    prix = cout * (0.08 + 1 / vie) / 200
    kg = {"coque": depl * 0.38 * (0.75 if met else 1), "lien": {"clouée": 0.02 * depl, "cousue": 0.006 * depl}.get(forme, 0.0), "joint": 0.004 * depl if c["joint"] else 0.0, "voile": 0.9 * 1.1 * L * B * 0.4 if pousse.startswith("voile") else 0.0}
    return _fini(charge=q, km_jour=km, equipe=gens, tirant=T, houle=houle, mode="eau", descend=False, voile=pousse.startswith("voile"), biais=pousse == "voile en biais", km_mer=km if L >= 5 else 0.0, jour=10 * gens + prix, cout_tkm=_roule(10 * gens + prix, q, km, 0.7), kg=kg, cout=cout, vie=vie, unite="t.km", apprentissage=30 + 3 * L, echelle=100 + 6 * L * L, danger=0.004 * (1.1 - houle))


# === GARDER ====================================================================================================
def _reserve(c, d, v, caps, M):
    p, V, lieu, bou = M[c["paroi"]], d["volume"], v["lieu"], _p(M, c["bouchon"])
    et = _g(p.props, "etanche")
    pot = p.famille in ("terre", "metal", "verre") and _g(p.props, "traction") > 4
    if pot and V > 0.25 + 0.5 * caps.get("assemblage", 0) or p.famille in ("fibre", "peau") and V > 4 or V > 12 and caps.get("assemblage", 0) < 1.2 or lieu == "sur pieds" and V > 60:
        return None
    if p.famille == "terre" and _g(p.props, "traction") < 1 and (lieu == "sur pieds" and (V > 4 or p.id == "terre_damee") or V <= 0.7 and p.id != "argile"):  # la terre battue ne tient ni en jarre, ni en l'air
        return None
    ferme = _g(bou, "etanche") * (1.0 if et > 0.5 or lieu == "sous terre" else 0.5)
    betes = {"sous terre": 0.05, "au sol": 0.14, "sur pieds": 0.07}[lieu] * (0.3 if pot or p.famille in ("pierre", "metal") else 1.6 if p.famille in ("fibre", "peau") else 1.0) * (1 - 0.7 * ferme)
    eau = {"sous terre": 0.35, "au sol": 0.14, "sur pieds": 0.06}[lieu] * (1 - 0.9 * max(et, 0.0)) * (1 - 0.4 * ferme)
    kg = {"paroi": max(2.0, _g(p.props, "densite") * 6 * V ** (2 / 3) * (0.012 if pot else 0.03 if p.famille in ("bois", "peau") else 0.05 if p.famille == "fibre" else 0.18)) * (0.15 if lieu == "sous terre" and not pot else 1.0), "bouchon": 1 + 8 * V ** 0.66 if c["bouchon"] else 0.0}
    creuse = 2.2 * V if lieu == "sous terre" else 0
    return _fini(contenance=750 * V, perte_sec=0.015 + betes, perte_humide=0.015 + betes + eau, unite="kg de grain gardés un an", kg=kg, cout=1 + creuse + 5 * V ** 0.66 * (2.5 if lieu == "sur pieds" else 1.0) + 0.02 * kg["paroi"], vie={"sous terre": 12, "au sol": 10, "sur pieds": 15}[lieu] * (0.25 if p.famille in ("fibre", "peau") else 1.0), cache=lieu == "sous terre")


FACONS = {  # semaines, kilos d'agent pour cent kilos, qualite, heures, ce que l'agent doit etre
    "sécher": (40, 0, 0.80, 22, ()), "fumer": (30, 60, 0.9, 12, ("bois_sec", "broussaille", "tourbe", "bouse")), "saler": (42, 22, 0.8, 6, ("sel",)), "couvrir de glace": (20, 90, 1.0, 3, ("glace",)),
    "noyer dans la graisse": (28, 55, 1.0, 14, ("graisse", "huile")), "noyer dans le vinaigre": (30, 60, 0.75, 6, ("vinaigre", "vin")), "noyer dans le miel": (90, 90, 1.0, 5, ("miel", "sucre")), "bouillir et fermer": (150, 25, 0.95, 16, ("bois_sec", "charbon_de_bois", "houille", "broussaille", "tourbe", "bouse"))}


def _conserve(c, d, v, caps, M):
    sem, agent, q, h, bons = FACONS[v["forme"]]
    pot, n = _p(M, c["pot"]), d["lot"]
    if bons and c["agent"] not in bons or bons and not c["agent"]:
        return None
    if v["forme"].startswith("noyer") and _g(pot, "etanche") < 0.35:
        return None
    if v["forme"] == "bouillir et fermer":
        # il faut un pot qui ne boit pas, un bouchon qui tient, et savoir refaire pareil
        if _g(pot, "etanche") < 0.95 or not _g(_p(M, c["bouchon"]), "etanche") > 0.8 or caps.get("mesure", 0) < 1.5:
            return None
        sem *= min(1.0, 0.5 + 0.15 * caps.get("mesure", 0))
    lourd = 0 if v["forme"] in ("sécher", "fumer") else 14 if M[c["pot"]].famille != "metal" else 7
    kg = {"agent": agent * n / 100, "pot": lourd * n / 100, "bouchon": 0.3 * n / 100}
    return _fini(garde=sem, garde_humide=sem * {"sécher": 0.3, "fumer": 0.7}.get(v["forme"], 1.0), bon=q, facon=v["forme"], lot=n, debit=n / (h * n / 100 * (n / 100) ** -0.2 + 1), unite="kg gardés", kg=kg, cout=1 + h * n / 100 * (n / 100) ** -0.2, vie=1, allege=3.2 if v["forme"] in ("sécher", "fumer") else 0.8)


def _glaciere(c, d, v, caps, M):
    V, ep, iso = d["volume"], d["epaisseur"], _p(M, c["autour"])
    lam = 0.05 * math.exp(_g(iso, "densite") / 700)
    fond = lam / ep * 6 * V ** (2 / 3) * 14 * 86400 * 180 / 334e3 * (0.6 if v["lieu"] == "sous terre" else 1.0)
    masse = 800 * V
    return _fini(contenance=masse, perte=min(1.0, fond / masse), mois=min(30.0, 6 * masse / fond), unite="kg de glace gardés six mois", kg={"glace": masse, "autour": _g(iso, "densite") * ep * 6 * V ** (2 / 3)}, cout=10 + 3 * V + 0.02 * masse + (2 * V if v["lieu"] == "sous terre" else 0), vie=15, equipe=2)


# === ECLAIRER, VOIR ============================================================================================
LUEUR = {"huile": 0.075, "graisse": 0.09, "cire": 0.13, "petrole": 0.14, "resine": 0.05, "poix": 0.04, "bitume": 0.04, "bois_sec": 0.004, "broussaille": 0.003, "charbon_de_bois": 0.0005}  # lumens par watt, meche a l'air libre


def _lampe(c, d, v, caps, M):
    b, n, abri = c["feu"], d["meches"], _p(M, c["abri"])
    k = LUEUR.get(b, 0)
    if not k:
        return None
    w = 75.0
    if v["air"] == "tirage":  # la meche creuse et le tube de verre qui aspire
        if _g(abri, "clair") < 0.55 or _g(abri, "tient_chaud") < 300 or caps.get("precision", 0) < 1.5 or b not in ("huile", "petrole"):
            return None
        k, w = k * 2.3, 420.0
    lm = n * w * k * (_g(abri, "clair") ** 0.5 if c["abri"] else 1.0) * {"rien": 1.0, "miroir": 1.0 + 0.8 * (caps.get("precision", 0) > 1)}[v["renvoi"]]
    kgh = n * w * 3.6 / 1000 / _g(_p(M, b), "energie")
    fumee = {"cire": 0.1, "huile": 0.4, "petrole": 0.6, "graisse": 0.8}.get(b, 1.0) * (0.2 if v["air"] == "tirage" else 1.0)
    return _fini(lumiere=lm, debit=lm, equipe=0.02, unite="lumens", feu=b, kg_h=kgh, fumee=fumee, vent=0.9 if c["abri"] else 0.1, kg={"corps": 0.3 + 0.1 * n, "feu": 0.0, "abri": 0.3 if c["abri"] else 0.0}, cout=0.5 + 2.5 * bool(c["abri"]) + (15 if v["air"] == "tirage" else 0), vie=5, danger=0.0003 if not c["abri"] else 0.00005)


def _oeil(c, d, v, caps, M):
    g, D, forme = _p(M, c["verre"]), d["diametre"], v["montage"]
    p, x = caps.get("precision", 0), d["grossit"]
    miroir = forme == "miroir creux"
    if miroir and (M[c["verre"]].famille != "metal" or p < 2.5) or not miroir and _g(g, "clair") < 0.5 or p < 2.6:
        return None
    if forme == "une lentille":
        if x > 3 + 9 * (p - 2.2) or c["tube"]:
            return None
        loin = 0.0
    else:
        if not c["tube"] or p < 3.3 or x > 2 + 4.5 * (p - 2.2) ** 1.5 * (2 if miroir else 1):
            return None
        loin = x
    clair = _g(g, "clair") ** (1 if forme == "une lentille" else 2) if not miroir else 0.6
    net = clair * min(1.0, p / (0.8 + 0.1 * x ** 0.7)) * min(1.0, D / 0.02) ** 0.3
    kg = {"verre": 2500 * 0.785 * D * D * 0.008 * (1 if forme == "une lentille" else 2), "tube": 0.4 + 0.01 * x if c["tube"] else 0.0}
    return _fini(voir_loin=loin * net, voir_petit=x * net if forme == "une lentille" else 0.6 * x * net, net=net, grossit=x, unite="fois plus gros", kg=kg, cout=4 + 900 * D * D * _g(g, "durete") / 5 * (0.4 + 0.12 * x) + (12 if c["tube"] else 0), vie=20, echelle=600)


# === LE TEMPS, LE CAP ==========================================================================================
def _coule(c, d, v, caps, M):
    f, vase, L = M[c["coule"]], _p(M, c["vase"]), d["litres"]
    p, me = caps.get("precision", 0), caps.get("mesure", 0)
    grain = f.famille == "terre"
    if grain and (_g(vase, "clair") < 0.5 or _g(f.props, "traction") > 0.05 or caps.get("finesse", 0) < 1) or not grain and _g(vase, "etanche") < 0.35:
        return None
    egal = v["niveau"] == "trop-plein"  # un premier vase garde le niveau du second
    if egal and grain:
        return None
    err = (45 if not egal else 14) / (0.6 + 0.4 * p) / (0.7 + 0.3 * me) * (1.2 / (0.2 + L ** 0.12)) if not grain else 25 / (0.7 + 0.3 * p)
    return _fini(erreur=err, heures=L * 0.6 if not grain else L, la_nuit=1.0, gel=not grain and c["coule"] in ("eau", "eau_de_mer"), en_mer=0.6 if grain else 0.05, unite="minutes d'erreur par jour", kg={"vase": 0.6 * L ** 0.8 + 0.5, "coule": 0.0}, cout=3 + 1.2 * L ** 0.7 + (30 if egal else 0) + 8 * p, vie=15, equipe=0.05)


def _ombre(c, d, v, caps, M):
    h, me = d["hauteur"], caps.get("mesure", 0)
    err = max(2.0, 40 / (0.6 + 0.5 * me) / h ** 0.3 * (0.5 if v["trait"] == "penché vers le nord" else 1.0))
    if v["trait"] == "penché vers le nord" and me < 1.5:
        return None
    return _fini(erreur=err, la_nuit=0.0, en_mer=0.0, unite="minutes d'erreur par jour de soleil", kg={"corps": 0.02 * _g(_p(M, c["corps"]), "densite") * h ** 1.5}, cout=2 + 6 * h ** 1.5, vie=80, equipe=0.01)


def _horloge(c, d, v, caps, M):
    p, bat, tire, r = caps.get("precision", 0), v["bat"], v["tire"], _p(M, c["roues"])
    n, met = d["roues"], M[c["roues"]].famille == "metal"
    if p < {"barre à poids": 1.4, "pendule": 2.0, "ressort": 2.8}[bat] or caps.get("assemblage", 0) < 2 or n < 3 or not met and p > 3 and n > 5:
        return None
    if tire == "ressort" and not _g(_p(M, c["ressort"]), "ressort") >= 100 or bat == "ressort" and not _g(_p(M, c["ressort"]), "ressort") >= 120:
        return None
    dur = 0.6 + 0.4 * min(1.0, _g(r, "durete") / 4)
    err = {"barre à poids": 60.0, "pendule": 4.0, "ressort": 30.0}[bat] / 2.6 ** (p - 1.4) / dur * {"poids": 1.0, "ressort": 1.4, "eau": 1.6}[tire] * (1.0 if met else 1.6)
    petit = d["taille"]
    if petit < 0.15 and (p < 3 or tire != "ressort" or bat != "ressort"):
        return None
    kg = {"roues": 900 * petit ** 2.2 * (1 if met else 0.15) + 0.03, "ressort": 0.3 * petit if c["ressort"] else 0.0}
    return _fini(erreur=err, la_nuit=1.0, gel=tire == "eau", en_mer=0.9 if bat == "ressort" and tire == "ressort" else 0.05, sonne=n >= 6, unite="minutes d'erreur par jour", kg=kg, cout=80 + 60 * n + 60 * p + (150 if petit < 0.15 else 60 * petit), vie=40, echelle=3000, equipe=0.02)


def _aiguille(c, d, v, caps, M):
    a = _g(_p(M, c["aimant"]), "aimant")
    if a < 0.25:
        return None
    frot = {"flotte sur l'eau": 5.0, "pend à un fil": 6.0, "sur une pointe": 3.0}[v["porte"]]
    if v["porte"] == "sur une pointe" and caps.get("precision", 0) < 1:
        return None
    err = 1.0 + frot / a / (0.6 + 0.4 * caps.get("precision", 0)) * (0.06 / d["longueur"]) ** 0.5
    houle = {"flotte sur l'eau": 0.35, "pend à un fil": 0.25, "sur une pointe": 0.85}[v["porte"]]
    return _fini(erreur=err, houle=houle, unite="degrés d'erreur", kg={"aimant": 0.02 + d["longueur"]}, cout=3 + 6 * (v["porte"] == "sur une pointe"), vie=12, apprentissage=2)


# === NOTER, COPIER, DIRE AU LOIN ===============================================================================
SIGNES = {"entaille": (50, ("bois", "corne", "pierre", "terre")), "noeud": (45, ("fibre", "peau")), "creusé": (0, ("terre", "pierre", "metal", "bois", "corne", "combustible")), "tracé": (650, ("papier", "peau", "bois", "fibre", "terre", "pierre", "corne"))}


def _signes(c, d, v, caps, M):
    s, forme = M[c["support"]], v["signe"]
    w, bons = SIGNES[forme]
    pr = s.props
    if s.famille not in bons or s.famille == "combustible" and _g(pr, "lisse") < .5 or forme == "tracé" and (not c["encre"] or _g(pr, "lisse") < 0.35) or forme == "noeud" and _g(pr, "souplesse") < 0.4:
        return None
    if forme == "creusé":  # la terre molle prend l'empreinte, la pierre se taille
        w = 220 if _g(pr, "durete") <= 1.0 else 9 * 6 / _g(pr, "durete") if s.famille in ("pierre", "metal") else 40
    if forme == "tracé":
        w *= (0.4 + 0.6 * _g(pr, "lisse")) * (0.8 if _g(_p(M, c["encre"]), "souplesse") < 0.5 else 1.0)
    dur = {"pierre": 2000, "metal": 1500, "terre": 1500 if _g(pr, "durete") >= 3 else 250, "peau": 900, "papier": 300, "corne": 1500, "bois": 40, "fibre": 100, "combustible": 60}[s.famille]
    # Combien de mots tiennent sur un metre carre, et combien pese ce metre carre.
    m2 = {"tracé": 9000, "creusé": 5000 if _g(pr, "durete") <= 1.0 else 1500, "entaille": 500, "noeud": 600}[forme]
    ep = {"papier": 0.0001, "peau": 0.0003, "fibre": 0.001, "terre": 0.02, "pierre": 0.05, "metal": 0.002, "bois": 0.006, "corne": 0.006, "combustible": 0.004}[s.famille]
    kgm = _g(pr, "densite") * ep / m2 * 1000 / (2 if forme == "tracé" and s.famille in ("papier", "peau") else 1)
    return _fini(signes_h=w, kg_mille=kgm, dure=dur, langue=0.15 if forme in ("entaille", "noeud") else 1.0, unite="mots par heure", kg={"support": kgm * d["mille_mots"], "encre": 0.002 * d["mille_mots"] if c["encre"] else 0.0}, cout=0.5 + 1000 * d["mille_mots"] / w, vie=dur, pluie=0.3 if s.famille in ("papier", "terre") and _g(pr, "durete") < 3 else 0.9, apprentissage=20 if forme in ("entaille", "noeud") else 700, reecrit=c["support"] in ("cire", "argile", "ardoise"))


def _marque(c, d, v, caps, M):
    f, forme, presse, s = _p(M, c["forme"]), v["forme"], v["presse"], M[c["support"]]
    mots, me, p, moule = d["mots"], M[c["forme"]].famille, caps.get("precision", 0), 0.0
    if s.famille not in ("papier", "fibre", "peau") and _g(s.props, "durete") > 1.2 or _g(s.props, "lisse") < 0.3 and mots > 30 or not c["encre"] and _g(s.props, "durete") > 1.2:
        return None
    if presse == "vis" and p < 1.6 or presse == "rouleau" and (p < 3 or caps.get("force", 0) < 2):
        return None
    if forme == "signes que l'on range":
        if mots < 30 or me == "pierre" or me in ("bois", "terre") and mots > 700 or p < 1.2:
            return None
        juste = min(1.0, (0.55 if me == "bois" else 0.6 if me == "terre" else 0.75 + 0.1 * p) + 0.05 * p)
        prep = mots / (260 * juste)  # composer puis defaire
        # Heures pour UN signe, et pour le moule d'un signe : fondre va vite mais demande un moule, tailler l'os prend un quart d'heure.
        if me == "metal":
            taille, moule = (0.02, 3.0) if _g(f, "fusion") <= 700 else (0.08, 1.5) if _g(f, "fusion") <= 1250 else (1.0, 0.0)
        else:
            taille = {"bois": 0.1, "terre": 0.07}.get(me, 0.25)
    else:
        prep, taille = mots * {"bois": 0.06, "terre": 0.05, "metal": 0.25, "pierre": 0.4, "corne": 0.2}.get(me, 0.15), 0.0  # une page de trois cents mots : deux a trois jours
        juste = 0.9
    feuilles = {"main": 170, "vis": 230 if mots > 60 else 300, "rouleau": 1100}[presse] * (0.7 if s.famille == "terre" else 1.0)
    gens = {"main": 1, "vis": 2, "rouleau": 2}[presse]
    tient = 300 + 25000 * min(1.0, _g(f, "durete") / 4) * min(1.0, _g(f, "choc") / 60 + 0.25)
    machine = {"main": 5, "vis": 400, "rouleau": 4000}[presse]
    return _fini(prepare=prep, par_mille=1000 / (feuilles * mots) * gens, casse=taille, moule=moule, mots=mots, tient=tient, signes_h=feuilles * mots / gens, juste=juste, presse=presse, equipe=gens, livre_kg=_g(s.props, "densite") * {"papier": 0.0001, "peau": 0.0003, "fibre": 0.001, "terre": 0.02, "pierre": 0.05, "metal": 0.002, "bois": 0.006, "corne": 0.006}.get(s.famille, 0.004) / 5000 * 1000, unite="mots copiés par heure", kg={"forme": 0.002 * mots * _g(f, "densite") / 700 + (120 if taille else 0) * _g(f, "densite") / 7000, "support": 0.0, "encre": 0.0}, cout=prep + machine, vie=20, apprentissage=300, echelle=2000 if mots > 60 else 100)


def _relais(c, d, v, caps, M):
    qui, km = v["qui"], d["etape"]
    vit, foin, prix, max_mots = {"coureur": (9.5, 0, 0, 600), "cheval": (17, 1.6, 900, 5000), "chameau": (12, 0.8, 800, 5000), "pigeon": (60, 0.05, 15, 60)}[qui]
    if qui == "pigeon":
        km, gens_km = 150.0, 0.01
    else:
        vit *= min(1.0, (28 if qui == "cheval" else 15) / km) ** 0.45
        gens_km = 2.0 / km
    return _fini(kmh=vit, mots_min=1e4, mots=max_mots, gens_km=gens_km * (1.6 if prix > 100 else 1), voie_km=20 / km * 8, sur=0.95 if qui != "pigeon" else 0.8, portee=1e9, nuit=0.7 if qui != "pigeon" else 0.0, langue=1.0, unite="km par heure", kg={"sac": 1.0}, cout=20 / km * 8, vie=10, betes=0 if prix == 0 else 1, espece=qui if qui in ("cheval", "chameau") else None, prix_bete=prix, retour=qui == "pigeon")


def _signal(c, d, v, caps, M):
    forme, H, n = v["forme"], d["hauteur"], d["signes"]
    oeil = v["oeil"] == "avec lunette"
    if oeil and caps.get("precision", 0) < 1.8:
        return None
    if forme == "feu et fumée":
        if n > 4:
            return None
        km, nuit, brume = 12 + 4 * math.sqrt(H), 1.0, 0.6
    elif forme == "miroir au soleil":
        eclat = _g(_p(M, c["corps"]), "lisse")
        if M[c["corps"]].famille not in ("metal", "verre") or eclat < 0.55:  # une pierre polie ne renvoie qu'un vingtieme de la lumiere
            return None
        km, nuit, brume = (25 + 5 * math.sqrt(H)) * (0.4 + 0.75 * eclat), 0.0, 0.3
    else:
        if caps.get("assemblage", 0) < 1.8 or H < 3:
            return None
        km, nuit, brume = 3.5 + 1.0 * math.sqrt(H), 0.0, 0.5
    if n > 4 and caps.get("mesure", 0) < 1.5:
        return None
    km *= 2.2 if oeil and forme == "bras mobile" else 1.2 if oeil else 1.0
    return _fini(kmh=km * 60 * 1.6, mots_min=math.log2(n + 1) * {"feu et fumée": 0.12, "miroir au soleil": 0.5, "bras mobile": 0.09}[forme], mots=3 if n < 3 else 1000, langue=min(1.0, 0.1 + 0.15 * math.log2(n)), gens_km=2.0 / km, voie_km=(20 + 60 * H) / km * (2 if forme == "bras mobile" else 1), sur=brume, nuit=nuit, portee=km, unite="km par heure",
                 kg={"corps": 20 + 30 * H * (forme != "miroir au soleil")}, cout=20 + 60 * H * (0.3 if forme == "miroir au soleil" else 1), vie=15, pluie=0.2, echelle=500)


VOLTS = {"zinc": -0.76, "fer_doux": -0.44, "acier": -0.44, "fonte": -0.44, "etain": -0.14, "plomb": -0.13, "bronze": 0.25, "laiton": 0.2, "cuivre": 0.34, "argent": 0.8, "or": 1.0, "mercure": 0.8}  # tables de manuel, eau salee entre les deux


def _fil(c, d, v, caps, M):
    f, km, mm = _p(M, c["fil"]), d["km"], d["mm"]
    u = abs(VOLTS.get(c["plaque"], 0) - VOLTS.get(c["contre_plaque"], 0))
    if _g(f, "conduit") < 0.05 or u < 0.25 or caps.get("precision", 0) < 1.5 or caps.get("mesure", 0) < 1.5:
        return None
    ohm = 0.017 * 1000 / _g(f, "conduit") / (0.785 * mm * mm)  # par kilometre
    iso = _p(M, c["isole"])
    fuite = 6.0 if not c["isole"] else 70.0 if _g(iso, "etanche") < 0.8 else 450.0
    fuite *= 0.25 if v["pose"] == "sous terre" and _g(iso, "souplesse") < 0.5 else 1.0
    fin = {"aiguille": 1.0, "marteau": 0.45, "trait sur papier": 0.4}[v["lit"]] * caps["precision"] / 2.5
    loin = min(fuite, 4500 / ohm) * fin * min(1.5, u)
    if km > loin or _g(f, "traction") < 100 and v["pose"] == "sur poteaux":
        return None
    kg = {"fil": 0.785 * mm * mm * _g(f, "densite") * 1e-3 * km, "isole": (3.0 if v["pose"] == "sur poteaux" else 40.0) * km if c["isole"] else 0.0, "plaque": 3.0, "contre_plaque": 3.0}
    pose = 160 if v["pose"] == "sur poteaux" else 450
    return _fini(kmh=1e6, mots_min={"aiguille": 6, "marteau": 14, "trait sur papier": 16}[v["lit"]] * min(1.0, caps["precision"] / 3), mots=1e4, langue=1.0, gens_km=2.0 / max(10.0, km), voie_km=pose, voie_kg_fil=kg["fil"] / km, sur=0.95, nuit=1.0, portee=loin, unite="km par heure", kg=kg, cout=pose * km + 150, vie=12, echelle=3000)


def _compteur(c, d, v, caps, M):
    n, forme, p = d["rangs"], v["forme"], caps.get("precision", 0)
    if forme == "roues dentées" and (p < 2.6 or M[c["pieces"]].famille not in ("metal", "bois", "corne")) or forme == "billes sur tiges" and p < 0.5:
        return None
    ops, faute = {"jetons": (90, 0.03), "billes sur tiges": (260, 0.02), "roues dentées": (170 + 40 * p, 0.012 / p)}[forme]
    return _fini(debit=ops * min(1.0, 8 / n) ** 0.3, faute=faute, rangs=n, unite="additions par heure", kg={"pieces": 0.02 * n * 7 * _g(_p(M, c["pieces"]), "densite") / 2000 * (1 if forme != "roues dentées" else 3)}, cout={"jetons": 1, "billes sur tiges": 4 + n, "roues dentées": 120 + 90 * n}[forme], vie=25, apprentissage={"jetons": 15, "billes sur tiges": 40, "roues dentées": 2}[forme], equipe=1)


# === BATIR, VOIR DE HAUT, PERCER ===============================================================================
def _lambda(p):
    return 0.05 * math.exp(_g(p, "densite") / 700)  # W/m.K : paille 0,06, bois 0,13, terre 0,65, granit 2,4


def _maison(c, d, v, caps, M):
    m, t, e, S, n = M[c["mur"]], M[c["toit"]], d["epaisseur"], d["surface"], d["etages"]
    leger = m.famille in ("fibre", "peau", "papier")
    if leger:
        e = {"paille": 0.03, "feutre": 0.012}.get(m.id, 0.004)  # une natte, un feutre, une toile
        if n > 1 or S > 45:
            return None
    if m.id in ("roseau", "osier") and n > 1:
        return None
    H = 2.5 * n
    f = _g(m.props, "compression")
    if not leger and (H > e * (30 if m.famille == "bois" else 16) or f and 0.027 * H * 4 * (0.4 if m.famille == "bois" else 1) > f) or n > 1 and caps.get("assemblage", 0) < 1.2 or t.famille in ("pierre", "metal") and caps.get("assemblage", 0) < 1:
        return None
    if t.famille == "terre" and _g(t.props, "traction") < 1 and _g(t.props, "densite") > 1000 and v["pente"] == "en pente":
        return None
    mur = 4 * math.sqrt(S) * H
    um, ut = 1 / (0.17 + e / _lambda(m.props)), 1 / (0.17 + {"fibre": {"paille": 0.03 if leger else 0.25, "feutre": 0.012}.get(t.id, 0.004), "terre": 0.05}.get(t.famille, 0.02) / _lambda(t.props))
    perd = um * mur + ut * S + 18 * n + mur * {"paille": 4.0, "osier": 3.0, "roseau": 1.5, "toile": 1.5}.get(m.id, 0.0) * (1.0 if e < 0.1 else 0.3)  # W par degre ; le vent passe entre les brins
    ep_toit = {"fibre": {"paille": 0.03 if leger else 0.25, "feutre": 0.012}.get(t.id, 0.004), "peau": 0.002, "metal": 0.001, "terre": 0.03 if v["pente"] == "en pente" else 0.15, "bois": 0.03, "pierre": 0.02}.get(t.famille, 0.01)
    kg = {"mur": _g(m.props, "densite") * mur * e * (0.85 if m.famille != "bois" else 0.7), "toit": _g(t.props, "densite") * S * 1.25 * ep_toit}
    heur = {"bois": 0.05, "pierre": 0.02, "terre": 0.008}.get(m.famille, 0.12)
    boit = {"terre": 0.35 if _g(m.props, "durete") < 2 else 0.95, "bois": 0.75, "fibre": 0.5, "peau": 0.6}.get(m.famille, 1.0)
    vie = {"bois": 45, "pierre": 150, "terre": 40 if _g(m.props, "durete") < 2 else 120, "fibre": 6, "peau": 8, "metal": 30, "papier": 4}.get(m.famille, 20) * (0.3 if m.id in ("roseau", "osier", "paille") else 1.0)
    bois_de_tente = 3.0 * S if leger else 0.0  # perches et treillis
    bouge = leger and sum(kg.values()) + bois_de_tente < 900
    return _fini(surface=S * n, perd=perd, frais=min(1.0, kg["mur"] / (mur * 700)), brule=(0.5 if m.famille in ("bois", "fibre", "papier") else 0.05) + (0.5 if t.famille in ("fibre", "bois", "papier") else 0.0), tient_pluie=boit * (0.55 if v["pente"] == "plat" else 1.0) * (0.5 if t.famille == "terre" and _g(t.props, "traction") < 1 else 1.0), bouge=bouge,
                 equipe=4, unite="m2 habités", kg=kg, poids=sum(kg.values()) + bois_de_tente, cout=20 + heur * kg["mur"] + 0.08 * kg["toit"] + 2 * S * n, vie=vie, echelle=20)


def _pont(c, d, v, caps, M):
    L, forme, m = d["portee"], v["forme"], M[c["corps"]]
    p, a, me = m.props, caps.get("assemblage", 0), caps.get("mesure", 0)
    if m.famille == "bois" and _g(p, "souplesse") > 0.5 or m.famille == "fibre" and not m.id.startswith("corde"):
        return None
    if forme == "poutre":  # la poutre se casse au milieu : sous son poids et sous 4 kN par metre
        treillis = a >= 3 and m.famille in ("bois", "metal")
        if m.famille == "bois" and L > (13 if not treillis else 25 * a - 15):
            return None
        sig = 0.75 * _g(p, "densite") * G * 15 * L * (0.25 if treillis else 1.0) / 1e6 + 0.7
        if sig > _g(p, "traction") * 0.75 / (6 if _g(p, "choc") < 5 else 4):
            return None
        kgm, h = _g(p, "densite") * 2.0 * L / 15 * (0.3 if treillis or m.famille == "bois" else 1.0), 6
    elif forme == "arc":
        if a < 1 or me < 1 or m.famille not in ("pierre", "terre", "bois", "metal") or _g(p, "compression") < 6 or L > 8 + 14 * min(me, caps.get("precision", 0) + 1) * (1.5 if m.famille == "metal" else 1.0):
            return None
        kgm, h = _g(p, "densite") * (0.5 + 0.05 * L) * 3.5 * (0.08 if m.famille == "metal" else 0.35 if m.famille == "bois" else 1.0), 12 + 0.35 * L
    elif forme == "suspendu":  # tension = 1,25 fois la charge par la portee, corde qui pend d'un dixieme
        sig = 1.25 * L * (_g(p, "densite") * G + 3.0e4) / 1e6
        if _g(p, "souplesse") < 0.15 and m.famille != "bambou" or sig > _g(p, "traction") / (7 if m.famille in ("fibre", "peau", "bois") else 4) or L > 30 + 38 * me:
            return None
        kgm, h = _g(p, "densite") * 0.03 + 15, 4
    else:  # une file de barques
        if m.famille != "bois":
            return None
        kgm, h = 350.0, 6
    masse = kgm * L
    vie = {"pierre": 300, "terre": 150, "metal": 50, "bois": 20, "fibre": 1.5, "peau": 2}.get(m.famille, 10) * (0.5 if forme == "une file de barques" else 1.0)
    porte = {"poutre": 2500, "arc": 10000, "suspendu": 350 if m.famille in ("fibre", "peau", "bois") else 2500, "une file de barques": 2000}[forme]
    return _fini(portee=L, porte=porte, crue=0.2 if forme == "une file de barques" else 0.9, unite="m franchis", kg={"corps": masse}, cout=20 + h * L * (1 + L / 60) + 0.012 * masse * (4 if m.famille == "pierre" else 1), vie=vie, echelle=500, equipe=8)


def _ballon(c, d, v, caps, M):
    t, D = M[c["toile"]], d["diametre"]
    g = {"papier": 0.02 if D < 3 else 0.07, "fibre": 0.20, "peau": 0.06}.get(t.famille, 9)  # kilos au metre carre
    g = {"soie": 0.06, "cuir": 0.6, "peau_brute": 0.5, "parchemin": 0.18}.get(t.id, g)  # la baudruche pese soixante grammes
    if t.id in ("papier", "ecorce_battue") and D > 11 or caps.get("assemblage", 0) < 1:
        return None
    serre = min(1.0, 0.55 + 0.45 * (1.0 if c["enduit"] else _g(t.props, "etanche") or 0.75 * (t.famille == "papier")))
    leve = 0.33 * serre * 0.5236 * D ** 3
    vide = g * (1.3 if c["enduit"] else 1.0) * 3.14159 * D * D * 1.15 + 0.015 * D * D
    q = leve - vide
    if q <= 0.02:
        return None
    return _fini(bruit=0.0, charge=q, hauteur=60 + 20 * D if q > 75 else 200, monte_un_homme=q > 85, minutes=15 + 25 * bool(v["feu"] == "emporté"), voit_km=3.57 * math.sqrt(60 + 20 * D), unite="kg levés", kg={"toile": vide, "enduit": 0.03 * D * D if c["enduit"] else 0.0}, cout=1.2 * 3.14 * D * D * 0.35, vie=0.5 + 0.5 * bool(c["enduit"]), danger=0.02 if q > 85 else 0.0005, equipe=2 + D / 4, eclat=1.0, pluie=0.1)


def _trepan(c, d, v, caps, M):
    z, t, tige = d["profondeur"], _p(M, c["tete"]), _p(M, c["tige"])
    if _g(t, "durete") < 3.5 or _g(t, "choc") < 1 and z > 15 or z > 25 and caps.get("assemblage", 0) < 1.5 or z > 160 + 260 * max(0.0, caps.get("mesure", 0) - 0.5):
        return None
    if z * _g(tige, "densite") * 0.0006 * G > _g(tige, "traction") * 0.0006e6 / 8:  # la tige se rompt sous son poids
        return None
    m, mo = 30 + 0.12 * z, v["moteur"]
    kw = 0.15 + 0.0012 * z
    got = _moteur(mo, kw, caps)
    if got is None:
        return None
    mjour = 0.75 * min(1.2, _g(t, "durete") / 4) * min(1.0, 60 / (60 + 0.12 * z)) * (1.0 if mo == "bras" else 1.8)  # dix a trente centimetres par jour en roche, plus en terre
    jours = z / mjour
    gens = got[0] + 2
    return _fini(monte=z, m_jour=mjour, jours=jours, equipe=gens, moteur=mo, betes=got[1], prix_bete=got[1] * 400, feu_h=got[4], unite="m percés", kg={"tete": m, "tige": 0.0006 * _g(tige, "densite") * z}, cout=60 + got[2] * 0.3 + jours * gens * 9, vie=25, echelle=800)


# === LES NOMS ==================================================================================================
def _par(v, f=False):
    s = PAR.get(v.get("moteur"), "")
    return " " + (s.replace("tourné", "tournée") if f else s) if s else ""


def _geant(x, petit, grand, f=False):
    return "petite " * f + "petit " * (not f) if x <= petit else ("grande " if f else "grand ") if x >= grand else ""


FEMININ = {"tourbe", "houille", "bouse", "broussaille", "résine", "cire", "poix", "gomme", "colle", "glace"}


TRESSE = {"osier", "paille", "roseau", "jonc", "sisal", "corde", "corde_herbe"}


def _au(nom):
    return ("à la " if nom.startswith(("houille", "haute")) else "à l'" if nom[0] in "aeiouyhéèêîô" else "à la " if nom.split()[0] in FEMININ else "au ") + nom


class _Mots:
    """n("place") : « de chêne » ; n.nu : « chêne » ; n.au : « au chêne »."""
    __slots__ = ("c", "M")

    def __init__(self, c, M):
        self.c, self.M = c, M

    def nu(self, k):
        return self.M[self.c[k]].nom if self.c.get(k) else ""

    def __call__(self, k):
        return _de(self.nu(k)) if self.c.get(k) else ""

    def au(self, k):
        return _au(self.nu(k)) if self.c.get(k) else ""


def _majnom(f):
    """Un nom court : (choix, dims, variantes, mesures, M) -> texte."""
    return lambda c, d, v, m, M: " ".join(f(_Mots(c, M), c, d, v, m).split())


UN = {"boeufs": "un boeuf", "chevaux": "un cheval", "chameaux": "un chameau"}


def _nom_outil(n, c, d, v, m):
    if d["largeur"] <= 0.05:
        return f"bâton à pointe {n('tranchant')}"
    return (f"bêche {n('tranchant')}" if d["profondeur"] >= 0.2 else f"houe {n('tranchant')}")


def _nom_coque(n, c, d, v, m):
    L = d["longueur"]
    t = {"creusée": "tronc creusé", "peau tendue": "barque de peau", "cousue": "barque cousue", "à tenons": "coque à tenons", "clouée": "coque clouée"}[v["forme"]] if L < 14 else {"creusée": "long tronc creusé", "cousue": "navire cousu", "à tenons": "navire à tenons", "clouée": "navire cloué"}.get(v["forme"], "grande barque de peau")
    return ("grand " if L >= 30 else "") + t + " " + n("coque") + {"voile droite": " à voile droite", "voile en biais": " à voile en biais", "rames": " à rames", "tirée de la rive": " que l'on tire de la rive"}[v["pousse"]]


# === LES SCHEMAS ===============================================================================================
BOIS = ("bois",)
RAIDE = lambda p: p.get("module", 0) >= 6 and p.get("compression", 0) >= 20 and p.get("souplesse", 0) < 0.6  # noqa: E731
SOLIDE = lambda p: p.get("durete", 0) >= 2.4 and p.get("compression", 0) >= 30  # noqa: E731
GROS = lambda p: not (p.get("souplesse", 0) >= 0.6 and p.get("module", 0) >= 5)  # noqa: E731 : ni roseau ni osier, qui sont des brins
TAILLE = lambda p: p.get("compression", 0) >= 100 or p.get("choc", 0) > 1  # noqa: E731 : un tranchant ; le gres et le calcaire s'effritent
SOUPLE = lambda p: p.get("souplesse", 0) >= 0.7  # noqa: E731
POT = lambda p: p.get("traction", 0) >= 7 and (p.get("etanche", 0) > 0.3 or p.get("module", 0) >= 6 and p.get("souplesse", 0) < 0.5)  # noqa: E731 : ne fond pas dans l'eau, ne fuit pas trop
ETOFFE = lambda p: p.get("souplesse", 0) >= 0.5 and p.get("lisse", 0) > 0 and p.get("traction", 0) >= 10  # noqa: E731 : une feuille, pas un paquet de brins
FILABLE = lambda p: p.get("souplesse", 0) > 0.84 and p.get("traction", 0) > 150  # noqa: E731
BRULE = lambda p: p.get("energie", 0) >= 12 and p.get("souplesse", 0) < 0.7 or p.get("energie", 0) >= 12 and p.get("mange", 0) == 0  # noqa: E731


def _s(i, pri, met, sert, pl, di, va, mes, nom, org=()):
    return Schema(id=i, principe=pri, metier=met, sert=sert, places=pl, dims=di, variantes=va, mesures=mes, nom=_majnom(nom), organes=org)


SCHEMAS = [
    _s("outil_de_terre", "la_terre_ouverte_qui_donne", ("cultiver",), ("cultiver",), (Place("tranchant", ("bois", "pierre", "metal", "corne"), lambda p: p.get("durete", 0) >= 1.7 and TAILLE(p)), Place("manche", BOIS, RAIDE)), {"largeur": (0.05, 0.10, 0.16, 0.22), "profondeur": (0.06, 0.08, 0.12, 0.2, 0.28)}, {}, _outil, _nom_outil),
    _s("laboureuse", "la_bete_qui_tire_la_branche", ("cultiver", "elever", "charpenter"), ("cultiver",), (Place("soc", ("bois", "pierre", "metal", "corne"), lambda p: p.get("durete", 0) >= 2.2 and TAILLE(p)), Place("corps", BOIS, RAIDE)), {"profondeur": (0.06, 0.09, 0.12, 0.16, 0.2, 0.25), "betes": (1, 2, 4, 6, 8)},
       {"forme": ("pointe", "à versoir"), "trait": tuple(ATTELAGES)}, _labour, lambda n, c, d, v, m: f"{'crochet de labour' if v['forme'] == 'pointe' else 'charrue à versoir'} à soc {n('soc')}, tiré{'e' if v['forme'] != 'pointe' else ''} par {'des gens' if v['trait'] == 'gens' else UN[v['trait']] if d['betes'] == 1 else str(d['betes']) + ' ' + v['trait']}"),
    _s("meule", "la_pierre_qui_ecrase", ("cuisiner", "cultiver", "macon"), ("moudre",), (Place("pierre", ("pierre", "terre", "metal"), SOLIDE), Place("axe", ("bois", "metal"), RAIDE)), {"diametre": (0.25, 0.32, 0.4, 0.5, 0.65, 0.9, 1.2, 1.5)}, {"geste": ("va-et-vient", "tournante"), "moteur": MOTEURS}, _meule,
       lambda n, c, d, v, m: (f"pierre à moudre {n('pierre')}" if v["geste"] == "va-et-vient" else f"{'grande ' if d['diametre'] >= 1.2 else ''}meule tournante {n('pierre')}") + (_par(v, True) if v["geste"] != "va-et-vient" else ""), ("engrenage", "manivelle")),
    _s("filoir", "le_brin_qui_se_tord", ("tisser", "corder"), ("filer",), (Place("fibre", ("fibre",), FILABLE), Place("corps", ("bois", "corne", "terre", "metal", "pierre"), lambda p: p.get("traction", 0) >= 4)), {"broches": (1, 2, 8, 24, 60, 100, 200, 400)}, {"moteur": ("doigts", "roue", "pédale", "bêtes", "eau", "vapeur")}, _filoir,
       lambda n, c, d, v, m: f"fuseau {n('corps')}" if v["moteur"] == "doigts" else f"roue à filer {n('fibre')}" + (f" à {d['broches']} broches" if d["broches"] > 1 else "") + (" à pédale" if v["moteur"] == "pédale" else _par(v, True)), ("roue", "manivelle")),
    _s("metier", "les_fils_qui_se_croisent", ("tisser", "charpenter"), ("tisser",), (Place("cadre", ("bois", "metal"), RAIDE), Place("fil", ("fibre",), lambda p: p.get("souplesse", 0) >= 0.8 and p.get("traction", 0) > 150)), {"largeur": (0.3, 0.6, 0.9, 1.3, 1.9)}, {"forme": tuple(COUPS), "moteur": ("bras", "eau", "vapeur", "bêtes")}, _metier,
       lambda n, c, d, v, m: f"{'large ' if d['largeur'] >= 1.3 else ''}métier {v['forme'].replace('navette lancée', 'à navette lancée')} " + (f" pour {n.nu('fil')}" if c["fil"] != "fil" else "") + (_par(v) if v["moteur"] != "bras" else ""), ("corde",)),
    _s("foyer", "le_mur_qui_garde_le_feu", ("cuisiner", "potier", "macon"), ("cuire_le_repas", "chauffer_la_maison"), (Place("paroi", ("pierre", "terre", "metal"), lambda p: p.get("tient_chaud", 0) >= 400 and p.get("densite", 0) > 1200 and p.get("compression", 0) > 0.4), Place("feu", ("combustible",), BRULE)), {"masse": (20, 80, 250, 800, 2000)}, {"forme": tuple(FOYERS)}, _foyer,
       lambda n, c, d, v, m: {"trois pierres": "feu entre trois pierres", "muret fermé": f"foyer fermé {n('paroi')}", "âtre à conduit": f"âtre {n('paroi')} à conduit", "poêle à conduit": f"poêle {n('paroi')}", "sous le plancher": f"feu sous un plancher {n('paroi')}"}[v["forme"]] + ("" if c["feu"] == "bois_sec" else ", " + n.au("feu")), ("conduit",)),
    _s("four", "le_feu_enferme_plus_chaud", ("potier", "fondre", "verrier", "charbonner"), ("avoir_un_feu_fort",), (Place("paroi", ("terre", "pierre"), lambda p: p.get("tient_chaud", 0) >= 600 and p.get("compression", 0) > 0.4), Place("feu", ("combustible",), BRULE)), {"volume": (0.1, 0.3, 1, 3, 10, 30), "hauteur": (0, 0.6, 1.2, 2.5, 5, 9, 15)}, {"air": ("tirage", "soufflet", "soufflerie d'eau")}, _four,
       lambda n, c, d, v, m: f"{'haut ' if d['hauteur'] >= 5 else 'grand ' if d['volume'] >= 10 else ''}{'fosse à feu' if d['hauteur'] == 0 else 'four'} {n('paroi')}" + {"tirage": "", "soufflet": " à soufflet", "soufflerie d'eau": " soufflé par l'eau"}[v["air"]] + ("" if c["feu"] == "bois_sec" else ", " + n.au("feu")), ("conduit",)),
    _s("souffle", "l_air_qui_se_serre", ("forger", "fondre", "tanner"), ("souffler",), (Place("corps", ("peau", "bois", "terre", "metal"), lambda p: GROS(p) and p.get("traction", 0) >= 1), Place("peau", ("peau", "autre", "fibre"), SOUPLE)), {"litres": (5, 20, 60, 200, 800, 3000)}, {"forme": tuple(SOUFFLE), "moteur": MOTEURS}, _souffle,
       lambda n, c, d, v, m: {"outre": f"outre à souffler {n('corps')}", "soufflet à planches": f"soufflet {n('corps')}", "caisse à piston": f"caisse à vent {n('corps')}", "eau qui tombe dans un tube": f"tube {n('corps')} où l'eau tombe et souffle"}[v["forme"]] + (_par(v, v["forme"][0] in "oc") if v["moteur"] not in ("bras",) and v["forme"][0] != "e" else ""), ("soupape", "piston", "tube")),
    _s("balancier", "le_poids_qui_tombe", ("cultiver", "charpenter", "macon"), ("monter_l_eau",), (Place("bras", ("bois", "metal"), RAIDE), Place("seau", ("peau", "terre", "bois", "metal"), POT), Place("corde", ("fibre", "peau"), lambda p: p.get("traction", 0) >= 50)), {"hauteur": (1.5, 2.5, 4, 8, 20, 50), "litres": (6, 12, 25, 60, 120)}, {"forme": ("perche à contrepoids", "corde et rouleau"), "moteur": ("bras", "bêtes")}, _balancier,
       lambda n, c, d, v, m: (f"perche {n('bras')} à contrepoids et seau" if v["forme"][0] == "p" else "puits à rouleau et seau") + f" {n('seau')}" + (_par(v) if v["moteur"] != "bras" else ""), ("corde",)),
    _s("chaine_a_eau", "la_roue_qui_puise", ("cultiver", "charpenter"), ("monter_l_eau",), (Place("godet", ("terre", "bois", "metal", "peau"), POT), Place("bati", ("bois", "metal"), RAIDE)), {"hauteur": (1, 2, 3.5, 6, 10, 18, 30), "force": (0.075, 0.15, 0.35, 0.7, 2, 5)}, {"forme": ("grande roue", "chaîne de godets", "palettes dans une auge"), "moteur": ("courant",) + MOTEURS}, _chaine,
       lambda n, c, d, v, m: {"grande roue": f"{'grande ' if d['hauteur'] >= 6 else ''}roue à godets {n('godet')}", "chaîne de godets": f"chaîne à godets {n('godet')}", "palettes dans une auge": f"échelle à eau à palettes {n('godet')}"}[v["forme"]] + (" que la rivière fait tourner" if v["moteur"] == "courant" else _par(v, True)), ("engrenage", "aube", "corde")),
    _s("vis_d_eau", "la_vis_qui_monte", ("charpenter", "cultiver"), ("monter_l_eau",), (Place("corps", ("bois", "metal"), RAIDE), Place("lame", ("bois", "metal", "peau"))), {"diametre": (0.2, 0.3, 0.45, 0.7, 1.1), "longueur": (2, 3, 4.5, 7)}, {"moteur": MOTEURS}, _vis, lambda n, c, d, v, m: f"{_geant(d['diametre'], 0, 0.7, True)}vis à eau {n('corps')}{_par(v, True)}", ("vis", "tube")),
    _s("tube_a_eau", "l_eau_qui_suit_le_bouchon", ("charpenter", "fondre", "forger"), ("monter_l_eau",), (Place("tube", ("bois", "metal", "terre"), lambda p: p.get("traction", 0) >= 7 and GROS(p)), Place("piston", ("bois", "metal", "peau", "autre")), Place("clapet", ("peau", "metal", "autre"), lambda p: p.get("etanche", 0) > 0.6)), {"diametre": (0.04, 0.07, 0.12, 0.25, 0.5), "hauteur": (3, 7, 15, 40, 90)}, {"forme": ("qui aspire", "qui pousse"), "moteur": MOTEURS}, _tube,
       lambda n, c, d, v, m: f"tube à eau {n('tube')} {v['forme']}{_par(v)}", ("tube", "piston", "soupape")),
    _s("cage", "la_manivelle_qui_tourne", ("charpenter", "potier"), ("faire_tourner",), (Place("roue", BOIS, RAIDE), Place("axe", ("bois", "metal"), RAIDE)), {"gens": (1, 2, 4, 8, 16)}, {"forme": ("manivelle", "roue où l'on marche")}, _cage, lambda n, c, d, v, m: f"{v['forme']} {n('roue')}" + (f" pour {d['gens']} personnes" if d["gens"] > 1 else ""), ("manivelle", "roue")),
    _s("manege", "la_bete_qui_tourne_en_rond", ("elever", "charpenter"), ("faire_tourner",), (Place("bras", BOIS, RAIDE), Place("axe", ("bois", "metal"), RAIDE)), {"betes": (1, 2, 4, 8)}, {"bete": tuple(BETES_MANEGE)}, _manege, lambda n, c, d, v, m: f"manège à {v['bete']}" + (f", {d['betes']} bêtes" if d["betes"] > 1 else ""), ("engrenage", "manivelle")),
    _s("roue_d_eau", "l_eau_qui_pese", ("charpenter", "macon", "cultiver"), ("faire_tourner",), (Place("aubes", ("bois", "metal"), lambda p: p.get("traction", 0) >= 50 and GROS(p)), Place("axe", ("bois", "metal"), RAIDE)), {"diametre": (0.8, 1.5, 2.2, 3.2, 4.5, 6.5, 10), "largeur": (0.3, 0.6, 1.0, 1.8, 3.0)}, {"eau": tuple(EAUX)}, _roue_eau,
       lambda n, c, d, v, m: f"{_geant(d['diametre'], 0.8, 4.5, True)}roue d'eau {v['eau']} {n('aubes')}", ("aube", "engrenage", "came", "roue")),
    _s("ailes", "le_vent_qui_pousse_la_toile", ("charpenter", "naviguer", "tisser"), ("faire_tourner",), (Place("voile", ("fibre", "bois", "papier", "peau"), lambda p: p.get("traction", 0) >= 15), Place("bati", BOIS, RAIDE)), {"envergure": (3, 6, 10, 15, 20, 26)}, {"axe": ("debout", "couché, face au vent", "couché, qui se tourne")}, _ailes,
       lambda n, c, d, v, m: f"{_geant(d['envergure'], 3, 20, True)}roue à vent {'droite' if v['axe'] == 'debout' else ''} à ailes {n('voile')}" + (" qui suit le vent" if m["tourne"] else ""), ("voile", "engrenage")),
    _s("boite_a_vapeur", "la_vapeur_qui_pousse", ("fondre", "forger", "cuisiner", "miner"), ("faire_tourner",), (Place("chaudiere", ("metal",), lambda p: p.get("tient_chaud", 0) >= 250), Place("cylindre", ("metal",), lambda p: p.get("tient_chaud", 0) >= 250), Place("joint", ("fibre", "peau", "autre", "metal")), Place("feu", ("combustible",), BRULE)), {"diametre": (0.05, 0.15, 0.3, 0.5, 0.9, 1.5), "pression": (0.2, 1, 2.5, 5, 9, 15)}, {"forme": ("souffle et tourne", "vide", "vide, le froid à part", "pousse le piston")}, _vapeur,
       lambda n, c, d, v, m: {"souffle et tourne": f"marmite {n('chaudiere')} qui tourne en soufflant", "vide": f"machine à vide {n('cylindre')}", "vide, le froid à part": f"machine à vide {n('cylindre')} et pot froid", "pousse le piston": f"machine à vapeur {n('cylindre')}"}[v["forme"]] + ("" if c["feu"] == "houille" else ", " + n.au("feu")), ("chaudiere", "piston", "soupape")),
    _s("marteau", "le_poids_qui_tombe", ("forger", "charpenter", "tisser", "miner"), ("battre",), (Place("tete", ("pierre", "metal", "bois"), lambda p: p.get("compression", 0) >= 40), Place("manche", BOIS, RAIDE)), {"masse": (1, 3, 8, 30, 100, 300)}, {"moteur": MOTEURS}, _marteau, lambda n, c, d, v, m: f"{_geant(d['masse'], 0, 100)}marteau {n('tete')}" + (_par(v) if v["moteur"] != "bras" else ""), ("came",)),
    _s("scie", "les_dents_qui_rongent", ("charpenter", "forger"), ("scier",), (Place("lame", ("metal", "pierre"), lambda p: TAILLE(p) and p.get("traction", 0) >= 40), Place("cadre", BOIS, RAIDE)), {"lames": (1, 2, 4, 8)}, {"moteur": MOTEURS}, _scie, lambda n, c, d, v, m: f"scie {n('lame')}" + (f" à {d['lames']} lames" if d["lames"] > 1 else " à deux bras" if v["moteur"] == "bras" else "") + (_par(v, True) if v["moteur"] != "bras" else ""), ("manivelle",)),
    _s("tour", "la_piece_qui_tourne_devant_l_outil", ("charpenter", "forger", "potier"), ("tourner_juste",), (Place("outil", ("metal", "pierre"), TAILLE), Place("bati", ("bois", "metal"), RAIDE)), {"longueur": (0.3, 0.8, 2.0)}, {"moteur": MOTEURS, "guide": ("main", "vis")}, _tour, lambda n, c, d, v, m: f"tour {n('bati')} à outil {n('outil')}" + (" mené par une vis" if v["guide"] == "vis" else "") + (_par(v) if v["moteur"] != "bras" else ""), ("vis", "engrenage", "piston")),
    _s("presse", "le_long_bras_qui_ecrase", ("cuisiner", "charpenter", "cultiver"), ("presser",), (Place("corps", ("bois", "metal", "pierre"), RAIDE),), {"bras": (1, 2.5, 5, 9)}, {"force": ("poids au bout du bras", "coins que l'on frappe", "vis", "eau poussée")}, _presse, lambda n, c, d, v, m: f"pressoir {n('corps')} " + {"p": "à long bras", "c": "à coins", "v": "à vis", "e": "à eau"}[v["force"][0]], ("vis",)),
    _s("portage", "le_dos_qui_porte", ("elever", "chasser", "cultiver"), ("porter_sur_terre",), (Place("harnais", ("fibre", "peau", "bois"), lambda p: p.get("traction", 0) >= 20),), {"charge": (0.6, 0.8, 1.0, 1.25)}, {"porteur": tuple(PORTEURS)}, _portage,
       lambda n, c, d, v, m: (f"{'hotte' if c['harnais'] in ('osier', 'roseau', 'bambou') else 'cadre'} {n('harnais')}" if v["porteur"] in ("dos", "tête") and c["harnais"] and m["equipe"] == 1.0 and n("harnais") else f"bât {n('harnais')}") + ("" if v["porteur"] in ("dos",) else " sur la tête" if v["porteur"] == "tête" else f" sur {v['porteur']}")),
    _s("traineau", "la_neige_qui_laisse_glisser", ("chasser", "elever", "charpenter"), ("porter_sur_terre",), (Place("patin", ("bois", "corne", "metal"), lambda p: p.get("durete", 0) >= 1.7 and p.get("choc", 0) >= 1), Place("caisse", BOIS + ("peau",))), {"charge": (50, 120, 300, 800)}, {"trait": tuple(k for k in TRAITS if k not in ("voile", "chameau"))}, _traineau, lambda n, c, d, v, m: f"traîneau à patins {n('patin')}, tiré par {'un homme' if v['trait'] == 'homme' else 'des chiens' if v['trait'] == 'chiens' else v['trait'] if v['trait'][:4] in ('deux', 'quat') else 'un ' + v['trait']}"),
    _s("chariot", "la_roue_qui_suit_la_bete", ("charpenter", "elever", "potier"), ("porter_sur_terre",), (Place("roue", ("bois", "metal"), RAIDE), Place("cercle", ("metal", "peau", "autre"), lambda p: p.get("traction", 0) >= 12 and p.get("choc", 0) > 10, True), Place("essieu", ("bois", "metal"), RAIDE)), {"charge": (60, 120, 220, 500, 1000, 2500), "diametre": (0.4, 0.7, 1.0, 1.4)}, {"roues": ("1", "2", "4"), "roue": ("pleine", "à rayons"), "trait": tuple(k for k in TRAITS if k not in ("chiens", "renne"))}, _chariot,
       lambda n, c, d, v, m: {"1": "brouette", "2": "charrette", "4": "chariot"}[v["roues"]] + f" à roue{'s' if v['roues'] != '1' else ''} {v['roue'] if v['roue'] == 'à rayons' or v['roues'] == '1' else 'pleines'} {n('roue')}" + (f" cerclée{'s' if v['roues'] != '1' else ''} {n('cercle')}" if c["cercle"] else "") + ("" if v["trait"] == "homme" else " à voile" if v["trait"] == "voile" else f", {'tiré' if v['roues'] == '4' else 'tirée'} par {PAR_QUI.get(v['trait'], v['trait'])}"), ("roue",)),
    _s("rail", "l_orniere_qui_guide", ("miner", "charpenter", "forger"), ("porter_sur_terre",), (Place("rail", ("bois", "pierre", "metal"), RAIDE), Place("roue", ("bois", "metal"), RAIDE)), {"charge": (400, 1000, 2500, 8000), "wagons": (1, 3, 8, 20)}, {"trait": ("homme", "cheval", "pente", "vapeur")}, _rail, lambda n, c, d, v, m: f"chemin à rails {n('rail')}" + {"homme": ", poussé à bras", "cheval": ", tiré par un cheval", "pente": ", descendu par la pente", "vapeur": ", tiré par la vapeur"}[v["trait"]], ("roue",)),
    _s("radeau", "le_bois_qui_flotte", ("pecher", "naviguer", "chasser"), ("porter_sur_l_eau",), (Place("corps", ("bois", "peau", "terre", "fibre"), lambda p: p.get("etanche", 0) > 0.35 and p.get("traction", 0) > 5 or p.get("densite", 0) < 750), Place("lien", ("fibre", "peau"))), {"surface": (3, 8, 20, 60)}, {}, _radeau, lambda n, c, d, v, m: f"{'grand ' if d['surface'] >= 20 else ''}radeau " + ({"peau_brute": "d'outres gonflées", "cuir": "d'outres de cuir", "terre_cuite": "de jarres retournées"}.get(c["corps"]) or (f"de gerbes {n('corps')}" if c["corps"] == "paille" else n("corps"))), ("bouchon",)),
    _s("coque", "la_coque_qui_flotte", ("naviguer", "charpenter", "pecher"), ("porter_sur_l_eau", "passer_la_mer"), (Place("coque", ("bois", "peau", "metal")), Place("lien", ("fibre", "metal", "peau"), None, True), Place("joint", ("combustible", "autre", "fibre"), lambda p: p.get("etanche", 0) > 0.5, True), Place("voile", ("fibre", "papier", "peau"), lambda p: p.get("traction", 0) >= 20, True)), {"longueur": (4, 6, 9, 13, 18, 25, 34, 45, 70)}, {"forme": tuple(COQUES), "pousse": ("rames", "tirée de la rive", "voile droite", "voile en biais")}, _coque, _nom_coque, ("voile", "corde")),
    _s("reserve", "le_grain_au_sec_qui_dort", ("cultiver", "potier", "macon", "cuisiner"), ("garder_le_grain",), (Place("paroi", ("terre", "bois", "pierre", "fibre", "peau", "metal"), lambda p: p.get("densite", 0) < 9000 and p.get("traction", 0) >= 0.1), Place("bouchon", ("terre", "combustible", "autre"), lambda p: p.get("etanche", 0) >= 0.55, True)), {"volume": (0.03, 0.15, 0.7, 3, 12, 50)}, {"lieu": ("sous terre", "au sol", "sur pieds")}, _reserve,
       lambda n, c, d, v, m: ({"sous terre": "fosse à grain", "au sol": "grenier", "sur pieds": "grenier sur pieds"}[v["lieu"]] if d["volume"] > 0.7 else {"sous terre": "panier enterré" if c["paroi"] in TRESSE else "jarre enterrée", "au sol": "grand panier" if c["paroi"] in TRESSE else "jarre", "sur pieds": "panier sur pieds" if c["paroi"] in TRESSE else "coffre sur pieds"}[v["lieu"]]) + f" {n('paroi')}" + (f", scellé{'e' if (v['lieu'] == 'sous terre' or v['lieu'] == 'au sol') and (d['volume'] <= 0.7 and c['paroi'] not in TRESSE or d['volume'] > 0.7 and v['lieu'] == 'sous terre') else ''} {n('bouchon')}" if c["bouchon"] else ""), ("bouchon",)),
    _s("conserve", "ce_qui_seche_se_garde", ("saler", "fumer_viande", "cuisiner", "pecher"), ("garder_la_viande",), (Place("agent", ("sel", "combustible", "liquide", "aliment"), lambda p: p.get("energie", 0) >= 12 or p.get("garde", 0) >= 50 or p.get("densite", 0) == 917, True), Place("pot", ("terre", "bois", "metal", "verre", "peau"), POT), Place("bouchon", ("combustible", "metal", "autre", "bois"), None, True)), {"lot": (20, 100, 500, 3000)}, {"forme": tuple(FACONS)}, _conserve,
       lambda n, c, d, v, m: {"sécher": "claie à sécher la viande", "fumer": f"fumoir {n.au('agent')}", "saler": f"saloir {n('pot')}", "couvrir de glace": f"caisse à glace {n('pot')}", "bouillir et fermer": f"pot {n('pot')} bouilli puis scellé {n('bouchon')}"}.get(v["forme"]) or f"pot {n('pot')} plein {n('agent')}", ("bouchon",)),
    _s("glaciere", "le_froid_qui_se_garde", ("cuisiner", "macon", "pecher"), ("garder_le_froid", "garder_la_viande"), (Place("autour", ("fibre", "bois", "terre", "pierre")), Place("glace", ("liquide",), lambda p: p.get("densite", 0) == 917)), {"volume": (2, 10, 40, 200), "epaisseur": (0.1, 0.3, 0.7)}, {"lieu": ("au nord d'un mur", "sous terre")}, _glaciere, lambda n, c, d, v, m: f"{'grande ' if d['volume'] >= 40 else ''}glacière {n('autour')} {v['lieu']}"),
    _s("lampe", "la_meche_qui_boit", ("cuisiner", "potier", "verrier"), ("eclairer",), (Place("feu", ("combustible", "liquide"), lambda p: p.get("energie", 0) >= 12), Place("corps", ("terre", "pierre", "metal", "corne", "verre"), lambda p: p.get("traction", 0) >= 4), Place("abri", ("verre", "corne", "papier", "peau", "pierre"), lambda p: p.get("clair", 0) >= 0.15, True)), {"meches": (1, 2, 6, 20)}, {"air": ("libre", "tirage"), "renvoi": ("rien", "miroir")}, _lampe,
       lambda n, c, d, v, m: f"{'lanterne' if c['abri'] else 'lampe'} {n('corps')} {n.au('feu')}" + (f" sous {n.nu('abri')}" if c["abri"] else "") + (" qui aspire son air" if v["air"] == "tirage" else "") + (" et à miroir" if v["renvoi"] == "miroir" else ""), ("tube",)),
    _s("oeil", "le_verre_qui_grossit", ("verrier", "observer_le_ciel"), ("voir_petit", "voir_loin"), (Place("verre", ("verre", "pierre", "metal"), lambda p: p.get("clair", 0) >= 0.5 or p.get("lisse", 0) >= 0.8), Place("tube", ("bois", "metal", "papier", "peau"), GROS, True)), {"diametre": (0.01, 0.025, 0.05, 0.1), "grossit": (2, 4, 9, 20, 60)}, {"montage": ("une lentille", "deux en ligne", "miroir creux")}, _oeil,
       lambda n, c, d, v, m: {"une lentille": f"oeil {n('verre')}", "deux en ligne": f"tube {n('tube')} à deux verres", "miroir creux": f"tube à miroir {n('verre')}"}[v["montage"]] + f" qui grossit {d['grossit']} fois", ("lentille", "tube")),
    _s("goutte_a_goutte", "l_eau_qui_coule_pareil", ("compter", "potier", "observer_le_ciel"), ("mesurer_le_temps",), (Place("coule", ("liquide", "terre", "metal"), lambda p: p.get("souplesse", 0) == 1 and not p.get("garde") or p.get("durete", 0) == 7), Place("vase", ("terre", "metal", "pierre", "verre", "bois"), lambda p: p.get("traction", 0) >= 5)), {"litres": (0.5, 3, 20, 120)}, {"niveau": ("vase seul", "trop-plein")}, _coule, lambda n, c, d, v, m: (f"sablier {n('vase')}" if c["coule"] == "sable" else f"horloge à eau {n('vase')}" if c["coule"].startswith("eau") else f"horloge à eau {n('vase')}") + (" à trop-plein" if v["niveau"] == "trop-plein" else "")),
    _s("ombre", "l_ombre_qui_tourne", ("observer_le_ciel", "compter", "macon"), ("mesurer_le_temps",), (Place("corps", ("pierre", "bois", "metal", "terre"), lambda p: p.get("traction", 0) >= 0.7 and p.get("souplesse", 0) < 0.5),), {"hauteur": (0.2, 1, 5, 20)}, {"trait": ("droit", "penché vers le nord")}, _ombre, lambda n, c, d, v, m: f"{_geant(d['hauteur'], 0, 5)}cadran {n('corps')}"),
    _s("horloge", "les_roues_qui_se_retiennent", ("forger", "compter", "charpenter"), ("mesurer_le_temps",), (Place("roues", ("metal", "bois"), RAIDE), Place("ressort", ("metal", "corne"), lambda p: p.get("ressort", 0) >= 100, True)), {"roues": (3, 4, 6, 9), "taille": (0.05, 0.2, 0.6, 2.0)}, {"bat": ("barre à poids", "pendule", "ressort"), "tire": ("poids", "ressort", "eau")}, _horloge, lambda n, c, d, v, m: f"{'montre' if d['taille'] < 0.15 else 'grande horloge' if d['taille'] >= 2 else 'horloge'} {n('roues')} " + {"b": "à barre", "p": "à pendule", "r": "à ressort battant"}[v["bat"][0]] + (", mue par l'eau" if v["tire"] == "eau" else ""), ("engrenage", "ressort", "pendule")),
    _s("aiguille", "la_pierre_qui_montre_le_nord", ("naviguer", "forger", "chercher_l_immortalite"), ("garder_le_cap",), (Place("aimant", ("minerai", "metal"), lambda p: p.get("aimant", 0) >= 0.25),), {"longueur": (0.03, 0.06, 0.12)}, {"porte": ("flotte sur l'eau", "pend à un fil", "sur une pointe")}, _aiguille, lambda n, c, d, v, m: f"aiguille {n('aimant')} qui " + {"f": "flotte", "p": "pend à un fil", "s": "tourne sur sa pointe"}[v["porte"][0]]),
    _s("signes", "la_marque_qui_reste", ("compter", "offrir_au_feu", "macon"), ("garder_les_signes",), (Place("support", ("bois", "terre", "pierre", "papier", "peau", "fibre", "metal", "corne", "combustible"), lambda p: p.get("lisse", 0) >= 0.35 or p.get("souplesse", 0) >= 0.7), Place("encre", ("autre", "combustible", "minerai", "terre"), lambda p: p.get("souplesse", 0) == 1 or p.get("lisse", 0) == 0.3 or p.get("durete", 0) == 1, True)), {"mille_mots": (0.1, 1, 10, 100)}, {"signe": tuple(SIGNES)}, _signes,
       lambda n, c, d, v, m: {"entaille": f"entailles sur {n.nu('support')}", "noeud": f"noeuds {n('support')}", "creusé": f"tablette {n('support')}", "tracé": f"{'rouleau' if m['kg_mille'] < 0.05 else 'feuille' if m['kg_mille'] < 0.5 else 'planche'} {n('support')}"}[v["signe"]]),
    _s("marque", "la_forme_qui_laisse_sa_trace", ("compter", "teindre", "potier", "offrir_au_feu"), ("copier_les_signes",), (Place("forme", ("bois", "terre", "metal", "pierre", "corne"), lambda p: p.get("durete", 0) >= 1.5 and p.get("traction", 0) >= 4), Place("support", ("papier", "fibre", "peau", "terre"), lambda p: p.get("lisse", 0) >= 0.3 and (p.get("traction", 0) >= 10 or p.get("durete", 0) == 1)), Place("encre", ("autre",), lambda p: p.get("densite", 0) == 1000 and p.get("souplesse", 0) == 1, True)), {"mots": (2, 20, 300, 1200)}, {"forme": ("planche d'un bloc", "signes que l'on range"), "presse": ("main", "vis", "rouleau")}, _marque,
       lambda n, c, d, v, m: ("sceau" if d["mots"] < 10 else "tampon" if d["mots"] < 50 else "planche à copier" if v["forme"][0] == "p" else "signes mobiles") + f" {n('forme')}" + {"main": "", "vis": " sous une vis", "rouleau": " sous un rouleau"}[v["presse"]] + f", sur {n.nu('support')}", ("tampon",)),
    _s("relais", "le_message_qui_change_de_main", ("elever", "naviguer", "compter"), ("envoyer_un_message",), (Place("sac", ("peau", "fibre", "bois"), lambda p: p.get("traction", 0) > 15),), {"etape": (4, 8, 15, 25, 40)}, {"qui": ("coureur", "cheval", "chameau", "pigeon")}, _relais, lambda n, c, d, v, m: "pigeons qui rentrent" if v["qui"] == "pigeon" else f"relais de {v['qui']}{'x' if v['qui'] == 'chameau' else 's'}".replace("chevals", "chevaux") + f" tous les {d['etape']} km"),
    _s("signal", "le_feu_que_l_on_voit_de_loin", ("observer_le_ciel", "naviguer", "charpenter", "se_battre"), ("envoyer_un_message",), (Place("corps", ("bois", "metal", "pierre", "verre")),), {"hauteur": (1, 4, 10, 25), "signes": (1, 4, 16, 90)}, {"forme": ("feu et fumée", "bras mobile", "miroir au soleil"), "oeil": ("à l'oeil", "avec lunette")}, _signal, lambda n, c, d, v, m: {"f": "tours à feu", "b": f"tours à bras mobile {n('corps')}", "m": f"miroirs {n('corps')} au soleil"}[v["forme"][0]] + (f" à {d['signes']} signes" if d["signes"] > 1 else "") + (", avec une lunette" if v["oeil"][0] == "a" else "")),
    _s("fil_qui_porte", "le_metal_qui_picote", ("forger", "fondre", "chercher_l_immortalite"), ("envoyer_un_message",), (Place("fil", ("metal",), lambda p: p.get("conduit", 0) >= 0.05), Place("plaque", ("metal",)), Place("contre_plaque", ("metal",)), Place("isole", ("verre", "terre", "autre", "combustible", "bois"), lambda p: p.get("etanche", 0) >= 0.5 or p.get("traction", 0) > 50, True)), {"km": (1, 10, 40, 150, 500), "mm": (1.5, 3, 5)}, {"lit": ("aiguille", "marteau", "trait sur papier"), "pose": ("sur poteaux", "sous terre")}, _fil,
       lambda n, c, d, v, m: f"fil {n('fil')} qui parle {'sous terre' if v['pose'][1:4] == 'ous' else 'sur poteaux'}, lu " + {"a": "à l'aiguille", "m": "à l'oreille", "t": "sur le papier"}[v["lit"][0]], ("ressort",)),
    _s("compteur", "le_caillou_qui_vaut_dix", ("compter",), ("compter",), (Place("pieces", ("pierre", "bois", "corne", "metal", "terre"), lambda p: p.get("durete", 0) >= 1.5 and p.get("traction", 0) >= 4 and p.get("souplesse", 0) < .5),), {"rangs": (3, 6, 10, 15)}, {"forme": ("jetons", "billes sur tiges", "roues dentées")}, _compteur, lambda n, c, d, v, m: {"j": f"jetons {n('pieces')}", "b": f"billes {n('pieces')} sur tiges", "r": f"machine à compter {n('pieces')}"}[v["forme"][0]], ("engrenage",)),
    _s("maison", "le_mur_qui_garde_le_chaud", ("macon", "charpenter", "cultiver", "elever"), ("s_abriter",), (Place("mur", ("bois", "terre", "pierre", "fibre", "peau"), lambda p: p.get("compression", 0) >= 1.5 or p.get("souplesse", 0) >= 0.4 and (p.get("lisse", 0) > 0 or p.get("densite", 0) < 350 or p.get("durete", 0) == 2)), Place("toit", ("fibre", "terre", "pierre", "bois", "peau", "metal"), lambda p: p.get("traction", 0) >= 0.15 and (p.get("souplesse", 0) < 0.4 or p.get("lisse", 0) > 0 or p.get("densite", 0) < 350 or p.get("durete", 0) == 2))), {"epaisseur": (0.05, 0.12, 0.25, 0.45, 0.8), "surface": (8, 20, 45, 100), "etages": (1, 2, 4)}, {"pente": ("plat", "en pente")}, _maison,
       lambda n, c, d, v, m: f"{'tente' if m['bouge'] else 'hutte' if d['surface'] < 15 else 'grande maison' if d['surface'] >= 100 or d['etages'] > 1 else 'maison'} {n('mur')}" + (f" à toit {n('toit')}" if not m["bouge"] else "")),
    _s("pont", "la_voute_qui_se_serre", ("macon", "charpenter", "corder"), ("passer_la_riviere",), (Place("corps", ("bois", "pierre", "fibre", "metal", "peau", "terre"), lambda p: p.get("traction", 0) >= 1 and (p.get("traction", 0) >= 10 or p.get("compression", 0) >= 25)),), {"portee": (4, 9, 18, 35, 60, 110, 200)}, {"forme": ("poutre", "arc", "suspendu", "une file de barques")}, _pont, lambda n, c, d, v, m: {"p": "pont droit", "a": "pont en arc", "s": "pont pendu", "u": "pont de barques"}[v["forme"][0]] + f" {n('corps')} de {d['portee']} m"),
    _s("sac_de_chaleur", "le_chaud_qui_monte", ("tisser", "offrir_au_feu", "charbonner"), ("feter", "voir_de_haut"), (Place("toile", ("fibre", "papier", "peau"), ETOFFE), Place("enduit", ("autre", "combustible"), lambda p: p.get("etanche", 0) >= 0.4, True)), {"diametre": (1, 2.5, 6, 10, 15, 20)}, {"feu": ("laissé à terre", "emporté")}, _ballon, lambda n, c, d, v, m: ("grand ballon" if m["monte_un_homme"] else "lanterne volante" if d["diametre"] <= 2.5 else "ballon") + f" {n('toile')}"),
    _s("trepan", "le_poids_qui_tombe", ("miner", "macon", "charpenter"), ("percer_la_terre",), (Place("tete", ("metal", "pierre"), lambda p: p.get("durete", 0) >= 3.5 and TAILLE(p)), Place("tige", ("bois", "fibre", "metal"), lambda p: p.get("traction", 0) >= 60 and GROS(p))), {"profondeur": (10, 40, 120, 350, 1000)}, {"moteur": ("bras", "bêtes", "eau", "vapeur")}, _trepan, lambda n, c, d, v, m: f"puits percé à {d['profondeur']} m, tête {n('tete')} sur tige {n('tige')}", ("tube", "corde")),
]

_V = {x.id: x.variantes for x in SCHEMAS}
PREND = {k: o for k, o in PREND.items() if k[2] in _V[k[0]].get(k[1], ())}

SOIF = {"matieres": ("eau",)}
# id -> (ce que les gens voient, {geste: chance par an pour mille personnes qui le font}, conditions). Frequences : mon estimation, a regler en jouant.
PRINCIPES = {
    "la_terre_ouverte_qui_donne": ("Le grain tombé dans la terre remuée pousse mieux que l'autre", {"cultiver": 0.2, "cuisiner": 0.02}, {}),
    "la_bete_qui_tire_la_branche": ("La bête attachée traîne sa branche, et la branche ouvre le sol", {"elever": 0.004, "cultiver": 0.003}, {"matieres": ("lait",)}),
    "la_pierre_qui_ecrase": ("Le grain roulé entre deux pierres se défait en poudre", {"cuisiner": 0.1, "teindre": 0.02}, {}),
    "le_brin_qui_se_tord": ("La touffe roulée entre les doigts devient un fil", {"corder": 0.1, "elever": 0.03, "tisser": 0.1}, {"matieres": ("famille:fibre",)}),
    "les_fils_qui_se_croisent": ("Le jonc passé dessus, dessous, ne se défait plus", {"corder": 0.03, "pecher": 0.02}, {"matieres": ("famille:fibre",)}),
    "le_mur_qui_garde_le_feu": ("Les pierres autour du feu sont encore chaudes au matin", {"cuisiner": 0.1, "potier": 0.1}, {}),
    "le_feu_enferme_plus_chaud": ("Le feu dans le trou chauffe plus que le feu au vent", {"potier": 0.04, "cuisiner": 0.004, "charbonner": 0.03}, {}),
    "l_air_qui_se_serre": ("L'outre écrasée du pied crache son air sur la braise", {"forger": 0.03, "elever": 0.002, "tanner": 0.01, "cuisiner": 0.001}, {"matieres": ("famille:peau",)}),
    "le_poids_qui_tombe": ("La perche du puits remonte seule quand son poids tombe", {"macon": 0.002, "charpenter": 0.002, "cultiver": 0.0008}, {"caps": {"assemblage": 0.5}}),
    "la_roue_qui_puise": ("Un pot pris dans la roue remonte plein", {"cultiver": 0.0008, "potier": 0.0005, "charpenter": 0.001}, {"matieres": ("eau",), "caps": {"assemblage": 1}}),
    "la_vis_qui_monte": ("La liane enroulée au poteau fait monter ce que l'on tourne", {"charpenter": 0.0005, "corder": 0.0003, "observer_le_ciel": 0.0003}, {"caps": {"precision": 0.8, "assemblage": 1.2}}),
    "l_eau_qui_suit_le_bouchon": ("L'eau monte derrière la moelle que l'on tire du roseau", {"jouer_de_la_musique": 0.002, "cuisiner": 0.0004, "forger": 0.0005}, {"caps": {"precision": 0.7}}),
    "la_manivelle_qui_tourne": ("Un bâton planté de côté dans la meule fait tourner sans fin", {"cuisiner": 0.001, "potier": 0.004, "charpenter": 0.001}, {"caps": {"assemblage": 0.8}}),
    "la_bete_qui_tourne_en_rond": ("La bête attachée au piquet use un rond dans l'herbe", {"elever": 0.004}, {"matieres": ("lait",), "caps": {"assemblage": 0.8}}),
    "l_eau_qui_pese": ("L'eau qui tombe dans l'écuelle la fait basculer", {"cultiver": 0.0015, "cuisiner": 0.0005, "macon": 0.001, "pecher": 0.001}, SOIF),
    "le_vent_qui_pousse_la_toile": ("La toile tendue tire la barque", {"naviguer": 0.01, "pecher": 0.002, "tisser": 0.0005}, {"matieres": ("famille:fibre",)}),
    "la_vapeur_qui_pousse": ("Le couvercle de la marmite danse, et le pot bouché éclate", {"cuisiner": 0.0004, "brasser": 0.002, "chercher_l_immortalite": 0.006, "saler": 0.0005}, {"matieres": ("eau", "famille:metal")}),
    "les_dents_qui_rongent": ("L'éclat ébréché coupe mieux le bois que l'éclat neuf", {"charpenter": 0.02, "chasser": 0.002}, {}),
    "la_piece_qui_tourne_devant_l_outil": ("Le bol qui tourne se creuse tout rond", {"potier": 0.01, "charpenter": 0.004}, {"caps": {"assemblage": 0.8}}),
    "le_long_bras_qui_ecrase": ("Au bout d'un long bâton, un enfant soulève une pierre", {"macon": 0.02, "cuisiner": 0.001, "charpenter": 0.01}, {}),
    "le_dos_qui_porte": ("Ce qui pend au front pèse moins qu'à bout de bras", {"chasser": 0.1, "cultiver": 0.05, "elever": 0.05}, {}),
    "la_neige_qui_laisse_glisser": ("La peau chargée glisse derrière le chasseur", {"chasser": 0.02, "elever": 0.005, "macon": 0.004}, {}),
    "la_roue_qui_suit_la_bete": ("Ce qui roule pèse moins à tirer", {"charpenter": 0.001, "potier": 0.0008, "macon": 0.001}, {"caps": {"assemblage": 0.8}}),
    "l_orniere_qui_guide": ("Dans l'ornière dure, la charrette va droit et légère", {"miner": 0.004, "elever": 0.0005, "macon": 0.001}, {"caps": {"assemblage": 1.2}}),
    "le_bois_qui_flotte": ("Le tronc de la crue porte un homme", {"pecher": 0.1, "chasser": 0.01}, SOIF),
    "la_coque_qui_flotte": ("Le creux porte plus que le plein", {"pecher": 0.02, "naviguer": 0.05}, {}),
    "le_grain_au_sec_qui_dort": ("Le grain oublié dans le trou sec est encore bon au printemps", {"cultiver": 0.05, "cuisiner": 0.02}, {"matieres": ("grain",)}),
    "ce_qui_seche_se_garde": ("La viande oubliée au vent est dure, et bonne encore", {"chasser": 0.06, "cuisiner": 0.03, "saler": 0.1, "pecher": 0.05}, {}),
    "le_froid_qui_se_garde": ("La neige tassée sous la paille dure jusqu'à l'été", {"cultiver": 0.002, "chasser": 0.003, "pecher": 0.003}, {"matieres": ("glace",)}),
    "la_meche_qui_boit": ("Le brin tombé dans la graisse brûle longtemps", {"cuisiner": 0.03, "fumer_viande": 0.05, "tanner": 0.02}, {}),
    "le_verre_qui_grossit": ("La goutte claire posée sur le tissu montre les fils énormes", {"verrier": 0.01, "observer_le_ciel": 0.001, "compter": 0.0003}, {"matieres": ("famille:verre",)}),
    "l_eau_qui_coule_pareil": ("Le pot percé se vide toujours dans le même temps", {"compter": 0.004, "potier": 0.002, "cultiver": 0.0003}, SOIF),
    "l_ombre_qui_tourne": ("L'ombre du poteau revient au même caillou chaque jour", {"observer_le_ciel": 0.05, "elever": 0.003, "macon": 0.004}, {}),
    "les_roues_qui_se_retiennent": ("La roue lâche une dent à chaque coup de la barre", {"forger": 0.0006, "charpenter": 0.0004, "observer_le_ciel": 0.002, "jouer_de_la_musique": 0.001}, {"caps": {"precision": 1.3, "assemblage": 1.8}}),
    "la_pierre_qui_montre_le_nord": ("La pierre qui tire le fer se tourne toujours du même côté", {"forger": 0.001, "miner": 0.002, "chercher_l_immortalite": 0.008, "naviguer": 0.001}, {"matieres": ("aimant",)}),
    "la_marque_qui_reste": ("L'encoche d'hier dit encore combien il y avait de bêtes", {"compter": 0.05, "elever": 0.01, "chasser": 0.01}, {}),
    "la_forme_qui_laisse_sa_trace": ("Le pied, la feuille, la bague laissent leur image dans la boue", {"potier": 0.02, "teindre": 0.02, "compter": 0.01}, {}),
    "le_message_qui_change_de_main": ("La nouvelle portée par deux coureurs arrive avant celui qui court seul", {"elever": 0.003, "se_battre": 0.01, "compter": 0.005}, {}),
    "le_feu_que_l_on_voit_de_loin": ("De la colline, on voit le feu de l'autre village", {"elever": 0.02, "charbonner": 0.02, "naviguer": 0.02, "se_battre": 0.03}, {}),
    "le_metal_qui_picote": ("Deux métaux dans la saumure picotent la langue", {"fondre": 0.0002, "saler": 0.0001, "chercher_l_immortalite": 0.003, "forger": 0.0002}, {"matieres": ("sel", "cuivre", "famille:metal,densite<8000")}),
    "le_caillou_qui_vaut_dix": ("Un gros caillou remplace dix petits", {"compter": 0.03, "elever": 0.004}, {}),
    "le_mur_qui_garde_le_chaud": ("Derrière le mur, le vent ne mord plus", {"macon": 0.2, "cuisiner": 0.05, "chasser": 0.05, "elever": 0.05}, {}),
    "la_voute_qui_se_serre": ("Les pierres du trou effondré se tiennent toutes seules en rond", {"macon": 0.006, "miner": 0.006, "potier": 0.003, "corder": 0.002, "charpenter": 0.01}, {}),
    "le_chaud_qui_monte": ("La cendre et le papier brûlé s'envolent au-dessus du feu", {"offrir_au_feu": 0.004, "charbonner": 0.002, "tisser": 0.0003, "jouer_de_la_musique": 0.0005}, {"matieres": ("famille:papier",)}),
    # Phenomenes sans schema ici : d'autres schemas peuvent les reprendre.
    "le_verre_qui_defait_la_lumiere": ("Le verre taillé jette des couleurs sur le mur", {"verrier": 0.004, "observer_le_ciel": 0.002}, {"matieres": ("verre_clair",)}),
    "l_ambre_qui_attire": ("La résine frottée à la laine attire la plume", {"tisser": 0.001, "elever": 0.0005}, {"matieres": ("resine", "laine")}),
    "le_metal_qui_s_allonge": ("La barre chaude ne rentre plus dans son trou", {"forger": 0.02, "fondre": 0.01}, {"matieres": ("famille:metal",)}),
    "la_couleur_qui_mord": ("La tache passée à l'alun ne part plus au lavage", {"teindre": 0.02, "tanner": 0.005}, {"matieres": ("alun",)}),
}


# === CE QUE CA VAUT ICI ========================================================================================
# Chaque valeur = combien de fois mieux que de le faire A MAINS NUES, ici. 1 : pareil. 0 : ne sert a rien ici.
CTX = {
    "travail": 1.0,  # prix d'une heure de travail (gens rares et chers : 2 ; gens nombreux et pauvres : 0,5)
    "interet": 0.08,  # ce que coute d'attendre, par an
    "prix_feu": 0.10,  # heures pour un kilo de bois (rare : 0,4 et plus) ; prix_charbon pour les autres, sinon ctx["prix"]
    "eau": 0.7, "pente": 0.4, "vent": 0.5,  # 0..1 : cours d'eau ; chute ; vent (0,5 : 5,5 m/s)
    "foin": 1.0,  # heures par jour pour nourrir une bete (0,3 dans l'herbe, 3 la ou l'on manque de terre)
    "gens": 500,  # personnes que l'atelier peut servir
    "distance": 40, "route": 0.35, "neige": 0.0, "tonnes": 300, "voie_d_eau": 0.6, "vent_portant": 0.4, "houle": 0.5, "mer": 1.0,  # km, 0..1, part de l'annee, tonnes par an sur la ligne
    "terre_rare": 0.3, "sol_lourd": 0.4, "champs": 5.0,  # 0..1, 0..1, hectares par maison
    "pluie": 0.4, "froid": 0.4, "chaud": 0.4, "profondeur": 3.0,  # 0..1 ; metres de l'eau
    "chaleur_voulue": 1000, "bouge": 0.0, "semaines": 26, "brule": 0.3, "largeur": 20, "charge_pont": 400,
    "exemplaires": 20, "signes_differents": 60, "lecteurs": 0.05, "messages": 300, "message_km": 200, "urgence": 1.0, "mots": 20, "nuit": 0.5, "en_mer": 0.0, "precision_voulue": 30, "prix_grain": 0.6,
}
_PRIX = {"huile": 3.0, "graisse": 1.3, "cire": 12.0, "petrole": 0.5, "resine": 2.0, "poix": 1.2, "charbon_de_bois": 0.46, "coke": 0.35, "houille": 0.2, "tourbe": 0.12, "bouse": 0.12, "broussaille": 0.25, "bitume": 0.2}


def _c(ctx, k):
    return ctx.get(k, CTX[k])


def _prix(ctx, m):
    """Heures pour un kilo de ce combustible, ici : ctx['prix'] (= peuple.prix) s'il est donne."""
    p = ctx.get("prix")
    if p and m in p:
        return p[m]
    return _c(ctx, "prix_feu") if m in ("bois_sec", "", None) else _PRIX.get(m, 0.5)


def _chaleur(ctx):
    """Heures pour un megajoule de feu lent : le bois, ou ce qui brule ici et coute moins."""
    p = ctx.get("prix") or {}
    return min([_c(ctx, "prix_feu") / 15] + [p[k] / e for k, e in (("bouse", 12), ("broussaille", 13), ("tourbe", 15), ("houille", 26)) if k in p])


def _par_an(m, ctx):
    """Ce que coute l'objet, par an, meme s'il ne sert pas."""
    b = m.get("betes", 0)
    return m["cout"] * (_c(ctx, "interet") + 1 / max(0.1, m["vie"])) + m.get("prix_bete", 0) * 0.18 + b * 330 * m.get("foin", 1.0) * _c(ctx, "foin")


def _marche(m, ctx):
    """Part de la force que ce lieu donne vraiment."""
    mo = m.get("moteur")
    if mo in ("eau", "courant"):
        e, pente = _c(ctx, "eau"), _c(ctx, "pente")
        if e < 0.08:
            return 0.0
        ch = m.get("chute", 2.0)
        if mo == "courant" or ch and ch < 0.6:  # le courant seul : la force va comme le cube de sa vitesse
            return min(1.3, ((0.6 + 2.0 * math.sqrt(pente)) / 2.0) ** 3) * (0.5 + 0.5 * e)
        return min(1.0, 12 * pente / max(0.5, ch or 2.0)) ** 1.5 * (0.3 + 0.7 * e)  # douze metres de chute dans la montagne, soixante centimetres dans la plaine
    if mo == "vent":
        v = 3.0 + 5.0 * _c(ctx, "vent")
        return min(2.5, (v / 6.0) ** 3) * 0.75
    return 1.0


def _heures(m, ctx, besoin, plein=2800.0):
    """Heures de travail par unite, tout compris, si l'on a besoin de « besoin » unites par an."""
    q = m["debit"] * _marche(m, ctx)
    if q <= 0:
        return None
    h = min(plein, besoin / q)
    feu = m.get("feu_h", 0.0) * _prix(ctx, m.get("feu", "houille"))
    return (_c(ctx, "travail") * (m["equipe"] * h + 0.0) + _par_an(m, ctx) + feu * h) / max(1e-9, h * q)


def _fois(nu, m, ctx, besoin):
    """nu : heures par unite a mains nues."""
    h = _heures(m, ctx, besoin)
    return 0.0 if h is None else nu * _c(ctx, "travail") / h


def cultiver(m, ctx):
    if "passes" not in m:
        return 0.0
    lourd, rare, champs = _c(ctx, "sol_lourd"), _c(ctx, "terre_rare"), _c(ctx, "champs")
    dur = 0.6 + 1.4 * lourd
    marge = m["marge"] / dur
    if marge < 0.55:
        return 0.0
    vite = min(1.0, marge) if m["marge"] < 9 else 1 / dur
    t = 1e4 / (m["debit"] * vite) * m["passes"] * m["equipe"]  # heures de travail a l'hectare
    fait = min(champs, 700 / (t / m["equipe"]))
    recolte = 900 * (0.7 + 0.3 * min(1.0, m["profondeur"] / 0.15)) * (1 - 0.45 * lourd * (1 - m["retourne"]))
    loyer = 1500 * rare * rare + 40
    cout = (t + 280) * _c(ctx, "travail") + _par_an(m, ctx) * (0.45 if m["betes"] else 1) / max(0.05, fait) + loyer  # la bete sert aussi ailleurs
    nu = (900 * _c(ctx, "travail") * dur + 280 * _c(ctx, "travail") + loyer) / (900 * 0.8 * (1 - 0.35 * lourd))
    return nu * recolte / cout


def moudre(m, ctx):
    return _fois(1.1, m, ctx, _c(ctx, "gens") * 190) if m.get("unite") == "kg de farine" else 0.0


def filer(m, ctx):
    return _fois(1 / 60, m, ctx, _c(ctx, "gens") * 10000) if m.get("unite") == "m de fil" else 0.0


def tisser(m, ctx):
    return _fois(8.0, m, ctx, _c(ctx, "gens") * 5) if m.get("unite") == "m2 de toile" else 0.0


def cuire_le_repas(m, ctx):
    if "cuit" not in m:
        return 0.0
    p, w = _prix(ctx, m["feu"]), _c(ctx, "travail")
    c = 9.0 * 365 / (m["cuit"] * m["energie"]) * p + 400 * w * (1 + 0.12 * m["fumee"]) + _par_an(m, ctx)
    return (9.0 * 365 / (0.10 * 15) * _c(ctx, "prix_feu") + 448 * w) / c


def chauffer_la_maison(m, ctx):
    f = _c(ctx, "froid")
    if "chauffe" not in m or f < 0.05:
        return 0.0
    besoin = 60000 * f  # MJ utiles par an dans une maison mal fermee
    c = besoin / (m["chauffe"] * m["energie"]) * _prix(ctx, m["feu"]) * (1.0 - 0.15 * min(1.0, m["garde_chaud"] / 8)) + 250 * m["fumee"] * _c(ctx, "travail") + _par_an(m, ctx)
    return (besoin / (0.40 * 15) * _c(ctx, "prix_feu") + 250 * _c(ctx, "travail")) / c


def avoir_un_feu_fort(m, ctx):
    if "chaleur" not in m:
        return 0.0
    x = (m["chaleur"] - _c(ctx, "chaleur_voulue")) / 35
    if x < -6:
        return 0.0
    n = min(40.0, max(0.3, _c(ctx, "gens") * 25 / m["contenance"]))  # fournees par an : on ne chauffe pas seize tonnes pour un village
    c = m["mange_bois"] * _prix(ctx, m["feu"]) + (m["heures_fournee"] * m["equipe"] * _c(ctx, "travail") + _par_an(m, ctx) / n) / m["contenance"]
    return (3.5 * _c(ctx, "prix_feu") + 0.5) / c / (1 + math.exp(-x))


def souffler(m, ctx):
    return _fois(0.06 / 1.2, m, ctx, _c(ctx, "gens") * 400) * m["kpa"] / 1.2 if "kpa" in m and "m3_min" in m else 0.0


def monter_l_eau(m, ctx):
    z = _c(ctx, "profondeur")
    if "leves" not in m.get("unite", "").replace("é", "e") or m["monte"] < z:
        return 0.0
    if m.get("moteur") in ("eau", "courant") and z > 25:
        return 0.0
    return _fois(0.12 + 0.18 * z, m, ctx, _c(ctx, "champs") * 4 * 2500)  # quatre voisins arrosent ensemble


def faire_tourner(m, ctx):
    return _fois(1 / KW_HOMME, m, ctx, 12.0 * _c(ctx, "gens")) * (0.5 + 0.5 * m["regulier"]) if "à l'arbre" in m.get("unite", "") else 0.0


def battre(m, ctx):
    return _fois(1 / 0.08, m, ctx, _c(ctx, "gens") * 1.0) * min(1.0, 0.4 + m["dur"] / 8) if m.get("unite") == "MJ de coups" else 0.0


def scier(m, ctx):
    return _fois(4.0, m, ctx, _c(ctx, "gens") * 4) if m.get("unite") == "m2 de planche" else 0.0


def tourner_juste(m, ctx):
    return _fois(2.5, m, ctx, _c(ctx, "gens") * 0.5) * (0.5 + 0.25 * m["juste"]) if "juste" in m and "pièces" in m["unite"] else 0.0


def presser(m, ctx):
    if "tire" not in m:
        return 0.0
    # Ce que l'on perd dans le marc compte autant que le temps.
    h = _heures(m, ctx, _c(ctx, "gens") * 25)
    return (0.25 * _c(ctx, "travail") + 0.6) / 0.35 / ((h + 0.6) / m["tire"])


def _tkm_terre(m, ctx):
    """Heures pour une tonne sur un kilometre, sur CE chemin."""
    r, w = _c(ctx, "route"), _c(ctx, "travail")
    mode = m.get("mode")
    if mode == "pas":
        return m["cout_tkm"] * (0.6 + 0.4 * w)
    if mode == "glisse":
        n = _c(ctx, "neige")
        if m.get("espece") == "chien" and n < 0.15:
            return None
        q = n * m["charge_neige"] + (1 - n) * m["charge_terre"]
        return _roule(m["jour"], q, m["km_jour"]) if q > 5 else None
    if mode == "roue":
        if r < m["passe"]:
            return None
        F = m["traction"] + (0 if not m["voile"] else 260 * max(0.0, _c(ctx, "vent") - 0.2))
        k = _crr(r, m["rayon"]) * m["mou"] + m["axe"]
        q = min(m["voulue"], F / (G * k) - m["tare"])
        return _roule(m["jour"] + m["cout"] * (0.08 + 1 / m["vie"]) / 250, q, m["km_jour"]) if q > 10 else None
    if mode == "rail":
        t = max(1.0, _c(ctx, "tonnes"))
        if m.get("descend"):  # tout le chemin doit descendre, et rien ne remonte que les wagons vides
            if _c(ctx, "pente") < 0.25:
                return None
            t *= 0.6
        pr = ctx.get("prix") or {}
        fer = m["voie_kg"] * ctx.get("prix_rail", pr.get(m.get("voie_mat"), 0.05 if m["voie_kg"] > 5.5e4 else 3.0))
        return m["cout_tkm"] + m.get("feu_km", 0) * _prix(ctx, "houille") / (m["charge"] / 1000) + (m["voie_km"] + fer) * (_c(ctx, "interet") + 1 / m["vie_voie"]) / t
    return None


def porter_sur_terre(m, ctx):
    c, L = _tkm_terre(m, ctx), _c(ctx, "distance")
    # Charger et decharger : c'est cela qui coute sur un petit chemin.
    return 0.0 if not c else (19.0 + 0.5 / L) / (c + {"pas": 0.5 + 1.2 * bool(m["betes"]), "roue": 2.0, "glisse": 2.0, "rail": 3.0}[m["mode"]] / L)


def _allure(m, ctx):
    """La voile droite va tres bien le vent dans le dos, et mal contre lui ; la voile en biais remonte au vent."""
    return 1.1 if m.get("biais") else 0.55 + 0.95 * _c(ctx, "vent_portant")


def porter_sur_l_eau(m, ctx):
    if m.get("mode") != "eau" or _c(ctx, "voie_d_eau") < 0.05:
        return 0.0
    vent = 1.0 if not m["voile"] else (0.5 + _c(ctx, "vent")) * _allure(m, ctx)
    # Un gros bateau attend son chargement, et ne passe pas partout.
    attend = max(1.0, m["charge"] / 1000 / max(0.2, _c(ctx, "tonnes") / 25))
    passe = 1.0 if m["tirant"] < 0.4 + 3.0 * _c(ctx, "voie_d_eau") else 0.0
    L = _c(ctx, "distance")
    port = 1.0 + 60.0 / (L + 30.0)  # les jours a quai
    return (19.0 + 0.5 / L) / (m["cout_tkm"] * port * attend ** 0.7 / vent + 4.0 / L) * passe


def passer_la_mer(m, ctx):
    if m.get("mode") != "eau" or not m.get("km_mer") or _c(ctx, "mer") <= 0:
        return 0.0
    h = _c(ctx, "houle")
    if m["houle"] < 0.4 * h:
        return 0.0
    return porter_sur_l_eau(m, dict(ctx, voie_d_eau=1.0)) * min(1.0, m["houle"] / max(0.05, h)) ** 2 * (1.0 if m["voile"] else 0.4)


def garder_le_grain(m, ctx):
    if "perte_sec" not in m:
        return 0.0
    p = _c(ctx, "pluie")
    perte, prix = m["perte_sec"] * (1 - p) + m["perte_humide"] * p, _c(ctx, "prix_grain")
    n = max(1.0, _c(ctx, "gens") * 200 / m["contenance"])
    use = min(1.0, _c(ctx, "gens") * 200 / m["contenance"])
    return (0.4 * prix) / (perte * prix + _par_an(m, ctx) / (m["contenance"] * use) + 0.004 * min(n, 50) ** 0.3)


def garder_la_viande(m, ctx):
    s, p = _c(ctx, "semaines"), _c(ctx, "pluie")
    if "facon" in m:
        g = m["garde"] * (1 - p) + m["garde_humide"] * p
        cout = m["cout"] / m["lot"] + sum(k for k in (m["kg"]["agent"],)) / m["lot"] * ctx.get("prix_agent", 0.15)
    elif "mois" in m:
        g, cout = m["mois"] * 4.3 * min(1.0, 2.5 * _c(ctx, "froid")), (_par_an(m, ctx) + 0.03 * m["contenance"]) / (m["contenance"] * 0.6)
        m = {"bon": 1.0}
    else:
        return 0.0
    return m["bon"] * 2.0 * min(1.0, g / s) ** 1.5 / (0.35 + cout + 2.0 * 0.15)


def garder_le_froid(m, ctx):
    return 4.0 * (1 - m["perte"]) ** 1.5 * _c(ctx, "chaud") / (0.25 + _par_an(m, ctx) / m["contenance"] * 20) if "mois" in m else 0.0


def eclairer(m, ctx):
    if "lumiere" not in m:
        return 0.0
    # 1000 heures de veille par an ; a mains nues : le feu de bois, un kilo pour quinze lumens-heure et plus.
    an = m["kg_h"] * 1000 * _prix(ctx, m["feu"]) + _par_an(m, ctx)
    vent = 0.4 + 0.6 * m["vent"]
    return 60.0 * min(1.0, m["lumiere"] / 6) ** 0.5 / (an / m["lumiere"] + 12.0) * vent * (1 - 0.25 * m["fumee"])


def voir_petit(m, ctx):
    return (1 + m["voir_petit"]) * 20 / (20 + _par_an(m, ctx)) if "voir_petit" in m else 0.0


def voir_loin(m, ctx):
    return m["voir_loin"] * 60 / (60 + _par_an(m, ctx)) if m.get("voir_loin", 0) > 1 else 0.0


def mesurer_le_temps(m, ctx):
    if "la_nuit" not in m or "erreur" not in m:
        return 0.0
    soleil = 1 - 0.5 * _c(ctx, "pluie") - 0.3 * (_c(ctx, "froid") if m.get("gel") else 0)
    sert = (0.5 * (soleil if m["la_nuit"] == 0 else 1.0) + 0.5 * m["la_nuit"]) * (soleil if m.get("gel") else 1.0)
    mer = _c(ctx, "en_mer")
    sert *= 1 - mer + mer * m["en_mer"]
    return 6.0 * sert / (1 + m["erreur"] / _c(ctx, "precision_voulue")) * 150 / (150 + _par_an(m, ctx) + 60 * m["equipe"])


def garder_le_cap(m, ctx):
    if "degrés" not in m.get("unite", ""):
        return 0.0
    h = _c(ctx, "houle")
    return 4.0 / (1 + m["erreur"] / 6) * (1 - h + h * m["houle"])


def garder_les_signes(m, ctx):
    if "kg_mille" not in m:
        return 0.0
    k = m["kg"]["support"] / max(1e-9, m["kg_mille"]) if m["kg_mille"] else 1
    lourd = m["kg_mille"] * (0.15 + _c(ctx, "bouge"))
    cout = 1000 / m["signes_h"] * _c(ctx, "travail") + lourd + m["kg_mille"] * ctx.get("prix_support", 1.0)
    return 25.0 / cout * m["langue"] * min(1.0, m["dure"] * (1 - 0.6 * _c(ctx, "pluie") * (1 - m["pluie"])) / 60) ** 0.35 * (k > 0)


def copier_les_signes(m, ctx):
    if "par_mille" not in m:
        return 0.0
    n, sig = max(1.0, _c(ctx, "exemplaires")), _c(ctx, "signes_differents")
    w = _c(ctx, "travail")
    page = 1000 / m["mots"]
    if m["mots"] < 30:
        return 0.3 * min(1.0, n / 50)
    casse = m["casse"] and (sig * 40 * m["casse"] + sig * m["moule"]) * (1 + sig / 6000)  # quarante pieces de chaque signe
    prep = m["prepare"] * page * (1 + (sig / 800 if m["casse"] else 0)) * (1 + n / m["tient"])
    lourd = m["livre_kg"] * (0.4 + _c(ctx, "bouge") + 2 * w)  # un livre se fait, se porte et se range
    livres = 60 * _c(ctx, "lecteurs") * 20 + 1  # milliers de mots composes par an dans cet atelier
    cout = prep * w / n + m["par_mille"] * w + (_par_an(dict(m, cout=m["cout"] + casse), ctx)) / (livres * n * 20) + lourd
    return 1.5 * w / (cout + 0.02) * m["juste"]


def envoyer_un_message(m, ctx):
    if "kmh" not in m:
        return 0.0
    L, n, u = _c(ctx, "message_km"), _c(ctx, "messages"), _c(ctx, "urgence")
    mots = _c(ctx, "mots")
    if m["langue"] < 1 and mots > 3:
        utile = m["langue"]
    else:
        utile = min(1.0, m["mots"] / mots)
    nuit = 1 - _c(ctx, "nuit") * 0.5 * (1 - m["nuit"])
    delai = L / m["kmh"] / nuit + min(200, mots / m["mots_min"] / 60) + (1 - m["sur"]) * 24
    fil = m.get("voie_kg_fil", 0) * ctx.get("prix_fil", 8.0)
    an = L * (m["gens_km"] * 2500 * _c(ctx, "travail") * min(1.0, 0.1 + n / 3000) + (m["voie_km"] + fil) * (_c(ctx, "interet") + 1 / m["vie"]))
    nu = L / 5.5 * 2 + u * L / 45 * 24  # un marcheur qui part et revient
    if m.get("retour"):  # il faut rapporter les oiseaux a pied, et ils ne vont que dans un sens
        an, utile = an + n * L / 5.5 * 2 / 8, utile * 0.6
    return nu / (an / n + u * delai * 1.0 + 0.5) * utile


def compter(m, ctx):
    return _fois(1 / 45, m, ctx, _c(ctx, "gens") * 30) * (1 - 8 * m["faute"]) / (1 + m["apprentissage"] / 200) if "faute" in m else 0.0


def s_abriter(m, ctx):
    if "perd" not in m:
        return 0.0
    f, c, pl, bo = _c(ctx, "froid"), _c(ctx, "chaud"), _c(ctx, "pluie"), _c(ctx, "bouge")
    vie = m["vie"] * (1.0 if m["bouge"] else m["tient_pluie"] ** (2 * pl))
    if bo > 0 and not m["bouge"]:  # on part, on la laisse : dix departs par an quand bouge vaut 1 (eleveurs d'Asie centrale : quatre a trente)
        vie = min(vie, 0.1 / bo)
    n = m["surface"] / 6
    an = m["cout"] * (_c(ctx, "interet") + 1 / max(0.3, vie)) * _c(ctx, "travail")
    chauffe = m["perd"] * 86.4e-3 * 12 * 200 * f / 0.45 * _chaleur(ctx)
    gene = 60 * c * (1 - m["frais"]) * n * 0.4 + 40 * _c(ctx, "brule") * m["brule"] * n * 0.3
    return 220 * _c(ctx, "travail") / ((an + chauffe + gene) / n + 25)


def passer_la_riviere(m, ctx):
    L = _c(ctx, "largeur")
    if "porte" not in m or m["portee"] < L and m["porte"] > 5000 and m["portee"] < L / 6 or m["porte"] < _c(ctx, "charge_pont"):
        return 0.0
    n = math.ceil(L / m["portee"])
    pile = 1 + 0.6 * (n - 1) * (1 + 0.1 * _c(ctx, "eau"))  # une pile dans le courant coute presque une arche
    an = _par_an(m, ctx) * n * pile + 100 * (1 - m["crue"])
    return _c(ctx, "gens") * 1.2 * _c(ctx, "travail") * (0.5 + 0.5 * m["crue"]) / (an + 20)


def voir_de_haut(m, ctx):
    if "voit_km" not in m:
        return 0.0
    return (m["voit_km"] / 12 if m["monte_un_homme"] else 0.0) * 60 / (60 + _par_an(m, ctx) / 10) * (1 - 0.4 * _c(ctx, "vent")) * (1 - 0.3 * _c(ctx, "pluie"))


def percer_la_terre(m, ctx):
    if "m_jour" not in m or m["monte"] < _c(ctx, "profondeur"):
        return 0.0
    z = min(m["monte"], ctx.get("saumure", 400.0))  # on s'arrete quand on a trouve l'eau salee ou l'eau douce
    return (30 * z + 0.9 * z * z) * _c(ctx, "travail") / (m["cout"] + 40)  # creuse a la main : de plus en plus lent


class Besoin(str):
    """La phrase du besoin ; appelee (peuple, monde), elle rend aussi son poids, comme dans schemas_guerre."""

    def __new__(cls, phrase, poids=0.1, cle=""):
        o = super().__new__(cls, phrase)
        o.poids, o.cle = poids, cle
        return o

    def __call__(self, p, monde=None):
        e = getattr(p, "etat", None)
        v = e.get(self.cle) if isinstance(e, dict) else getattr(e, self.cle, None) if self.cle else None
        return self.poids if v is None else float(v)


_B = (  # fonction, « pour ... », la phrase du besoin, son poids de fond, la cle d'etat qui la porte
    (cultiver, "ouvrir la terre", "Il faut nourrir plus de bouches que l'an dernier", 0.6, "faim"),
    (moudre, "moudre le grain", "Les femmes passent la moitié du jour à genoux sur la pierre", 0.4, "faim"),
    (filer, "faire du fil", "Il faut dix fileuses pour nourrir un tisserand", 0.3, "vetir"),
    (tisser, "faire de la toile", "L'hiver vient et la toile manque", 0.25, "vetir"),
    (cuire_le_repas, "cuire le repas", "Le bois est de plus en plus loin du village", 0.3, "bois_rare"),
    (chauffer_la_maison, "chauffer la maison", "On brûle tout l'été coupé avant la fin de l'hiver", 0.3, "froid"),
    (avoir_un_feu_fort, "avoir un feu plus fort", "Le feu ne fait que rougir ce qu'on voudrait fondre", 0.2, "metal"),
    (souffler, "souffler sur le feu", "Quatre hommes soufflent et le feu retombe", 0.12, "metal"),
    (monter_l_eau, "monter l'eau", "L'eau est là, trois mètres trop bas", 0.35, "secheresse"),
    (faire_tourner, "faire tourner les machines", "Il n'y a pas assez de bras pour tout tourner", 0.2, "bras_rares"),
    (battre, "battre le fer et le drap", "Le bras fatigue avant le fer", 0.15, "metal"),
    (scier, "débiter le bois", "Un arbre ne donne que deux planches à la hache", 0.15, "batir"),
    (tourner_juste, "faire des pièces rondes et justes", "Rien ne s'ajuste, tout fuit", 0.08, "metal"),
    (presser, "presser l'huile et le vin", "La moitié de l'huile reste dans le marc", 0.12, "faim"),
    (porter_sur_terre, "porter par la terre", "Le sel coûte plus en route qu'à la mine", 0.35, "commerce"),
    (porter_sur_l_eau, "porter par l'eau", "La rivière va où nous allons", 0.3, "commerce"),
    (passer_la_mer, "passer la mer", "Il y a une fumée de l'autre côté de l'eau", 0.15, "commerce_mer"),
    (garder_le_grain, "garder le grain", "Les rats et la moisissure mangent une part sur trois", 0.45, "faim"),
    (garder_la_viande, "garder la viande et le poisson", "Tout arrive le même mois, et l'on a faim au printemps", 0.3, "faim"),
    (garder_le_froid, "garder du froid", "En été, tout tourne en un jour", 0.05, "chaud"),
    (eclairer, "éclairer la nuit", "La nuit prend la moitié de l'hiver", 0.15, "veiller"),
    (voir_petit, "voir le tout petit", "Les yeux du graveur ne voient plus son travail", 0.05, "savoir"),
    (voir_loin, "voir au loin", "On voudrait savoir qui vient avant qu'il arrive", 0.06, "menace"),
    (mesurer_le_temps, "partager le jour", "Chacun jure que son tour d'eau n'est pas fini", 0.08, "ordre"),
    (garder_le_cap, "garder le cap", "Trois jours de nuages, et plus personne ne sait où est la terre", 0.05, "commerce_mer"),
    (garder_les_signes, "garder les comptes et la parole", "Personne ne se souvient de la même dette", 0.2, "comptes"),
    (copier_les_signes, "copier les signes", "Il faut un an pour recopier un livre", 0.08, "lecteurs"),
    (envoyer_un_message, "envoyer un message", "La nouvelle arrive quand tout est fini", 0.12, "etendue"),
    (compter, "compter", "Le compte des sacs prend plus de temps que leur transport", 0.1, "comptes"),
    (s_abriter, "se loger", "Le vent passe entre les branches", 0.4, "batir"),
    (passer_la_riviere, "passer la rivière", "La crue coupe le pays en deux chaque printemps", 0.12, "commerce"),
    (voir_de_haut, "voir de haut", "D'en haut, on verrait tout", 0.03, "eclat"),
    (percer_la_terre, "aller chercher dessous", "L'eau salée est là-dessous, on l'entend", 0.06, "sel_rare"),
)
TRAIT = {"boeuf", "cheval", "chameau", "âne", "mulet"}


def _ici(f):
    """Un objet a betes ne vaut rien la ou la bete n'existe pas : ctx['betes'] = l'ensemble des betes d'ici (absent : toutes)."""
    def valeur(m, ctx):
        b = ctx.get("betes")
        if b is not None:
            e = m.get("espece")
            if e and e not in b or not e and m.get("betes") and not TRAIT & set(b):
                return 0.0
        return f(m, ctx)
    valeur.__name__ = f.__name__
    return valeur


FONCTIONS = {f.__name__: (_ici(f), Besoin(b, w, k)) for f, _pour, b, w, k in _B}
POUR = {f.__name__: pour for f, pour, _b, _w, _k in _B}
