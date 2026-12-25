"""LES UNITES ET LES LIEUX, en figures : ce que Renderer.draw en montre (2026-12-22).

Le meme savoir que les jetons d'avant (a qui, combien, ou elle marche, sa
faim, la guerre, le feu, le clan qui se detache, le chef, la bande choisie),
aux memes places (layout.band_screen_positions) ; figures.py dessine. pose
dessine les figures et inscrit leurs boites ; nombres place les plaques
(Renderer.label_spot : aucune sur une autre ni sur une figure) ; finir pose
par-dessus les chemins ce qui doit toujours se voir (la marche, les nombres,
la faim, le feu). Les lieux : campement, cache, souvenir. La souris vise ce
qui est dessine : touche, touche_lieu (partie_carte). Sous l'ecran de
chargement : preparer.
"""

from __future__ import annotations

import math

import pygame

from src.kora import chiefs, figures, glisse, places, points, reel, rive, tech, theme
from src.kora.batiments import palisade_state
from src.kora.globe import hex_to_globe_screen
from src.kora.layout import LABEL_DIST, shown_heading, shown_on_map
from src.kora.theme import C

BRONZE = 2  # l'age du bronze (tech.ERAS)
HIVER = 3  # la saison d'une case (World.fill_season)
# Le front des saisons au sol (reel_gl.SEASON_BLUR, trois passes) : le poids des
# rangees voisines (une saison avance par rangees entieres : une case suffit).
FRONT = tuple((d, (18 - abs(d)) / 108.0) for d in range(-15, 16, 3))


def _marche(r, state, band, vue):
    """(dx, dy, le ton) de sa marche a l'ecran, ou None (layout.shown_heading)."""
    heading = shown_heading(state, band)
    if heading is None:
        return None
    to = hex_to_globe_screen(heading[0], state.world, *vue)
    base = hex_to_globe_screen(heading[2], state.world, *vue)
    if to is None or base is None:
        return None
    dx, dy = to[0] - base[0], to[1] - base[1]
    if math.hypot(dx, dy) < 0.5:
        return None
    return dx, dy, {"repli": C.mauvais, "retour": C.lin}.get(heading[1], C.os)


def _corps(state, band, nombre, x, y, go) -> figures.Unite:
    """Ce qui fait la forme d'une unite : son genre, ses gens, ses murs."""
    u = figures.Unite(x, y, C.os, gens=nombre, graine=band.id % 97)
    age = tech.age_of(state.tribes[band.tribe_id]) if band.tribe_id in state.tribes else 0
    if band.village:
        u.genre, u.plan = "village", figures.plan_de(band.village)
        site = state.sites.get(band.village)
        if site is not None:
            u.mur = places.level(site, "palissade") if palisade_state(site) == "built" else 0
        u.ville = age >= BRONZE and u.gens >= figures.VILLE_MIN
    elif band.kind == "armee":
        u.genre, u.bronze = "armee", age >= BRONZE
    if go is not None and not band.village:
        u.cap = figures.cap_de(band.id, go[0], go[1])
    return u


def _unite(r, state, band, nombre, x, y, selected_id, hostile, burning, go) -> figures.Unite:
    u = _corps(state, band, nombre, x, y, go)
    u.couleur = r._people_color(state, band.tribe_id)
    u.mien = band.tribe_id == state.viewer
    u.chef = chiefs.is_chief_band(state, band)
    u.choisi = selected_id == band.id
    u.hostile = band.tribe_id in hostile
    if band.village:
        u.feu = band.id in burning
        u.titre = places.name(state.sites[band.village]) if band.village in state.sites else ""
    elif u.mien and band.kind != "armee" and band.leader is not None:
        # Les bandes des autres, les troupes : le nombre seul (le nom au survol).
        u.titre = band.leader.name
    if u.mien and not u.chef and band.kind != "armee":
        risk = chiefs.clan_view(state, band)["risk"]
        u.danger = risk if risk >= 2 else 0
    return u


def neige_a(r, state, col: float, row: float) -> int:
    """La neige sur les toits de ce lieu (0 a figures.NEIGES) : la part de
    l'hiver autour de sa rangee, s'il y fait assez froid (la regle du sol,
    reel_gl : l'hiver, sous 0,76 de chaleur ; partout, sous 0,60). C'est la
    part que le sol montre a cette image (reel_gl.Realistic.year, qui glisse
    d'une semaine a l'autre) : les toits blanchissent par degres, avec lui ;
    sans carte graphique, le front etale sur les memes rangees."""
    if not reel.on():
        return 0
    planet = r._planet_for(state.world)
    froid = planet.__dict__.get("_chaleur")
    if froid is None:
        froid = planet.__dict__["_chaleur"] = reel.relief_of(planet)["temp"]
    h, w = froid.shape[:2]
    chaud = float(froid[min(h - 1, max(0, int(row / planet.height * h))), int(col / planet.width * w) % w]) / 255.0 * 1.2
    if chaud >= 0.76:
        return 0
    r0 = min(planet.height - 1, max(0, int(round(row))))
    sol = getattr(getattr(getattr(r, "_gpu", None), "realistic", None), "year", None)
    if sol is not None and len(sol) == planet.height:
        part = float(sol[r0, HIVER])
    else:
        lignes = planet.shown_seasons()[0]
        part = sum(p for d, p in FRONT if lignes[min(len(lignes) - 1, max(0, r0 + d))][0] == HIVER)
    t = min(1.0, (0.76 - chaud) / 0.16)
    return round(figures.NEIGES * t * t * (3 - 2 * t) * part)


# LE PAS : quatre instants par foulee de deux pas. Il suit le chemin fait, pas
# le temps (en pause, rien ne bouge), mais pas plus vite que PAS_PAR_SECONDE :
# aux grandes vitesses, des jambes qui suivraient le sol clignoteraient.
PAS_PX = 5.4
PAS_PAR_SECONDE = 6.0


def _pas(r, state, band, case: float, k: float, now: float) -> int:
    """L'instant du pas (0 a 3) d'une unite qui marche ; `case` : les pixels
    d'une case, `k` : l'echelle de la figure."""
    livre = r.__dict__.setdefault("_pas_faits", {})
    if len(livre) > 2000:
        livre.clear()
    (col, row), _still = glisse.spot(state, band)
    vieux = livre.get(band.id)
    if vieux is None:
        livre[band.id] = (col, row, float(band.id % 4), now)
        return band.id % 4
    c, l_, fait, quand = vieux
    large = state.world.width
    dc = (col - c + large / 2) % large - large / 2
    d = math.hypot(dc, (row - l_) * 0.87) * case / (PAS_PX * max(0.3, k))
    # Une partie qui charge, une bande qui saute : ce n'est pas une marche.
    fait += min(d, PAS_PAR_SECONDE * min(0.2, now - quand)) if d * PAS_PX < 400 else 0.0
    livre[band.id] = (col, row, fait % 4.0, now)
    return int(fait) % 4


def touche(state, band, x, y, dist, mx, my) -> bool:
    """La souris (mx, my) est-elle sur la figure de cette bande, dessinee en
    (x, y) ? (partie_carte.token_at_pixel ; le style ancien : non, le rayon
    du jeton suffit)."""
    if not figures.actif():
        return False
    go = (1.0, 0.0) if shown_heading(state, band) is not None else None
    u = _corps(state, band, band.population, x, y, None)
    if go is not None and not band.village:
        u.cap = 0
    return figures.touche(u, dist, mx, my)


def touche_lieu(sid, x, y, dist, mur, mx, my) -> bool:
    """La meme chose, d'un village dont on se souvient (partie_carte.
    seen_village_at_pixel)."""
    return figures.actif() and figures.touche(_souvenir("village", x, y, C.os, mur, 0.0, sid), dist, mx, my)


def preparer(r, state, dist: float) -> None:
    """SOUS L'ECRAN DE CHARGEMENT (app.play) : les images cuites se lisent, les
    lits des rivieres se preparent, et les gens que l'on connait prennent la
    couleur de leur peuple, a la taille ou l'on va les voir. Sans cela, la
    premiere image de la partie, ou la premiere fois qu'on voit un peuple,
    coutait jusqu'a 27 ms."""
    if not figures.actif():
        return
    if reel.on():
        rive.preparer(state, r._planet_for(state.world), reel.ribbons)
    figures.lire_tout()
    (k, vu), (ks, _vs), _loin = figures.niveaux(dist)
    k = k if vu else ks
    for band in sorted(state.bands.values(), key=lambda b: b.id):
        if band.population <= 0 or not shown_on_map(state, band):
            continue
        couleur = r._people_color(state, band.tribe_id)
        neige = neige_a(r, state, *points.to_colrow(*points.point_of(state.world, band)))
        for go in ((None,) if band.village else (None, (1.0, 0.0))):
            u = _corps(state, band, band.population, 0, 0, go)
            u.chef = chiefs.is_chief_band(state, band)
            for phase in range(4 if go is not None else 1):
                figures.nouvelle_image()
                u.phase = phase
                figures.sprite(u.nom(not vu), couleur, k, 0.0, neige)


def pose(r, state, spots, selected_id, hunger, hostile, marching, pawns, vue, compte, balise) -> list:
    """Les figures, du fond vers l'avant. Remplit `pawns` (leurs boites) et
    `marching` (vers ou elles vont) ; rend ce que `nombres` et `finir`
    attendent. compte, balise : render.shown_count (le nombre montre) et
    render._draw_beacon (la bande choisie, vue de loin)."""
    figures.nouvelle_image()
    if reel.on():
        rive.preparer(state, r._planet_for(state.world), reel.ribbons)
    w, h = r.screen.get_size()
    dist = vue[-1]
    t = pygame.time.get_ticks() / 1000.0
    case = rive.case_px(state.world, vue[-2], dist)
    (kp, vu), (ks, _vs), loin = figures.niveaux(dist)
    gens = []
    for band_id, (bx, by, radius) in spots.items():
        if bx < -70 or by < -60 or bx > w + 70 or by > h + 60:
            continue
        band = state.bands[band_id]
        go = _marche(r, state, band, vue)
        u = _unite(r, state, band, compte(state, band), int(bx), int(by), selected_id, hostile, r._burning, go)
        if loin[1] < 255:
            u.neige = neige_a(r, state, *points.to_colrow(*points.point_of(state.world, band)))
        if u.cap is not None and loin[1] < 255:
            u.phase = _pas(r, state, band, case, kp if vu else ks, t)
        if u.mien or u.choisi:
            pad = radius + 8
            r.keep_rects.append((u.x - pad, u.y - pad - 8, 2 * pad + 28, 2 * pad + 8))
        if go is not None:
            marching[band_id] = go[:2]
        box = figures.emprise(u, dist, radius)
        pawns.append((band_id, box))
        gens.append((u, band_id, radius, go, box, hunger.get(band_id, "")))
    # Les villages d'abord : une troupe qui assiege, une bande a la porte se
    # voient toujours.
    for u, _bid, radius, _go, _box, _faim in sorted(gens, key=lambda g: (g[0].genre != "village", g[0].y, g[1])):
        figures.dessiner(r.screen, u, dist, radius, t)
        if u.choisi and figures.niveaux(dist, u.genre == "village")[2][1] > 128:
            balise(r.screen, u.x, u.y, radius)
    return gens


# Une plaque ne change de cote que si elle est couverte de plus que GENE (ou
# si la bande marche vers elle), et pas deux fois en REPOS secondes ; elle y
# va en GLISSE secondes.
GENE = 0.22
REPOS = 1.2
GLISSE = 0.16


def _ouverture(r, genre: str, dist: float, now: float) -> float:
    """La part montree des noms de ce genre (0 a 1) : ils se plient et se
    deplient en une fraction de seconde (figures.noms_a dit quand)."""
    livre = r.__dict__.setdefault("_noms_ouverts", {})
    vieux = livre.get(genre)
    veut = figures.noms_a(genre, dist, bool(vieux and vieux[0]))
    if vieux is None:
        livre[genre] = (veut, now - 9.0)
    elif vieux[0] != veut:
        livre[genre] = (veut, now)
    veut, quand = livre[genre]
    u = min(1.0, (now - quand) / 0.18)
    return u if veut else 1.0 - u


def _couverte(r, x, y, w, h, box) -> float:
    """La part de la plaque (x, y, w, h) deja prise : une autre plaque compte
    quatre fois (deux nombres l'un sur l'autre ne se lisent plus ; le coin
    d'une figure est souvent vide)."""
    corps = list((getattr(r, "pawn_boxes", None) or {}).values())
    pris = 0.0
    for q in r.label_board:
        if q != box:
            pris += theme.overlap((int(x), int(y), int(w), int(h)), q) * (1.0 if q in corps else 4.0)
    return pris / max(1.0, w * h)


def _places(u, go, box, w, h, de_loin) -> tuple:
    """({cote: son coin haut gauche}, les cotes du meilleur au moins bon, le
    cote ou la bande va)."""
    x, y, bw, bh = box
    ou = {"bas": (u.x - w / 2, y + bh + 2), "droite": (x + bw + 1, u.y - h / 2), "gauche": (x - w - 1, u.y - h / 2), "dessus": (u.x - w / 2, y - h - 2)}
    devant = ""
    if go is not None:
        devant = ("droite" if go[0] > 0 else "gauche") if abs(go[0]) > abs(go[1]) else ("bas" if go[1] > 0 else "dessus")
    if de_loin:
        ordre = ["droite", "gauche", "bas", "dessus"] if go is None or go[0] <= 0 else ["gauche", "droite", "bas", "dessus"]
    elif go is not None and go[1] > abs(go[0]) * 0.8:
        ordre = ["dessus", "droite", "gauche", "bas"]
    elif go is not None and go[0] > 0:
        ordre = ["bas", "gauche", "dessus", "droite"]
    else:
        ordre = ["bas", "droite", "gauche", "dessus"]
    return ou, ordre, devant


def nombres(r, gens, dist) -> list:
    """Les plaques : la bande choisie et les votres d'abord ; dessous, sinon a
    droite, a gauche, dessus (une bande qui descend : dessus d'abord). Le nom
    s'ecrit de pres (titre), s'il a la place ; le nombre, toujours. UNE
    PLAQUE GARDE SON COTE (GENE, REPOS) : pendant un zoom, elle ne saute pas
    d'un cote a l'autre."""
    if dist > LABEL_DIST:
        return []
    now = pygame.time.get_ticks() / 1000.0
    de_loin = figures.niveaux(dist)[2][1] > 128
    ouverts = {g: _ouverture(r, g, dist, now) for g in ("bande", "village")}
    livre = r.__dict__.setdefault("_cotes_nombres", {})
    if len(livre) > 2000:
        livre.clear()
    out = []
    for u, bid, _radius, go, box, faim in sorted(gens, key=lambda g: (not g[0].choisi, not g[0].mien, g[0].genre != "village", g[1])):
        # Les signes graves (la faim, le feu) tiennent a la plaque : sa place
        # les compte.
        signes = [s for s in (faim, "feu" if u.feu else "") if s]
        cote, quand, depart, nomme = livre.get(bid, ("", -9.0, (0.0, 0.0), True))
        ouvert = ouverts["village" if u.genre == "village" else "bande"] if u.titre else 0.0

        def plaque(titre):
            img = figures.etiquette(str(u.gens), u.couleur, u.mien, u.chef, titre, u.choisi, u.hostile, ouvert)
            w0, h = figures.taille_etiquette(img)
            w = w0 + 21 * len(signes)
            return (img, w0, w, h, *_places(u, go, box, w, h, de_loin))

        def meilleur(p, plus):
            """Le cote (celui d'avant s'il va encore), et la gene qui reste."""
            _img, _w0, w, h, ou, ordre, devant = p
            gene = {c: _couverte(r, *ou[c], w, h, box) for c in ordre}
            if cote and (cote != devant or go is None) and (gene[cote] <= GENE or (now - quand < REPOS and gene[cote] < 1.2)):
                return cote, gene[cote]
            c = next((c for c in ordre if gene[c] <= plus), None) or min(ordre, key=lambda c: gene[c])
            return c, gene[c]

        p = plaque(u.titre if ouvert else "")
        ici, gene = meilleur(p, 0.0)
        if u.titre and ouvert and gene > (0.30 if nomme else 0.02):
            # Pas la place d'ecrire le nom : le nombre seul.
            p, nomme = plaque(""), False
            ici, gene = meilleur(p, 0.0)
        elif ouvert:
            nomme = True
        img, w0, w, h, ou, _ordre, _devant = p
        x, y = ou[ici]
        if ici != cote:
            avant = ou[cote] if cote else (x, y)
            livre[bid] = (ici, now if cote else -9.0, (avant[0] - x, avant[1] - y), nomme)
        elif livre.get(bid, (0, 0, 0, None))[3] is not nomme:
            livre[bid] = (cote, quand, depart, nomme)
        _c, quand, depart, _n = livre[bid]
        reste = 1.0 - min(1.0, (now - quand) / GLISSE)
        rect = r.label_spot([(x, y)], w, h, skip=box, what=str(u.gens))
        r.tag_rects[bid] = tuple(rect)
        rect = (int(rect[0] + depart[0] * reste * reste), int(rect[1] + depart[1] * reste * reste), w, h)
        # A droite des gens, les signes sont au bout de la plaque ; ailleurs, devant.
        apres = rect[0] >= u.x
        px = rect[0] if apres else rect[0] + w - w0
        bords = [(px + w0 + 11 + 21 * i if apres else px - 11 - 21 * i, rect[1] + h // 2, s) for i, s in enumerate(signes)]
        out.append((img, (px, rect[1]), bords))
    return out


def place_dans_le_pays(r, tid, cx: float, haut: float, w: int, h: int, box, others, dist: float):
    """Ou ecrire le nom d'un pays dont on sait l'etendue a l'ecran (box : x, y,
    largeur, hauteur) : DANS LUI, au plus pres du dessus de son village ; trop
    petit ou trop plein, juste au-dessus ou juste dessous, jamais sur le pays
    d'un autre (others) ; sinon None (2026-12-25, le troisieme joueur neuf :
    « RAIL » s'ecrivait sur son pays a lui, et son nom dans la mer). A la meme
    distance (dist), la place d'avant d'abord : le nom ne saute pas."""
    livre = r.__dict__.setdefault("_places_dedans", {})
    bx, by, bw, bh = box
    room = bh - h - 4
    free = lambda x, y, marge: not any(theme.overlap((int(x) - marge, int(y) - 1, w + 2 * marge, h + 2), q) for q in r.label_board)
    if room >= 0:
        rows = sorted((by + 2 + room * k / 12.0 for k in range(13)), key=lambda y: abs(y - haut))
        spots = [(cx - w / 2 + a * w, y, 6) for a in (0.0, 0.35, -0.35) for y in rows]
        was = livre.get(tid)
        if was is not None and abs(was[2] - dist) < 0.01:
            spots.insert(0, (cx - w / 2 + was[0] * w, by + 2 + room * was[1], 2))
        for x, y, marge in spots:
            if bx - 0.25 * w <= x and x + w <= bx + bw + 0.25 * w and free(x, y, marge):
                livre[tid] = (x + w / 2 - cx) / w, (y - by - 2) / max(1.0, room), dist
                return x, y
    mid, side = bx + bw / 2 - w / 2, by + bh / 2 - h / 2
    for x, y in ((mid, by - h - 2), (mid, by + bh + 2), (mid, by - 2 * h - 4), (mid, by + bh + h + 4), (bx - w - 8, side), (bx + bw + 8, side)):
        if free(x, y, 6) and not any(theme.overlap((int(x), int(y), w, h), q) for q in others):
            return x, y
    return None


def place_du_pays(r, tid, cx: float, haut: float, w: int, h: int):
    """Ou ecrire le nom d'un pays (Renderer.draw_polity_labels), ou None : une
    place vraiment libre, au-dessus de ses villages, sinon a cote ou dessous ;
    jamais sur des gens ni sur une plaque, ni colle a eux. La place d'avant
    d'abord, et pour elle la marge est petite : le nom ne saute pas."""
    livre = r.__dict__.setdefault("_places_pays", {})
    pas = h + 3
    essais = [(0, i) for i in (0, -1, -2, -3, -4, -5)]
    essais += [(c * q, i) for i in (-1, 0, -2, 1, -3, 2, 3) for q in (0.6, 1.1) for c in (1, -1)]
    essais += [(0, i) for i in (4, 5, 6, 7, 8)]
    essais = [(a, i, 14) for a, i in essais]
    if tid in livre:
        essais.insert(0, (*livre[tid], 3))
    for a, i, marge in essais:
        x, y = cx - w / 2 + a * w, haut + i * pas
        if not any(theme.overlap((int(x) - marge, int(y) - 1, w + 2 * marge, h + 2), q) for q in r.label_board):
            livre[tid] = (a, i)
            return x, y
    return None


def finir(r, gens, plaques, dist) -> None:
    """Par-dessus les chemins : la marche, les nombres, la faim, le feu."""
    for u, _bid, radius, go, _box, _faim in gens:
        plein, simple, loin = figures.niveaux(dist, u.genre == "village")
        k = plein[0] if plein[1] >= 128 else simple[0]
        de_loin = loin[1] > 128
        if go is not None:
            rx = radius if de_loin else figures.rayon(u.nom(plein[1] < 128), k)
            figures.chevrons(r.screen, u.x, u.y if de_loin else u.pied(k), rx, go[0], go[1], go[2], 0.75 if de_loin else 1.0)
    for img, at, signes in plaques:
        figures.poser_etiquette(r.screen, img, *at)
        for x, y, genre in signes:
            figures.signe(r.screen, x, y, genre)
    if not plaques:
        # De tout loin, sans nombres : les signes au pied des points.
        for u, _bid, radius, _go, _box, faim in gens:
            for i, genre in enumerate(s for s in (faim, "feu" if u.feu else "") if s):
                figures.signe(r.screen, u.x + (-1, 1)[i] * (radius + 8), u.y + radius + 6, genre)


def _souvenir(genre, x, y, couleur, mur, voile, sid) -> figures.Unite:
    return figures.Unite(x, y, couleur, genre, gens=80, mur=int(mur or 0), mien=False, voile=voile, plan=figures.plan_de(sid))


def lieu(surf, genre: str, x: int, y: int, couleur, dist: float, mur: int = 0, voile: float = 0.0, sid: int = 0) -> tuple:
    """Un campement, une cache, ou un village dont on se souvient (voile ;
    `sid` : lequel, il garde son plan). Rend la place qu'il prend."""
    u = _souvenir(genre, x, y, couleur, mur, voile, sid)
    u.neige = figures.neige
    figures.dessiner(surf, u, dist, 6)
    return figures.emprise(u, dist, 6)
