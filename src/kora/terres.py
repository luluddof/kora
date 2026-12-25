"""LES TERRES D'UN PAYS, COMPTEES : combien il en tient, ou il en gagne et en
perd, et pourquoi (la ligne « Votre pays », sa bulle, le Journal).

Un testeur a trouve que l'ecran se trompait (2026-12-22) : le nombre n'etait
pas la surface dans le bord dessine, la fleche comparait a une date qui
changeait, la cause sortait des comptes internes. Ici, tout se lit sur la
carte du mois (world._influence), la ou le joueur regarde :

  LA SURFACE (_zone) : les terres DANS LE BORD : la part au point
    passe ZONE_MIN et celle de tous les autres (influence.parts_au_point, le
    calcul du dessin). La valeur se lit au centre des lieux ; entre trois
    centres voisins, le bord est un trait droit (deux fois plus fin pour un
    peuple de joueur) : la surface ne saute pas. L'eau ne compte pas (le
    dessin n'y peint rien). A 3 % pres.
  LES MOUVEMENTS, pour un peuple de joueur : chaque mois, la terre gagnee ou
    perdue en chaque lieu est mise au compte de ce qu'on y voit (_mouvements) :
      "avance", "recule"  un voisin y tient plus (moins) qu'hier ;
      "quitte"            quelqu'un y vivait, il n'y vit plus (state.foyers) ;
      "parti"             un clan d'ici est devenu ce voisin ;
      "faim"              les gens les plus proches ont faim ;
      "front"             un voisin y est aussi, sans y gagner ;
      "foyer"             le clan ou le village le plus proche.
  LE BILAN (bilan) : la surface A CET INSTANT et ce qu'elle a change en une
    saison (SAISON) : toujours la meme duree. L'ecran met un mois a rejoindre
    la carte du mois (nappe : GLISSE semaines) ; le nombre glisse avec lui.

CE QUI EST GARDE (la partie, sauvee) : state.suivi, {peuple: [mois]}, le plus
recent d'abord : [semaine, surface, [[genre, qui, lieues carrees]]] pour un
peuple de joueur ; [semaine, taille] pour les autres (le compte de la regle, a
gros traits : il ne dit que s'ils grandissent ; leur surface se compte quand
on la regarde : surface). state.foyers, {peuple: [foyer]} : ou
chaque bande vit ou a vecu (FOYER_*). Tout se remplace, rien ne se modifie sur
place (sim.snapshot). Appele par influence._publier_steps, chaque mois."""

from __future__ import annotations

from types import SimpleNamespace

from src.kora import influence, places, points
from src.kora.gamestate import humans
from src.kora.points import FINE
from src.kora.types import Terrain
from src.kora.world import offset_to_axial

# L'ecran rejoint la carte du mois en tant de semaines (nappe.MONTH_WEEKS).
GLISSE = 4
# La fleche compare a une saison plus tot ; le Journal, a un an.
SAISON = 13
AN = 52
# Les mois gardes : un an, le glissement et un peu.
MOIS_GARDES = 16
# Un lieu ou un voisin tient au moins cette part est « a la frontiere ».
VOISIN = 0.05
# Un foyer : a moins de tant de lieues, c'est le meme ; vecu moins de tant de
# semaines, il ne laisse pas de souvenir ; oublie apres tant de semaines.
FOYER_LARGE = 2 * FINE
FOYER_COURT = 8
FOYER_OUBLI = 156
FOYER_MOIS = 14
# Un foyer est une liste (elle se sauve telle quelle) ; GENS, NOURRIS, CHAMPS :
# ses habitants, sur cent ce que la faim leur laisse apporter
# (influence._nourri), ses champs ; mois par mois, le dernier d'abord.
NUMERO, BANDE, NOM, U, V, DEPUIS, JUSQU, VILLAGE, GENS, NOURRIS, CHAMPS = range(11)
# Le pays d'un village s'etire vers ses champs : ce que tous ses champs en
# moins lui coutent, a peu pres (en part de ses terres).
PART_CHAMPS = 0.2


# --- la surface dans le bord ----------------------------------------------------


class _Carte:
    """Une carte de l'influence (celle du mois, ou celle d'avant), prete a
    compter."""

    def __init__(self, world, cells: dict) -> None:
        self.world = world
        self.vue = world if cells is world._influence else SimpleNamespace(_influence=cells, width=world.width, height=world.height, wrap_x=world.wrap_x)
        self.cells = cells
        self.width, self.height = world.width, world.height
        self.brouillon = influence._sol(world).brouillon
        self.rangees = world.__dict__.setdefault("_terres_noyaux", {})

    def noyau(self, row: int) -> tuple:
        """Le noyau (influence._pres) au centre d'un lieu de cette rangee : ((de
        combien se decaler, poids)...), a combien de colonnes il porte, et la
        part au-dessus de laquelle un lieu est dedans quels que soient ses
        voisins. Il change avec la rangee : une colonne se resserre vers les
        poles (points.largeur)."""
        got = self.rangees.get(row)
        if got is None:
            odd = row & 1
            pres = influence._pres(odd * FINE, 0, odd, influence._serree(self.world, float(row)), influence.PORTEE)
            got = self.rangees[row] = (
                tuple((dr * self.width + dc, w) for dc, dr, w in pres),
                max(abs(dc) for dc, _dr, _w in pres),
                influence.ZONE_MIN / max(w for _dc, _dr, w in pres),
            )
        return got

    def centre(self, i: int) -> tuple[int, int]:
        row, col = divmod(i, self.width)
        return (2 * col + (row & 1)) * FINE, row * FINE

    def au_point(self, tid: int, point) -> float:
        """Ce qui depasse du bord en un point : plus de 0, on est dedans."""
        parts = influence.parts_au_point(self.vue, point)
        mine = parts.pop(tid, 0.0)
        return mine - max(influence.ZONE_MIN, max(parts.values(), default=0.0))


def _voisins(world, i: int) -> tuple:
    """Les lieux autour d'un lieu, dans l'ordre du tour (gardes)."""
    known = world.__dict__.setdefault("_terres_autour", {})
    got = known.get(i)
    if got is None:
        got = known[i] = tuple(j for _k, j in influence._voisins(world, i))
    return got


def _zone(carte: _Carte, tid: int, lieux, fin: bool) -> dict[int, float]:
    """{lieu: ce qui y est dans le bord, 0 a 1} ; lieux : ceux ou ce peuple a
    une part. fin : le bord deux fois plus fin."""
    world, width, b, noyau = carte.world, carte.width, carte.brouillon, carte.noyau
    cells, low, zmin = carte.cells, influence.ZONE_MIN / 3.0, influence.ZONE_MIN
    top, bottom = 3 * width, (carte.height - 3) * width
    # La ou d'autres peuples sont aussi, tout se lit au point.
    shared = {i for i, cell in influence._a_deux(carte.vue).get(tid, ()) if max(v for t, v in cell.items() if t != tid) >= 0.02}
    mine = []
    for i in lieux:
        cell = cells.get((i % width, i // width))
        v = cell.get(tid) if cell else None
        if v:
            b[i] = v
            mine.append(i)
    val: dict[int, float] = {}

    def value(i: int) -> float:
        got = val.get(i)
        if got is None:
            row, col = divmod(i, width)
            near, porte, _sur = noyau(row)
            if i in shared or not porte <= col < width - porte or not top <= i < bottom:
                got = carte.au_point(tid, carte.centre(i))
            else:
                got = -zmin
                for o, w in near:
                    got += w * b[i + o]
            val[i] = got
        return got

    half: dict[tuple, float] = {}

    def milieu(i: int, j: int) -> float:
        key = (i, j) if i < j else (j, i)
        got = half.get(key)
        if got is None:
            a, c = carte.centre(i), carte.centre(j)
            du, dv = points.delta(world, a, c)
            got = half[key] = carte.au_point(tid, ((a[0] + du // 2) % (2 * FINE * width), a[1] + dv // 2))
        return got

    out: dict[int, float] = {}
    try:
        inside = [i for i in mine if (b[i] >= noyau(i // width)[2] and i not in shared) or (b[i] >= low and value(i) > 0.0)]
        held = set(inside)
        for i in inside:
            around = _voisins(world, i)
            if held.issuperset(around):
                out[i] = 1.0
                continue
            x = value(i)
            for j, k in zip(around, around[1:] + around[:1]):
                y, z = value(j), value(k)
                for n, v in ((j, y), (k, z)):
                    if v > 0.0 and n not in held:
                        # Dedans sans que rien n'y soit pose : ses voisins le portent.
                        held.add(n)
                        inside.append(n)
                if y > 0.0 and z > 0.0:
                    out[i] = out.get(i, 0.0) + 1.0 / 6.0
                    continue
                if fin:
                    p, q, r = milieu(i, j), milieu(j, k), milieu(k, i)
                    part = (_dedans(x, p, r) + _dedans(p, y, q) + _dedans(r, q, z) + _dedans(p, q, r)) / 4.0
                else:
                    part = _dedans(x, y, z)
                # Un tiers a chaque coin (vu de deux coins, la moitie a chaque
                # fois) : un coin qui sort du bord ne fait pas sauter le compte.
                part /= 12.0 if y > 0.0 or z > 0.0 else 6.0
                for n in (i, j, k):
                    out[n] = out.get(n, 0.0) + part
    finally:
        for i in mine:
            b[i] = 0.0
    terrains = world._terrains
    return {i: v for i, v in out.items() if v > 0.0 and terrains[i // width][i % width] is not Terrain.EAU}


def _dedans(x: float, y: float, z: float) -> float:
    """La part d'un triangle dans le bord, ses trois coins connus."""
    if x > 0.0 and y > 0.0 and z > 0.0:
        return 1.0
    if x <= 0.0 and y <= 0.0 and z <= 0.0:
        return 0.0
    r, q, p = sorted((x, y, z))
    if q > 0.0:
        return 1.0 - r * r / ((p - r) * (q - r))
    return p * p / ((p - q) * (p - r))


def _surface(zone: dict) -> float:
    return round(sum(zone.values()) * influence.LIEUE2, 2)


def surface(state, tid: int) -> float:
    """La surface d'un peuple sur la carte du mois, tout de suite (gardee
    jusqu'a la suivante)."""
    world = state.world
    memo = world.__dict__.get("_terres_surfaces")
    if memo is None or memo[0] is not world._influence:
        memo = world.__dict__["_terres_surfaces"] = (world._influence, {})
    got = memo[1].get(tid)
    if got is None:
        got = memo[1][tid] = _surface(_zone(_Carte(world, world._influence), tid, _lieux(world, world._influence, tid), tid in humans(state)))
    return got


def _lieux(world, cells: dict, tid: int) -> list:
    return sorted(row * world.width + col for (col, row), cell in cells.items() if tid in cell)


# --- ou vivent les gens -----------------------------------------------------------


def nom(state, band) -> str:
    """Le nom que la carte ecrit sur elle."""
    site = places.site_of(state, band)
    if site is not None:
        return places.name(site)
    return band.leader.name if band.leader is not None else ""


def _mois(state, band) -> list:
    """[ses gens, leurs vivres, ses champs] ce mois-ci (GENS, NOURRIS, CHAMPS)."""
    site = places.site_of(state, band)
    return [band.population, round(100 * influence._nourri(state, band)), len(site.data.fields) if site is not None and band.village else 0]


def _foyers(state, tid: int) -> list:
    """OU VIVENT ET OU ONT VECU les bandes d'un joueur, apres ce mois."""
    world, tick = state.world, state.tick_count
    old = state.foyers.get(tid)
    rows, seen = [], set()
    for f in old or ():
        if len(f) <= CHAMPS:
            continue   # (un foyer d'une autre forme : une partie d'essai)
        f = list(f)
        band = state.bands.get(f[BANDE])
        if f[JUSQU] < 0:
            here = band is not None and band.population > 0 and band.tribe_id == tid and points.length(world, points.point_of(world, band), (f[U], f[V])) <= FOYER_LARGE
            if here and bool(band.village) == bool(f[VILLAGE]):
                seen.add(band.id)
                f[NOM] = nom(state, band)
                for k, v in enumerate(_mois(state, band), GENS):
                    f[k] = [v] + f[k][: FOYER_MOIS - 1]
            elif tick - f[DEPUIS] < FOYER_COURT:
                continue
            else:
                f[JUSQU] = tick
        elif tick - f[JUSQU] > FOYER_OUBLI:
            continue
        rows.append(f)
    number = max((f[NUMERO] for f in rows), default=0)
    for bid in sorted(state.bands):
        band = state.bands[bid]
        if band.tribe_id != tid or band.population <= 0 or band.kind == "armee" or bid in seen:
            continue
        number += 1
        u, v = points.point_of(world, band)
        # Une partie qui s'ouvre : on ne sait pas depuis quand, donc pas « neuf ».
        since = tick if old is not None else tick - 2 * AN
        rows.append([number, bid, nom(state, band), u, v, since, -1, 1 if band.village else 0] + [[v] for v in _mois(state, band)])
    # Quelqu'un vit la de nouveau : ce n'est plus une terre quittee.
    lived = [(f[U], f[V]) for f in rows if f[JUSQU] < 0]
    return [f for f in rows if f[JUSQU] < 0 or all(points.length(world, p, (f[U], f[V])) > FOYER_LARGE for p in lived)]


def proches(world, foyers, point) -> tuple:
    """(le foyer habite le plus proche, sa distance, le foyer quitte le plus
    proche, sa distance) ; None sans foyer. En FINE par lieue."""
    best = [None, 1 << 30, None, 1 << 30]
    for f in foyers:
        k = 0 if f[JUSQU] < 0 else 2
        d = points.length(world, point, (f[U], f[V]))
        if d < best[k + 1]:
            best[k], best[k + 1] = f, d
    return tuple(best)


# --- qui fait bouger le bord ---------------------------------------------------------


def _poids(cell: dict | None, tid: int) -> float:
    """Le poids d'un peuple dans un lieu, d'apres les parts."""
    if not cell or tid not in cell:
        return 0.0
    return influence.PERSONNE * cell[tid] / max(1e-3, 1.0 - sum(cell.values()))


def affame(state, bid: int) -> bool:
    """Cette bande a-t-elle faim (la regle : influence._nourri) ?"""
    band = state.bands.get(bid)
    return band is not None and influence._nourri(state, band) <= influence.PLANCHER


def _devenu(state, f: list) -> int:
    """Le peuple de la bande qui vivait dans ce foyer (0 : elle n'est plus)."""
    band = state.bands.get(f[BANDE])
    return band.tribe_id if band is not None else 0


def _mouvements(state, tid: int, foyers: list, avant: dict, old: dict, new: dict) -> list:
    """[[genre, qui, lieues carrees]] : la terre gagnee (+) et perdue (-) ce
    mois-ci, au compte de ce qu'on voit la (en tete du module). avant : la
    carte d'avant ; old, new : les zones (_zone)."""
    cells, width = state.world._influence, state.world.width
    out: dict[tuple, float] = {}
    for i in sorted(set(old) | set(new)):
        d = new.get(i, 0.0) - old.get(i, 0.0)
        if abs(d) < 0.002:
            continue
        row, col = divmod(i, width)
        was, now = avant.get((col, row)), cells.get((col, row))
        here = (now if d < 0 else was) or {}
        other = max((t for t in here if t != tid), key=lambda t: (here[t], -t), default=0)
        near, d1, left, d2 = proches(state.world, foyers, ((2 * col + (row & 1)) * FINE, row * FINE))
        key = None
        if other and d < 0 and left is not None and d2 < d1 and state.tick_count - left[JUSQU] <= SAISON and _devenu(state, left) == other:
            # (2026-12-25, le troisieme joueur neuf : son clan le quitte, et le
            # jeu disait « les Maean avancent »)
            key = ("parti", left[NUMERO])
        elif other and here[other] >= VOISIN:
            more = _poids(now, other) - _poids(was, other)
            if more > 0.0 and d < 0:
                key = ("avance", other)
            elif more < 0.0 and d > 0:
                key = ("recule", other)
        if key is None and d < 0 and left is not None and d2 < d1:
            key = ("quitte", left[NUMERO])
        if key is None and near is not None:
            if d < 0 and affame(state, near[BANDE]):
                key = ("faim", near[NUMERO])
            elif other and here[other] >= VOISIN:
                key = ("front", other)
            else:
                key = ("foyer", near[NUMERO])
        if key is not None:
            out[key] = out.get(key, 0.0) + d
    return [[k, who, round(v * influence.LIEUE2, 2)] for (k, who), v in sorted(out.items()) if abs(v) >= 0.02]


def compter_steps(state, avant: dict, taille: dict):
    """LE COMPTE DU MOIS, juste apres la carte (influence._publier_steps) :
    state.suivi et state.foyers. avant : la carte qu'elle remplace ; taille :
    ce que la regle compte pour chacun, a gros traits."""
    world, tick = state.world, state.tick_count
    players = [t for t in humans(state) if t in state.tribes]
    suivi = {}
    for t in sorted(taille):
        if t in state.tribes and t not in players:
            rows = [r for r in state.suivi.get(t, ()) if len(r) == 2 and r[0] < tick]
            suivi[t] = [[tick, round(taille[t] * influence.LIEUE2, 1)]] + rows[: MOIS_GARDES - 1]
    # Les zones de joueur du mois passe (gardees ; refaites apres une relecture).
    seen = world.__dict__.get("_terres_zones")
    before = seen[1] if seen is not None and seen[0] is avant else {}
    carte, zones, foyers = _Carte(world, world._influence), {}, {}
    for t in players:
        zone = zones[t] = _zone(carte, t, sorted(state.poids.get(t, ())), True)
        foyers[t] = _foyers(state, t)
        yield
        rows = [r for r in state.suivi.get(t, ()) if len(r) == 3 and r[0] < tick]
        moves = []
        if rows:
            old = before.get(t)
            if old is None:
                old = _zone(_Carte(world, avant), t, _lieux(world, avant, t), True)
                yield
            moves = _mouvements(state, t, foyers[t], avant, old, zone)
            yield
        suivi[t] = [[tick, _surface(zone), moves]] + rows[: MOIS_GARDES - 1]
    state.suivi, state.foyers = suivi, foyers
    world.__dict__["_terres_zones"] = (world._influence, zones)


# --- le bilan -------------------------------------------------------------------------


def _alors(rows: list, tick: float) -> float:
    """La surface a une semaine donnee, entre deux comptes."""
    if tick >= rows[0][0]:
        return rows[0][1]
    for late, early in zip(rows, rows[1:]):
        if tick >= early[0]:
            k = (tick - early[0]) / max(1, late[0] - early[0])
            return early[1] + (late[1] - early[1]) * k
    return rows[-1][1]


def bilan(state, tid: int, semaines: int = SAISON) -> dict:
    """OU EN EST LE PAYS D'UN PEUPLE : "surface" (lieues carrees dans le bord
    que l'ecran montre en ce moment), "avant" (la meme, `semaines` plus tot),
    "sait" (on a le compte d'alors), "mouvements" [(genre, qui, lieues
    carrees)] entre les deux, le plus grand d'abord (un joueur seulement)."""
    rows = state.suivi.get(tid)
    if not rows:
        # Une partie d'avant ce compte : la surface se lit deja, pas le reste.
        now = surface(state, tid)
        return {"surface": now, "avant": now, "sait": False, "mouvements": []}
    end = state.tick_count - GLISSE
    start = end - semaines
    out = {"surface": _alors(rows, end), "avant": _alors(rows, start), "sait": rows[-1][0] <= start, "mouvements": []}
    if len(rows[0]) == 2:
        # Un peuple mene par l'ordinateur : sa vraie surface d'aujourd'hui, et
        # hier a proportion de sa taille.
        now = surface(state, tid)
        return {**out, "surface": now, "avant": now * out["avant"] / max(0.1, out["surface"])}
    moves: dict[tuple, float] = {}
    for late, early in zip(rows, rows[1:]):
        share = (min(end, late[0]) - max(start, early[0])) / max(1, late[0] - early[0])
        if share > 0.0 and len(late) > 2:
            for kind, who, v in late[2]:
                moves[kind, who] = moves.get((kind, who), 0.0) + v * share
    out["mouvements"] = sorted(((k, who, v) for (k, who), v in moves.items()), key=lambda it: (-abs(it[2]), it[0], it[1]))
    return out


def pousse(f: list) -> tuple[float, float, float]:
    """CE QUI A CHANGE DANS CE FOYER, en part des terres que ses gens tiennent,
    d'apres la regle : (leur nombre, leurs vivres, leurs champs). Les trois
    derniers mois contre l'annee d'avant (les terres suivent avec retard)."""
    def means(row, value) -> tuple[float, float]:
        now, then = row[:3], row[3:] or row[:1]
        return sum(map(value, now)) / len(now), sum(map(value, then)) / len(then)
    a, b = means(f[GENS], lambda n: (n + influence.LIEU) ** influence.ELAN)
    c, d = means(f[NOURRIS], float)
    e, g = means(f[CHAMPS], float)
    # (un champ de plus ou de moins ne se voit pas)
    fields = PART_CHAMPS * (e - g) / max(e, g) if abs(e - g) >= 2.0 else 0.0
    return a / b - 1.0, c / d - 1.0, fields


def foyer(state, tid: int, numero: int) -> list | None:
    """Le foyer de ce numero (state.foyers), ou None."""
    return next((f for f in state.foyers.get(tid, ()) if f[NUMERO] == numero), None)


def parts_hier(world, point) -> dict | None:
    """{peuple: part} au point exact, sur la carte du mois d'avant ; None si on
    ne l'a plus (elle ne se sauve pas : une partie relue l'a un mois apres)."""
    seen = world.__dict__.get("_influence_hier")
    if seen is None or seen[0] is not world._influence:
        return None
    return influence.parts_au_point(SimpleNamespace(_influence=seen[1], width=world.width, height=world.height, wrap_x=world.wrap_x), point)
