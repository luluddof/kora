"""KORA, LE STYLE « VIVANT » : refait toutes les images.   python vivant.py [debut pays royaume planete hiver age nuit monts detail]
Le pays est peint par peinture.py (4 passes GLSL), les gens par gens.py, l'interface par papier.py."""
import sys, os, math
from pathlib import Path
ICI = Path(__file__).resolve().parent; sys.path.insert(0, str(ICI))
import pygame
from peinture import Tableau, HEURES
from rendu import jeu_theme, W, H
import gens as G, papier as U
SORTIE = Path("./docs/maquettes/esthetique/vivant")
theme = jeu_theme()
RAIL = {"Savoirs": "savoir", "Tribu": "tribu", "Village": "village", "Peuples": "peuples", "Journal": "journal", "Décisions": "couronne", "Guerre": "combat", "Commerce": "commerce", "Trésor": "tresor", "Pays": "balance"}
def onglets(noms, alerte=()): return [(RAIL[n], n, n in alerte) for n in noms.split()]
ORDRES = ("scinder", "reunir", "pas", "chef", "hutte", "camp", "deposer", "reprendre", "honorer", "armee")
def ecran_debut(s, v, sol, neige=False, ui=True, z=1.0, haut=(0, 0)):
    G.FUMEE[0] = (250, 244, 236)
    c = (22, 164, 172); g = {15: 1, 17: 5, 18: 4}
    for i, j in enumerate(sorted(v.obj["jetons"], key=lambda j: j["y"])):
        n = next(int(e["texte"]) for e in v.obj["etiquettes"] if abs(e["y"] - j["y"]) < 3 and 0 < e["x"] - j["x"] < 40 * z); G.clan(s, theme, j["x"], j["y"], n, c, sol, 1.16 * z, chef=n == 15, choisi=n == 15, neige=neige, graine=i + 2)
    G.troupeau(s, (640 - haut[0]) * z, (262 - haut[1]) * z, 7, "aurochs", 1.15 * z, sol, 5, z); G.troupeau(s, (372 - haut[0]) * z, (566 - haut[1]) * z, 6, "cheval", 1.1 * z, sol, 8, z)
    if not ui: return
    e = U.Ecran(s, theme); e.haut(dict(saison="Automne", cle="AUTOMNE", age="Âge tribal", an=3, semaine=40, vitesse=1, heure=v.heure, savoir=("Propulseur", .48), res=[("vivres", "670", "vivres", 1), ("gens", "67", "gens", 0), ("prestige", "30", "prestige", 0)]))
    e.alertes([("camp", "Savoir camper", "1/4", 0)]); e.rail(onglets("Savoirs Tribu Peuples Journal Décisions"))
    e.fiche(dict(nom="Bande d’Ilta", gens="15 personnes", couleur=c, jauges=[("Vivres", "150", 1, U.VERT, None), ("Collecte", "53 / 15", 1, U.VERT, .5)], ordres=[(k, k in ("reunir", "pas")) for k in ORDRES])); e.influence()
def ecran_pays(s, v, sol, neige=False, ui=True, k=(1.0, 0, 0)):
    z, X0, Y0 = k; P = lambda x, y: ((x - X0) * z, (y - Y0) * z)
    G.FUMEE[0] = (176, 170, 186) if neige else (250, 244, 236)
    c = (206, 56, 52); vil = v.obj["villages"][0]; vil = {**vil, "couleur": c}
    objs = [(j["y"], "c", j) for j in v.obj["jetons"]] + [(vil["y"], "v", vil)]
    G.troupeau(s, *P(1012, 262), 9, "aurochs", 1.15 * z, sol, 5, z); G.troupeau(s, *P(700, 500), 6, "chevre", 1.2 * z, sol, 3, .55 * z)
    for _, sorte, o in sorted(objs, key=lambda q: q[0]):
        if sorte == "c": n = next(int(e["texte"]) for e in v.obj["etiquettes"] if e["texte"].isdigit() and abs(e["y"] - o["y"]) < 3 and 0 < e["x"] - o["x"] < 40 * z); G.clan(s, theme, o["x"], o["y"], n, c, sol, .94 * z, neige=neige, graine=n)
        else: rx, ry = G.village(s, theme, o, sol, 1.0 * z, neige, choisi=True); G.signal(s, theme, o['x'] - rx * .72, o['y'] - ry * .62, 'famine', False, z); G.etendard(s, theme, o["x"] + rx * .86, o["y"] + ry * .55, 52 * z, c, "116", True, round(18 * z))
    U.nom_peuple(s, theme, "Kora", *P(772, 384), (128, 26, 34), round(25 * z)); U.nom_peuple(s, theme, "Anmae", *P(762, 520), (72, 40, 44), round(17 * z), police="sans-black", espace=False)
    if not ui: return
    e = U.Ecran(s, theme); e.haut(dict(saison="Hiver" if neige else "Automne", cle="HIVER" if neige else "AUTOMNE", age="Néolithique", an=20, semaine=44 if neige else 36, vitesse=3, heure=v.heure, res=[("vivres", "8425", "vivres", 1), ("gens", "362", "gens", 0), ("prestige", "100", "prestige", 0)]))
    e.alertes([("famine", "Disette en vue à Anmae", "", 1)] + ([] if neige else [("bison", "Le grand troupeau", "3 sem.", 0), ("ble", "Manger les semences ?", "16 sem.", 0)])); e.rail(onglets("Savoirs Tribu Peuples Journal Décisions Guerre Commerce", ("Décisions",)))
    e.fiche(dict(nom="Anmae", gens="116 personnes", couleur=c, jauges=[("Vivres", "2766", .62, U.VERT, None), ("Dernière récolte", "2559", .74, (206, 150, 40), None)], ordres=[(k, k in ("scinder", "armee", "deposer")) for k in ORDRES])); e.influence()
def ecran_royaume(s, v, sol, neige=False, ui=True, age=0):
    G.FUMEE[0] = (250, 244, 236)
    c = (22, 164, 172); vil = {**next(o for o in v.obj["villages"] if not o["souvenir"]), "couleur": c}
    if age: routes(s, [(800, 470), (850, 520), (905, 590), (985, 660), (1060, 715), (1100, 736)], (1160, 742), (1222, 716))
    for o in v.obj["villages"]:
        if o["souvenir"]: G.hameau(s, o, sol, 1.0)
    G.troupeau(s, 874, 396, 6, "chevre", 1.0, sol, 3, .5); rx, ry = G.village(s, theme, vil, sol, 1.0 if not age else 1.10, neige, age, choisi=True); G.signal(s, theme, vil['x'] - rx * .62, vil['y'] - ry * .72, 'epidemie', True); G.etendard(s, theme, vil["x"] + rx * .90, vil["y"] + ry * .40, 52, c, "200", True, 18)
    G.pirogue(s, 664, 330, .9, c, voile=bool(age)); 
    if age: G.pirogue(s, 560, 470, .9, c, -1, True); G.pirogue(s, 930, 262, .8, c, 1, True)
    U.nom_peuple(s, theme, "Utopie", 768, 360, (10, 92, 104), 25); U.nom_peuple(s, theme, "Ilsen", vil["x"] - 4, vil["y"] + ry + 22, (20, 62, 74), 17, police="sans-black", espace=False)
    for e in v.obj["etiquettes"]:
        t = e["texte"].replace(" ", "")
        if t in ("LILIMAE", "TAE"): U.nom_peuple(s, theme, t, e["x"], e["y"] - 14, (38, 80, 92), 18, 235)
    if not ui: return
    e = U.Ecran(s, theme); e.haut(dict(saison="Printemps sec", cle="PRINTEMPS", age="Âge du bronze" if age else "Néolithique", an=48, semaine=11, vitesse=1, heure=v.heure, res=[("vivres", "1439", "vivres", 0), ("gens", "200", "gens", 0), ("pieces", "121", "sicles", 0), ("prestige", "99", "prestige", 0)]))
    e.alertes([("epidemie", "La fièvre au village", "10 sem.", 2), ("peuples", "Une offre d’alliance", "10 sem.", 1), ("famine", "Disette en vue à Ilsen", "", 1)]); e.rail(onglets("Savoirs Village Peuples Journal Décisions Guerre Commerce Trésor Pays", ("Décisions",)))
    e.fiche(dict(nom="Ilsen", gens="200 personnes", couleur=c, jauges=[("Vivres", "1439", .30, (214, 140, 34), None), ("Palissade", "3 / 3", 1, (120, 104, 92), None)], ordres=[(k, k in ("scinder", "armee", "deposer", "honorer")) for k in ORDRES])); e.influence()
def routes(s, *traces):
    """Les chemins de l'age du bronze : la terre battue relie les villages."""
    pts = traces[0]; t = pygame.Surface((W * 2, H * 2), pygame.SRCALPHA); L = [(x * 2, y * 2) for x, y in pts] + [(1160 * 2, 744 * 2), (1226 * 2, 718 * 2)]
    out = []
    for i in range(len(L) - 1):
        p0, p1, p2, p3 = L[max(0, i - 1)], L[i], L[i + 1], L[min(len(L) - 1, i + 2)]
        for k in range(14): q = k / 14; out.append(tuple(.5 * ((2 * p1[a]) + (-p0[a] + p2[a]) * q + (2 * p0[a] - 5 * p1[a] + 4 * p2[a] - p3[a]) * q * q + (-p0[a] + 3 * p1[a] - 3 * p2[a] + p3[a]) * q ** 3) for a in (0, 1)))
    for c, w in (((92, 78, 80, 120), 9), ((246, 220, 166, 235), 6)):
        for p in out: pygame.draw.circle(t, c, p, w // 2)
        pygame.draw.lines(t, c, False, out, w)
    s.blit(pygame.transform.smoothscale(t, (W, H)), (0, 0))
def ecran_planete(s, v, sol, neige=False, ui=True):
    c = (22, 164, 172)
    for o in v.obj["villages"]:
        if o["souvenir"]: G.hameau(s, o, sol, .72)
    vil = {**next(o for o in v.obj["villages"] if not o["souvenir"]), "couleur": c, "gens": 90}; rx, ry = G.village(s, theme, vil, sol, .66, choisi=False); G.signal(s, theme, vil['x'] - rx * .75, vil['y'] - ry * .5, 'epidemie', True, .8); G.etendard(s, theme, vil["x"] + rx * .8, vil["y"] + ry * .5, 40, c, "200", True, 16)
    U.nom_peuple(s, theme, "Utopie", 766, 398, (10, 92, 104), 20)
    for e in v.obj["etiquettes"]:
        t = e["texte"].replace(" ", "")
        if t in ("LILIMAE", "TAE", "ARMAE"): U.nom_peuple(s, theme, t, e["x"] + (12 if t == "TAE" else -14 if t == "LILIMAE" else 0), e["y"] - 6, (38, 80, 92), 16, 235)
    if not ui: return
    e = U.Ecran(s, theme); e.haut(dict(saison="Printemps sec", cle="PRINTEMPS", age="Néolithique", an=48, semaine=11, vitesse=1, heure=v.heure, res=[("vivres", "1439", "vivres", 0), ("gens", "200", "gens", 0), ("pieces", "121", "sicles", 0), ("prestige", "99", "prestige", 0)]))
    e.alertes([("epidemie", "La fièvre au village", "10 sem.", 2), ("peuples", "Une offre d’alliance", "10 sem.", 1), ("famine", "Disette en vue à Ilsen", "", 1)]); e.rail(onglets("Savoirs Village Peuples Journal Décisions Guerre Commerce Trésor Pays", ("Décisions",))); e.influence()
def police_txt(s, texte, x, y, nom, taille, c, a="g"): U.Ecran(s, theme).txt(texte, x, y, nom, taille, c, a)
def garder(nom, s): SORTIE.mkdir(parents=True, exist_ok=True); pygame.image.save(s, str(SORTIE / f"{nom}.png")); return s
def detail(x0=452, y0=404, w=768, h=432):
    """La plus belle partie, deux fois plus grande, vraiment dessinee a cette taille."""
    v = Tableau("debut", heure=HEURES["debut"]); g = v.peindre(grand=True); s = pygame.Surface((W, H)); s.blit(g, (0, 0), (x0 * 2, y0 * 2, W, H)); so = v.soleil(); o = dict(v.obj); t = lambda q: {**q, "x": (q["x"] - x0) * 2, "y": (q["y"] - y0) * 2}
    v.obj = {**o, "jetons": [t(j) for j in o["jetons"]], "villages": [t(j) for j in o["villages"]], "etiquettes": [t(j) for j in o["etiquettes"]]}; ecran_debut(s, v, (so[0], so[1]), ui=False, z=2.0, haut=(x0, y0)); garder("detail", s); print("detail")
def nuit():
    """La nuit : on ne voit plus que les feux des hommes (l'ecran titre, l'age du feu)."""
    v = Tableau("debut", heure=.14, nuit=1.0); v.feux = [((j["x"]) * 2, (j["y"] + 6) * 2, 230, 1.25) for j in v.obj["jetons"]]; s = v.peindre(); so = v.soleil(); o = pygame.Surface((W, H), pygame.SRCALPHA); ecran_debut(o, v, (so[0], so[1]), ui=False); m = pygame.Surface((W, H), pygame.SRCALPHA); m.fill((150, 132, 158, 255)); o.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT); s.blit(o, (0, 0))
    for j in v.obj["jetons"]:
        b = pygame.Surface((150, 150)); 
        for i in range(24): q = 1 - i / 24; pygame.draw.circle(b, tuple(int(c * (1 - q) ** 1.8) for c in (150, 84, 34)), (75, 75), int(74 * q))
        s.blit(b, (j["x"] - 75, j["y"] - 72), special_flags=pygame.BLEND_RGB_ADD)
    police_txt(s, "KORA", 1290, 372, "sc-black", 118, (255, 240, 212), "c"); police_txt(s, "du feu aux civilisations", 1290, 446, "sans-italic", 25, (226, 214, 214), "c"); pygame.draw.line(s, (242, 160, 80), (1250, 480), (1330, 480), 2)
    for i, (t, c) in enumerate((("Continuer", (255, 244, 224)), ("Nouvelle partie", (206, 204, 222)), ("Réglages", (206, 204, 222)))): police_txt(s, t, 1290, 520 + i * 36, "sans-bold", 21, c, "c")
    garder("nuit", s); print("nuit", v.ms, "ms", v.temps_passes)
def signes():
    """Le meme village, quatre moments : ce que l'on comprend sans rien lire."""
    v = Tableau("pays", heure=HEURES["pays"]); g = v.peindre(grand=True); so = v.soleil(); sol = (so[0], so[1]); vil = v.obj["villages"][0]; S = pygame.Surface((W, H)); c = (206, 56, 52)
    for i, (etat, t1, t2) in enumerate((("paix", "La paix", "la fumée monte, les gens sont dehors"), ("faim", "La faim", "plus de fumée, la terre pâlit, l’étendard est en berne"), ("fievre", "La fièvre", "une brume jaune, personne dehors"), ("guerre", "La guerre", "le feu, la fumée noire, l’ennemi et son étendard"))):
        s = pygame.Surface((768, 432)); s.blit(g, (0, 0), (vil["x"] * 2 - 384, vil["y"] * 2 - 226, 768, 432))
        if etat == "faim": f = s.copy(); f.fill((214, 200, 172)); f.set_alpha(120); s.blit(f, (0, 0))
        if etat == "guerre": f = s.copy(); f.fill((120, 60, 60)); f.set_alpha(46); s.blit(f, (0, 0))
        G.FUMEE[0] = (250, 244, 236); q = {**vil, "x": 384, "y": 236, "couleur": c, "enceinte": 1}; rx, ry = G.village(s, theme, q, sol, 2.1, etat=etat)
        G.etendard(s, theme, 384 + rx * .86, 236 + ry * .55, 100 if etat != "faim" else 62, c, {"paix": "116", "faim": "96", "fievre": "104", "guerre": "88"}[etat], True, 30)
        if etat == "guerre":
            for a, b in ((-250, 60), (-222, 84), (-262, 92), (-236, 40), (-206, 58)): t = G.Toile(40, 60); G.personne(t, 0, 10, 21, (70, 84, 150), 0); t.trait((7, 12), (12, -22), (90, 62, 56), 2); t.poly([(10, -20), (15, -21), (13.6, -31)], (226, 226, 232)); t.poser(s, 384 + a, 236 + b)
            G.etendard(s, theme, 384 - 282, 236 + 70, 92, (70, 84, 150), "42", False, 28)
        if etat != "paix": G.signal(s, theme, 384 - rx * .55, 236 - ry * .80, {"faim": "famine", "fievre": "epidemie", "guerre": "combat"}[etat], etat != "faim", 1.7)
        e = U.Ecran(s, theme); w = max(e.large("sc-bold", 24, t1), e.large("sans-medium", 17, t2)) + 32; U.feuille(s, (14, 356, w, 62), 12); e.txt(t1, 30, 374, "sc-bold", 24, U.ROUGE if etat in ("guerre", "fievre") else U.OCRE if etat == "faim" else U.VERT); e.txt(t2, 30, 402, "sans-medium", 17); S.blit(s, ((i % 2) * 768, (i // 2) * 432))
    pygame.draw.rect(S, U.CREME, (764, 0, 8, H)); pygame.draw.rect(S, U.CREME, (0, 428, W, 8)); garder("signes", S); print("signes")
def peindre(nom, vue, ecran, **k):
    feux = k.pop("feux", []); opt = {a: k.pop(a) for a in ("neige", "age_objets") if a in k}; v = Tableau(vue, **{"heure": HEURES.get(vue, .4), **k}); v.feux = feux; s = v.peindre(); so = v.soleil(); sol = (so[0], so[1]); arg = {}
    if "neige" in opt: arg["neige"] = True
    if "age_objets" in opt: arg["age"] = 1
    if ecran: ecran(s, v, sol, **arg)
    SORTIE.mkdir(parents=True, exist_ok=True); pygame.image.save(s, str(SORTIE / f"{nom}.png")); print(nom, v.ms, "ms", v.temps_passes); return s
VUES = {"debut": lambda: peindre("debut", "debut", ecran_debut), "pays": lambda: peindre("pays", "pays", ecran_pays), "royaume": lambda: peindre("royaume", "royaume", ecran_royaume), "planete": lambda: peindre("planete", "planete", ecran_planete),
        "hiver": lambda: peindre("hiver", "pays", ecran_pays, saison="HIVER", neige=True), "age": lambda: peindre("age", "royaume", ecran_royaume, heure=.84, age_objets=True, age=1.0), "monts": lambda: peindre("monts", "monts", None), "detail": detail, "nuit": nuit, "signes": signes}
if __name__ == "__main__":
    for n in sys.argv[1:] or list(VUES): VUES[n]()
