"""Zone d'influence : la ou chaque peuple vit, chasse et se souvient.

Ce n'est pas un territoire : aucune case n'appartient a personne et rien
ne bloque le passage. Chaque semaine on note ou se tiennent les bandes ;
chaque mois l'influence s'use (x0,94 : demi-vie d'environ un an), puis
chaque lieu note la PROJETTE autour de lui, aussi loin que porte son rayon
(les savoirs). La projection suit le sol (PROJECTION) : chaque lieu
traverse use la portee selon son terrain et sa variation sur un meme sol
(world.cost_pct, comme la marche), peu en plaine et en vallee, un
peu plus en steppe, plus en foret et en collines, beaucoup en desert et en
montagne. Une plaine se tient de loin ; une montagne, seulement de pres.
Campements et villages l'ancrent, meme vides.

Une case est dans la zone d'un peuple si son influence y depasse
ZONE_MIN ; dans son coeur au-dela de CORE_MIN. Ses effets (nourriture,
defense) passent par les savoirs (tech.Bonuses.home_food, home_defense).
Pur Python : la simulation n'utilise pas numpy.
"""

from __future__ import annotations

import heapq
import math

from src.kora import systems, tech
from src.kora.types import Hex, Terrain
from src.kora.world import NEIGHBOR_DELTAS, cost_pct, river_pct
from src.kora.places import influence_radius

# Un pas en biais (deux cases en escalier, en ligne droite) : racine de 3
# sur 2 du cout des deux pas.
DIAGONAL = math.sqrt(3.0) / 2.0
ZONE_MIN = 0.12
CORE_MIN = 0.40
MONTH_DECAY = 0.94
# Influence ajoutee au centre par semaine de presence d'une bande de 40 :
# environ 6 semaines au meme endroit font entrer la case dans la zone.
GAIN = 0.02
MAX_WEIGHT = 3.0
# Ancrage mensuel d'un campement / d'un village (au centre).
CAMP_GAIN = 0.05
VILLAGE_GAIN = 0.10
VILLAGE_RADIUS = 5


def note_presence(state) -> None:
    """Chaque semaine : ou se tient chaque bande (et combien de monde)."""
    pres = state.presence
    for band in state.bands.values():
        if band.population <= 0:
            continue
        weight = min(MAX_WEIGHT, math.sqrt(band.population / 40.0))
        spots = pres.setdefault(band.tribe_id, {})
        spots[band.position] = spots.get(band.position, 0.0) + weight


# Ce que coute a l'influence chaque case traversee (une plaine : 1).
PROJECTION = {
    Terrain.PLAINE: 1.0,
    Terrain.VALLEE: 1.0,
    Terrain.COTE: 1.1,
    Terrain.STEPPE: 1.3,
    Terrain.FORET: 1.7,
    Terrain.COLLINE: 1.7,
    Terrain.EAU: 1.5,
    Terrain.DESERT: 2.3,
    Terrain.MONTAGNE: 2.3,
    Terrain.SOMMET: 3.0,
    Terrain.SAVANE: 1.2,
    Terrain.TOUNDRA: 1.6,
    Terrain.MARAIS: 2.0,
    Terrain.JUNGLE: 2.0,
    Terrain.GLACE: 3.0,
}
_PROJ_CACHE_MAX = 40000


def projection(world, center, radius: int) -> tuple[list, list]:
    """Les cases que touche l'influence d'un lieu, et ce qu'il en coute
    pour y arriver (somme des PROJECTION des cases traversees, le centre
    compte 0) : le chemin le moins cher, dans le disque du rayon, sans
    depasser `radius`. LES RIVIERES (0.20.1, sa demande) : comme la marche
    (world.river_pct), l'influence descend le cours plus loin (x0,7), le
    remonte moins (x1,3), et une riviere a traverser fait frontiere (gue
    x1,25, fleuve x1,6). Le sol ne change pas : garde en cache."""
    origin = world.canonicalize(center)
    if origin is None:
        return [], []
    cache = getattr(world, "_proj_cache", None)
    if cache is None:
        cache = world._proj_cache = {}
    key = (origin, radius)
    hit = cache.get(key)
    if hit is not None:
        return hit
    around, _dists = world.hexes_and_distances(origin, radius)
    inside = set(around)
    best = {origin: 0.0}
    heap = [(0.0, 0, origin)]
    n = 0
    rivers = bool(world._flow)
    pct = cost_pct(world)

    memo: dict = {}

    def edge(h, k):
        """Le pas de h vers sa voisine k : (voisine, cout) ou None (garde :
        les biais repassent par les memes pas)."""
        key = (h, k)
        if key in memo:
            return memo[key]
        memo[key] = out = _edge(h, k)
        return out

    def _edge(h, k):
        dq, dr = NEIGHBOR_DELTAS[k]
        nb = world.canonicalize(Hex(h.q + dq, h.r + dr))
        if nb is None or nb not in inside:
            return None
        # Le sol, et sa variation sur un meme sol (world.cost_pct, la meme
        # que la marche : sa demande du 2026-11-13, la proximite et donc
        # l'influence varient meme sur un meme terrain).
        (c0, r0), (c1, r1) = world._index(h), world._index(nb)
        step = PROJECTION.get(world.terrain(nb), 1.0) * pct[r1][c1] / 100.0
        if rivers:
            step = step * river_pct(world, c0, r0, c1, r1, k) / 100.0
        return nb, step

    while heap:
        cost, _k, h = heapq.heappop(heap)
        if cost > best.get(h, 1e9):
            continue
        steps = [edge(h, k) for k in range(6)]
        moves = [s_ for s_ in steps if s_ is not None]
        # EN BIAIS (le monde sans grille) : la case a deux pas en escalier
        # se rejoint en ligne droite (1,73 au lieu de 2), au cout du moins
        # cher des deux escaliers : l'influence rayonne en rond.
        for k in range(6):
            a, b = steps[k], steps[(k + 1) % 6]
            options = []
            if a is not None:
                nxt = edge(a[0], (k + 1) % 6)
                if nxt is not None:
                    options.append((nxt[0], a[1] + nxt[1]))
            if b is not None:
                nxt = edge(b[0], k)
                if nxt is not None:
                    options.append((nxt[0], b[1] + nxt[1]))
            if options:
                far, two = min(options, key=lambda o: o[1])
                moves.append((far, two * DIAGONAL))
        for nb, step in moves:
            c = cost + step
            if c <= radius + 1e-9 and c < best.get(nb, 1e9):
                best[nb] = c
                n += 1
                heapq.heappush(heap, (c, n, nb))
    hexes = [h for h in around if h in best]
    costs = [best[h] for h in hexes]
    if len(cache) > _PROJ_CACHE_MAX:
        cache.clear()
    cache[key] = (hexes, costs)
    return hexes, costs


def _spread(cells, world, center, tribe_id: int, radius: int, amount: float) -> None:
    around, dists = projection(world, center, radius)
    span = max(1, radius)
    for h, d in zip(around, dists):
        row = h.r
        col = h.q + (row - (row & 1)) // 2
        key = (col, row)
        cell = cells.get(key)
        if cell is None:
            cell = cells[key] = {}
        value = cell.get(tribe_id, 0.0) + amount * (1.0 - 0.5 * d / span)
        cell[tribe_id] = value if value < 1.0 else 1.0


def radius_of(state, tribe_id: int) -> int:
    tribe = state.tribes.get(tribe_id)
    return tech.bonuses(tribe).influence_radius if tribe is not None else tech.BASE_INFLUENCE_RADIUS


# Sous ce seuil, une trace est oubliee (bien en dessous de ZONE_MIN) : la
# carte d'influence reste petite.
FORGET = 0.02


def update(state) -> None:
    """Chaque mois : usure, puis presence du mois et ancrages.

    La carte est reconstruite (nouveaux dictionnaires) au lieu d'etre
    modifiee sur place : la copie de secours du tick (sim.snapshot) peut
    garder l'ancienne sans la recopier."""
    systems.drive(update_steps(state))


# Les cases usees ou comptees par morceau (update_steps).
CELLS_PER_PIECE = 2000


def update_steps(state):
    """update en morceaux (sim._week_steps) : l'usure par paquets de cases,
    chaque lieu projete a part (70 a 130 ms d'une traite sur une partie de
    l'an 48). La nouvelle carte se construit a cote et ne remplace
    l'ancienne qu'a la fin, d'un coup : l'ecran ne voit jamais une carte a
    moitie faite."""
    world = state.world
    cells: dict = {}
    n = 0
    for key, old in list(world._influence.items()):
        n += 1
        if n % CELLS_PER_PIECE == 0:
            yield
        cell = {t: v * MONTH_DECAY for t, v in old.items() if v * MONTH_DECAY >= FORGET}
        if cell:
            cells[key] = cell
    for tid in sorted(state.presence):
        radius = radius_of(state, tid)
        for h, weight in list(state.presence[tid].items()):
            yield
            _spread(cells, world, h, tid, radius, GAIN * weight)
    state.presence = {}
    for site in sorted(getattr(state, "sites", {}).values(), key=lambda s: s.id):
        if site.tribe_id not in state.tribes:
            continue
        yield
        if site.kind == "camp":
            _spread(cells, world, site.hex, site.tribe_id, radius_of(state, site.tribe_id) + 1, CAMP_GAIN)
        elif site.kind == "village":
            _spread(cells, world, site.hex, site.tribe_id, influence_radius(site, VILLAGE_RADIUS), VILLAGE_GAIN)
    yield
    shared = yield from _overlaps_steps(cells)
    world._influence = cells
    world._influence_cells = set(cells)
    state.overlap = shared
    world._influence_gen = getattr(world, "_influence_gen", 0) + 1


def overlaps(world) -> dict[tuple[int, int], int]:
    """Cases ou deux peuples sont chacun dans leur zone : (a, b) -> nombre."""
    return systems.drive(_overlaps_steps(world._influence))


def _overlaps_steps(influence: dict):
    """overlaps sur cette carte d'influence, en morceaux (CELLS_PER_PIECE
    cases) ; sa valeur est le compte."""
    out: dict[tuple[int, int], int] = {}
    n = 0
    for cell in list(influence.values()):
        n += 1
        if n % CELLS_PER_PIECE == 0:
            yield
        if len(cell) < 2:
            continue
        here = sorted(t for t, v in cell.items() if v >= ZONE_MIN)
        for i, a in enumerate(here):
            for b in here[i + 1 :]:
                out[(a, b)] = out.get((a, b), 0) + 1
    return out


# --- lecture ----------------------------------------------------------------


def dominant(world, h) -> tuple[int, float]:
    """(peuple, influence) le plus present sur la case, (0, 0.0) sinon."""
    idx = world._index(h)
    if idx is None:
        return 0, 0.0
    cell = world._influence.get(idx)
    if not cell:
        return 0, 0.0
    tid = max(cell, key=lambda t: (cell[t], -t))
    return tid, cell[tid]


def in_zone(world, h, tribe_id: int) -> bool:
    return world.influence(h, tribe_id) >= ZONE_MIN


def in_core(world, h, tribe_id: int) -> bool:
    return world.influence(h, tribe_id) >= CORE_MIN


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


def foreign_zone(world, h, tribe_id: int) -> int:
    """Peuple dominant sur la case si ce n'est pas le sien (0 sinon)."""
    tid, value = dominant(world, h)
    if tid and tid != tribe_id and value >= ZONE_MIN and world.influence(h, tribe_id) < value:
        return tid
    return 0


def zone_size(world, tribe_id: int) -> int:
    return sum(1 for cell in world._influence.values() if cell.get(tribe_id, 0.0) >= ZONE_MIN)


def zone_lines(state, h) -> list[str]:
    """Texte de la fiche de case : a qui est la zone ici."""
    world = state.world
    idx = world._index(h)
    if idx is None:
        return []
    cell = world._influence.get(idx) or {}
    here = sorted(
        ((v, t) for t, v in cell.items() if v >= ZONE_MIN and t in state.tribes),
        reverse=True,
    )
    if not here:
        return []

    def name(tid: int) -> str:
        return "Vous" if tid == state.viewer else state.tribes[tid].name

    if len(here) == 1:
        v, t = here[0]
        strength = "cœur" if v >= CORE_MIN else "zone"
        out = [f"Influence : {name(t)} ({strength})"]
    else:
        out = ["Influence partagée : " + ", ".join(name(t) for _v, t in here[:3])]
    hard = projection_word(world.terrain(h))
    if hard:
        out.append(hard)
    return out


def projection_word(terrain) -> str:
    """Ce que le sol fait a l'influence, pour la fiche de case."""
    cost = PROJECTION.get(terrain, 1.0)
    if cost >= 2.2:
        return "L'influence porte à peine ici (terrain très difficile)"
    if cost >= 1.6:
        return "L'influence porte mal ici (terrain difficile)"
    if cost >= 1.25:
        return "L'influence porte un peu moins loin ici"
    return ""
