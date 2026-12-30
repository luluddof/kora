"""L'ECRAN DES SAVOIRS quand l'arbre pousse tout seul (arbre.py ; 2026-12-29) : il prend la place de render_tech dans le meme onglet.

De gauche a droite, une seule phrase :
  A QUOI ILS S'APPLIQUENT   une rangee par metier, haute comme sa part des efforts ; sa flamme l'encourage (le seul ordre de l'ecran)
  CE QUI EN EST NE       le temps va vers la droite ; une branche = une facon de faire, epaisse comme la part des gens qui la suivent ;
                         un losange pose dessus = un nouveau moyen ; une encoche = un geste refait meilleur (ses generations) ;
                         un pointille bleu-vert = une idee prise a un autre metier
  CE QUE CA CHANGE       l'effet d'aujourd'hui dans le jeu
En bas, ce qui approche et ce que d'autres font mieux ; ou la fiche de l'invention cliquee ; ou ce qui donne un savoir que le jeu demande.

L'ARBRE D'UN AUTRE PEUPLE (ui["arbre_de"], ouvert de sa fiche, render_peuples) est le meme ecran, a lire : pas de flamme, son jeton et son nom
dans le titre, en bas ce qui le distingue de vous ; deux boutons (sa fiche, votre arbre), Echap revient a sa fiche.

Tout vient de arbre_lu (lire, detail, horizon, ailleurs, ecarts, ancien) : ici, aucune regle du jeu, seulement des places et des traits.
Trois etages, gardes chacun tant que rien ne change : monde (ou sont les rangees et les branches), _pose (les points et les noms a un zoom :
deux noms ne se touchent jamais, celui qui n'a pas la place se lit au survol), puis les surfaces (la toile, le bas, la page).
"""
from __future__ import annotations

import dataclasses
import math

import pygame
import pygame.gfxdraw

from src.kora import arbre, arbre_lu, diplo, fenetres, francais, layout, noms, render_numbers, render_peuples, theme
from src.kora.gestes import USAGES
from src.kora.layout import HUD_HEIGHT, clamp_cam, page_layout
from src.kora.look import country_color
from src.kora.theme import C, _gradient_card, _lerp

# --- les mesures -----------------------------------------------------------------------------------------------------------
TETE = 46  # le titre et la phrase de la direction
AXE = 36  # les titres des trois colonnes, les annees
LEGENDE = 24
BAS = 168  # la fiche
RANG = 20  # une rangee que personne ne fait
DEBUT = 40  # la place de ce qu'ils savaient au premier jour
PX_AN = 56  # une annee, au moins (au-dela, la toile deborde : on la glisse)
ZOOM_MAX = 4.0

# --- les couleurs : une par ROLE, jamais une par metier (quatorze couleurs ne se lisent pas ; la rangee dit le metier) ------
FOND = (21, 17, 13)
VIF = (52, 38, 24)  # le fond d'une rangee ou l'on s'applique beaucoup
TRAIT = {"reine": C.ocre_jaune, "vive": (168, 128, 72), "essai": (134, 116, 96), "abandonnee": (92, 74, 59)}
NOM = {"reine": C.os, "vive": C.lin, "essai": C.cendre, "abandonnee": (140, 124, 108)}
CROISE = C.savoir
MOT_ETAT = {"reine": "la façon principale", "vive": "on s'en sert", "essai": "un essai", "abandonnee": "abandonnée"}
BAS_FOND = (34, 26, 20)

_GARDE: dict = {}


def forget() -> None:
    _GARDE.clear()


# ----------------------------------------------------------------------------------------------------------------------------
# LES PLACES (sans rien dessiner)
# ----------------------------------------------------------------------------------------------------------------------------


def cadre(width: int, height: int, rail: int = 70, aside: int = 0) -> dict:
    """La fenetre, la meme boite que l'ancien ecran (layout.tech_panel_frame)."""
    bw, bh = max(640, width - rail - 16), max(440, height - HUD_HEIGHT - 14)
    bx, by = width - rail - bw - 8, HUD_HEIGHT + 6
    bas = min(BAS, max(118, bh // 4))
    bas_y = by + bh - 12 - bas
    haut = by + 8 + TETE + AXE
    w_g, w_d = max(232, min(292, int(bw * 0.2))), max(140, min(214, int(bw * 0.145)))
    x0, vh = bx + 10 + aside, bas_y - LEGENDE - haut
    view = (x0 + w_g, haut, bw - 20 - aside - w_g - w_d, vh)
    return {
        "box": (bx, by, bw, bh), "view": view, "gauche": (x0, haut, w_g, vh), "droite": (view[0] + view[2], haut, w_d, vh),
        "axe": (x0, haut - AXE, bw - 20 - aside, AXE), "tete": (bx + 20, by + 8, bw - 40, TETE), "legende": (x0, haut + vh, bw - 20 - aside, LEGENDE),
        "detail": (bx + 14, bas_y, bw - 28, bas), "aside": (bx + 10, haut - AXE, aside - 10, vh + AXE) if aside > 0 else None,
    }


PIED = 3  # le vide sous la derniere rangee : ses noms ne touchent pas le cadre


def monde(vue, vw: int, vh: int) -> dict:
    """Ou sont les rangees, les branches et les inventions, au zoom 1 (l'arbre tient alors en hauteur, et en largeur tant que PX_AN le permet)."""
    hit = _GARDE.get("monde")
    if hit is not None and hit["vue"] is vue and hit["pour"] == (vw, vh):
        return hit
    lot = vue.noeuds
    # LES RANGEES : hautes comme leur part des efforts.
    mini = min(RANG, 0.6 * vh / max(1, len(vue.metiers)))
    tout = sum(m.part for m in vue.metiers) or 1.0
    rangs, y = {}, 0.0
    for m in vue.metiers:
        h = mini + (vh - PIED - mini * len(vue.metiers)) * m.part / tout + PIED * (m is vue.metiers[-1])
        rangs[m.id] = (y, h)
        y += h
    # LE TEMPS : du premier jour a la fin de la saison en cours (l'echelle ne bouge que quatre fois par an).
    nes = [n.quand for n in lot.values() if n.quand > 0]
    jour = max([vue.jour] + nes)
    t0 = min(nes + [jour])
    fin = max(t0 + 1.0, math.ceil(4.0 * (jour + 0.03 * (jour - t0))) / 4.0)
    large = max(vw, DEBUT + (fin - t0) * PX_AN + 12)
    pas = (large - DEBUT - 12) / (fin - t0)

    def x_de(t: float) -> float:
        return 15.0 if t <= 0 else DEBUT + (t - t0) * pas

    # LES BRANCHES : chaque facon de faire a sa ligne, pres de celle dont elle sort ; une ligne finie se reprend.
    lignes: dict = {}  # n -> (metier, ligne)
    places: dict = {}
    porte: dict = {}  # un moyen -> la branche ou il est pose
    suite: dict = {}  # une branche morte -> depuis quand elle porte un moyen DONT ON SE SERT ENCORE : de la, elle va jusqu'a aujourd'hui
    coches: list = []  # les generations : [(x, y, l'invention, Refait)]
    for m in vue.metiers:
        libre: dict = {}
        fil = sorted((lot[n] for n in m.noeuds if lot[n].genre == "filiere"), key=lambda n: (n.quand, n.n))
        ici = [(n, _porteur(lot, fil, n, n.quand or t0)) for n in (lot[k] for k in m.noeuds if lot[k].genre != "filiere")]
        for n, h in ici:
            if h is not None and h.fin and n.etat in ("vive", "essai"):
                suite[h.n] = min(suite.get(h.n, 1e9), n.quand)
        for n in fil:
            pere = lignes.get(n.parent)
            pres = pere[1] if pere is not None and pere[0] == m.id else 0
            for k in sorted(range(-9, 10), key=lambda k: (abs(k - pres), abs(k), k)):
                if libre.get(k, -1.0) <= n.quand:
                    break
            libre[k] = n.fin + 0.02 * (fin - t0) if n.fin and n.n not in suite else 1e9
            lignes[n.n] = (m.id, k)
        rang = sorted(libre)
        ry, rh = rangs[m.id]
        rh -= 5 if m is vue.metiers[-1] else 0  # la derniere ligne ne touche pas le cadre
        for n in fil:
            places[n.n] = (x_de(n.quand), ry + rh * (rang.index(lignes[n.n][1]) + 0.5) / len(rang))
        for n, h in ici:
            porte[n.n] = h.n if h is not None else 0
            places[n.n] = (x_de(n.quand), places[h.n][1] if h is not None else ry + rh / 2)
            lignes[n.n] = (m.id, lignes[h.n][1] if h is not None else 0)
        for n in (lot[k] for k in m.noeuds):
            for g in n.refaits:
                h = _porteur(lot, fil, n, g.quand or t0)
                if h is not None:
                    coches.append((x_de(g.quand), places[h.n][1], n.n, h.n, g))
    par_ligne = {m.id: rangs[m.id][1] / max(1, len({lignes[n][1] for n in m.noeuds})) for m in vue.metiers}
    hit = {
        "vue": vue, "pour": (vw, vh), "size": (large, vh), "etire": True, "zoom_max": ZOOM_MAX, "rangs": rangs, "places": places, "lignes": lignes,
        "ecart": par_ligne, "t0": t0, "fin": fin, "x_de": x_de, "jour": jour, "x_jour": x_de(jour), "nodes": {}, "noeuds": lot, "coches": coches, "porte": porte, "suite": suite,
    }
    _GARDE["monde"] = hit
    return hit


def _porteur(lot: dict, fil: list, n, t: float):
    """LA BRANCHE OU SE POSE un nouveau moyen, ou un geste refait : celle qui s'en sert ; morte ce jour-la, celle que l'on suivait alors."""
    h, vus = n, set()
    while h is not None and h.genre != "filiere" and h.n not in vus:
        vus.add(h.n)
        h = lot.get(h.parent)
    vivante = n.etat in ("vive", "essai")
    if vivante and h is not None and h.genre == "filiere" and h.fin:
        # On s'en sert encore, et sa branche est morte : une branche vivante qui etait deja la, s'il y en a une (le deuxieme joueur neuf,
        # 2026-12-29 : « le dessin dit mort, le texte dit : 100 % du metier s'en sert »).
        h = max((f for f in fil if f.quand <= t and not f.fin), key=lambda f: (f.etat == "reine", f.part, -f.n), default=h)
    if h is None or h.genre != "filiere" or h.metier != n.metier or h.quand > t or h.fin and h.fin < t:
        h = max((f for f in fil if f.quand <= t and (not f.fin or f.fin >= t)), key=lambda f: (f.etat == "reine", f.fin or 1e9, f.quand), default=None)
    return h


def zy(z: float) -> float:
    """Le zoom en hauteur : jamais moins que toute la hauteur de la vue (de loin, seul le temps se resserre)."""
    return max(1.0, z)


def _polices() -> dict:
    return {"reine": theme.font("mini_gras"), "vive": theme.font("mini"), "essai": theme.font_file("sans", 14), "abandonnee": theme.font_file("sans-italic", 14)}


def _rayon(nd, ecart: float, z: float) -> float:
    r = {"reine": 6.5, "vive": 5.0, "essai": 3.6, "abandonnee": 3.6}[nd.etat] * min(1.35, zy(z) ** 0.4)
    return max(2.6, min(r, 0.5 * ecart * zy(z) + 1.5))


def _touche(a, b, air: float = 0.0) -> bool:
    return a[0] < b[0] + b[2] + air and b[0] < a[0] + a[2] + air and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def _autour(x: float, y: float, r: float, w: int, h: int) -> tuple:
    """LES PLACES D'UN NOM QUI TOUCHE SON POINT (le joueur neuf, 2026-12-29 : « des noms poses loin de leur point ») : apres lui, au-dessus,
    au-dessous, puis avant lui."""
    return ((x + r + 4, y - h / 2), (x - 3, y - r - h), (x - 3, y + r + 1), (x - r - 4 - w, y - h / 2), (x + 3 - w, y - r - h), (x + 3 - w, y + r + 1))


def _plus_loin(w: int, r: float, h: int, x: float, y: float, fin: float, rang: tuple, gene) -> tuple | None:
    """LA FACON PRINCIPALE SE NOMME AVANT TOUT LE RESTE : s'il n'y a pas de place a cote de son point, plus loin SUR SA BRANCHE (c'est elle qui
    la relie a son nom), dans un vide. None : nulle part. gene(rc, vide) : le bout droit de ce qui prend la place, ou None."""
    ly = min(max(y - h / 2, rang[0] + 1), rang[0] + rang[1] - h - 1)
    for vide in (18, 6) if h <= rang[1] - 1 and abs(ly + h / 2 - y) <= 4 else ():
        lx = x + r + 4
        while lx + w <= fin:
            bout_ = gene((lx, ly, w, h), vide)
            if bout_ is None:
                return (lx, ly, w, h)
            lx = max(lx + 1, bout_ + vide)
    return None


_TROP = {"abandonnee": (1, 2, 3, 4, 5), "essai": (1, 2, 4, 5)}  # les noms de ce qui compte peu : a leur droite, ou au survol (de pres, partout)


MUET = 2.0  # un point sans nom : un grain sur sa branche, pour que l'on voie d'abord ce qui se lit


PRES = 1.5  # le zoom d'ou se voient les petites choses (les moyens que l'on a laisses, les generations d'une branche morte)


def _combien(z: float) -> int:
    """LEGER DE LOIN (l'auteur : « on dirait un site couvert de pub ») : les moyens nommes dans une rangee, ceux qui changent le plus le
    metier ; davantage a mesure que l'on s'approche."""
    return 3 if z < 1.3 else 6 if z < 2.0 else 99


def _cache(nd, z: float) -> bool:
    """De loin, un moyen que l'on a laisse ne se montre pas : c'est une branche morte qui dit l'impasse. Il revient de pres, ou avec l'histoire
    de ce que l'on choisit."""
    # Sauf ce que l'on vient de perdre, un an durant : « Cavalerie » s'effacait le jour ou on la laissait, et il fallait trois crans de molette pour en
    # retrouver le losange, sans nom (le onzieme joueur neuf, 2026-12-30).
    return nd.genre != "filiere" and nd.etat == "abandonnee" and z < PRES and not nd.perdue


def _discret(nd, z: float) -> bool:
    """DE LOIN, CE QUI SERT D'ABORD (le joueur neuf devant 84 inventions, 2026-12-29 : « une trentaine de points sans nom ») : une branche morte,
    un essai ne se montrent que s'ils ont la place de dire leur nom. De pres, tout."""
    return z < PRES and nd.etat in ("essai", "abandonnee")


def _apport(vue, nd) -> int:
    """Ce qu'un moyen change dans son propre metier (en %), pour savoir lesquels nommer d'abord."""
    metier = next(m.nom for m in vue.metiers if m.id == nd.metier)
    return max((abs(v) for m, v in nd.effet if m == metier), default=0)


def _encoche(x: float, y: float, g) -> tuple:
    """La place d'une generation sur sa branche : un trait, ou le fanion d'un metier qui nait."""
    return (x - 2, y - 17, 15, 23) if g.trait == MAITRES else (x - 2, y - 5, 5, 11)


def _pose(mo: dict, z: float) -> dict:
    """LES POINTS ET LES NOMS a ce zoom, en pixels de la toile. Les points d'une branche s'ecartent ; un nom ne se pose que s'il n'en touche
    aucun autre, ni un point (les plus suivis d'abord)."""
    garde = mo.setdefault("poses", {})
    hit = garde.get(z)
    if hit is not None:
        return hit
    lot, vue, kx, ky = mo["noeuds"], mo["vue"], z, zy(z)
    points: dict = {}
    par_ligne: dict = {}
    caches = {n for n in lot if _cache(lot[n], z)}  # ce que ce zoom ne montre pas
    noyes: set = set()  # leur branche se voit, leur point est sous le nom d'une facon principale
    # Une branche morte qui porte un moyen dont on se sert encore reste : il ne flotte pas dans le vide.
    portent = {mo["porte"].get(n) for n, nd in lot.items() if nd.genre != "filiere" and nd.etat == "vive"}
    attend = {n for n in lot if n not in caches and n not in portent and _discret(lot[n], z)}  # n'a pas encore trouve la place de son nom
    for n, (x, y) in mo["places"].items():
        if n not in caches:
            par_ligne.setdefault((*mo["lignes"][n], round(y, 1)), []).append(n)
        points[n] = [x * kx, y * ky, _rayon(lot[n], mo["ecart"][lot[n].metier], z)]
    bord = max(mo["x_jour"], mo["x_de"](mo["jour"])) * kx + 3
    for ns in par_ligne.values():
        ns.sort(key=lambda n: (lot[n].quand, n))
        for a, b in zip(ns, ns[1:]):
            points[b][0] = max(points[b][0], points[a][0] + points[a][2] + points[b][2] + 2)
        if points[ns[-1]][0] > bord:  # rien ne depasse aujourd'hui : la file recule
            points[ns[-1]][0] = bord
            for a, b in zip(reversed(ns[:-1]), reversed(ns)):
                points[a][0] = min(points[a][0], points[b][0] - points[a][2] - points[b][2] - 2)
    noms: dict = {}
    metiers: list = []  # les metiers qui naissent, nommes : [(rectangle, mot, l'invention)]
    polices = _polices()
    w_max = mo["size"][0] * kx
    neuve = d.n if (d := arbre_lu.derniere(vue)) is not None else 0  # celle que la barre du haut nomme (le joueur neuf : « elle n'est pas dessinee »)
    muet, muets = MUET * min(1.35, zy(z) ** 0.4), set()  # les points sans nom, a ce zoom
    # Les encoches des generations : apres le depart de leur branche, avant aujourd'hui.
    posees = {(n, g.n): h for _x, _y, n, h, g in mo["coches"]}
    coches = [(min(max(x * kx, points[h][0] + points[h][2] + 4), bord), y * ky, n, g) for x, y, n, h, g in mo["coches"] if z >= PRES or lot[n].etat != "abandonnee"]
    for m in vue.metiers:
        ry, rh = (v * ky for v in mo["rangs"][m.id])
        rh -= PIED * (m is vue.metiers[-1])
        # TOUT POINT EST D'ABORD UN GRAIN ; il ne prend sa taille que s'il a trouve la place de son nom (la facon principale, toujours).
        grands = {n for n in m.noeuds if lot[n].etat == "reine" and lot[n].genre == "filiere"}
        # Un point au bord de la rangee voisine deborde un peu ici.
        voisins = [(px - r, py - r, 2 * r, 2 * r) for n, (px, py, r) in points.items() if lot[n].metier != m.id and ry < py + r and py - r < ry + rh and n not in caches and n not in attend]
        ici = [n for n in m.noeuds if n not in caches and n not in attend]
        # Un fanion depasse sur la rangee d'au-dessus : lui aussi prend sa place (joue dans l'exe, 2026-12-29 : un nom coupe par un fanion).
        encoches = [(_encoche(x, y, g), g) for x, y, n, g in coches if lot[n].metier == m.id or g.trait == MAITRES]
        ligne = {n: (points[n][1], points[n][0], (mo["x_de"](lot[n].fin) if lot[n].fin and n not in mo["suite"] else mo["x_jour"]) * kx) for n in m.noeuds if lot[n].genre == "filiere"}
        lignes_y = [q for n, q in ligne.items() if n not in attend]
        ecrits: list = []

        def rond(n: int) -> tuple:
            px, py, r = points[n]
            r = r + 1 if n in grands else muet + 1
            return (px - r, py - r, 2 * r, 2 * r)

        def genent(rc, n: int, vide: float = 3.0, reine: bool = False, serre: bool = False):
            """Le bout droit de ce qui prend cette place (None : elle est libre). Un point nomme juste avant ce nom le prendrait pour le sien.
            serre : en dernier recours, le nom passe sur les grains des petits moyens et sur un fanion (ils reviennent de pres) ; 2 : sur le point sans
            nom d'une autre branche aussi (nee pres du bord droit, la facon principale restait sans nom : le neuvieme joueur neuf)."""
            out = [o[0] + o[2] for o in ecrits + voisins if _touche(rc, o, max(vide, 4.0))]
            for k in ici:
                o = rond(k)
                if serre and k not in grands and (serre == 2 or lot[k].genre != "filiere" or not _touche(rc, (o[0], o[1] + 2, o[2], o[3] - 4))):
                    continue
                if k != n and _touche(rc, o, max(vide, 11.0) if k in grands and o[0] < rc[0] else vide):
                    out.append(o[0] + o[2])
            # De loin, le nom de la facon principale passe sur les petites encoches ; jamais sur un metier qui nait.
            out += [o[0] + o[2] for o, g in encoches if (g.trait == MAITRES or not reine) and not serre and _touche(rc, o, min(vide, 3.0))]
            return max(out, default=None)

        def barre(rc, y: float) -> bool:
            """Ce nom serait a cheval sur une autre branche."""
            return any(rc[1] + 1 < b < rc[1] + rc[3] - 1 and abs(b - y) > 1 and x0 < rc[0] + rc[2] and rc[0] < x1 for b, x0, x1 in lignes_y)

        force = {"reine": 3000, "vive": 2000, "essai": 1000, "abandonnee": 0}
        # La mere de ce que l'on fait surtout passe avant les autres branches mortes : sans elle, « Javelot à crochet » flottait sans origine (le
        # neuvieme joueur neuf).
        meres = {lot[n].parent for n in m.noeuds if lot[n].etat == "reine"}
        rang = sorted(m.noeuds, key=lambda n: (-force[lot[n].etat] - 500 * (n in meres) - 400 * (lot[n].genre == "filiere") - min(399, _apport(vue, lot[n])) - 9000 * (n == neuve) - 1900 * lot[n].perdue, -n))  # neuve d'abord : la facon principale, elle, trouve sa place tout le long de sa branche
        reste = _combien(z)
        for n in rang:
            nd, (x, y, r) = lot[n], points[n]
            if nd.genre != "filiere" and n != neuve and not nd.perdue and (nd.etat == "abandonnee" or reste <= 0 or z < PRES and nd.etat == "essai" and nd.part < 0.02):
                continue
            f, reine = polices[nd.etat], n in grands
            w, h = f.size(nd.nom)[0], f.get_height() - 3
            if h > rh - 1 or any(_touche((x - r, y - r, 2 * r + 7, 2 * r), o, 2) for o in ecrits):
                continue  # a sa taille, il toucherait un nom deja ecrit
            if n in attend and (any(_touche((x - r, y - r, 2 * r, 2 * r), o, 2) for o in noms.values()) or n in ligne and any(o[1] < y < o[1] + o[3] and _touche((x, o[1], ligne[n][2] - x, o[3]), o) for o in noms.values())):
                continue  # il passerait sur un nom de ce qui sert encore
            choix = []
            for serre in (0, 1, 2) if reine else (0, 1) if n == neuve else (0,):
                for k, (lx, ly) in enumerate(_autour(x, y, r, w, h)):
                    ly = min(max(ly, ry + 1), ry + rh - h - 1)
                    rc = (lx, ly, w, h)
                    if (z < PRES and n != neuve and k in _TROP.get(nd.etat, ())) or lx < 2 or lx + w > w_max - 2 or _touche(rc, (x - r, y - r, 2 * r, 2 * r)) or genent(rc, n, reine=reine, serre=serre) is not None:
                        continue
                    if (croise := barre(rc, y)) and not reine and n != neuve:
                        continue
                    choix.append((9 * croise + 0.5 * k + (3 if k >= 3 else 0), k, rc))
                if not choix and (reine or n == neuve and n in ligne) and (loin := _plus_loin(w, r, h, x, y, w_max - 2, (ry, rh), lambda rc, vide: genent(rc, n, vide, True, serre))):
                    choix.append((0, 0, loin))
                if choix:
                    break
            if choix:
                noms[n] = min(choix)[2]
                sous_ = {k for k in ici if k != n and k not in grands and lot[k].genre != "filiere" and _touche(noms[n], rond(k), 1.0)}
                caches |= sous_
                noyes |= {k for k in ici if k != n and k not in grands and _touche(noms[n], rond(k), 1.0)}
                ici = [k for k in ici if k not in sous_]
                ecrits.append(noms[n])
                grands.add(n)
                reste -= nd.genre != "filiere"
                if n in attend:
                    attend.discard(n)
                    ici.append(n)
                    lignes_y += [ligne[n]] if n in ligne else []
        caches |= {n for n in m.noeuds if n in attend}
        attend -= caches
        # Un moyen dont la ligne n'est pas montree flotterait seul (« Mémoire des promesses », le septieme joueur neuf) : il attend le zoom avec elle.
        seuls = {n for n in m.noeuds if n not in caches and lot[n].genre != "filiere" and lot[n].parent in caches}
        caches |= seuls
        for n in seuls:
            noms.pop(n, None)
        muets |= {n for n in m.noeuds if n not in grands}
        # Un metier qui nait dit son nom s'il reste de la place (les derniers nes d'abord) ; sinon, au survol de son fanion.
        f, reste = polices["vive"], 1 if z < 1.3 else 99
        for x, y, n, g in sorted((e for e in coches if e[3].trait == MAITRES and lot[e[2]].metier == m.id and lot[e[2]].etat != "abandonnee" and e[2] not in caches and posees[e[2], e[3].n] not in caches), key=lambda e: -e[0]):
            mot = g.nom.removeprefix("Les ")
            w, h = f.size(mot)[0], f.get_height() - 3
            for lx, ly in ((x + 14, y - h - 3), (x + 3, y + 6), (x - 5 - w, y - h - 3)) if reste else ():
                rc = (lx, ly, w, h)
                if ry + 1 <= ly <= ry + rh - h - 1 and 2 <= lx <= w_max - 2 - w and genent(rc, 0) is None and not barre(rc, y):
                    metiers.append((rc, mot, n))
                    reste -= 1
                    ecrits.append(rc)
                    break
    if len(garde) > 12:
        garde.clear()
    # Une petite encoche sous le nom de la facon principale s'efface avec sa branche.
    coches = [e for e in coches if e[2] not in caches and posees[e[2], e[3].n] not in caches and not any(_touche(_encoche(e[0], e[1], e[3]), rc) for n, rc in noms.items() if lot[n].metier == lot[e[2]].metier)]
    pleins = {n: p[2] for n, p in points.items()}
    hit = garde[z] = {"points": {n: (x, y, min(r, muet) if n in muets else r) for n, (x, y, r) in points.items()}, "pleins": pleins, "muets": muets, "caches": caches, "noyes": noyes, "noms": noms, "metiers": metiers, "coches": coches, "taille": (w_max, mo["size"][1] * ky)}
    return hit


def bout(mo: dict, po: dict, n: int) -> float:
    """Ou finit la branche d'une invention : aujourd'hui, ou le jour ou l'on a cesse."""
    nd = mo["noeuds"][n]
    return max(po["points"][n][0], (mo["x_de"](nd.fin) if nd.fin and n not in mo["suite"] else mo["x_jour"]) * po["zx"])


def _leur_vue(state, de: int):
    """L'arbre d'un autre peuple, dit de lui (« leurs champs »), garde tant qu'il ne change pas."""
    vue = arbre_lu.lire(state, de)
    hit = _GARDE.get("eux")
    if hit is None or hit[0] is not vue:
        dit = [dataclasses.replace(m, pourquoi=[arbre_lu.a_eux(s) for s in m.pourquoi], effet=arbre_lu.a_eux(m.effet), cause=arbre_lu.a_eux(m.cause)) for m in vue.metiers]
        hit = _GARDE["eux"] = (vue, dataclasses.replace(vue, metiers=dit))
    return hit[1]


def panneau(state, width: int, height: int, rail: int, cam=None, tab: str = "arbre", aside: int = 0, de: int | None = None) -> dict:
    """L'ecran place, cette image (layout.side_layout le range et en fait ses clics ; fenetres.place peut le deplacer d'un bloc). de : un autre
    peuple que l'on connait, a lire."""
    tab = tab if de is None else "arbre"
    c = cadre(width, height, rail, aside if tab != "nombres" else 0)
    bx, by, bw, bh = c["box"]
    vue = arbre_lu.lire(state, state.viewer) if de is None else _leur_vue(state, de)
    vx, vy, vw, vh = c["view"]
    mo = monde(vue, vw, vh)
    cam = clamp_cam(cam if cam is not None else depart(mo, c["view"]), c["view"], mo)
    z = cam[2]
    droite = bx + bw - 14
    centre = (droite - 96, by + 14, 96, 26)
    plus, moins = (centre[0] - 34, by + 14, 28, 26), (centre[0] - 66, by + 14, 28, 26)
    nombres = (moins[0] - 14 - 118, by + 14, 118, 26)
    annees_ = (nombres[0] - 6 - 104, by + 14, 104, 26)
    tabs = {"ramure": (annees_[0] - 6 - 92, by + 14, 92, 26), "arbre": annees_, "nombres": nombres} if de is None else {}
    retours = {} if de is None else {"arbre_fiche": (nombres[0] - 6 - 110, by + 14, 110, 26), "arbre_moi": nombres}
    feux = {}
    gx, _gy, gw, _gh = c["gauche"]
    dx, _dy, dw, _dh = c["droite"]
    rangees = {}  # {« chasser:g », « chasser:d » : le nom du metier et son nombre} : un clic ouvre ce que l'on y fait surtout (le huitieme joueur neuf : « le nom ne répond pas au clic »)
    for m in vue.metiers:
        ry, rh = mo["rangs"][m.id]
        y0, h = _vu(vy, vh, ry, rh, cam[1], z)
        a, b = max(vy, y0), min(vy + vh, y0 + h - 1)
        if b - a >= 8:
            rangees[f"{m.id}:g"], rangees[f"{m.id}:d"] = (int(gx + 30), int(a), int(gw - 32), int(b - a)), (int(dx + 2), int(a), int(dw - 4), int(b - a))
        if de is not None:
            continue
        t = min(22, int(rh * zy(z)) - 1)
        cy = y0 + min(h / 2, 15)
        if cy - t / 2 >= vy - 1 and cy + t / 2 <= vy + vh + 1:
            feux[m.id] = (int(gx + 4), int(cy - t / 2), 22, t)
    lay = dict(c, tab=tab, tabs=tabs, numbers=page_layout((bx + 14, by + 8 + TETE + 6, bw - 28, bh - TETE - 32)) if tab == "nombres" else None,
               cam=cam, world=mo, zoom_in=plus, zoom_out=moins, center=centre, feux=feux, rangees=rangees, arbre=True, nodes={}, visible={}, de=de, retours=retours, qui=None if de is None else (state.tribes[de].name, country_color(state, de)))
    if tab == "ramure":  # l'arbre dessine n'a ni toile a glisser, ni rangees : ses clics viennent de son dessin (render_ramure.draw)
        lay.update(view=(-9, -9, 1, 1), feux={}, rangees={}, zoom_in=(-9, -9, 1, 1), zoom_out=(-9, -9, 1, 1), center=(-9, -9, 1, 1))
    return lay


def onglets(screen, lay: dict, dans) -> None:
    """L'arbre dessine (render_ramure), la frise des annees (ici), les nombres."""
    for key, mot, icone in (("ramure", "L'arbre", "savoir"), ("arbre", "Les années", "journal"), ("nombres", "Les nombres", "abaque")) if lay["tabs"] else ():
        theme.button(screen, lay["tabs"][key], mot, "second", True, dans(lay["tabs"][key]), icon_key=icone, active=lay["tab"] == key)


def _vu(vy: float, vh: float, ry: float, rh: float, cy: float, z: float) -> tuple:
    """(le haut, la hauteur) de ce que l'on dit d'une rangee, a l'ecran : une grande rangee coupee par le haut de la vue garde son nom."""
    y0, y1 = vy + (ry - cy) * zy(z), vy + (ry + rh - cy) * zy(z)
    haut = y0 if y0 >= vy else max(y0, min(vy, y1 - 40))
    return haut, y1 - haut


def depart(mo: dict, view) -> tuple:
    """La vue d'ouverture : tout l'arbre en hauteur, aujourd'hui a droite."""
    return clamp_cam((mo["size"][0] - view[2], 0.0, 1.0), view, mo)


def montrer(lay: dict, n: int) -> tuple:
    """La camera qui montre cette invention (elle ne bouge que si elle est hors de la vue)."""
    mo, cam, view = lay["world"], lay["cam"], lay["view"]
    if n not in mo["places"]:
        return cam
    x, y = mo["places"][n]
    cx, cy, z = cam
    vw, vh = view[2] / z, view[3] / zy(z)
    if not cx + 20 / z <= x <= cx + vw - 60 / z:
        cx = x - vw / 2
    if not cy + 6 <= y <= cy + vh - 6:
        cy = y - vh / 2
    return clamp_cam((cx, cy, z), view, mo)


def epingles(lay: dict) -> dict:
    """UNE BRANCHE DONT LE NOM EST SORTI A GAUCHE le garde au bord de la vue : {l'invention: son rectangle sur la toile}. Rien, s'il n'y a pas la place."""
    mo, view, (cx, cy, z) = lay["world"], lay["view"], lay["cam"]
    ox, oy = cx * z, cy * zy(z)
    if ox < 1:
        return {}
    po = _pose(mo, z)
    po["zx"] = z
    polices, out = _polices(), {}
    noms = {n: rc for n, rc in po["noms"].items() if ox - 1 <= rc[0] < ox + view[2]}  # un nom coupe par le bord s'efface (_rappels)
    fanions = sorted((a, b) for a, b, _n, g in po["coches"] if g.trait == MAITRES and ox - 14 < a < ox + view[2])
    pris = [*noms.items(), *((m, (x - r - 2, b - r - 1, 2 * r + 4, 2 * r + 2)) for m, (x, b, r) in po["points"].items() if ox < x + r and x - r < ox + view[2] and m not in po["caches"]),
            *((0, rc) for rc, _mot, _n in po["metiers"])]
    libres = [n for n, nd in mo["noeuds"].items() if nd.genre == "filiere" and n not in po["caches"] and n not in noms
              and (po["points"][n][0] < ox + 3 or nd.etat == "reine" and po["points"][n][0] < ox + view[2])]
    for n in sorted(libres, key=lambda n: ({"reine": 0, "vive": 1, "essai": 2, "abandonnee": 3}[mo["noeuds"][n].etat], n)):
        f = polices[mo["noeuds"][n].etat]
        w, h = f.size(mo["noeuds"][n].nom)[0], f.get_height() - 3
        y = po["points"][n][1]
        ry, rh = (v * zy(z) for v in mo["rangs"][mo["noeuds"][n].metier])
        # Dans sa rangee, sur sa branche ; apres un metier qui nait la (son fanion depasse le nom).
        gx, gy = ox + 7, min(max(y - h / 2, ry + 1), ry + rh - h - 1)
        gx = max(gx, po["points"][n][0] + po["points"][n][2] + 5)  # son point se voit encore, son nom non (il etait a sa gauche)
        for a, b in fanions:
            if _touche((gx, gy, w, h), (a - 3, b - 18, 18, 24), 2):
                gx = a + 19
        fin = min(bout(mo, po, n), ox + view[2])
        if gy < oy or gy + h > oy + view[3] or fin < gx + w + 13:
            continue
        if mo["noeuds"][n].etat == "reine":
            # LA FACON PRINCIPALE GARDE SON NOM quoi qu'il arrive : le premier vide de sa branche (joueurs neufs 3 : « la ligne principale n'a plus de nom »).
            while gx + w + 13 <= fin:
                gene = [o[0] + o[2] for m, o in pris if m != n and _touche((gx, gy, w, h), o, 3)] + [a + 15 for a, b in fanions if _touche((gx, gy, w, h), (a - 3, b - 18, 18, 24), 2)]
                if not gene:
                    out[n] = (gx, gy, w, h)
                    pris.append((n, out[n]))
                    break
                gx = max(gx + 1, max(gene) + 11)  # le nom d'avant garde sa derniere lettre
            if n in out:
                continue
            gx = max(ox + 7, po["points"][n][0] + po["points"][n][2] + 5)
        for dy in (0, -3, 3):  # serre entre deux rangees, il glisse un peu ; toujours sur sa branche
            la = (gx, min(max(gy + dy, ry + 1), ry + rh - h - 1), w, h)
            if not any(m != n and _touche(la, o, 3) for m, o in pris):
                out[n] = la
                pris.append((n, la))
                break
    return out


def _rappels(r, surf, lay, bx: int, by: int) -> None:
    """Ces noms-la, au bord gauche de la vue."""
    mo, (vx, vy, _vw, vh), (cx, cy, z) = lay["world"], lay["view"], lay["cam"]
    parts = {m.id: m.part for m in mo["vue"].metiers}
    po = _pose(mo, z)
    coches, polices = po["coches"], _polices()
    # LE BOUT D'UN NOM COUPE PAR LE BORD (« ufs ») ne dit rien : a sa place, l'arbre sans les noms.
    ox, oy = round(cx * z), round(cy * zy(z))
    coupes = [(y - oy - 1, x + w + 4 - ox, h + 3) for x, y, w, h in (*po["noms"].values(), *(rc for rc, _mot, _n in po["metiers"])) if x < cx * z - 1 and x + w + 2 > cx * z]
    if coupes:
        nue, (tx, ty) = _toile(r, lay, "nue")
        for y, w, h in coupes:
            haut, bas = max(0, math.floor(y)), min(vh, math.ceil(y + h))
            if bas > haut:
                surf.blit(nue, (vx - bx, vy - by + haut), area=(ox - tx, oy - ty + haut, math.ceil(w), bas - haut))
    for n, (x, y, w, h) in epingles(lay).items():
        nd = mo["noeuds"][n]
        # Une encoche a demi sous le nom s'efface avec la branche.
        ici = [a for a, b, _n, _g in coches if abs(b - po["points"][n][1]) < 1 and x <= a <= x + w + 10]
        fin = round(max([x + w + 6] + [a + 4 for a in ici]) - cx * z) + vx - bx
        x, y = round(x - cx * z) + vx - bx, round(y - cy * zy(z)) + vy - by
        pygame.draw.rect(surf, _teinte(parts[nd.metier]), (x - 7, y + 1, fin - x + 7, h))
        for a in ici:
            pygame.draw.rect(surf, _teinte(parts[nd.metier]), (round(a - cx * z) + vx - bx - 2, y - 2, 6, h + 5))
        _nom(surf, polices[nd.etat], nd.nom, NOM[nd.etat], x, y)


def _fanion(surf, x: int, y: int, col) -> None:
    """DES GENS NE FONT PLUS QUE CELA (une specialite : un geste neuf, ne pendant la partie) : l'encoche porte un fanion."""
    pygame.draw.polygon(surf, FOND, [(x - 2, y - 12), (x + 15, y - 5), (x - 2, y + 2)])
    pygame.draw.line(surf, col, (x, y - 10), (x, y + 2), 2)
    pygame.draw.polygon(surf, _lerp(col, C.braise, 0.85), [(x + 1, y - 10), (x + 12, y - 5), (x + 1, y)])


def coche(lay: dict, mx: float, my: float):
    """La generation sous la souris : (l'invention, Refait), ou None."""
    view, (cx, cy, z) = lay["view"], lay["cam"]
    x, y = mx - view[0] + cx * z, my - view[1] + cy * zy(z)
    lot = [(abs(a - x), n, g) for a, b, n, g in _pose(lay["world"], z)["coches"] if (-4 <= x - a <= 14 and -18 <= y - b <= 8 if g.trait == MAITRES else abs(a - x) <= 4 and abs(b - y) <= 8)]
    return min(lot, key=lambda e: e[:2])[1:] if lot else None


def sous(lay: dict, mx: float, my: float) -> int:
    """L'invention sous la souris (0 : aucune) : le point le plus proche, puis un nom, puis la branche elle-meme."""
    view = lay["view"]
    if lay.get("tab") == "nombres" or not (view[0] <= mx < view[0] + view[2] and view[1] <= my < view[1] + view[3]):
        return 0
    mo, (cx, cy, z) = lay["world"], lay["cam"]
    po = _pose(mo, z)
    x, y = mx - view[0] + cx * z, my - view[1] + cy * zy(z)
    n, d = min(((n, math.hypot(px - x, py - y) - min(r, 5)) for n, (px, py, r) in po["points"].items() if n not in po["caches"]), key=lambda e: (e[1], e[0]), default=(0, 99))
    if d <= 5:
        return n
    if (g := coche(lay, mx, my)) is not None:
        return g[0]
    # La croix ou une branche finit : c'est elle qui demande « pourquoi ? » (le huitieme joueur neuf).
    po["zx"] = z
    croix = [(math.hypot(bout(mo, po, n) - x, py - y), n) for n, (_px, py, _r) in po["points"].items() if mo["noeuds"][n].etat == "abandonnee" and n not in po["caches"]]
    if croix and min(croix)[0] <= 6:
        return min(croix)[1]
    for n, (a, b, w, h) in [*epingles(lay).items(), *po["noms"].items()]:
        if a <= x <= a + w and b <= y <= b + h:
            return n
    po["zx"] = z
    lot = [(abs(py - y), -mo["noeuds"][n].part, n) for n, (px, py, _r) in po["points"].items() if mo["noeuds"][n].genre == "filiere" and n not in po["caches"] and px <= x <= bout(mo, po, n) and abs(py - y) <= 4]
    return min(lot)[2] if lot else 0


# ----------------------------------------------------------------------------------------------------------------------------
# DESSINER
# ----------------------------------------------------------------------------------------------------------------------------


def _ecrit(surf, f, s: str, color, x: float, y: float, w: float | None = None, droite: bool = False, bulles: list | None = None) -> int:
    """Une ligne ; coupee ("…"), elle se lit en entier au survol (bulles). Rend sa largeur."""
    f = theme.font(f) if isinstance(f, str) else f
    vu = theme.fit(f, s, int(w)) if w is not None else s
    img = f.render(vu, True, color)
    x = int(x - img.get_width()) if droite else int(x)
    surf.blit(img, (x, int(y) - theme.monte(f, vu)))
    if vu != s and bulles is not None:
        bulles.append(((x, int(y), img.get_width(), img.get_height()), [(s, C.os, "petit")]))
    return img.get_width()


def _nom(surf, f, mot: str, col, x: float, y: float) -> None:
    """Un nom sur la toile : une capitale accentuee ne le fait pas descendre de sa ligne."""
    surf.blit(f.render(mot, True, col), (round(x), round(y) - 1 - theme.monte(f, mot)))


def _bezier(a, b, c, d, n: int = 18) -> list:
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u * u * u * a[0] + 3 * u * u * t * b[0] + 3 * u * t * t * c[0] + t * t * t * d[0], u * u * u * a[1] + 3 * u * u * t * b[1] + 3 * u * t * t * c[1] + t * t * t * d[1]))
    return out


def _trait(surf, pts: list, color, w: int) -> None:
    if len(pts) < 2:
        return
    if w > 1:
        pygame.draw.lines(surf, color, False, pts, w)
        e = (w - 1) / 2.0
        pygame.draw.aalines(surf, color, False, [(x, y - e) for x, y in pts])
        pygame.draw.aalines(surf, color, False, [(x, y + e) for x, y in pts])
    else:
        pygame.draw.aalines(surf, color, False, pts)


def _points(surf, pts: list, color, pas: float = 6.0, r: int = 1) -> None:
    """Le pointille d'une idee prise ailleurs."""
    reste = 0.0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        d = math.hypot(x1 - x0, y1 - y0)
        while reste <= d and d > 0:
            x, y = x0 + (x1 - x0) * reste / d, y0 + (y1 - y0) * reste / d
            pygame.draw.rect(surf, color, (round(x) - r + 1, round(y) - r + 1, 2 * r - (r == 1) + 1, 2 * r - (r == 1) + 1))
            reste += pas
        reste -= d


def _epais(nd, z: float) -> int:
    if nd.etat == "abandonnee":
        return 1
    return max(1, round((1.0 + 3.6 * nd.part) * min(1.4, zy(z) ** 0.4)))


def _fourche(mo, po, nd):
    """La courbe d'une facon de faire a celle dont elle sort (elle l'ameliore ou la remplace)."""
    if nd.parent not in po["points"]:
        return None
    x, y, _r = po["points"][nd.n]
    px, py, _pr = po["points"][nd.parent]
    if nd.genre != "filiere" and abs(py - y) < 1:
        return [(px, py), (x, y)]
    part = max(px, min(bout(mo, po, nd.parent), x - 26))
    if part > x:
        part = px
    dx = max(8.0, x - part)
    return _bezier((part, py), (part + 0.55 * dx, py), (x - 0.55 * dx, y), (x, y))


def _emprunt(mo, po, nd):
    """La courbe d'une idee prise a un autre metier : elle quitte sa branche peu avant."""
    if nd.vient not in po["points"]:
        return None
    x, y, r = po["points"][nd.n]
    sx, sy, _r = po["points"][nd.vient]
    a = max(sx, min(bout(mo, po, nd.vient), x - 16))
    if a > x:
        a = sx
    haut = 1 if y > sy else -1
    return _bezier((a, sy), (a + 2, sy + 0.5 * (y - sy)), (x - 4, y - haut * min(40, 0.4 * abs(y - sy))), (x, y - haut * r), 22)


def _noeud(surf, nd, x: float, y: float, r: float, fond, vif: bool = False, muet: bool = False) -> None:
    """Rond : une nouvelle facon de faire. Losange : un nouveau moyen. Plein : on s'en sert ; creux : abandonne. muet : sans nom, un grain."""
    x, y, col = int(round(x)), int(round(y)), TRAIT[nd.etat] if not vif else C.os
    if muet:
        ri, mort = max(2, int(round(r))), nd.etat == "abandonnee"
        col = _lerp(fond, C.os, 0.3) if mort else (206, 170, 112)  # gris, il ressemblait a une chose abandonnee (le septieme joueur neuf)
        if nd.genre == "filiere":
            pygame.gfxdraw.filled_circle(surf, x, y, ri + 1, fond)
            pygame.gfxdraw.aacircle(surf, x, y, ri, col)
            if not mort:
                pygame.gfxdraw.filled_circle(surf, x, y, ri, col)
            return
        p = [(x, y - ri - 1), (x + ri + 1, y), (x, y + ri + 1), (x - ri - 1, y)]
        pygame.gfxdraw.aapolygon(surf, p, fond)
        (pygame.gfxdraw.aapolygon if mort else pygame.gfxdraw.filled_polygon)(surf, [(x, y - ri), (x + ri, y), (x, y + ri), (x - ri, y)], col)
        return
    ri = max(2, int(round(r)))
    if nd.genre == "filiere":
        pygame.gfxdraw.filled_circle(surf, x, y, ri + 1, fond)
        if nd.etat == "abandonnee":
            pygame.gfxdraw.aacircle(surf, x, y, ri, col)
        else:
            pygame.gfxdraw.filled_circle(surf, x, y, ri, col)
            pygame.gfxdraw.aacircle(surf, x, y, ri, col)
            if nd.etat == "reine" and ri >= 5:
                pygame.gfxdraw.filled_circle(surf, x, y, max(1, ri - 4), C.nuit)
        return
    ri += 1
    p = [(x, y - ri), (x + ri, y), (x, y + ri), (x - ri, y)]
    pygame.gfxdraw.filled_polygon(surf, [(x, y - ri - 2), (x + ri + 2, y), (x, y + ri + 2), (x - ri - 2, y)], fond)
    if nd.etat != "abandonnee":
        pygame.gfxdraw.filled_polygon(surf, p, col if nd.etat == "essai" and not vif else C.os if vif else (206, 170, 112))
    pygame.gfxdraw.aapolygon(surf, p, col if nd.etat in ("essai", "abandonnee") else C.os if vif else (206, 170, 112))
    if nd.perdue:  # la croix des branches mortes : « Cavalerie », grise, se lisait comme un essai
        pygame.draw.line(surf, _lerp(col, C.mauvais, 0.7), (x - 2, y - 2), (x + 2, y + 2), 1)
        pygame.draw.line(surf, _lerp(col, C.mauvais, 0.7), (x - 2, y + 2), (x + 2, y - 2), 1)


def _teinte(part: float) -> tuple:
    return _lerp(FOND, VIF, min(1.0, part / 0.28))


def _toile(r, lay, cle: str = "toile") -> tuple:
    """L'arbre peint (la vue et une marge autour : on la glisse sans le repeindre) ; rend (surface, son coin sur la toile, en pixels).
    cle « nue » : le meme, sans aucun nom (_rappels)."""
    mo, (cx, cy, z), view = lay["world"], lay["cam"], lay["view"]
    ox, oy = cx * z, cy * zy(z)
    hit = _GARDE.get(cle)
    if hit is not None and hit["cle"] == (z, view[2], view[3]) and hit["monde"] is mo:
        sx, sy = hit["coin"]
        sw, sh = hit["surf"].get_size()
        if sx <= ox and sy <= oy and ox + view[2] <= sx + sw and oy + view[3] <= sy + sh:
            return hit["surf"], hit["coin"]
    po = _pose(mo, z)
    po["zx"] = z
    tw, th = po["taille"]
    mx, my = int(view[2] * 0.5) if tw > view[2] + 1 else 0, int(view[3] * 0.4) if th > view[3] + 1 else 0
    size = (view[2] + 2 * mx, view[3] + 2 * my)
    surf = hit["surf"] if hit is not None and hit["surf"].get_size() == size else pygame.Surface(size, 0, r.screen)
    coin = (math.floor(ox) - mx, math.floor(oy) - my)
    _peindre(surf, mo, po, z, coin, cle != "nue")
    _GARDE[cle] = {"cle": (z, view[2], view[3]), "monde": mo, "surf": surf, "coin": coin}
    return surf, coin


def _peindre(surf, mo, po, z: float, coin, nommer: bool = True) -> None:
    """L'arbre, a partir de ce coin de la toile."""
    vue, lot = mo["vue"], mo["noeuds"]
    sw, sh = surf.get_size()
    dx, dy = -coin[0], -coin[1]
    surf.fill(C.nuit)
    fonds = {}
    for m in vue.metiers:
        ry, rh = (v * zy(z) for v in mo["rangs"][m.id])
        fonds[m.id] = _teinte(m.part)
        pygame.draw.rect(surf, fonds[m.id], (0, round(ry + dy), sw, round(ry + rh) - round(ry) - 1))
    # LES ANNEES : un trait par an (de loin, un sur deux, sur cinq...).
    for an, x in annees(mo, z):
        pygame.draw.line(surf, _lerp(FOND, C.os, 0.13), (round(x + dx), 0), (round(x + dx), sh))
    # Apres aujourd'hui : rien encore, plus sombre.
    xj = round(mo["x_jour"] * z + dx) + 5
    if xj < sw:
        voile = pygame.Surface((sw - xj, sh), pygame.SRCALPHA)
        voile.fill((*C.nuit, 120))
        surf.blit(voile, (xj, 0))
        pygame.draw.line(surf, _lerp(C.nuit, C.braise, 0.55), (xj, 0), (xj, sh))
    pos = {n: (x + dx, y + dy, r) for n, (x, y, r) in po["points"].items()}

    def ici(pts):
        return [(x + dx, y + dy) for x, y in pts]

    ordre = sorted(lot.values(), key=lambda n: ({"abandonnee": 0, "essai": 1, "vive": 2, "reine": 3}[n.etat], n.n))
    # Les idees prises a un autre metier, dessous : au repos, celles de la facon principale de chaque metier ; les autres, au survol (_allume).
    for nd in ordre:
        pts = _emprunt(mo, po, nd) if nd.genre == "filiere" and nd.etat == "reine" and nd.vient not in po["caches"] else None
        if pts:
            fort = 0.72
            _points(surf, ici(pts), _lerp(FOND, CROISE, fort))
            pygame.draw.circle(surf, _lerp(FOND, CROISE, fort + 0.15), (round(pts[0][0] + dx), round(pts[0][1] + dy)), 2)
    # Les branches.
    for nd in ordre:
        if nd.genre != "filiere" or nd.n in po["caches"]:
            continue
        x, y, _r = pos[nd.n]
        col, w = TRAIT[nd.etat], _epais(nd, z)
        pts = _fourche(mo, po, nd) if nd.parent not in po["caches"] else None
        if pts:
            # Nee de ce que l'on avait laisse depuis longtemps : un lien, pas une branche qui aurait continue.
            loin = bout(mo, po, nd.parent) < x - dx - 40
            _trait(surf, ici(pts), _lerp(fonds[nd.metier], col, 0.55) if loin else col, 1 if loin else min(w, 3))
        x1 = bout(mo, po, nd.n) + dx
        # Laissee un temps, puis reprise : sa ligne s'efface entre les deux.
        for a, b in [(mo["x_de"](a) * z + dx, mo["x_de"](b) * z + dx) for a, b in nd.reprises]:
            if a > x:
                pygame.draw.line(surf, col, (round(x), round(y)), (round(a), round(y)), w)
            _points(surf, [(max(a, x) + 3, y), (b, y)], _lerp(fonds[nd.metier], col, 0.55), 5.0)
            x = max(x, b)
        if x1 > x:
            pygame.draw.line(surf, col, (round(x), round(y)), (round(x1), round(y)), w)
        if nd.n in mo["suite"]:
            # On ne fait plus ainsi, mais on se sert encore de ce qui y est ne : la ligne reprend sa couleur, sans croix.
            pygame.draw.line(surf, TRAIT["vive"], (round(min(x1, max(x, mo["x_de"](mo["suite"][nd.n]) * z + dx))), round(y)), (round(x1), round(y)), 2)
        elif nd.fin:
            # Une impasse : la branche s'arrete la.
            a, b = round(x1), round(y)
            pygame.draw.line(surf, _lerp(col, C.mauvais, 0.5), (a - 3, b - 3), (a + 3, b + 3), 1)
            pygame.draw.line(surf, _lerp(col, C.mauvais, 0.5), (a - 3, b + 3), (a + 3, b - 3), 1)
    polices = _polices()
    for n, (x, y, w, h) in po["noms"].items() if nommer else ():
        nd = lot[n]
        if x + dx + w < 0 or x + dx > sw or y + dy + h < 0 or y + dy > sh:
            continue
        gauche, droite = (6, 2) if x > po["points"][n][0] else (2, 6)  # la branche s'ouvre jusqu'au point
        pygame.draw.rect(surf, fonds[nd.metier], (round(x + dx) - gauche, round(y + dy) + 1, w + gauche + droite, h - 1))
        _nom(surf, polices[nd.etat], nd.nom, NOM[nd.etat], x + dx, y + dy)
    for (x, y, w, h), mot, n in po["metiers"] if nommer else ():
        if x + dx + w >= 0 and x + dx <= sw and y + dy + h >= 0 and y + dy <= sh:
            pygame.draw.rect(surf, fonds[lot[n].metier], (round(x + dx) - 2, round(y + dy) + 1, w + 4, h - 1))
            _nom(surf, polices["vive"], mot, _lerp(C.lin, C.braise, 0.45), x + dx, y + dy)
    for x, y, n, _g in po["coches"]:
        x, y, h = round(x + dx), round(y + dy), 4 + _epais(lot[n], z) // 2
        col = _lerp(FOND, C.os, 0.85 if lot[n].etat != "abandonnee" else 0.35)
        pygame.draw.line(surf, FOND, (x + 2, y - h), (x + 2, y + h))
        pygame.draw.line(surf, FOND, (x - 1, y - h), (x - 1, y + h))
        pygame.draw.line(surf, col, (x, y - h), (x, y + h), 2)
        if _g.trait == MAITRES:
            _fanion(surf, x, max(y - h, round(dy) + 12), col)  # tout en haut de l'arbre, il descend au lieu d'etre coupe
    for nd in ordre:
        x, y, r = pos[nd.n]
        if nd.n in po["caches"] or nd.n in po["noyes"]:
            continue
        if -12 < x < sw + 12 and -12 < y < sh + 12:
            _noeud(surf, nd, x, y, r, fonds[nd.metier], muet=nd.n in po["muets"])


def annees(mo, z: float) -> list:
    """[(l'annee, ou elle commence, en pixels de la toile)], assez loin l'une de l'autre pour se lire."""
    px = (mo["x_de"](mo["t0"] + 1.0) - DEBUT) * z
    saut = next((s for s in (1, 2, 5, 10, 20, 50, 100) if s * px >= 52), 200)
    return [(an, mo["x_de"](an) * z) for an in range(math.ceil(mo["t0"]), int(mo["fin"]) + 1) if an % saut == 0]


# --- les deux colonnes fixes ------------------------------------------------------------------------------------------------


def _colonnes(surf, lay, vue, vise: str, ox: int, oy: int) -> list:
    """A gauche ce que font les gens, a droite ce que cela change ; rend les bulles des rangees [(rect, lignes)]."""
    mo, (_cx, cy, z) = lay["world"], lay["cam"]
    gx, gy, gw, gh = lay["gauche"]
    dx, _dy, dw, _dh = lay["droite"]
    gx, gy, dx = gx - ox, gy - oy, dx - ox
    surf.set_clip((gx, gy, dx + dw - gx, gh))
    mini, gras = theme.font("mini"), theme.font("mini_gras")
    bulles: list = []
    for m in vue.metiers:
        ry, rh = mo["rangs"][m.id]
        y0, y1 = round(gy + (ry - cy) * zy(z)), round(gy + (ry + rh - cy) * zy(z))
        if y1 <= gy or y0 >= gy + gh:
            continue
        fond, h = _teinte(m.part), y1 - y0 - 1
        for x, w in ((gx, gw), (dx, dw)):
            pygame.draw.rect(surf, fond, (x, y0, w, h))
        if m.id == vise or m.encourage:
            pygame.draw.rect(surf, C.braise, (gx, y0, 3, h))
        if m.id == vise:
            pygame.draw.rect(surf, C.braise, (gx, y0, dx + dw - gx, h), 1)
        deux = h >= 38
        y0 = round(_vu(gy, gh, ry, rh, cy, z)[0])
        ty = y0 + (max(0, min(h, 30) - mini.get_height()) // 2 if not deux else 6)
        fort = m.part >= 0.1
        col = C.braise if m.encourage or m.id == vise else C.os if fort else C.lin if m.part >= 0.04 else C.cendre
        pct = f"{round(100 * m.part)} %"
        pw = _ecrit(surf, gras if fort else mini, pct, col, gx + gw - 22, ty, droite=True)
        d = m.part - m.avant
        if abs(d) >= arbre_lu.MONTE:
            theme._arrow(surf, gx + gw - 17, ty + mini.get_height() // 2 - 3, d > 0, C.braise if d > 0 else C.cendre)
        nx = gx + (32 if lay["de"] is None else 10)
        _ecrit(surf, gras if fort else mini, m.nom, col, nx, ty, gx + gw - 22 - pw - 8 - nx, bulles=bulles)
        # Ce qui y pousse ; pas ce que le nom du metier vient de dire (« la chasse vous nourrit »).
        pousse = next((s for s in m.pourquoi if not s.startswith(_petit(m.nom))), "")
        if deux and pousse:
            _ecrit(surf, mini, pousse, C.cendre, nx, ty + 17, gx + gw - 8 - nx, bulles=bulles)
        mot, val = arbre_lu.effet_en_deux(m.effet)
        vw_ = _ecrit(surf, gras if val else mini, val or "0", C.bon if val else C.cendre, dx + 10, ty)
        if m.sens:  # mieux ou moins bien qu'au debut de l'annee ; la bulle dit combien, et pourquoi
            # La fleche suit le NOMBRE, la couleur dit si c'est mieux : « −30 % ▼ temps de voyage », en rouge, se lisait comme un gain (le dixieme joueur neuf).
            theme._arrow(surf, dx + 10 + vw_ + 4, ty + mini.get_height() // 2 - 3, (m.sens > 0) != (m.id in arbre_lu.BAISSE_BIEN), C.bon if m.sens > 0 else C.mauvais)
            vw_ += 13
        _ecrit(surf, mini, mot if val else m.mot, C.lin if val and m.part >= 0.04 else C.cendre, dx + 10 + vw_ + 6, ty, dw - 20 - vw_ - 6, bulles=bulles)
        if deux and m.fait:
            _ecrit(surf, mini, m.fait, C.cendre, dx + 10, ty + 17, dw - 16, bulles=bulles)
    surf.set_clip(None)
    return bulles


# --- le haut et la legende --------------------------------------------------------------------------------------------------


def _petit(nom: str) -> str:
    return nom[:1].lower() + nom[1:]


def compte(vue, chez: str = "chez vous") -> str:
    """Ce qui sert aujourd'hui, et les metiers nes chez ce peuple."""
    nees = [n for n in vue.noeuds.values() if n.quand > 0]
    if not nees:
        return "Aucune invention encore"
    # « 1 invention en service », et quatorze lignes dessinees : celles du premier jour ne comptent pas (le huitieme joueur neuf).
    s = f"{francais.nombre(sum(1 for n in nees if n.etat != 'abandonnee'), 'invention neuve', 'inventions neuves')} en service"
    metiers = sum(1 for n in vue.noeuds.values() for g in n.refaits if g.trait == MAITRES and not g.copie)
    if metiers:
        s += f"  ·  {metiers} groupe{'s' if metiers > 1 else ''} de maîtres {chez}"  # « métier » dit deja les quatorze lignes (le quatrieme joueur neuf)
    return s


def compte_tout(vue) -> list:
    """Au survol de ce compte : tout ce qui a ete invente, laisse, essaye."""
    nees = [n for n in vue.noeuds.values() if n.quand > 0]
    if not nees:
        return []
    fini = sum(1 for n in nees if n.etat == "abandonnee")
    ans = max(1, math.ceil(vue.jour - min(n.quand for n in nees)))
    s = f"{francais.nombre(len(nees), 'invention')} en {francais.nombre(ans, 'an')}"
    if fini:
        s += f", dont {francais.nombre(fini, 'abandonnée')}"
    out = [(s, C.os, "petit_gras")]
    if vue.essais:
        out.append((f"{francais.nombre(vue.essais, 'essai')} sans suite", C.lin, "mini"))
    metiers = [g for n in vue.noeuds.values() for g in n.refaits if g.trait == MAITRES and not g.copie]
    for g in sorted(metiers, key=lambda g: -g.n)[:3]:
        out.append((f"an {g.an} : {g.nom}", C.lin, "mini"))
    if len(metiers) > 3:
        out.append((f"et {francais.nombre(len(metiers) - 3, 'autre groupe')} de maîtres", C.cendre, "mini"))
    return out


MAITRES = "maitres"  # Refait.trait : une specialite (inventer.Specialite)
LEGENDES = (("filiere", "vive", "une façon de faire"), ("moyen", "vive", "un nouveau moyen"), ("coche", "vive", "refaite, meilleure"), ("fanion", "vive", "des maîtres apparaissent"), ("filiere", "abandonnee", "abandonnée"), ("croise", "", "une idée prise à un autre métier"))


def _legende(surf, lay, vue, ox: int, oy: int) -> None:
    x, y, w, h = lay["legende"]
    x, y = x - ox + 6, y - oy + 4
    f = theme.font_file("sans", 14)
    cy, bord = y + h // 2 - 3, x + w - 12
    fanions = any(g.trait == MAITRES for nd in vue.noeuds.values() for g in nd.refaits)
    for genre, etat, mot in LEGENDES:
        if genre == "fanion" and not fanions:
            continue
        if x + 40 + f.size(mot)[0] > bord:
            break
        if genre == "croise":
            _points(surf, [(x, cy), (x + 22, cy)], CROISE)
        else:
            nd = arbre_lu.Noeud(0, genre, "", "", "", 0, etat, 1.0, 1, 0, 0, False, [])
            pygame.draw.line(surf, TRAIT[etat], (x, cy), (x + 22, cy), 3 if etat == "vive" else 1)
            if genre in ("coche", "fanion"):
                pygame.draw.line(surf, C.os, (x + 11, cy - 5), (x + 11, cy + 5), 2)
                if genre == "fanion":
                    _fanion(surf, x + 11, cy + 1, C.os)
            else:
                _noeud(surf, nd, x + 11, cy, 5, BAS_FOND)
        x += 28
        x += _ecrit(surf, f, mot, C.cendre, x, cy - f.get_height() // 2) + 18
    plus = len(_pose(lay["world"], lay["cam"][2])["caches"])
    aides = [f"molette : zoomer pour voir {francais.nombre(plus, 'petite invention')}" if plus else "molette : zoomer", "glisser : se déplacer"] + ["Échap : leur fiche"] * (lay["de"] is not None)
    while aides and x + f.size("  ·  ".join(aides))[0] >= bord:
        aides.pop()  # a l'etroit, le premier geste d'abord
    if aides:
        _ecrit(surf, f, "  ·  ".join(aides), C.cendre, bord, cy - f.get_height() // 2, droite=True)


def _haut(surf, lay, vue, ox: int, oy: int) -> list:
    """Le titre, ou va ce peuple, les titres des trois colonnes, les annees."""
    bulles: list = []
    x, y, _w, _h = lay["tete"]
    x, y = x - ox, y - oy
    eux = lay["qui"]
    if eux is not None:
        render_peuples.token(surf, eux[0], eux[1], x + 14, y + 20, 17)
        x += 42
    tw = _ecrit(surf, "titre", eux[0] if eux else "Savoirs", C.ocre_jaune, x, y)
    tx, fin = x + tw + 22, min(rc[0] for rc in (lay["tabs"] or lay["retours"]).values()) - ox - 16
    dits = [arbre_lu.phrase(vue, f"Les {eux[0]}" if eux else "Vos gens", k) for k in (2, 1, 0)]
    f = theme.font("texte_gras")
    dit = next((s for s in dits if f.size(s)[0] <= fin - tx), dits[-1])  # a l'etroit, moins de choses, jamais une phrase coupee
    _ecrit(surf, "texte_gras", dit, C.os, tx, y + 1, fin - tx, bulles=bulles)
    cw = _ecrit(surf, "mini", compte(vue, "chez eux" if eux else "chez vous"), C.cendre, tx, y + 22, fin - tx)
    if tout := compte_tout(vue):
        bulles.append(((tx, y + 22, cw, 18), tout))
    if lay["tab"] in ("nombres", "ramure"):
        return bulles
    f, mini = theme.font("etiquette"), theme.font_file("sans", 14)
    ax, ay, _aw, _ah = lay["axe"]
    ax, ay = ax - ox, ay - oy
    vx, _vy, vw, _vh = lay["view"]
    vx -= ox
    _ecrit(surf, f, "À quoi ils s'appliquent" if eux else "À quoi vos gens s'appliquent", C.ocre_jaune, ax + 4, ay)
    _ecrit(surf, mini, "la part des efforts", C.cendre, vx - 22, ay + 16, droite=True)
    if eux is None:
        surf.blit(theme.icon("feu", 13, C.cendre), (ax + 8, ay + 18))
        _ecrit(surf, mini, "encourager", C.cendre, ax + 32, ay + 16)
    _ecrit(surf, f, "Ce qui en est né", C.ocre_jaune, vx + 4, ay)
    _ecrit(surf, f, "Ce que ça change", C.ocre_jaune, vx + vw + 10, ay)
    _ecrit(surf, mini, "aujourd'hui, dans le jeu", C.cendre, vx + vw + 10, ay + 16, lay["droite"][2] - 12)
    # Les annees, sous le titre du milieu.
    mo, (cx, _cy, z) = lay["world"], lay["cam"]
    surf.set_clip((vx, ay, vw, AXE))
    xj = mo["x_jour"] * z - cx * z + vx
    mot = "aujourd'hui"
    wj = mini.size(mot)[0]
    xm = max(vx + 4, min(xj + 5 - wj // 2, vx + vw - wj - 4))
    pris = [(xm - 8, xm + wj + 8)] if vx <= xj <= vx + vw else []
    if pris:
        _ecrit(surf, mini, mot, C.braise, xm, ay + 17)
    marques = [(mo["x_de"](an) * z - cx * z + vx, f"an {an}") for an, _x in annees(mo, z)]
    if cx * z < 12:
        marques.append((vx + 15, "au début"))
    for px, s in marques:
        w = mini.size(s)[0]
        if not vx <= px <= vx + vw:
            continue
        a = max(vx + 2, px - w // 2)
        if all(a > q or a + w < p for p, q in pris):
            _ecrit(surf, mini, s, C.cendre, a, ay + 17)
            pris.append((a - 10, a + w + 10))
    surf.set_clip(None)
    return bulles


# --- le bas : ce qui approche, une invention, ou un savoir que le jeu demande -------------------------------------------------


def _titre(surf, s: str, x: int, y: int) -> None:
    _ecrit(surf, "etiquette", s, C.ocre_jaune, x, y)


def _bas(r, state, vue, pick, size, de: int | None = None) -> dict:
    """La fiche du bas, sur sa surface : {"surf", "liens" [(rect, clic)], "bulles" [(rect, lignes)]} (en pixels de la fiche). de : l'arbre
    d'un autre peuple."""
    cle = (vue, pick, size)
    hit = _GARDE.get("bas")
    if hit is not None and hit["cle"][0] is vue and hit["cle"][1:] == cle[1:]:
        return hit
    w, h = size
    surf = pygame.Surface(size, 0, r.screen)
    surf.fill(BAS_FOND)
    out = {"cle": cle, "surf": surf, "liens": [], "bulles": []}
    n = noeud_de(pick)
    if n in vue.noeuds:
        _fiche(surf, state, vue, n, w, h, out, de)
    elif de is not None:
        _contraste(surf, state, vue, de, w, h, out)
    elif pick and (savoir := arbre_lu.ancien(state, state.viewer, pick)) is not None:
        _ancien(surf, state, vue, pick, savoir, w, h, out)
    elif isinstance(pick, str) and pick.startswith("geste:") and (e := arbre_lu.a_venir(state, state.viewer, pick[6:])) is not None:
        _a_venir(surf, vue, e, w, h, out)
    else:
        _approche(surf, state, w, h, out)
    pygame.draw.rect(surf, C.bois, (0, 0, w, h), 1)
    _GARDE["bas"] = out
    return out


def noeud_de(pick) -> int:
    return int(pick[6:]) if isinstance(pick, str) and pick.startswith("noeud:") and pick[6:].isdigit() else 0


_VUS: dict = {}  # {(la partie, le joueur): ce que « Ce qui approche » lui a MONTRE} ; de l'affichage seul : ni sauve, ni lu par le jeu


def _memoire(state, me: int, lot: list, tous: list, vains: list) -> tuple:
    """CE QUE L'ECRAN A MONTRE NE S'EN VA PAS SANS UN MOT (le huitieme joueur neuf : « La fronde : rien n'y manque », puis plus rien pendant trois ans ;
    « L'autel des ancêtres : 76 % », puis 72). Rend ([(geste, pourquoi il n'est plus la)], {cle: ou la barre en etait})."""
    date = arbre.date_de(state)
    cle = (state.research.get("seed"), me)
    m = _VUS.get(cle)
    if m is None or m["date"] > date:  # une autre partie, ou la meme, reprise plus tot
        m = _VUS[cle] = {"date": date, "vus": set(), "partis": {}, "hauts": {}, "marques": {}, "partis_m": {}}
    m["date"] = date
    # Une etape du jeu aussi (« Les potiers du village : 74 % », disparu le jour ou l'on a change de direction : le neuvieme joueur neuf).
    la = {e.marque: e.geste for e in lot if e.marque}
    connus = state.tribes[me].knowledge
    for k in [k for k in m["marques"] if k not in la]:
        mot = m["marques"].pop(k)
        if k not in connus:
            m["partis_m"][k] = (date, mot, f"{round(100 * arbre_lu.chemin_fait(state, me, k))} % du chemin ; d'autres sont plus près de venir")
    m["marques"].update((e.marque, e.geste) for e in lot if e.marque and not e.ouvert)
    m["partis_m"] = {k: x for k, x in m["partis_m"].items() if k not in la and k not in connus and date - x[0] < arbre.AN}
    # Ce que leur terre n'a plus passe apres le reste, hors de l'ecran : il est parti, et cela se dit.
    ici = {e.cle for e in (*lot, *tous, *vains) if arbre_lu.ABSENT not in e.manque or e in lot}
    for l in sorted(m["vus"] - ici):
        if raison := arbre_lu.plus_en_vue(state, me, l):
            m["partis"][l] = (date, raison)
            m["vus"].discard(l)
        elif state.tribes[me].savoir.maitrise.get(l, 0.0) > 0.05:
            m["vus"].discard(l)
    m["vus"] |= {e.cle for e in lot if e.cle and not e.ouvert}
    m["partis"] = {l: x for l, x in m["partis"].items() if l not in ici and date - x[0] < arbre.AN}
    recule = {}
    for e in lot:
        k = e.cle or e.marque
        if not e.a or e.ouvert:
            continue
        quand, haut = m["hauts"].get(k, (date, e.a))
        if e.a >= haut or date - quand >= arbre.AN:
            m["hauts"][k] = (date, e.a)
        elif e.a < haut - 0.02:
            recule[k] = haut
            m["hauts"].setdefault(k, (quand, haut))
    for e in lot:
        m["hauts"].setdefault(e.cle or e.marque, (date, e.a))
    dits = [(d, noms.geste(l), r) for l, (d, r) in m["partis"].items()] + [(d, mot[:1].lower() + mot[1:], r) for d, mot, r in m["partis_m"].values()]
    return [(g, r) for _d, g, r in sorted(dits, key=lambda x: (-x[0], x[1]))], recule


def _manque(e) -> str:
    """Ce qui manque a chacun ; tout est pret : son metier (cinq choses pretes dans cinq metiers sont cinq choix, pas cinq fois la meme ligne)."""
    return e.metier if e.manque == arbre_lu.SUFFIT else e.manque


def _approche(surf, state, w: int, h: int, out: dict) -> None:
    me = state.viewer
    mini, gras = theme.font("mini"), theme.font("mini_gras")
    mid = int(w * 0.6)
    pas = 22  # six lignes : a cinq, « Rien de neuf en vue » chassait « La cuisine au pot, un an au plus » (le onzieme joueur neuf)
    combien = max(3, (h - 34) // pas)
    # Ce que le JEU va ouvrir d'abord (le commerce, un village...) : deux lignes au plus, un clic dit tout ce qu'il y faut.
    # Deux reussites au plus (« quatre lignes vertes du passé sur cinq : je n'ai plus de choix à faire », le septieme joueur neuf).
    faits, jeu, loin, une = [], [], [], getattr(arbre_lu.lire(state, me), "une", {})
    for e in arbre_lu.prochains(state, me, 6):
        (faits if e.ouvert else loin if arbre_lu.trop_peu(e) else jeu).append(e)
    # Pas cinq fois la meme chose : deux au plus a qui il manque la meme chose, puis le reste.
    tous, vus = arbre_lu.horizon(state, me, 14), {}
    for e in tous:
        vus.setdefault(_manque(e), []).append(e)
    faits += [e for e in tous if e.ouvert]
    # ESSAYE SANS SUITE : une ligne pour tous, la derniere, toujours la (le septieme joueur neuf : « Le cuir : tout est prêt », puis plus un mot).
    vains = [e for e in tous if e.essaye]
    tous = [e for e in tous if not e.ouvert and not e.essaye]
    loin += [e for e in tous if arbre_lu.trop_peu(e)]
    tous = [e for e in tous if e not in loin]
    vers = state.tribes[me].encourage
    vise = arbre_lu.par_elle(state, me, vers) if vers else []
    # Ce que l'on encourage n'attend plus de grand pas : cela se dit. « Rien de neuf », et la flamme disait « mène à : les potiers » (le dixieme joueur neuf).
    plafond = vers and arbre_lu.en_vue(state, me, vers) is None and not vise
    fin = arbre_lu.epuise(state, me)  # ce que leur terre ne donne plus : avant tout le reste, c'est la seule ligne qui presse
    # Trois matieres perdues la meme semaine, et la ligne n'en annoncait qu'une (le douzieme joueur neuf).
    # Chacune a son delai : « rive, 20 sem., ni de racines à manger », et les racines n'en avaient plus que cinq (le meme).
    fin, fin_aussi = fin[:1], [noms.DE_LA_TERRE[p.mat][0] + (f" ({arbre.MEMOIRE + 1 - p.age} sem.)" if p.age <= arbre.MEMOIRE else "") for p in fin[1:] if (p.age > arbre.MEMOIRE) == (fin[0].age > arbre.MEMOIRE)]
    quitte = None if fin else arbre_lu.menaces(state, me)  # ce qu'ils vont laisser, si leur vie continue ainsi : on le dit AVANT
    combien -= bool(vains or _VUS.get((state.research.get("seed"), me), {}).get("partis")) + bool(fin or quitte)
    plafond = plafond and combien >= 4
    combien -= bool(plafond)
    # « Fonder un village » cedait sa place pendant qu'on encourageait les maisons pour lui (le huitieme joueur neuf) : la direction que l'on tient d'abord.
    jeu = sorted(jeu, key=lambda e: not any(e.marque and e.marque == x.marque for x in vise))[: 1 if faits and combien < 4 else 2]
    # Une ligne au moins pour chacun : ce qui vient d'arriver, ce que le jeu va ouvrir, ce que l'on peut attendre.
    lot = sorted(faits, key=lambda e: -e.ouvert)[: min(2, max(0, combien - len(jeu) - 1 - (combien > 4)))] + jeu
    lot += [e for e in tous if e in vus[_manque(e)][:2]][: combien - len(lot)]
    lot += [e for e in tous if e not in lot][: combien - len(lot)]
    lot += loin[: max(0, combien - len(lot))]  # ce qui demande bien plus de gens : s'il reste de la place
    partis, recule = _memoire(state, me, lot, tous, vains)
    lot = lot[: combien - (bool(partis) and not vains and 30 + (len(lot) + bool(fin or quitte) + bool(plafond) + 1) * pas > h)]
    _titre(surf, "Ce qui approche", 14, 9)
    c1, c2, c3 = 14 + int(mid * 0.29), 14 + int(mid * 0.29) + 92, 14 + int(mid * 0.70)
    haut = 30 + bool(fin or quitte) * pas
    if lot or fin or quitte:
        _ecrit(surf, theme.font_file("sans", 14), "ce qui manque", C.cendre, c2, 9)
        _ecrit(surf, theme.font_file("sans", 14), "ce qui y mène", C.cendre, c3, 9)
    else:
        _ecrit(surf, mini, "Rien de neuf en vue : un autre genre de vie, une autre terre ou un voisin l'apporteront.", C.lin, 14, 34, mid - 28, bulles=out["bulles"])
    for p in fin:
        de, ou = noms.DE_LA_TERRE[p.mat]
        y, perdu, metiers = 30, p.age > arbre.MEMOIRE, ", ".join(_petit(USAGES[u].nom) for u in p.touche)
        _ecrit(surf, gras, f"Plus {de}" if perdu else f"Bientôt plus {de}", C.alerte, 14, y, c1 - 24, bulles=out["bulles"])
        _ecrit(surf, mini, "perdu" if perdu else f"{arbre.MEMOIRE + 1 - p.age} sem.", C.alerte, c1, y)
        _ecrit(surf, mini, f"ni {', ni '.join(fin_aussi)}" if fin_aussi else f"Y {'perdent' if perdu else 'perdront'} : {metiers}", C.lin, c2, y, c3 - c2 - 12, bulles=out["bulles"])
        _ecrit(surf, mini, f"vivre près de : {ou.split(' (')[0]}", C.lin, c3, y, mid - c3 - 8, bulles=out["bulles"])
        out["bulles"].append(((10, y - 3, mid - 14, pas), [(f"Plus {de}" if perdu else f"Bientôt plus {de}", C.alerte, "petit_gras"), (f"Vos gens n'en ont pas vu depuis {p.age} semaines. Après un an, ils n'en ont plus.", C.lin, "petit"),
                                                          *([(f"Et bientôt plus {', ni '.join(fin_aussi)}." if not perdu else f"Plus {', ni '.join(fin_aussi)} non plus.", C.alerte, "petit")] if fin_aussi else []),
                                                          (f"Y {'perdent' if perdu else 'perdront'} : {metiers}.", C.lin, "petit"), (f"Où en trouver : {ou}. Une seule de vos bandes suffit.", C.savoir, "petit"), ("Clic : la carte des ressources", C.braise, "mini")]))
        out["liens"].append(((10, y - 3, mid - 14, pas), "carte:ressources"))
    if quitte:
        change, vont, garde = quitte
        y, r = 30, (10, 27, mid - 14, pas)
        noms_ = [f.nom for f in vont]
        dit = next((s for k in range(len(noms_), 0, -1) if mini.size(s := ", ".join(noms_[:k]) + (f" et {len(noms_) - k} autre{'s' if len(noms_) - k > 1 else ''}" if k < len(noms_) else ""))[0] <= c3 - c1 - 12), noms_[0])
        _ecrit(surf, gras, "En danger", C.alerte, 14, y, c1 - 24, bulles=out["bulles"])
        _ecrit(surf, mini, dit, C.lin, c1, y, c3 - c1 - 12, bulles=out["bulles"])
        phrase = _vie_change(change)
        _ecrit(surf, mini, next((x for x in (phrase, change) if mini.size(x)[0] <= mid - c3 - 8), phrase.split(" :")[0]), C.lin, c3, y, mid - c3 - 8, bulles=out["bulles"])
        out["bulles"].append((r, [("Vos gens risquent de laisser cela", C.alerte, "petit_gras"), *((f"{f.nom} : {_effets([(USAGES[u].nom, x) for u, x in f.effet], arbre_lu.lire(state, me))}", C.lin, "petit") for f in vont[:5]),
                                  (f"V{_vie_change(change)[1:]}. Cela va mal avec : si elle continue ainsi, ils en laisseront une partie." + (f" Pour le garder : encourager {' ou '.join(_petit(USAGES[u].nom) for u in garde)}." if garde else ""), C.savoir, "petit")]))
        if n := next((une[f.n] for f in vont if f.n in une), 0):
            out["bulles"][-1][1].append(("Clic : la première, dans l'arbre", C.braise, "mini"))
            out["liens"].append((r, f"noeud:{n}"))
    for i, e in enumerate(lot):
        y = haut + i * pas
        nom = e.geste[:1].upper() + e.geste[1:]
        _ecrit(surf, gras, nom, C.bon if e.ouvert else C.ocre_jaune if e.marque else C.os, 14, y, c1 - 24, bulles=out["bulles"])
        if e.ouvert:
            # C'est fait : la ligne reste un an, et dit ou aller (le quatrieme joueur neuf : la reussite effacait la ligne sans un mot).
            _ecrit(surf, gras, "C'est su" if e.monte.startswith(arbre_lu.SANS_VILLAGE) else "C'est ouvert" if e.marque else "C'est appris", C.bon, c1, y, c2 + 20 - c1)
            _ecrit(surf, mini, e.monte.split(" ; ")[0], C.lin, c2 + 24, y, mid - c2 - 32, bulles=out["bulles"])
            out["bulles"].append(((10, y - 3, mid - 14, pas), [(nom, C.bon, "petit_gras"), (f"{'Ouvert' if e.marque else 'Appris'} l'an {e.ouvert}.", C.cendre, "petit"), *((x[:1].upper() + x[1:], C.lin, "petit") for x in e.monte.split(" ; ")[:3])]))
            # Une ligne verte s'ouvre aussi (le septieme joueur neuf : « elle n'ouvre rien ») : ce qui l'a donnee.
            ou = f"tech:{e.marque}" if e.marque else f"noeud:{n}" if (n := une.get(e.avant, 0)) else ""
            if ou:
                out["liens"].append(((10, y - 3, mid - 14, pas), ou))
            continue
        if e.a:
            theme.bar(surf, (c1, y + 6, 44, 8), e.a, C.bon if e.pret else C.savoir)
            pw = _ecrit(surf, mini, f"{round(100 * e.a)} %", C.lin, c1 + 50, y)
            if (e.cle or e.marque) in recule:
                pygame.draw.polygon(surf, C.alerte, [(c1 + 53 + pw, y + 7), (c1 + 60 + pw, y + 7), (c1 + 56 + pw, y + 12)])
                out["bulles"].append(((c1, y - 3, 90, pas), [(f"{nom} : {round(100 * e.a)} %", C.os, "petit_gras"), (f"C'était {round(100 * recule[e.cle or e.marque])} % dans l'année : {arbre_lu.recule_par(state, me, e)}.", C.alerte, "petit")]))
        manque = e.manque.replace("il faut : ", "")
        # « Faire encore mieux : Pêche en barque d... » (coupe) : le nom d'abord, quand la place manque.
        court = f"Faire mieux : {manque[len(arbre_lu.ENCORE):]}" if manque.startswith(arbre_lu.ENCORE) else manque
        manque_dit = next((s for s in (manque, court, court.replace("Faire mieux : ", "Mieux : ")) if mini.size(s)[0] <= c3 - c2 - 12), court)
        _ecrit(surf, mini, manque_dit[:1].upper() + manque_dit[1:], C.alerte if not e.a and not manque.startswith((arbre_lu.DABORD, arbre_lu.SUFFIT)) else C.lin, c2, y, c3 - c2 - 12, bulles=out["bulles"])
        # A l'etroit, la premiere chose a faire, sans sa parenthese : une phrase entiere (le reste est dans la bulle).
        dits = (", ".join(e.mene), e.mene[0] if e.mene else "", *([e.mene[0].split(" : ", 1)[-1]] if e.mene and " (dès " in e.mene[0] else []), *((e.mene[0].split(" (")[0], e.mene[0].split(", et plus")[0]) if e.mene else ("",)))
        _ecrit(surf, mini, next((s for s in dits if mini.size(s)[0] <= mid - c3 - 8), dits[-1]), C.lin, c3, y, mid - c3 - 8, bulles=out["bulles"])
        if e.marque:
            out["liens"].append(((10, y - 3, mid - 14, pas), f"tech:{e.marque}"))
            out["bulles"].append(((10, y - 3, mid - 14, pas), [(nom, C.os, "petit_gras"), *((x[:1].upper() + x[1:], C.lin, "petit") for x in e.monte.split(" ; ")[:3]),
                                                              (f"Il faut {manque} ({round(100 * e.a)} % du chemin)" if manque.startswith((arbre_lu.ENCORE, arbre_lu.REPRENDRE, "savoir")) else f"Il faut encore : {manque}", C.cendre, "petit"), ("Clic : tout ce qu'il faut", C.braise, "mini")]))
            continue
        lignes = [(nom, C.os, "petit_gras"), (f"Servirait surtout à : {_petit(e.metier)}", C.lin, "petit"), ("Il ne manque " + e.manque if e.manque == arbre_lu.SUFFIT else e.manque[:1].upper() + e.manque[1:] + (f" ({round(100 * e.a)} % du chemin)" if e.a else ""), C.lin, "petit"), (_y_mene(e), C.savoir, "petit")]
        if e.monte:
            lignes.append((e.monte, C.lin, "petit"))
        if e.chez:
            lignes.append(("Le savent déjà : " + ", ".join(e.chez[:4]), C.cendre, "petit"))
        if e.cle:
            lignes.append(("Clic : ce que ce serait, ce que cela changerait", C.braise, "mini"))
            out["liens"].append(((10, y - 3, mid - 14, pas), f"geste:{e.cle}"))
        out["bulles"].append(((10, y - 3, mid - 14, pas), lignes))
    if plafond:
        y = haut + len(lot) * pas
        _ecrit(surf, gras, USAGES[vers].nom, C.os, 14, y, c1 - 24, bulles=out["bulles"])
        _ecrit(surf, mini, next((x for x in (PLAFOND, "Rien de neuf en vue pour l'instant : l'idée peut venir d'ailleurs.") if mini.size(x)[0] <= mid - c1 - 8), "Rien de neuf en vue"), C.lin, c1, y, mid - c1 - 8, bulles=out["bulles"])
        out["bulles"].append(((10, y - 3, mid - 14, pas), [(USAGES[vers].nom, C.os, "petit_gras"), (PLAFOND, C.lin, "petit"), ("Vos gens y font toujours mieux ce qu'ils savent déjà.", C.cendre, "petit"), ("Clic : ce qu'ils y font surtout", C.braise, "mini")]))
        if n := arbre_lu.principale(state, me, vers):
            out["liens"].append(((10, y - 3, mid - 14, pas), f"noeud:{n}"))
    cote = [(e.geste, f"essayé l'an {e.essaye} ; {e.monte}") for e in vains] + partis
    if cote:
        # UNE LIGNE POUR TOUT CE QUI N'A PAS SERVI, et pourquoi dans la bulle.
        y = haut + (len(lot) + bool(plafond)) * pas
        _ecrit(surf, mini, "Sorti de la liste", C.cendre, 14, y)  # « laissé de côté depuis un an », pour ce qui y etait une minute avant (le douzieme)
        _ecrit(surf, mini, ", ".join(g for g, _r in cote), C.cendre, c2, y, mid - c2 - 8)  # sa bulle a les raisons : celle du texte coupe les cachait
        out["bulles"].append(((10, y - 3, mid - 14, pas), [("Sorti de la liste, cette année", C.os, "petit_gras"), *((f"{g[:1].upper() + g[1:]} : {r}", C.lin, "petit") for g, r in cote[:6]), ("Vos gens y reviendront si cela sert un jour.", C.cendre, "petit")]))
    pygame.draw.line(surf, C.bois, (mid, 12), (mid, h - 12))
    x = mid + 18
    _titre(surf, "Ailleurs, on fait mieux", x, 9)
    autres = arbre_lu.ailleurs(state, me, max(2, (h - 30) // 44))
    if not autres:
        mot = "Aucun peuple que vous connaissez ne fait mieux que vous." if diplo.contacts_of(state, me) else "Vous ne connaissez encore aucun autre peuple."
        _ecrit(surf, mini, mot, C.cendre, x, 34, w - x - 14, bulles=out["bulles"])
    for i, (qui, metier, eux, nous, mot, val, val_nous, tid) in enumerate(autres):
        y, titre = 30 + i * 44, f"{metier}, chez les {qui}"
        pw = 0
        if gras.size(titre)[0] + gras.size(val)[0] + mini.size(mot)[0] + 40 <= w - x:
            pw = _ecrit(surf, mini, mot, C.lin, w - 14, y, droite=True) + 6
        pw += _ecrit(surf, gras, val, C.alerte, w - 14 - pw, y, droite=True)
        _ecrit(surf, gras, titre, C.os, x, y, w - x - 24 - pw, bulles=out["bulles"])
        nw = _ecrit(surf, mini, f"vous : {val_nous or 'rien'}", C.cendre, w - 14, y + 18, droite=True) + 14
        # Le nombre est celui de tout le metier, pas de cette facon-la (« Filet de pêche +34 % », et sa fiche dit +2 % : le quatrieme joueur neuf).
        ew = _ecrit(surf, mini, f"surtout {eux}", C.lin, x, y + 18, (w - x - 14 - nw) * 0.56, bulles=out["bulles"])
        _ecrit(surf, mini, f"vous : {nous}", C.cendre, x + ew + 14, y + 18, w - x - 28 - ew - nw, bulles=out["bulles"])
        # Un clic ouvre leur arbre (il a clique deux fois, rien ne venait).
        out["liens"].append(((x - 6, y - 2, w - x - 4, 40), f"arbre_de:{tid}:{i}:{next(u for u, x in USAGES.items() if x.nom == metier)}"))  # le meme peuple peut avoir deux lignes : une place chacune
        out["bulles"].append(((x - 6, y - 2, w - x - 4, 40), [(titre, C.os, "petit_gras"), (f"Tout ce qu'ils y font : {mot} {val} ; vous : {val_nous or 'rien'}.", C.lin, "mini"), (f"Surtout {eux}. Vous : {nous}.", C.lin, "mini"), (arbre_lu.comment_copier(state, me, tid), C.cendre, "mini"),
                                                              ("Clic : voir leur arbre", C.braise, "mini")]))


def _contraste(surf, state, vue, de: int, w: int, h: int, out: dict) -> None:
    """Sous l'arbre d'un autre peuple, rien de choisi : en quoi il n'est pas vous, metier par metier."""
    mini, gras, bul = theme.font("mini"), theme.font("mini_gras"), out["bulles"]
    pas = 25
    lot = arbre_lu.ecarts(state, state.viewer, de, max(3, (h - 34) // pas))
    _titre(surf, "Ce qui les distingue de vous", 14, 9)
    if not lot:
        _ecrit(surf, mini, "Ils ont les mêmes façons de faire que vous.", C.lin, 14, 34, w - 28)
        return
    c1, c2, c3 = 14 + int(w * 0.21), 14 + int(w * 0.48), 14 + int(w * 0.75)
    for x, mot in ((c1, "eux"), (c2, "vous"), (c3, "ce que ça change")):
        _ecrit(surf, theme.font_file("sans", 14), mot, C.cendre, x, 9)
    for i, e in enumerate(lot):
        y = 30 + i * pas
        _ecrit(surf, gras, e.metier, C.os, 14, y, c1 - 26, bulles=bul)
        _lien(surf, vue, e.n, c1, y, c2 - c1 - 14, out)
        _ecrit(surf, mini, e.nous, C.cendre, c2, y, c3 - c2 - 14, bulles=bul)
        if e.mot:
            x = c3 + (_ecrit(surf, gras, e.val, C.bon, c3, y) + 6 if e.val else 0)
            x += _ecrit(surf, mini, e.mot if e.val else f"{e.mot} : rien encore", C.lin, x, y, w - x - 90, bulles=bul) + 12
            _ecrit(surf, mini, "comme vous" if e.val == e.val_nous else f"vous : {e.val_nous or 'rien'}", C.cendre, x, y, w - x - 12, bulles=bul)
        bul.append(((10, y - 3, w - 20, pas), render_peuples.bulle_ecart(e)))


def _lien(surf, vue, n: int, x: int, y: int, w: int, out: dict, color=None) -> int:
    """Une autre invention, nommee : un clic y va."""
    nd = vue.noeuds[n]
    f = theme.font("mini_gras")
    lw = _ecrit(surf, f, nd.nom, color or C.braise, x, y, w)
    haut, bas = y - theme.monte(f, nd.nom), y + f.get_height() - 1  # le trait passe sous les lettres, accents des capitales compris
    pygame.draw.line(surf, _lerp(BAS_FOND, color or C.braise, 0.5), (x, bas), (x + lw, bas))
    out["liens"].append(((x, haut, lw, bas + 2 - haut), f"noeud:{n}"))
    out["bulles"].append(((x, haut, lw, bas + 2 - haut), bulle(vue, n)))
    return lw


def _fiche(surf, state, vue, n: int, w: int, h: int, out: dict, de: int | None = None) -> None:
    me = state.viewer
    fi = arbre_lu.detail(state, me if de is None else de, n)
    if de is not None:
        # Dit d'eux ; et, de ceux qui la font aussi, ceux que VOUS connaissez.
        amis = {state.tribes[t].name for t in diplo.contacts_of(state, me)}
        vous = state.tribes[me].name in fi.chez
        fi = dataclasses.replace(fi, raison=arbre_lu.a_eux(fi.raison), chez=[c for c in fi.chez if c in amis])
    else:
        vous = False
    nd = fi.noeud
    metier = next(m for m in vue.metiers if m.id == nd.metier)
    mini, gras = theme.font("mini"), theme.font("mini_gras")
    a, b = int(w * 0.36), int(w * 0.70)
    bul = out["bulles"]
    # 1. CE QUE C'EST.
    pygame.draw.line(surf, TRAIT[nd.etat], (12, 21), (34, 21), 3 if nd.etat != "abandonnee" else 1)
    _noeud(surf, nd, 23, 21, 7, BAS_FOND)
    _ecrit(surf, "h3", nd.nom, C.os, 42, 9, a - 56, bulles=bul)
    ne = ("là au premier jour, mieux faite depuis" if nd.refaits else "déjà su au premier jour") if nd.quand <= 0 else f"née l'an {nd.an}" + (", apprise d'un voisin" if nd.copie else "")
    if nd.reprises:
        ne += ", " + _reprise(nd)
    if nd.fin:
        ne += f", abandonnée l'an {int(nd.fin)}"
    _ecrit(surf, mini, f"{metier.nom}  ·  {ne}", C.cendre, 14, 34, a - 26, bulles=bul)
    y = 56
    for ligne in _lignes(mini, nd.dit[:1].upper() + nd.dit[1:], a - 30, 2 if h < 150 else 3):
        _ecrit(surf, mini, ligne, C.lin, 14, y, a - 24)
        y += 18
    mot = "" if nd.quand <= 0 else "Une nouvelle façon de faire" if nd.genre == "filiere" else "Un nouveau moyen pour ce que l'on fait déjà"
    # Le dernier metier ne d'elle (un geste neuf compte plus), puis sa derniere generation.
    for g in [x for x in nd.refaits if x.trait == MAITRES][-1:] + [x for x in nd.refaits if x.trait != MAITRES][-1:]:
        if y + 20 > h - 24:
            break
        tw = _ecrit(surf, mini, f"Des maîtres, l'an {g.an} : " if g.trait == MAITRES else f"Meilleure l'an {g.an} : ", C.cendre, 14, y + 2)
        gw = _ecrit(surf, gras, g.nom, C.os, 14 + tw, y + 2, a - 24 - tw)
        bul.append(((14, y + 2, tw + gw, 18), [("Ce qui l'a rendue meilleure", C.os, "petit_gras")] + [(f"an {x.an} : {x.nom}", C.lin, "mini") for x in nd.refaits[-8:]]))
        y += 20
    dw = _retour(surf, h, out, "Revenir à la liste" if de is None else "Revenir")
    if mot and y + 18 < h - 24:
        _ecrit(surf, theme.font("recit_petit"), mot, C.cendre, 34 + dw, h - 26, a - 44 - dw, bulles=bul)
    # 2. D'OU ELLE VIENT.
    pygame.draw.line(surf, C.bois, (a, 12), (a, h - 12))
    x, lw = a + 16, b - a - 30
    _titre(surf, "D'où elle vient", x, 9)
    _ecrit(surf, mini, fi.raison, C.lin, x, 30, lw, bulles=bul)
    y = 50
    if fi.pourquoi:
        qui = "Pourquoi chez vous : " if de is None else "Pourquoi chez eux : "
        causes = [arbre_lu.a_eux(p) if de is not None else p for p in fi.pourquoi]
        dw = _ecrit(surf, mini, qui, C.cendre, x, y)
        # Une cause par ligne quand la ligne est trop courte : c'est ce qu'il y a de plus interessant sur la fiche, et elle etait coupee.
        for c in [" ; ".join(causes)] if mini.size(" ; ".join(causes))[0] <= lw - dw else causes[:2]:
            _ecrit(surf, mini, c, C.os, x + dw, y, lw - dw, bulles=bul)
            y += 20
    for mot, k, col in (("S'ajoute à : " if nd.genre == "moyen" and nd.parent in vue.noeuds and vue.noeuds[nd.parent].genre == "filiere" else "Elle part de : " if fi.suite else "Née à côté de : ", nd.parent, C.ocre_jaune), (f"Partage {fi.commun} avec : " if fi.commun else "L'idée vient de : ", nd.vient, C.savoir)):
        if k in vue.noeuds:
            dw = _ecrit(surf, mini, mot, C.cendre, x, y)
            _lien(surf, vue, k, x + dw, y, lw - dw, out, col)
            y += 20
    etapes = "  ›  ".join(fi.chaine)
    reste = max(1, (h - y - 6) // 18)
    lignes = _lignes(mini, etapes, lw, reste)
    for ligne in lignes:
        _ecrit(surf, mini, ligne, C.lin, x, y, lw)
        y += 18
    aides = [(e, f) for e, f in fi.aides]
    if aides:
        bul.append(((x, y - 18 * len(lignes), lw, 18 * len(lignes)), [("Les gestes, l'un après l'autre", C.os, "petit_gras"), (etapes, C.lin, "petit")] + [(f"{e} : {f}", C.savoir, "petit") for e, f in aides]))
    # 3. CE QU'ELLE CHANGE.
    pygame.draw.line(surf, C.bois, (b, 12), (b, h - 12))
    x, lw = b + 16, w - b - 30
    _titre(surf, "Ce qu'elle change", x, 9)
    if nd.quand > 0 and nd.effet and nd.etat != "abandonnee":
        # « Pirogue de l'an 2 (+10 %) l'emporte » sur une pirogue a +15 % : chaque nombre se compare a ce que l'on faisait le jour de sa naissance.
        _ecrit(surf, theme.font_file("sans", 14), "de plus qu'avant elle", C.cendre, w - 14, 9, droite=True)
    y = 30
    if nd.etat != "abandonnee":
        part = f"{round(100 * nd.part)} %"
        pw = _ecrit(surf, gras, part, C.os, x, y)
        _ecrit(surf, mini, "du métier s'en sert", C.lin, x + pw + 6, y, lw - pw - 80, bulles=bul)
        theme.bar(surf, (x + lw - 66, y + 6, 62, 8), nd.part, TRAIT["reine"])
        y += 20
        # « En danger » menait ici, et la fiche n'en disait rien (le onzieme joueur neuf).
        peril = arbre_lu.menaces(state, me) if de is None else None
        if peril and any(vue.une.get(f.n) == n for f in peril[1]):
            _ecrit(surf, mini, f"En danger : {_vie_change(peril[0])}", C.alerte, x, y, lw, bulles=bul)
            bul.append(((x, y, lw, 18), [("Vos gens risquent de la laisser", C.alerte, "petit_gras"), (f"V{_vie_change(peril[0])[1:]}. Elle va mal avec.", C.lin, "petit")]
                        + ([(f"Pour la garder : encourager {' ou '.join(_petit(USAGES[u].nom) for u in peril[2])}.", C.savoir, "petit")] if peril[2] else [])))
            y += 18
    if nd.etat == "abandonnee":
        # « Prestige −0,4 », sur une chose que plus personne ne fait (le quatrieme joueur neuf) : elle ne change plus rien.
        plus = next((m for e in nd.effet if e[1] > 0 and (m := _jeu(*e, vue))), "")
        _ecrit(surf, mini, "Plus rien : vos gens l'ont laissée." if de is None else "Plus rien : ils l'ont laissée.", C.cendre, x, y, lw, bulles=bul)
        y += 18
        # POURQUOI (le huitieme joueur neuf : « jamais pourquoi »).
        dw = _ecrit(surf, mini, fi.laissee if de is None else arbre_lu.a_eux(fi.laissee), C.os, x, y, lw, bulles=bul)
        if fi.mieux in vue.noeuds and fi.laissee.endswith(": "):
            _lien(surf, vue, fi.mieux, x + dw, y, lw - dw, out, C.ocre_jaune)
        y += 18
        if plus:
            _ecrit(surf, mini, f"Elle donnait : {plus}", C.cendre, x, y, lw, bulles=bul)
            y += 18
    elif nd.effet:
        if nd.genre == "filiere" and not any(pct > 0 for _nom, pct in nd.effet) and nd.part >= 0.4:
            # La facon principale des champs, sans un nombre (le douzieme joueur neuf) : ce que donne tout le metier, dont elle est l'essentiel.
            mot, val = arbre_lu.effet_en_deux(metier.effet)
            if val:
                pw = _ecrit(surf, gras, val, C.bon, x, y)
                _ecrit(surf, mini, f"{mot}, avec tout le métier", C.lin, x + pw + 6, y, lw - pw - 6, bulles=bul)
                y += 18
        for nom, pct in nd.effet[:3]:
            if nd.genre == "filiere" and nom == metier.nom and pct < 0:
                # « La facon principale (57 %) : −1 % vivres des troupeaux » (le joueur neuf) : elle se compare aux autres, qui ont grandi depuis.
                _ecrit(surf, mini, "D'autres façons rendent mieux : on y vient peu à peu" if len([o for o in vue.noeuds.values() if o.metier == nd.metier and o.genre == "filiere" and not o.fin]) > 1 else "Pas mieux que ce que tout le monde sait faire", C.lin, x, y, lw, bulles=bul)
                y += 18
                continue
            mot, val = arbre_lu.effet_en_deux(_jeu(nom, pct, vue))
            if val:
                pw = _ecrit(surf, gras, val, C.bon if pct > 0 else C.mauvais, x, y)
                _ecrit(surf, mini, mot, C.lin, x + pw + 6, y, lw - pw - 6, bulles=bul)
            else:  # « +32 % les croyances », et la colonne disait « 0 prestige par an » (le cinquieme joueur neuf)
                _ecrit(surf, mini, f"{nom} : à peine {'mieux' if pct > 0 else 'moins bien'}", C.lin, x, y, lw, bulles=bul)
            bul.append(((x, y, lw, 18), [(f"{nom} : {pct:+d} % quand tous s'y seront mis".replace("-", "−"), C.os, "petit_gras"),
                                         (f"Dans le jeu : {mot} {val}" if val else "Dans le jeu : encore trop peu pour se voir", C.lin, "mini")]))
            y += 18
        if nd.part < 0.6 and y + 18 <= h - 24:  # la bulle seule le disait : le gain se lisait comme deja la (le septieme joueur neuf)
            _ecrit(surf, mini, "Quand tous ceux du métier s'y seront mis.", C.cendre, x, y, lw, bulles=bul)
            y += 18
    elif nd.quand <= 0:
        # Ce qui etait la au premier jour : rien a comparer, mais ce que son metier donne.
        mot, val = arbre_lu.effet_en_deux(metier.effet)
        _ecrit(surf, mini, f"Tout le métier donne : {mot} {val}" if val else "C'est de là que tout part", C.cendre, x, y, lw, bulles=bul)
        y += 18
    else:
        _ecrit(surf, mini, "Rien de mesuré : c'est un départ pour d'autres" if fi.sert else "Rien de plus que l'on puisse mesurer", C.cendre, x, y, lw, bulles=bul)
        y += 18
    y += 2
    for mot, lot in (("En sont nées", fi.sert), ("S'y sont ajoutés", fi.ajoute)):
        if not lot or y + 18 > h - 4:
            continue
        dw = _ecrit(surf, mini, f"{mot} : ", C.cendre, x, y)
        lw2 = _lien(surf, vue, lot[-1], x + dw, y, lw - dw - (78 if len(lot) > 1 else 0), out)
        if len(lot) > 1:  # « +3 » se lisait comme un effet (le huitieme joueur neuf)
            pw = _ecrit(surf, mini, f"et {len(lot) - 1} autre{'s' if len(lot) > 2 else ''}", C.cendre, x + dw + lw2 + 6, y)
            bul.append(((x + dw + lw2 + 2, y, pw + 10, 18), [(f"{mot} aussi", C.os, "petit_gras")] + [(vue.noeuds[s].nom, C.lin, "petit") for s in reversed(lot[:-1])]))
        y += 20
    chez = ["vous"] * vous + [f"les {c}" for c in fi.chez]
    if chez and y + 18 <= h - 2:
        _ecrit(surf, mini, "La font aussi : " + ", ".join(chez), C.cendre, x, y, lw, bulles=bul)


def _retour(surf, h: int, out: dict, mot: str = "Fermer la fiche") -> int:
    """Fermer la fiche : « il faut trouver un endroit vide de l'arbre où cliquer » (le septieme joueur neuf). Sa largeur."""
    dw = _ecrit(surf, theme.font("mini"), mot, C.braise, 14, h - 26)
    out["liens"].append(((8, h - 30, dw + 12, 24), "arbre_liste"))
    return dw


def _lignes(f, s: str, w: int, most: int) -> list:
    parts = theme.wrap(f, s, w)
    return parts if len(parts) <= most else parts[: most - 1] + [theme.fit(f, " ".join(parts[most - 1:]), w)]


def _vie_change(change: str) -> str:
    return f"votre vie {'a changé' if change.endswith(arbre_lu.AUTREFOIS) else 'change'} : {change}"


def _y_mene(e) -> str:
    """Ce qui mene a une chose qui approche : un metier a encourager, ou une matiere a trouver."""
    mot = ", ".join(e.mene)
    return mot[:1].upper() + mot[1:] if mot.startswith((arbre_lu.ENCOURAGER, arbre_lu.CONTINUER, arbre_lu.NOMBREUX, arbre_lu.FOULE)) else f"Ce qui y mène : {mot}"


def _ancien(surf, state, vue, pick: str, savoir, w: int, h: int, out: dict) -> None:
    """Le jeu demande la poterie : ce qui la donne ici."""
    mini, gras = theme.font("mini"), theme.font("mini_gras")
    metier = next((m for m in vue.metiers if m.id == savoir.metier), None)
    a = int(w * 0.36)
    _ecrit(surf, "h3", savoir.titre or savoir.geste, C.os, 14, 9, a - 24, bulles=out["bulles"])
    _retour(surf, h, out)
    if savoir.sait:
        # « Votre peuple le sait déjà », et une fiche vide (le huitieme joueur neuf) : ce que l'on peut en faire, et l'invention qui l'a donne.
        _ecrit(surf, mini, "C'est ouvert.", C.bon, 14, 36, a - 24)
        if (n := arbre_lu.porteur(state, state.viewer, pick)) in vue.noeuds:
            dw = _ecrit(surf, mini, "Grâce à : ", C.cendre, 14, 58)
            _lien(surf, vue, n, 14 + dw, 58, a - 28 - dw, out, C.ocre_jaune)
        pygame.draw.line(surf, C.bois, (a, 12), (a, h - 12))
        _titre(surf, "Ce que vous pouvez faire", a + 16, 9)
        village = arbre_lu.a_un_village(state, state.viewer)
        lignes = _lignes(mini, savoir.ouvre or "Rien de plus aujourd'hui : il en ouvre d'autres.", w - a - 40, 3)
        for i, ligne in enumerate(lignes):
            _ecrit(surf, mini, ligne, C.os, a + 16, 32 + 18 * i, w - a - 30)
        if not village and "village" in (savoir.titre + savoir.ouvre).lower():
            _ecrit(surf, mini, "Il vous faut d'abord un village : cela attendra.", C.alerte, a + 16, 36 + 18 * len(lignes), w - a - 30)
        return
    if savoir.ouvre:
        _ecrit(surf, mini, "Ce jour-là : " + savoir.ouvre[:1].lower() + savoir.ouvre[1:], C.lin, a + 16, h - 26, w - a - 30, bulles=out["bulles"])
    y = 36
    for ligne in theme.wrap(mini, "Personne ne l'étudie : cela vient le jour où vos gens en ont les gestes, et l'ont vécu.", a - 30):
        _ecrit(surf, mini, ligne, C.lin, 14, y)
        y += 18
    if metier is not None:
        vous = arbre.gens_de(state, state.viewer)
        mot = arbre_lu.y_mener(savoir.metier, savoir.ans, savoir.gens, vous, deja=savoir.metier == state.tribes[state.viewer].encourage)
        _ecrit(surf, mini, mot[:1].upper() + mot[1:], C.lin, 14, y + 4, a - 24, bulles=out["bulles"])
        # « Un peuple de 160 : atteint », et « être 1700 » dans la liste (le onzieme joueur neuf) : a quoi servent ces gens ?
        _ecrit(surf, mini, f"À {vous}, trop peu de mains pour mieux faire ce geste." if savoir.gens else "C'est la flamme, à gauche de ce métier.", C.cendre, 14, y + 22, a - 24, bulles=out["bulles"])
    pygame.draw.line(surf, C.bois, (a, 12), (a, h - 12))
    x = a + 16
    _titre(surf, "Ce qu'il faut", x, 9)
    y = 32
    for mot, ok, part in savoir.besoins:
        if y + 18 > h - 4:
            break
        theme.bar(surf, (x, y + 6, 62, 8), part, C.bon if ok else C.savoir)
        dw = _ecrit(surf, gras, "fait" if ok else f"{min(99, round(100 * part))} %", C.bon if ok else C.lin, x + 72, y)
        _ecrit(surf, mini, mot[:1].upper() + mot[1:], C.cendre if ok else C.os, x + 72 + max(44, dw + 8), y, w - x - 130, bulles=out["bulles"])
        y += 23


def _a_venir(surf, vue, e, w: int, h: int, out: dict) -> None:
    """Un geste que l'on n'a pas : ce que c'est, ce qui manque, ce qu'il changerait."""
    bul = out["bulles"]
    mini, gras = theme.font("mini"), theme.font("mini_gras")
    a, b = int(w * 0.36), int(w * 0.70)
    _ecrit(surf, "h3", e.geste[:1].upper() + e.geste[1:], C.os, 14, 9, a - 28, bulles=bul)
    _ecrit(surf, mini, f"{e.metier}  ·  vos gens ne le font pas encore", C.cendre, 14, 34, a - 26, bulles=bul)
    y = 56
    if e.dit:
        for ligne in _lignes(mini, "Ce serait : " + e.dit[:1].lower() + e.dit[1:], a - 30, 3):
            _ecrit(surf, mini, ligne, C.lin, 14, y, a - 24)
            y += 18
    if e.chez:
        _ecrit(surf, mini, "Le savent déjà : " + ", ".join(e.chez[:4]), C.savoir, 14, y + 2, a - 24, bulles=bul)
    _retour(surf, h, out)
    pygame.draw.line(surf, C.bois, (a, 12), (a, h - 12))
    x, lw = a + 16, b - a - 30
    _titre(surf, "Ce qu'il faut", x, 9)
    y = 32
    if e.a:
        theme.bar(surf, (x, y + 6, 62, 8), e.a, C.bon if e.pret else C.savoir)
        _ecrit(surf, gras, f"{min(99, round(100 * e.a))} %" if not e.pret else "prêt", C.lin, x + 72, y)
        y += 20
    manque = e.manque.replace("il faut : ", "")
    dits = [("Il ne manque " + manque if manque == arbre_lu.SUFFIT else manque[:1].upper() + manque[1:], C.os), (_y_mene(e), C.savoir)] + ([(e.monte, C.lin)] if e.monte else [])
    for mot, col in dits:
        for ligne in _lignes(mini, mot, lw, 2):
            if y + 18 <= h - 4:
                _ecrit(surf, mini, ligne, col, x, y, lw)
                y += 18
        y += 2
    pygame.draw.line(surf, C.bois, (b, 12), (b, h - 12))
    x, lw = b + 16, w - b - 30
    _titre(surf, "Ce que cela changerait", x, 9)
    y = 32
    lot = [(m, dit) for u, pct in e.effet if (m := next((m for m in vue.metiers if m.nom == u), None)) is not None and (dit := arbre_lu.dans_le_jeu(m.id, pct, m.poids, vue.village))]
    for m, dit in lot[:3]:
        quoi, combien = arbre_lu.effet_en_deux(dit)
        dw = _ecrit(surf, gras, combien, C.bon if not combien.startswith(("-", "−")) or m.id in ("porter", "vetir") else C.alerte, x, y)
        _ecrit(surf, mini, quoi, C.lin, x + dw + 8, y, lw - dw - 8, bulles=bul)
        y += 20
    if not lot:
        _ecrit(surf, mini, "Peu de chose au début. Il ouvre d'autres gestes.", C.lin, x, y, lw, bulles=bul)
        y += 20
    else:
        _ecrit(surf, mini, "Quand tous ceux du métier s'y seront mis.", C.cendre, x, y, lw, bulles=bul)
        y += 20
    if e.avant in vue.noeuds:
        dw = _ecrit(surf, mini, "Aujourd'hui, surtout : ", C.cendre, x, y + 2)
        _lien(surf, vue, e.avant, x + dw, y + 2, lw - dw, out, C.ocre_jaune)


# --- la page, et ce qui bouge -------------------------------------------------------------------------------------------------


def _reprise(nd) -> str:
    """Laissee, puis reprise : « reprise l'an 11 », « reprise 4 fois, la dernière l'an 33 »."""
    fois, an = len(nd.reprises), int(nd.reprises[-1][1])
    mot = "reprise"
    return f"laissée l'an {int(nd.reprises[0][0])}, reprise l'an {an}" if fois == 1 and nd.quand > 0 else f"{mot} l'an {an}" if fois == 1 else f"{mot} {fois} fois, la dernière l'an {an}"


def bulle(vue, n: int, raison: str = "") -> list:
    """Une invention, au survol. raison : pourquoi on l'a laissee (« abandonnée l'an 3 », et il fallait cliquer : le neuvieme joueur neuf)."""
    nd = vue.noeuds[n]
    metier = next(m.nom for m in vue.metiers if m.id == nd.metier)
    ne = "su au premier jour" if nd.quand <= 0 else f"an {nd.an}"
    etat = "presque personne ne s'en sert" if nd.etat == "essai" and nd.part < 0.005 else MOT_ETAT[nd.etat] + (f", {round(100 * nd.part)} % du métier" if nd.etat != "abandonnee" else f" l'an {int(nd.fin)}" if nd.fin else "")
    out = [(nd.nom, C.os, "petit_gras"), (f"{metier}  ·  {ne}  ·  {etat}", C.cendre, "mini"), (nd.dit[:1].upper() + nd.dit[1:], C.lin, "mini")]
    if nd.effet and nd.etat != "abandonnee":
        out.append((_effets(nd.effet, vue), C.bon if nd.effet[0][1] > 0 else C.alerte, "mini"))
    if raison:
        out.append((francais.maj(raison), C.os, "mini"))
    if nd.reprises:
        out.insert(2, (francais.maj(_reprise(nd)), C.cendre, "mini"))
    if nd.vient in vue.noeuds:
        s = vue.noeuds[nd.vient]
        out.append((f"Prend à un autre métier : {s.nom} ({_petit(next(m.nom for m in vue.metiers if m.id == s.metier))})", C.savoir, "mini"))
    if nd.copie:
        out.append(("Apprise d'un voisin", C.froid, "mini"))
    return out


def _abandon(state, lay, vue, n: int) -> str:
    if vue.noeuds[n].etat != "abandonnee":
        return ""
    mot = arbre_lu.raison_abandon(state, state.viewer if lay["de"] is None else lay["de"], n)
    return mot if lay["de"] is None else arbre_lu.a_eux(mot)


def bulle_generation(vue, n: int, g) -> list:
    """Une encoche : un geste refait meilleur, ou des gens qui ne font plus que cela."""
    out = [(g.nom, C.os, "petit_gras"), (f"{vue.noeuds[n].nom}  ·  an {g.an}", C.cendre, "mini"), (g.dit[:1].upper() + g.dit[1:], C.lin, "mini")]
    if g.effet:
        out.append((_effets(g.effet, vue), C.bon if g.effet[0][1] > 0 else C.alerte, "mini"))
    if g.copie:
        out.append(("Apprise d'un voisin", C.froid, "mini"))
    return out


_FONT = ("font de mieux en mieux", "savent faire")  # le nombre monte ou tient ; il baisse (« de mieux en mieux », sous un nombre qui tombait)


def bulle_metier(m, eux: bool = False) -> list:
    """Un metier, au survol de sa rangee : son nombre d'abord, s'il monte ou baisse et pourquoi, ce qui le fait ; puis ce qui y pousse."""
    d = round(100 * (m.part - m.avant))
    # « 4 % de vos efforts », et « vos gens s'y donnent moins » : que l'on voie le moins (le neuvieme joueur neuf).
    fin = not d and "s'y donnent" in m.cause and abs(m.part - m.avant) >= 0.001
    d, combien = d or fin, (lambda x: francais.decimal(100 * x)) if fin else (lambda x: str(round(100 * x)))
    # Des EFFORTS, pas des gens au travail (le joueur neuf : « peche 8 %, et personne ne peche au village ») ; et ce qu'ils valent a cote d'un autre.
    s = f"{combien(m.part)} % de {'leurs' if eux else 'vos'} efforts"
    if abs(m.soin - 1.0) > 0.05 and round(100 * m.part) != round(100 * m.ordinaire):  # « 2 % (un peuple ordinaire : 2 %) : ce metier rend moins »
        s += f" ({'un peuple qui a des champs' if m.id == 'cultiver' else 'un peuple ordinaire'} : {round(100 * m.ordinaire)} %)" + (f" : {'ils' if eux else 'vos gens'} y donnent {'plus' if m.soin > 1 else 'moins'} que lui, ce métier rend {'plus' if m.soin > 1 else 'moins'}" if abs(m.soin - 1.0) > 0.15 else "")
    out = [(m.nom, C.os, "petit_gras"), (s, C.lin, "mini")]
    if d:
        out.append((f"C'était {combien(m.avant)} % {m.depuis}.", C.cendre, "mini"))
    out.append((f"{francais.maj(m.effet)}" if m.effet else f"{francais.maj(m.mot)} : 0", C.bon if m.effet else C.lin, "mini"))
    if m.sens:
        out.append((f"{francais.maj(m.depuis)} : {m.hier}." + (f" Ce qui a changé : {m.cause}." if m.cause else ""), C.bon if m.sens > 0 else C.alerte, "mini"))
    if not m.effet:
        out.append((f"{'Leurs' if eux else 'Vos'} gens n'y font pas mieux, aujourd'hui, que n'importe quel peuple.", C.cendre, "mini"))
    elif m.apports:
        # Le nombre d'une invention est celui du jour ou elle est nee (« accord +3, surtout par Dons de bêtes : +5,1 » : le cinquieme joueur neuf).
        trois = ", ".join(f"{nom} ({arbre_lu.effet_en_deux(dit)[1]})" for nom, dit in m.apports[:3])
        # « +57 %, surtout par un javelot : +9 % » : d'ou vient le reste ? (le joueur neuf)
        reste = m.combien - min(3, len(m.apports))
        autres = f"{reste} autre{'s' if reste > 1 else ''} invention{'s' if reste > 1 else ''}, et des" if reste > 0 else "des"
        gestes = f"{autres} gestes que {'leurs' if eux else 'vos'} gens {_FONT[m.sens < 0]}"
        # « Surtout par un javelot (+1 %) », puis « le reste (+15 %) » : le plus gros d'abord (le dixieme joueur neuf).
        if m.reste and m.gros:
            out += [(f"Surtout ({m.reste}) : {gestes}.", C.lin, "mini"), (f"Et par (ce que chacune a apporté à sa naissance) : {trois}", C.lin, "mini")]
        else:
            out.append((f"Surtout par (ce que chacune a apporté à sa naissance) : {trois}", C.lin, "mini"))
            if m.reste:
                out.append((f"Le reste ({m.reste}) : {gestes}.", C.cendre, "mini"))
    else:
        # « Le reste (+3 %) », sans rien avant (le reste de quoi ?), puis « avant l'arbre » : « des mots du programme » (le dixieme joueur neuf).
        if m.deja:
            out.append((f"{m.deja} : ce que l'on savait déjà ici, il y a longtemps.", C.cendre, "mini"))
        debut = f"Et {m.reste} : des" if m.deja and m.reste else "Tout vient de" if not m.deja else ""
        if debut:
            out.append((f"{debut} gestes que {'leurs' if eux else 'vos'} gens {_FONT[m.sens < 0]}.", C.cendre, "mini"))
    if m.effet and m.deja and m.apports:  # « Palissade +43 %, Rempart de briques +8 % », sans un mot : la vieille partie savait deja batir
        out.append((f"Dont {m.deja} que l'on savait déjà ici, il y a longtemps.", C.cendre, "mini"))
    if m.pourquoi:
        out.append(("Ce qui y pousse : " + ", ".join(m.pourquoi[:3]), C.lin, "mini"))
    if m.fait:
        out.append((f"On y fait surtout ainsi : {m.fait}", C.cendre, "mini"))
    return out


PLAFOND = "Rien de neuf en vue ici pour l'instant : l'idée peut venir d'un autre métier, d'une autre terre ou d'un voisin."


def _en_vue(e) -> tuple:
    """Ce que ce metier peut attendre : a lire AVANT de l'encourager."""
    if e is None:
        return PLAFOND, C.cendre, "mini"
    qualite = next((e.manque[len(d):] for d in (arbre_lu.PLUS, arbre_lu.BEAUCOUP) if e.manque.startswith(d)), "")
    suite = f" ; il y faut {'un peu' if e.manque.startswith(arbre_lu.PLUS) else 'beaucoup'} plus de : {qualite}" if qualite else f" ; {e.manque}" if e.manque.startswith((arbre_lu.DABORD, arbre_lu.DES_GENS, "il faut")) else ", et rien n'y manque"
    return f"En vue ici : {e.geste}{suite}.", C.savoir, "mini"


def _attendre(state, metier: str) -> tuple:
    """Ce que cette flamme promet : le geste neuf en vue ici, et ce que la liste conseille par elle."""
    e = arbre_lu.en_vue(state, state.viewer, metier)
    autres = [x.geste for x in arbre_lu.par_elle(state, state.viewer, metier) if e is None or x.geste != e.geste][:2]
    pris = arbre_lu.a_retrouver(state, state.viewer, metier)
    return (*((f"Ils y reprendraient : {' ; '.join(_petit(x) for x in pris[:3])}.", C.savoir, "mini"),) * bool(pris), *((_en_vue(e),) if e is not None or not autres else ()), *((("Mène " + ("aussi " if e is not None else "") + "à : " + " ; ".join(x[:1].lower() + x[1:] for x in autres) + ".", C.savoir, "mini"),) if autres else ()))


def bulle_feu(m, ans: float = 0.0, laisse: str = "", manque: str = "", vue=()) -> list:
    """ans : combien d'annees ce metier a ete encourage (elles s'effacent au meme pas). laisse : celui que l'on n'encouragerait plus."""
    if m.encourage:
        depuis = f", {round(ans)} an{'s' if round(ans) > 1 else ''} en tout" if ans >= 1.0 else ""  # « depuis 7 ans », apres un an ailleurs (le onzieme joueur neuf)
        suite = "Vos gens s'y sont mis pour de bon : ils ne s'y mettront pas plus." if ans >= arbre.TENU_ANS - 0.1 else f"Plus vous tenez cette direction, plus ils s'y mettent : au plus fort dans {max(1, round(arbre.TENU_ANS - ans))} an{'s' if round(arbre.TENU_ANS - ans) > 1 else ''}."
        return [(f"Vous encouragez : {_petit(m.nom)}{depuis}", C.braise, "petit_gras"), *([(manque, C.alerte, "mini")] if manque else []), *vue, (suite, C.lin, "mini"), ("Clic : ne plus encourager.", C.cendre, "mini")]
    return [(f"Encourager : {_petit(m.nom)}", C.os, "petit_gras"), *([(manque, C.alerte, "mini")] if manque else []), *vue, ("Vos gens s'y appliquent peu à peu davantage, un peu moins ailleurs : on y invente plus, et il rend plus.", C.lin, "mini"), (f"À la place de : {laisse}. Ce que ces années ont donné s'effacera peu à peu, au même pas." if laisse else "Un seul métier à la fois ; vos gens s'y mettent davantage d'année en année.", C.cendre, "mini")]


def _page(r, state, lay, vue, pick) -> dict:
    """Tout ce qui ne bouge pas, sur une seule surface."""
    bx, by, bw, bh = lay["box"]
    vx, vy, vw, vh = lay["view"]
    cle = (lay["cam"], (bw, bh), vx - bx, lay["tab"], pick)
    hit = _GARDE.get("page")
    if hit is not None and hit["vue"] is vue and hit["cle"] == cle:
        return hit
    fond = _GARDE.get("fond")
    if fond is None or fond.get_size() != (bw, bh):
        fond = pygame.Surface((bw, bh), 0, r.screen)
        fond.fill(C.nuit)
        fond.blit(_gradient_card(bw, bh, (41, 31, 24), (20, 15, 12), 8), (0, 0))
        pygame.draw.polygon(fond, C.bois, theme.chamfer((0, 0, bw, bh), 10), 2)
        _GARDE["fond"] = fond
    surf = hit["surf"] if hit is not None and hit["surf"].get_size() == (bw, bh) else pygame.Surface((bw, bh), 0, r.screen)
    surf.blit(fond, (0, 0))
    bulles = _haut(surf, lay, vue, bx, by)
    liens: list = []
    if lay["tab"] != "nombres":
        toile, (ox, oy) = _toile(r, lay)
        cx, cy, z = lay["cam"]
        surf.blit(toile, (vx - bx, vy - by), area=pygame.Rect(round(cx * z) - ox, round(cy * zy(z)) - oy, vw, vh))
        _rappels(r, surf, lay, bx, by)
        if noeud_de(pick) in lay["world"]["noeuds"]:
            # Une invention choisie : son histoire s'allume, le reste s'efface.
            voile = pygame.Surface((vw, vh), pygame.SRCALPHA)
            voile.fill((*FOND, 190))  # a 218, « l'arbre entier devient presque noir » (le huitieme joueur neuf)
            surf.blit(voile, (vx - bx, vy - by))
            surf.set_clip((vx - bx, vy - by, vw, vh))
            _allume(surf, lay, noeud_de(pick), True, bx, by)
            surf.set_clip(None)
        savoir = arbre_lu.ancien(state, state.viewer, pick) if pick in arbre.MARQUES else None
        vise = savoir.metier if savoir is not None else ""
        bulles += _colonnes(surf, lay, vue, vise, bx, by)
        if lay["de"] is None and not any(n.quand > 0 for n in vue.noeuds.values()):
            _conseil(surf, lay, bx, by)
        gx, gy, gw, gh = lay["gauche"]
        pygame.draw.rect(surf, C.bois, (gx - bx, gy - by, gw + vw + lay["droite"][2], gh), 1)
        for x in (vx - bx - 1, vx - bx + vw):
            pygame.draw.line(surf, C.bois, (x, vy - by), (x, vy - by + vh))
        _legende(surf, lay, vue, bx, by)
        px, py, pw, ph = lay["detail"]
        bas = _bas(r, state, vue, pick, (pw, ph), lay["de"])
        surf.blit(bas["surf"], (px - bx, py - by))
        liens = [((x + px - bx, y + py - by, w, h), k) for (x, y, w, h), k in bas["liens"]]
        bulles += [((x + px - bx, y + py - by, w, h), s) for (x, y, w, h), s in bas["bulles"]]
    hit = {"vue": vue, "cle": cle, "surf": surf, "bulles": bulles, "liens": liens}
    _GARDE["page"] = hit
    return hit


CONSEIL = ("Rien de neuf encore.", "Vos gens essaient tout seuls, chacun dans son métier : plus ils s'y appliquent, plus ils y inventent.", "Laissez passer les mois. Pour pousser un métier, allumez sa flamme, à gauche.")


def _conseil(surf, lay, ox: int, oy: int) -> None:
    """Au premier jour, l'arbre est presque vide : quoi faire."""
    vx, vy, vw, vh = lay["view"]
    # A cote des noms du premier jour, jamais dessus (la fiche du tutoriel retrecit la vue).
    noms = max((x + w - lay["cam"][0] * lay["cam"][2] for x, _y, w, _h in _pose(lay["world"], lay["cam"][2])["noms"].values()), default=0)
    w = int(min(440, vw - noms - 40))
    if w < 220:
        return
    f, g = theme.font("texte"), theme.font("h3")
    lignes = [(CONSEIL[0], g, C.os)] + [(s, f, C.lin) for t in CONSEIL[1:] for s in theme.wrap(f, t, w - 36)]
    h = 22 * len(lignes) + 26
    x, y = vx - ox + vw - w - (30 if w == 440 else 14), vy - oy + (vh - h) // 2
    theme.panel(surf, (x, y, w, h), "infobulle")
    for i, (s, fo, col) in enumerate(lignes):
        _ecrit(surf, fo, s, col, x + 18, y + 12 + 22 * i)


def _allume(screen, lay, n: int, fort: bool, ex: int = 0, ey: int = 0) -> None:
    """Une invention choisie (fort) ou survolee : d'ou elle vient, jusqu'au premier jour, l'idee prise ailleurs, ce qui en est ne.
    (ex, ey) : le coin de la surface, si ce n'est pas l'ecran."""
    mo, (cx, cy, z), (vx, vy, _vw, _vh) = lay["world"], lay["cam"], lay["view"]
    po = _pose(mo, z)
    po["zx"] = z
    lot, pts = mo["noeuds"], po["points"]
    if n not in pts:
        return
    dx, dy = vx - ex - round(cx * z), vy - ey - round(cy * zy(z))
    # Les traits se comptent d'abord : les noms les evitent, puis se posent par-dessus (2026-12-29 : un nom coupe par une branche et par un autre).
    lies: list = []
    traits: list = []  # [(les points, la couleur, l'epaisseur)]

    def relie(c: list, de: int, col, col_c=None) -> None:
        px, py, _r = pts[de]
        if c[0][0] > px:
            traits.append(([(px, py), (c[0][0], py)], col, 2))
        traits.append((c, col_c or col, 2))

    k, vus = n, set()
    while k in pts and k not in vus:
        vus.add(k)
        nd = lot[k]
        if (c := _fourche(mo, po, nd)) and nd.parent not in vus:
            relie(c, nd.parent, C.ocre_jaune, C.os if k == n else None)
            lies.append((nd.parent, C.ocre_jaune))
        k = nd.parent
    for nd, but in [(lot[n], lot[n].vient)] + [(o, n) for o in lot.values() if o.vient == n]:
        c = _emprunt(mo, po, nd) if but else None
        if c:
            relie(c, but, CROISE)
            lies.append((but if nd.n == n else nd.n, CROISE))
    noms: list = []
    if fort:
        for o in lot.values():
            if o.parent == n and (c := _fourche(mo, po, o)):
                traits.append((c, C.ocre_jaune, 2))
                lies.append((o.n, C.ocre_jaune))
        # Elle vit encore : sa branche, jusqu'a aujourd'hui.
        if lot[n].genre == "filiere" and bout(mo, po, n) > pts[n][0]:
            traits.append(([(pts[n][0], pts[n][1]), (bout(mo, po, n), pts[n][1])], TRAIT[lot[n].etat], max(2, _epais(lot[n], z))))
        noms = _noms_allumes(mo, po, list(dict.fromkeys([n] + [k for k, _c in lies])), lay["view"][2] + round(cx * z), [c for c, _col, _w in traits], round(cx * z), epingles(lay))

    def efface(q) -> None:
        pygame.draw.rect(screen, _teinte(0.0), (round(q[0] + dx) - 3, round(q[1] + dy) + 1, q[2] + 6, q[3]))

    for _mot, _f, _col, _rc, la in noms:
        if la is not None:
            efface(la)
    dessus = [] if fort else _noms_sous(screen, po, traits, dx, dy)
    for c, col, w in traits:
        ps = [(x + dx, y + dy) for x, y in c]
        if len(ps) == 2:
            pygame.draw.line(screen, col, *ps, w)
        else:
            _trait(screen, ps, col, w)
    for image, ou in dessus:
        screen.blit(image, ou)
    for mot, f, col, rc, _la in noms:
        efface(rc)
        _nom(screen, f, mot, col, rc[0] + dx, rc[1] + dy)
    for k, col in reversed(lies + [(n, C.os)]):
        x, y, r = round(pts[k][0] + dx), round(pts[k][1] + dy), po["pleins"][k]
        nd = lot[k]
        _noeud(screen, nd, x, y, r + (1 if k == n else 0), _teinte(next(m.part for m in mo["vue"].metiers if m.id == nd.metier)), vif=k == n)
        ri = int(r) + (7 if k == n else 5)
        pygame.gfxdraw.aacircle(screen, x, y, ri, col)
        pygame.gfxdraw.aacircle(screen, x, y, ri - 1, col)


def _noms_sous(screen, po, traits: list, dx: int, dy: int) -> list:
    """LES NOMS QUE CES TRAITS TRAVERSENT, tels qu'ils sont a l'ecran : on les repose par-dessus. Au survol, « Champ engraissé par des bœufs » se lisait
    barre, donc abandonne (le quatrieme joueur neuf, 2026-12-29)."""
    vue, out = screen.get_clip(), []
    segs = [((a[0] + dx, a[1] + dy), (b[0] + dx, b[1] + dy)) for c, _col, _w in traits for a, b in zip(c, c[1:])]
    if not segs:
        return []
    haut, bas = min(min(a[1], b[1]) for a, b in segs), max(max(a[1], b[1]) for a, b in segs)
    for x, y, w, h in po["noms"].values():
        r = pygame.Rect(round(x + dx) - 2, round(y + dy) + 2, round(w) + 4, max(4, round(h) - 3))
        if r.bottom < haut or r.top > bas or not r.colliderect(vue) or not any(r.clipline(a, b) for a, b in segs):
            continue
        r = r.clip(vue)
        out.append((screen.subsurface(r).copy(), r.topleft))
    return out


def _coupe(rc, pts: list) -> bool:
    """Ce trait passe-t-il sur ce nom ? (Une ligne droite, non : c'est la branche ou il est pose.)"""
    r = pygame.Rect(round(rc[0]) - 2, round(rc[1]) - 1, round(rc[2]) + 4, round(rc[3]) + 2)
    return len(pts) > 2 and any(r.clipline(a, b) for a, b in zip(pts, pts[1:]))


def _noms_allumes(mo, po, qui: list, droite: int, traits: list, gauche: int = 0, bord: dict | None = None) -> list:
    """Les noms de l'histoire allumee, par-dessus le voile : le sien toujours, les autres s'ils ont la place ; de preference la ou aucun trait
    allume ne passe. Rend [(le mot, la police, la couleur, sa place, son ancienne place ou None)]. gauche : le bord de la vue. bord : les noms que
    l'ecran y tient (epingles) : « hamp au fumier », coupe, et le trait qui barrait le nom choisi (le onzieme joueur neuf, 2026-12-30)."""
    out: list = []
    lot, pts, polices = mo["noeuds"], po["points"], _polices()
    pts = {k: (pts[k][0], pts[k][1], po["pleins"][k]) for k in qui}
    pris = [(x - r - 6, y - r - 6, 2 * r + 12, 2 * r + 12) for x, y, r in pts.values()]
    for i, k in enumerate(qui):
        nd, (x, y, r) = lot[k], pts[k]
        f = theme.font("mini_gras") if i == 0 else polices["vive"]
        w, h = f.size(nd.nom)[0], f.get_height() - 3
        # Le nom reste ou il etait (son ombre, sous le voile, ne se lit pas a cote) ; ailleurs, s'il n'y a pas la place.
        la = (bord or {}).get(k) or po["noms"].get(k)
        ici = [] if la is None or la[0] < gauche else [(la[0] + (5 if la[0] > x else la[2] - w - 5 if la[0] + la[2] < x else 0), la[1])]
        choix = []
        places = [*ici, (x + r + 9, y - h / 2), (x + r + 4, y - r - h - 7), (x + r + 4, y + r + 7), (x - r - 9 - w, y - h / 2), (x - r - 4 - w, y - r - h - 7), (x - r - 4 - w, y + r + 7)]
        if x + r < gauche:  # nee hors de la vue : son nom est au bord, sur sa branche, si elle vient jusque-la
            places = [*ici, *((gauche + 7, y + p) for p in (-h / 2, -h - 5, 5) if bout(mo, po, k) > gauche + 7 + w)]
        elif i == 0:  # le sien se dit toujours : serre entre les points de son histoire, un peu plus loin d'elle
            places += [(a, y + s * (r + 7 + p * (h + 4)) - (h if s < 0 else 0)) for p in (0, 1, 2, 3) for s in (-1, 1) for a in (x + r + 4, x - w / 2, x - r - 4 - w)]
        for rang, (a, b) in enumerate(places):
            rc = (a, b, w, h)
            if a >= gauche + 2 and a + w <= max(droite, po["taille"][0]) - 2 and 0 <= b <= po["taille"][1] - h and not any(_touche((a, b - 2, w, h + 4), o, 3) for o in pris):
                choix.append((sum(_coupe(rc, t) for t in traits), rang, rc))
        if not choix and i == 0:  # nulle part ou se mettre sans rien toucher : le sien se dit quand meme, au plus pres (une histoire serree au bord de la vue)
            a = max(gauche + 7, min(x + r + 9, max(droite, po["taille"][0]) - 2 - w))
            choix = [(0, 0, (a, max(0, min(y - h / 2, po["taille"][1] - h)), w, h))]
        if choix:
            rc = min(choix)[2]
            pris.append(rc)
            out.append((nd.nom, f, C.os if i == 0 else C.lin, rc, la))
    return out


def draw(r, state, lay: dict, pick: str | None, ui: dict | None = None) -> dict:
    """L'ecran, cette image. Rend les clics que le dessin connait seul : {cle: rect} (les liens de la fiche)."""
    screen = r.screen
    vue = lay["world"]["vue"]
    n = noeud_de(pick)
    if n and n not in vue.noeuds:
        pick, n = None, 0
    page = _page(r, state, lay, vue, pick)
    bx, by, bw, bh = lay["box"]
    # Le fond de nuit, autour de la fenetre seulement (dessous, il ne se verrait pas : deux millisecondes).
    fx, fy, fw, fh = layout.backdrop_rect(*screen.get_size())
    for rect in ((fx, fy, fw, by - fy), (fx, by + bh, fw, fy + fh - by - bh), (fx, by, bx - fx, bh), (bx + bw, by, fx + fw - bx - bw, bh)):
        if rect[2] > 0 and rect[3] > 0:
            fenetres.backdrop(r, rect)
    theme.occlude((bx, by, bw, bh))
    screen.blit(page["surf"], (bx, by))
    mx, my = fenetres.pointer()

    def dans(rect) -> bool:
        return rect[0] <= mx < rect[0] + rect[2] and rect[1] <= my < rect[1] + rect[3]

    onglets(screen, lay, dans)
    for key, mot, icone in (("arbre_fiche", "Leur fiche", "peuples"), ("arbre_moi", "Votre arbre", "savoir")) if lay["retours"] else ():
        theme.button(screen, lay["retours"][key], mot, "second", True, dans(lay["retours"][key]), icon_key=icone)
    if lay["tab"] == "nombres":
        render_numbers.draw(r, state, lay, ui)
        return {}
    for key, mot in (("zoom_out", "-"), ("zoom_in", "+"), ("center", "Recentrer")):
        theme.button(screen, lay[key], mot, "second", True, dans(lay[key]), role="bouton_petit")
    vise = sous(lay, mx, my)
    lay["survol"] = vise
    if vise and vise != n:
        screen.set_clip(lay["view"])
        _allume(screen, lay, vise, False)
        screen.set_clip(None)
    # LES FLAMMES : encourager un metier.
    metiers = {m.id: m for m in vue.metiers}
    feu = ""
    for u, rect in lay["feux"].items():
        m, sur = metiers[u], dans(rect)
        x, y, w, h = rect
        if sur:
            feu = u
        if m.encourage or sur:
            pygame.draw.polygon(screen, _lerp(FOND, C.ocre, 0.9 if m.encourage else 0.45), theme.chamfer(rect, 3))
        pygame.draw.polygon(screen, C.braise if m.encourage or sur else (84, 64, 47), theme.chamfer(rect, 3), 1)
        t = max(11, min(16, h - 3))
        screen.blit(theme.icon("feu", t, C.os if m.encourage else C.braise if sur else (122, 98, 74)), (x + (w - t) // 2, y + (h - t) // 2))
    # UNE BULLE : ce que dit la souris ; jamais sous les onglets de droite, dessines apres.
    sw, sh = screen.get_size()
    rail = ((sw - layout.TAB_W - 8, 0, layout.TAB_W + 8, sh),)
    if feu:
        theme.tooltip(screen, bulle_feu(metiers[feu], arbre.tenu_de(state.tribes[state.viewer], feu), next((_petit(m.nom) for m in vue.metiers if m.encourage and m.id != feu), ""), arbre.il_manque(state, state.tribes[state.viewer], feu), _attendre(state, feu)), mx + 16, my + 18, 340, avoid=lay["feux"][feu])
    elif vise == n != 0 and coche(lay, mx, my) is None:
        pass  # sa fiche est ouverte, dessous
    elif vise:
        g = coche(lay, mx, my)
        theme.tooltip(screen, bulle_generation(vue, *g) if g is not None and g[0] == vise else bulle(vue, vise, _abandon(state, lay, vue, vise)), mx + 16, my + 18, 440, near=(mx, my), terms=False, keep=rail)
    else:
        mo, (_cx, cy, z) = lay["world"], lay["cam"]
        gx, gy, gw, gh = lay["gauche"]
        for (x, y, w, h), lignes in page["bulles"]:
            if not (gx <= mx < gx + gw and gy <= my < gy + gh) and dans((x + bx, y + by, w, h)):
                if x + bx >= lay["droite"][0] and y + by < gy + gh:
                    theme.tooltip(screen, lignes, mx + 16, my + 18, 460, near=(mx, my), terms=False, keep=rail)
                else:
                    theme.tooltip(screen, lignes, mx + 16, my + 18, 460, avoid=(x + bx, y + by, w, h), terms=False)
                break
        else:
            dx, _dy, dw, _dh = lay["droite"]
            if gy <= my < gy + gh and (gx <= mx < gx + gw or dx <= mx < dx + dw):
                for u, (ry, rh) in mo["rangs"].items():
                    y0 = gy + (ry - cy) * zy(z)
                    if y0 <= my < y0 + rh * zy(z):
                        theme.tooltip(screen, bulle_metier(metiers[u], lay["de"] is not None), mx + 16, my + 18, 420, near=(mx, my), terms=False, keep=rail, most=10)
                        break
    return {k: (x + bx, y + by, w, h) for (x, y, w, h), k in page["liens"]}


# ----------------------------------------------------------------------------------------------------------------------------
# LA BARRE DU HAUT : la derniere invention
# ----------------------------------------------------------------------------------------------------------------------------


def barre(state):
    """La derniere invention du peuple qui vit encore (None : rien encore)."""
    vue = arbre_lu.lire(state, state.viewer)
    if vue is None:
        return None
    hit = _GARDE.get("barre")
    if hit is None or hit[0] is not vue:
        hit = _GARDE["barre"] = (vue, arbre_lu.derniere(vue))
    return hit[1]


def barre_bulle(state) -> list:
    """Au survol : cette invention, et la direction que prend le peuple."""
    vue, nd = arbre_lu.lire(state, state.viewer), barre(state)
    if nd is None:
        return []
    rs = arbre_lu.resume(vue)
    metier = next(m.nom for m in vue.metiers if m.id == nd.metier)
    out = [(f"Adoptée la dernière : {nd.nom}", C.os, "petit_gras"), (f"{metier}, née l'an {nd.an}", C.cendre, "mini"),
           ("Vos gens s'appliquent surtout à : " + ", ".join(f"{_petit(m.nom)} {round(100 * m.part)} %" for m in rs.surtout[:2]), C.lin, "mini")]
    bouge = [f"{_petit(m.nom)} +{d}" for m, d in rs.monte[:1]] + [f"{_petit(m.nom)} −{-d}" for m, d in rs.baisse[:1]]
    if bouge:
        out.append((f"En {vue.metiers[0].depuis.removeprefix('il y a ')} : " + ", ".join(bouge), C.lin, "mini"))
    out.append(("Clic ou T : l'arbre des savoirs", C.braise, "mini"))
    return out


_ID = {us.nom: u for u, us in USAGES.items()}


def _jeu(nom: str, pct: int, vue=None) -> str:
    """Ce que le jeu y gagne : « prestige par an +1 » (nom : celui du metier, comme Noeud.effet le garde)."""
    u = _ID[nom]
    m = next((m for m in vue.metiers if m.id == u), None) if vue is not None else None
    if m is not None and not m.effet and pct > 0:
        return ""  # « récoltes +1 % », et la colonne de ce metier dit 0 : la part ne depasse pas le tout (le quatrieme joueur neuf)
    return arbre_lu.dans_le_jeu(u, pct, m.poids if m is not None else 1.0, vue.village if vue is not None else True, m.progres if m is not None else math.inf)


def _effets(lot: list, vue=None) -> str:
    """« prestige par an +1 » ; un changement trop petit pour le jeu se dit ainsi, jamais par un nombre que la colonne du metier dement."""
    return ",  ".join(x for e in lot if (x := _jeu(*e, vue))) or f"{lot[0][0]} : à peine {'mieux' if lot[0][1] > 0 else 'moins bien'}"
