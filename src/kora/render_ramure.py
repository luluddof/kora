"""L'ARBRE DES SAVOIRS, DESSINE (2026-12-30, son choix sur trois croquis : « l'arbre c'est pas mal ») : ce que l'onglet Savoirs montre d'abord.

  L'ARBRE     le tronc : ce peuple ; une branche par metier, grosse comme la part des efforts, toujours a la meme place ; au bout, la facon de
              faire d'aujourd'hui et ce qu'elle change ; une feuille par invention en service ; en pointille, ce qui approche et ce qu'il y manque
  UN METIER   un clic sur une branche : ce metier seul, en grand, sa flamme, ce qu'ils font, ce qu'ils ont laisse, la suite ; en bas, la fiche
              (render_arbre._bas) de l'invention choisie

L'arbre d'un AUTRE peuple (ui["arbre_de"]) est le meme dessin, sans flamme ni ce qui approche ; dessous, ce qui le distingue de vous.
La frise des annees (render_arbre) reste, dans son onglet. Tout vient de arbre_lu : ici, des places et des traits.
Tous les noms ne tiennent pas : ceux qui comptent le plus d'abord, jamais deux l'un sur l'autre ; les autres sont des feuilles, a survoler.
"""
from __future__ import annotations

import math

import pygame

from src.kora import arbre, arbre_lu, fenetres, layout, theme
from src.kora import render_arbre as ra
from src.kora.theme import C, _lerp

GAUCHE = ("chasser", "pecher", "cultiver", "elever", "garder", "vetir", "batir")  # ce qui nourrit et abrite
DROITE = ("frapper", "proteger", "croire", "accorder", "retenir", "echanger", "porter")  # ce qui tient les gens ensemble
BOIS, SOMBRE = (128, 88, 50), (74, 54, 36)
VIVE, ESSAI, BOURGEON = (150, 168, 84), (112, 100, 86), C.savoir
RANG = 18  # une rangee de noms
_GARDE: dict = {}


def forget() -> None:
    _GARDE.clear()


def _id(metier: str) -> str:
    """Horizon dit le NOM du metier (« Les champs »), une vue son identifiant."""
    return ra._ID.get(metier, metier)


def bourgeons(state, vue) -> tuple:
    """({metier: [Horizon]}, [ce qui est ouvert, ou ne tient a aucun metier])."""
    par, sans = {}, []
    ids = {m.id for m in vue.metiers}
    vus = set()
    for e in [*arbre_lu.prochains(state, state.viewer, 4), *arbre_lu.horizon(state, state.viewer, 14)]:
        if e.geste.lower() in vus:
            continue
        vus.add(e.geste.lower())
        if e.ouvert and e.marque:
            sans.append(e)  # ce que le jeu vient d'ouvrir (« Les campements ») ; un geste neuf, lui, est deja une feuille marquee « neuf »
        elif not (e.essaye or e.ouvert) and _id(e.metier) in ids and "absent" not in e.manque:
            par.setdefault(_id(e.metier), []).append(e)  # ce que votre terre n'a pas n'approche pas : sa page le dit (le joueur neuf : un feutre sans laine, dix ans)
    return par, sans


def _cle(e) -> str:
    return f"tech:{e.marque}" if e.marque else f"geste:{e.cle}"


def _grand(s: str) -> str:
    return s[:1].upper() + s[1:]


def _branche(surf, pts: list, w0: float, w1: float, col) -> None:
    """Une branche qui s'affine."""
    n, haut, bas = len(pts), [], []
    for i, (x, y) in enumerate(pts):
        (xa, ya), (xb, yb) = pts[max(0, i - 1)], pts[min(n - 1, i + 1)]
        d = math.hypot(xb - xa, yb - ya) or 1.0
        nx, ny, e = -(yb - ya) / d, (xb - xa) / d, (w0 + (w1 - w0) * i / (n - 1)) / 2
        haut.append((x + nx * e, y + ny * e))
        bas.append((x - nx * e, y - ny * e))
    poly = haut + bas[::-1]
    pygame.draw.polygon(surf, col, poly)
    pygame.draw.aalines(surf, col, True, poly)


def _feuille(surf, x: float, y: float, angle: float, t: float, col) -> None:
    c, s = math.cos(angle), math.sin(angle)
    forme = ((0, 0), (0.35, -0.42), (0.75, -0.38), (1.25, 0), (0.75, 0.38), (0.35, 0.42))
    pts = [(x + t * (a * c - b * s), y + t * (a * s + b * c)) for a, b in forme]
    pygame.draw.polygon(surf, col, pts)
    pygame.draw.aalines(surf, col, True, pts)


def _bourgeon(surf, x: float, y: float) -> None:
    for k in range(6):
        a = k * math.pi / 3
        pygame.draw.circle(surf, BOURGEON, (round(x + 5 * math.cos(a)), round(y + 5 * math.sin(a))), 1)
    pygame.draw.circle(surf, BOURGEON, (round(x), round(y)), 2)


def placer(state, vue, w: int, h: int, de: int | None = None) -> dict:
    """Ou va chaque chose, sur une surface de w x h : {"branches", "feuilles", "mots" [(texte, police, couleur, x, y)], "clics" {cle: rect}, "survols"}."""
    gras, mini = theme.font("mini_gras"), theme.font("mini")
    fort = theme.font("texte_gras")
    par, sans = bourgeons(state, vue) if de is None else ({}, [])
    metiers = {m.id: m for m in vue.metiers}
    traits: list = []  # les tiges deja posees : aucun nom dessus
    cx, sol = w / 2, h - 34
    out = {"branches": [], "feuilles": [], "mots": [], "clics": {}, "survols": [], "cx": cx, "sol": sol, "sans": sans, "nommes": set()}
    pris: list = []

    def libre(rc) -> bool:
        return rc.collidelist(pris) < 0 and rc.x >= 6 and rc.right <= w - 6 and rc.y >= 2 and rc.bottom <= h - 24

    for s, ids in ((-1, GAUCHE), (1, DROITE)):
        lot = [metiers[u] for u in ids if u in metiers]
        vifs = {m.id: sorted((vue.noeuds[n] for n in m.ids_vivants(vue.noeuds)), key=lambda n: (n.etat != "reine", -n.part, -n.quand)) for m in lot}
        y, bande = 4.0, (sol - 6) / len(lot)  # A LA MEME HAUTEUR, toujours : la peche montait de 60 pixels en trois ans (le joueur neuf a clique dans le vide)
        dessus = 1 if bande >= 78 else 0  # les rangees de noms au-dessus de son titre
        for k, m in enumerate(lot):
            reine = vifs[m.id][0] if vifs[m.id] else None
            epais = 4 + 34 * min(0.55, m.part)
            by = y + 25 + dessus * RANG
            rangs = dessus + max(1, int((y + bande - by - epais / 2 - 2) // RANG))
            ty = h * 0.34 + (sol - 14 - h * 0.34) * (k + 0.5) / len(lot)
            nom = reine.nom if reine is not None else ""
            mot, val = arbre_lu.effet_en_deux(m.effet)
            effet = f"{val} {mot}" if val else ""
            place = max(gras.size(nom)[0], mini.size(effet)[0])
            titre, pct = m.nom, f"{round(100 * m.part)} %"
            tw = fort.size(titre)[0] + 8 + gras.size(pct)[0]
            bout = max(150 + tw + 14, min(cx - 26 - place, 300 + 520 * m.part))
            bout = min(bout, cx - 26 - place)
            pts = ra._bezier((cx + s * 4, ty), (cx + s * 60, ty - 14), (cx + s * 84, by + 4), (cx + s * 150, by), 14) + [(cx + s * (150 + (bout - 150) * j / 6), by - 5 * j / 6) for j in range(1, 7)]
            col = _lerp(SOMBRE, BOIS, min(1.0, 0.25 + 3.5 * m.part))
            out["branches"].append((pts, epais, max(2.0, epais * 0.3), col, m))
            # Son titre, au-dessus.
            x0 = cx + s * 150
            tx = x0 if s > 0 else x0 - tw
            ty0 = by - epais / 2 - 19
            rc = pygame.Rect(tx - 4, ty0 - 1, tw + 26, 19)
            pris.append(rc)
            couleur = C.braise if m.encourage else C.ocre_jaune
            out["mots"] += [(titre, "texte_gras", couleur, tx, ty0 - 1), (pct, "mini_gras", C.os if m.part >= 0.1 else C.lin, tx + tw - gras.size(pct)[0], ty0 + 1)]
            d = m.part - m.avant
            out["survols"].append((rc, "metier", m.id))
            if abs(d) >= arbre_lu.MONTE or m.encourage:
                out.setdefault("signes", []).append((tx + tw + 4, ty0 + 8, d if abs(d) >= arbre_lu.MONTE else 0.0, m.encourage))
            a, b = sorted((cx + s * 60, cx + s * bout))
            out["clics"][f"metier:{m.id}:b"] = (int(a), int(by - epais / 2 - 3), int(b - a), int(epais + 6))
            out["clics"][f"metier:{m.id}:t"] = tuple(rc)
            pris.append(pygame.Rect(int(a), int(by - epais / 2 - 1), int(b - a), int(epais + 2)))
            # Au bout : la facon de faire d'aujourd'hui, et ce qu'elle change.
            ex, ey = cx + s * bout, by - 5
            if reine is not None:
                lx = ex + s * 21
                rc = pygame.Rect(int(lx if s > 0 else lx - place), int(ey - 10), place, 36 if effet else 18)
                out["mots"].append((nom, "mini_gras", C.os, rc.x if s > 0 else rc.right - gras.size(nom)[0], ey - 9))
                if effet:
                    vw = gras.size(val + " ")[0]
                    xx = rc.x if s > 0 else rc.right - vw - mini.size(mot)[0]
                    out["mots"] += [(val, "mini_gras", C.bon, xx, ey + 8), (mot, "mini", C.cendre, xx + vw, ey + 8)]
                pris.append(rc.inflate(14, 2))
                out["feuilles"].append((ex, ey, 0.0 if s > 0 else math.pi, 13, C.ocre_jaune, reine.n))
                plein = rc.union(pygame.Rect(int(ex - 14), int(ey - 9), 28, 18))
                out["clics"][f"noeud:{reine.n}"] = tuple(plein)
                out["survols"].append((plein, "noeud", reine.n))
                out["nommes"].add(reine.n)
            # Ce qui approche d'abord, puis ce qui sert le plus : un nom la ou il y a la place.
            neufs = [n for n in vifs[m.id][1:] if _neuf(n, vue)]
            essais = sorted((q for q in (vue.noeuds[n] for n in m.noeuds) if q.etat == "essai" and not q.fin and _neuf(q, vue)), key=lambda q: -q.quand)
            suite = [("n", n) for n in neufs] + [("n", n) for n in essais[:1]] + [("b", e) for e in par.get(m.id, ())[:2]] + [("n", n) for n in vifs[m.id][1:] if n not in neufs]
            restes = []
            for genre, q in suite:
                mot = _grand(q.geste) if genre == "b" else q.nom
                raisons = [r for r in ((_raison(q, m.id),) if genre == "b" else ("à l'essai" if q.etat == "essai" else "neuf" if _neuf(q, vue) else "",)) if r] + [""]
                mis = None
                for raison in raisons:
                    long_ = mini.size(mot)[0] + (mini.size("  " + raison)[0] if raison else 0)
                    for r in sorted((r for r in range(-dessus, rangs - dessus + 1) if r), key=lambda r: (abs(r), r < 0)):
                        yy = by + epais / 2 + 13 + (r - 1) * RANG if r > 0 else ty0 - 9 + (r + 1) * RANG - 2
                        if not y - 2 <= yy - 8 or yy + 8 > y + bande + 3:
                            continue
                        for dx in range(int(bout) - 40, 165, -22):
                            fx = cx + s * dx
                            rc = pygame.Rect(int(fx + 16 if s > 0 else fx - 16 - long_), int(yy - 8), long_, 16)
                            tige = ((fx - s * 20, by + (3 if r > 0 else -3)), (fx, yy))
                            if libre(rc.inflate(14, 1)) and libre(pygame.Rect(int(fx - 8), int(yy - 7), 16, 14)) and not any(p.clipline(*tige) for p in pris if not p.collidepoint(tige[0])) and not any(rc.clipline(*t) for t in traits):
                                mis = (fx, yy, rc, tige, raison)
                                break
                        if mis:
                            break
                    if mis:
                        break
                if mis is None:
                    if genre == "n" and q.etat != "essai":
                        restes.append(q)
                    continue
                fx, yy, rc, tige, raison = mis
                traits.append(tige)
                pris.append(rc.union(pygame.Rect(int(fx - 8), int(yy - 7), 16, 14)).inflate(4, 1))
                plein = rc.union(pygame.Rect(int(fx - 8), int(yy - 8), 16, 16))
                teinte = BOURGEON if genre == "b" else C.lin if q.etat == "vive" else C.cendre
                out["mots"].append((mot, "mini", teinte, rc.x, yy - 8))  # le nom, puis ce qui manque : dans ce sens des deux cotes
                if raison:
                    out["mots"].append((raison, "mini", C.bon if raison == "neuf" else C.cendre, rc.right - mini.size(raison)[0], yy - 8))
                if genre == "b":
                    out.setdefault("bourgeons", []).append((tige, fx, yy))
                    out["clics"][_cle(q)] = tuple(plein)
                    out["survols"].append((plein, "geste", q))
                else:
                    out.setdefault("tiges", []).append((tige, col))
                    out["feuilles"].append((fx, yy, 0.0 if s > 0 else math.pi, 9, VIVE if q.etat == "vive" else ESSAI, q.n))
                    out["clics"][f"noeud:{q.n}"] = tuple(plein)
                    out["survols"].append((plein, "noeud", q.n))
                    out["nommes"].add(q.n)
            # Les autres : une feuille, sur la branche.
            for j, q in enumerate(restes[:24]):
                t = (j + 1) / (min(24, len(restes)) + 1)
                dx = 120 + (bout - 130) * t
                fx, sens = cx + s * dx, -1 if j % 2 and not 140 < dx < 180 + tw else 1  # jamais sur son titre
                loin = max(0.0, (dx - 150) / max(1.0, bout - 150))
                ep = epais + (max(2.0, epais * 0.3) - epais) * (14 + 6 * loin) / 20
                fy = by - 5 * loin + sens * (ep / 2 - 1)  # elle tient a la branche (le joueur neuf l'a crue tombee)
                out["feuilles"].append((fx, fy, sens * 0.9 if s > 0 else math.pi - sens * 0.9, 9, VIVE if q.etat == "vive" else ESSAI, q.n))
                rc = pygame.Rect(int(fx - 6), int(fy - 6 + 4 * sens), 13, 12)
                out["clics"][f"noeud:{q.n}"] = tuple(rc)
                out["survols"].append((rc, "noeud", q.n))
            y += bande
    return out


def _neuf(n, vue) -> bool:
    """Trouve dans l'annee : l'arbre le marque (le joueur neuf : « l'arc bientôt », puis plus rien, il etait arrive)."""
    return n.quand > max(0.01, vue.jour - 1.0) and not n.retour


def _raison(e, u: str = "") -> str:
    """Quand, et comment : « un an environ, en l'encourageant » (« bientôt » ne disait rien : dix fois sur douze, le joueur neuf) ; sinon ce qui manque."""
    for tete in (arbre_lu.ENCOURAGER, arbre_lu.CONTINUER):
        for dit in e.mene[:1]:
            if dit.startswith(tete) and dit.endswith((" environ)", "quelques mois)")):
                qui, _, temps = dit[len(tete):-1].rpartition(" (")
                return f"{temps}, en {'l' + chr(39) + 'encourageant' if ra._ID.get(qui[:1].upper() + qui[1:]) == u else 'encourageant : ' + qui}"
    if e.pret or e.manque == arbre_lu.SUFFIT:
        return "l'idée peut venir"
    return e.manque


def _dessiner(surf, po: dict, w: int, h: int, gens: int, eux: bool = False) -> None:
    cx, sol = po["cx"], po["sol"]
    pygame.draw.ellipse(surf, (38, 30, 22), (int(cx - 210), int(sol - 6), 420, 30))
    for pts, w0, w1, col, m in sorted(po["branches"], key=lambda b: b[1]):
        _branche(surf, pts, w0, w1, col)
        if m.encourage:
            pygame.draw.aalines(surf, C.braise, False, [(x, y - 1) for x, y in pts])
    haut = min(pts[0][1] for pts, *_ in po["branches"]) - 10
    tronc = [(cx - 26, sol + 8), (cx - 17, sol - 30), (cx - 12, (haut + sol) / 2), (cx - 5, haut + 4), (cx, haut - 2), (cx + 5, haut + 4), (cx + 12, (haut + sol) / 2), (cx + 17, sol - 30), (cx + 26, sol + 8)]
    pygame.draw.polygon(surf, BOIS, tronc)
    pygame.draw.aalines(surf, BOIS, True, tronc)
    for (a, b), col in po.get("tiges", ()):
        pygame.draw.aaline(surf, _lerp(col, C.lin, 0.15), a, b)
    for (a, b), fx, fy in po.get("bourgeons", ()):
        ra._points(surf, [a, b], BOURGEON, 5.0)
        _bourgeon(surf, fx, fy)
    for x, y, angle, t, col, _n in po["feuilles"]:
        _feuille(surf, x, y, angle, t, col)
    for x, y, d, feu in po.get("signes", ()):
        if feu:
            surf.blit(theme.icon("feu", 14, C.braise), (int(x), int(y - 7)))
        elif d:
            theme._arrow(surf, int(x), int(y - 3), d > 0, C.bon if d > 0 else C.cendre)
    for mot, police, col, x, y in po["mots"]:
        ra._nom(surf, theme.font(police), mot, col, x, y + 1)
    f = theme.font("mini")
    dit = f"{gens} gens"
    ra._nom(surf, theme.font("mini_gras"), dit, C.os, cx - theme.font("mini_gras").size(dit)[0] / 2, sol + 12)
    x = 12
    if po["sans"]:
        ra._nom(surf, f, "Vos gens savent maintenant :", C.cendre, x, h - 21)
        x += f.size("Vos gens savent maintenant :")[0] + 10
    for e in po["sans"][:3]:
        mot = e.geste
        lw = f.size(mot)[0]
        if x + lw > cx - 60:
            break
        ra._nom(surf, f, mot, C.bon, x, h - 21)
        po["clics"][_cle(e)] = (x, h - 23, lw, 18)
        po["survols"].append((pygame.Rect(x, h - 23, lw, 18), "geste", e))
        x += lw + 22
    aide = "Une feuille : une invention. Clic sur une branche : la voir en grand." if eux else "Une feuille : une invention. En pointillé : ce qui approche. Clic sur une branche : la voir en grand, l'encourager."
    if f.size(aide)[0] < cx - 60:
        ra._nom(surf, f, aide, C.cendre, w - 12 - f.size(aide)[0], h - 21)


def metier_de(state, vue, pick) -> str:
    """Le metier que ce choix ouvre en grand ; "" : l'arbre entier."""
    n = ra.noeud_de(pick)
    if n in vue.noeuds:
        return vue.noeuds[n].metier
    if not isinstance(pick, str) or n:
        return ""
    if pick.startswith("geste:"):
        e = arbre_lu.a_venir(state, state.viewer, pick[6:])
        return _id(e.metier) if e is not None else ""
    a = arbre_lu.ancien(state, state.viewer, pick)
    return a.metier or vue.metiers[0].id if a is not None else ""


def _un_metier(surf, state, vue, u: str, pick, w: int, h: int, de: int | None = None) -> tuple:
    """Un metier en grand : (clics, bulles)."""
    m = next(x for x in vue.metiers if x.id == u)
    clics, bulles = {}, []
    mini, gras = theme.font("mini"), theme.font("mini_gras")
    # A gauche, tous les metiers : on passe de l'un a l'autre.
    lw, pas = 236, min(30, (h - 40) // len(vue.metiers))
    ra._ecrit(surf, gras, "‹ Revenir à l'arbre", C.braise, 10, 8)
    clics["arbre_liste:haut"] = (0, 0, lw, 30)  # la fiche du bas a le sien (« arbre_liste ») : le meme nom, et celui-ci ne repondait plus
    for k, x in enumerate(vue.metiers):
        y = 36 + k * pas
        if x.id == u:
            pygame.draw.polygon(surf, _lerp(ra.FOND, C.ocre, 0.32), theme.chamfer((0, y, lw, pas - 2), 5))
        ty = y + (pas - 2 - mini.get_height()) // 2
        col = C.braise if x.encourage else C.os if x.id == u or x.part >= 0.1 else C.lin
        ra._ecrit(surf, gras if x.id == u else mini, x.nom, col, 10, ty, lw - 70)
        ra._ecrit(surf, gras if x.id == u else mini, f"{round(100 * x.part)} %", col, lw - 12, ty, droite=True)
        clics[f"metier:{x.id}"] = (0, y, lw, pas - 2)
    pygame.draw.line(surf, C.bois, (lw + 10, 6), (lw + 10, h - 8))
    x0 = lw + 30
    # En grand : son nom, son nombre, sa flamme.
    tw = ra._ecrit(surf, "titre", m.nom, C.ocre_jaune, x0, 0)
    part = f"{round(100 * m.part)} % des efforts" + (f", {'monte' if m.part > m.avant else 'baisse'} ({round(100 * m.avant)} % {m.depuis})" if abs(m.part - m.avant) >= arbre_lu.MONTE else "")
    ra._ecrit(surf, mini, part, C.lin, x0 + tw + 16, 12)
    if de is None:
        clics[f"enc:{u}"] = (w - 210, 4, 200, 30)
    mot, val = arbre_lu.effet_en_deux(m.effet)
    vw = ra._ecrit(surf, "titre", val or "0", C.bon if val else C.cendre, x0, 38)
    ra._ecrit(surf, "texte", mot if val else m.mot, C.os, x0 + vw + 10, 48)
    if m.sens and m.hier:
        ra._ecrit(surf, mini, f"{'en hausse' if m.sens > 0 else 'en baisse'} · {m.depuis} : {m.hier}", C.bon if m.sens > 0 else C.mauvais, x0 + vw + 24 + theme.font("texte").size(mot)[0], 49)
    y0, cw = 84, (w - x0 - 10) // 3
    rangs = max(2, (h - y0 - 24) // 20)
    lot = [vue.noeuds[n] for n in m.noeuds]
    vifs = sorted((n for n in lot if n.etat in ("reine", "vive")), key=lambda n: (n.etat != "reine", -n.part))
    vieux = sorted((n for n in lot if n.etat not in ("reine", "vive")), key=lambda n: -(n.fin or n.quand))
    choisi = ra.noeud_de(pick)
    for c, (titre, noeuds) in enumerate((("Ce qu'ils font", vifs), ("Essayé ou laissé", vieux))):
        x = x0 + c * cw
        ra._titre(surf, titre, x, y0)
        if c == 0 and noeuds:  # « 100 % et 100 % » : de quoi ? (le joueur neuf)
            ra._ecrit(surf, mini, "qui s'en sert", C.cendre, x + cw - 34, y0, droite=True)
        for j, n in enumerate(noeuds[:rangs]):
            y = y0 + 22 + 20 * j
            if j == rangs - 1 and len(noeuds) > rangs:
                ra._ecrit(surf, mini, f"et {len(noeuds) - j} autres, dans « Les années »", C.cendre, x, y)
                break
            droite = f"{round(100 * n.part)} %" if c == 0 else "à l'essai" if n.etat == "essai" and not n.fin and _neuf(n, vue) else f"an {int(n.fin or n.quand)}" if n.quand or n.fin else ""
            rw = ra._ecrit(surf, mini, droite, C.lin if c == 0 else C.cendre, x + cw - 34, y, droite=True)
            col = C.braise if n.n == choisi else C.os if n.etat == "reine" else C.lin if c == 0 else C.cendre
            ra._ecrit(surf, gras if n.etat == "reine" or n.n == choisi else mini, n.nom, col, x, y, cw - 44 - rw, bulles=bulles)
            clics[f"noeud:{n.n}"] = (x - 4, y - 1, cw - 26, 19)
        if not noeuds:
            ra._ecrit(surf, mini, "Rien encore.", C.cendre, x, y0 + 22)
    x, y = x0 + 2 * cw, y0 + 22
    if de is not None:  # l'arbre d'un autre : a cote, le votre
        moi = arbre_lu.lire(state, state.viewer)
        mien = next((q for q in moi.metiers if q.id == u), None) if moi is not None else None
        ra._titre(surf, "Chez vous", x, y0)
        if mien is not None:
            mot, val = arbre_lu.effet_en_deux(mien.effet)
            ra._ecrit(surf, gras, mien.fait or "Rien encore.", C.os, x, y, cw - 14, bulles=bulles)
            vw = ra._ecrit(surf, gras, val or "0", C.bon if val else C.cendre, x, y + 20)
            ra._ecrit(surf, mini, f"{mot if val else mien.mot} · {round(100 * mien.part)} % des efforts", C.lin, x + vw + 6, y + 20, cw - 20 - vw, bulles=bulles)
        return clics, bulles
    ra._titre(surf, "Ensuite", x, y0)
    par, _sans = bourgeons(state, vue)
    suite = par.get(u, [])
    if not suite and (e := arbre_lu.en_vue(state, state.viewer, u)) is not None and hasattr(e, "geste"):
        suite = [e]
    for e in suite:
        if y + 58 > h:
            break
        ra._ecrit(surf, gras, _grand(e.geste), BOURGEON, x, y, cw - 14, bulles=bulles)
        ra._ecrit(surf, mini, "Tout est prêt : l'idée peut venir" if e.pret else "Il suffit de s'y mettre" if e.manque == arbre_lu.SUFFIT else _grand(e.manque), C.lin, x, y + 18, cw - 14, bulles=bulles)
        if e.mene:
            ra._ecrit(surf, mini, _grand(e.mene[0]), C.cendre, x, y + 36, cw - 14, bulles=bulles)
        clics[_cle(e)] = (x - 4, y - 2, cw - 8, 56)
        y += 64
    if not suite:
        for k, s in enumerate(ra._lignes(mini, ra.PLAFOND, cw - 14, 3)):
            ra._ecrit(surf, mini, s, C.cendre, x, y + 18 * k)
    return clics, bulles


def _page(r, state, lay, vue, pick) -> dict:
    bx, by, bw, bh = lay["box"]
    aside = lay["aside"][2] + 10 if lay.get("aside") else 0
    de = lay["de"]
    cle = (pick, de, bw, bh, aside, tuple(m.encourage for m in vue.metiers))
    hit = _GARDE.get("page")
    if hit is not None and hit["vue"] is vue and hit["cle"] == cle:
        return hit
    surf = pygame.Surface((bw, bh), 0, r.screen)
    surf.fill(C.nuit)
    surf.blit(theme._gradient_card(bw, bh, (41, 31, 24), (20, 15, 12), 8), (0, 0))
    pygame.draw.polygon(surf, C.bois, theme.chamfer((0, 0, bw, bh), 10), 2)
    bulles = ra._haut(surf, lay, vue, bx, by)
    x0, y0 = 12 + aside, 10 + ra.TETE
    u = metier_de(state, vue, pick)
    out = {"vue": vue, "cle": cle, "surf": surf, "metier": u, "survols": []}
    px, py, pw, ph = lay["detail"]
    if u:
        w, h = bw - x0 - 12, py - by - y0 - 8
        zone = surf.subsurface((x0, y0, w, h))
        clics, dits = _un_metier(zone, state, vue, u, pick, w, h, de)
        bulles += [((x + x0, y + y0, a, b), s) for (x, y, a, b), s in dits]
        clics = {k: (x + x0, y + y0, a, b) for k, (x, y, a, b) in clics.items()}
    else:
        clics, (w, h) = {}, (bw - x0 - 12, bh - y0 - 10 if de is None else py - by - y0 - 4)
        zone = surf.subsurface((x0, y0, w, h))
        po = placer(state, vue, w, h, de)
        _dessiner(zone, po, w, h, arbre.gens_de(state, state.viewer if de is None else de), de is not None)
        clics = {k: (x + x0, y + y0, a, b) for k, (x, y, a, b) in po["clics"].items()}
        out["survols"] = [(pygame.Rect(rc).move(x0, y0), g, q) for rc, g, q in po["survols"]]
    if u or de is not None:
        bas = ra._bas(r, state, vue, pick, (pw, ph), de)
        surf.blit(bas["surf"], (px - bx, py - by))
        clics.update({k: (x + px - bx, y + py - by, a, b) for (x, y, a, b), k in bas["liens"]})
        bulles += [((x + px - bx, y + py - by, a, b), s) for (x, y, a, b), s in bas["bulles"]]
    out.update(clics=clics, bulles=bulles)
    _GARDE["page"] = out
    return out


def draw(r, state, lay: dict, pick, ui: dict | None = None) -> dict:
    """L'ecran, cette image ; rend ses clics {cle: rect}."""
    screen, vue = r.screen, lay["world"]["vue"]
    n = ra.noeud_de(pick)
    if n and n not in vue.noeuds:
        pick = None
    page = _page(r, state, lay, vue, pick)
    bx, by, bw, bh = lay["box"]
    fx, fy, fw, fh = layout.backdrop_rect(*screen.get_size())
    for rect in ((fx, fy, fw, by - fy), (fx, by + bh, fw, fy + fh - by - bh), (fx, by, bx - fx, bh), (bx + bw, by, fx + fw - bx - bw, bh)):
        if rect[2] > 0 and rect[3] > 0:
            fenetres.backdrop(r, rect)
    theme.occlude((bx, by, bw, bh))
    screen.blit(page["surf"], (bx, by))
    mx, my = fenetres.pointer()
    clics = {k: (x + bx, y + by, a, b) for k, (x, y, a, b) in page["clics"].items()}

    def dans(rect) -> bool:
        return rect[0] <= mx < rect[0] + rect[2] and rect[1] <= my < rect[1] + rect[3]

    ra.onglets(screen, lay, dans)
    sw, sh = screen.get_size()
    rail = ((sw - layout.TAB_W - 8, 0, layout.TAB_W + 8, sh),)
    metiers = {m.id: m for m in vue.metiers}
    if page["metier"] and lay["de"] is None:
        m, rect = metiers[page["metier"]], clics[f"enc:{page['metier']}"]
        theme.button(screen, rect, "Ne plus encourager" if m.encourage else "Encourager", "second", True, dans(rect), icon_key="feu", active=m.encourage)
        if dans(rect):
            theme.tooltip(screen, ra.bulle_feu(m, arbre.tenu_de(state.tribes[state.viewer], m.id), next((ra._petit(x.nom) for x in vue.metiers if x.encourage and x.id != m.id), ""), arbre.il_manque(state, state.tribes[state.viewer], m.id), ra._attendre(state, m.id)),
                          mx + 16, my + 18, 420, near=(mx, my), terms=False, keep=rail)
            return clics
    for rc, genre, q in reversed(page["survols"]):
        x, y, a, b = rc[0] + bx, rc[1] + by, rc[2], rc[3]
        if dans((x, y, a, b)):
            pygame.draw.rect(screen, C.braise, (x - 2, y - 1, a + 4, b + 2), 1, 3)
            if genre == "noeud":
                lignes = ra.bulle(vue, q)
            elif genre == "metier":
                lignes = ra.bulle_metier(metiers[q], lay["de"] is not None)
            else:
                lignes = [(_grand(q.geste), C.os, "petit"), (_grand("c'est ouvert" if q.ouvert else q.manque), C.bon if q.ouvert else C.braise, "mini")] + ([(ra._y_mene(q), C.lin, "mini")] if q.mene else [])
            theme.tooltip(screen, lignes, mx + 16, my + 18, 440, near=(mx, my), terms=False, keep=rail)
            break
    else:
        for (x, y, a, b), lignes in page["bulles"]:
            if dans((x + bx, y + by, a, b)):
                theme.tooltip(screen, lignes, mx + 16, my + 18, 460, avoid=(x + bx, y + by, a, b), terms=False)
                break
    return clics
