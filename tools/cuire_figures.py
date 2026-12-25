"""LES FIGURES DE LA CARTE : les decrire et les cuire (outil : data/figures).

Une figure est une petite scene en metres (tools/figures_moteur.py l'eclaire) :
une bande en marche, un campement, un village. Elle est cuite une fois, plus
grande qu'a l'ecran, et livree avec le jeu ; src/kora/figures.py la met a la
taille et a la couleur du peuple.

usage : python tools/cuire_figures.py [nom...]   (sans nom : toutes)
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from figures_moteur import *  # noqa: F401,F403,E402
from figures_moteur import Scene, composer, cuire  # noqa: E402

PI = math.pi


# --- les gens ---------------------------------------------------------------------------------
def personne(s, x, y, cap, habit=ETOFFE, charge="", pas=0.0, k=1.0, tete=CHEVEUX, assis=False, arme="", bras="", cape=True):
    """Une personne debout, tournee vers `cap` (0 : la droite) ; `pas` : sa
    foulee (-1..1), ou l'instant de sa marche ("0" a "3" : le pied gauche
    devant, le droit qui passe, le droit devant, le gauche qui passe). Tete et
    epaules un peu fortes : a vingt points de haut, des proportions exactes ne
    se lisent pas."""
    r = s.rng
    leve = 0
    if isinstance(pas, str):
        pas, leve = {"0": (0.95, 0), "1": (0.12, -1), "2": (-0.95, 0), "3": (-0.12, 1)}[pas]
    p = s.au(x, y, cap, k * (0.95 + 0.10 * r.random()), z=0.035 if leve else 0.0)
    d = -0.42 if assis else 0.0
    f = 0.30 * pas
    if assis:
        p.capsule((0.0, 0.10, 0.36), (0.36, 0.16, 0.30), 0.09, 0.075, CUIR)
        p.capsule((0.0, -0.10, 0.36), (0.36, -0.16, 0.30), 0.09, 0.075, CUIR)
        p.capsule((0.36, 0.16, 0.30), (0.40, 0.14, 0.05), 0.07, 0.05, PEAU)
        p.capsule((0.36, -0.16, 0.30), (0.40, -0.14, 0.05), 0.07, 0.05, PEAU)
    else:
        for c, g in ((1, f), (-1, -f)):
            # la jambe levee : le genou devant, le pied derriere, haut
            h = leve == c
            ge = (g * 0.6 + (0.20 if h else 0.03), 0.10 * c, 0.50 if h else 0.42)
            pi = (-0.12 if h else g, 0.10 * c, 0.24 if h else 0.05)
            p.capsule((0.0, 0.09 * c, 0.80), ge, 0.09, 0.07, CUIR)
            p.capsule(ge, pi, 0.07, 0.055, PEAU)
    # la tunique, puis la cape par-dessus les epaules
    p.cone((0.0, 0.0, 0.52 + d), (0.02, 0.0, 1.10 + d), 0.235, 0.185, CUIR if habit == ETOFFE else habit)
    p.capsule((0.01, 0.0, 1.00 + d), (0.03, 0.0, 1.30 + d), 0.18, 0.17, habit if not cape else CUIR)
    p.capsule((0.02, -0.17, 1.36 + d), (0.02, 0.17, 1.36 + d), 0.095, 0.095, habit)
    if cape:
        p.cone((-0.07, 0.0, 0.62 + d), (-0.01, 0.0, 1.46 + d), 0.285, 0.12, habit)
    # la tete
    p.capsule((0.03, 0, 1.42 + d), (0.04, 0, 1.55 + d), 0.06, 0.06, PEAU)
    p.boule((0.06, 0, 1.66 + d), (0.115, 0.105, 0.14), PEAU)
    if tete == CHEVEUX:
        p.boule((0.0, 0, 1.70 + d), (0.145, 0.135, 0.14), CHEVEUX)
        p.boule((-0.09, 0, 1.58 + d), (0.09, 0.11, 0.15), CHEVEUX)
    elif tete:
        p.boule((0.0, 0, 1.71 + d), (0.16, 0.15, 0.14), tete)
    # les bras
    for c in (-1, 1):
        ep = (0.02, 0.22 * c, 1.36 + d)
        if arme and c < 0:
            co, ma = (0.14, 0.32 * c, 1.12 + d), (0.32, 0.30 * c, 1.22 + d)
        elif bras == "leves" or (charge == "tete" and c > 0):
            co, ma = (0.05, 0.36 * c, 1.60 + d), (0.05, 0.22 * c, 1.90 + d)
        else:
            sw = 0.20 * pas * c
            co, ma = (0.02 - sw * 0.5, 0.29 * c, 1.08 + d), (0.10 - sw, 0.27 * c, 0.86 + d)
        p.capsule(ep, co, 0.07, 0.055, habit)
        p.capsule(co, ma, 0.055, 0.045, PEAU)
    # ce qu'elle porte
    if charge == "hotte":
        p.cone((-0.34, 0, 0.82 + d), (-0.36, 0, 1.38 + d), 0.15, 0.25, VANNERIE)
        p.boule((-0.36, 0.02, 1.44 + d), (0.23, 0.22, 0.16), FOURRURE if r.random() < 0.6 else CUIR)
    elif charge == "ballot":
        p.boule((-0.34, 0, 1.20 + d), (0.21, 0.32, 0.27), FOURRURE)
        p.capsule((-0.36, -0.40, 1.50 + d), (-0.36, 0.40, 1.50 + d), 0.10, 0.10, TENTE)
    elif charge == "tete":
        p.cone((0.02, 0, 1.84 + d), (0.02, 0, 2.04 + d), 0.20, 0.29, VANNERIE)
        p.boule((0.02, 0, 2.05 + d), (0.25, 0.25, 0.10), EPI)
    elif charge == "peau":
        p.capsule((-0.12, -0.34, 1.52 + d), (-0.12, 0.34, 1.52 + d), 0.12, 0.12, FOURRURE)
    if arme == "lance":
        p.capsule((0.26, -0.31, 0.10), (0.36, -0.31, 2.30), 0.026, 0.022, BOIS)
        p.cone((0.36, -0.31, 2.28), (0.375, -0.31, 2.58), 0.06, 0.005, PIERRE)
    elif arme == "bronze":
        p.capsule((0.26, -0.31, 0.10), (0.36, -0.31, 2.30), 0.026, 0.022, BOIS)
        p.cone((0.36, -0.31, 2.28), (0.375, -0.31, 2.62), 0.065, 0.005, BRONZE)
    elif arme == "baton":
        p.capsule((0.30, -0.31, 0.05), (0.32, -0.31, 1.75), 0.028, 0.028, BOIS)
    return p


def bouclier(p, mat=ETOFFE, r=0.40):
    """Un bouclier rond au bras gauche (repere de la personne)."""
    p.cone((0.20, 0.34, 1.02), (0.27, 0.37, 1.02), r, r * 0.92, mat)
    p.boule((0.28, 0.375, 1.02), (0.09, 0.10, 0.10), BOIS)


def chien(s, x, y, cap, k=1.0, pas=1.0):
    p = s.au(x, y, cap, k)
    p.capsule((-0.30, 0, 0.44), (0.22, 0, 0.48), 0.12, 0.15, POIL)
    p.capsule((0.26, 0, 0.52), (0.44, 0, 0.68), 0.09, 0.08, POIL)
    p.boule((0.50, 0, 0.72), (0.14, 0.085, 0.09), POIL)
    for a, b in ((-0.28, 0.1), (-0.28, -0.1), (0.2, 0.1), (0.2, -0.1)):
        p.capsule((a, b, 0.40), (a + 0.11 * pas * (1 if (b > 0) == (a > 0) else -1), b, 0.04), 0.05, 0.035, POIL)
    p.capsule((-0.38, 0, 0.50), (-0.62, 0, 0.72), 0.04, 0.03, POIL)


def travois(s, x, y, cap, k=1.0, pas=1.0):
    """Un chien tire deux perches chargees de peaux."""
    chien(s, x, y, cap, k * 1.15, pas)
    p = s.au(x, y, cap, k)
    for c in (-1, 1):
        p.capsule((0.30, 0.13 * c, 0.66), (-1.75, 0.46 * c, 0.04), 0.035, 0.03, BOIS)
    p.capsule((-0.75, -0.34, 0.42), (-0.75, 0.34, 0.42), 0.03, 0.03, BOIS)
    p.capsule((-1.25, -0.42, 0.26), (-1.25, 0.42, 0.26), 0.03, 0.03, BOIS)
    p.boule((-0.98, 0.0, 0.50), (0.42, 0.34, 0.22), FOURRURE)
    p.capsule((-0.72, -0.32, 0.62), (-0.72, 0.32, 0.62), 0.12, 0.12, TENTE)


def drapeau(s, x, y, z, L, H, mat=ETOFFE, n=7, vent=0.0, amp=0.09, pend=0.10, phase=0.0, pointe=False):
    """Une etoffe qui flotte vers la droite, prise a une hampe en (x, y)."""
    for i in range(n):
        a, b = i / n, (i + 1) / n
        ya, yb = amp * a ** 0.6 * math.sin(6.0 * a + phase), amp * b ** 0.6 * math.sin(6.0 * b + phase)
        h0 = H * (1 - 0.75 * a) if pointe else H
        s.toile(
            (x + L * a * math.cos(vent), y + L * a * math.sin(vent) + ya, z - pend * a * a - (H - h0) * 0.5),
            (L * (b - a) * math.cos(vent), L * (b - a) * math.sin(vent) + yb - ya, -pend * (b * b - a * a)),
            (0.0, 0.0, -h0), mat,
        )


def etendard(s, x, y, h=3.0, L=1.0, H=0.62, chef=False, k=1.0, onde=0.6):
    """La hampe et l'etoffe du peuple ; celle du chef : plus haute, a deux
    pans, coiffee de bois de cerf dores."""
    p = s.au(x, y, 0, k)
    p.capsule((0, 0, 0), (0, 0, h), 0.045, 0.036, BOIS)
    drapeau(p, 0.02, 0, h - 0.10, L, H, phase=onde)
    if chef:
        p.toile((0.02, -0.01, h - 0.10 - H * 0.42), (L * 0.55, 0.0, -0.03), (0, 0, -H * 0.16), OR)
        p.boule((0, 0, h + 0.10), 0.13, OR)
        for c in (-1, 1):
            p.capsule((0, 0, h + 0.10), (0.26 * c, 0, h + 0.30), 0.045, 0.035, OR)
            p.capsule((0.26 * c, 0, h + 0.30), (0.30 * c, 0, h + 0.62), 0.035, 0.018, OR)
            p.capsule((0.27 * c, 0, h + 0.36), (0.46 * c, 0, h + 0.50), 0.03, 0.015, OR)


# --- la bande en marche -------------------------------------------------------------------------
CHARGES = ("hotte", "ballot", "", "tete", "peau", "hotte", "", "ballot", "hotte", "")
HABITS = (ETOFFE, ETOFFE, LIN, ETOFFE, ETOFFE, CUIR, ETOFFE, LIN, ETOFFE, CUIR)


def marche(taille=1, cap=0.0, chef=False, seed=3, phase=0):
    """Des gens charges qui marchent vers `cap` ; taille 0, 1, 2 ; `phase`
    (0..3) : l'instant du pas ; chacun a le sien."""
    s = Scene(seed)
    n = (3, 5, 8)[taille]
    file = {
        0: [(0.62, 0.0), (-0.12, 0.42), (-0.30, -0.42)],
        1: [(1.05, 0.10), (0.35, -0.42), (0.20, 0.50), (-0.55, -0.12), (-0.75, 0.66)],
        2: [(1.55, 0.10), (0.92, -0.50), (0.80, 0.48), (0.10, -0.06), (0.05, 0.92), (-0.62, -0.62), (-0.72, 0.40), (-1.35, -0.05)],
    }[taille]
    g = s.au(0, 0, cap)
    for i in range(n):
        x, y = file[i]
        x, y = x + 0.10 * (s.rng.random() - 0.5), y + 0.10 * (s.rng.random() - 0.5)
        enfant = i == n - 1 and taille > 0
        personne(
            g, x, y, 0.25 * (s.rng.random() - 0.5), habit=HABITS[i], charge="" if i == 0 or enfant else CHARGES[(i + taille) % 10],
            pas=str((phase + (0, 2, 1, 3, 2, 0, 3, 1)[i]) % 4), k=0.68 if enfant else 1.0, arme="lance" if i == 0 else ("baton" if i == 3 else ""),
        )
    if taille == 2:
        travois(g, -1.6, 0.95, 0.0, pas=(1, 0, -1, 0)[phase])
    q = g.pt((0.55 if taille else 0.1, 0.02 if taille else 0.1, 0))
    etendard(s, q[0], q[1], h=3.35 if chef else 2.75, L=1.30 if chef else 1.00, H=0.84 if chef else 0.62, chef=chef, onde=0.6 + phase * PI / 2)
    return s


# --- le campement ---------------------------------------------------------------------------------
def tente(s, x, y, cap, r=1.45, h=2.35, galon=True, k=1.0):
    """Une tente de peaux sur des perches ; `cap` : ou regarde l'entree."""
    p = s.au(x, y, cap, k * (0.94 + 0.12 * s.rng.random()))
    p.cone((0, 0, 0), (0, 0, h), r, 0.10, TENTE)
    p.cone((0, 0, 0), (0, 0, 0.10), r * 1.05, r * 0.97, TERRE)
    if galon:
        z0, z1 = h * 0.60, h * 0.76
        p.cone((0, 0, z0), (0, 0, z1), (r - 0.10) * (1 - z0 / h) + 0.125, (r - 0.10) * (1 - z1 / h) + 0.125, ETOFFE)
    for i in range(7):
        a = i * 2 * PI / 7 + 0.3 + 0.3 * s.rng.random()
        e = 0.34 + 0.14 * s.rng.random()
        p.capsule((0.05 * math.cos(a), 0.05 * math.sin(a), h - 0.12), (e * math.cos(a), e * math.sin(a), h + 0.52 + 0.2 * s.rng.random()), 0.030, 0.022, BOIS)
    # l'entree : une fente noire, un pan rabattu de cote
    e = math.atan2(h, r - 0.1)
    c, sn = math.cos(e), math.sin(e)
    u = r * 0.985
    p.toile((u + 0.03, -0.44, 0.0), (0, 0.80, 0), (-1.30 * c, 0.40, 1.30 * sn), CHARBON, tri=True)
    p.toile((u + 0.05, 0.34, 0.0), (0.10, 0.40, 0.0), (-1.32 * c, -0.36, 1.32 * sn), LIN, tri=True)


def feu(s, x, y, k=1.0, mort=False):
    p = s.au(x, y, 0, k)
    for i in range(8):
        a = i * PI / 4 + 0.2 * s.rng.random()
        p.boule((0.44 * math.cos(a), 0.44 * math.sin(a), 0.07), (0.15, 0.12, 0.11), PIERRE, z=a)
    p.boule((0, 0, 0.0), (0.38, 0.38, 0.05), CHARBON)
    for i in range(5):
        a = i * 2 * PI / 5
        p.capsule((0.36 * math.cos(a), 0.36 * math.sin(a), 0.07), (0.02, 0.02, 0.30), 0.055, 0.045, CHARBON if i % 2 else BOIS)
    if not mort:
        for dx, dy, r, h, px in ((0, 0.04, 0.17, 1.02, 0.10), (-0.15, 0.03, 0.13, 0.66, 0.02), (0.16, 0.0, 0.13, 0.74, 0.10), (0.02, -0.12, 0.14, 0.56, 0.0), (-0.06, -0.08, 0.10, 0.86, 0.12)):
            p.capsule((dx, dy, 0.16), (dx + px, dy, h), r, 0.012, BRAISE)


def sechoir(s, x, y, cap, k=1.0):
    """Un cadre de perches ou sechent des peaux."""
    p = s.au(x, y, cap, k)
    for c in (-0.8, 0.8):
        p.capsule((c, 0, 0), (c, 0, 1.45), 0.045, 0.04, BOIS)
    p.capsule((-0.95, 0, 1.40), (0.95, 0, 1.40), 0.04, 0.04, BOIS)
    p.toile((-0.66, 0.02, 1.36), (0.58, 0, 0), (0.03, 0.10, -0.85), FOURRURE)
    p.toile((0.06, 0.02, 1.36), (0.56, 0, 0), (-0.03, 0.10, -0.70), CUIR)


def fagot(s, x, y, cap, k=1.0):
    p = s.au(x, y, cap, k)
    for i, (b, z) in enumerate(((-0.2, 0.09), (0.0, 0.09), (0.2, 0.09), (-0.1, 0.25), (0.1, 0.25), (0, 0.41))):
        p.capsule((-0.55, b, z), (0.55, b + 0.03, z), 0.095, 0.085, BOIS)


def camp(taille=1, chef=False, seed=5, vide=False):
    """Des tentes de peaux autour d'un feu ; taille 0, 1, 2."""
    s = Scene(seed)
    tentes = {
        0: [(-1.25, 0.95, -0.9, 1.0), (1.45, 0.85, -2.2, 0.95)],
        1: [(-2.05, 0.35, -0.5, 1.0), (0.05, 1.85, -1.5, 1.06), (2.15, 0.45, -2.7, 0.98)],
        2: [(-2.75, 0.05, -0.3, 1.0), (-1.25, 1.95, -1.1, 1.06), (1.15, 2.05, -1.9, 1.0), (2.85, 0.25, -2.8, 1.05), (-3.0, 2.55, -0.9, 0.86)],
    }[taille]
    s.terre(0, 0.45, 2.9 + 0.75 * taille, 2.3 + 0.55 * taille, 0, 0.72)
    for x, y, c, k in tentes:
        tente(s, x, y, c, k=k)
    fy = -0.95 if taille else -0.75
    feu(s, 0.05, fy, 1.25)
    s.feu = (0.05, fy, 0.75)
    gens = [(-0.95, fy - 0.25, 0.3, ETOFFE), (0.95, fy + 0.15, 2.9, CUIR), (-0.35, fy - 1.0, 1.3, ETOFFE)][: 2 + (taille > 0)]
    for x, y, c, h in gens:
        personne(s, x, y, c, habit=h, assis=True, k=1.12)
    if taille:
        personne(s, 1.55, fy - 0.55, 2.4, habit=ETOFFE, charge="tete", k=1.12)
        fagot(s, -2.35, -1.25, 0.5)
    if taille == 2:
        sechoir(s, 2.75, -1.55, -0.3, 1.1)
        personne(s, -2.0, -2.0, 0.9, habit=LIN, k=1.1)
        chien(s, 0.95, -2.15, 2.6)
    ex, ey = {0: (0.1, 0.5), 1: (-1.0, 1.0), 2: (-0.05, 0.75)}[taille]
    etendard(s, ex, ey, h=4.1 if chef else 3.5, L=1.75 if chef else 1.15, H=1.05 if chef else 0.70, chef=chef, k=1.12)
    return s


def campement():
    """Le lieu : une tente vide, son bois, un feu eteint (sites "camp")."""
    s = Scene(9)
    s.terre(0.1, 0.0, 2.2, 1.7, 0, 0.7)
    tente(s, -0.45, 0.35, -1.0)
    feu(s, 1.30, -0.75, 1.0, mort=True)
    fagot(s, 1.35, 0.55, 0.4)
    return s


def cache():
    """Une fosse couverte de rondins et de pierres, un piquet a la couleur du peuple."""
    s = Scene(12)
    s.terre(0, 0, 1.5, 1.2, 0, 0.85)
    for i in range(7):
        s.capsule((-0.72 + 0.24 * i, -0.62, 0.16 + 0.03 * (i % 2)), (-0.66 + 0.24 * i, 0.66, 0.16), 0.115, 0.105, BOIS)
    for i in range(11):
        a = i * 2 * PI / 11
        s.boule((0.98 * math.cos(a), 0.86 * math.sin(a), 0.10), (0.24, 0.19, 0.17), PIERRE, z=a)
    s.boule((0.25, 0.05, 0.36), (0.30, 0.24, 0.18), PIERRE)
    s.boule((-0.25, -0.18, 0.34), (0.24, 0.22, 0.15), PIERRE)
    s.capsule((-0.95, 0.62, 0), (-0.95, 0.62, 1.75), 0.05, 0.045, BOIS)
    drapeau(s, -0.93, 0.62, 1.72, 0.80, 0.50, phase=0.8, amp=0.06)
    return s


# --- la troupe de guerre ------------------------------------------------------------------------------
def troupe(cap=0.0, seed=8, bronze=False, taille=1, phase=0):
    s = Scene(seed)
    g = s.au(0, 0, cap)
    rangs = [(0.85, -0.72), (0.95, 0.02), (0.85, 0.76), (0.05, -0.40), (0.05, 0.42), (-0.72, -0.72), (-0.72, 0.05), (-0.72, 0.78)]
    for i, (x, y) in enumerate(rangs[: 5 + 3 * (taille > 0)]):
        x, y = x + 0.08 * (s.rng.random() - 0.5), y + 0.08 * (s.rng.random() - 0.5)
        p = personne(
            g, x, y, 0.12 * (s.rng.random() - 0.5), habit=(CUIR, FOURRURE, CUIR, LIN)[i % 4], arme="bronze" if bronze else "lance",
            pas=str((phase + (0, 2, 1, 2, 0, 3, 1, 2)[i]) % 4), tete=(FOURRURE if i % 3 else CHEVEUX) if not bronze else (BRONZE if i % 3 else CHEVEUX), cape=False,
        )
        bouclier(p, r=0.43)
        p.cone((0.02, 0, 0.96), (0.02, 0, 1.08), 0.205, 0.20, ETOFFE)
    q = g.pt((0.42, 0.02, 0))
    etendard(s, q[0], q[1], h=3.5, L=1.15, H=0.62, onde=0.6 + phase * PI / 2)
    return s


# --- les villages ----------------------------------------------------------------------------------------
def hutte(s, x, y, cap, r=1.75, k=1.0, h=1.25, toit=2.3, age=0.4):
    """Une hutte ronde : un mur de torchis, un grand toit de chaume (`age` :
    dore, ou gris et moussu, un peu affaisse)."""
    p = s.au(x, y, cap, k)
    p.v = age
    toit *= (0.92 + 0.26 * s.rng.random()) * (1.06 - 0.20 * age)
    p.cone((0, 0, 0), (0, 0, h + 0.15), r, r * 0.97, TORCHIS)
    e = r * (1.32 + 0.10 * s.rng.random())
    z = h * 0.80
    # le faite n'est pas droit au-dessus du milieu
    dx, dy = 0.22 * (s.rng.random() - 0.5) * (1 + age), 0.22 * (s.rng.random() - 0.5) * (1 + age)
    p.cone((0, 0, z), (dx * 0.5, dy * 0.5, z + toit * 0.52), e, e * 0.52, CHAUME)
    p.cone((dx * 0.4, dy * 0.4, z + toit * 0.44), (dx, dy, z + toit), e * 0.60, 0.10, CHAUME)
    p.cone((dx, dy, z + toit * 0.90), (dx, dy, z + toit * 1.12), 0.30, 0.10, VANNERIE)
    # la frange du chaume : des bottes inegales au bord
    n = 18
    for i in range(n):
        a = (i + 0.6 * s.rng.random()) * 2 * PI / n
        q = e * (0.98 + 0.07 * s.rng.random())
        p.boule((q * math.cos(a), q * math.sin(a), z + 0.05 - 0.10 * age * s.rng.random()), (0.15, 0.32, 0.10), CHAUME, z=a)
    # la porte, son auvent
    p.boite((r * 0.99, 0, 0.55), (0.06, 0.42, 0.60), CHARBON)
    for c in (-1, 1):
        p.capsule((r * 1.03, 0.47 * c, 0), (r * 1.03, 0.47 * c, 1.20), 0.07, 0.07, BOIS)


def longue(s, x, y, cap, L=3.4, l=1.6, h=1.35, toit=1.75, k=1.0, mat=CHAUME, age=None):
    """Une maison longue : quatre murs, un toit a deux pans."""
    p = s.au(x, y, cap, k)
    p.v = age
    p.boite((0, 0, h / 2), (L, l, h / 2), TORCHIS)
    d, g = 0.55, 0.45
    zb = h - 0.28
    for c in (-1, 1):
        for a, b in ((0.0, 0.55), (0.48, 1.0)):
            ya, za = (l + d) * (1 - a), zb + (toit + 0.28) * a
            yb, zb2 = (l + d) * (1 - b), zb + (toit + 0.28) * b
            up = 0.07 if a == 0 else 0.0
            p.toile((-(L + g), c * yb, zb2 + 0.12 - up), (2 * (L + g), 0, 0), (0, c * (ya - yb), za - zb2), mat)
    for c in (-1, 1):
        p.toile((c * L, -l, h - 0.02), (0, 2 * l, 0), (0, l, toit), TORCHIS, tri=True)
        p.capsule((c * (L + g), -(l + d), zb), (c * (L + g - 0.1), 0.12, h + toit + 0.35), 0.07, 0.06, BOIS)
        p.capsule((c * (L + g), (l + d), zb), (c * (L + g - 0.1), -0.12, h + toit + 0.35), 0.07, 0.06, BOIS)
    p.capsule((-(L + g), 0, h + toit + 0.12), ((L + g), 0, h + toit + 0.12), 0.17, 0.17, VANNERIE)
    p.boite((L * 0.15, -l, 0.55), (0.45, 0.05, 0.60), CHARBON)


def grenier(s, x, y, k=1.0, cap=0.0):
    """Le grenier : une haute jarre de terre claire sur pilotis, un petit
    chapeau de chaume, une echelle ; rien d'autre au village n'a cette forme."""
    p = s.au(x, y, cap, k)
    p.v = 0.15
    for a in range(6):
        c, q = math.cos(a * PI / 3), math.sin(a * PI / 3)
        p.capsule((0.84 * c, 0.84 * q, 0), (0.84 * c, 0.84 * q, 1.05), 0.10, 0.10, BOIS)
        p.cone((0.84 * c, 0.84 * q, 0.86), (0.84 * c, 0.84 * q, 0.95), 0.24, 0.24, PIERRE)
    p.cone((0, 0, 1.02), (0, 0, 1.18), 1.22, 1.22, BOIS)
    p.cone((0, 0, 1.18), (0, 0, 1.95), 0.92, 1.18, OS)
    p.cone((0, 0, 1.95), (0, 0, 2.95), 1.18, 0.98, OS)
    for z, q in ((1.50, 1.05), (2.05, 1.18), (2.55, 1.08)):
        p.cone((0, 0, z), (0, 0, z + 0.09), q + 0.02, q + 0.02, BOIS)
    p.cone((0, 0, 2.86), (0, 0, 4.00), 1.38, 0.08, CHAUME)
    p.boule((0, 0, 4.02), 0.15, VANNERIE)
    for c in (-0.20, 0.20):
        p.capsule((0.55 + c, -1.95, 0), (0.18 + c, -1.10, 2.30), 0.055, 0.05, BOIS)
    for i in range(5):
        t = (i + 0.7) / 5.6
        p.capsule((0.35 - 0.37 * t, -1.95 + 0.85 * t, 2.30 * t), (0.75 - 0.37 * t, -1.95 + 0.85 * t, 2.30 * t), 0.045, 0.045, BOIS)


def contour(rx, ry, seed=0):
    """Une enceinte n'est pas un cercle : un rayon qui ondule."""
    f = [(2, 0.050, 0.9), (3, 0.045, 2.1), (5, 0.022, 0.4)]

    def r(a, plus=0.0):
        k = 1.0 + sum(m * math.sin(n * a + p + seed) for n, m, p in f)
        return (rx * k + plus) * math.cos(a), (ry * k + plus) * math.sin(a)

    return r


def enceinte(disques, marge=1.5, seed=0):
    """L'enceinte d'un village epouse ses maisons (disques : x, y, rayon) :
    au plus pres, arrondie, un peu irreguliere."""
    n = 96
    ang = np.arange(n) * 2 * PI / n
    R = np.full(n, 3.0)
    for x, y, q in disques:
        q = q + marge
        long, cote = x * np.cos(ang) + y * np.sin(ang), np.abs(-x * np.sin(ang) + y * np.cos(ang))
        R = np.maximum(R, np.where((cote < q) & (long > -q), long + np.sqrt(np.maximum(q * q - cote * cote, 0)), 0))
    vrai = R.copy()
    # pas de rentrant profond : la corde entre deux saillants
    for d in range(1, n // 5):
        R = np.maximum(R, 0.5 * (np.roll(vrai, d) + np.roll(vrai, -d)) * (0.98 - 0.010 * d))
    for _ in range(10):
        R = np.maximum(0.25 * np.roll(R, 1) + 0.5 * R + 0.25 * np.roll(R, -1), vrai * 0.97)
    R = R * (1 + 0.022 * np.sin(3 * ang + seed) + 0.016 * np.sin(7 * ang + 2 * seed))

    def r(a, plus=0.0):
        t = (a / (2 * PI) * n) % n
        i = int(t)
        q = R[i % n] * (1 - (t - i)) + R[(i + 1) % n] * (t - i) + plus
        return q * math.cos(a), q * math.sin(a)

    return r


def palissade(s, r, niveau=1, porte=-PI / 2 + 0.12, h=2.0, pas=0.46):
    """Des pieux inegaux ; niveau 2 : une seconde rangee ; 3 : un fosse et sa levee."""
    ouvert = 1.05

    def loin(a):
        """La distance de l'angle `a` au milieu de la porte, en metres."""
        return abs((a - porte + PI) % (2 * PI) - PI) * math.hypot(*r(porte))

    for rang in range(min(2, niveau)):
        a = 0.0
        while a < 2 * PI:
            x, y = r(a, 1.35 * rang)
            if loin(a) > ouvert:
                b, c = 0.16 * (s.rng.random() - 0.5), 0.16 * (s.rng.random() - 0.5)
                hh = h * (0.80 + 0.34 * s.rng.random()) * (1.0 if rang == 0 else 0.72)
                e = 0.15 + 0.06 * s.rng.random()
                s.capsule((x, y, 0), (x + b, y + c, hh - 0.10), e, e * 0.92, BOIS)
                s.cone((x + b, y + c, hh - 0.12), (x + b * 1.1, y + c * 1.1, hh + 0.24), e * 0.88, 0.02, BOIS)
            x2, y2 = r(a + 0.01, 1.35 * rang)
            a += 0.01 * pas * (0.85 + 0.3 * s.rng.random()) / math.hypot(x2 - x, y2 - y)
        if rang == 0:
            g = [r(porte + c * 1.25 / math.hypot(*r(porte))) for c in (-1, 1)]
            for q in g:
                s.capsule((*q, 0), (*q, h + 0.8), 0.22, 0.20, BOIS)
            s.capsule((*g[0], h + 0.40), (*g[1], h + 0.40), 0.15, 0.15, BOIS)
    if niveau >= 3:
        n = 90
        for i in range(n):
            a = i * 2 * PI / n
            if loin(a) < 1.7:
                continue
            # Un fosse d'ombre, une levee basse que l'herbe reprend : de la terre
            # remuee, pas un anneau clair autour du village.
            (x, y), (x2, y2) = r(a, 2.45), r(a + 0.02, 2.45)
            t = math.atan2(y2 - y, x2 - x)
            L = 3.4 * 2 * PI * math.hypot(x, y) / n
            f = 0.75 + 0.25 * math.sin(5 * a + 1.3) * math.sin(3 * a)
            s.terre(x, y, L, 0.95, t, 0.90, 0.75, -0.70 * f)
            x, y = r(a, 3.45)
            s.terre(x, y, L, 1.05, t, 0.42 * f, 0.10, 0.55 * f)


def enclos(s, x, y, r, n=15, betes=4, cap=0.0):
    """Un petit enclos de branches et ses chevres."""
    p = s.au(x, y, cap)
    p.terre(0, 0, r * 1.25, r * 1.05, 0, 0.85, 0.30)
    q = [(r * (1.18 + 0.10 * math.sin(3 * a)) * math.cos(a), r * (0.90 + 0.08 * math.sin(2 * a + 1)) * math.sin(a)) for a in (i * 2 * PI / n for i in range(n + 1))]
    for i in range(n):
        p.capsule((*q[i], 0), (*q[i], 0.80 + 0.25 * s.rng.random()), 0.075, 0.06, BOIS)
        if i:
            for z in (0.35, 0.70):
                p.capsule((*q[i], z), (*q[i + 1], z + 0.08 * (s.rng.random() - 0.5)), 0.05, 0.05, BOIS)
    for i in range(betes):
        a = i * 2.2 + 0.5
        q = p.au(0.55 * r * math.cos(a), 0.5 * r * math.sin(a), a * 1.7, 1.15)
        m = (LIN, POIL, CHEVEUX)[i % 3]
        q.capsule((-0.3, 0, 0.5), (0.28, 0, 0.52), 0.18, 0.17, m)
        q.capsule((0.34, 0, 0.62), (0.52, 0, 0.78), 0.09, 0.08, m)
        for c in (-0.25, 0.25):
            q.capsule((c, 0.08, 0.4), (c, 0.08, 0), 0.05, 0.04, m)
            q.capsule((c, -0.08, 0.4), (c, -0.08, 0), 0.05, 0.04, m)


# LE VILLAGE POUSSE : un plan (PLANS) dit ou va chaque maison, dans l'ordre ou
# elle est batie ; un village plus gros a les memes maisons, et les suivantes.
# Le jeu choisit le plan d'un village une fois pour toutes (figures.plan_de).
PLANS = ("place", "rue", "grappes", "croissant")
MAISONS = (4, 7, 12, 18)


def disques(m):
    """Une maison, en disques (sa place au sol)."""
    x, y, cap, k, genre = m[:5]
    if genre == "longue":
        L, q = 2.35 * k, 1.75 * k
        return [(x + L * t * math.cos(cap), y + L * t * math.sin(cap), q) for t in (-0.8, 0.0, 0.8)]
    return [(x, y, 2.30 * k)]


def plan(v):
    """(les choses du village dans l'ordre : (rang, genre, ...), le sentier)."""
    rng = np.random.default_rng(311 + 17 * v)
    nom = PLANS[v]
    chemin = {
        "place": [(0.3, 0.2), (0.9, -3.4), (-0.4, -6.6), (-2.6, -10.2), (-6.4, -13.4), (-11.0, -15.4)],
        "rue": [(-17.0, -4.6), (-11.5, -2.2), (-6.0, -1.7), (0.0, 0.0), (5.5, 0.5), (10.5, 2.8), (16.5, 3.2)],
        "grappes": [(-15.0, 3.0), (-8.5, 0.9), (-2.5, -1.8), (3.0, -4.6), (6.6, -9.0), (7.4, -14.0)],
        "croissant": [(13.5, -9.6), (8.0, -5.8), (2.0, -3.6), (-3.8, -3.2), (-9.5, -5.6), (-14.0, -10.0)],
    }[nom]
    coeurs = [(-4.0, 3.2), (4.4, 0.8), (-0.4, 8.4), (-8.2, -4.0)]
    ordre = (0, 0, 0, 1, 1, 0, 1, 2, 1, 2, 0, 2, 3, 3, 2, 3, 1, 3)
    pris, choses = [], []

    def au_chemin(x, y):
        best = 9e9, 0, 0
        for (ax, ay), (bx, by) in zip(chemin, chemin[1:]):
            t = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
            q = ax + t * (bx - ax), ay + t * (by - ay)
            best = min(best, (math.hypot(x - q[0], y - q[1]), *q))
        return best

    def libre(ds, serre=0.93, sentier=0.55):
        if any(math.hypot(x - a, y - b) < (q + c) * serre for x, y, q in ds for a, b, c in pris):
            return False
        return all(au_chemin(x, y)[0] > q + sentier for x, y, q in ds)

    def poser(rang, i, genre, k):
        best = None
        for _ in range(500):
            R = 2.3 * k
            if nom == "place":
                a, d = rng.random() * 2 * PI, 2.7 + R + rng.random() * (0.8 + 0.42 * i)
                x, y, but = d * math.cos(a) * 1.10, d * math.sin(a), (0.0, 0.0)
                cout = d + 1.6 * rng.random()
            elif nom == "rue":
                t = (rng.random() - 0.5) * (7 + 1.5 * i)
                rangee = 0 if i < 9 else int(rng.random() * 2)
                c = 1 if rng.random() < 0.5 else -1
                x, y = t, float(np.interp(t, [q[0] for q in chemin], [q[1] for q in chemin])) + c * (R * 0.95 + 0.6 + rng.random() * 0.9 + rangee * 4.4)
                but = au_chemin(x, y)[1:]
                cout = abs(t) + 1.4 * rangee + 1.5 * rng.random()
            elif nom == "grappes":
                cx, cy = coeurs[ordre[i % 18]]
                a, d = rng.random() * 2 * PI, 1.0 + R + rng.random() * 2.4
                x, y, but = cx + d * math.cos(a), cy + d * math.sin(a), (cx, cy)
                cout = d + 1.2 * rng.random()
            else:
                a, d = (0.06 + 0.88 * rng.random()) * PI, 8.2 + rng.random() * (0.8 + 0.34 * i)
                x, y, but = d * math.cos(a) * 1.18, d * math.sin(a) - 5.2, (0.0, -4.4)
                cout = abs(a - PI * 0.52) * (5.0 - 0.18 * i) + 0.8 * (d - 8.2) + 1.8 * rng.random()
            cap = math.atan2(but[1] - y, but[0] - x) + 0.5 * (rng.random() - 0.5)
            if genre == "longue":
                cap += PI / 2
            m = (x, y, cap, k, genre)
            if libre(disques(m)) and (best is None or cout < best[0]):
                best = (cout, m)
        if best is None:
            return
        pris.extend(disques(best[1]))
        choses.append((rang, *best[1], float(np.clip(1.05 - 0.052 * i + 0.55 * (rng.random() - 0.5), 0.0, 1.0))))

    def autour(rang, genre, q, pres, loin):
        """Le grenier, l'enclos : au bord, pres des maisons."""
        best = None
        for _ in range(500):
            a, d = rng.random() * 2 * PI, pres + rng.random() * (loin - pres)
            x, y = d * math.cos(a) * 1.15, d * math.sin(a)
            if libre([(x, y, q)], 0.98, 0.25):
                cout = d + 2.0 * rng.random() + min(math.hypot(x - a_, y - b_) for a_, b_, _c in pris) + (0.10 * y if genre == "enclos" else 0)
                if best is None or cout < best[0]:
                    best = (cout, x, y)
        if best is not None:
            pris.append((best[1], best[2], q))
            choses.append((rang, best[1], best[2], rng.random() * PI, 1.0, genre, 0.0))

    longues = {"place": (6, 13), "rue": (0, 1, 3, 4, 6, 7, 9, 10, 12, 14, 16), "grappes": (3, 8, 15), "croissant": (1, 5, 9, 12)}[nom]
    i = 0
    for rang, n in enumerate(MAISONS):
        while i < n:
            grande = i in longues
            # des grandes, des moyennes, quelques petites (une remise)
            k = (0.92 + 0.22 * rng.random()) if grande else (1.02, 0.86, 1.12, 0.60, 0.94, 0.80, 1.18, 0.58, 0.90, 1.05, 0.62, 0.84)[i % 12] * (0.95 + 0.10 * rng.random())
            poser(rang, i, "longue" if grande else "hutte", k)
            i += 1
        if rang == 0:
            autour(0, "grenier", 1.55, 2.6, 9.0)
            autour(1, "enclos", 2.75, 4.0, 13.0)
        elif rang == 1:
            autour(2, "grenier", 1.55, 2.6, 11.0)
        elif rang == 2:
            autour(2, "enclos", 2.4, 6.0, 15.0)
            autour(3, "grenier", 1.55, 2.6, 13.0)
    return choses, chemin


def village(taille=1, mur=0, v=0):
    """Des huttes ou elles ont pousse ; taille 0 (hameau) a 3 (gros village),
    `v` : son plan."""
    s = Scene(21 + taille + 5 * v)
    choses, chemin = plan(v)
    choses = [c for c in choses if c[0] <= taille]
    ds = [d for c in choses for d in (disques(c[1:]) if c[5] in ("hutte", "longue") else [(c[1], c[2], 2.75 if c[5] == "enclos" else 1.5)])]
    # le pied de la figure : le milieu de ce qui est bati
    ox = (min(x - q for x, y, q in ds) + max(x + q for x, y, q in ds)) / 2
    oy = (min(y - q for x, y, q in ds) + max(y + q for x, y, q in ds)) / 2
    g = s.au(-ox, -oy)
    ds = [(x - ox, y - oy, q) for x, y, q in ds]
    chemin = [(x - ox, y - oy) for x, y in chemin]
    portee = max(math.hypot(x, y) + q for x, y, q in ds)
    # LE SOL USE : autour de chaque maison, sur la place, le long du sentier ;
    # il s'efface dans l'herbe, sans bord.
    for x, y, q in ds:
        s.terre(x + 0.4 * (s.rng.random() - 0.5), y - 0.5, q * (1.45 + 0.35 * s.rng.random()), q * (1.30 + 0.3 * s.rng.random()), s.rng.random() * PI, 0.62 + 0.25 * s.rng.random())
        s.terre(x + 2.2 * (s.rng.random() - 0.5), y + 2.2 * (s.rng.random() - 0.5), q * 2.1, q * 1.7, s.rng.random() * PI, 0.26)
    for (ax, ay), (bx, by) in zip(chemin, chemin[1:]):
        n = max(2, int(math.hypot(bx - ax, by - ay) / 0.8))
        for i in range(n):
            t = (i + 0.5) / n
            x, y = ax + t * (bx - ax) + 0.25 * math.sin(3 * t * PI + ax), ay + t * (by - ay) + 0.25 * math.sin(2 * t * PI + ay)
            loin = max(0.0, math.hypot(x, y) - portee) / 4.2
            if loin < 1:
                s.terre(x, y, 1.05, 0.62 + 0.25 * s.rng.random(), math.atan2(by - ay, bx - ax), 0.88 * (1 - loin) ** 0.8, 0.10)
    greniers = []
    for _rang, x, y, cap, k, genre, age in choses:
        if genre == "hutte":
            hutte(g, x, y, cap, k=k, age=age)
        elif genre == "longue":
            longue(g, x, y, cap, L=1.95, l=1.20, h=1.25, toit=1.55, k=k, age=age)
        elif genre == "grenier":
            grenier(g, x, y, 1.0, cap * 0.2)
            greniers.append((x, y))
        else:
            enclos(g, x, y, 1.75 if _rang < 2 else 1.5, cap=cap, betes=4 if _rang < 2 else 3)
    # le feu commun : l'endroit le plus libre pres du milieu
    libre = lambda x, y, q: min(math.hypot(x - a, y - b) - c for a, b, c in ds) - q  # noqa: E731
    places = [(x * 0.5, y * 0.5) for x in range(-14, 15) for y in range(-14, 11)]
    fx, fy = max(places, key=lambda p: min(libre(*p, 0.0), 1.9) - 0.16 * math.hypot(*p) - 0.05 * p[1])
    feu(s, fx, fy, 1.4)
    s.feu = (fx, fy, 1.0)
    # les gens : au feu, au grenier, sur le sentier ; jamais dans un mur
    vus = [(fx - 1.25, fy - 0.3, 0.3), (fx + 1.25, fy + 0.35, 2.8), (fx + 0.4, fy - 1.5, 1.8)]
    if greniers:
        vus.append((greniers[0][0] - ox - 0.9, greniers[0][1] - oy - 2.2, 1.2))
    for i in range(4 + 2 * taille):
        q = chemin[(i * 2 + 1) % len(chemin)]
        vus.append((q[0] * 0.75 + 1.2 * (s.rng.random() - 0.5), q[1] * 0.75 + 1.2 * (s.rng.random() - 0.5), 6.2 * s.rng.random()))
    vus = [p for i, p in enumerate(vus) if i < 3 or (libre(p[0], p[1], 0.35) > 0 and math.hypot(p[0], p[1]) < portee + 2)]
    for i, (x, y, c) in enumerate(vus[: 5 + 2 * taille]):
        personne(s, x, y, c, habit=(ETOFFE, ETOFFE, LIN, ETOFFE, CUIR, ETOFFE, ETOFFE)[i % 7], charge=("", "tete", "", "hotte", "", "", "ballot")[i % 7], pas=0.7, k=1.22)
    # des etoffes du peuple qui sechent, un sechoir, du bois
    coins = sorted(places, key=lambda p: abs(libre(*p, 0.9) - 0.1) + 0.05 * math.hypot(*p))
    mis = []
    for p in coins:
        if libre(*p, 0.9) > -0.05 and math.hypot(p[0] - fx, p[1] - fy) > 2.4 and all(math.hypot(p[0] - a, p[1] - b) > 3.0 for a, b in mis):
            mis.append(p)
        if len(mis) >= 2 + taille:
            break
    for i, (x, y) in enumerate(mis):
        if i % 3 == 1:
            sechoir(s, x, y, 0.4, 1.1)
        elif i % 3 == 2:
            fagot(s, x, y, 0.8, 1.2)
        else:
            q = s.au(x, y, 0.35 * (-1) ** i)
            for c in (-1.0, 1.0):
                q.capsule((c, 0, 0), (c, 0, 1.6), 0.05, 0.045, BOIS)
            q.toile((-0.92, 0.0, 1.55), (1.84, 0, 0), (0.0, 0.14, -1.0), ETOFFE)
    if mur:
        # la porte : la ou le sentier sort, du cote qu'on voit s'il y en a deux
        r = enceinte(ds, 1.35, seed=v)
        bouts = [math.atan2(q[1], q[0]) for q in (chemin[0], chemin[-1]) if math.hypot(*q) > portee * 0.7] or [-PI / 2]
        porte = min(bouts, key=lambda a: math.sin(a))
        palissade(s, r, mur, porte % (2 * PI))
        s.sol = [r(a, (0.4, 0.4, 1.7, 3.6)[mur]) for a in np.arange(0, 2 * PI, 0.1)]
    else:
        s.sol = [(x + q * math.cos(a), y + q * math.sin(a)) for x, y, q in ds for a in np.arange(0, 2 * PI, 0.5)]
    etendard(s, fx + 1.7, fy + 1.5, h=6.4 + 0.7 * taille, L=3.1 + 0.4 * taille, H=1.9 + 0.22 * taille, k=1.0)
    return s


# --- la ville de l'age du bronze -------------------------------------------------------------------------
def maison(s, x, y, a, lx, ly, h, etage=0.0, toit=None):
    """Une maison de brique crue : un toit plat, son rebord, ses poutres."""
    p = s.au(x, y, a)
    p.boite((0, 0, h / 2), (lx, ly, h / 2), BRIQUE)
    e, b = 0.13, 0.22
    for sx in (-1, 1):
        p.boite((sx * (lx - e), 0, h + b / 2), (e, ly, b / 2), TORCHIS)
        p.boite((0, sx * (ly - e), h + b / 2), (lx, e, b / 2), TORCHIS)
    p.boite((0, 0, h + 0.02), (lx - 2 * e, ly - 2 * e, 0.03), TERRE)
    p.boite((lx * 0.3, -ly, 0.60), (0.32, 0.04, 0.60), CHARBON)
    p.boite((-lx * 0.45, -ly, h * 0.70), (0.17, 0.04, 0.16), CHARBON)
    n = max(2, int(lx * 2.0))
    for i in range(n):
        p.capsule((-lx + (i + 0.5) * 2 * lx / n, -ly - 0.24, h - 0.12), (-lx + (i + 0.5) * 2 * lx / n, -ly, h - 0.12), 0.065, 0.065, BOIS)
    if etage:
        maison(p, -lx * 0.30, ly * 0.22, 0, lx * 0.55, ly * 0.66, 0, 0) if False else p.boite((-lx * 0.32, ly * 0.2, h + etage / 2), (lx * 0.55, ly * 0.66, etage / 2), BRIQUE)
        p.boite((-lx * 0.32, ly * 0.2, h + etage), (lx * 0.60, ly * 0.72, 0.09), TORCHIS)
    elif toit == "abri":
        p.toile((-lx * 0.1, -ly * 0.4, h + 1.15), (lx * 0.8, 0, 0), (0, ly * 1.0, 0.12), ETOFFE)
        for c in (-0.1, 0.7):
            p.capsule((lx * c, -ly * 0.4, h), (lx * c, -ly * 0.4, h + 1.15), 0.05, 0.05, BOIS)
    elif toit == "jarres":
        for i in range(3):
            p.boule((lx * (-0.4 + 0.3 * i), ly * 0.3, h + 0.28), (0.20, 0.20, 0.28), POTERIE)


def ville(seed=40, mur=1):
    """Une ville de l'age du bronze : des maisons serrees, la grande maison sur
    sa terrasse, les silos, un rempart de brique et ses tours."""
    s = Scene(seed)
    rx, ry = 14.2, 12.0
    s.terre(0, 0, rx * 1.10, ry * 1.10, 0, 0.95)
    s.terre(0, -ry * 1.1, 1.9, 3.4, 0, 0.85)
    r = s.rng
    # la terrasse et la grande maison
    s.boite((0.4, 3.6, 0.8), (4.3, 3.3, 0.8), BRIQUE)
    s.boite((0.4, 3.6, 1.62), (4.1, 3.1, 0.04), TERRE)
    for i in range(5):
        s.boite((0.4, 0.15 - 0.30 * i, 0.75 - 0.15 * i), (1.1, 0.18, 0.75 - 0.15 * i), PIERRE)
    p = s.au(0.4, 4.1, 0, 1.0, z=1.62)
    maison(p, 0, 0, 0, 2.9, 1.9, 2.5, etage=1.5)
    for c in (-1, 1):
        p.capsule((1.0 * c, -2.35, 0), (1.0 * c, -2.35, 2.1), 0.17, 0.14, ETOFFE)
        p.boule((1.0 * c, -2.35, 2.2), 0.20, BRONZE)
    p.boite((0, -2.2, 2.25), (1.5, 0.45, 0.10), BOIS)
    # les maisons, en cercles serres, avec des ruelles
    for rr, n, d in ((0.52, 9, 0.35), (0.80, 17, 0.1)):
        for i in range(n):
            a = (i + d + 0.25 * (r.random() - 0.5)) * 2 * PI / n
            x, y = rx * rr * math.cos(a), ry * rr * math.sin(a)
            if y < 0 and abs(x) < 1.7:
                continue
            if rr < 0.7 and (abs(x - 0.4) < 6.0 and y > -1.0):
                continue
            tan = math.atan2(ry * math.cos(a), -rx * math.sin(a))
            tan = (tan + PI / 2) % PI - PI / 2
            t = r.random()
            maison(s, x, y, tan * (0.70 + 0.30 * r.random()), 1.35 + 0.45 * r.random(), 1.10 + 0.30 * r.random(), 1.7 + 0.7 * r.random(), etage=1.3 if t < 0.28 else 0.0, toit="abri" if t > 0.80 else ("jarres" if t > 0.62 else None))
    for x, y, k in ((-7.6, 2.4, 1.0), (-6.4, 3.3, 0.8), (5.6, 4.6, 0.9), (-2.4, -6.6, 0.9), (4.6, -5.0, 1.0), (9.3, 4.2, 0.8), (-9.6, -3.2, 0.9)):
        arbre(s, x, y, k)
    # les silos
    for x, y in ((7.0, 1.4), (8.6, 0.2), (7.2, -1.2)):
        s.cone((x, y, 0), (x, y, 1.6), 0.95, 0.92, TORCHIS)
        s.boule((x, y, 1.55), (0.93, 0.93, 0.95), TORCHIS)
        s.boule((x, y, 2.45), (0.22, 0.22, 0.12), POTERIE)
    # la place et ses gens
    feu(s, -0.6, -3.6, 1.5)
    s.feu = (-0.6, -3.6, 1.0)
    for i, (x, y, c) in enumerate(((-1.9, -3.9, 0.3), (1.2, -3.1, 2.8), (0.5, -5.2, 1.9), (0.2, -8.2, 1.6), (-0.4, -10.4, -1.5), (2.2, -4.4, 2.2), (-2.6, -2.6, 0.5))):
        personne(s, x, y, c, habit=(ETOFFE, ETOFFE, LIN, ETOFFE, ETOFFE, LIN, ETOFFE)[i], charge=("", "tete", "", "hotte", "ballot", "", "")[i], pas=0.7, k=1.35)
    if mur:
        n, H = 34, 3.0
        r2 = contour(rx, ry, 2.6)
        s.sol = [r2(a, 0.8) for a in np.arange(0, 2 * PI, 0.1)]
        for i in range(n):
            a0, a1 = (i + 0.5) * 2 * PI / n - PI / 2, (i + 1.5) * 2 * PI / n - PI / 2
            if i == n - 1:
                continue
            (x0, y0), (x1, y1) = r2(a0), r2(a1)
            t = math.atan2(y1 - y0, x1 - x0)
            L = math.hypot(x1 - x0, y1 - y0) / 2
            m = ((x0 + x1) / 2, (y0 + y1) / 2)
            s.boite((*m, H / 2), (L + 0.05, 0.62, H / 2), BRIQUE, z=t)
            q = s.au(*m, t)
            for c in (-0.66, 0.0, 0.66):
                for b in (-1, 1):
                    q.boite((L * c, 0.50 * b, H + 0.22), (L * 0.20, 0.12, 0.24), TORCHIS)
        for i in range(0, n, 5):
            a = (i + (0.5 if i else 0.5)) * 2 * PI / n - PI / 2
            tour(s, *r2(a), H + 1.2)
        a = -0.5 * 2 * PI / n - PI / 2
        tour(s, *r2(a), H + 1.2)
    if not mur:
        s.sol = [(0.92 * rx * math.cos(a), 0.92 * ry * math.sin(a)) for a in np.arange(0, 2 * PI, 0.1)]
    etendard(s, 0.4 + 2.4, 4.4, h=10.6, L=4.0, H=2.5, k=1.0)
    return s


def arbre(s, x, y, k=1.0):
    p = s.au(x, y, 0, k)
    p.capsule((0, 0, 0), (0.05, 0, 1.5), 0.16, 0.12, BOIS)
    for i in range(7):
        a = i * 2 * PI / 6
        e = 0.0 if i == 6 else 0.62
        p.boule((e * math.cos(a), e * math.sin(a), 1.9 + 0.55 * s.rng.random() + (0.4 if i == 6 else 0)), 0.62 + 0.2 * s.rng.random(), VERDURE)


def tour(s, x, y, h):
    s.boite((x, y, h / 2), (1.05, 1.05, h / 2), BRIQUE)
    for i in (-1, 0, 1):
        for b in (-1, 1):
            s.boite((x + 0.75 * i, y + 0.93 * b, h + 0.24), (0.24, 0.12, 0.26), TORCHIS)
            s.boite((x + 0.93 * b, y + 0.75 * i, h + 0.24), (0.12, 0.24, 0.26), TORCHIS)


# Cuites deux fois plus grandes qu'a l'ecran.
ZOOM = 2


# --- cuire et ranger ---------------------------------------------------------------------------------------
# Les huit caps d'une marche, dans le sens des aiguilles : 0 = vers la droite,
# 2 = vers le bas de l'ecran (comme atan2(dy, dx) des pixels).
CAPS = tuple(-i * PI / 4 for i in range(8))


def toutes() -> dict:
    """{nom: (la scene, a la demande ; points par metre a l'ecran)}."""
    f = {}
    for t in range(3):
        for d in range(8):
            for q in range(4):
                f[f"marche{t}_{d}{'abcd'[q]}"] = (lambda t=t, d=d, q=q: marche(t, CAPS[d], phase=q), 15.0)
                f[f"marchechef{t}_{d}{'abcd'[q]}"] = (lambda t=t, d=d, q=q: marche(t, CAPS[d], chef=True, phase=q), 15.0)
        f[f"camp{t}"] = (lambda t=t: camp(t), 8.4)
        f[f"campchef{t}"] = (lambda t=t: camp(t, chef=True), 8.4)
    for d in range(8):
        for q in range(4):
            f[f"troupe_{d}{'abcd'[q]}"] = (lambda d=d, q=q: troupe(CAPS[d], phase=q), 14.0)
            f[f"troupebronze_{d}{'abcd'[q]}"] = (lambda d=d, q=q: troupe(CAPS[d], bronze=True, phase=q), 14.0)
    f["campement"] = (campement, 8.0)
    f["cache"] = (cache, 9.0)
    for t, ppm in enumerate((4.6, 4.3, 3.7, 3.35)):
        for mur in range(4):
            for v in range(len(PLANS)):
                f[f"village{t}_{mur}{'abcd'[v]}"] = (lambda t=t, mur=mur, v=v: village(t, mur, v), ppm)
    for mur in range(2):
        f[f"ville_{mur}"] = (lambda mur=mur: ville(mur=mur), 3.1)
    return f


def boite(s: Scene):
    """La fenetre qui tient la scene et ses ombres (metres, au plan de l'image)."""
    from figures_moteur import ELEV, SUN

    p = np.array(s.p)
    c, r = p[:, :3], p[:, 3]
    se, ce = math.sin(ELEV), math.cos(ELEV)
    y = c[:, 1] * se + c[:, 2] * ce
    ox, oy = c[:, 0] - SUN[0] / SUN[2] * c[:, 2], (c[:, 1] - SUN[1] / SUN[2] * c[:, 2]) * se
    x0, x1 = [(c[:, 0] - r).min(), (ox - r).min()], [(c[:, 0] + r).max(), (ox + r).max()]
    y0, y1 = [(y - r).min(), (oy - r).min()], [(y + r).max()]
    for q in s.patches:
        m = max(q[2], q[3]) * 1.2
        x0.append(q[0] - m), x1.append(q[0] + m), y0.append(q[1] * se - m * se), y1.append(q[1] * se + m * se)
    return min(x0) - 0.2, min(y0) - 0.2, max(x1) + 0.2, max(y1) + 0.2


def nette(a, r, k):
    """Un peu de nettete (ce que la mise a la taille va perdre) : a + k (a - flou)."""
    b = a
    for ax in (0, 1):
        q = np.pad(b, [(r + 1, r) if i == ax else (0, 0) for i in range(b.ndim)], mode="edge")
        c = np.cumsum(q, ax, dtype=np.float64)
        n = 2 * r + 1
        b = (np.take(c, range(n, c.shape[ax]), ax) - np.take(c, range(0, c.shape[ax] - n), ax)) / n
    return a + k * (a - b)


def cuire_une(nom, faire, ppm, zoom=4, passes=40, par_passe=8):
    """Rend (image 2 fois large : la base, puis la teinte ; la fiche)."""
    s = faire()
    base, teinte, (px, py) = cuire(s, ppm * zoom, boite(s), passes=passes, par_passe=par_passe)
    # L'ombre s'eteint tout a fait avant le bord de l'image : un reste de deux
    # pour cent dessinait un rectangle pale sur le sol.
    a = base[..., 3:]
    doux = np.where(a < 0.22, np.maximum(0.0, a - 0.035) * (0.22 / 0.185) / np.maximum(a, 1e-4), 1.0)
    base = base * doux
    vu = base[..., 3] > 0.012
    ys, xs = np.nonzero(vu.any(1))[0], np.nonzero(vu.any(0))[0]
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    base, teinte = base[y0:y1, x0:x1], teinte[y0:y1, x0:x1]
    px, py = px - x0, py - y0
    base, teinte = np.clip(nette(base, zoom // 2 + 1, 0.45), 0, 4), np.clip(nette(teinte, zoom // 2 + 1, 0.45), 0, 4)
    a = np.clip(base[..., 3:], 0, 1)
    base, teinte = base * (a > 0.012), teinte * (a > 0.012)
    droit = np.where(a > 2e-3, base[..., :3] / np.maximum(a, 2e-3), 0)
    g = lambda v: (np.clip(v, 0, 1) ** (1 / 2.2) * 255 + 0.5).astype(np.uint8)  # noqa: E731
    neige = (np.clip(teinte[..., 3:] / np.maximum(a, 0.05), 0, 1) * 255 / 12 + 0.5).astype(np.uint8) * 12
    teinte = teinte[..., :3]
    g0 = g
    g = lambda v: np.minimum((g0(v).astype(np.uint16) + 2) // 5 * 5, 255).astype(np.uint8)  # noqa: E731
    img = np.concatenate([np.concatenate([g(droit), np.where(a > 0.985, 255, np.minimum((a * 255 + 3).astype(np.uint16) // 6 * 6, 255)).astype(np.uint8)], -1), np.concatenate([g(teinte / 2.0), neige], -1)], 1)
    fiche = {"pied": [round(float(px), 1), round(float(py), 1)], "zoom": zoom, "taille": [int(x1 - x0), int(y1 - y0)]}
    if getattr(s, "feu", None):
        fx, fy, fz = s.feu
        se, ce = math.sin(math.radians(42)), math.cos(math.radians(42))
        fiche["feu"] = [round(fx * ppm, 1), round(-(fy * se + fz * ce) * ppm, 1)]
    if getattr(s, "sol", None):
        fiche["sol"] = fiche_sol(s, ppm)
    return img, fiche


def fiche_sol(s, ppm):
    """Sa place au sol, en pixels de l'ecran a l'echelle 1 : la moitie de sa
    largeur, de sa profondeur (les clics, les plaques), et le rayon du cercle
    au sol qui la contient (les anneaux)."""
    v = (max(abs(q[0]) for q in s.sol), max(abs(q[1]) for q in s.sol) * math.sin(math.radians(42)), max(math.hypot(*q) for q in s.sol))
    return [round(x * ppm, 1) for x in v]


def main(noms):
    import json

    import pygame

    pygame.init()
    sortie = Path(__file__).resolve().parent.parent / "data" / "figures"
    sortie.mkdir(parents=True, exist_ok=True)
    index = sortie / "index.json"
    fiches = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    tout = toutes()
    for nom in noms or tout:
        if nom not in tout:
            choix = [n for n in tout if n.startswith(nom)]
        else:
            choix = [nom]
        for n in choix:
            faire, ppm = tout[n]
            img, fiches[n] = cuire_une(n, faire, ppm, zoom=ZOOM)
            h, w = img.shape[:2]
            pygame.image.save(pygame.image.frombuffer(np.ascontiguousarray(img).tobytes(), (w, h), "RGBA"), str(sortie / f"{n}.png"))
            print(n, fiches[n]["taille"], (sortie / f"{n}.png").stat().st_size // 1024, "Ko")
    fiches = {k: fiches[k] for k in sorted(fiches) if k in tout}
    index.write_text(json.dumps(fiches, ensure_ascii=False, indent=0), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
