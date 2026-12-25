"""LA NAPPE D'INFLUENCE (2026-12-22) : ce que la carte montre de l'influence des
peuples, sans case.

Sa demande : « une influence qui ne progresse pas par pseudo-case mais qui
coule et evolue plus fluidement, sans ses semblants de cases ». Avant, chaque
case votait pour un peuple (globe_draw.Planet.sync_zones) : le bord suivait
les cases, et la carte sautait une fois par mois. Ici, la carte garde LA PART
DE CHACUN en chaque releve (world._influence : sur cent personnes d'ici,
combien se tournent vers ce peuple), et la carte graphique (nappe_gl) calcule
la part en chaque pixel :
  part_au_point : la moyenne des parts des releves a moins de REACH rangees
  sur la planete, chacune comptee (1 - (d / REACH)^2)^3 ; la regle (la part au point, influence)
  lit la meme valeur : ce que le dessin montre dedans EST dedans.

LE MOUVEMENT : le monde remplace sa carte une fois par mois ; l'ecran glisse
de l'ancienne a la nouvelle pendant ce mois de jeu (MONTH_WEEKS semaines, au
pas vrai de la vitesse : glisse.week_seconds), s'arrete en pause (advance), et
ne saute pas : ni au chargement, ni quand un peuple disparait (sa part descend
a rien pendant le mois), ni quand une seconde carte arrive avant la fin (elle
part de ce qui est montre).

LE BROUILLARD : sous les yeux, la carte du moment ; ailleurs, ce dont le
joueur se souvient (memory : toutes les parts qu'il a vues) ; jamais vu, rien
(nappe_gl ne compte pas ces releves : la nappe passe sous les nuages).

LES CANAUX : une texture a quatre valeurs par point ; un peuple prend un canal
(CHANNELS au plus), le meme que des peuples lointains, jamais que celui d'un
voisin (deux peuples a moins de deux paves de TILE releves). Un pave dit qui
tient chaque canal. Fait avec numpy, en deux ou trois millisecondes par mois a
l'an 48 ; n'importe pas pygame.
"""

from __future__ import annotations

from itertools import chain

import numpy as np

from src.kora import glisse, look, points
from src.kora.globe import HEX_ROW_SHIFT
from src.kora.influence import PORTEE, SERRE, ZONE_MIN
from src.kora.vision import vision_of

# Jusqu'ou porte un releve, en rangees, dans tous les sens SUR LA PLANETE (une
# colonne se resserre vers les poles, jamais comptee moins de TIGHT rangee).
REACH = PORTEE
TIGHT = SERRE
# Une carte neuve se rejoint en tant de semaines (le mois de la simulation).
MONTH_WEEKS = 4.0
# Une image tres en retard ne fait pas sauter la nappe : au plus tant de
# secondes comptees d'un coup.
STEP_MOST = 0.1
# Les paves (tant de releves de cote : plus que REACH et l'ecart au centre ;
# vers les poles, un releve porte sur plus de colonnes : reach_tiles) et
# les canaux (quatre par etage de la texture).
TILE = 3
CHANNELS = 12
# Une part plus petite que cela ne se dessine pas.
NOTHING = 5e-4
# Un pays se nomme sans son village si on le suit au moins tant quelque part ;
# son milieu se prend a tant de releves de ce lieu.
NAMED, AROUND = 0.3, 6
NAME_REACH = 40     # un pays se mesure jusque la autour de son nom
# Deux pays dont les milieux sont a moins de tant de rangees se voient ensemble
# a l'ecran : leurs couleurs s'ecartent (look._apart).
SIGHT = 45
# Le nombre d'images par seconde de la nappe qui glisse : elle avance d'un
# cheveu par mois ; un peuple qui se retire, lui, va vite.
SLOW_BEAT, FAST_BEAT = 12, 30
_SPAN = 1 << 20   # plus que le plus grand numero de peuple


def colonnes(width: int, height: int, row: float) -> int:
    """De combien de colonnes, de chaque cote, un point de cette rangee lit la
    carte (plus loin vers les poles)."""
    return int(REACH / max(TIGHT, min(points.largeur(width, height, row + d) for d in (-REACH, REACH))) + 0.76) + 1


def part_au_point(cells: dict, x: float, y: float, who: int, width: int, known=None, height: int = 0) -> float:
    """La part d'un peuple en un point (x, y : colonne et rangee de la carte,
    comme points.to_colrow) : le calcul du programme graphique, en Python (les
    essais ; la bulle d'un lieu). known : les releves connus (tous sinon).
    height : les rangees de la carte (une planete : la moitie de ses colonnes)."""
    num = den = 0.0
    wide = max(TIGHT, points.largeur(width, height or width // 2, y))
    for row in range(int(np.ceil(y - REACH)), int(np.floor(y + REACH)) + 1):
        dy = y - row
        half = REACH * REACH - dy * dy
        if half <= 0.0:
            continue
        x0 = x - (HEX_ROW_SHIFT if row & 1 else -HEX_ROW_SHIFT)
        half = half ** 0.5 / wide
        for col in range(int(np.ceil(x0 - half)), int(np.floor(x0 + half)) + 1):
            k = 1.0 - (((x0 - col) * wide) ** 2 + dy * dy) / (REACH * REACH)
            key = (col % width, row)
            if k <= 0.0 or (known is not None and not known(key)):
                continue
            den += k * k * k
            num += k * k * k * (cells.get(key) or {}).get(who, 0.0)
    return num / den if den > 0.0 else 0.0


def read_cells(cells: dict, width: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """La carte du monde {(colonne, rangee): {peuple: part}} en trois tableaux :
    le releve (rangee x largeur + colonne), le peuple, sa part."""
    n = len(cells)
    if not n:
        return np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0, np.float32)
    at = np.fromiter(chain.from_iterable(cells), np.int64, 2 * n).reshape(n, 2)
    counts = np.fromiter(map(len, cells.values()), np.int64, n)
    total = int(counts.sum())
    who = np.fromiter(chain.from_iterable(cells.values()), np.int64, total)
    part = np.fromiter(chain.from_iterable(map(dict.values, cells.values())), np.float32, total)
    return np.repeat(at[:, 1] * width + at[:, 0] % width, counts), who, part


def read_memory(zones: dict, width: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """La memoire du joueur {(colonne, rangee): [peuple, part, peuple, part...]}
    (memory.py), dans les memes tableaux."""
    n = len(zones)
    if not n:
        return np.zeros(0, np.int64), np.zeros(0, np.int64), np.zeros(0, np.float32)
    at = np.fromiter(chain.from_iterable(zones), np.int64, 2 * n).reshape(n, 2)
    counts = np.fromiter(map(len, zones.values()), np.int64, n)
    flat = np.fromiter(chain.from_iterable(zones.values()), np.float64, int(counts.sum()))
    return np.repeat(at[:, 1] * width + at[:, 0] % width, counts // 2), flat[::2].astype(np.int64), flat[1::2].astype(np.float32)


class Nappe:
    """La nappe d'une planete : ce qu'elle montre (a), ce qu'elle rejoint (b),
    le chemin fait (done) ; et les tableaux de la carte graphique, refaits quand
    l'un des deux change (gen)."""

    def __init__(self, width: int, height: int) -> None:
        self.width, self.height = width, height
        self.tiles = (max(1, width // TILE), max(1, height // TILE))   # colonnes, rangees de paves
        # Jusqu'a combien de colonnes un releve de chaque rangee se lit (le
        # point est au plus a 0,75 colonne du centre qui choisit son pave).
        self.far = np.array([REACH / max(TIGHT, min(points.largeur(width, height, r + d) for d in (-REACH, REACH))) + 0.76 for r in range(height)])
        self.gen = 0
        self.key = self.mode = None
        self.goal = None
        # Les parts : (releve x _SPAN + peuple), triees ; ce qui est montre au
        # depart du glissement, ce qu'il rejoint.
        self.at = np.zeros(0, np.int64)
        self.a = self.b = np.zeros(0, np.float32)
        self.known = None
        self.done, self.weeks = 1.0, 1.0
        self.clock = None
        self.steps = 1
        self.tint: dict = {}        # peuple -> sa couleur montree (0 a 1)
        self.channel: dict = {}     # peuple -> son canal
        self.neighbors: frozenset = frozenset()   # les paires de peuples proches
        self.layers = 1
        self.points = np.zeros((0, 10), np.float32)
        self.who = np.zeros((self.tiles[1], self.tiles[0], 4), np.uint16)
        self.colors = np.zeros((2, 1, 4), np.float32)

    # --- ce que le joueur sait -------------------------------------------

    def _goal(self, state, planet, shown) -> tuple[np.ndarray, np.ndarray]:
        """(releve x _SPAN + peuple, part), tries : ce qu'il voit, et la ou il
        ne voit plus, ce dont il se souvient. Les siens, il sait toujours ou ils
        sont (jamais un vieux rond a un campement quitte depuis des annees). Un
        peuple disparu n'y est plus."""
        width = self.width
        cell, who, part = read_cells(state.world._influence, width)
        vis = vision_of(state, state.viewer) if hasattr(state, "povs") else None
        if vis is not None and (vis.zones or vis.sites):
            fog = planet.fog.reshape(-1)
            live = (fog[cell] == 2) | ((fog[cell] == 1) & (who == state.viewer))
            old, old_who, old_part = read_memory(vis.zones, width)
            past = (fog[old] == 1) & (old_who != state.viewer)
            cell = np.concatenate([cell[live], old[past]])
            who = np.concatenate([who[live], old_who[past]])
            part = np.concatenate([part[live], old_part[past]])
        alive = np.zeros(int(who.max()) + 1 if len(who) else 1, dtype=bool)
        for t in state.tribes if shown is None else shown:
            if t < len(alive):
                alive[t] = True
        keep = alive[who] & (part > NOTHING)
        at = cell[keep] * _SPAN + who[keep]
        order = np.argsort(at, kind="stable")
        return at[order], np.minimum(part[keep][order], np.float32(1.0))

    def sync(self, state, planet) -> int:
        """Entre deux semaines : la carte du monde, la vue, la memoire, les
        liens entre pays ou le mode de carte ont-ils change ? Alors la nappe
        glisse vers la nouvelle (d'un coup pour une partie qui s'ouvre ou un
        autre mode de carte)."""
        world = state.world
        vis = vision_of(state, state.viewer) if hasattr(state, "povs") else None
        mode = (planet.realm_on, planet.turn_pick)
        gens = (getattr(world, "_influence_gen", 0), len(world._influence), len(state.tribes))
        key = (gens, mode, None if vis is None else (vis.mem_gen, planet.fog_gen), look.ties_key(state), state.tick_count // 4 if planet.turn_pick else 0)
        if key == self.key:
            return self.gen
        old_key, self.key = self.key, key
        shown = {t for _root, m in look.great_realms(state) for t in m} if planet.realm_on else None
        at, part = goal = self._goal(state, planet, shown)
        snap = old_key is None or mode != self.mode
        self.mode = mode
        known = planet.fog.reshape(-1) > 0
        same = not snap and self.goal is not None and np.array_equal(self.goal[0], at) and np.array_equal(self.goal[1], part)
        if same and not self._new_colors(state, planet):
            self.known = known
            return self.gen
        if snap:
            self.at, self.a, self.b, self.done, self.weeks = at, part, part, 1.0, 1.0
        elif not same:
            left = self.weeks * (1.0 - self.done)
            # Une carte neuve du monde : un mois ; la vue seule qui bouge : ce
            # qui restait du mois (la meme droite), une semaine au moins.
            self.weeks = MONTH_WEEKS if gens != old_key[0] else max(1.0, left)
            self._toward(at, part, known)
        self.goal, self.known = goal, known
        self._pack(state, planet, snap)
        return self.gen

    def _toward(self, at: np.ndarray, part: np.ndarray, known: np.ndarray) -> None:
        """Le glissement repart de ce qui est montre, vers (at, part)."""
        shown = self.a + (self.b - self.a) * np.float32(self.done)
        keys, inv = np.unique(np.concatenate([self.at, at]), return_inverse=True)
        a, b = np.zeros(len(keys), np.float32), np.zeros(len(keys), np.float32)
        a[inv[: len(self.at)]] = shown
        b[inv[len(self.at):]] = part
        if self.known is not None:
            # Un lieu qu'on decouvre : le nuage s'ouvre sur ce qui y est.
            fresh = ~self.known[keys // _SPAN]
            a[fresh] = b[fresh]
        keep = (a > NOTHING) | (b > NOTHING)
        self.at, self.a, self.b, self.done = keys[keep], a[keep], b[keep], 0.0

    def autour(self, col: int, row: int, reach: int = 3) -> dict:
        """Ce que la nappe MONTRE a cet instant autour d'un releve, dans la
        forme de part_au_point : {releve: {peuple: part}} (la bulle d'un lieu)."""
        out: dict = {}
        k = np.float32(self.done)
        side = colonnes(self.width, self.height, row)
        for r in range(max(0, row - reach), min(self.height, row + reach + 1)):
            for c in range(col - side, col + side + 1):
                i = r * self.width + c % self.width
                a, b = np.searchsorted(self.at, (i * _SPAN, (i + 1) * _SPAN))
                if b > a:
                    part = self.a[a:b] + (self.b[a:b] - self.a[a:b]) * k
                    out[c % self.width, r] = dict(zip((self.at[a:b] % _SPAN).tolist(), part.tolist()))
        return out

    def coeurs(self) -> dict:
        """OU ECRIRE LE NOM D'UN PAYS dont on ne connait pas de village :
        {peuple: (colonne, rangee)}, le milieu des terres connues autour de la
        ou on le suit le plus. Garde tant que la nappe rejoint la meme carte."""
        kept = self.__dict__.get("_coeurs")
        if kept is not None and kept[0] is self.goal:
            return kept[1]
        out: dict = {}
        if self.goal is not None and len(self.goal[0]):
            at, part = self.goal
            who, cell = at % _SPAN, at // _SPAN
            for t in np.unique(who).tolist():
                mine = who == t
                c, p = cell[mine], part[mine]
                top = int(np.argmax(p))
                if p[top] < NAMED:
                    continue
                row, col = c // self.width, c % self.width
                half = self.width // 2
                dc, dr = (col - col[top] + half) % self.width - half, row - row[top]
                near = (np.abs(dc) <= AROUND) & (np.abs(dr) <= AROUND)
                w = p[near]
                out[t] = (float(col[top] + (dc[near] * w).sum() / w.sum()) % self.width, float(row[top] + (dr[near] * w).sum() / w.sum()))
        self._coeurs = (self.goal, out)
        return out

    # --- les couleurs ------------------------------------------------------

    def etendue(self, t: int, col: int, row: int) -> tuple | None:
        """Jusqu'ou va le pays de ce peuple autour d'un lieu, dans les quatre
        directions : (premiere rangee, derniere, premiere colonne, derniere) ;
        None si ce lieu n'est pas a lui. Gardee avec la carte du mois."""
        kept = self.__dict__.get("_etendues")
        if kept is None or kept[0] is not self.goal:
            kept = self._etendues = (self.goal, {}, {})
        _goal, cells, seen = kept
        if (t, col, row) in seen:
            return seen[t, col, row]
        if self.goal is None:
            return None
        if t not in cells:
            at, part = self.goal
            cells[t] = set((at[(at % _SPAN == t) & (part >= ZONE_MIN)] // _SPAN).tolist())
        mine, w = cells[t], self.width

        def walk(dc: int, dr: int) -> int:
            n = 0
            while n < NAME_REACH and (row + (n + 1) * dr) * w + (col + (n + 1) * dc) % w in mine:
                n += 1
            return n

        out = None
        if row * w + col % w in mine:
            out = row - walk(0, -1), row + walk(0, 1), col - walk(-1, 0), col + walk(1, 0)
        seen[t, col, row] = out
        return out

    def _color(self, state, planet, t: int):
        """La couleur d'un peuple sur ce mode de carte (0 a 1), ou None : il
        n'existe plus (il garde la sienne le temps de se retirer)."""
        if t not in state.tribes:
            return None
        c = look.turning_color(state, t, planet.turn_pick) if planet.turn_pick else look.country_color(state, t)
        return tuple(v / 255.0 for v in c)

    def _new_colors(self, state, planet) -> bool:
        return any(self._color(state, planet, t) not in (None, c) for t, c in self.tint.items())

    # --- pour la carte graphique -------------------------------------------

    def _pack(self, state, planet, snap: bool) -> None:
        """Les tableaux de nappe_gl : un point par releve (sa colonne, sa
        rangee, puis par etage ses quatre parts d'avant et d'apres), qui tient
        chaque canal de chaque pave, les couleurs d'avant et d'apres."""
        width, (tw, th) = self.width, self.tiles
        cell, who = self.at // _SPAN, self.at % _SPAN
        names, g = np.unique(who, return_inverse=True)
        n = len(names)
        row, col = cell // width, cell % width
        # Les paves que touche chaque peuple, et leurs voisins.
        tile = np.minimum(row // TILE, th - 1) * tw + np.minimum(col // TILE, tw - 1)
        held = np.unique(tile * max(1, n) + g)
        ty, tx, tg = held // max(1, n) // tw, held // max(1, n) % tw, held % max(1, n)
        near = []
        for dy in (-1, 0, 1):
            ok = (ty + dy >= 0) & (ty + dy < th)
            for dx in (-1, 0, 1):
                near.append((((ty + dy) * tw + (tx + dx) % tw) * max(1, n) + tg)[ok])
        # Vers les poles, un releve se lit plus loin que le pave d'a cote.
        far = self.far[row]
        for d in range(2, 2 + int(far.max(initial=0.0) // TILE)):
            for side, ok in ((-d, col - far < (col // TILE - d + 1) * TILE), (d, col + far >= (col // TILE + d) * TILE)):
                ty, tx, tg = np.minimum(row[ok] // TILE, th - 1), (col[ok] // TILE + side) % tw, g[ok]
                near += [(np.clip(ty + dy, 0, th - 1) * tw + tx) * max(1, n) + tg for dy in (-1, 0, 1)]
        near = np.unique(np.concatenate(near))
        nt, ng = near // max(1, n), near % max(1, n)
        pairs = []
        for k in range(1, len(near)):
            same = nt[k:] == nt[:-k]
            if not same.any():
                break
            pairs.append(np.unique(ng[:-k][same] * n + ng[k:][same]))
        pairs = np.unique(np.concatenate(pairs)) if pairs else np.zeros(0, np.int64)
        apart = list(zip((pairs // max(1, n)).tolist(), (pairs % max(1, n)).tolist()))
        ids = names.tolist()
        channel = self._channels(ids, np.bincount(g, minlength=n).tolist(), apart)
        self.channel = {t: c for t, c in zip(ids, channel) if c >= 0}
        self.neighbors = frozenset((ids[i], ids[j]) for i, j in apart)
        look.note_neighbors(state, self.neighbors, self._ensemble(ids, g, row, col))
        ch = np.array(channel or [0], dtype=np.int64)
        self.layers = layers = int(max(0, ch.max())) // 4 + 1
        # Un point par releve.
        cells, inv = np.unique(cell, return_inverse=True)
        points = np.zeros((len(cells), 2 + 8 * layers), np.float32)
        points[:, 0], points[:, 1] = cells % width, cells // width
        c = ch[g] if n else np.zeros(0, np.int64)
        ok = c >= 0
        slot = 2 + 8 * (c[ok] // 4) + c[ok] % 4
        points[inv[ok], slot] = self.a[ok]
        points[inv[ok], slot + 4] = self.b[ok]
        self.points = points
        # Qui tient chaque canal (0 : personne ; sinon la rangee de sa couleur).
        grid = np.zeros((th * layers, tw, 4), np.uint16)
        c = ch[ng] if n else np.zeros(0, np.int64)
        ok = c >= 0
        grid[nt[ok] // tw + th * (c[ok] // 4), nt[ok] % tw, c[ok] % 4] = ng[ok] + 1
        self.who = grid
        # Les couleurs, et le pays de chacun (la carte des suzerains : une
        # frontiere autour du pays, pas autour de chacun de ses peuples).
        colors = np.zeros((2, n + 1, 4), np.float32)
        tint = {}
        for i, t in enumerate(ids):
            old = self.tint.get(t)
            new = self._color(state, planet, t) or old or (0.6, 0.6, 0.6)
            land = look.realm_of(state, t) if planet.realm_on else t
            colors[0, i + 1] = (*(new if snap or old is None else old), land)
            colors[1, i + 1] = (*new, land)
            tint[t] = new
        self.tint, self.colors = tint, colors
        fast = len(self.a) and float(np.abs(self.b - self.a).max()) > 0.06
        self.steps = max(1, int(self.weeks * (FAST_BEAT if fast else SLOW_BEAT)))
        self.gen += 1

    def _ensemble(self, ids: list, g, row, col) -> frozenset:
        """Les pays qu'on voit ensemble a l'ecran (leurs milieux a moins de
        SIGHT rangees), qu'ils se touchent ou non : (peuple, peuple)."""
        n = len(ids)
        if n < 2:
            return frozenset()
        count = np.bincount(g, minlength=n)
        turn = col * (2.0 * np.pi / self.width)     # (la planete est ronde)
        lon = np.arctan2(np.bincount(g, np.sin(turn), n), np.bincount(g, np.cos(turn), n))
        lat = (0.5 - (np.bincount(g, row, n) / count + 0.5) / self.height) * np.pi
        at = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], axis=1)
        a, b = np.nonzero(np.triu(at @ at.T > np.cos(SIGHT * np.pi / self.height), 1))
        return frozenset((ids[i], ids[j]) for i, j in zip(a.tolist(), b.tolist()))

    def _channels(self, ids: list, size: list, apart: list) -> list:
        """Un canal par peuple, jamais celui d'un voisin ; chacun garde le sien
        tant qu'il le peut. Plus de place (jamais vu) : le plus petit n'est pas
        dessine (-1)."""
        near: list = [[] for _ in ids]
        for i, j in apart:
            near[i].append(j)
            near[j].append(i)
        out = [-1] * len(ids)
        for i in sorted(range(len(ids)), key=lambda i: (ids[i] not in self.channel, -size[i], ids[i])):
            taken = {out[j] for j in near[i]}
            was = self.channel.get(ids[i], -1)
            if was >= 0 and was not in taken:
                out[i] = was
            else:
                out[i] = next((c for c in range(CHANNELS) if c not in taken), -1)
        return out

    # --- le glissement -----------------------------------------------------

    def advance(self, state, now: float | None = None) -> None:
        """A chaque image : la nappe avance au pas de la vitesse, et s'arrete
        quand le temps s'arrete."""
        now = glisse._clock() if now is None else now
        last, self.clock = self.clock, now
        if last is None or self.done >= 1.0 or state.clock.paused:
            return
        self.done = min(1.0, self.done + min(STEP_MOST, max(0.0, now - last)) / max(1e-6, self.weeks * glisse.week_seconds(state)))

    def beat(self) -> tuple:
        """Ce qui change quand la nappe a assez bouge pour redessiner."""
        return self.gen, int(self.done * self.steps) if self.done < 1.0 else -1
