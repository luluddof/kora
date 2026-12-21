"""LE GRAIN DES DISETTES : l'argent sauve des vies.

Un village en DISETTE (moins de DEARTH_WEEKS semaines de vivres, ou la faim
ce mois-ci) ACHETE DU GRAIN a un peuple qui en a de trop : un partenaire
(accord commercial), un allie, un peuple de son pays (suzerain, tributaire,
confedere) - meme sans route ouverte, a portee de porteurs (deux fois la
portee des routes, goods.trade_range). Les deux peuples connaissent les
Valeurs d'echange (un tresor : money.py) ; ils ne sont pas en guerre.

  Combien : de quoi remplir GRAIN_WEEKS semaines de vivres du village, ce
    que le vendeur peut ceder (au-dela de KEEP_WEEKS semaines de reserve
    dans chacun de ses villages, SELL_KEEP au creux d'avant la recolte, tout le
    monde mangeant a sa faim) et ce que le tresor peut payer. On ne vend pas le
    pain dont on se prive (2026-12-21).
  Le prix : plus cher que le marche (money.VPS vivres pour un sicle) :
    un sicle ne donne plus que VPS / (MARKUP + SCARCITY x la part de ce que
    le vendeur a de trop qu'on lui prend + WINTER en hiver) vivres.
    Plus on lui prend, plus c'est cher : le grain est rare.
  Le vendeur gagne les sicles ; l'acheteur s'en souvient (+5, sans cumuler).

L'IA : un village IA qui a faim (ou moins d'AI_DEARTH_WEEKS semaine de
vivres) achete s'il a de quoi (money.reserve n'est pas garde : on sauve
d'abord des vies) ; un peuple IA
vend tant que l'acheteur ne lui est pas hostile (relation >= SELL_RELATION).
Tout passe par commands.py ("grain"). N'importe pas pygame.
"""

from __future__ import annotations

import math

from src.kora import points
from src.kora import chiefdom, diplo, goods, money, places, siege, systems, villages
from src.kora.bands import stock_max
from src.kora.gamestate import is_human, note
from src.kora.log import LogKind
from src.kora.types import Season
from src.kora import guerre

DEARTH_WEEKS = 3
AI_DEARTH_WEEKS = 1
# LA DISETTE EN VUE : le grenier ne tiendra pas jusqu'a la recolte, a son
# CREUX (villages.food_low : le point le plus bas avant la recolte). On
# achete AVANT la crise, moins cher (PLANNED_MARKUP au lieu de MARKUP : on
# n'est pas aux abois), de quoi passer le creux avec PLAN_MARGIN semaines
# d'avance. L'IA le fait une fois par PLAN_EVERY semaines.
PLANNED_MARKUP = 1.15
PLAN_MARGIN = 2.0
PLAN_EVERY = 4
GRAIN_WEEKS = 8
KEEP_WEEKS = 10
SELL_KEEP = 6.0
MARKUP = 1.5
SCARCITY = 1.0
WINTER = 0.5
SELL_RELATION = -10
GRATITUDE = 5
MIN_BUY = 10.0
REACH = 2


def shortfall(state, band) -> float:
    """La disette en vue : les semaines de vivres qui manqueront au CREUX,
    le point le plus bas du grenier avant la prochaine recolte
    (villages.food_low ; 0 : le grenier tiendra). sim.band_hunger et l'ecran
    du village la lisent."""
    if band is None or not band.village or band.population <= 0:
        return 0.0
    site = places.site_of(state, band)
    if site is None:
        return 0.0
    return max(0.0, -villages.food_low(state, site, band)[1])


def in_dearth(state, band) -> bool:
    if band is None or not band.village or band.population <= 0:
        return False
    return band.famine_in_period or band.stock < DEARTH_WEEKS * band.population


def _knows_money(state, tid: int) -> bool:
    return money.has_money(state, tid)


def sellers(state, tid: int) -> list[int]:
    """Les peuples qui pourraient lui vendre du grain."""
    country = chiefdom.country(state, tid)
    settled = goods.village_tribes(state)
    out = []
    for other in sorted(state.tribes):
        if other == tid or other not in settled or not _knows_money(state, other):
            continue
        linked = other in country or diplo.has_pact(state, tid, other, "commerce") or diplo.allied(state, tid, other)
        if not linked:
            continue
        if siege.at_war(state, tid, other) or guerre.declared_war(state, tid, other):
            continue
        if diplo.relation(state, other, tid) < SELL_RELATION:
            continue
        out.append(other)
    return out


def spare(state, seller: int) -> float:
    """Ce que le vendeur peut ceder (au-dela de KEEP_WEEKS semaines)."""
    return sum(_can_give(state, band) for band in goods._food_spare(state, seller))


def _can_give(state, band) -> float:
    """Ce qu'un village vendeur cede : au-dela de KEEP_WEEKS semaines ; rien
    s'il est en disette ; et jamais ce qui ferait descendre son creux sous
    SELL_KEEP semaines, compte SANS le rationnement (2026-12-21, le testeur : il
    rationnait, son creux paraissait bon, et ses allies emportaient tout ce
    qu'il epargnait : 2831 vivres, puis 14 morts). Le meme filtre pour spare (ce
    qu'on annonce) et buy (ce qu'on prend)."""
    site = places.site_of(state, band)
    if site is None or in_dearth(state, band):
        return 0.0
    most = band.stock - KEEP_WEEKS * band.population
    if most <= 0:
        return 0.0
    return max(0.0, min(most, (villages.low_unrationed(state, site, band) - SELL_KEEP) * band.population))


def _near(state, site, seller: int) -> bool:
    reach = goods.trade_range(state, site.tribe_id, seller) * REACH
    return any(points.lieux(state.world, site, s) <= reach for s in goods._village_sites(state, seller))


def _markup(state, site, take: float, have: float, planned: bool = False) -> float:
    m = (PLANNED_MARKUP if planned else MARKUP) + SCARCITY * (take / have if have > 0 else 1.0)
    if state.world.hex_season(site.hex) is Season.HIVER:
        m += WINTER
    return m


def quote(state, tid: int, site_id: int) -> dict:
    """{"seller", "vivres", "sicles", "per_sicle", "why"} : le meilleur achat
    possible pour ce village ("why" : pourquoi rien, sinon "")."""
    out = {"seller": 0, "vivres": 0.0, "sicles": 0.0, "per_sicle": 0.0, "why": ""}
    site = state.sites.get(site_id)
    band = places.band_of(state, site) if site is not None else None
    if band is None or site.tribe_id != tid:
        out["why"] = "Pas votre village"
        return out
    if not _knows_money(state, tid):
        out["why"] = "Il faut un trésor (Valeurs d'échange) pour acheter du grain"
        return out
    room = stock_max(band, state) - band.stock
    planned = not in_dearth(state, band)
    if planned:
        # La soudure en vue : de quoi passer le creux d'avant la recolte
        # (villages.food_low) avec PLAN_MARGIN semaines de vivres
        # (decisions.py : "Acheter du grain").
        margin = villages.food_low(state, site, band)[1]
        if margin >= PLAN_MARGIN:
            out["why"] = f"Pas de disette : le village a plus de {DEARTH_WEEKS} semaines de vivres, et tiendra jusqu'à la récolte"
            return out
        want = min((PLAN_MARGIN - margin) * band.population, room)
    else:
        want = min(GRAIN_WEEKS * band.population - band.stock, room)
    out["planned"] = planned
    if want < MIN_BUY:
        out["why"] = "Le grenier est plein"
        return out
    tribe = state.tribes[tid]
    best = None
    for other in sellers(state, tid):
        if not _near(state, site, other):
            continue
        have = spare(state, other)
        if have < MIN_BUY:
            continue
        take = min(want, have)
        m = _markup(state, site, take, have, planned)
        cost = take * m / money.VPS
        if cost > tribe.money:
            take = tribe.money * money.VPS / m
            cost = tribe.money
        if take < MIN_BUY:
            continue
        rate = take / cost if cost > 0 else 0.0
        key = (-rate, -take, other)
        if best is None or key < best[0]:
            best = (key, other, take, cost, rate)
    if best is None:
        if not sellers(state, tid):
            out["why"] = "Aucun partenaire, allié ni peuple de votre pays n'a de trésor"
        elif tribe.money * money.VPS / (MARKUP + SCARCITY) < MIN_BUY:
            out["why"] = "Le trésor est vide"
        else:
            out["why"] = "Personne à portée n'a de grain de trop"
        return out
    _key, other, take, cost, rate = best
    # Arrondis vers le bas, bornes : jamais plus que le tresor (un achat
    # limite par le tresor le laissait a -0,003), ni plus que le vendeur n'a.
    out.update(seller=other, vivres=math.floor(take * 10) / 10, sicles=min(round(cost, 2), tribe.money), per_sicle=round(rate, 1))
    return out


def buy(state, tid: int, site_id: int) -> str:
    """Acheter : rend "" ou pourquoi c'est impossible."""
    q = quote(state, tid, site_id)
    if q["why"]:
        return q["why"]
    site = state.sites[site_id]
    band = places.band_of(state, site)
    seller = q["seller"]
    take, cost = q["vivres"], q["sicles"]
    # Le grain quitte les greniers du vendeur, les mieux pourvus d'abord.
    left = take
    for b in sorted(goods._food_spare(state, seller), key=lambda b: (-(b.stock - KEEP_WEEKS * b.population), b.id)):
        # Le meme filtre que spare : pas un village en disette, ni qui la
        # voit venir (son creux), ni au-dela de ce qu'il peut ceder.
        give = min(left, _can_give(state, b))
        if give <= 0:
            continue
        b.stock -= give
        left -= give
        if left <= 1e-9:
            break
    got = take - max(0.0, left)
    band.stock = min(stock_max(band, state), band.stock + got)
    buyer = state.tribes[tid]
    # On ne paie que ce qui est venu, jamais plus que le tresor.
    if got < take:
        cost = cost * got / take if take > 0 else 0.0
    cost = min(cost, buyer.money)
    buyer.money -= cost
    money.book(state, tid, "grain", -cost)
    money.earn(state, seller, "grain", cost)
    diplo.add_mod(state, tid, seller, "grain", GRATITUDE, actor=seller)
    sname, bname = state.tribes[seller].name, buyer.name
    if is_human(state, tid):
        price = f"{cost:.1f}".replace(".", ",")
        note(state, LogKind.SURVIE, f"{places.name(site)} achète {got:.0f} vivres de grain aux {sname} pour {price} sicles.", site.hex, to=tid)
    if is_human(state, seller):
        price = f"{cost:.1f}".replace(".", ",")
        note(state, LogKind.POLITIQUE, f"Les {bname}, en disette, vous achètent {got:.0f} vivres de grain : {price} sicles.", site.hex, to=seller)
    return ""


def ai_weekly(state) -> None:
    """Les villages IA en disette achetent du grain s'ils le peuvent."""
    systems.drive(ai_weekly_steps(state))


def ai_weekly_steps(state):
    """ai_weekly en morceaux (sim._week_steps) : un village a la fois."""
    for site in sorted(state.sites.values(), key=lambda s: s.id):
        yield
        if site.kind != "village":
            continue
        tribe = state.tribes.get(site.tribe_id)
        if tribe is None or tribe.is_player or not _knows_money(state, tribe.id):
            continue
        band = places.band_of(state, site)
        if band is None or tribe.money < 1.0:
            continue
        # La vraie faim (ou moins d'AI_DEARTH_WEEKS de vivres) : tout de suite.
        if band.famine_in_period or band.stock < AI_DEARTH_WEEKS * band.population:
            buy(state, tribe.id, site.id)
        # La disette en vue : l'intendant achete d'avance (moins cher).
        elif (state.tick_count + site.id) % PLAN_EVERY == 0 and shortfall(state, band) > 0:
            buy(state, tribe.id, site.id)


def tip_lines(state, tid: int, site_id: int) -> list[str]:
    """Pour la tuile du grenier (ecran du village)."""
    q = quote(state, tid, site_id)
    if q["why"]:
        return [q["why"]]
    sname = state.tribes[q["seller"]].name
    out = [f"Acheter du grain aux {sname} : {q['vivres']:.0f} vivres pour {q['sicles']:.1f} sicles".replace(".", ",")]
    if q.get("planned"):
        site = state.sites[site_id]
        n = round(shortfall(state, places.band_of(state, site)))
        lack = f"{n} semaine{'s' if n > 1 else ''}" if n >= 1 else "moins d'une semaine"
        out.append(
            f"Disette en vue : il manquera {lack} de vivres avant la récolte. "
            "Acheté d'avance, le grain coûte moins cher qu'en pleine disette."
        )
    out.append(f"{q['per_sicle']:.1f} vivres le sicle (le marché : {money.VPS:.0f}) : plus cher que le marché, et plus encore si l'on prend beaucoup de ce qu'ils ont de trop ou en hiver".replace(".", ","))
    return out
