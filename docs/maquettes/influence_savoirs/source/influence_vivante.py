"""L'INFLUENCE VIVANTE : un essai a cote du jeu (rien n'est change dans src/kora).

L'idee : LA FLAQUE. Des gens apportent de l'influence la ou ils vivent ; elle coule de
case en case, chaque mois, vite sur les sols faciles et le long des chemins, mal a travers
un fleuve ou une montagne ; et chaque case tenue coute un peu chaque mois. La zone grandit
donc jusqu'a ce que son cout egale ce que les gens apportent, et recule depuis le bord des
qu'ils apportent moins.

Pur Python (pas de numpy), sans hasard : des dictionnaires case -> poids, un par peuple.
Quatre morceaux que l'on allume chacun a part : pas (les sentiers), pays (les foyers se
tournent vers un peuple), rencontre (deux peuples au meme endroit se poussent), et la
perte : "case" (la flaque), "part" (chaque case perd une part fixe de ce qu'elle a),
"fisher" (l'influence nourrit l'influence, comme le neolithique de Fisher).
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

from src.kora import chiefdom, diplo, familles, goods, guerre, places, points, sites, tech
from src.kora.types import Terrain as T
from src.kora.world import NEIGHBOR_DELTAS, cost_pct

# --- le sol : comme l'influence y passe (la plaine : 1), et ce que coute une case
AISE = {T.VALLEE: 2.0, T.PLAINE: 1.0, T.COTE: 1.0, T.SAVANE: 0.9, T.STEPPE: 0.8, T.TOUNDRA: 0.5, T.FORET: 0.32, T.COLLINE: 0.35,
        T.MARAIS: 0.25, T.JUNGLE: 0.22, T.DESERT: 0.25, T.MONTAGNE: 0.07, T.SOMMET: 0.02, T.GLACE: 0.02, T.EAU: 0.07}
TENIR = {T.VALLEE: 0.9, T.FORET: 1.1, T.COLLINE: 1.1, T.MARAIS: 1.2, T.JUNGLE: 1.3, T.DESERT: 1.3, T.MONTAGNE: 1.5, T.SOMMET: 2.0, T.GLACE: 2.0}
# Un meme sol n'est pas egal partout : la variation de la marche (world.cost_pct, 90 a 112), appuyee.
GRAIN = 3.5
# Traverser un ruisseau, une riviere, un fleuve (un pas qui entre dans l'eau ou en sort).
GUE = (1.0, 0.6, 0.2, 0.06)
AVAL = 1.25
K = 0.080            # la part du poids d'une case de plaine qui passe a chaque voisine en un mois
K_MAX = 0.160        # jamais plus (six voisines : 0,96 au plus, le calcul reste stable)
SENTIER = 0.090      # ce qu'un sentier bien marque ajoute au passage
PASSANTS = 1.1       # ce que ceux qui passent sur un sentier bien marque apportent, a chaque case
# --- ce que les gens apportent (en cases tenues)
VILLAGE = 6.5        # un village : 6,5 fois la racine de ses gens (quatre fois plus de gens, deux fois plus de pays)
LIEU = 40            # et le lieu lui-meme compte comme quarante personnes de plus
CHASSEUR = 0.70      # un clan qui marche : chacun bat son bout de pays
CAMP = 5.0
PORTEE = 0.05        # par lieue de rayon des savoirs d'aujourd'hui, au-dela de 2
PIERRE = 1.10        # la Pierre dressee
FUITE = 1.0          # la faim : on se detourne de qui ne nourrit plus (chaque case coute jusqu a deux fois plus)
# --- la rencontre : la case coute plus cher a deux
POUSSE = {"guerre": 6.0, "etranger": 2.0, "allie": 0.5, "pays": 0.0}
PLANCHER = 0.5       # la faim ne fait jamais descendre sous la moitie de ce que ces gens, nourris, tiendraient
PERSONNE = 30.0      # le poids de ceux qui ne suivent personne : part = poids / (PERSONNE + tous les poids)
# --- les sentiers
EFFACE = 0.970       # par mois : la moitie en deux ans
# --- les gens du pays
FOYER = 0.85         # une personne d'un foyer tournee vers vous compte comme un chasseur
OREILLE = 14.0       # la distance ou un peuple se fait connaitre d'un foyer
LENT = 1 / 30.0      # par mois : un foyer se tourne en deux ou trois ans
VITE = 1 / 10.0      # et se detourne plus vite


@dataclass
class Regle:
    nom: str
    pas: bool = False
    pays: bool = False
    rencontre: bool = False
    perte: str = "case"
    k: float = K


class Vivante:
    def __init__(self, world, regle: Regle):
        self.w, self.r = world, regle
        self.W, self.H = world.width, world.height
        self.P: dict[int, dict[int, float]] = {}
        self.trace: dict[int, float] = {}
        self.pas: dict[int, dict[int, float]] = {}   # les pas de chaque peuple
        self.foyer: list[dict[int, float]] = []
        self.parente: list[dict[int, float]] = []
        self._l: dict[int, tuple] = {}
        self._tenir: dict[int, float] = {}
        self._pos: dict[int, int] = {}
        self._pres: dict[int, list] = {}
        self._ways: dict = {}
        self._kin, self._kin_at = [], -1
        self.pct = cost_pct(world)
        self.detail = False       # le bilan de chaque peuple (pour la fiche)
        self.bilan: dict[int, dict] = {}

    # --- le sol -------------------------------------------------------------------------

    def idx(self, h) -> int:
        c, r = self.w._index(h)
        return r * self.W + c

    def liens(self, i: int) -> tuple:
        got = self._l.get(i)
        if got is not None:
            return got
        w, W = self.w, self.W
        row, col = divmod(i, W)
        q = col - (row - (row & 1)) // 2
        terr, riv, flow = w._terrains, w.rivers, w._flow
        a = AISE.get(terr[row][col], 0.3) * (100.0 / self.pct[row][col]) ** GRAIN
        ra = riv[i] >> 3 if riv else 0
        fa = flow[i] if flow else 0
        out = []
        for k, (dq, dr) in enumerate(NEIGHBOR_DELTAS):
            nr = row + dr
            if nr < 0 or nr >= self.H:
                continue
            nc = q + dq + (nr - (nr & 1)) // 2
            if w.wrap_x:
                nc %= W
            elif nc < 0 or nc >= W:
                continue
            j = nr * W + nc
            b = AISE.get(terr[nr][nc], 0.3) * (100.0 / self.pct[nr][nc]) ** GRAIN
            v = self.r.k * math.sqrt(a * b)
            rb = riv[j] >> 3 if riv else 0
            if (ra == 0) != (rb == 0):
                v *= GUE[max(ra, rb)]
            elif fa and flow[j]:
                turn = (k - (fa - 1)) % 6
                if turn in (0, 1, 5):
                    v *= AVAL
            out.append((j, min(K_MAX, v)))
        got = self._l[i] = tuple(out)
        return got

    def tenir(self, i: int) -> float:
        got = self._tenir.get(i)
        if got is None:
            row, col = divmod(i, self.W)
            got = self._tenir[i] = TENIR.get(self.w._terrains[row][col], 1.0)
        return got

    def chemin(self, a: int, b: int, most: int = 4000) -> list:
        """Le chemin de a a b par le sol le plus aise, et par les sentiers deja faits."""
        if a == b:
            return [a]
        W, tr = self.W, self.trace
        rb, cb = divmod(b, W)

        def loin(i):
            r, c = divmod(i, W)
            dc = abs(c - cb)
            return max(abs(r - rb), min(dc, W - dc)) * 0.5

        best, frm, heap, n = {a: 0.0}, {}, [(loin(a), a)], 0
        base = self.r.k
        while heap:
            _f, i = heapq.heappop(heap)
            if i == b:
                out = [b]
                while out[-1] != a:
                    out.append(frm[out[-1]])
                return out[::-1]
            n += 1
            if n > most:
                break
            for j, k in self.liens(i):
                c = best[i] + math.sqrt(base / k) / (1.0 + 1.5 * tr.get(j, 0.0))
                if c < best.get(j, 1e9):
                    best[j], frm[j] = c, i
                    heapq.heappush(heap, (c + loin(j) * 1.3, j))
        return []

    # --- la semaine : ou sont les gens ----------------------------------------------------

    def semaine(self, state) -> None:
        for bid, b in sorted(state.bands.items()):
            if b.population <= 0:
                continue
            i = self.idx(b.position)
            self._pres.setdefault(bid, []).append(i)
            was = self._pos.get(bid)
            self._pos[bid] = i
            if self.r.pas and was is not None and was != i:
                self.fouler(self.chemin(was, i, 1500), 0.22 * min(1.5, b.population / 40.0), b.tribe_id)

    def fouler(self, cells, amount: float, *tribes) -> None:
        for tr in [self.trace] + [self.pas.setdefault(t, {}) for t in tribes]:
            for i in cells:
                tr[i] = min(1.0, tr.get(i, 0.0) + amount)

    # --- ce que chacun apporte ------------------------------------------------------------

    def nourri(self, state, b) -> tuple[float, str]:
        if b.famine_in_period or state.tick_count - b.famine_tick < 8:
            return PLANCHER, "la faim"
        camp = sites.camp_at(state, b)
        weeks = (b.stock + (camp.store if camp is not None else 0.0)) / max(1, b.population)
        if weeks < 4:
            return 0.65, "peu de vivres"
        return 1.0, "nourris"

    def sources(self, state) -> dict:
        out: dict[int, dict[int, float]] = {}
        self.compte: dict[int, list] = {}
        faim: dict[int, list] = {}
        plein: dict[int, float] = {}   # ce que tous, nourris, tiendraient
        for bid, b in sorted(state.bands.items()):
            spots = self._pres.get(bid)
            if b.population <= 0 or not spots or b.kind == "armee":
                continue
            t = state.tribes.get(b.tribe_id)
            if t is None:
                continue
            fed, why = self.nourri(state, b)
            f = faim.setdefault(b.tribe_id, [0, 0])
            f[0] += b.population * (why == "la faim")
            f[1] += b.population
            site = places.site_of(state, b) if b.village else None
            if site is not None:
                s = VILLAGE * math.sqrt(b.population + LIEU) * fed
                if places.has(site, "pierre"):
                    s *= PIERRE
            else:
                s = CHASSEUR * b.population * fed
                if sites.camp_at(state, b) is not None:
                    s += CAMP
            s *= 1.0 + PORTEE * (tech.bonuses(t).influence_radius - 2)
            plein[b.tribe_id] = plein.get(b.tribe_id, 0.0) + s / fed
            self.compte.setdefault(b.tribe_id, []).append((bid, b.population, bool(site), round(s, 1), why))
            here = out.setdefault(b.tribe_id, {})
            for i in spots:
                here[i] = here.get(i, 0.0) + s / len(spots)
        self._pres = {}
        # On se detourne tant que la zone depasse le plancher ; dessous, plus personne ne part.
        self.dur = {t: 1.0 + FUITE * a / n for t, (a, n) in faim.items() if a and len(self.P.get(t, ())) > PLANCHER * plein.get(t, 0.0)}
        return out

    # --- les sentiers -----------------------------------------------------------------------

    def sentiers(self, state) -> None:
        tr = self.trace
        self.trace = tr = {i: v * EFFACE for i, v in tr.items() if v * EFFACE > 0.03}
        self.pas = {t: {i: v * EFFACE for i, v in p.items() if v * EFFACE > 0.03} for t, p in self.pas.items() if t in state.tribes}
        pairs = []
        par: dict[int, list] = {}
        for bid, b in sorted(state.bands.items()):
            if b.population > 0 and b.kind != "armee":
                par.setdefault(b.tribe_id, []).append(b)
        # Le village et ses clans : on va et vient (visites, vivres, mariages).
        for tid, bs in sorted(par.items()):
            homes = [b for b in bs if b.village]
            for h in homes:
                for b in bs:
                    if b is not h and (not b.village or b.id > h.id) and self.w.distance(h.position, b.position) <= 24:
                        pairs.append((self.idx(h.position), self.idx(b.position), 0.05, tid, tid))
        # Les villages d'un meme pays (un suzerain, une confederation) se visitent :
        # la liste se refait une fois par an.
        if state.tick_count >= self._kin_at:
            self._kin_at = state.tick_count + 52
            homes = [b for bs in par.values() for b in bs if b.village]
            self._kin = [
                (self.idx(a.position), self.idx(b.position), 0.035, a.tribe_id, b.tribe_id)
                for n, a in enumerate(homes)
                for b in homes[n + 1:]
                if a.tribe_id != b.tribe_id and self.w.distance(a.position, b.position) <= 26 and self._lien_peuples(state, a.tribe_id, b.tribe_id) == 0.0
            ]
        pairs.extend(self._kin)
        for r in goods.all_routes(state):
            if r.paid > 0:
                ends = goods.trade_ends(state, r.exporter, r.importer)
                if ends is not None and self.w.distance(*ends) <= 60:
                    pairs.append((self.idx(ends[0]), self.idx(ends[1]), 0.06, r.exporter, r.importer))
        for a, b, amount, t, u in pairs:
            key = (a, b)
            got = self._ways.get(key)
            if got is None or got[0] <= state.tick_count:
                # Refait tous les deux ans : on prend le sentier que d'autres ont ouvert.
                got = self._ways[key] = (state.tick_count + 104, self.chemin(a, b, 2500))
            self.fouler(got[1], amount, *{t, u})

    # --- les gens du pays -------------------------------------------------------------------

    def foyers(self, state, src: dict) -> None:
        """Chaque foyer se tourne peu a peu vers les peuples qui le cotoient, et leur sert
        alors de relais : ses gens parlent d'eux chez lui."""
        res = state.familles
        if res is None or not res.lieux:
            return
        n = len(res.lieux)
        while len(self.foyer) < n:
            self.foyer.append({})
            self.parente.append({})
        index = familles._index(state)
        war = familles.at_war(state)
        tire = [dict() for _ in range(n)]
        for bid, b in sorted(state.bands.items()):
            if b.population <= 0 or b.kind == "armee":
                continue
            pt = points.point_of(state.world, b)
            fed, _w = self.nourri(state, b)
            if b.tribe_id in war:
                fed *= 0.5
            for k in index.near(pt):
                d = points.length(state.world, pt, res.lieux[k][:2]) / (2 * points.FINE)
                v = b.population * fed * math.exp(-d / OREILLE)
                if v > 0.5:
                    tire[k][b.tribe_id] = tire[k].get(b.tribe_id, 0.0) + v
        self.tire = tire
        for k in range(n):
            o, kin = self.foyer[k], self.parente[k]
            for t in list(kin):
                kin[t] *= 0.99
                if kin[t] < 0.3 or t not in state.tribes:
                    del kin[t]
            pull = tire[k]
            for t, v in kin.items():
                pull[t] = pull.get(t, 0.0) + 2.0 * v
            total = 40.0 + sum(pull.values())
            for t in set(o) | set(pull):
                goal = pull.get(t, 0.0) / total if t in state.tribes else 0.0
                now = o.get(t, 0.0)
                now += (goal - now) * (LENT if goal > now else VITE)
                if now > 0.01:
                    o[t] = now
                else:
                    o.pop(t, None)
            c, r = points.to_colrow(*res.lieux[k][:2])
            i = min(self.H - 1, max(0, int(round(r)))) * self.W + int(round(c)) % self.W
            for t, v in o.items():
                if v >= 0.15 and res.gens[k] > 0:
                    s = FOYER * res.gens[k] * v
                    here = src.setdefault(t, {})
                    here[i] = here.get(i, 0.0) + s

    # --- le mois ------------------------------------------------------------------------------

    def _peuples(self, state) -> None:
        """Le mois commence : qui est du meme pays, en guerre, allie ou en commerce (une passe)."""
        self._root = {t: chiefdom.top_lord(state, t) for t in state.tribes}
        self._rel = rel = {}
        for (a, b), pacts in diplo.of(state).pacts.items():
            kinds = {p.kind for p in pacts}
            if guerre.WAR in kinds:
                rel[a, b] = rel[b, a] = POUSSE["guerre"]
            elif "alliance" in kinds or "commerce" in kinds:
                rel[a, b] = rel[b, a] = POUSSE["allie"]

    def _lien_peuples(self, state, a: int, b: int) -> float:
        if self._root.get(a, a) == self._root.get(b, b):
            got = POUSSE["pays"]
        else:
            got = self._rel.get((a, b), POUSSE["etranger"])
        self._rel[a, b] = self._rel[b, a] = got
        return got

    def mois(self, state) -> None:
        r, tr = self.r, self.trace
        if r.pas or r.rencontre:
            self._peuples(state)
        else:
            self._rel, self._root = {}, {}
        if r.pas:
            self.sentiers(state)
            tr = self.trace
        src = self.sources(state)
        parts = {t: {"gens": sum(x.values())} for t, x in src.items()} if self.detail else None
        if r.pas:
            # Ceux qui passent parlent d'eux en chemin.
            for t, p in sorted(self.pas.items()):
                if t in state.tribes:
                    here = src.setdefault(t, {})
                    for i, v in p.items():
                        here[i] = here.get(i, 0.0) + PASSANTS * v
        if parts is not None:
            for t, x in src.items():
                p = parts.setdefault(t, {"gens": 0.0})
                p["sentiers"] = sum(x.values()) - p["gens"]
        if r.pays:
            self.foyers(state, src)
        if parts is not None:
            for t, x in src.items():
                p = parts.setdefault(t, {"gens": 0.0})
                p.setdefault("sentiers", 0.0)
                p["foyers"] = sum(x.values()) - p["gens"] - p["sentiers"]
            self.bilan = parts
        P = self.P
        multi: dict[int, list] = {}
        if r.rencontre:
            seen: dict[int, int] = {}
            for t in sorted(P):
                for i in P[t]:
                    a = seen.get(i)
                    if a is None:
                        seen[i] = t
                    else:
                        got = multi.get(i)
                        if got is None:
                            got = multi[i] = [(a, P[a][i])]
                        got.append((t, P[t][i]))
        # Le passage en plus le long des sentiers (entre deux cases foulees).
        plus = {}
        if r.pas:
            for i, v in tr.items():
                row = []
                for j, k in self.liens(i):
                    u = tr.get(j)
                    if u is not None:
                        d = min(SENTIER * min(u, v), K_MAX - k)
                        if d > 0:
                            row.append((j, d))
                if row:
                    plus[i] = row
        liens, tenir, new_P, rel = self._l, self._tenir, {}, self._rel
        for t in sorted(set(P) | set(src)):
            if t not in state.tribes:
                # Un peuple disparu n'apporte plus rien : sa trace s'use comme les autres.
                pass
            old, new = P.get(t, {}), {}
            get = new.get
            for i, v in old.items():
                links = liens.get(i) or self.liens(i)
                rest = v
                for j, k in links:
                    f = v * k
                    rest -= f
                    new[j] = get(j, 0.0) + f
                if i in plus:
                    for j, k in plus[i]:
                        f = v * k
                        rest -= f
                        new[j] = get(j, 0.0) + f
                new[i] = get(i, 0.0) + rest
            for i, s in src.get(t, {}).items():
                new[i] = get(i, 0.0) + s
            out, dur = {}, self.dur.get(t, 1.0)
            if r.perte == "case":
                for i, v in new.items():
                    c = (tenir.get(i) or self.tenir(i)) * dur
                    if i in tr:
                        c *= 1.0 - 0.4 * tr[i]
                    if i in multi:
                        tot = v
                        push = 0.0
                        for u, x in multi[i]:
                            if u != t:
                                tot += x
                                push += (rel[t, u] if (t, u) in rel else self._lien_peuples(state, t, u)) * x
                        c *= 1.0 + push / tot
                    v -= c
                    if v > 0.0:
                        out[i] = v
                    if parts is not None and t in parts:
                        p = parts[t]
                        if i in old:
                            base = (tenir.get(i) or self.tenir(i)) * (1.0 - 0.4 * tr.get(i, 0.0))
                            p["terres"] = p.get("terres", 0.0) + base
                            p["voisins"] = p.get("voisins", 0.0) + c - base
                        else:
                            p["bord"] = p.get("bord", 0.0) + min(c, v + c)
                        p["net"] = p.get("net", 0.0) + max(0.0, v) - old.get(i, 0.0)
            elif r.perte == "part":
                for i, v in new.items():
                    v *= 0.975
                    if v > 0.05:
                        out[i] = v
            else:
                # Fisher : la part grandit d'elle-meme jusqu'au plein (poids 100), sans source.
                for i, v in new.items():
                    v += 0.06 * v * (1.0 - v / 100.0)
                    if v > 0.05:
                        out[i] = min(v, 400.0)
            if out:
                new_P[t] = out
        self.P = new_P

    # --- ce que le jeu lit ---------------------------------------------------------------------

    def carte(self) -> dict:
        """{(col, row): {peuple: part}} : la forme de world._influence. Une part = combien, sur
        cent personnes d'ici, se tournent vers ce peuple."""
        W, cells = self.W, {}
        if self.r.rencontre:
            tot: dict[int, float] = {}
            for p in self.P.values():
                for i, v in p.items():
                    tot[i] = tot.get(i, PERSONNE) + v
        for t in sorted(self.P):
            for i, v in self.P[t].items():
                s = v / (tot[i] if self.r.rencontre else PERSONNE + v)
                if s >= 0.02:
                    key = (i % W, i // W)
                    cell = cells.get(key)
                    if cell is None:
                        cell = cells[key] = {}
                    cell[t] = s
        return cells

    def depart(self, influence: dict) -> None:
        """Partir de la carte du jeu : la part d'aujourd'hui, en poids."""
        for (c, r), cell in influence.items():
            for t, s in cell.items():
                if s >= 0.12:
                    x = min(0.72, s * 0.8)
                    self.P.setdefault(t, {})[r * self.W + c] = PERSONNE * x / (1.0 - x)
