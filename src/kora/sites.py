"""Lieux fixes d'un peuple : caches de vivres, campements (puis villages).

Cache (savoir Fumage et sechage) : des vivres laisses sur une case ; ils
se gatent lentement, et une bande etrangere qui passe a cote peut les
trouver.
Campement (savoir Huttes et campements) : la ou la bande se tient.
Abri l'hiver, reserve plus grande, ancre de l'influence, lieu de
repli. Des que plus aucune bande du peuple n'y est, il est leve : ce qui
reste de sa reserve devient une cache (qu'un ennemi peut trouver). C'est
la graine du village.
N'importe ni pygame ni render.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from src.kora import francais
from src.kora import diplo, events, places, points, records, systems, tech, villages
from src.kora.log import LogKind, terrain_fr
from src.kora.types import Hex, Terrain
from src.kora.gamestate import PLAYER_TRIBE_ID, note
from src.kora.places import (  # noqa: F401
    Site,
    VillageData,
    _village_data,
)
from src.kora.places import name as place_name
from src.kora.bands import _shown_key, own_forecast, stock_max, unit_word
from src.kora import guerre

CAMP_STORE = 600
CACHE_ROT = 0.015
CAMP_ROT = 0.005
KEEP_WEEKS = 4
CAMP_FORGOTTEN = 156
CAMP_SPACING = 4
FOREIGN_SPACING = 3
FIND_CHANCE = 0.25
# Voisinage d'un lieu : a cette distance, une bande "y est".
AT = 1


def copy_site(site: Site) -> Site:
    return records.copy(site)


def _bonus(state, tribe_id: int):
    tribe = state.tribes.get(tribe_id)
    return tech.bonuses(tribe) if tribe is not None else tech.NO_BONUS


def of_tribe(state, tribe_id: int, kind: str | None = None) -> list[Site]:
    return [
        s
        for s in sorted(state.sites.values(), key=lambda s: s.id)
        if s.tribe_id == tribe_id and (kind is None or s.kind == kind)
    ]


def capacity(state, site: Site) -> float:
    if site.kind == "cache":
        return float(_bonus(state, site.tribe_id).cache_cap)
    if site.kind == "camp":
        return float(CAMP_STORE + _bonus(state, site.tribe_id).cache_cap)
    # Un village : ses reserves sont celles de sa bande (et son grenier).
    return 0.0


def own_site_at(state, band) -> Site | None:
    """Lieu de son peuple sur la case de la bande (ou juste a cote)."""
    best = None
    for s in of_tribe(state, band.tribe_id):
        d = points.lieux(state.world, s, band)
        if d <= AT and (best is None or d < points.lieux(state.world, best, band)):
            best = s
    return best


def camp_at(state, band) -> Site | None:
    s = own_site_at(state, band)
    return s if s is not None and s.kind in ("camp", "village") else None


def site_on_hex(state, h) -> Site | None:
    placed = state.world.canonicalize(h)
    for s in sorted(state.sites.values(), key=lambda s: s.id):
        if s.hex == placed:
            return s
    return None


def _new_id(state) -> int:
    sid = max(state.next_site_id, max(state.sites, default=0) + 1)
    state.next_site_id = sid + 1
    return sid


def _land(state, h) -> bool:
    return state.world.terrain(h) not in (Terrain.EAU, Terrain.SOMMET, Terrain.GLACE)


# --- campements ----------------------------------------------------------------


def camp_block(state, band_id: int) -> str:
    """"" si la bande peut camper ici, sinon la raison (pour la fiche)."""
    band = state.bands.get(band_id)
    if band is None:
        return "Pas de bande"
    allowed = _bonus(state, band.tribe_id).camps
    if allowed <= 0:
        return systems.fn("learning.il_faut")(state, "huttes", band.tribe_id)
    if band.retreating:
        return f"{francais.maj(unit_word(state, band)[0])} est en repli"
    if not _land(state, band.position):
        return "Pas de campement sur l'eau"
    mine = of_tribe(state, band.tribe_id, "camp")
    if len(mine) >= allowed:
        return f"Campements : {len(mine)}/{allowed} (abandonnez-en un)"
    for s in state.sites.values():
        d = points.lieux(state.world, s, band)
        if s.tribe_id == band.tribe_id and s.kind in ("camp", "village") and d < CAMP_SPACING:
            return "Un de vos campements est tout près"
        if s.tribe_id != band.tribe_id and s.kind in ("camp", "village") and d < FOREIGN_SPACING:
            return "Le campement d'un autre peuple est tout près"
    return ""


def make_camp(state, band_id: int) -> Site | None:
    if camp_block(state, band_id):
        return None
    band = state.bands[band_id]
    here = own_site_at(state, band)
    sid = _new_id(state)
    site = Site(sid, "camp", band.tribe_id, band.position, founded=state.tick_count, visited=state.tick_count)
    # Le camp est la ou la bande est (son point, pas le centre du lieu).
    site.u, site.v = points.point_of(state.world, band)
    cached = False
    if here is not None and here.kind == "cache" and here.hex == band.position:
        # La cache devient la reserve du campement.
        site.store = here.store
        del state.sites[here.id]
        cached = site.store >= 1
    state.sites[sid] = site
    if state.tribes[band.tribe_id].is_player:
        # QUI, OU (2026-12-12, tour 8 quater ; le testeur de non-regression :
        # « Campement établi (2 fois) » pour deux bandes dans deux lieux) :
        # deux campements ne se regroupent plus en un (log.repeat_key).
        text = f"{_who(state, band)} établit un campement ({_ground(state, site)})"
        if cached:
            text += f" : la cache devient sa réserve, {site.store:.0f}/{capacity(state, site):.0f}"
        _note(state, LogKind.SURVIE, text + ".", band.position, to=band.tribe_id)
    return site


def abandon(state, site_id: int, band=None, taken: float = 0.0) -> None:
    """Le lieu disparait. band : la bande qui leve le camp (orders, « Lever le
    camp »), taken : ce qu'elle a repris de la reserve (le reste est perdu).
    La ligne dit ou, qui, et ce que devient la reserve (2026-12-12, tour 8
    quater : « Campement abandonné. » se regroupait « 2 fois » pour deux
    lieux, log.repeat_key) ; elle commence toujours par « Campement
    abandonné » (objectifs.CAMP_ENDS)."""
    site = state.sites.pop(site_id, None)
    if site is not None and state.tribes.get(site.tribe_id) and state.tribes[site.tribe_id].is_player:
        what = "Campement abandonné" if site.kind == "camp" else "Cache abandonnée"
        text = f"{what} ({_ground(state, site)})"
        if band is not None:
            who = _who(state, band)
            text += f" par {who[:1].lower() + who[1:]}"
        said = [f"{taken:.0f} vivres repris"] if taken >= 1 else []
        if site.store - taken >= 1:
            said.append(f"{site.store - taken:.0f} perdus" if said else f"{site.store - taken:.0f} vivres perdus")
        if said:
            text += " : " + ", ".join(said)
        _note(state, LogKind.SURVIE, text + ".", site.hex, to=site.tribe_id)


# --- caches ------------------------------------------------------------------------


def granary_for(state, band) -> Site | None:
    """LE GRENIER OU UN CLAN VERSE SES VIVRES (2026-12-21, le troisieme testeur :
    le village d'Anmae mourait de faim, 23 morts, a cote d'un clan qui portait
    727 vivres et de 4 769 en tout ; Deposer creusait une cache) : le village de
    son peuple le plus proche, a GRANARY_REACH lieues au plus (la meme portee
    que le grenier qui nourrit un clan : larder), quand le clan ne se tient pas
    sur un campement ou une cache a lui. None : un village, une troupe."""
    if band.village or band.kind == "armee" or band.population <= 0:
        return None
    here = own_site_at(state, band)
    if here is not None and here.kind in ("camp", "cache"):
        return None
    best = None
    for site in of_tribe(state, band.tribe_id, "village"):
        host = villages.band_of(state, site)
        far = points.lieux(state.world, site, band)
        if host is not None and host.population > 0 and far <= GRANARY_REACH and (best is None or far < best[0]):
            best = (far, site)
    return best[1] if best is not None else None


def deposit_block(state, band_id: int, shown: bool = False) -> str:
    """Pourquoi ce clan ne peut pas deposer ("" : il peut) ; shown : l'ecran
    (surplus)."""
    band = state.bands.get(band_id)
    if band is None:
        return "Pas de bande"
    keep = KEEP_WEEKS * band.population
    if band.stock <= keep + 1:
        return f"Stock trop bas (on garde {KEEP_WEEKS} semaines)"
    granary = granary_for(state, band)
    if granary is not None:
        host = villages.band_of(state, granary)
        if host.stock >= stock_max(host, state) - 1:
            return "Le grenier est plein"
        return "" if surplus(state, band, shown=shown) >= 1 else "Ce clan a besoin de ses vivres pour passer l'hiver"
    here = own_site_at(state, band)
    if here is not None:
        if here.store >= capacity(state, here) - 1:
            return "La réserve est pleine"
        return ""
    b = _bonus(state, band.tribe_id)
    if b.caches <= 0:
        return systems.fn("learning.il_faut")(state, "fumage", band.tribe_id)
    if not _land(state, band.position):
        return "Pas de cache sur l'eau"
    if len(of_tribe(state, band.tribe_id, "cache")) >= b.caches:
        return f"Caches : {len(of_tribe(state, band.tribe_id, 'cache'))}/{b.caches}"
    return ""


def deposit(state, band_id: int) -> float:
    """Ce qu'il a de trop pour passer son hiver (surplus) va au grenier du
    village tout proche (granary_for ; 2026-12-22, le quatrieme testeur : les
    cinq clans versent tout sauf quatre semaines, l'alerte s'eteint, et l'annee
    d'apres 22 y meurent de faim) ; sinon tout sauf KEEP_WEEKS semaines dans le
    lieu de la case (campement ou cache) ; sans lieu, une cache est creusee."""
    if deposit_block(state, band_id):
        return 0.0
    band = state.bands[band_id]
    granary = granary_for(state, band)
    if granary is not None:
        host = villages.band_of(state, granary)
        amount = min(stock_max(host, state) - host.stock, surplus(state, band))
        if amount <= 0:
            return 0.0
        band.stock -= amount
        host.stock += amount
        if state.tribes[band.tribe_id].is_player:
            # CE QUE CELA DONNE (2026-12-22, le quatrieme testeur : il verse,
            # l'alerte s'eteint, et trois personnes meurent de faim : il ne
            # restait presque rien au creux) : la marge d'avant la recolte.
            low = villages.food_low(state, granary, host)[1]
            tight = " : c'est juste" if 0.5 <= low < 2.0 else ""
            _note(
                state, LogKind.SURVIE,
                f"{_who(state, band)} verse {amount:.0f} vivres au grenier {francais.de(place_name(granary))} (grenier {host.stock:.0f}/{stock_max(host, state):.0f}). "
                f"Avant la récolte, {villages.weeks_left(low)}{tight}.",
                granary.hex, to=band.tribe_id,
            )
            events.recheck(state)
        return amount
    here = own_site_at(state, band)
    if here is None:
        sid = _new_id(state)
        here = Site(sid, "cache", band.tribe_id, band.position, founded=state.tick_count, visited=state.tick_count)
        here.u, here.v = points.point_of(state.world, band)
        state.sites[sid] = here
    room = capacity(state, here) - here.store
    amount = min(room, band.stock - KEEP_WEEKS * band.population)
    if amount <= 0:
        return 0.0
    band.stock -= amount
    here.store += amount
    if state.tribes[band.tribe_id].is_player:
        where = "au campement" if here.kind == "camp" else "dans une cache"
        _note(state, LogKind.SURVIE, f"{_who(state, band)} met {amount:.0f} vivres {where} {_store_words(state, here)}.", here.hex, to=band.tribe_id)
    return amount


# CE QUI ENTRE ET SORT D'UNE RESERVE SE DIT, AVEC QUI ET OU (2026-12-12, tour
# 8 quater, le testeur A : « 498 de vivres mis au campement, en 2 fois » pour
# 246 puis 252, les 246 repris entre les deux sans un mot ; le journal
# additionnait 252 et 258 de deux bandes dans deux campements). La ligne nomme
# la bande, le lieu (son sol) et ce que la reserve garde apres : deux nombres,
# elle ne s'additionne jamais avec une autre (log.summable) ; Reprendre se
# dit comme Deposer.
def _who(state, band) -> str:
    """« Le clan d'Urraur », « La bande d'Ilta », « La troupe » (bands.unit_word)."""
    word = unit_word(state, band)[0]
    lead = band.leader.name if band.leader is not None and not band.village else ""
    who = f"{word} {francais.de(lead)}" if lead else word
    return who[:1].upper() + who[1:]


def _ground(state, site: Site) -> str:
    """Le sol du lieu, en mots (« Vallée »)."""
    return terrain_fr(state.world.terrain(site.hex))


def _store_words(state, site: Site) -> str:
    """« (Vallée) : réserve 246/600 », « (Plaine) : vide »."""
    ground = _ground(state, site)
    if site.store < 1:
        return f"({ground}) : vide"
    return f"({ground}) : réserve {site.store:.0f}/{capacity(state, site):.0f}"


# --- la reserve du lieu ou est la bande ------------------------------------------


def larder(state, band) -> Site | None:
    """LA RESERVE DU LIEU OU ELLE SE TIENT (2026-12-08, tour 5, le testeur :
    Camper, Deposer 185 vivres avant l'hiver, puis la bande morte de faim sur
    son campement, 172 vivres dedans ; seul Reprendre l'aurait nourrie, et
    l'IA, elle, y puisait d'elle-meme) : le campement ou la cache de son
    peuple ou elle est (own_site_at), s'il garde des vivres. Elle les mange
    quand les siens sont finis (eat_larder) ; la meme regle pour tous les
    peuples. SINON LE GRENIER DU VILLAGE DE SON PEUPLE, a GRANARY_REACH lieues
    au plus (2026-12-21), pour ce qu'il a de trop (villages.spare). None : pas
    de lieu, un village (son grenier est sa reserve), une troupe."""
    if band.village or band.kind == "armee" or band.population <= 0:
        return None
    here = own_site_at(state, band)
    if here is not None and here.kind in ("camp", "cache") and here.store > 0:
        return here
    best = None
    for site in of_tribe(state, band.tribe_id, "village"):
        far = points.lieux(state.world, site, band)
        if far <= GRANARY_REACH and (best is None or far < best[0]) and larder_store(state, site) > 0:
            best = (far, site)
    return best[1] if best is not None else None


# Un clan mange au grenier de son village d'aussi loin (un peu plus d'une
# semaine de marche en plaine).
GRANARY_REACH = 6


def larder_store(state, site: Site) -> float:
    """Les vivres que cette reserve peut donner : ceux du campement ou de la
    cache ; d'un village, ce qu'il a de trop (villages.spare)."""
    if site.kind != "village":
        return site.store
    host = villages.band_of(state, site)
    return villages.spare(state, site, host) if host is not None and host.population > 0 else 0.0


def eat_larder(state, band, missing: float) -> float:
    """La bande prend a la reserve du lieu ou elle est (larder) ce qui manque
    a sa semaine (sim.collect_food_steps, avant la faim) ; rend ce qu'elle a
    pris."""
    here = larder(state, band)
    if here is None or missing <= 0:
        return 0.0
    took = min(larder_store(state, here), missing)
    if here.kind == "village":
        villages.band_of(state, here).stock -= took
        here.data.guests += took
    else:
        here.store -= took
    return took


# LE VILLAGE MANGE AUSSI CHEZ SES CLANS (2026-12-22, le quatrieme testeur : 32
# morts de faim a l'an 19, le grenier a 0, 1 600 vivres chez les clans d'a
# cote ; « il faut penser a deposer a la main, clan par clan », alors que ces
# clans mangeaient seuls a son grenier) : le partage va dans les deux sens. Un
# clan ne donne que ce qu'il a DE TROP POUR PASSER SON HIVER : sa reserve au
# plus bas (bands.forecast), GIVER_KEEP semaines gardees. Mesure, partie de
# l'an 20 : « tout au-dela de 4 semaines » sauvait 17 personnes au printemps et
# en tuait 42 de plus dans les clans l'hiver d'apres.
GIVER_KEEP = 2


def surplus(state, band, pending: bool = False, shown: bool = False) -> float:
    """CE QU'UN CLAN A DE TROP POUR PASSER SON HIVER (GIVER_KEEP), au-dela de
    KEEP_WEEKS semaines : ce qu'il donne (givers) et ce qu'il verse (deposit).
    shown : l'ecran, qui le lit a chaque image, garde le nombre tant que rien
    n'a change (la simulation ne lit jamais cette memoire)."""
    if band.stock <= KEEP_WEEKS * band.population:
        return 0.0
    if shown:
        now = _shown_key(state, band)
        box = state.__dict__.setdefault("_surplus_shown", {})
        hit = box.get(band.id)
        if hit is None or hit[0] != now:
            hit = box[band.id] = (now, surplus(state, band))
        return hit[1]
    prov = own_forecast(state, band, pending)
    more = min(band.stock - KEEP_WEEKS * band.population, prov["low"] - GIVER_KEEP * band.population)
    return max(0.0, more) if prov["out"] is None else 0.0


def givers(state, site, pending: bool = False) -> list[tuple[float, object]]:
    """[(ce qu'il peut donner, le clan)] a GRANARY_REACH lieues au plus de ce
    village, le plus riche d'abord. pending : au milieu de la semaine du monde
    (bands.forecast)."""
    out = []
    for b in state.bands.values():
        if b.tribe_id != site.tribe_id or b.village or b.kind == "armee" or b.population <= 0:
            continue
        if b.stock <= KEEP_WEEKS * b.population or points.lieux(state.world, site, b) > GRANARY_REACH:
            continue
        more = surplus(state, b, pending)
        if more >= 1:
            out.append((more, b))
    return sorted(out, key=lambda g: (-g[0], g[1].id))


def feed_village(state, band, missing: float) -> float:
    """Ce qui manque a la semaine d'un village au grenier vide, pris chez ses
    clans proches (givers ; sim.collect_food_steps, avant la faim) ; rend ce
    qu'ils ont donne."""
    site = villages.site_of(state, band) if band.village else None
    if site is None or missing <= 0:
        return 0.0
    took = 0.0
    for more, clan in givers(state, site, pending=True):
        part = min(more, missing - took)
        clan.stock -= part
        took += part
        if took >= missing:
            break
    if took > 0:
        if state.tick_count - site.data.fed > 13:
            _note(state, LogKind.SURVIE, f"Le grenier {francais.de(place_name(site))} est vide : vos clans proches le nourrissent.", site.hex, to=band.tribe_id)
        site.data.fed = state.tick_count
    return took


def larder_food(state, band) -> list:
    """systems.LARDER : [(lieu, son genre, ses vivres, ce qu'il en reste
    d'une semaine a l'autre, les autres bandes de son peuple qui s'y tiennent
    (leurs ids))] pour ce qui PREVOIT les vivres de la bande
    (bands.provisions : elle en compte SA PART, ce que les autres n'y
    prendront pas) ; [] sans reserve la."""
    here = larder(state, band)
    if here is None:
        return []
    village = here.kind == "village"
    others = tuple(
        b.id for b in sorted(state.bands.values(), key=lambda b: b.id)
        if b.id != band.id and b.tribe_id == band.tribe_id and b.population > 0 and not b.village
        and b.kind != "armee"
        and (points.lieux(state.world, here, b) <= GRANARY_REACH if village else own_site_at(state, b) is here)
    )
    return [(here.id, here.kind, larder_store(state, here), keep_rate(state, here), others)]


def keep_rate(state, site) -> float:
    """Ce qui reste de la reserve d'un campement ou d'une cache d'une
    semaine a l'autre (sites.update : elle se gate ; les savoirs la gardent
    mieux) ; un village : son grain (villages.GRAIN_ROT)."""
    if site.kind == "village":
        return 1.0 - villages.GRAIN_ROT * villages.rot_mult(state, site)
    rot = CACHE_ROT if site.kind == "cache" else CAMP_ROT
    return 1.0 - rot * _bonus(state, site.tribe_id).cache_decay


def food_advice(state, band, prov=None) -> list[tuple[str, bool]]:
    """systems.FOOD_ADVICE : GARDER CE QUI DEBORDE (2026-12-08, tour 5, le
    testeur : chaque hiver tuait le quart du peuple, la reserve pleine au
    maximum avant l'hiver). La prevision perd des vivres au plafond de la
    reserve avant de manquer (bands.provisions, "spill") : un campement ou
    une cache les garde, et la bande les mange quand les siens sont finis
    (larder). Seulement ce qui se fait ICI ; [] sinon. (conseil, suffit-il
    seul a combler le manque ?)."""
    if prov is None or prov.get("spill", 0) < 1 or prov.get("walk") or band.village or band.kind == "armee":
        return []
    here = own_site_at(state, band)
    know = _bonus(state, band.tribe_id)
    short = prov.get("short", 0) if prov.get("out") is not None else 0
    if here is not None and here.kind in ("camp", "cache"):
        room = capacity(state, here) - here.store
        if room < 1:
            return []
        where = "au campement" if here.kind == "camp" else "dans la cache"
        kept = min(prov["spill"], room)
        return [(f"sa réserve pleine, déposez le reste {where} (Déposer) : environ {kept:.0f} vivres de plus pour l'hiver", kept >= short)]
    if not camp_block(state, band.id):
        kept = min(prov["spill"], CAMP_STORE + know.cache_cap)
        return [(f"campez ici (Camper) puis, sa réserve pleine, déposez-y le reste (Déposer) : environ {kept:.0f} vivres de plus pour l'hiver", kept >= short)]
    if here is None and know.caches > 0 and len(of_tribe(state, band.tribe_id, "cache")) < know.caches and _land(state, band.position):
        kept = min(prov["spill"], know.cache_cap)
        return [(f"sa réserve pleine, déposez le reste dans une cache, ici (Déposer) : environ {kept:.0f} vivres de plus pour l'hiver", kept >= short)]
    # Sans campement : apprendre Huttes et campements (learning.food_advice :
    # ce qui deborde APRES la fin de l'etude ; sinon, pour les hivers suivants).
    return []


def withdraw_block(state, band_id: int) -> str:
    band = state.bands.get(band_id)
    if band is None:
        return "Pas de bande"
    here = own_site_at(state, band)
    if here is None or here.store < 1:
        return "Pas de réserve ici"
    if band.stock >= stock_max(band, state) - 1:
        return f"Le stock {francais.de_le(unit_word(state, band)[0])} est plein"
    return ""


def withdraw(state, band_id: int) -> float:
    if withdraw_block(state, band_id):
        return 0.0
    band = state.bands[band_id]
    here = own_site_at(state, band)
    amount = min(here.store, stock_max(band, state) - band.stock)
    band.stock += amount
    here.store -= amount
    if state.tribes[band.tribe_id].is_player:
        where = "du campement" if here.kind == "camp" else "de la cache"
        _note(state, LogKind.SURVIE, f"{_who(state, band)} reprend {amount:.0f} vivres {where} {_store_words(state, here)}.", here.hex, to=band.tribe_id)
    if here.kind == "cache" and here.store < 1:
        del state.sites[here.id]
    return amount


# --- chaque semaine ----------------------------------------------------------------


def update(state) -> None:
    """Visites, vivres qui se gatent, caches trouvees, campements oublies ;
    puis la vie des villages (villages.update)."""
    systems.drive(update_steps(state))


def update_steps(state):
    """update en morceaux (sim._week_steps) : les villages
    (villages.update_steps), puis un lieu a la fois."""
    if not state.sites:
        return
    yield from villages.update_steps(state)
    world = state.world
    here: dict = {}
    for b in state.bands.values():
        if b.population > 0:
            here.setdefault(b.position, []).append(b)
    for site in sorted(state.sites.values(), key=lambda s: s.id):
        yield
        if site.id not in state.sites:
            continue
        if site.tribe_id not in state.tribes:
            del state.sites[site.id]
            continue
        near = sorted(
            (b for h in points.around(world, site, AT) for b in here.get(h, ())),
            key=lambda b: b.id,
        )
        mine = [b for b in near if b.tribe_id == site.tribe_id]
        if mine:
            site.visited = state.tick_count
        if site.kind in ("camp", "cache") and site.store > 0:
            site.store *= keep_rate(state, site)
        foes = [b for b in near if b.tribe_id != site.tribe_id]
        if site.kind == "camp" and not mine:
            # La bande est partie : le campement est leve, la reserve reste
            # sur place, cachee.
            _strike_camp(state, site)
        if foes and not mine and site.store >= 1 and site.kind in ("camp", "cache"):
            _maybe_found(state, site, foes)
        if site.id not in state.sites:
            continue
        if site.kind == "cache" and site.store < 1:
            del state.sites[site.id]
        elif site.kind == "camp" and state.tick_count - site.visited > CAMP_FORGOTTEN:
            del state.sites[site.id]
            if state.tribes[site.tribe_id].is_player:
                _note(state, LogKind.SURVIE, "Un campement oublié est tombé en ruine.", site.hex, to=site.tribe_id)


def lift_on_leave(state, band) -> dict | None:
    """CE QUE SON DEPART FERA DE SON CAMPEMENT (2026-12-09, tour 6, le
    testeur : "rien ne previent qu'en quittant son campement on le perd") :
    un campement se leve des que plus aucune bande de son peuple n'y est
    (update, _strike_camp) ; sa reserve reste en cache s'il y a la place
    (le savoir des caches), sinon elle est perdue. {"store" (ses vivres),
    "cache" (True : ils restent en cache ; False : perdus)}, ou None : elle
    n'est pas sur un campement de son peuple, ou une autre bande y reste.
    Ce que l'ecran dit avant le depart ; la simulation ne le lit pas."""
    site = own_site_at(state, band)
    if site is None or site.kind != "camp" or band.village:
        return None
    world = state.world
    for other in state.bands.values():
        if other.id == band.id or other.tribe_id != site.tribe_id or other.population <= 0 or other.path:
            continue
        if points.lieux(world, site, other) <= AT:
            return None
    room = len(of_tribe(state, site.tribe_id, "cache")) < _bonus(state, site.tribe_id).caches
    return {"store": round(site.store), "cache": bool(room) and site.store >= 1}


def _strike_camp(state, site: Site) -> None:
    player = state.tribes[site.tribe_id].is_player
    room = len(of_tribe(state, site.tribe_id, "cache")) < _bonus(state, site.tribe_id).caches
    if site.store >= 1 and room:
        site.kind = "cache"
        site.founded = state.tick_count
        if player:
            # Le lieu et ce que la cache garde (deux nombres : une reserve ne
            # s'additionne pas avec celle d'un autre campement ; 2026-12-12).
            _note(state, LogKind.SURVIE, f"Campement levé ({_ground(state, site)}) : sa réserve reste en cache, {site.store:.0f}/{capacity(state, site):.0f}.", site.hex, to=site.tribe_id)
    else:
        lost = site.store
        del state.sites[site.id]
        if player:
            where = _ground(state, site)
            text = f"Campement levé ({where})." if lost < 1 else f"Campement levé ({where}) : plus de place pour une cache, {lost:.0f} vivres perdus."
            _note(state, LogKind.SURVIE, text, site.hex, to=site.tribe_id)


def _maybe_found(state, site: Site, foes: list) -> None:
    for foe in sorted(foes, key=lambda b: b.id):
        foe_tribe = state.tribes.get(foe.tribe_id)
        if foe_tribe is None:
            continue
        if foe_tribe.is_player:
            # Le joueur decide (evenement "cache trouvee") : pas de pillage
            # automatique par ses bandes.
            _offer_player_find(state, site, foe)
            return
        # En passant a cote, on la trouve parfois ; sur la case, toujours (l'IA
        # vient la chercher : ai._seek_cache).
        if site.kind == "cache" and foe.position != site.hex and state.story_rng.random() >= FIND_CHANCE:
            continue
        if guerre.at_peace(state, foe.tribe_id, site.tribe_id):
            continue
        take = min(site.store, max(0.0, stock_max(foe, state) - foe.stock))
        if take < 1:
            continue
        foe.stock += take
        site.store -= take
        diplo.add_mod(state, foe.tribe_id, site.tribe_id, "pillage", -10, actor=foe.tribe_id)
        owner = state.tribes[site.tribe_id]
        if owner.is_player:
            what = "Votre cache" if site.kind == "cache" else "La réserve de votre campement"
            # Le lieu, ce qui est pris et ce qui reste (2026-12-12 : deux
            # caches pillees ne font pas une seule ligne additionnee).
            left = f"reste {site.store:.0f}/{capacity(state, site):.0f}" if site.store >= 1 else "rien ne reste"
            _note(
                state,
                LogKind.COMBAT,
                f"{what} ({_ground(state, site)}) a été pillée par les {foe_tribe.name} : −{take:.0f} vivres, {left}.",
                site.hex,
                to=owner.id,
            )
        return


def _offer_player_find(state, site: Site, band) -> None:
    events.hook(state, "cache_trouvee", tribe_id=band.tribe_id, band_id=band.id, other=site.tribe_id, site_id=site.id)


def _note(state, kind, text: str, where=None, to: int | None = None) -> None:
    """Au journal du joueur `to` (par defaut le joueur solo)."""
    note(state, kind, text, where, to=PLAYER_TRIBE_ID if to is None else to)


# --- effets sur les bandes ----------------------------------------------------------


def sheltered(state, band) -> bool:
    return camp_at(state, band) is not None


def held_years(state, site: Site) -> int:
    """Depuis combien d'annees ce lieu est tenu. Un campement note sa SEMAINE
    (Site.founded), un village son ANNEE (villages.found) : pris pour une
    semaine, l'an 8 donnait a un village du jour l'age du monde (2026-12-21, le
    deuxieme testeur : « Un village tenu 2 ans (2/2) » coche le premier jour)."""
    if site.kind == "village":
        return max(0, state.clock.year - site.founded)
    return (state.tick_count - site.founded) // 52


def oldest_camp_years(state, tribe_id: int) -> int:
    return max((held_years(state, s) for s in of_tribe(state, tribe_id) if s.kind in ("camp", "village")), default=0)


def village_count(state, tribe_id: int) -> int:
    return len(of_tribe(state, tribe_id, "village"))


def oldest_village_years(state, tribe_id: int) -> int:
    return max((held_years(state, s) for s in of_tribe(state, tribe_id, "village")), default=0)


def site_lines(state, site: Site) -> list[str]:
    tribe = state.tribes.get(site.tribe_id)
    who = "Vous" if tribe is not None and tribe.id == state.viewer else (tribe.name if tribe else "?")
    if site.kind == "cache":
        return [f"Cache de vivres ({who})", f"Vivres : {site.store:.0f} / {capacity(state, site):.0f}"]
    if site.kind == "camp":
        years = held_years(state, site)
        lines = [f"Campement ({who})", f"Réserve : {site.store:.0f} / {capacity(state, site):.0f}"]
        lines.append(f"Tenu depuis {years} an{'s' if years > 1 else ''}" if years else "Établi cette année")
        return lines

    band = places.band_of(state, site)
    people = band.population if band is not None else 0
    return [f"Village {francais.de(places.name(site))} ({who})", f"Habitants : {people}  ·  champs {len(site.data.fields)}"]


# --- sauvegarde ----------------------------------------------------------------------


def to_json(site: Site) -> dict:
    return records.to_json(site)


def from_json(data: dict) -> Site:
    return records.from_json(Site, data)
