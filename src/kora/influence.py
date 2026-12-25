"""L'INFLUENCE QUI COULE : la ou chaque peuple vit, marche et se fait connaitre.

Ce n'est pas un territoire : aucun lieu n'appartient a personne et rien ne
bloque le passage. Depuis le 2026-12-22 (sa demande : « une influence qui
progresse pas par pseudocase mais qui coule et évolue plus fluidement ») :

  1. LES GENS L'APPORTENT la ou ils vivent (_sources) : un village, un clan,
     un campement ; ses champs, ses paturages, ses metiers la tirent vers eux.
  2. ELLE COULE de proche en proche, chaque mois (_couler) : vite en vallee et
     le long d'un sentier, mal a travers un fleuve, une foret, une montagne ;
     aussi loin dans tous les sens SUR LA PLANETE (_rond, _pres : une colonne
     se resserre vers les poles).
  3. CHAQUE TERRE TENUE COUTE un peu chaque mois : le pays grandit tant que
     les gens apportent plus que ce cout, et recule par le bord sinon.
  4. LES SENTIERS (_sentiers) : ou vos gens passent (une marche, un clan et
     son village, un village frere, une route de commerce) ; ils portent
     l'influence, et s'effacent quand on n'y passe plus.
  5. DEUX PEUPLES au meme endroit se partagent les gens d'ici ; y tenir coute
     plus a tous les deux, surtout en guerre (POUSSE).
  6. LA FAIM (_nourri) : on se detourne de qui ne nourrit plus, sans jamais
     descendre sous PLANCHER de ce que les memes gens, nourris, tiendraient.

CE QUI EST GARDE (la partie, sauvee) : state.poids, {peuple: {lieu: poids}}
(lieu : rangee x largeur + colonne) ; state.sentiers, la meme forme (0 a 1) ;
state.voies, les chemins deja cherches ; state.presence, ou chaque bande a
passe ses semaines (ou en est le pays de chacun, et pourquoi : terres).
CE QUE LE JEU LIT : world._influence, {(colonne, rangee): {peuple: part}}, la
part des gens d'ici, sur un, qui se tournent vers ce peuple : poids /
(PERSONNE + tous les poids). Jamais plus de 1 en tout ; le reste ne suit
personne. AU POINT EXACT : part_au_point, dominant_au_point, chez_soi ; le
dessin fait le meme calcul. On est dans la zone d'un peuple au-dela de
ZONE_MIN, au coeur de ses terres au-dela de CORE_MIN.

LE MOIS EST ETALE : chaque semaine, un peuple sur quatre fait son mois
(week_steps) ; la carte se refait une fois par mois, d'un coup (_publier).
Python pur, sans hasard : la meme partie sur chaque machine.
"""

from __future__ import annotations

import math
from functools import lru_cache

from src.kora import chiefdom, diplo, francais, goods, guerre, places, points, sites, systems, tech, terres, villages
from src.kora import path as paths
from src.kora.gamestate import humans, note
from src.kora.log import LogKind
from src.kora.points import FINE
from src.kora.resources import PRESENT
from src.kora.types import Terrain as T
from src.kora.world import NEIGHBOR_DELTAS, axial_to_offset, cost_pct, offset_to_axial

ZONE_MIN = 0.12
CORE_MIN = 0.40

# --- LE SOL : comme l'influence y passe (la plaine : 1), et ce que coute par
# mois une terre tenue (la plaine : 1). Une montagne la tient : elle y passe a
# peine, et y tenir coute cher.
AISE = {
    T.VALLEE: 1.8, T.PLAINE: 1.0, T.COTE: 1.0, T.SAVANE: 0.9, T.STEPPE: 0.8, T.TOUNDRA: 0.5, T.FORET: 0.35, T.COLLINE: 0.2,
    T.MARAIS: 0.25, T.JUNGLE: 0.22, T.DESERT: 0.25, T.MONTAGNE: 0.02, T.SOMMET: 0.01, T.GLACE: 0.02, T.EAU: 0.04,
}
TENIR = {
    T.VALLEE: 0.9, T.PLAINE: 1.0, T.COTE: 1.0, T.SAVANE: 1.0, T.STEPPE: 1.0, T.TOUNDRA: 1.0, T.FORET: 1.1, T.COLLINE: 1.6,
    T.MARAIS: 1.3, T.JUNGLE: 1.3, T.DESERT: 1.4, T.MONTAGNE: 4.0, T.SOMMET: 6.0, T.GLACE: 4.0, T.EAU: 4.0,
}
# Un meme sol n'est pas egal partout : sa variation (world.cost_pct, la meme
# que la marche), appuyee.
GRAIN = 3.5
RUDE = 2.0
# Une terre riche (gibier, plantes, poisson : world._rich) se tient mieux : les
# gens y vont. Le lieu ordinaire vaut RICHE_MOYEN.
RICHE = 0.8
RICHE_MOYEN = 0.3
# L'EAU RASSEMBLE : on vit, on boit, on peche et on marche le long d'un cours.
# Ce qu'une terre coute selon la distance de l'eau (sur elle, 1 lieue, 2...),
# et ce qui passe en plus dans le sens d'une riviere, sur l'eau et ses rives.
PRES_DE_L_EAU = (0.55, 0.7, 0.95, 1.15, 1.3, 1.4)
LE_LONG = 2.5
# L'EAU SEPARE : entrer dans un ruisseau, une riviere, un fleuve, ou en sortir ;
# et ce que coute une riviere ou un fleuve (on vit sur ses rives, pas dessus).
GUE = (1.0, 0.5, 0.1, 0.02)
LARGE_EAU = 2.0
# Un releve vaut tant de lieues carrees (racine de 3 sur 2).
LIEUE2 = math.sqrt(3.0) / 2.0
# LA VALEUR EN UN POINT lit les releves a moins de PORTEE rangees ; ce qu'on
# pose en un point se partage a moins de POSE.
PORTEE = 2.2
POSE = 1.155
# LA PLANETE (points.largeur) : plus pres des poles que la ou une colonne fait
# SERRE rangee (65 degres), tout se compte comme la.
SERRE = 0.42
# Ce qui passe en un mois d'un lieu de plaine a chacun de ses six voisins, et
# le plus qui puisse passer (six fois moins de 1 : le calcul reste stable).
COULE = 0.080
COULE_MAX = 0.160
# Ce qui s'oublie chaque mois, partout : un clan parti, son pays s'efface en deux
# ans, par le bord d'abord.
FANE = 0.02
# Le poids de ceux qui ne suivent personne.
PERSONNE = 17.0
# Une part plus petite s'oublie (la carte reste petite).
OUBLI = 0.01

# --- LES GENS (en terres tenues, a la longue).
# Un village : VILLAGE x (gens + LIEU) ^ ELAN (un hameau a deja son pays ;
# 400 personnes en tiennent les deux tiers de plus que 30 (2026-12-25 : a ELAN 0,17,
# un quart de plus seulement : grandir ne servait presque a rien ; mesure sur
# quatre mondes et 20 ans, guerres et faim n'ont pas bouge) ; un clan qui marche moins (il
# laisse de lui partout ou il passe) ; un campement en plus.
VILLAGE = 18.7
CLAN = 12.05
LIEU = 40
ELAN = 0.40
CAMP = 5.0
# Des clans cote a cote battent les memes terres : six font comme trois.
SERRES = 0.35
# La Pierre dressee : tant de terres en plus (les savoirs : tech.INFLUENCE_STEP).
PIERRE = 1.10
# Les gens aux champs, et ce que coute en moins une terre travaillee.
AUX_CHAMPS = 0.35
TRAVAILLEE = 0.35
# --- LA FAIM : des affames n'apportent plus que PLANCHER, et leurs terres
# coutent jusqu'a 1 + FUITE fois plus tant que le pays est trop grand pour eux.
PLANCHER = 0.5
FUITE = 1.0
FAIM_SEMAINES = 8
VIVRES_SEMAINES = 6
PEU_DE_VIVRES = 0.65
# --- LES SENTIERS : ce qu'un sentier bien marque fait passer en plus, ce que
# ceux qui y passent apportent, ce que ses terres coutent en moins ; il
# s'efface de moitie en deux ans. Le chemin d'un clan et de son village, foule
# chaque semaine, se marque a fond ; celui des marchands, a moitie.
SENTIER = 0.090
PASSANTS = 5.0
PASSENT = 0.35
FOULEE = 0.3
EFFACE = 0.970
PAS_MARCHE = 0.22
PAS_CLAN = 0.05
PAS_PAYS = 0.012
PAS_COMMERCE = 0.012
# Jusqu'ou l'on va voir un clan, un village du meme pays, un partenaire ; et
# jusqu'ou, sur la route des autres, on parle encore de soi.
LOIN_CLAN = 24
LOIN_PAYS = 26
LOIN_COMMERCE = 30
PORTEURS = 12
# --- LA RENCONTRE : ce que tenir coute en plus, selon la part de l'autre.
POUSSE = {"guerre": 12.0, "etranger": 7.0, "allie": 4.0, "pays": 2.5}
# Deux pays se touchent a partir de tant de terres partagees (state.overlap ;
# un seul lieu ou l'un et l'autre sont juste au bord : un quart).
TOUCHER = 0.25
# Un peuple disparu : ses traces s'effacent tant de fois plus vite.
DISPARU = 5.0


# --- le sol, lu une fois ------------------------------------------------------


class _Sol:
    """Ce que le sol fait a l'influence, garde sur le monde (la carte ne
    change pas)."""

    def __init__(self, lieux: int) -> None:
        # lieu -> (voisin, ce qui y passe) x 6, puis ce qui reste sur place.
        self.liens: dict[int, tuple] = {}
        self.autour: dict[int, tuple] = {}
        self.cout: dict[int, float] = {}
        self.cles: dict[int, tuple] = {}
        # Le mois d'un peuple se calcule la, puis tout revient a zero.
        self.brouillon = [0.0] * lieux
        # (lieu, lieu) -> combien de lieues.
        self.entre: dict[tuple, int] = {}
        # (lieu du village, ressource) -> le lieu ou on va la chercher.
        self.places: dict[tuple, int] = {}


def _sol(world) -> _Sol:
    sol = world.__dict__.get("_sol_influence")
    if sol is None:
        sol = world.__dict__["_sol_influence"] = _Sol(world.width * world.height)
    return sol


def _voisins(world, i: int) -> list:
    """[(direction, lieu voisin)]."""
    width, height = world.width, world.height
    row, col = divmod(i, width)
    q = col - (row - (row & 1)) // 2
    out = []
    for k, (dq, dr) in enumerate(NEIGHBOR_DELTAS):
        nr = row + dr
        if nr < 0 or nr >= height:
            continue
        nc = q + dq + (nr - (nr & 1)) // 2
        if world.wrap_x:
            nc %= width
        elif nc < 0 or nc >= width:
            continue
        out.append((k, nr * width + nc))
    return out


@lru_cache(maxsize=64)
def _anneaux(width: int, odd: int) -> tuple:
    """Les lieux a 1, 2, 3... lieues d'un lieu, en pas de colonne et de
    rangee (odd : la rangee du milieu est impaire)."""
    out = []
    for d in range(1, len(PRES_DE_L_EAU) - 1):
        ring = []
        for dr in range(-d, d + 1):
            shift = (dr - ((odd + dr) & 1) + odd) // 2
            for dq in range(-d, d + 1):
                if max(abs(dq), abs(dr), abs(dq + dr)) == d:
                    ring.append((dq + shift, dr))
        out.append(tuple(ring))
    return tuple(out)


def _loin_de_l_eau(world, i: int) -> int:
    """A combien de lieues est l'eau (une riviere, un lac, la mer), jusqu'a
    len(PRES_DE_L_EAU) - 1."""
    rivers, terrains, width, height = world.rivers, world._terrains, world.width, world.height
    row, col = divmod(i, width)
    if (rivers and rivers[i]) or terrains[row][col] is T.EAU:
        return 0
    for d, ring in enumerate(_anneaux(width, row & 1), start=1):
        for dc, dr in ring:
            r, c = row + dr, col + dc
            if 0 <= r < height:
                if world.wrap_x:
                    c %= width
                elif not 0 <= c < width:
                    continue
                if (rivers and rivers[r * width + c]) or terrains[r][c] is T.EAU:
                    return d
    return len(PRES_DE_L_EAU) - 1


def _aise(world, i: int) -> float:
    row, col = divmod(i, world.width)
    return AISE.get(world._terrains[row][col], 0.3) * (100.0 / cost_pct(world)[row][col]) ** GRAIN


@lru_cache(maxsize=4096)
def _rond(width: int, height: int, row: int) -> tuple[float, float, float]:
    """UN FLUX ROND SUR LA PLANETE : ce qui passe a l'est et a l'ouest, ce qui
    passe aux quatre voisins du nord et du sud, en parts de COULE, et le plus
    qui puisse passer (en parts de COULE_MAX) ; memes terres tenues partout."""
    k = max(SERRE, points.largeur(width, height, row))
    slant = LIEUE2 * k
    flat = slant * (2.0 / (k * k) - 0.5)
    return round(flat, 4), round(slant, 4), round(min(1.0, 6.0 / (2.0 * flat + 4.0 * slant)), 4)


def _connaitre(world, sol: _Sol, i: int) -> None:
    """Lire un lieu sur la carte : ce qui passe a chacun de ses voisins."""
    rivers, flow = world.rivers, world._flow
    here = _aise(world, i)
    ra = rivers[i] >> 3 if rivers else 0
    fa = flow[i] if flow else 0
    # Le bord du monde : rien n'y passe.
    out: list = [i, 0.0] * 6
    reste = 1.0
    flat, slant, most = _rond(world.width, world.height, i // world.width)
    for k, j in _voisins(world, i):
        there = _aise(world, j)
        # Le plus dur des deux commande : une crete arrete une vallee.
        v = COULE * 2.0 * here * there / (here + there)
        rb = rivers[j] >> 3 if rivers else 0
        if (ra == 0) != (rb == 0):
            v *= GUE[max(ra, rb)]
        elif flow and (fa == k + 1 or flow[j] == (k + 3) % 6 + 1):
            # L'un est en aval de l'autre (une rive suit son cours).
            v *= LE_LONG
        v = min(COULE_MAX * most, v) * (flat if k % 3 == 0 else slant)
        out[2 * k], out[2 * k + 1] = j, v
        reste -= v
    out.append(reste)
    sol.liens[i] = tuple(out)
    sol.autour[i] = tuple(j for _k, j in _voisins(world, i))


def _cout(world, sol: _Sol, i: int) -> float:
    got = sol.cout.get(i)
    if got is None:
        row, col = divmod(i, world.width)
        rich = world._rich[i] / 255.0 if world._rich else RICHE_MOYEN
        got = TENIR.get(world._terrains[row][col], 1.0) * (cost_pct(world)[row][col] / 100.0) ** RUDE
        size = world.rivers[i] >> 3 if world.rivers else 0
        got *= LARGE_EAU if size >= 2 else PRES_DE_L_EAU[_loin_de_l_eau(world, i)]
        got *= 1.0 + RICHE * (RICHE_MOYEN - rich)
        sol.cout[i] = got = round(got, 4)
    return got


def _lieu(world, point: tuple[int, int]) -> int:
    col, row = axial_to_offset(points.cell_of(world, *point))
    return row * world.width + col


@lru_cache(maxsize=8192)
def _pres(fu: int, fv: int, odd: int, k: float, reach: float) -> tuple:
    """Les releves a moins de `reach` rangees d'un point, sur la planete :
    (colonnes, rangees de plus, poids), chacun compte (1 - (d / reach)^2)^3 ;
    la somme des poids vaut 1. fu, fv : le point dans son pave (en FINE) ;
    odd : la rangee de depart est impaire ; k : la largeur d'une colonne."""
    found, total = [], 0.0
    y, x = fv / FINE, fu / (2.0 * FINE)
    rows, cols = int(reach) + 1, int(reach / k) + 2
    for dr in range(-rows, rows + 2):
        dy = y - dr
        shift = 0.5 * ((odd + dr) & 1)
        for dc in range(-cols, cols + 2):
            dx = (x - dc - shift) * k
            q = 1.0 - (dx * dx + dy * dy) / (reach * reach)
            if q > 0.0:
                found.append((dc, dr, q * q * q))
                total += q * q * q
    return tuple((dc, dr, w / total) for dc, dr, w in found)


def _serree(world, row: float) -> float:
    """La largeur d'une colonne ici (points.largeur, jamais moins de SERRE)."""
    return max(SERRE, round(points.largeur(world.width, world.height, row), 3))


def _poser(world, src: dict, point: tuple[int, int], amount: float) -> None:
    """Ce qu'on pose en un point se partage entre les releves a moins de POSE
    rangees. Un clan qui fait dix pas deplace un peu de son influence, jamais
    tout d'un coup."""
    u, v = point
    row0, fv = divmod(v, FINE)
    col0, fu = divmod(u, 2 * FINE)
    width, height = world.width, world.height
    for dc, dr, w in _pres(fu, fv, row0 & 1, _serree(world, v / FINE), POSE):
        row, col = row0 + dr, col0 + dc
        if row < 0 or row >= height:
            continue
        if world.wrap_x:
            col %= width
        elif col < 0 or col >= width:
            continue
        i = row * width + col
        src[i] = src.get(i, 0.0) + amount * w


# --- ou sont les gens ---------------------------------------------------------


def note_presence(state) -> None:
    """Chaque semaine : le point de chaque bande. Le premier point du mois est
    le dernier du mois d'avant (on suit sa marche)."""
    pres, world = state.presence, state.world
    for band in state.bands.values():
        if band.population > 0:
            pres[band.id] = pres.get(band.id, ()) + (points.point_of(world, band),)


def _nourri(state, band) -> float:
    """1 : nourris ; PLANCHER : la faim est la, on se detourne d'eux."""
    if band.famine_in_period or state.tick_count - band.famine_tick < FAIM_SEMAINES:
        return PLANCHER
    site = places.site_of(state, band)
    store = band.stock if site is None else band.stock + site.store
    weeks = store / max(1, band.population)
    return PEU_DE_VIVRES + (1.0 - PEU_DE_VIVRES) * min(1.0, weeks / VIVRES_SEMAINES)


def _gisement(world, sol: _Sol, site, res: str) -> int:
    """Le lieu ou les gens d'un village vont chercher une ressource : le plus
    riche a portee, le plus proche a richesse egale (-1 : aucun) ; garde."""
    best = None
    reach = goods.FAR_RES.get(res, villages.FIELD_RADIUS)
    for h, d in zip(*world.hexes_and_distances(site.hex, reach)):
        v = world.resource(h, res)
        if v >= PRESENT:
            col, row = world._index(h)
            rank = (round(v, 1), -d, -(row * world.width + col))
            if best is None or rank > best:
                best = rank
    got = sol.places[world._index(site.hex), res] = -best[2] if best is not None else -1
    return got


def _au_travail_steps(state, site, band):
    """OU TRAVAILLENT LES GENS D'UN VILLAGE : [(lieu, leur part)] : ses champs,
    ses betes au paturage, ses equipes de metier la ou est leur matiere. Ils y
    vont chaque jour : le pays du village s'y etire. Un morceau par gisement
    cherche pour la premiere fois."""
    world = state.world
    if not world.resources and not site.data.fields:
        return []
    sol, width = _sol(world), world.width
    start = world._index(site.hex)
    knows = state.tribes[site.tribe_id].knowledge
    # (les matieres possibles, la part des gens) : les betes, puis les metiers.
    wants = [((res,), AUX_CHAMPS / 4.0) for beast, res, _mult in villages.WILD_HERD if beast in knows]
    for cid, n in sorted(goods.teams(site).items()):
        if n and cid in goods.CRAFTS:
            wants.append((goods.CRAFTS[cid].res, n * goods.TEAM_ADULTS / max(1.0, float(band.population))))
    out: dict[int, float] = {}
    fields = site.data.fields
    for col, row in fields:
        i = int(row) * width + int(col)
        out[i] = out.get(i, 0.0) + AUX_CHAMPS / len(fields)
    for kinds, share in wants:
        for res in kinds:
            i = sol.places.get((start, res))
            if i is None:
                i = _gisement(world, sol, site, res)
                yield
            if i >= 0:
                out[i] = out.get(i, 0.0) + share
                break
    total = sum(out.values())
    # Les trois quarts des gens au plus sont dehors.
    k = min(1.0, 0.75 / total) if total > 0 else 0.0
    return [(i, v * k) for i, v in sorted(out.items())]


class _Compte:
    """Le mois d'un peuple : ce qu'apportent ses villages et ses clans, ses
    gens, ceux qui ont faim. (Ce que l'ecran dit : terres.)"""

    def __init__(self) -> None:
        self.village = self.clans = 0.0
        self.affames = self.gens = 0


def _sources(state, tid: int, bands: list, travail: dict, compte: _Compte) -> tuple[dict, dict]:
    """Ce que les gens d'un peuple apportent ce mois-ci, lieu par lieu, et les
    terres travaillees (elles coutent moins). travail : {bande: ou travaillent
    les gens de son village} (_au_travail_steps)."""
    world, width = state.world, state.world.width
    src: dict[int, float] = {}
    worked: dict[int, float] = {}
    bonus = tech.bonuses(state.tribes[tid])
    more = 1.0 + tech.INFLUENCE_STEP * (bonus.influence_radius - tech.BASE_INFLUENCE_RADIUS)
    # Ce que chaque bande apporterait, nourrie.
    folk = []
    for band in bands:
        if band.kind == "armee":
            continue
        site = places.site_of(state, band)
        full = (CLAN if site is None else VILLAGE) * (band.population + LIEU) ** ELAN
        if site is None and sites.camp_at(state, band) is not None:
            full += CAMP
        elif site is not None and places.has(site, "pierre"):
            full *= PIERRE
        folk.append((band, site, full))
    if folk:
        more *= (max(f for _b, _s, f in folk) / sum(f for _b, _s, f in folk)) ** SERRES
    for band, site, full in folk:
        full *= more
        fed = _nourri(state, band)
        s = full * fed
        if site is not None:
            compte.village += s
            home = s
            for i, share in travail.get(band.id, ()):
                src[i] = src.get(i, 0.0) + s * share
                worked[i] = TRAVAILLEE
                home -= s * share
            _poser(world, src, points.site_point(site), home)
        else:
            compte.clans += s
            spots = state.presence.get(band.id, ())[-4:] or (points.point_of(world, band),)
            for point in spots:
                _poser(world, src, point, s / len(spots))
        compte.gens += band.population
        if fed <= PLANCHER:
            compte.affames += band.population
    return {i: v for i, v in src.items() if 0 <= i < width * world.height}, worked


class _Semaine:
    """Ce que les peuples de la semaine ont en commun : les bandes, les
    villages, les partenaires et le pays de chacun, lus une fois."""

    def __init__(self, state) -> None:
        self.bands: dict[int, list] = {}
        for bid in sorted(state.bands):
            band = state.bands[bid]
            if band.population > 0:
                self.bands.setdefault(band.tribe_id, []).append(band)
        self.villages: dict[int, list] = {}
        for sid in sorted(state.sites):
            site = state.sites[sid]
            if site.kind == "village":
                self.villages.setdefault(site.tribe_id, []).append(_lieu(state.world, points.site_point(site)))
        self.partenaires: dict[int, set] = {}
        for r in goods.all_routes(state):
            if r.paid > 0:
                self.partenaires.setdefault(r.exporter, set()).add(r.importer)
                self.partenaires.setdefault(r.importer, set()).add(r.exporter)
        self.pays = chiefdom.countries(state)


# --- les sentiers -------------------------------------------------------------


def _droit(world, a: tuple[int, int], b: tuple[int, int]) -> list:
    """Les lieux sous une marche d'une semaine, tout droit de a a b."""
    du, dv = points.delta(world, a, b)
    n = max(1, points.length(world, a, b) * 2 // FINE)
    out: list[int] = []
    for k in range(n + 1):
        i = _lieu(world, (a[0] + du * k // n, a[1] + dv * k // n))
        if not out or out[-1] != i:
            out.append(i)
    return out


def _installe(world, spots) -> bool:
    """La bande n'a pas bouge du mois (elle vit la)."""
    return len(spots) >= 4 and all(points.length(world, p, spots[-1]) <= FINE for p in spots)


def _entre(world, a: int, b: int) -> int:
    """Combien de lieues entre deux lieux (garde sur le monde)."""
    known = _sol(world).entre
    got = known.get((a, b))
    if got is None:
        width = world.width
        got = known[a, b] = world.distance(offset_to_axial(a % width, a // width), offset_to_axial(b % width, b // width))
    return got


def _visites(state, tid: int, bands: list, travail: dict, semaine: _Semaine) -> list:
    """OU L'ON VA ET VIENT : [(d'ou, vers ou, combien on foule, jusqu'ou)].
    Un clan installe et le village le plus proche des siens ; un village et sa
    mine ; les villages du meme pays ; les partenaires d'une route de commerce
    qui porte."""
    world = state.world
    out = []
    homes = [b for b in bands if b.village]
    for clan in bands:
        if clan.village or clan.kind == "armee" or not homes or not _installe(world, state.presence.get(clan.id, ())):
            continue
        home = min(homes, key=lambda b: (points.apart(world, b, clan), b.id))
        if points.lieux(world, home, clan) <= LOIN_CLAN:
            out.append((_lieu(world, points.point_of(world, home)), _lieu(world, points.point_of(world, clan)), PAS_CLAN, LOIN_CLAN))
    for home in homes:
        here = _lieu(world, points.point_of(world, home))
        # L'equipe d'un metier va loin chercher sa matiere (la mine, le sel).
        for there, _share in travail.get(home.id, ()):
            if _entre(world, here, there) > villages.FIELD_RADIUS:
                out.append((here, there, PAS_CLAN, LOIN_CLAN))
        kin = []
        for other in semaine.pays.get(tid, ()):
            for there in semaine.villages.get(other, ()) if other != tid else ():
                d = _entre(world, here, there)
                if d <= LOIN_PAYS:
                    kin.append((d, there))
        for d, there in sorted(kin)[:3]:
            # Chacun fait sa moitie du chemin.
            out.append((here, there, PAS_PAYS, min(PORTEURS, d // 2 + 1)))
    for other in sorted(semaine.partenaires.get(tid, ())):
        # Leurs deux villages les plus proches (goods.trade_ends).
        ends = [(_entre(world, a, b), a, b) for a in semaine.villages.get(tid, ()) for b in semaine.villages.get(other, ())]
        if ends:
            d, a, b = min(ends)
            if d <= LOIN_COMMERCE:
                out.append((a, b, PAS_COMMERCE, min(PORTEURS, d // 2 + 1)))
    return out


def _chemin_steps(state, tid: int, a: int, b: int):
    """Le chemin de a a b, comme on marche (path.astar, puis redresse :
    points.route), cherche une fois et garde dans la partie (state.voies) ;
    () : pas de chemin. Le chemin de lieu en lieu faisait un coude (tout droit
    en biais, puis tout droit a plat) : le pays s'y etirait en equerre."""
    world, width = state.world, state.world.width
    start, goal = (offset_to_axial(i % width, i // width) for i in (min(a, b), max(a, b)))
    most, nodes = paths.search_limits(world.distance(start, goal))
    boats = bool(state.tribes[tid].cabotage)
    way = yield from paths.astar_steps(world, start, goal, most, nodes, boats)
    if way is None:
        return ()
    cells = [min(a, b)]
    stops = points.straight(world, start, way, boats)
    for p, q in zip(stops, stops[1:]):
        cells += [i for i in _droit(world, p, q) if i != cells[-1]]
    return tuple(cells)


def _sentiers_steps(state, tid: int, bands: list, travail: dict, semaine: _Semaine):
    """Les sentiers d'un peuple apres ce mois : ils s'effacent un peu, puis
    ceux qu'on a foules se marquent. Un chemin neuf a chercher par mois au
    plus (une vieille partie en a cent d'un coup)."""
    world = state.world
    trail = {i: v * EFFACE for i, v in state.sentiers.get(tid, {}).items() if v * EFFACE > 0.03}

    def fouler(cells, amount: float) -> None:
        for i in cells:
            trail[i] = min(1.0, trail.get(i, 0.0) + amount)

    for band in bands:
        if band.kind == "armee":
            continue
        spots = state.presence.get(band.id, ())
        for a, b in zip(spots, spots[1:]):
            if a != b:
                fouler(_droit(world, a, b), PAS_MARCHE * min(1.5, band.population / 40.0))
    fresh = 1
    for a, b, amount, reach in _visites(state, tid, bands, travail, semaine):
        if a == b:
            continue
        key = (min(a, b), max(a, b))
        way = state.voies.get(key)
        if way is None:
            if not fresh:
                continue
            fresh -= 1
            cells = yield from _chemin_steps(state, tid, a, b)
        else:
            cells = way[1]
        state.voies[key] = (state.tick_count, cells)
        fouler((cells if a <= b else cells[::-1])[: reach + 1], amount)
    return {i: round(trail[i], 3) for i in sorted(trail)}


# --- la rencontre -------------------------------------------------------------


def _rapport(state, semaine: _Semaine, a: int, b: int) -> str:
    if b in semaine.pays.get(a, ()):
        return "pays"
    kinds = {p.kind for p in diplo.pacts_between(state, a, b)}
    if guerre.WAR in kinds:
        return "guerre"
    return "allie" if "alliance" in kinds or "commerce" in kinds else "etranger"


def _a_deux(world) -> dict[int, list]:
    """{peuple: [(lieu, les parts d'ici)]} : les lieux que plusieurs peuples
    se partagent, sur la carte du mois (se deduit d'elle)."""
    seen = world.__dict__.get("_a_deux")
    if seen is not None and seen[0] is world._influence:
        return seen[1]
    shared = [(row * world.width + col, cell) for (col, row), cell in world._influence.items() if len(cell) > 1]
    return _ranger_a_deux(world, sorted(shared, key=lambda it: it[0]))


def _ranger_a_deux(world, shared: list) -> dict[int, list]:
    """shared : [(lieu, les parts d'ici)], dans l'ordre des lieux."""
    out: dict[int, list] = {}
    for i, cell in shared:
        for t in cell:
            out.setdefault(t, []).append((i, cell))
    world.__dict__["_a_deux"] = (world._influence, out)
    return out


# --- le mois d'un peuple --------------------------------------------------------

# Les lieux neufs a lire sur la carte par morceau (_connaitre).
LIEUX_PAR_MORCEAU = 80


def _couler(world, sol: _Sol, old: dict, trail: dict) -> None:
    """LE FLUX D'UN MOIS, dans sol.brouillon : ce que chaque lieu garde et
    passe a ses voisins. Rien ne se perd, rien ne se cree."""
    new, liens = sol.brouillon, sol.liens
    for i, v in old.items():
        a, ka, b, kb, c, kc, d, kd, e, ke, f, kf, reste = liens[i]
        new[a] += v * ka
        new[b] += v * kb
        new[c] += v * kc
        new[d] += v * kd
        new[e] += v * ke
        new[f] += v * kf
        new[i] += v * reste
    # Le long des sentiers, il en passe plus.
    width, height = world.width, world.height
    for i, mark in trail.items():
        v = old.get(i)
        if not v:
            continue
        row = liens[i]
        flat, slant, top = _rond(width, height, i // width)
        for n in range(0, 12, 2):
            j = row[n]
            there = trail.get(j)
            if there is not None and j != i:
                wide = flat if n % 6 == 0 else slant
                more = v * min(SENTIER * wide * min(mark, there), COULE_MAX * top * wide - row[n + 1])
                if more > 0.0:
                    new[j] += more
                    new[i] -= more


def _poussees(state, tid: int, semaine: _Semaine, cout: dict) -> list:
    """LA RENCONTRE : [(lieu, ce qu'y tenir coute en plus)], la ou d'autres
    peuples sont aussi, d'apres la carte du mois."""
    out = []
    pousse: dict[int, float] = {}
    for i, cell in _a_deux(state.world).get(tid, ()):
        cost = cout.get(i)
        if cost is None:
            continue
        total = sum(cell.values())
        for u, part in cell.items():
            if u == tid:
                continue
            k = pousse.get(u)
            if k is None:
                k = pousse[u] = POUSSE[_rapport(state, semaine, tid, u)] if u in state.tribes else 0.0
            if k:
                out.append((i, cost * k * part / total))
    return out


def _peuple_steps(state, tid: int, semaine: _Semaine):
    """LE MOIS D'UN PEUPLE : ses sentiers, ce que ses gens apportent, le flux,
    puis le cout de chaque terre. Remplace state.poids[tid] et
    state.sentiers[tid] (jamais modifies sur place : sim.snapshot)."""
    world, sol = state.world, _sol(state.world)
    alive = tid in state.tribes
    bands = semaine.bands.get(tid, []) if alive else []
    compte = _Compte()
    old = state.poids.get(tid, {})
    src: dict[int, float] = {}
    worked: dict[int, float] = {}
    trail: dict[int, float] = {}
    if alive:
        travail = {}
        for band in bands:
            site = places.site_of(state, band)
            if site is not None and band.kind != "armee":
                travail[band.id] = yield from _au_travail_steps(state, site, band)
        trail = yield from _sentiers_steps(state, tid, bands, travail, semaine)
        src, worked = _sources(state, tid, bands, travail, compte)
        # Ceux qui passent parlent d'eux en chemin ; peu de gens sur beaucoup
        # de chemins ne comptent pas double (PASSENT de leur poids au plus).
        said = PASSANTS * sum(m * m for m in trail.values())
        most = PASSENT * (compte.village + compte.clans)
        if said and most:
            k = PASSANTS * most / (most + said)
            for i, mark in trail.items():
                src[i] = src.get(i, 0.0) + k * mark * mark
    if trail:
        state.sentiers[tid] = trail
    else:
        state.sentiers.pop(tid, None)
    if not old and not src:
        state.poids.pop(tid, None)
        return
    n = 0
    for i in old:
        if i not in sol.autour:
            _connaitre(world, sol, i)
            n += 1
            if n % LIEUX_PAR_MORCEAU == 0:
                yield
    # Tous les lieux que ce mois touche.
    here = set(src)
    here.update(old, *map(sol.autour.__getitem__, old))
    for i in here:
        if i not in sol.cout:
            _cout(world, sol, i)
            n += 1
            if n % LIEUX_PAR_MORCEAU == 0:
                yield
    # Ce qu'une terre coute ce mois-ci : plus quand ils ont faim ; sans
    # personne, les traces s'effacent.
    hard = DISPARU
    if alive:
        hard = 1.0
        if compte.affames:
            # Tant que le pays est plus grand que ce que ces affames tiennent.
            asks = sum(map(sol.cout.__getitem__, old)) + FANE * sum(old.values())
            above = (asks / max(1.0, sum(src.values())) - 1.0) / 0.3
            hard += FUITE * compte.affames / compte.gens * max(0.0, min(1.0, above))
    new, cout = sol.brouillon, sol.cout
    garde = 1.0 - FANE
    out: dict[int, float] = {}
    try:
        _couler(world, sol, old, trail)
        for i, v in src.items():
            new[i] += v
        for i, mark in trail.items():
            if i in here:
                new[i] += cout[i] * hard * FOULEE * mark
        for i, less in worked.items():
            if i in here:
                new[i] += cout[i] * hard * less
        for i, more in _poussees(state, tid, semaine, cout) if alive else ():
            # Une petite poussee se paie entiere ; une grande n'emporte jamais
            # tout en un mois (sinon la limite battrait d'un mois a l'autre).
            v = new[i]
            if v > 0.0:
                new[i] = v * v / (v + more * hard)
        # Dans l'ordre des lieux : une partie relue fait les memes additions.
        for i in sorted(here):
            c = cout[i]
            v = new[i] * garde - c * hard
            if v > 0.05:
                out[i] = int(v * 100.0 + 0.5) / 100.0
    finally:
        for i in here:
            new[i] = 0.0
    if out:
        state.poids[tid] = out
    else:
        state.poids.pop(tid, None)
    for band in bands:
        spots = state.presence.get(band.id)
        if spots:
            state.presence[band.id] = spots[-1:]


def week_steps(state):
    """La semaine de l'influence (sim._week_steps) : ou sont les gens, le mois
    d'un peuple sur quatre, et une fois par mois la carte."""
    note_presence(state)
    turn = state.tick_count % 4
    yield from _peuples_steps(state, [t for t in sorted(set(state.tribes) | set(state.poids)) if t % 4 == turn])
    if turn == 0:
        yield from _publier_steps(state)
        yield
        _tournants(state)


def _peuples_steps(state, tids: list):
    semaine = _Semaine(state)
    for tid in tids:
        yield from _peuple_steps(state, tid, semaine)
        yield


def update(state) -> None:
    """Un mois entier, d'une traite, pour tous les peuples, et la carte."""
    systems.drive(_peuples_steps(state, sorted(set(state.tribes) | set(state.poids))))
    systems.drive(_publier_steps(state))


def suivre(state, band, tid: int) -> None:
    """UN CLAN CHANGE DE PEUPLE (a appeler juste avant
    population.change_people) : les gens d'autour de lui le suivent, toutes les
    terres pres de lui, la moitie du quart a mi-chemin des autres. Sans cela,
    le village d'un peuple neuf restait trois mois au milieu de la couleur de
    ceux qu'il avait quittes (2026-12-25)."""
    was, world = band.tribe_id, state.world
    old = state.poids.get(was)
    if not old or tid == was:
        return
    x, y = points.to_colrow(*points.point_of(world, band))
    stay = [points.to_colrow(*points.point_of(world, b)) for b in state.bands.values() if b.tribe_id == was and b is not band and b.kind != "armee"]
    width, height = world.width, world.height

    def gap2(col: int, row: int, u: float, v: float, wide: float) -> float:
        dc = abs(col - 0.25 + 0.5 * (row & 1) - u)   # (points.to_colrow)
        return (min(dc, width - dc) * wide) ** 2 + (row - v) ** 2

    left, taken = {}, dict(state.poids.get(tid, {}))
    for i, w in old.items():
        row, col = divmod(i, width)
        wide = max(SERRE, points.largeur(width, height, row))
        mine = gap2(col, row, x, y, wide)
        others = min((gap2(col, row, u, v, wide) for u, v in stay), default=math.inf)
        share = 1.0 if others == math.inf else others / max(1e-9, others + mine)
        goes = round(w * share * share, 2)
        if goes >= 0.01:
            taken[i] = round(taken.get(i, 0.0) + goes, 2)
        if w - goes >= 0.01:
            left[i] = round(w - goes, 2)
    # (dans l'ordre des lieux, et jamais sur place : _peuple_steps, sim.snapshot)
    for t, table in ((was, left), (tid, taken)):
        if table:
            state.poids[t] = dict(sorted(table.items()))
        else:
            state.poids.pop(t, None)


# --- la carte du mois -------------------------------------------------------------

CELLS_PER_PIECE = 1500
# La part d'un lieu qui compte dans la taille d'un pays et dans une terre
# partagee : 0 a ce qui touche a peine le bord, 1 bien dedans, ZONE_MIN au
# milieu ; elle ne saute pas. (La surface que le joueur lit : terres.)
RAMPE = (ZONE_MIN - 0.06, ZONE_MIN + 0.06)


def _publier_steps(state):
    """LA CARTE DU MOIS (world._influence) : les poids deviennent des parts.
    Elle se construit a cote et remplace l'ancienne d'un coup : l'ecran ne voit
    jamais une carte a moitie faite. Compte aussi les terres que deux peuples
    se partagent (state.overlap), puis ce que chacun tient (terres)."""
    world, sol, width = state.world, _sol(state.world), state.world.width
    keys = sol.cles
    low, span = RAMPE[0], RAMPE[1] - RAMPE[0]
    # Les lieux ou il y a plusieurs peuples (peu) ; les autres vont vite.
    seen: set[int] = set()
    many: set[int] = set()
    for t in sorted(state.poids):
        zone = state.poids[t].keys()
        many.update(seen.intersection(zone))
        seen.update(zone)
    several: dict[int, dict] = {i: {} for i in sorted(many)}
    cells: dict = {}
    held: dict[int, float] = {}
    n = 0
    for t in sorted(state.poids):
        area = 0.0
        for i, v in state.poids[t].items():
            if i in several:
                several[i][t] = v
                continue
            part = int(10000.0 * v / (PERSONNE + v) + 0.5) / 10000.0
            if part < OUBLI:
                continue
            key = keys.get(i)
            if key is None:
                key = keys[i] = (i % width, i // width)
            cells[key] = {t: part}
            if part > low:
                area += 1.0 if part >= low + span else (part - low) / span
        held[t] = area
        n += len(state.poids[t])
        if n >= CELLS_PER_PIECE:
            n = 0
            yield
    yield
    shared: list = []
    both: dict[tuple[int, int], float] = {}
    for i, cell in several.items():
        total = PERSONNE + sum(cell.values())
        parts = {t: v for t, v in ((t, int(10000.0 * w / total + 0.5) / 10000.0) for t, w in cell.items()) if v >= OUBLI}
        if not parts:
            continue
        cells[i % width, i // width] = parts
        if len(parts) > 1:
            shared.append((i, parts))
        inside = [(t, min(1.0, (v - low) / span)) for t, v in parts.items() if v > low]
        for k, (a, x) in enumerate(inside):
            held[a] += x
            for b, y in inside[k + 1:]:
                both[a, b] = both.get((a, b), 0.0) + x * y
    yield
    before = world._influence
    world._influence = cells
    world._influence_gen += 1
    world.__dict__["_influence_hier"] = (cells, before)
    _ranger_a_deux(world, shared)
    state.overlap = {k: round(v, 1) for k, v in sorted(both.items()) if v >= 0.05}
    state.presence = {b: p for b, p in state.presence.items() if b in state.bands}
    if state.voies and state.tick_count % 52 == 0:
        # Un chemin que personne ne prend depuis deux ans s'oublie.
        state.voies = {k: w for k, w in state.voies.items() if state.tick_count - w[0] < 104}
    yield from terres.compter_steps(state, before, held)


def touchent(state, a: int, b: int) -> bool:
    """Leurs terres se touchent-elles, assez pour s'y croiser ?"""
    return state.overlap.get((min(a, b), max(a, b)), 0.0) >= TOUCHER


# --- les vrais tournants, au Journal ------------------------------------------------

# Un clan reste au moins une demi-annee hors du pays avant qu'on dise qu'il y
# revient ; un voisin qui pousse se dit quand il a pris un douzieme des terres
# en un an, et assez pour que cela se voie. Chacun, une fois en cinq ans.
ISOLE_SEMAINES = 26
POUSSE_PART = 0.08
POUSSE_LIEUES = 3.0
REDIT = 260


def _pays_relie(state, tid: int) -> set[int]:
    """Les lieux de la zone d'un peuple qu'on joint depuis un de ses villages
    sans en sortir."""
    world, width = state.world, state.world.width
    todo = [_lieu(world, points.site_point(s)) for s in state.sites.values() if s.kind == "village" and s.tribe_id == tid]
    seen = set(todo)
    while todo:
        for _k, j in _voisins(world, todo.pop()):
            if j not in seen and world._influence.get((j % width, j // width), {}).get(tid, 0.0) >= ZONE_MIN:
                seen.add(j)
                todo.append(j)
    return seen


def _tournants(state) -> None:
    """Pour les joueurs seulement : un clan que ses terres rejoignent enfin,
    un voisin qui prend du terrain."""
    for tid in humans(state):
        tribe = state.tribes.get(tid)
        if tribe is None:
            continue
        clans = [b for b in state.bands.values() if b.tribe_id == tid and not b.village and b.kind != "armee" and b.population > 0]
        home = _pays_relie(state, tid) if clans else set()
        for clan in clans:
            if not home or _lieu(state.world, points.point_of(state.world, clan)) not in home:
                if home and clan.isole < 0:
                    clan.isole = state.tick_count
                continue
            key = f"relie_{clan.id}"
            if clan.isole >= 0 and state.tick_count - clan.isole >= ISOLE_SEMAINES and tribe.flags.get(key, -1) < state.tick_count:
                tribe.flags[key] = state.tick_count + REDIT
                who = f"Le clan de {clan.leader.name}" if clan.leader is not None else "Un clan"
                note(state, LogKind.POLITIQUE, f"{who} n'est plus isolé : vos terres le rejoignent.", where=clan.position, to=tid)
            clan.isole = -1
        # Un voisin qui prend des terres (terres.bilan, sur un an).
        got = terres.bilan(state, tid, terres.AN)
        taken = {}
        for kind, who, v in got["mouvements"]:
            if kind in ("avance", "recule", "front") and who in state.tribes:
                taken[who] = taken.get(who, 0.0) - v
        other = max(taken, key=lambda u: (taken[u], -u), default=0)
        lost = round(taken.get(other, 0.0))
        key = f"pousse_{other}"
        if got["sait"] and lost >= POUSSE_LIEUES and got["avant"] - got["surface"] >= POUSSE_PART * got["avant"] and tribe.flags.get(key, -1) < state.tick_count:
            tribe.flags[key] = state.tick_count + REDIT
            note(state, LogKind.POLITIQUE, f"Les {state.tribes[other].name} gagnent du terrain : {francais.nombre(lost, 'lieue carrée', 'lieues carrées')} de moins pour vous en un an.", to=tid)


# --- la sauvegarde ----------------------------------------------------------------


def _bandes(tables: dict) -> list:
    """{peuple: {lieu: nombre}} en bandes de lieux voisins : [peuple, premier
    lieu, nombre, nombre...] (trois fois plus court)."""
    out: list = []
    for t in sorted(tables):
        last, row = -2, None
        for i in sorted(tables[t]):
            if i != last + 1:
                row = [t, i]
                out.append(row)
            row.append(tables[t][i])
            last = i
    return out


def _tables(rows) -> dict:
    out: dict[int, dict] = {}
    for t, start, *values in rows or ():
        table = out.setdefault(int(t), {})
        for k, v in enumerate(values):
            table[int(start) + k] = float(v)
    return out


def to_json_steps(state):
    """Ce que la partie garde de l'influence, en morceaux ; des listes (la
    sauvegarde les ecrit par tranches : persist._dumps_steps)."""
    width = state.world.width
    parts: dict[int, dict] = {}
    for (col, row), cell in list(state.world._influence.items()):
        for t, v in cell.items():
            parts.setdefault(t, {})[row * width + col] = v
    yield
    out = {"influence": _bandes(parts)}
    yield
    out["poids"] = _bandes(state.poids)
    yield
    out["sentiers"] = _bandes(state.sentiers)
    out["voies"] = [[a, b, w[0], *w[1]] for (a, b), w in sorted(state.voies.items())]
    out["suivi"] = [[t, state.suivi[t]] for t in sorted(state.suivi)]
    out["foyers"] = [[t, state.foyers[t]] for t in sorted(state.foyers)]
    out["presence"] = [[b, *(x for p in state.presence[b] for x in p)] for b in sorted(state.presence)]
    return out


def from_json(state, data: dict) -> bool:
    """Relire l'influence ; une partie d'avant la regle part de sa carte
    (depart) : vrai, alors."""
    world = state.world
    world._influence = cells = {}
    old = "poids" not in data
    if old:
        for col, row, cell in data.get("influence", []):
            cells[int(col), int(row)] = {int(t): float(v) for t, v in cell.items()}
        state.presence, state.sentiers, state.voies, state.suivi, state.foyers = {}, {}, {}, {}, {}
        depart(state)
        return True
    for t, table in sorted(_tables(data["influence"]).items()):
        for i, v in table.items():
            cells.setdefault((i % world.width, i // world.width), {})[t] = v
    state.poids = _tables(data["poids"])
    state.sentiers = _tables(data.get("sentiers"))
    state.voies = {(a, b): (tick, tuple(cells_)) for a, b, tick, *cells_ in data.get("voies", [])}
    # (un compte d'une autre forme, d'une version d'essai : il se refait)
    suivi = {int(t): [r for r in rows if len(r) in (2, 3)] for t, rows in data.get("suivi", [])}
    state.suivi = {t: rows for t, rows in suivi.items() if rows}
    state.foyers = {int(t): rows for t, rows in data.get("foyers", [])}
    state.presence = {b: tuple(zip(flat[::2], flat[1::2])) for b, *flat in data.get("presence", [])}
    return False


# L'ancienne carte etait pleine jusqu'au bord. Au plus, la part de tous les
# peuples dans un lieu du bord, puis ce qu'elle gagne a chaque lieue vers le
# coeur : comme la regle les ferait (sinon le trop-plein coulerait dehors).
DEPART_BORD = 0.52
DEPART_PAS = 0.13
DEPART_COEUR = 0.88
# Puis la regle coule tant de mois, chacun ou il est, avant que la partie
# s'ouvre (2026-12-25) : sans cela, on voyait pendant deux ans l'ancienne carte
# en cases (des hexagones, un bord droit, un rond de terre sans personne), et
# pour toujours chez les voisins vus de memoire (memory.redessiner).
DEPART_MOIS = 24


def depart(state) -> None:
    """UNE PARTIE D'AVANT LA REGLE (pas de poids sauves) part de sa carte :
    les poids qui donnent ces parts-la, puis la regle les fait couler
    (DEPART_MOIS)."""
    world, width = state.world, state.world.width
    here: dict[int, dict] = {}
    for (col, row), cell in world._influence.items():
        kept = {t: v for t, v in cell.items() if t in state.tribes and v >= OUBLI}
        if kept:
            here[row * width + col] = kept
    # A combien de lieues du bord de la zone (tous les peuples ensemble).
    most: dict[int, float] = {}
    inside = {i for i, cell in here.items() if sum(cell.values()) >= ZONE_MIN}
    step = DEPART_BORD
    while inside:
        edge = {i for i in inside if any(j not in inside for _k, j in _voisins(world, i))} or set(inside)
        for i in edge:
            most[i] = step
        inside -= edge
        step = min(DEPART_COEUR, step + DEPART_PAS)
    state.poids = {}
    for i in sorted(here):
        total = sum(here[i].values())
        k = min(1.0, most.get(i, 1.0) / total)
        for t, v in here[i].items():
            state.poids.setdefault(t, {})[i] = round(PERSONNE * v * k / (1.0 - total * k), 2)
    systems.drive(_publier_steps(state))
    for _ in range(DEPART_MOIS):
        update(state)
    # Le compte du joueur commence avec la partie, pas avec ces mois-la.
    state.suivi, state.foyers = {}, {}
    systems.drive(_publier_steps(state))


# --- lecture en un point ----------------------------------------------------
#
# LA VALEUR EN UN POINT (2026-12-22, sa demande : « sans ses semblant de case
# arbitraire ») : la regle et le dessin lisent la meme. La moyenne des parts
# des releves a moins de deux largeurs, chacune comptee (1 - (d/2)^2)^3, d la
# vraie distance en largeurs ; un releve absent (personne, ou hors du monde)
# compte 0. La valeur est lisse : le bord (part = ZONE_MIN) avance d'un cheveu
# quand les parts changent d'un cheveu.


def _autour(world, point):
    """(la case de la carte, son poids) pour chaque releve qui compte ici."""
    u, v = point
    row0, fv = divmod(v, FINE)
    col0, fu = divmod(u, 2 * FINE)
    cells, width, wrap = world._influence, world.width, world.wrap_x
    for dc, dr, w in _pres(fu, fv, row0 & 1, _serree(world, v / FINE), PORTEE):
        col = col0 + dc
        if wrap:
            col %= width
        cell = cells.get((col, row0 + dr))
        if cell:
            yield cell, w


def part_au_point(world, point: tuple[int, int], peuple: int) -> float:
    """Combien des gens d'ici, sur un, se tournent vers ce peuple, au point
    exact (points.point_of, points.where)."""
    total = 0.0
    for cell, w in _autour(world, point):
        v = cell.get(peuple)
        if v:
            total += v * w
    return total


def parts_au_point(world, point: tuple[int, int]) -> dict[int, float]:
    """{peuple: part} au point exact, tous les peuples."""
    out: dict[int, float] = {}
    for cell, w in _autour(world, point):
        for t, v in cell.items():
            out[t] = out.get(t, 0.0) + v * w
    return out


def dominant_au_point(world, point: tuple[int, int]) -> tuple[int, float]:
    """(peuple, part) le plus present au point exact, (0, 0.0) sinon."""
    parts = parts_au_point(world, point)
    if not parts:
        return 0, 0.0
    tid = max(parts, key=lambda t: (parts[t], -t))
    return tid, parts[tid]


def chez_soi(world, point: tuple[int, int], peuple: int) -> bool:
    """Dans sa zone ET le peuple le plus present, au point exact."""
    tid, part = dominant_au_point(world, point)
    return tid == peuple and part >= ZONE_MIN


def chez_un_autre(world, point: tuple[int, int], peuple: int) -> int:
    """Le peuple chez qui l'on est, au point exact, si ce n'est pas le sien
    (0 sinon)."""
    tid, part = dominant_au_point(world, point)
    return tid if tid != peuple and part >= ZONE_MIN else 0


# --- lecture d'un releve (ce qui parcourt des lieux) ------------------------
#
# La recolte lieu par lieu, les peages, la memoire du brouillard, un gisement
# dispute : la part du releve suffit (personne ne voit la difference). Une
# unite, un village, la souris : au point exact, plus haut.


def dominant(world, h) -> tuple[int, float]:
    """(peuple, part) le plus present dans ce lieu, (0, 0.0) sinon."""
    idx = world._index(h)
    cell = world._influence.get(idx) if idx is not None else None
    if not cell:
        return 0, 0.0
    tid = max(cell, key=lambda t: (cell[t], -t))
    return tid, cell[tid]


def is_home(world, h, tribe_id: int) -> bool:
    """Dans sa zone ET le peuple le plus present : "chez soi"."""
    tid, value = dominant(world, h)
    return tid == tribe_id and value >= ZONE_MIN


def forage_mult(state, band, h) -> float:
    """systems.FORAGE_MULT : les pistes et les reperes (home_food) chez soi,
    comme sim.collect_food_steps."""
    tribe = state.tribes.get(band.tribe_id)
    food = tech.bonuses(tribe).home_food if tribe is not None else 1.0
    if food != 1.0 and is_home(state.world, h, band.tribe_id):
        return food
    return 1.0


# --- ce que l'ecran dit --------------------------------------------------------


def zone_lines(state, point: tuple[int, int]) -> list[str]:
    """La fiche d'un point : a qui sont les gens d'ici, sur cent."""
    parts = parts_au_point(state.world, point)
    here = sorted(((v, t) for t, v in parts.items() if v >= ZONE_MIN and t in state.tribes), key=lambda it: (-it[0], it[1]))
    if not here:
        return []

    def name(tid: int) -> str:
        return "vous" if tid == state.viewer else state.tribes[tid].name

    said = ", ".join(f"{name(t)} {round(100 * v)}" for v, t in here[:3])
    out = [("Influence partagée : " if len(here) > 1 else "Influence : ") + said + " sur 100"]
    hard = sol_word(state.world.terrain(points.cell_of(state.world, *point)))
    if hard:
        out.append(hard)
    return out


def sol_word(terrain) -> str:
    """Ce que le sol fait a l'influence, pour la fiche d'un lieu."""
    ease = AISE.get(terrain, 1.0)
    if ease <= 0.1:
        return "L'influence s'arrête presque ici (elle passe mal, tenir coûte cher)"
    if ease <= 0.4:
        return "L'influence coule lentement ici (terrain difficile)"
    if ease >= 1.5:
        return "L'influence coule vite ici (une vallée)"
    return ""
