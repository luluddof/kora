"""LA GUERRE SANS POUDRE : frapper, lancer a la force des bras, des ressorts et des poids,
se proteger, murer, monter, naviguer, signaler.

PAS ICI, expres : la poudre et ses charges, le feu liquide, le poison, les fumees. Voir guerre/RAPPORT.txt.
« cout » : le TRAVAIL seul ; monde.py ajoute le prix des matieres (poids x prix moyen).
Les nombres sont des ordres de grandeur, regles sur les objets connus de essai_guerre.py.
"""
import math

from base import Place, Schema

G = 9.81
BETES = {  # masse kg, charge kg, km par jour, allure 0..1, peur qu'elle fait, prix en heures, tient le pays sec, tient le pays humide
    "cheval": (450, 110, 45, 1.0, 0.35, 900, 0.5, 0.4), "chameau": (500, 170, 45, 0.7, 0.35, 800, 1.0, 0.1),
    "elephant": (3500, 500, 25, 0.45, 0.95, 9000, 0.4, 1.0), "boeuf": (600, 120, 18, 0.2, 0.15, 400, 0.4, 0.7), "renne": (120, 45, 35, 0.7, 0.1, 250, 0.0, 0.1),
}


def _de(nom):
    return ("d'" if nom[0].lower() in "aeiouyhéèêîô" else "de ") + nom


def _p(M, i):
    return M[i].props if i else {}


def _fini(**m):
    base = {"equipe": 1, "apprentissage": 5, "pluie": 1.0, "danger": 0.0, "bruit": 0.05, "zone": 0, "mur": 0.0, "feu": 0.0, "vie": 5, "echelle": 100}
    base.update(m)
    base["convoi"] = base["poids"] / max(1, base["equipe"])  # kg par servant
    return base


def _tranche(p):
    """0..1 : garde-t-elle un fil qui sert ? dur, et pas cassant."""
    return min(1.0, p.get("durete", 0) / 6.0) * (0.45 + 0.55 * min(1.0, p.get("choc", 0) / 40.0))


# --- frapper de pres --------------------------------------------------------------
def _hampe(c, d, v, caps, M):
    t, b, L = _p(M, c["pointe"]), _p(M, c["manche"]), d["longueur"]
    if b.get("module", 0) < 7 or L > 5.0 * math.sqrt(b["module"] / 9):  # une hampe trop longue plie
        return None
    e = 60 + 25 * (v["tenue"] == "deux mains")
    return _fini(poids=b["densite"] * 0.0008 * L + 0.25, portee=L, arret=e, perce=e / 40 * (0.3 + 0.9 * _tranche(t)), cadence=20 / (1 + 0.25 * L), apprentissage=8 + 9 * L, cout=2 + L, vie=0.8 + 1.2 * _tranche(t) + 5 * min(1.0, t.get("choc", 0) / 40), allonge=L, rang=min(5, int(L / 1.1)))


def _lame(c, d, v, caps, M):
    p, L = _p(M, c["lame"]), d["longueur"]
    if L > 0.12 + 0.06 * math.sqrt(p.get("choc", 0)) * math.sqrt(p.get("traction", 0) / 100) or p.get("durete", 0) < 2.5:  # une lame cassante reste courte
        return None
    poids = p["densite"] * L * 0.00016 * (1.3 if v["forme"] == "large" else 1.0) + 0.15
    e = 30 + 55 * L
    return _fini(poids=poids, portee=0.6 + L, arret=e * (1.25 if v["forme"] == "courbe" else 1), perce=e / (45 if v["forme"] == "droite" else 80) * (0.3 + 0.8 * _tranche(p)), cadence=30 / (1 + 0.4 * poids), apprentissage=30 + 90 * L,
                 cout=8 + 60 * L, vie=1 + 12 * _tranche(p), allonge=L)


def _masse(c, d, v, caps, M):
    p, b, m, deux = _p(M, c["tete"]), _p(M, c["manche"]), d["tete_kg"], v["tenue"] == "deux mains"
    if m > 1.6 and not deux:
        return None
    litres = m / max(50.0, p["densite"]) * 1000
    if litres > 1.8:  # une tete trop grosse ne se manie pas
        return None
    e = 45 * math.sqrt(m) * (1.35 if deux else 1.0)
    # Le metal prend une forme (ailettes, pointe) et ne casse pas ; la pierre reste ronde et finit par se fendre.
    forme = min(1.0, p.get("choc", 0) / 25) ** 0.5 * min(1.0, p.get("durete", 0) / 3)
    return _fini(poids=m + 0.5, portee=1.2, arret=e * 1.3 / (1 + 0.25 * litres), perce=e / 45 * (0.35 + 0.25 * min(1, p.get("durete", 0) / 4) + 0.6 * forme), cadence=22 / (1 + 0.5 * m), apprentissage=12, cout=2 + 3 * m, vie=0.6 + 7 * min(1.0, p.get("choc", 0) / 30) + min(2, b.get("choc", 0) / 12), allonge=0.7)


# --- lancer -------------------------------------------------------------------------
def _jet(c, d, v, caps, M):
    p, m = _p(M, c["trait"]), d["masse"]
    e = 230 * m / (m + 0.55) * {"main": 1.0, "propulseur": 1.65, "laniere": 1.3}[v["aide"]]
    return _fini(poids=m * 4, portee=min(100, 0.6 * 2 * e / m / G), arret=e * 0.8, perce=e * 0.8 / 70 * (0.3 + 0.9 * _tranche(p)), cadence=5, apprentissage=40 + 80 * (v["aide"] != "main"), cout=5, vie=1)


def _fronde(c, d, v, caps, M):
    p, f, m = _p(M, c["balle"]), _p(M, c["corde"]), d["masse"]
    if f.get("souplesse", 0) < 0.6:
        return None
    e = 75 * m / (m + 0.03) * (0.8 + 0.4 * d["longueur"])
    air = min(1.0, p.get("densite", 2000) / 6000) ** 0.4  # une balle lourde garde sa vitesse
    return _fini(poids=0.1 + 20 * m, portee=0.5 * 2 * e / m / G * air, arret=e * (0.5 + 0.4 * air), perce=e * (0.5 + 0.4 * air) / 180, cadence=8, apprentissage=500, cout=2, vie=2, pluie=0.9, geste="fronde")


def _arc(c, d, v, caps, M):
    b, dos, corde, t, L, F = _p(M, c["ressort"]), _p(M, c["dos"]), _p(M, c["corde"]), _p(M, c["trait"]), d["longueur"], d["force"]
    colle = bool(c["dos"])
    if colle and (b.get("ressort", 0) < 400 or caps.get("assemblage", 0) < 2) or M[c["ressort"]].famille == "corne" and not colle:  # la corne seule se fend
        return None
    r = 0.5 * (b.get("ressort", 0) + dos["ressort"]) if colle else b.get("ressort", 0)
    besoin = 0.45 * F * min((0.62 if colle else 0.43) * L, 0.78)
    masse = besoin / max(1.0, 0.45 * r)
    if masse > min(1.6, 0.9 + 0.3 * L) or corde.get("traction", 0) < 120:
        return None
    m = 0.02 + 0.00007 * F
    e = besoin * m / (m + 0.07 * masse + 0.008)
    return _fini(poids=masse + 0.1 + 24 * m, portee=min(0.7 * 2 * e / m / G, 260), arret=e * 0.75, perce=e * 0.75 / (28 if t.get("durete", 0) >= 4 else 50) * (0.4 + 0.6 * min(1, t.get("choc", 0) / 40)), cadence=9 * min(1, 420 / F),
                 apprentissage=60 + 1.6 * max(0, F - 200), cout=8 + 70 * colle, vie=8 if colle else 4, pluie=0.45 if colle else 0.8, longueur=L, geste="arc")


def _retenu(c, d, v, caps, M):
    b, F, dos = _p(M, c["ressort"]), d["force"], _p(M, c["dos"])
    colle, fam = bool(c["dos"]), M[c["ressort"]].famille
    if colle and (fam == "metal" or caps.get("assemblage", 0) < 2) or fam == "corne" and not colle:
        return None
    r = 0.5 * (b["ressort"] + dos["ressort"]) if colle else b["ressort"]
    if F > {"main": 700, "pied": 1600, "treuil": 1e9}[v["tendre"]] or caps.get("precision", 0) < (1 if F < 1600 else 2) or _p(M, c["fut"]).get("compression", 0) < 35:
        return None
    besoin = 0.5 * F * (0.18 if M[c["ressort"]].famille == "metal" else 0.35)
    masse = besoin / (0.45 * r)
    if masse > 9:
        return None
    m = 0.03 + 0.000012 * F
    e = besoin * m / (m + 0.07 * masse + 0.01)
    return _fini(poids=2.2 + 1.4 * masse, portee=min(0.65 * 2 * e / m / G, 300), arret=e * 0.75, perce=e * 0.75 / 32, cadence={"main": 5, "pied": 3.5, "treuil": 1.3}[v["tendre"]], apprentissage=10, cout=35 + 0.012 * F + 90 * colle, vie=10, pluie=0.4 if colle else 0.75, echelle=2000)


# --- les grandes machines ----------------------------------------------------------------
def _torsion(c, d, v, caps, M):
    r, cadre, m = _p(M, c["corde"]), _p(M, c["cadre"]), d["masse"]
    if caps.get("precision", 0) < 2 or caps.get("assemblage", 0) < 2 or r.get("ressort", 0) < 500:
        return None
    portee = 420 * math.sqrt(r["ressort"] / 2500) * (1.0 if cadre.get("traction", 0) > 90 else 0.8)
    e, poids = m * portee * G / 1250, 90 * m ** 0.95 + 60
    return _fini(poids=poids, portee=portee, arret=e * 700, perce=9, zone=1, cadence=2 / (1 + m / 20), mur=e * 0.8, equipe=2 + int(m / 3), apprentissage=60, cout=poids * 1.2, vie=3, pluie=0.25, echelle=20000, bruit=0.2)


def _bascule(c, d, v, caps, M):
    b, m, bras = _p(M, c["poutre"]), d["masse"], d["bras"]
    hommes = v["force"] == "bras d'hommes"
    if bras > 7 + 0.7 * math.sqrt(b.get("traction", 0)) or caps.get("assemblage", 0) < 2 or hommes and m > 65:
        return None
    if hommes:
        n = int(8 + 1.6 * m)
        e, poids, cad = n * 0.28 * bras / 8, 60 * bras + 400, 2.0  # kJ
    else:
        n, contre = 10 + int(m / 4), 110 * m
        e, poids, cad = contre * G * 0.12 * bras / 1000, contre + 80 * bras * math.sqrt(m), 0.5 / (1 + m / 100)
    portee = min(1500 * e / m / G, 350)
    return _fini(poids=poids, portee=portee, arret=e * 800, perce=9, zone=2, cadence=cad, mur=min(e, m * portee * G / 1500) * 0.85, equipe=n, apprentissage=25, cout=150 + 0.12 * poids + 20 * bras, vie=2, pluie=0.8, echelle=10000, bruit=0.3)


def _belier(c, d, v, caps, M):
    m = _p(M, c["poutre"])["densite"] * 0.09 * d["longueur"]
    return _fini(poids=m * 2.5, portee=0, mur=0.002 * m * (1.6 if c["bout"] else 1.0), cadence=6, equipe=int(m / 28) + 4, apprentissage=2, cout=60 + 12 * d["longueur"], vie=2, danger=0.15 - 0.002 * _p(M, c["toit"]).get("choc", 0), contact=1)


def _approche(c, d, v, caps, M):
    h, tour = d["hauteur"], v["forme"] == "tour roulante"
    if h > (25 if tour else 11) or (tour and caps.get("assemblage", 0) < 2):
        return None
    return _fini(poids=(90 * h * h if tour else 3.5 * h) * _p(M, c["bois"])["densite"] / 600, hauteur=h, equipe=int(60 + 6 * h) if tour else 4, apprentissage=3, cout=80 * h if tour else 1.5 * h, vie=1, danger=0.05 if tour else 0.35, passe=40 if tour else 6)


# --- se proteger ----------------------------------------------------------------------------
def _bouclier(c, d, v, caps, M):
    p, e, met = _p(M, c["face"]), d["epaisseur"], M[c["face"]].famille == "metal"
    if met:
        e /= 8  # une feuille mince
    aire = d["largeur"] ** 2 * (0.8 if v["forme"] == "rond" else 1.5)
    poids = aire * e / 1000 * p["densite"] + 0.6
    if poids > 14:
        return None
    return _fini(poids=poids, pare=0.09 * e * (0.5 + min(1.5, p.get("choc", 0) / 20)) * (1.25 if c["bord"] else 1) * (4 if met else 1), couvre=min(0.55, aire * 0.5), main=1, apprentissage=10, cout=4 + 6 * bool(c["bord"]), vie=2, gene=0.25 + poids / 40)


def _armure(c, d, v, caps, M):
    p, fam, forme, e = _p(M, c["corps"]), M[c["corps"]].famille, v["forme"], d["epaisseur"]  # mm
    if (forme == "pique") != (fam in ("fibre", "papier")) or forme == "mailles" and (fam != "metal" or p.get("choc", 0) < 60 or caps.get("precision", 0) < 1):
        return None
    if fam == "metal":
        if not p.get("traction"):  # le metal liquide
            return None
        if forme == "plaques" and caps.get("coulee", 0) < 5:
            return None
        e /= 5  # on ne porte pas dix millimetres de fer
        dur = math.sqrt(p["traction"] / 330)
        pare = 1.3 * dur * min(1.3, e ** 0.5) if forme == "mailles" else {"ecailles": 0.8, "plaques": 1.0}[forme] * max(e, 0.3) ** 1.6 * dur
        lourd = {"ecailles": 1.5, "mailles": 1.0, "plaques": 1.0}[forme]
    elif forme == "pique":
        pare, lourd = 0.045 * e, 0.45
    else:
        pare, lourd = (0.10 if fam == "corne" else 0.08) * e * (1.15 if forme == "ecailles" else 1), 1.3 if forme == "ecailles" else 1.0
    poids = 1.5 * d["couvre"] * e / 1000 * p["densite"] * lourd
    if poids > 38:
        return None
    return _fini(poids=poids, pare=pare, couvre=d["couvre"], apprentissage=3, cout={"pique": 40, "ecailles": 110, "mailles": 900, "plaques": 200}[forme] * d["couvre"], vie=15 if fam == "metal" else 5, pluie=0.9 if fam in ("metal", "corne") else 0.7,
                 chaud=0.25 + poids / 45, gene=poids / 60, echelle=5000 if fam == "metal" else 300)


def _barde(c, d, v, caps, M):
    p, met = _p(M, c["corps"]), M[c["corps"]].famille == "metal"
    e = d["epaisseur"] / (5 if met else 1)
    poids = 1.5 * e / 1000 * p["densite"]
    return None if poids > 60 else _fini(poids=poids, pare=max(e, 0.3) ** 1.6 * 0.8 if met else 0.06 * e, couvre=0.6, cout=150, vie=8, chaud=0.3 + poids / 120, gene=poids / 110, bete=1)


def _chariot_mur(c, d, v, caps, M):
    e = d["epaisseur"]  # mm
    return _fini(poids=380 + 0.0072 * e * _p(M, c["planches"])["densite"], pare=0.05 * e, hauteur=d["hauteur"], equipe=8, apprentissage=15, cout=140, vie=6, vitesse=18, barre=1, mobile=1)


# --- murer (tout se lit pour UN METRE de long) ---------------------------------------------------
AVALE = {"terre_damee": 3.0, "brique_crue": 2.6, "argile": 2.2, "sable": 2.8, "brique_cuite": 1.4, "mortier": 1.0}  # la terre avale, la pierre eclate


def _avale(M, i):
    m = M[i]
    return AVALE.get(i) or {"pierre": 0.8 + min(0.7, m.props.get("compression", 0) / 350), "bois": 0.7, "terre": 1.2}.get(m.famille, 0.8)


def _mur(c, d, v, caps, M):
    f, h, e, k = _p(M, c["face"]), d["hauteur"], d["epaisseur"], c["coeur"] or c["face"]
    terre = f.get("compression", 0) < 5
    if h > 9 * e * (1.4 if c["liant"] else 1.0) * (0.55 if terre else 1) or v["trace"] == "a angles bas" and (h > 9 or caps.get("mesure", 0) < 3):  # trop mince, il verse
        return None
    a = (0.35 * _avale(M, c["face"]) + 0.65 * _avale(M, k)) * (1.25 if c["liant"] else 1.0)
    vol, pluie = h * e, 0.6 if terre else 1.0
    return _fini(poids=vol * (0.35 * f["densite"] + 0.65 * _p(M, k)["densite"]), hauteur=h, epaisseur=e, tient=100 * a * e ** 1.3 * h, croise={"droit": 0.35, "a tours": 0.75, "a angles bas": 1.0}[v["trace"]], pluie=pluie,
                 cout=vol * (4 + (8 if M[c["face"]].famille == "pierre" else 2)) * (1 + 0.25 * (v["trace"] != "droit")), vie=40 if terre else 300)


def _palissade(c, d, v, caps, M):
    h, ep, terre = d["hauteur"], d["diametre"], v["pied"] == "leve de terre"
    if h > 28 * ep:
        return None
    vol = 1.08 * h * ep
    return _fini(poids=vol * _p(M, c["pieux"])["densite"], hauteur=h + 1.5 * terre, epaisseur=ep + 2 * terre, tient=70 * ep ** 1.3 * h + 300 * terre, croise=0.35, cout=6 * vol + 5 + 14 * terre, vie=12, flambe=0.8)


def _fosse(c, d, v, caps, M):
    w, z = d["largeur"], d["profondeur"]
    return None if z > 0.9 * w else _fini(poids=0.6 * z * _p(M, c["parement"]).get("densite", 0), obstacle=min(1.0, w / 20 + z / 12.5) * (1.35 if v["fond"] == "eau" else 1.0), hauteur=0, profondeur=z, cout=w * z * 1.5, vie=80 if c["parement"] else 20, barre=0.8)


def _panier(c, d, v, caps, M):
    e, h = d["epaisseur"], d["hauteur"]
    if _p(M, c["panier"]).get("souplesse", 0) < 0.3:
        return None
    return _fini(poids=e * h * _p(M, c["rempli"])["densite"], hauteur=h, epaisseur=e, tient=80 * _avale(M, c["rempli"]) * e ** 1.3 * h, croise=0.4, cout=e * h * 3 + 3, vie=2, barre=0.6)


# --- aller se battre ---------------------------------------------------------------------------------
def _pied(c, d, v, caps, M):
    s = d["sac"]
    return _fini(poids=1, vitesse=(27 - 0.35 * s) * (0.75 + 0.25 * min(1, _p(M, c["semelle"]).get("choc", 0) / 15)), charge=s, apprentissage=15, cout=4, vie=0.4, allure=0.12)


def _monte(c, d, v, caps, M):
    masse, charge, km, allure, peur, prix, sec, hum = BETES[v["bete"]]
    tenue, n = 0.45 + 0.25 * (_p(M, c["selle"]).get("choc", 0) > 10) + 0.3 * bool(c["etrier"]), d["remontes"]
    return _fini(poids=8, vitesse=km * (0.85 + 0.15 * n), charge=charge, allure=allure, choc=masse * allure ** 2 * tenue / 450, tenue=tenue, peur=peur, apprentissage=300 - 90 * bool(c["etrier"]), cout=20, prix_bete=prix * n, fourrage=masse * 0.02 * n,
                 sec=sec, humide=hum, vie=8, equipe=1 if masse < 1000 else 3)


def _char(c, d, v, caps, M):
    masse, charge, km, allure, peur, prix, sec, hum = BETES[v["bete"]]
    leger, n = v["roue"] == "a rayons", d["equipage"]
    if caps.get("assemblage", 0) < (2 if leger else 1):
        return None
    poids = (18 if leger else 95) * n * _p(M, c["roue"])["densite"] / 700
    a = allure * 0.85 / (1 + (poids + 60 * n) / 500)
    return _fini(poids=poids, vitesse=km * 0.75, allure=a, charge=90 * n, choc=0.5 * a, peur=0.4, apprentissage=250, cout=250 if leger else 90, prix_bete=2 * prix, sec=sec, humide=hum * 0.4, vie=4, equipe=n, plat=1, fourrage=masse * 0.04)


def _rames(c, d, v, caps, M):
    L, r, bois = d["longueur"], d["rangs"], M[c["coque"]].famille == "bois"
    if L > (42 if bois else 14) or (c["eperon"] and not bois) or r > 1 + caps.get("assemblage", 0) / 1.5 or r > L / 8:
        return None
    n, poids = int(1.7 * L * r), 22 * L * L * r ** 0.5 * _p(M, c["coque"])["densite"] / 600
    vit = 2.2 * (n / 20) ** 0.17 * (L / 15) ** 0.25  # m/s en pointe
    return _fini(poids=poids, vitesse=vit * 28, allure=vit / 5, charge=0.25 * poids, equipe=n + 25 * (r > 1) + 5, eperon=0.0005 * poids * vit * vit if c["eperon"] else 0, bord=0.6 + 0.7 * r, apprentissage=60, cout=0.35 * poids, vie=15, houle=min(1, L / 60), echelle=1000 + poids,
                 mer=1, soldats=10 + n // 5)


def _voiles(c, d, v, caps, M):
    L, haut = d["longueur"], v["pont"] == "a chateaux"
    if L > 16 + 10 * caps.get("assemblage", 0) or _p(M, c["voile"]).get("souplesse", 0) < 0.4:
        return None
    poids = 9 * L ** 2.3 * _p(M, c["coque"])["densite"] / 650
    vit = 0.5 * math.sqrt(L) * (1.0 if v["gree"] == "droit" else 0.92)
    return _fini(poids=poids, vitesse=vit * 72, allure=vit / 5, charge=0.9 * poids, equipe=int(4 + L * 0.8), eperon=0, bord=0.09 * L + 0.8 * haut, apprentissage=200, cout=0.4 * poids, vie=20, houle=min(1, L / 25), echelle=1000 + poids / 2, vent_debout=0.35 if v["gree"] == "droit" else 0.7,
                 mer=1, soldats=int(L * (2.2 if haut else 1.2)))


# --- se faire voir, se faire entendre --------------------------------------------------------------------
def _tambour(c, d, v, caps, M):
    dia = d["diametre"]
    db = 92 + 14 * math.log10(dia / 0.3) + 4 * (_p(M, c["peau"]).get("traction", 0) > 50)
    return _fini(poids=18 * dia ** 2 * _p(M, c["caisse"])["densite"] / 600 + 1, bruit=min(1, db / 125), entendu=40 * 10 ** ((db - 45) / 26), apprentissage=60, cout=12 + 20 * dia, vie=10, pluie=0.4, mots=0.3)


def _cor(c, d, v, caps, M):
    p, L = _p(M, c["corps"]), d["longueur"]
    if M[c["corps"]].famille == "corne" and L > 1.0:
        return None
    db = 98 + 7 * min(1.5, L) + 3 * min(1, p.get("module", 0) / 100)
    return _fini(poids=0.25 * p["densite"] / 1000 * L + 0.2, bruit=min(1, db / 125), entendu=40 * 10 ** ((db - 45) / 26), apprentissage=40, cout=10 + 15 * L, vie=20, mots=0.2)


def _etendard(c, d, v, caps, M):
    a = d["aire"]
    return _fini(poids=0.3 * a + 2, vu=350 * math.sqrt(a), apprentissage=2, cout=4 * a + 6, vie=3, bruit=0.0, eclat=0.3 + 0.4 * (_p(M, c["toile"]).get("ressort", 0) > 2000), mots=0.4)


def _s(id, principe, metier, sert, places, dims, variantes, mesures, nom, organes=()):
    return Schema(id, principe, metier, sert, places, dims, variantes, mesures, lambda c, d, v, m, M: nom(lambda k: _de(M[c[k]].nom), c, d, v, m), organes)


BOIS, DUR = ("bois",), lambda p: p.get("durete", 0) >= 2
RAIDE = lambda p: p.get("souplesse", 0) < 0.6 or p.get("module", 0) > 20  # noqa: E731 : l'osier se tresse, il ne porte pas
RESSORT = Place("ressort", ("bois", "corne", "metal"), lambda p: p.get("ressort", 0) >= 60 and RAIDE(p))
SCHEMAS = [
    _s("hampe", "la_pointe_qui_entre", ("chasser", "se_battre", "charpenter"), ("percer_l_armure", "arreter_les_cavaliers", "rompre_une_ligne"), (Place("pointe", ("pierre", "metal", "corne", "bois"), DUR), Place("manche", BOIS, RAIDE)), {"longueur": (1.6, 2.1, 2.7, 3.6, 4.6, 5.6)},
       {"tenue": ("une main", "deux mains")}, _hampe, lambda n, c, d, v, m: f"{'longue ' if d['longueur'] > 3 else ''}{'pique' if d['longueur'] > 2.4 else 'lance'} {n('pointe')} sur {n('manche').split(' ')[-1].replace(chr(100) + chr(39), '')}", ("pointe", "manche")),
    _s("lame", "le_fil_qui_coupe", ("se_battre", "forger"), ("percer_l_armure", "rompre_une_ligne"), (Place("lame", ("metal", "pierre", "corne")),), {"longueur": (0.2, 0.35, 0.5, 0.7, 0.9, 1.1)}, {"forme": ("droite", "courbe", "large")}, _lame,
       lambda n, c, d, v, m: f"{'petite ' if d['longueur'] < 0.4 else 'grande ' if d['longueur'] > 0.8 else ''}lame {v['forme']} {n('lame')}", ("lame",)),
    _s("masse", "le_poids_au_bout_du_bras", ("se_battre", "forger"), ("percer_l_armure", "rompre_une_ligne"), (Place("tete", ("pierre", "metal", "bois")), Place("manche", BOIS, RAIDE)), {"tete_kg": (0.4, 0.8, 1.3, 2.0, 3.0)}, {"tenue": ("une main", "deux mains")}, _masse,
       lambda n, c, d, v, m: f"{'grande ' if d['tete_kg'] > 1.6 else ''}masse {n('tete')}", ("tete",)),
    _s("jet", "la_pointe_qui_vole", ("chasser", "se_battre"), ("tuer_au_loin", "tirer_en_marche", "rompre_une_ligne"), (Place("trait", ("pierre", "metal", "corne", "bois"), DUR),), {"masse": (0.12, 0.25, 0.5, 0.8, 1.2)}, {"aide": ("main", "propulseur", "laniere")}, _jet,
       lambda n, c, d, v, m: f"javelot {n('trait')}" + {"main": "", "propulseur": " au levier", "laniere": " a laniere"}[v["aide"]], ("trait",)),
    _s("fronde", "la_pierre_qui_tourne", ("elever", "chasser"), ("tuer_au_loin", "tenir_un_mur"), (Place("balle", ("pierre", "terre", "metal"), lambda p: p.get("compression", 0) >= 10), Place("corde", ("fibre", "peau"))), {"masse": (0.03, 0.05, 0.08, 0.15), "longueur": (0.6, 0.9, 1.3)}, {},
       _fronde, lambda n, c, d, v, m: f"fronde {n('corde')} a balles {n('balle')}", ("corde",)),
    _s("arc", "le_bois_qui_se_detend", ("chasser", "charpenter"), ("tuer_au_loin", "tenir_un_mur", "tirer_en_marche"), (RESSORT, Place("dos", ("fibre",), lambda p: p.get("ressort", 0) >= 1500, True), Place("corde", ("fibre", "peau"), lambda p: p.get("traction", 0) >= 120),
       Place("trait", ("pierre", "metal", "bois", "corne"))), {"longueur": (1.1, 1.3, 1.5, 1.7, 1.9), "force": (150, 200, 270, 360, 480, 640, 800)}, {}, _arc,
       lambda n, c, d, v, m: f"{'grand ' if d['longueur'] >= 1.7 else 'petit ' if d['longueur'] < 1.4 else ''}arc {n('ressort')}" + (f" double {n('dos')}" if c["dos"] else ""), ("ressort", "corde")),
    _s("arc_retenu", "le_ressort_que_l_on_retient", ("chasser", "charpenter", "forger"), ("tuer_au_loin", "percer_l_armure", "tenir_un_mur"), (RESSORT, Place("dos", ("fibre",), lambda p: p.get("ressort", 0) >= 1500, True), Place("fut", BOIS, RAIDE)), {"force": (400, 700, 1200, 2200, 3800, 5500)}, {"tendre": ("main", "pied", "treuil")}, _retenu,
       lambda n, c, d, v, m: f"arbalète {n('ressort')}" + (f" double {n('dos')}" if c["dos"] else "") + (" a treuil" if v["tendre"] == "treuil" else ""), ("detente", "ressort")),
    _s("corde_tordue", "la_corde_tordue_qui_revient", ("corder", "charpenter", "assieger"), ("briser_un_mur", "tenir_un_mur", "couler_un_navire"), (Place("corde", ("fibre",)), Place("cadre", ("bois", "metal"))), {"masse": (1, 4, 13, 26, 45)}, {}, _torsion,
       lambda n, c, d, v, m: f"machine a cordes {n('corde')}", ("treuil",)),
    _s("bascule", "le_poids_qui_tombe", ("charpenter", "assieger", "macon"), ("briser_un_mur", "tenir_un_mur"), (Place("poutre", BOIS, RAIDE),), {"masse": (4, 10, 25, 50, 100, 150), "bras": (6, 8, 10, 13)}, {"force": ("bras d'hommes", "caisse de pierres")}, _bascule,
       lambda n, c, d, v, m: ("bascule a cordes" if v["force"][0] == "b" else "grande bascule a caisse") + f" {n('poutre')}", ("contrepoids",)),
    _s("belier", "le_tronc_qui_cogne", ("charpenter", "assieger"), ("briser_un_mur",), (Place("poutre", BOIS, RAIDE), Place("bout", ("metal",), None, True), Place("toit", ("peau", "bois"))), {"longueur": (4, 7, 11, 16)}, {}, _belier, lambda n, c, d, v, m: f"bélier {'ferré ' if c['bout'] else ''}sous toit {n('toit')}"),
    _s("approche", "monter_plus_haut_que_le_mur", ("charpenter", "assieger"), ("briser_un_mur",), (Place("bois", BOIS, RAIDE),), {"hauteur": (5, 8, 11, 16, 23)}, {"forme": ("echelle", "tour roulante")}, _approche, lambda n, c, d, v, m: f"{v['forme']} {n('bois')}"),
    _s("bouclier", "la_planche_qui_arrete", ("se_battre", "charpenter", "tanner"), ("se_proteger", "rompre_une_ligne"), (Place("face", ("bois", "peau", "metal"), lambda p: p.get("durete", 0) > 1), Place("bord", ("metal", "peau"), None, True)), {"largeur": (0.4, 0.6, 0.8, 1.0), "epaisseur": (5, 8, 12, 18)},
       {"forme": ("rond", "long")}, _bouclier, lambda n, c, d, v, m: f"bouclier {v['forme']} {n('face')}"),
    _s("armure", "la_peau_dure", ("tanner", "forger", "tisser"), ("se_vetir",), (Place("corps", ("peau", "fibre", "metal", "corne", "papier")),), {"epaisseur": (4, 6, 8, 11, 15, 22), "couvre": (0.35, 0.55, 0.75, 0.95)}, {"forme": ("pique", "ecailles", "mailles", "plaques")}, _armure,
       lambda n, c, d, v, m: {"pique": "veste piquée ", "ecailles": "cotte a ecailles ", "mailles": "cotte de mailles ", "plaques": "plaques "}[v["forme"]] + n("corps")),
    _s("barde", "la_peau_dure", ("tanner", "forger", "elever"), ("rompre_une_ligne",), (Place("corps", ("peau", "fibre", "metal")),), {"epaisseur": (4, 6, 8, 11, 15)}, {}, _barde, lambda n, c, d, v, m: f"manteau de bete {n('corps')}"),
    _s("chariot_mur", "les_chariots_en_cercle", ("charpenter", "elever"), ("arreter_les_cavaliers",), (Place("planches", BOIS, RAIDE),), {"epaisseur": (20, 35, 50, 80), "hauteur": (1.6, 2.0, 2.4)}, {}, _chariot_mur, lambda n, c, d, v, m: f"chariot-mur {n('planches')}"),
    _s("mur", "la_masse_qui_ne_bouge_pas", ("macon", "potier"), ("tenir_un_mur",), (Place("face", ("pierre", "terre"), lambda p: p.get("compression", 0) >= 1.5), Place("coeur", ("terre", "pierre"), None, True), Place("liant", ("terre",), lambda p: p.get("compression", 0) >= 2, True)),
       {"hauteur": (3, 5, 8, 11, 15), "epaisseur": (0.6, 1.2, 2.0, 3.5, 6, 10, 15)}, {"trace": ("droit", "a tours", "a angles bas")}, _mur,
       lambda n, c, d, v, m: f"mur {'epais ' if d['epaisseur'] >= 6 else ''}{n('face')}" + (f" a coeur {n('coeur')}" if c["coeur"] and c["coeur"] != c["face"] else "") + ("" if v["trace"] == "droit" else " " + v["trace"])),
    _s("palissade", "la_masse_qui_ne_bouge_pas", ("charpenter", "cultiver"), ("tenir_un_mur",), (Place("pieux", BOIS, RAIDE),), {"hauteur": (2, 3, 4, 6), "diametre": (0.08, 0.15, 0.25, 0.4)}, {"pied": ("nu", "leve de terre")}, _palissade,
       lambda n, c, d, v, m: f"palissade {n('pieux')}" + (" sur levee" if v["pied"] != "nu" else "")),
    _s("fosse", "le_trou_qui_arrete", ("cultiver", "macon"), ("tenir_un_mur", "arreter_les_cavaliers"), (Place("parement", ("pierre", "terre"), lambda p: p.get("compression", 0) >= 2, True),), {"largeur": (2, 4, 8, 15, 30), "profondeur": (1, 2, 4, 7)}, {"fond": ("sec", "eau")}, _fosse,
       lambda n, c, d, v, m: f"{'large ' if d['largeur'] >= 15 else ''}fosse {'en eau' if v['fond'] == 'eau' else 'sèche'}" + (f" bordée {n('parement')}" if c["parement"] else "")),
    _s("panier", "la_terre_qui_avale", ("cultiver", "assieger"), ("tenir_un_mur", "arreter_les_cavaliers"), (Place("panier", ("bois", "fibre")), Place("rempli", ("terre", "pierre"))), {"hauteur": (1.2, 1.8, 2.6), "epaisseur": (0.8, 1.5, 2.5, 4)}, {}, _panier,
       lambda n, c, d, v, m: f"mur de paniers {n('panier')} pleins {n('rempli')}"),
    _s("marche", "le_pied_qui_porte", ("se_battre", "chasser"), ("marcher",), (Place("semelle", ("peau", "fibre", "bois")),), {"sac": (8, 15, 22, 30, 38)}, {}, _pied, lambda n, c, d, v, m: f"marcheurs a semelles {n('semelle')}"),
    _s("monte", "la_bete_qui_accepte_un_homme", ("elever",), ("marcher", "rompre_une_ligne", "tirer_en_marche", "effrayer"), (Place("selle", ("peau", "fibre", "bois")), Place("etrier", ("metal", "bois", "fibre"), None, True)), {"remontes": (1, 2, 3, 5)}, {"bete": tuple(BETES)}, _monte,
       lambda n, c, d, v, m: f"{v['bete']} a selle {n('selle')}{' et etriers' if c['etrier'] else ''}", ("selle",)),
    _s("char", "la_roue_qui_suit_la_bete", ("elever", "charpenter"), ("tirer_en_marche", "rompre_une_ligne", "marcher"), (Place("roue", BOIS, RAIDE),), {"equipage": (1, 2, 3, 4)}, {"bete": ("cheval", "boeuf", "chameau"), "roue": ("pleine", "a rayons")}, _char,
       lambda n, c, d, v, m: f"char {'leger' if v['roue'] != 'pleine' else 'lourd'} {n('roue')} a {v['bete']}", ("roue",)),
    _s("navire_rames", "la_coque_qui_flotte", ("naviguer", "charpenter", "pecher"), ("couler_un_navire", "marcher_en_mer"), (Place("coque", ("bois", "peau")), Place("eperon", ("metal", "bois"), lambda p: p.get("choc", 0) > 10, True)), {"longueur": (8, 14, 22, 34, 42), "rangs": (1, 2, 3)}, {}, _rames,
       lambda n, c, d, v, m: f"{'longue ' if d['longueur'] > 20 else ''}coque a rames {n('coque')}{' a eperon' if c['eperon'] else ''}", ("coque",)),
    _s("navire_voiles", "le_vent_qui_pousse_la_toile", ("naviguer", "charpenter", "tisser"), ("couler_un_navire", "marcher_en_mer"), (Place("coque", BOIS, RAIDE), Place("voile", ("fibre", "peau"))), {"longueur": (10, 16, 24, 34, 46)}, {"gree": ("droit", "en biais"), "pont": ("plat", "a chateaux")}, _voiles,
       lambda n, c, d, v, m: f"{'haut ' if v['pont'] != 'plat' else ''}voilier {n('coque')} a voile {'carree' if v['gree'] == 'droit' else 'en biais'}", ("coque", "mat")),
    _s("tambour", "la_peau_tendue_qui_gronde", ("jouer_de_la_musique", "tanner"), ("signaler", "effrayer", "feter"), (Place("peau", ("peau",)), Place("caisse", ("bois", "metal", "terre"), lambda p: p.get("traction", 0) > 5 and p.get("souplesse", 0) < .5)), {"diametre": (0.3, 0.5, 0.8, 1.3, 2.0)}, {}, _tambour,
       lambda n, c, d, v, m: f"{'grand ' if d['diametre'] > 1 else ''}tambour {n('caisse')}"),
    _s("cor", "le_souffle_qui_porte", ("jouer_de_la_musique", "elever"), ("signaler", "effrayer", "feter"), (Place("corps", ("corne", "metal", "bois", "terre"), lambda p: p.get("traction", 0) > 5 and p.get("souplesse", 0) < .5),), {"longueur": (0.4, 0.8, 1.4, 2.5)}, {}, _cor,
       lambda n, c, d, v, m: f"{'longue trompe' if d['longueur'] > 1 else 'cor'} {n('corps')}"),
    _s("etendard", "la_couleur_que_l_on_suit", ("teindre", "tisser"), ("signaler", "feter"), (Place("toile", ("fibre",)),), {"aire": (0.5, 1, 2, 4, 8)}, {}, _etendard, lambda n, c, d, v, m: f"{'grand ' if d['aire'] > 3 else ''}etendard {n('toile')}"),
]

FIBRE = {"matieres": ("famille:fibre",)}
PRINCIPES = {
    "la_pointe_qui_entre": ("Un bâton pointu entre là où un bâton rond rebondit", {"chasser": 0.05}, {}),
    "le_fil_qui_coupe": ("Un bord mince ouvre la chair", {"chasser": 0.05, "forger": 0.02}, {}),
    "le_poids_au_bout_du_bras": ("Plus la tête est lourde, plus le coup sonne", {"forger": 0.02, "se_battre": 0.02}, {}),
    "la_pointe_qui_vole": ("Un trait léger va plus loin que la main", {"chasser": 0.04}, {}),
    "la_pierre_qui_tourne": ("Une pierre au bout d'une corde part plus vite que du bras", {"elever": 0.01, "corder": 0.005}, FIBRE),
    "le_bois_qui_se_detend": ("Une branche pliée fouette quand on la lâche", {"chasser": 0.006, "charpenter": 0.004}, {"matieres": ("famille:bois,ressort>400",)}),
    "le_ressort_que_l_on_retient": ("Un piège tendu attend tout seul", {"chasser": 0.002, "charpenter": 0.001}, {"caps": {"precision": 1}}),
    "la_corde_tordue_qui_revient": ("Une corde tordue se déroule et frappe", {"corder": 0.002, "charpenter": 0.001}, {"matieres": ("famille:fibre,ressort>500",), "caps": {"assemblage": 2}}),
    "le_poids_qui_tombe": ("La perche du puits remonte seule quand son poids tombe", {"macon": 0.002, "charpenter": 0.002, "cultiver": 0.0005}, {"caps": {"assemblage": 1}}),
    "le_tronc_qui_cogne": ("Un tronc balancé à plusieurs enfonce une porte", {"assieger": 0.05, "charpenter": 0.001}, {}),
    "monter_plus_haut_que_le_mur": ("Qui est plus haut que le mur est déjà dedans", {"assieger": 0.05}, {}),
    "la_planche_qui_arrete": ("Le trait reste planté dans la planche", {"se_battre": 0.05, "chasser": 0.003}, {}),
    "la_peau_dure": ("Le cuir épais sauve celui qui le porte", {"se_battre": 0.03, "tanner": 0.003}, {}),
    "les_chariots_en_cercle": ("Les cavaliers tournent autour des chariots et n'entrent pas", {"se_battre": 0.004, "elever": 0.001}, {"caps": {"assemblage": 1}}),
    "la_masse_qui_ne_bouge_pas": ("Derrière le mur, on dort", {"macon": 0.02, "charpenter": 0.01, "cultiver": 0.002}, {}),
    "le_trou_qui_arrete": ("Personne ne court dans un fossé", {"cultiver": 0.01, "miner": 0.01}, {}),
    "la_terre_qui_avale": ("La pierre lancée s'enterre dans le talus sans rien casser", {"assieger": 0.02}, {}),
    "le_pied_qui_porte": ("Celui qui a de bonnes semelles arrive", {"se_battre": 0.05, "chasser": 0.03}, {}),
    "la_bete_qui_accepte_un_homme": ("Un enfant monte sur la bête, et elle marche", {"elever": 0.003}, {}),
    "la_roue_qui_suit_la_bete": ("Ce qui roule pèse moins à tirer", {"charpenter": 0.001, "potier": 0.0005}, {"caps": {"assemblage": 1}}),
    "la_coque_qui_flotte": ("Le creux porte plus que le plein", {"pecher": 0.02, "naviguer": 0.05}, {}),
    "le_vent_qui_pousse_la_toile": ("La toile tendue tire la barque", {"naviguer": 0.01, "pecher": 0.002}, FIBRE),
    "la_peau_tendue_qui_gronde": ("Une peau sèche et tendue gronde sous la main", {"tanner": 0.01, "jouer_de_la_musique": 0.02}, {}),
    "le_souffle_qui_porte": ("Une corne percée crie plus loin qu'un homme", {"elever": 0.005, "jouer_de_la_musique": 0.02}, {}),
    "la_couleur_que_l_on_suit": ("On se range derrière la couleur", {"teindre": 0.01, "se_battre": 0.005}, FIBRE),
}

# --- CE QUE CA VAUT, contre CET ennemi --------------------------------------------------------------------
ENNEMI = {"armure": 0.3, "cavaliers": 0.1, "mur": "calcaire", "mur_ep": 2.0, "mur_h": 6.0, "terrain": "plaine", "pluie": 0.3, "chaud": 0.4, "prix_homme": 1500.0, "bruit_connu": 0.3, "perce": 1.2, "coup": 40.0}
VUE = {"plaine": 260, "steppe": 300, "colline": 160, "montagne": 120, "jungle": 35, "ile": 180, "foret": 60, "desert": 300}
ROULE = {"plaine": 1, "steppe": 1, "colline": 0.6, "montagne": 0.12, "jungle": 0.1, "ile": 0.4, "foret": 0.3, "desert": 0.6}


def _c(ctx, k):
    return ctx.get(k, ENNEMI[k])


def _entre(perce, armure):
    """Part des coups qui passent."""
    return 1 / (1 + (max(armure, 0.02) / max(perce, 1e-6)) ** 3)


def _par_homme(m, ctx):
    """Ce que coute un combattant pour un an : l'objet use, l'homme risque, les jours appris."""
    n = max(1, m["equipe"])
    return (m["cout"] / max(0.5, m["vie"]) + m.get("prix_bete", 0) / 8 + m.get("fourrage", 0) * 20) / n + 0.12 * _c(ctx, "prix_homme") + m["apprentissage"] * (0.1 if m.get("geste") in ctx.get("sait", ()) and "geste" in m else 1)


def _pl(m, ctx):
    return 1 - _c(ctx, "pluie") * (1 - m["pluie"])


def _climat(m, ctx):
    r = _c(ctx, "pluie")
    return m.get("humide", 1.0) if r > 0.6 else m.get("sec", 1.0) if r < 0.15 else 1.0


def tuer_au_loin(m, ctx):
    if m.get("portee", 0) < 12 or "arret" not in m:
        return 0.0
    return 1000 * m["cadence"] / m["equipe"] * (min(m["portee"], VUE[_c(ctx, "terrain")]) / 100) ** 0.7 * _entre(m["perce"], _c(ctx, "armure")) * min(1, m["arret"] / 70) * (1 + 0.5 * m["zone"]) * _pl(m, ctx) / _par_homme(m, ctx)


def percer_l_armure(m, ctx):
    if "perce" not in m or m["equipe"] > 3:
        return 0.0
    return 1000 * _entre(m["perce"], max(1.0, _c(ctx, "armure"))) * m["cadence"] ** 0.5 * (1 + 0.3 * m.get("allonge", 0) + min(1.5, m["portee"] / 100)) * _pl(m, ctx) / _par_homme(m, ctx)


def arreter_les_cavaliers(m, ctx):
    if "allonge" in m:
        effet = max(0, m["allonge"] - 1.5) * 0.45 * (0.5 + 0.12 * m.get("rang", 1))
    elif m.get("mobile"):
        effet = 2.2 * ROULE[_c(ctx, "terrain")] * min(1, m["hauteur"] / 2)
    else:  # un obstacle qui reste la : il ne garde qu'un endroit
        effet = 0.7 * m.get("barre", 0) * m.get("obstacle", min(1, m.get("hauteur", 0) / 2))
    return 1000 * effet * _c(ctx, "cavaliers") / _par_homme(m, ctx)


def rompre_une_ligne(m, ctx):
    roule = ROULE[_c(ctx, "terrain")]
    if m.get("bete"):
        effet = 0.5 * _entre(m["pare"], _c(ctx, "perce")) * roule
    elif "choc" in m:
        effet = (1.6 * m["choc"] ** 0.6 + 0.8 * m["peur"] * (1 - _c(ctx, "bruit_connu"))) * (roule if m["equipe"] < 3 or m.get("plat") else roule ** 0.4) * (roule if m.get("plat") else 1) * _climat(m, ctx)
    elif "couvre" in m:
        effet = 0.6 * m["couvre"] * _entre(m["pare"], _c(ctx, "perce") * 0.6)
    elif "perce" in m and m["portee"] < 60:
        effet = _entre(m["perce"], _c(ctx, "armure")) * min(1.2, m["arret"] / 80) * (0.6 + 0.12 * m.get("allonge", 0) * (1 if roule > 0.3 else 0))
    else:
        return 0.0
    return 1000 * effet / _par_homme(m, ctx)


def tenir_un_mur(m, ctx):
    """Un mur se juge au metre : ce qu'il avale contre le coup de l'ennemi, sa hauteur, et son prix."""
    if "tient" in m:
        effet = (1 - math.exp(-m["tient"] / max(1.0, _c(ctx, "coup")) / 60)) * min(1, m["hauteur"] / 7) * (0.5 + 0.8 * m["croise"]) * _pl(m, ctx) * (1 - 0.35 * m.get("flambe", 0))
        return 3000 * effet / (60 + m["cout"] / m["vie"] ** 0.35)
    if "obstacle" in m:
        return 900 * m["obstacle"] / (60 + m["cout"] / m["vie"] ** 0.35) * (0.3 if _c(ctx, "terrain") == "montagne" else 1)
    return 0.6 * tuer_au_loin(m, ctx)


def briser_un_mur(m, ctx):
    """L'inverse des jours de siege, du sang, du transport et des bras."""
    h, r = _c(ctx, "mur_h"), ROULE[_c(ctx, "terrain")]
    if "passe" in m:
        if m["hauteur"] < h + 0.5:
            return 0.0
        return 400 * (r if m["passe"] > 10 else 1) / ((6 + m["cout"] / 300) * (1 + 12 * m["danger"]) * (1 + m["equipe"] / 80))
    if m["mur"] <= 0:
        return 0.0
    tient = 100 * ctx.get("mur_avale", AVALE.get(_c(ctx, "mur"), 1.0)) * _c(ctx, "mur_ep") ** 1.3 * h
    jours = 4 + tient * 4 / (m["mur"] * (0.7 if m.get("contact") else 0.15) * m["cadence"] * 60 * (3 if m.get("contact") else 5)) + m["cout"] / 400
    return 400 * _pl(m, ctx) / (jours * (1 + 10 * m["danger"]) * (1 + m["poids"] / 20000 / max(0.15, r)) * (1 + m["equipe"] / 120))


def tirer_en_marche(m, ctx):
    r = ROULE[_c(ctx, "terrain")]
    if "allure" in m:
        return 0.0 if m.get("mer") else 1000 * m["allure"] * (0.4 + 0.6 * m.get("tenue", 0.8)) * r * (r if m.get("plat") else _climat(m, ctx)) / _par_homme(m, ctx)
    return 0.0 if m.get("longueur", 1.0) > 1.45 or m["equipe"] > 1 else tuer_au_loin(m, ctx)


def couler_un_navire(m, ctx):
    if m.get("mer"):
        effet = (min(2.0, m["eperon"] / 200) * m["allure"] * 2 + 0.03 * m["soldats"] * (0.5 + 0.3 * m["bord"])) * (1 if _c(ctx, "terrain") != "ile" else 0.4 + 0.6 * m["houle"])
        return 3e5 * effet / (m["cout"] / m["vie"] * 4 + m["equipe"] * 0.12 * _c(ctx, "prix_homme") + 2000)
    return 20 * min(1.5, m["mur"] / 20) * m.get("cadence", 0) / (1 + m["poids"] / 3000) * _pl(m, ctx)


def effrayer(m, ctx):
    return 1000 * (1 - _c(ctx, "bruit_connu")) * (m.get("peur", 0) + 0.5 * m["bruit"] ** 3) / _par_homme(m, ctx)


def signaler(m, ctx):
    t = _c(ctx, "terrain")
    loin = max(m.get("entendu", 0) * (0.6 if t in ("jungle", "montagne") else 1), min(m.get("vu", 0), VUE[t] * 6))
    return (loin / 100) ** 0.6 * m.get("mots", 0) * _pl(m, ctx) * 100 / (20 + m["cout"] / m["vie"] + m["poids"])


def feter(m, ctx):
    return 60 * (m["bruit"] ** 2 + m.get("eclat", 0)) * _pl(m, ctx) / (20 + m["cout"] / m["vie"])


def se_vetir(m, ctx):
    """Ce que l'on porte sur soi, en plus du bouclier. Celui qui vaut cher (un cavalier, un chef) paie plus."""
    if "pare" not in m or "couvre" not in m or m.get("bete"):
        return 0.0
    peine = 1 + 0.6 * m.get("gene", 0) + 1.2 * m.get("chaud", 0) * _c(ctx, "chaud") ** 2
    return 100 * max(0.0, 0.3 * m["couvre"] * _entre(m["pare"], _c(ctx, "perce")) / peine - 0.5 * m["cout"] / m["vie"] / _c(ctx, "prix_homme"))


def se_proteger(m, ctx):
    if "pare" not in m or "couvre" not in m or m.get("bete"):
        return 0.0
    peine = 1 + m.get("gene", 0) + 1.6 * m.get("chaud", 0) * _c(ctx, "chaud") ** 2
    return 100 * max(0.0, 0.3 * m["couvre"] * _entre(m["pare"], _c(ctx, "perce")) * _pl(m, ctx) / peine - m["cout"] / m["vie"] / _c(ctx, "prix_homme"))


def marcher(m, ctx):
    if m.get("mer") or "vitesse" not in m:
        return 0.0
    r = ROULE[_c(ctx, "terrain")]
    k = 1 if m.get("allure", 0.1) < 0.15 and not m.get("plat") else (r if m.get("plat") else 0.3 + 0.7 * r) * (0.4 + 0.6 * _climat(m, ctx))
    return 40 * m["vitesse"] * k * (0.5 + m.get("charge", 0) / m["equipe"] / 100) / _par_homme(m, ctx)


def marcher_en_mer(m, ctx):
    return m["vitesse"] * m["charge"] ** 0.5 * (0.4 + 0.6 * m["houle"]) * (0.6 + 0.4 * m.get("vent_debout", 1)) / (m["cout"] / m["vie"] * 0.1 + m["equipe"] * 20) if m.get("mer") else 0.0


def _besoin(cle, base):
    """Le souci d'un peuple : la societe peut poser etat[cle] (0..1) ; sinon une valeur de fond."""
    def f(p, monde=None):
        e = getattr(p, "etat", None)
        v = e.get(cle) if isinstance(e, dict) else getattr(e, cle, None)
        return base if v is None else float(v)
    return f


FONCTIONS = {f.__name__: (f, _besoin(k, b)) for f, k, b in (
    (tuer_au_loin, "menace", 0.3), (percer_l_armure, "menace", 0.15), (arreter_les_cavaliers, "menace_cavaliers", 0.1), (rompre_une_ligne, "menace", 0.25), (tenir_un_mur, "menace", 0.25), (briser_un_mur, "conquete", 0.1),
    (tirer_en_marche, "conquete", 0.1), (couler_un_navire, "menace_mer", 0.05), (effrayer, "menace", 0.05), (signaler, "menace", 0.05), (feter, "surplus", 0.1), (se_proteger, "menace", 0.3), (se_vetir, "menace", 0.2), (marcher, "conquete", 0.15),
    (marcher_en_mer, "commerce_mer", 0.1))}


def societe(m):
    """CE QUE L'OBJET FAIT A LA SOCIETE, en nombres : un autre module en tire qui commande."""
    n = max(1, m["equipe"])
    return {"prix_par_homme": (m["cout"] + m.get("prix_bete", 0)) / n, "jours_pour_apprendre": m["apprentissage"], "gens_par_piece": n, "atelier": m["echelle"], "convoi_kg_par_homme": m["convoi"], "fourrage_kg_jour": m.get("fourrage", 0)}
