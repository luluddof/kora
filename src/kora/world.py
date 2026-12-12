"""LA PLANETE en jeu : la grille des cases, ses sols, ses rivieres, ses
ressources, et ce qui change dessus (epuisement, influence, saison locale).

Coordonnees (PIEGE FREQUENT) : Hex(q, r) AXIAL dans tout l'API public ;
(col, row) OFFSET "odd-r" pour le stockage et les fichiers ; la sphere
(globe.py) seulement a l'ecran. offset_to_axial / axial_to_offset
convertissent. wrap_x : le monde tourne d'est en ouest (pas aux poles) ;
toujours passer par World.canonicalize / neighbors / distance (jamais
additionner des colonnes a la main). hexes_in_radius / hexes_and_distances
rendent des listes PARTAGEES (cache) : ne jamais les modifier.

La marche : MOVE_COST par sol (plaine 10), sa variation douce par case
(cost_pct, -10 % a +12 %), le courant (river_pct : RIVER_PCT dans le sens du
cours, FORD_PCT / FORD_BIG_PCT pour traverser) : step_cost (un pas),
enter_cost_for (entrer dans une case). La nourriture : food_production
(sol, saison locale, epuisement, ressources ; season_multiplier). La saison
LOCALE avance par rangees (seed_season, spread_season ; World._season_frontier
est une liste de RANGEES). Les departs : pick_spawn_continents (planetes ;
la graine de la partie), pick_spawn_hexes (l'ancienne carte). Lire une
planete : load_world (data/planetes, par planets.py ; data/kora_map.json
pour l'ancienne carte) ; la generer : mapgen.py, jamais en jeu.
N'importe pas pygame.
"""

import math
import json
from pathlib import Path

from dataclasses import dataclass

from src.kora import resources as _res
from src.kora.types import Hex, Season, Terrain
from src.kora.resources import LABELS, NAMES, PRESENT_BYTE, derive_silver, level_word, richness
import functools
from src.kora.clock import Clock

INSHORE_MOVE_COST = 10
# LE COURANT DES RIVIERES (0.20, sa demande) : une marche le long d'une
# riviere (de la riviere ou de sa rive vers la riviere ou sa rive) coute,
# en pour cent, selon l'ecart entre la direction de la marche et le sens du
# courant (0 : en plein dans le sens ... 3 : en plein contre) ; entrer dans
# une riviere hors de son cours, c'est la traverser a gue.
RIVER_PCT = (70, 85, 115, 130, 115, 85)
# Les directions de NEIGHBOR_DELTAS, en clair (la rangee 0 est au nord).
DIRECTION_FR = ("l'est", "le nord-est", "le nord-ouest", "l'ouest", "le sud-ouest", "le sud-est")
RIVER_SIZE_FR = ("", "Un ruisseau", "Une rivière", "Un fleuve")
FORD_PCT = 125
FORD_BIG_PCT = 160
# Chaque case a sa petite variation du cout de marche (en pour cent, de
# COST_VAR_MIN a COST_VAR_MAX) : un sous-bois plus clair, une plaine plus
# boueuse. Elle varie doucement d'une case a sa voisine (un bruit lisse,
# tire des coordonnees : le meme sur toutes les machines), pour que les
# chemins suivent le pays et pas les rangees d'hexagones. Le cout reste un
# entier (cout * pct // 100) : le plus petit cout (plaine 10) devient 9 ;
# l'heuristique d'A* en tient compte (path.heuristic_rate).
COST_VAR_MIN = 90
COST_VAR_MAX = 112
# La taille des taches du bruit (en cases), et le poids de chaque octave.
COST_VAR_CELLS = (7, 3)
COST_VAR_WEIGHTS = (0.7, 0.3)

MOVE_COST = {
    Terrain.PLAINE: 10,
    Terrain.VALLEE: 10,
    Terrain.STEPPE: 10,
    Terrain.FORET: 20,
    Terrain.COLLINE: 15,
    Terrain.MONTAGNE: 60,
    Terrain.COTE: 12,
    Terrain.DESERT: 11,
    # 0.20 : la glace ne se traverse pas (pas de cout).
    Terrain.TOUNDRA: 12,
    Terrain.MARAIS: 26,
    Terrain.JUNGLE: 24,
    Terrain.SAVANE: 10,
}

BIOME_INDEX = {
    Terrain.PLAINE: 1.0,
    Terrain.VALLEE: 1.4,
    Terrain.STEPPE: 0.7,
    Terrain.FORET: 0.9,
    Terrain.COLLINE: 0.6,
    Terrain.MONTAGNE: 0.2,
    Terrain.COTE: 0.8,
    Terrain.DESERT: 0.35,
    Terrain.SOMMET: 0.0,
    Terrain.EAU: 0.0,
    Terrain.TOUNDRA: 0.45,
    Terrain.GLACE: 0.0,
    Terrain.MARAIS: 0.85,
    Terrain.JUNGLE: 0.85,
    Terrain.SAVANE: 0.85,
}

NEIGHBOR_DELTAS = (
    (1, 0),
    (1, -1),
    (0, -1),
    (-1, 0),
    (-1, 1),
    (0, 1),
)

WIDTH = 384
HEIGHT = 192
CHAR_TO_TERRAIN = {
    "P": Terrain.PLAINE,
    "V": Terrain.VALLEE,
    "S": Terrain.STEPPE,
    "F": Terrain.FORET,
    "C": Terrain.COLLINE,
    "M": Terrain.MONTAGNE,
    "X": Terrain.SOMMET,
    "E": Terrain.EAU,
    "O": Terrain.COTE,
    "D": Terrain.DESERT,
    "T": Terrain.TOUNDRA,
    "G": Terrain.GLACE,
    "Z": Terrain.MARAIS,
    "J": Terrain.JUNGLE,
    "A": Terrain.SAVANE,
}
TERRAIN_TO_CHAR = {v: k for k, v in CHAR_TO_TERRAIN.items()}


# Un nom de l'atlas (continent, mer) pose sur la carte (atlas.py les calcule).
@dataclass(frozen=True)
class AtlasLabel:
    name: str
    col: float
    row: float
    kind: str


# Deux caches de disques : petits rayons (collecte, rayon 2) et grands
# rayons (vision 16, recherches de l'IA), chacun borne par le NOMBRE DE
# LIEUX gardes (revue du 2026-11-27 : borne en entrees, un disque de rayon 50
# pesant 9 000 lieux, ils prenaient 68 Mo en un an de sa partie, sans fin).
RADIUS_CACHE_MAX = 4
RADIUS_CACHE_CELLS = 150000
BIG_RADIUS_CACHE_CELLS = 400000
_RADIUS_DELTAS: dict[int, list[tuple[int, int]]] = {}


def true_distance(dq: int, dr: int) -> int:
    """LA VRAIE DISTANCE (le monde sans grille, 0.27.0) : la distance a vol
    d'oiseau entre deux centres, en largeurs de case, arrondie ; en entiers
    (le meme calcul sur chaque machine). Un pas vers un voisin vaut 1 ; un
    pas "en biais" (deux cases en escalier) vaut 1,73 et non 2 : une portee,
    une vue, un rayon sont des cercles, plus des hexagones."""
    x = 2 * dq + dr
    return (math.isqrt(x * x + 3 * dr * dr) + 1) // 2


def _radius_deltas(radius: int) -> list[tuple[int, int]]:
    deltas = _RADIUS_DELTAS.get(radius)
    if deltas is None:
        for deltas in _radius_deltas_steps(radius):
            pass
    return _RADIUS_DELTAS[radius]


def _radius_deltas_steps(radius: int):
    """_radius_deltas en morceaux (une rangee par `yield`), rangee dans
    _RADIUS_DELTAS a la fin : la meme liste, dans le meme ordre."""
    if radius in _RADIUS_DELTAS:
        return
    # Les rangees sont plus serrees que les colonnes (racine de 3 sur 2) :
    # un cercle de rayon r s'etend sur r / 0,866 rangees (0.31.0 : il
    # s'arretait a r + 1 rangees, et la vue d'un grand rayon perdait son
    # haut et son bas).
    rows = (2 * radius) * 10000 // 17320 + 2
    deltas: list[tuple[int, int]] = []
    span = range(-2 * radius - rows, 2 * radius + rows + 1)
    for dr in range(-rows, rows + 1):
        deltas.extend((dq, dr) for dq in span if true_distance(dq, dr) <= radius)
        yield
    _RADIUS_DELTAS[radius] = deltas


# UN GRAND DISQUE SE CALCULE EN MORCEAUX (2026-12-12, tour 8 quater ; les
# testeurs : 50 a 64 ms d'image figee a l'arrivee d'une carte, quand sa
# lecture se fait d'avance : le lieu promis d'une marche (events.far_target,
# warm_target) lisait d'un bloc le disque de 30 lieux autour de la bande,
# 3 000 cases, 15 a 30 ms). hexes_and_distances_steps rend la main tous les
# DISK_SLICE decalages ; le meme disque, le meme ordre, le meme cache.
DISK_SLICE = 700


def offset_to_axial(col: int, row: int) -> Hex:
    q = col - (row - (row & 1)) // 2
    r = row
    return Hex(q, r)


def axial_to_offset(h: Hex) -> tuple[int, int]:
    col = h.q + (h.r - (h.r & 1)) // 2
    row = h.r
    return col, row


def hex_distance(a: Hex, b: Hex) -> int:
    return (abs(a.q - b.q) + abs(a.q + a.r - b.q - b.r) + abs(a.r - b.r)) // 2


def hex_neighbors(h: Hex) -> list[Hex]:
    return [Hex(h.q + dq, h.r + dr) for dq, dr in NEIGHBOR_DELTAS]


def is_passable(terrain: Terrain) -> bool:
    return terrain in MOVE_COST


def enter_cost(terrain: Terrain) -> int | None:
    return MOVE_COST.get(terrain)


def hex_distance_wrapped(a: Hex, b: Hex, width: int, wrap_x: bool) -> int:
    best = hex_distance(a, b)
    if not wrap_x:
        return best
    _bc, br = axial_to_offset(b)
    for dc in (-width, width):
        shifted = offset_to_axial(_bc + dc, br)
        best = min(best, hex_distance(a, shifted))
    return best


class World:
    def __init__(self, terrains: list[list[Terrain]], wrap_x: bool = False):
        self._terrains = terrains
        self.height = len(terrains)
        self.width = len(terrains[0]) if terrains else 0
        self.wrap_x = wrap_x
        self._exhaustion = [
            [1.0 for _ in range(self.width)] for _ in range(self.height)
        ]
        self._influence: dict[tuple[int, int], dict[int, float]] = {}
        self._influence_cells: set[tuple[int, int]] = set()
        # Compteur de mises a jour de la zone d'influence (cache du rendu).
        self._influence_gen = 0
        # Ressources du pays : nom -> octets 0..255 (voir resources.py) ;
        # _rich : bonus de collecte de chaque case (vide sans ressources).
        self.resources: dict = {}
        self._rich = b""
        self._res_near: dict = {}
        self._lands: dict = {}
        self._recovering: set[tuple[int, int]] = set()
        self._hex_season = [[0 for _ in range(self.width)] for _ in range(self.height)]
        self._aimed_season = Season.PRINTEMPS
        self._season_frontier: list[int] = []
        self._season_gen = 0
        self._radius_cache: dict = {}
        self._big_radius_cache: dict = {}
        self._inshore_memo: dict[tuple[int, int], bool] = {}
        # Les RIVIERES (0.20, mapgen._rivers) : octets rangee par rangee ;
        # 0 sans riviere, sinon (sens + 1) | (taille << 3) ; vide sur
        # l'ancienne carte.
        self.rivers = b""
        self._flow = b""
        self.planet = ""

    # --- les rivieres ------------------------------------------------------------

    def set_rivers(self, layer: bytes) -> None:
        self.rivers = bytes(layer) if len(layer) == self.width * self.height else b""
        self._flow = b""
        if not self.rivers:
            return
        # Le sens du courant de chaque case du COURS (la riviere et ses
        # rives) : celui de la riviere, ou de la premiere riviere voisine
        # (ordre des cases, puis de NEIGHBOR_DELTAS : le meme partout).
        width, height = self.width, self.height
        flow = bytearray(width * height)
        rivers = self.rivers
        for i, v in enumerate(rivers):
            if v:
                flow[i] = v & 7
        for i, v in enumerate(rivers):
            if not v:
                continue
            row, col = divmod(i, width)
            q = col - (row - (row & 1)) // 2
            for dq, dr in NEIGHBOR_DELTAS:
                nr = row + dr
                if nr < 0 or nr >= height:
                    continue
                nc = q + dq + (nr - (nr & 1)) // 2
                if self.wrap_x:
                    nc %= width
                elif nc < 0 or nc >= width:
                    continue
                j = nr * width + nc
                if not flow[j] and self._terrains[nr][nc] in MOVE_COST:
                    flow[j] = v & 7
        self._flow = bytes(flow)

    def flow_at(self, col: int, row: int) -> int:
        """Le sens du courant d'une case du cours (riviere ou rive) : 1..6
        (indice dans NEIGHBOR_DELTAS + 1), 0 hors du cours."""
        flow = self._flow
        return flow[row * self.width + col] if flow else 0

    def river_at(self, col: int, row: int) -> int:
        """L'octet de riviere d'une case (col, row) : 0 sans riviere."""
        rivers = self.rivers
        return rivers[row * self.width + col] if rivers else 0

    def river(self, h: Hex) -> tuple[int, int] | None:
        """(sens vers l'aval : indice dans NEIGHBOR_DELTAS, taille 1 a 3) ou
        None."""
        idx = self._index(h)
        if idx is None or not self.rivers:
            return None
        v = self.rivers[idx[1] * self.width + idx[0]]
        if not v:
            return None
        return (v & 7) - 1, v >> 3

    def canonicalize(self, h: Hex) -> Hex | None:
        col, row = axial_to_offset(h)
        if row < 0 or row >= self.height:
            return None
        if self.wrap_x:
            col %= self.width
        elif col < 0 or col >= self.width:
            return None
        return offset_to_axial(col, row)

    def _index(self, h: Hex) -> tuple[int, int] | None:
        # Meme resultat que axial_to_offset(canonicalize(h)), sans creer
        # de Hex intermediaire (c'est l'appel le plus frequent du jeu).
        row = h.r
        if row < 0 or row >= self.height:
            return None
        col = h.q + (row - (row & 1)) // 2
        if self.wrap_x:
            col %= self.width
        elif col < 0 or col >= self.width:
            return None
        return col, row

    def in_bounds(self, h: Hex) -> bool:
        return self._index(h) is not None

    def neighbors(self, h: Hex) -> list[Hex]:
        found: list[Hex] = []
        for nb in hex_neighbors(h):
            wrapped = self.canonicalize(nb)
            if wrapped is not None:
                found.append(wrapped)
        return found

    def distance(self, a: Hex, b: Hex) -> int:
        # Meme calcul que hex_distance_wrapped(canonicalize(a), canonicalize(b)),
        # en entiers, sans Hex intermediaires.
        ia = self._index(a)
        ib = self._index(b)
        if ia is None or ib is None:
            return 10**9
        ca, ra = ia
        cb, rb = ib
        qa = ca - (ra - (ra & 1)) // 2
        half_b = (rb - (rb & 1)) // 2
        dr = rb - ra
        # La vraie distance (true_distance), la plus courte en faisant le
        # tour de la planete.
        x = 2 * (cb - half_b - qa) + dr
        if self.wrap_x:
            w2 = 2 * self.width
            x = (x + self.width) % w2 - self.width
            if x < -self.width:
                x += w2
        return (math.isqrt(x * x + 3 * dr * dr) + 1) // 2

    def terrain(self, h: Hex) -> Terrain:
        idx = self._index(h)
        if idx is None:
            return Terrain.EAU
        col, row = idx
        return self._terrains[row][col]

    def passable(self, h: Hex) -> bool:
        return self.in_bounds(h) and is_passable(self.terrain(h))

    def enter_cost_hex(self, h: Hex) -> int | None:
        # Hors carte, terrain() rend EAU : pas de cout, comme avant.
        return MOVE_COST.get(self.terrain(h))

    def biome_index(self, h: Hex) -> float:
        if not self.in_bounds(h):
            return 0.0
        return BIOME_INDEX[self.terrain(h)]

    def hexes_in_radius(self, center: Hex, radius: int) -> list[Hex]:
        """Liste partagee (cache) : ne pas la modifier."""
        return self.hexes_and_distances(center, radius)[0]

    def hexes_and_distances(
        self, center: Hex, radius: int
    ) -> tuple[list[Hex], list[int]]:
        """Disque autour de center + distance de chaque case au centre,
        dans le meme ordre. Listes partagees (cache) : ne pas les modifier."""
        origin = self.canonicalize(center)
        if origin is None:
            return [], []
        small = radius <= RADIUS_CACHE_MAX
        cache = self._radius_cache if small else self._big_radius_cache
        cached = cache.get((origin, radius))
        if cached is not None:
            return cached
        disk = self._disk_steps(origin, radius, 0)
        try:
            while True:
                next(disk)
        except StopIteration as stop:
            return stop.value

    def hexes_and_distances_steps(self, center: Hex, radius: int):
        """hexes_and_distances en morceaux (DISK_SLICE) : un generateur ; sa
        valeur (le `return`) est la meme, rangee dans le meme cache."""
        origin = self.canonicalize(center)
        if origin is None:
            return [], []
        small = radius <= RADIUS_CACHE_MAX
        cache = self._radius_cache if small else self._big_radius_cache
        cached = cache.get((origin, radius))
        if cached is not None:
            return cached
        if radius not in _RADIUS_DELTAS:
            yield from _radius_deltas_steps(radius)
        return (yield from self._disk_steps(origin, radius, DISK_SLICE))

    def _disk_steps(self, origin: Hex, radius: int, every: int):
        """Le disque (hexes_and_distances), calcule et range dans le cache ;
        rend la main tous les `every` decalages (0 : jamais)."""
        key = (origin, radius)
        small = radius <= RADIUS_CACHE_MAX
        cache = self._radius_cache if small else self._big_radius_cache
        found: list[Hex] = []
        dists: list[int] = []
        width, height, wrap = self.width, self.height, self.wrap_x
        # Sans wrap, ou si la carte est plus large que le disque, deux
        # decalages differents ne tombent jamais sur la meme case, et la
        # distance du decalage est la vraie distance.
        narrow = wrap and width <= 2 * radius
        seen: set[Hex] = set()
        q0, r0 = origin.q, origin.r
        left = every
        for dq, dr in _radius_deltas(radius):
            if every:
                left -= 1
                if left <= 0:
                    left = every
                    yield
            row = r0 + dr
            if row < 0 or row >= height:
                continue
            half = (row - (row & 1)) // 2
            col = q0 + dq + half
            if wrap:
                col %= width
            elif col < 0 or col >= width:
                continue
            h = Hex(col - half, row)
            if narrow:
                if h in seen:
                    continue
                seen.add(h)
                dists.append(self.distance(origin, h))
            else:
                dists.append(true_distance(dq, dr))
            found.append(h)
        limit = RADIUS_CACHE_CELLS if small else BIG_RADIUS_CACHE_CELLS
        which = "small" if small else "big"
        kept_all = self.__dict__.setdefault("_radius_kept", {})
        kept = kept_all.get(which, 0) + len(found)
        if kept > limit:
            # On oublie les plus anciens jusqu'aux trois quarts (vider tout
            # d'un coup faisait tout recalculer au tick suivant).
            for old in list(cache):
                kept -= len(cache.pop(old)[0])
                if kept <= limit * 3 // 4:
                    break
            if not cache:
                kept = len(found)
        kept_all[which] = kept
        cache[key] = (found, dists)
        return found, dists

    def inshore_at(self, col: int, row: int) -> bool:
        # Eau touchee par de la terre (memo : la carte ne change pas en jeu).
        key = (col, row)
        hit = self._inshore_memo.get(key)
        if hit is None:
            hit = False
            terrains = self._terrains
            if terrains[row][col] is Terrain.EAU:
                # Les voisines en colonnes et rangees, sans objets Hex (comme
                # path.astar_steps) : les memes cases que neighbors, cinq fois
                # plus vite (2026-12-12, tour 8 quater : le regard d'une bande
                # sur un rivage neuf, learning._sight_block, 1 200 lieux d'eau
                # d'un bloc au milieu de la semaine, 25 a 50 ms).
                width, height = self.width, self.height
                q = col - (row - (row & 1)) // 2
                for dq, dr in NEIGHBOR_DELTAS:
                    nr = row + dr
                    if nr < 0 or nr >= height:
                        continue
                    nc = q + dq + (nr - (nr & 1)) // 2
                    if self.wrap_x:
                        nc %= width
                    elif nc < 0 or nc >= width:
                        continue
                    if terrains[nr][nc] is not Terrain.EAU:
                        hit = True
                        break
            self._inshore_memo[key] = hit
        return hit

    # --- ressources du pays (voir resources.py) ------------------------------

    def set_resources(self, layers: dict, rich: bytes | None = None) -> None:
        """layers : nom -> octets 0..255 (rangee par rangee)."""
        n = self.width * self.height
        self.resources = {k: bytes(v) for k, v in layers.items() if k in NAMES and len(v) == n}
        if "argent" not in self.resources and self.resources:
            # Les filons d'argent viennent du relief (resources.derive_silver).
            self.resources["argent"] = derive_silver(self.width, self.height, self._terrains)
        if rich is None or len(rich) != n:
            rich = richness(self.resources, self.width, self.height)
        self._rich = bytes(rich)
        self._res_near = {}
        self._lands = {}

    def resource(self, h: Hex, name: str) -> float:
        layer = self.resources.get(name)
        idx = self._index(h)
        if layer is None or idx is None:
            return 0.0
        col, row = idx
        return layer[row * self.width + col] / 255.0

    def resources_near(self, h: Hex) -> frozenset:
        """Ressources presentes (0,4 et plus) sur la case ou juste a cote."""
        idx = self._index(h)
        if idx is None or not self.resources:
            return frozenset()
        memo = self._res_near
        hit = memo.get(idx)
        if hit is not None:
            return hit
        found = set()
        width = self.width
        for x in self.hexes_in_radius(h, 1):
            col, row = self._index(x)
            i = row * width + col
            for name, layer in self.resources.items():
                if layer[i] >= PRESENT_BYTE:
                    found.add(name)
        out = frozenset(found)
        if len(memo) > 200_000:
            memo.clear()
        memo[idx] = out
        return out

    def resource_lines(self, h: Hex, hidden=frozenset()) -> list[str]:
        parts = []
        for name in NAMES:
            if name in hidden:
                continue
            v = self.resource(h, name)
            word = level_word(v)
            if word:
                parts.append((v, f"{LABELS[name]} ({word})"))
        if not parts:
            return []
        parts.sort(key=lambda it: -it[0])
        return ["Ressources : " + ", ".join(p for _v, p in parts[:4])]

    def exhaustion_snapshot(self) -> dict[tuple[int, int], float]:
        # Hors de _recovering, l'epuisement vaut 1.0 (set_exhaustion le garantit).
        grid = self._exhaustion
        return {(c, r): grid[r][c] for c, r in self._recovering}

    def exhaustion_restore(self, saved: dict[tuple[int, int], float]) -> None:
        grid = self._exhaustion
        for c, r in self._recovering:
            grid[r][c] = 1.0
        for (c, r), value in saved.items():
            grid[r][c] = value
        self._recovering = set(saved)

    def exhaustion(self, h: Hex) -> float:
        idx = self._index(h)
        if idx is None:
            return 1.0
        col, row = idx
        return self._exhaustion[row][col]

    def set_exhaustion(self, h: Hex, value: float) -> None:
        idx = self._index(h)
        if idx is None:
            return
        col, row = idx
        self._exhaustion[row][col] = min(1.0, max(0.5, value))
        if self._exhaustion[row][col] < 1.0:
            self._recovering.add((col, row))
        else:
            self._recovering.discard((col, row))

    def influence(self, h: Hex, tribe_id: int) -> float:
        idx = self._index(h)
        if idx is None:
            return 0.0
        cell = self._influence.get(idx)
        if not cell:
            return 0.0
        return cell.get(tribe_id, 0.0)

    def add_influence(self, h: Hex, tribe_id: int, delta: float) -> None:
        idx = self._index(h)
        if idx is None:
            return
        cell = self._influence.setdefault(idx, {})
        cell[tribe_id] = min(1.0, cell.get(tribe_id, 0.0) + delta)
        self._influence_cells.add(idx)

    def scale_all_influence(self, factor: float) -> None:
        empty: list[tuple[int, int]] = []
        for key in list(self._influence_cells):
            cell = self._influence.get(key)
            if not cell:
                empty.append(key)
                continue
            for tid in list(cell):
                cell[tid] *= factor
                if cell[tid] < 0.0001:
                    del cell[tid]
            if not cell:
                empty.append(key)
        for key in empty:
            self._influence.pop(key, None)
            self._influence_cells.discard(key)

    def hex_season(self, h: Hex) -> Season:
        idx = self._index(h)
        if idx is None:
            return Season.PRINTEMPS
        col, row = idx
        return _INDEX_SEASON[self._hex_season[row][col]]

    def fill_season(self, season: Season) -> None:
        code = _SEASON_INDEX[season]
        self._hex_season = [[code for _ in range(self.width)] for _ in range(self.height)]
        self._aimed_season = season
        self._season_frontier = []
        self._season_gen += 1

    # La saison part toujours de rangees entieres (poles ou equateur) et
    # chaque hex touche les rangees voisines : le front avance donc par
    # rangees entieres. On le stocke comme une liste de rangees.
    def _row_is(self, row: int, code: int) -> bool:
        return self._hex_season[row].count(code) == self.width

    def seed_season(self, season: Season) -> None:
        code = _SEASON_INDEX[season]
        if season in (Season.HIVER, Season.AUTOMNE):
            rows = {0, max(0, self.height - 1)}
        else:
            mid = self.height // 2
            rows = {mid}
            if mid > 0:
                rows.add(mid - 1)
            if mid + 1 < self.height:
                rows.add(mid + 1)
        for row in rows:
            self._hex_season[row] = [code] * self.width
        self._aimed_season = season
        self._season_frontier = sorted(rows)
        self._season_gen += 1

    def rebuild_season_frontier(self) -> None:
        code = _SEASON_INDEX[self._aimed_season]
        frontier: list[int] = []
        for row in range(self.height):
            if not self._row_is(row, code):
                continue
            for nr in (row - 1, row + 1):
                if 0 <= nr < self.height and not self._row_is(nr, code):
                    frontier.append(row)
                    break
        self._season_frontier = frontier

    def season_steps(self) -> int:
        """Les rangees que le front d'une saison gagne chaque semaine."""
        return max(8, self.height // 16)

    def season_lag(self, h: Hex, from_poles: bool) -> int:
        """Les semaines entre le debut d'une saison au calendrier et son
        arrivee sur cette case (l'automne et l'hiver partent des poles, le
        printemps et l'ete de l'equateur ; villages._to_harvest)."""
        idx = self._index(h)
        if idx is None:
            return 0
        row = idx[1]
        if from_poles:
            d = min(row, self.height - 1 - row)
        else:
            mid = self.height // 2
            d = max(0, min(abs(row - mid), abs(row - (mid - 1)), abs(row - (mid + 1))))
        steps = self.season_steps()
        return max(0, -(-d // steps) - 1)

    def spread_season(self, target: Season, steps: int | None = None) -> int:
        code = _SEASON_INDEX[target]
        if steps is None:
            steps = self.season_steps()
        frontier = list(self._season_frontier)
        changed = 0
        for _ in range(steps):
            nxt: list[int] = []
            for row in frontier:
                for nr in (row - 1, row + 1):
                    if nr < 0 or nr >= self.height or nr in nxt:
                        continue
                    line = self._hex_season[nr]
                    left = self.width - line.count(code)
                    if left == 0:
                        continue
                    self._hex_season[nr] = [code] * self.width
                    nxt.append(nr)
                    changed += left
            frontier = nxt
            if not frontier:
                break
        self._season_frontier = frontier
        if changed:
            self._season_gen += 1
        return changed


def is_inshore(world: World, h: Hex) -> bool:
    idx = world._index(h)
    if idx is None:
        return False
    return world.inshore_at(*idx)


def _lattice(ix: int, iy: int, octave: int) -> float:
    """Une valeur de 0 a 1 attachee a un noeud de la grille du bruit."""
    h = (ix * 73856093) ^ (iy * 19349663) ^ (octave * 83492791) ^ 0x5BD1E995
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    h ^= h >> 16
    return (h & 0xFFFF) / 65535.0


def _octave(width: int, height: int, wrap: bool, cell: int, octave: int) -> list:
    """Une octave du bruit lisse, case par case (de 0 a 1) : les valeurs des
    noeuds de la grille, interpolees en douceur ; la planete se referme en
    largeur, les noeuds aussi."""
    nx = max(1, width // cell) if wrap else None
    cols = []
    for col in range(width):
        f = col / cell
        x0 = int(f)
        t = f - x0
        t = t * t * (3 - 2 * t)
        a, b = (x0 % nx, (x0 + 1) % nx) if nx else (x0, x0 + 1)
        cols.append((a, b, t))
    rows = []
    for row in range(height):
        f = row / cell
        y0 = int(f)
        t = f - y0
        rows.append((y0, t * t * (3 - 2 * t)))
    node: dict = {}

    def at(ix, iy):
        v = node.get((ix, iy))
        if v is None:
            v = node[(ix, iy)] = _lattice(ix, iy, octave)
        return v

    out = []
    for y0, ty in rows:
        line = []
        for a, b, tx in cols:
            top = at(a, y0) * (1 - tx) + at(b, y0) * tx
            bottom = at(a, y0 + 1) * (1 - tx) + at(b, y0 + 1) * tx
            line.append(top * (1 - ty) + bottom * ty)
        out.append(line)
    return out


# La variation ne depend que de la taille de la carte : une fois par taille.
_COST_GRIDS: dict = {}


def cost_pct(world: World) -> list:
    """La variation du cout de marche de chaque case, en pour cent :
    cost_pct(world)[row][col] (calculee une fois par taille de carte ; en
    nombres de Python : la meme sur toutes les machines)."""
    grid = getattr(world, "_cost_pct", None)
    if grid is not None:
        return grid
    key = (world.width, world.height, world.wrap_x)
    grid = _COST_GRIDS.get(key)
    if grid is None:
        layers = [
            _octave(world.width, world.height, world.wrap_x, cell, octave)
            for octave, cell in enumerate(COST_VAR_CELLS)
        ]
        total = sum(COST_VAR_WEIGHTS)
        span = COST_VAR_MAX - COST_VAR_MIN
        grid = []
        for r in range(world.height):
            rows = [layer[r] for layer in layers]
            grid.append([
                COST_VAR_MIN + int(round(span * sum(w * rw[c] for w, rw in zip(COST_VAR_WEIGHTS, rows)) / total))
                for c in range(world.width)
            ])
        _COST_GRIDS[key] = grid
    world._cost_pct = grid
    return grid


def enter_cost_for(world: World, h: Hex, water_ok: bool, costs: dict | None = None) -> int | None:
    # costs : couts de marche de la tribu (savoirs) ; par defaut MOVE_COST.
    # Sur la terre, la variation de la case (cost_pct).
    idx = world._index(h)
    if idx is None:
        return None
    col, row = idx
    cost = (costs or MOVE_COST).get(world._terrains[row][col])
    if cost is not None:
        return cost * cost_pct(world)[row][col] // 100
    if not water_ok:
        return None
    return INSHORE_MOVE_COST if world.inshore_at(col, row) else None


def river_pct(world: World, c0: int, r0: int, c1: int, r1: int, k: int) -> int:
    """Le courant sur un pas de (c0, r0) a sa voisine (c1, r1) dans la
    direction k (indice de NEIGHBOR_DELTAS) : un pourcentage du cout."""
    flow = world._flow
    if not flow:
        return 100
    width = world.width
    fa = flow[r0 * width + c0]
    fb = flow[r1 * width + c1]
    into = world.rivers[r1 * width + c1]
    if fa and fb:
        diff = (k - (fa - 1)) % 6
        if into and not world.rivers[r0 * width + c0] and diff in (2, 3, 4):
            # De la rive dans la riviere, contre le courant : on la traverse.
            return FORD_BIG_PCT if into >> 3 >= 3 else FORD_PCT
        return RIVER_PCT[diff]
    if into:
        return FORD_BIG_PCT if into >> 3 >= 3 else FORD_PCT
    return 100


def direction(world: World, a: Hex, b: Hex) -> int:
    """L'indice (NEIGHBOR_DELTAS) du pas de a vers sa voisine b, -1 sinon."""
    ia, ib = world._index(a), world._index(b)
    if ia is None or ib is None:
        return -1
    c0, r0 = ia
    q0 = c0 - (r0 - (r0 & 1)) // 2
    for k, (dq, dr) in enumerate(NEIGHBOR_DELTAS):
        nr = r0 + dr
        if nr != ib[1]:
            continue
        nc = q0 + dq + (nr - (nr & 1)) // 2
        if world.wrap_x:
            nc %= world.width
        if nc == ib[0]:
            return k
    return -1


def step_cost(world: World, frm: Hex, to: Hex, water_ok: bool, costs: dict | None = None) -> int | None:
    """Le cout d'un pas de frm a sa voisine to : celui de la case
    (enter_cost_for), et le courant d'une riviere (river_pct)."""
    cost = enter_cost_for(world, to, water_ok, costs)
    if cost is None or not world._flow:
        return cost
    k = direction(world, frm, to)
    if k < 0:
        return cost
    ia, ib = world._index(frm), world._index(to)
    return cost * river_pct(world, ia[0], ia[1], ib[0], ib[1], k) // 100


_SEASON_INDEX = {
    Season.PRINTEMPS: 0,
    Season.ETE: 1,
    Season.AUTOMNE: 2,
    Season.HIVER: 3,
}
_INDEX_SEASON = (
    Season.PRINTEMPS,
    Season.ETE,
    Season.AUTOMNE,
    Season.HIVER,
)
SEASONS_BY_CODE = _INDEX_SEASON


def make_filled_world(
    width: int, height: int, terrain: Terrain, wrap_x: bool = False
) -> World:
    grid = [[terrain for _ in range(width)] for _ in range(height)]
    return World(grid, wrap_x=wrap_x)


def _polar_ice(world: World, col: int, row: int) -> bool:
    if world.height <= 1:
        return False
    if world._terrains[row][col] is Terrain.GLACE:
        return True
    lat = abs((row / (world.height - 1)) * 2.0 - 1.0)
    return lat > 0.80 and world._terrains[row][col] is Terrain.SOMMET


def landmass_grid(world: World) -> list[list[int]]:
    """Le numero de continent de chaque case (0 : eau, calotte) ; la carte
    ne change pas : calcule une fois par monde (partage : ne pas modifier)."""
    cached = getattr(world, "_landmass", None)
    if cached is not None:
        return cached
    width, height = world.width, world.height
    # Les numeros vont aux continents dans l'ordre de leur premiere case
    # (rangee par rangee) : le parcours de chacun ne change pas le resultat.
    # En entiers, sur une grille a plat (2026-12-02 : 2,5 s par partie neuve
    # avec des Hex ; quelques dixiemes ainsi, le meme resultat :
    # tests/test_retour_et_chargement.py).
    # La terre : ni l'eau, ni la calotte (_polar_ice, rangee par rangee).
    land = bytearray(width * height)
    ice = height > 1
    water, glace, sommet = Terrain.EAU, Terrain.GLACE, Terrain.SOMMET
    for row in range(height):
        base = row * width
        polar = ice and abs((row / (height - 1)) * 2.0 - 1.0) > 0.80
        for col, t in enumerate(world._terrains[row]):
            if t is water or (ice and (t is glace or (polar and t is sommet))):
                continue
            land[base + col] = 1
    # Les six voisines d'une case, en (colonne, rangee), selon la parite de
    # sa rangee : les memes que world.neighbors.
    steps = []
    for parity in (0, 1):
        here = offset_to_axial(2, 2 + parity)
        steps.append(tuple(
            (c - 2, r - 2 - parity)
            for c, r in (axial_to_offset(Hex(here.q + dq, here.r + dr)) for dq, dr in NEIGHBOR_DELTAS)
        ))
    wrap = world.wrap_x
    flat = [0] * (width * height)
    next_id = 1
    for start in range(width * height):
        if flat[start] or not land[start]:
            continue
        flat[start] = next_id
        stack = [start]
        while stack:
            at = stack.pop()
            r, c = divmod(at, width)
            for dc, dr in steps[r & 1]:
                nr = r + dr
                if nr < 0 or nr >= height:
                    continue
                nc = c + dc
                if wrap:
                    nc %= width
                elif nc < 0 or nc >= width:
                    continue
                nb = nr * width + nc
                if flat[nb] or not land[nb]:
                    continue
                flat[nb] = next_id
                stack.append(nb)
        next_id += 1
    ids = [flat[row * width:(row + 1) * width] for row in range(height)]
    world._landmass = ids
    return ids


def same_landmass(world: World, a: Hex, b: Hex) -> bool:
    ga = world.canonicalize(a)
    gb = world.canonicalize(b)
    if ga is None or gb is None:
        return False
    grid = landmass_grid(world)
    ca, ra = axial_to_offset(ga)
    cb, rb = axial_to_offset(gb)
    ia, ib = grid[ra][ca], grid[rb][cb]
    return ia > 0 and ia == ib


def spawn_forage(world: World, h: Hex) -> float:
    # Nourriture de printemps dans le rayon de collecte (2), sans epuisement.
    return sum(2.0 * BIOME_INDEX[world.terrain(x)] for x in world.hexes_in_radius(h, 2))


def pick_spawn_hexes(
    world: World,
    count: int,
    prefs: list | None = None,
    min_forage: float | list = 0.0,
) -> list[Hex]:
    """Un depart par tribu. prefs[i] : terrains voulus pour le depart i.
    min_forage : nourriture de printemps minimale autour du depart
    (un nombre, ou un nombre par depart).
    Chaque exigence est relachee si la carte ne permet pas mieux."""
    preferred = (
        Terrain.VALLEE,
        Terrain.PLAINE,
        Terrain.COTE,
        Terrain.STEPPE,
        Terrain.FORET,
    )
    lo = int(world.height * 0.32)
    hi = int(world.height * 0.68)
    candidates: list[Hex] = []
    for row in range(lo, hi):
        for col in range(world.width):
            h = offset_to_axial(col, row)
            if world.terrain(h) in preferred and world.passable(h):
                candidates.append(h)
    if not candidates:
        for row in range(world.height):
            for col in range(world.width):
                h = offset_to_axial(col, row)
                if world.passable(h):
                    candidates.append(h)
    if not candidates:
        return [offset_to_axial(world.width // 2, world.height // 2)] * count
    grid = landmass_grid(world)

    def mass_id(h: Hex) -> int:
        col, row = axial_to_offset(h)
        if row < 0 or row >= world.height or col < 0 or col >= world.width:
            return 0
        return grid[row][col]

    by_mass: dict[int, list[Hex]] = {}
    for h in candidates:
        mid = mass_id(h)
        if mid <= 0:
            continue
        by_mass.setdefault(mid, []).append(h)
    pools = by_mass if by_mass else {1: candidates}
    home = max(pools, key=lambda k: (len(pools[k]) >= 2, len(pools[k])))
    min_sep = max(12, world.width // (count * 2))
    # Le voisin du meme continent part hors de vue (rayon 16) si la carte
    # est assez grande : on le decouvre en explorant.
    mate_sep = max(6, min(min_sep, 24))
    chosen: list[Hex] = []
    forage_cache: dict[Hex, float] = {}

    def fed(h: Hex, need: float) -> bool:
        if need <= 0:
            return True
        if h not in forage_cache:
            forage_cache[h] = spawn_forage(world, h)
        return forage_cache[h] >= need

    def pick(pool: list[Hex], sep: int, want, need: float, spread=True) -> Hex | None:
        step = max(1, len(pool) // 64) if spread else 1
        for scan in (pool[::step], pool):
            for h in scan:
                if h in chosen:
                    continue
                if want and world.terrain(h) not in want:
                    continue
                if not fed(h, need):
                    continue
                if all(world.distance(h, o) >= sep for o in chosen):
                    return h
        return None

    home_pool = pools[home]
    others = [h for h in candidates if mass_id(h) != home] or candidates
    for slot in range(count):
        pool = home_pool if slot < 2 else others
        sep = mate_sep if slot == 1 else min_sep
        want = prefs[slot] if prefs and slot < len(prefs) else None
        need = (
            min_forage[slot] if isinstance(min_forage, list) else min_forage
        )
        found = None
        spread = True
        if slot == 1 and chosen:
            # Le voisin : la case convenable la plus proche au-dela de
            # mate_sep (hors de vue, mais a quelques semaines de marche).
            pool = sorted(pool, key=lambda h: world.distance(h, chosen[0]))
            spread = False
        # Le continent compte plus que la nourriture, la nourriture plus
        # que le biome.
        for p in (pool, candidates):
            for w, food in ((want, need), (None, need), (want, 0.0), (None, 0.0)):
                found = pick(p, sep, w, food, spread if p is pool else True)
                if found is not None:
                    break
            if found is not None:
                break
        if found is None:
            found = pick(candidates, 2, None, 0.0)
        if found is None:
            break
        chosen.append(found)
    guard = 0
    while len(chosen) < count and candidates:
        h = candidates[guard % len(candidates)]
        if h not in chosen:
            chosen.append(h)
        guard += 1
        if guard > len(candidates) * 2:
            chosen.append(candidates[0])
            break
    return chosen[:count]


# Les departs des nouvelles planetes (0.20, sa demande) : chaque peuple, le
# joueur compris, part au hasard (la graine de la partie) sur un continent
# habitable ; un continent est tire selon ses terres qui nourrissent ; deux
# peuples ne partent jamais a moins de SPAWN_SEP cases.
SPAWN_SEP = 40
SPAWN_CONTINENT_MIN = 1500
SPAWN_STEP = 3


def pick_spawn_continents(world: World, count: int, rng, prefs: list | None = None, min_forage: float | list = 0.0) -> list[Hex]:
    """Un depart par peuple, au hasard sur les continents (rng : un
    random.Random de la graine de la partie)."""
    grid = landmass_grid(world)
    lo, hi = int(world.height * 0.15), int(world.height * 0.85)
    good: dict[int, list[Hex]] = {}
    for row in range(lo, hi, SPAWN_STEP):
        line = grid[row]
        terr = world._terrains[row]
        for col in range(row % SPAWN_STEP, world.width, SPAWN_STEP):
            mid = line[col]
            if mid <= 0 or terr[col] not in MOVE_COST or terr[col] in (Terrain.MONTAGNE, Terrain.MARAIS):
                continue
            good.setdefault(mid, []).append(offset_to_axial(col, row))
    floor = SPAWN_CONTINENT_MIN // (SPAWN_STEP * SPAWN_STEP)
    continents = sorted(k for k, v in good.items() if len(v) >= floor) or sorted(good)
    if not continents:
        return pick_spawn_hexes(world, count, prefs, min_forage)
    chosen: list[Hex] = []
    forage: dict[Hex, float] = {}

    def fed(h: Hex, need: float) -> bool:
        if need <= 0:
            return True
        if h not in forage:
            forage[h] = spawn_forage(world, h)
        return forage[h] >= need

    for slot in range(count):
        want = prefs[slot] if prefs and slot < len(prefs) else None
        need = min_forage[slot] if isinstance(min_forage, list) else min_forage
        weights = [len(good[k]) for k in continents]
        order = []
        pool = list(continents)
        w = list(weights)
        while pool:
            pick = rng.choices(range(len(pool)), weights=w)[0]
            order.append(pool.pop(pick))
            w.pop(pick)
        found = None
        # Le continent tire d'abord ; s'il n'a rien qui convienne, le suivant.
        for relax in ((want, need), (None, need), (None, 0.0)):
            for k in order:
                cells = list(good[k])
                rng.shuffle(cells)
                for h in cells:
                    if relax[0] and world.terrain(h) not in relax[0]:
                        continue
                    if any(world.distance(h, o) < SPAWN_SEP for o in chosen):
                        continue
                    if fed(h, relax[1]):
                        found = h
                        break
                if found is not None:
                    break
            if found is not None:
                break
        if found is None:
            break
        chosen.append(found)
    if len(chosen) < count:
        chosen += pick_spawn_hexes(world, count - len(chosen), None, 0.0)
    return chosen[:count]


def save_world(world: World, path: Path, labels: list | None = None, meta: dict | None = None) -> None:
    rows = []
    for row in range(world.height):
        chars = []
        for col in range(world.width):
            t = world._terrains[row][col]
            chars.append(TERRAIN_TO_CHAR[t])
        rows.append("".join(chars))
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "width": world.width,
        "height": world.height,
        "wrap_x": world.wrap_x,
        "rows": rows,
        # Noms de l'atlas precalcules (donnee de carte, comme les biomes).
        "labels": [[lab.name, lab.col, lab.row, lab.kind] for lab in labels or []],
    }
    if world.resources:
        # Ressources du pays : octets compresses (zlib + base64).
        payload["resources"] = {k: _res.encode(v) for k, v in world.resources.items()}
        payload["richness"] = _res.encode(world._rich)
    if world.rivers:
        payload["rivers"] = _res.encode(world.rivers)
        # Les nouvelles planetes portent la variation du cout de marche (sinon
        # 3 s de calcul a chaque lancement) : les memes valeurs que cost_pct.
        payload["cost_pct"] = _res.encode(bytes(v for row in cost_pct(world) for v in row))
    if meta:
        payload["planet"] = meta
    path.write_text(json.dumps(payload), encoding="utf-8")


def load_world(path: Path) -> World:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    grid = []
    for line in data["rows"]:
        grid.append([CHAR_TO_TERRAIN[ch] for ch in line])
    world = World(grid, wrap_x=bool(data.get("wrap_x", False)))
    if data.get("rivers"):
        world.set_rivers(_res.decode(data["rivers"]))
    if data.get("cost_pct"):
        raw = _res.decode(data["cost_pct"])
        w = world.width
        if len(raw) == w * world.height:
            world._cost_pct = [list(raw[r * w:(r + 1) * w]) for r in range(world.height)]
    meta = data.get("planet")
    if isinstance(meta, dict):
        world.planet = str(meta.get("id", ""))
        world.planet_meta = meta
    if isinstance(data.get("resources"), dict):
        layers = {k: _res.decode(v) for k, v in data["resources"].items()}
        rich = _res.decode(data["richness"]) if data.get("richness") else None
        world.set_resources(layers, rich)
    if data.get("labels"):
        world.atlas = [
            AtlasLabel(str(n), float(c), float(r), str(k)) for n, c, r, k in data["labels"]
        ]
    return world


def season_multiplier(terrain: Terrain, season: Season, herd: bool = False) -> float:
    if season is Season.PRINTEMPS:
        base = 1.0
    elif season is Season.ETE:
        base = 1.2
    elif season is Season.AUTOMNE:
        base = 0.9
    else:
        base = 0.35
    if season is Season.HIVER and terrain in (Terrain.COLLINE, Terrain.MONTAGNE):
        return 0.20
    if terrain is Terrain.TOUNDRA:
        # Un ete court et genereux (les rennes, les baies), un hiver de faim.
        return (0.8, 1.45, 0.8, 0.15)[_SEASON_INDEX[season]]
    if terrain is Terrain.JUNGLE:
        # Les tropiques humides : peu de saisons.
        return (1.0, 1.05, 1.0, 0.85)[_SEASON_INDEX[season]]
    if terrain is Terrain.SAVANE:
        # La saison seche (l'hiver des tropiques) amaigrit moins que la neige ;
        # les troupeaux y trouvent leur herbe toute l'annee.
        if herd:
            return (1.3, 1.5, 1.4, 1.2)[_SEASON_INDEX[season]]
        return (1.0, 1.15, 0.9, 0.6)[_SEASON_INDEX[season]]
    if herd and terrain is Terrain.STEPPE:
        if season is Season.PRINTEMPS:
            return 1.35
        if season is Season.ETE:
            return 1.65
        if season is Season.AUTOMNE:
            return 1.50
        if season is Season.HIVER:
            return 1.50
    return base


_FOOD_BASE: dict[tuple[Terrain, Season, bool], tuple[float, float]] = {}
# Un cran de _rich (0..255) en part de nourriture en plus.
_RICH_STEP = (_res.RICH_GAME + _res.RICH_PLANT + _res.RICH_FISH) / 255.0


def food_production(
    world: World,
    h: Hex,
    season: Season,
    herd: bool = False,
    exhaustion: float | None = None,
    bonus=None,
) -> float:
    """Nourriture d'une case par semaine. bonus : tech.Bonuses de la tribu
    qui collecte (savoirs) ; None = jeu de base."""
    idx = world._index(h)
    if idx is None:
        return 0.0
    col, row = idx
    t = world._terrains[row][col]
    exh = world._exhaustion[row][col] if exhaustion is None else exhaustion
    key = (t, season, herd)
    base = _FOOD_BASE.get(key)
    if base is None:
        # Meme ordre d'operations que la formule d'origine : memes flottants.
        base = _FOOD_BASE[key] = (2.0 * BIOME_INDEX[t], season_multiplier(t, season, herd))
    value = base[0] * base[1] * exh
    rich = world._rich
    if rich:
        # Gibier, plantes et poisson du pays (resources.py).
        value *= 1.0 + rich[row * world.width + col] * _RICH_STEP
    if bonus is None:
        return value
    if t is Terrain.EAU:
        # Peche : l'eau pres des rives nourrit un peu (plus la ou il y a du poisson).
        if bonus.water_food and world.inshore_at(col, row):
            fish = 1.0
            layer = world.resources.get("poisson")
            if layer:
                fish = 0.7 + 0.6 * layer[row * world.width + col] / 255.0
            return 2.0 * bonus.water_food * season_multiplier(Terrain.PLAINE, season) * exh * fish
        return value
    mult = bonus.food.get(t)
    if mult is not None:
        value *= mult
    if season is Season.HIVER and t in (Terrain.COLLINE, Terrain.MONTAGNE):
        value *= bonus.winter_hills
    return value


@functools.lru_cache(maxsize=4)
def _winter_weeks_by_row(height: int) -> tuple[int, ...]:
    # Rejoue une annee de propagation (memes regles que apply_season_spread)
    # sur une carte d'une colonne : hiver court a l'equateur, long aux poles.
    world = make_filled_world(1, height, Terrain.PLAINE)
    clock = Clock()
    world.fill_season(clock.season())
    counts = [0] * height
    for week in range(104):
        clock.advance_week()
        target = clock.season()
        if world._aimed_season is not target:
            world.seed_season(target)
        world.spread_season(target)
        if week >= 52:
            for row in range(height):
                if world.hex_season(offset_to_axial(0, row)) is Season.HIVER:
                    counts[row] += 1
    return tuple(counts)


def local_winter_weeks(world: World, h: Hex) -> int:
    placed = world.canonicalize(h)
    if placed is None:
        return 0
    return _winter_weeks_by_row(world.height)[placed.r]
