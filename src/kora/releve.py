"""LA RELEVE DES PEUPLES : un monde plein qui respire (2026-12-02).

Le monde a un plafond de peuples vivants (peoples.MAX_LIVING_TRIBES, 120 :
un plafond de calcul). Plein, un clan a 100 % d'independance n'avait jamais
de place pour fonder son peuple (chiefs.secede rendait 0) : dans sa partie de
l'an 48, 13 a 14 clans attendaient depuis 15 ans, l'impasse qu'il avait
refusee le 2026-09-25 ("ils devraient former leur propre village"). Ici :

  - LA RELEVE (le monde plein, et des clans qui attendent une place) :
    chaque mois, au plus un peuple de l'IA se FOND dans un autre (fuse), une
    chance de CHANCE pour chacun de ceux qui y sont prets (plus pressee quand
    beaucoup de clans attendent : chance) :
      . un TRIBUTAIRE depuis VASSAL_YEARS ans d'un suzerain de sa
        civilisation, pas plus de VASSAL_SHARE de son suzerain ni de
        VASSAL_MAX_POP personnes : il se fond dans son suzerain ;
      . un peuple TRES PETIT (moins de SMALL_POP personnes, Tribe.small_since)
        depuis SMALL_YEARS ans : il se fond dans son suzerain, sinon dans le
        plus proche peuple a village (de sa civilisation d'abord) a HOST_RANGE
        lieues au plus, au moins HOST_RATIO fois plus nombreux, en paix avec
        lui.
    Jamais un joueur, ni d'un cote ni de l'autre ; jamais un peuple en guerre,
    qui a une troupe levee, des tributaires ou une confederation. Ses gens
    rejoignent le village de l'autre (son chef y devient un ancien), son
    village et ses lieux s'effacent, ses pactes tombent ; l'autre recoit son
    grenier, son tresor, et la moitie de ses savoirs en cours (comme l'union :
    diplo.absorb). La place liberee va au clan qui attend depuis le plus
    longtemps (chiefs.has_room).
  - EN ATTENDANT : le clan qui n'a pas de place garde sa marche (secede
    l'arretait chaque mois), n'obeit plus guere, et a son rang dans la file
    (Band.waits_since, chiefs.waiting_clans, sa fiche le dit) ; apres
    WAIT_JOIN_YEARS ans sans place, il rejoint un VILLAGE FRERE (join_kin :
    un autre peuple de sa civilisation, a KIN_RANGE lieues au plus), un par
    mois dans le monde.
Le hasard est a part (situations._rand) : il ne deplace ni state.rng ni le
hasard du recit. Systeme du mois (systems.MONTHLY), juste avant les clans
(chiefs.monthly). N'importe pas pygame.
"""

from __future__ import annotations

from src.kora import francais
from src.kora import points
from src.kora import bands, battle, chiefdom, chiefs, confed, diplo, guerre, money, places, situations, tech, villages
from src.kora.gamestate import humans, is_human, note
from src.kora.log import LogKind
from src.kora import peoples
from src.kora.peoples import civ_of

SMALL_POP = 60
SMALL_YEARS = 5
VASSAL_YEARS = 15
VASSAL_SHARE = 0.4
# Un gros village tributaire ne se fond pas (il doublerait le village de son
# suzerain, entasse pour des annees).
VASSAL_MAX_POP = 250
HOST_RATIO = 2.0
HOST_RANGE = 40
# La chance d'un peuple pret, chaque mois (au plus une releve par mois) :
# quelques-unes par an dans un monde plein ; plus pressee quand des clans
# attendent (x1 + 1/4 par clan qui attend, x3 au plus).
CHANCE = 0.03
PRESSURE_PER_CLAN = 0.25
PRESSURE_MAX = 3.0
WAIT_JOIN_YEARS = 5
KIN_RANGE = villages.UNREST_JOIN_RANGE


def chance(state) -> float:
    """La chance du mois de chaque peuple pret a se fondre."""
    waiting = len(chiefs.waiting_clans(state))
    return CHANCE * min(PRESSURE_MAX, 1.0 + PRESSURE_PER_CLAN * waiting)


def monthly(state) -> None:
    pops: dict[int, int] = {}
    for b in state.bands.values():
        if b.population > 0:
            pops[b.tribe_id] = pops.get(b.tribe_id, 0) + b.population
    _track_small(state, pops)
    # Seulement quand il le faut : le monde plein et des clans qui attendent
    # (on n'efface pas un village pour une place que personne ne prendra).
    if len(pops) >= peoples.MAX_LIVING_TRIBES and chiefs.waiting_clans(state):
        ready = candidates(state, pops)
        odds = chance(state) if ready else 0.0
        for target, host, why in ready:
            if situations._rand(state, "releve", target) < odds:
                fuse(state, host, target, why)
                break
    _kin_join(state)


def _track_small(state, pops: dict) -> None:
    """Depuis quand chaque peuple vivant est tres petit."""
    for tid in sorted(pops):
        tribe = state.tribes.get(tid)
        if tribe is None:
            continue
        if pops[tid] < SMALL_POP:
            if tribe.small_since < 0:
                tribe.small_since = state.tick_count
        elif tribe.small_since >= 0:
            tribe.small_since = -1


def _home(state, tid: int):
    """La bande du village d'un peuple (None : pas de village)."""
    for site in sorted((s for s in state.sites.values() if s.kind == "village" and s.tribe_id == tid), key=lambda s: s.id):
        band = places.band_of(state, site)
        if band is not None and band.population > 0 and not battle.in_battle(state, band):
            return band
    return None


def _quiet(state, tid: int) -> bool:
    """Un peuple qui peut se fondre : ni guerre, ni troupe, ni bataille, ni
    tributaires, ni confederation."""
    if guerre.wars_of(state, tid) or chiefdom.vassals_of(state, tid) or len(confed.members(state, tid)) > 1:
        return False
    for b in state.bands.values():
        if b.tribe_id == tid and b.population > 0 and (b.kind == "armee" or battle.in_battle(state, b)):
            return False
    return True


def vassal_years(state, tid: int, lord: int) -> float:
    since = min((p.since for p in diplo.pacts_between(state, tid, lord) if p.kind == "vassal" and p.payer == tid), default=None)
    return 0.0 if since is None else (state.tick_count - since) / 52.0


def _main_band(state, tid: int):
    heart = chiefs.chief_band(state, tid)
    if heart is not None and heart.population > 0:
        return heart
    mine = [b for b in state.bands.values() if b.tribe_id == tid and b.population > 0]
    return max(mine, key=lambda b: (b.population, -b.id)) if mine else None


def candidates(state, pops: dict) -> list:
    """Les peuples prets a se fondre : [(peuple, celui qui l'accueille,
    raison)], raison "tribut" ou "petit"."""
    out = []
    for tid in sorted(pops):
        tribe = state.tribes.get(tid)
        if tribe is None or tribe.is_player or is_human(state, tid) or not _quiet(state, tid):
            continue
        lord = chiefdom.overlord_of(state, tid)
        if lord and (is_human(state, lord) or lord not in pops):
            # Le tributaire d'un joueur reste le sien.
            continue
        if (
            lord
            and civ_of(state, state.tribes[lord]) == civ_of(state, tribe)
            and vassal_years(state, tid, lord) >= VASSAL_YEARS
            and pops[tid] <= min(VASSAL_MAX_POP, VASSAL_SHARE * pops[lord])
            and _home(state, lord) is not None
        ):
            out.append((tid, lord, "tribut"))
            continue
        if tribe.small_since >= 0 and state.tick_count - tribe.small_since >= SMALL_YEARS * 52:
            host = _host_for_small(state, tid, pops, lord)
            if host:
                out.append((tid, host, "petit"))
    return out


def _host_for_small(state, tid: int, pops: dict, lord: int) -> int:
    """Qui accueille un tres petit peuple : son suzerain, sinon le plus proche
    peuple a village (de sa civilisation d'abord), assez grand, en paix."""
    need = HOST_RATIO * pops[tid]
    if lord:
        return lord if pops.get(lord, 0) >= need and _home(state, lord) is not None else 0
    me = _main_band(state, tid)
    if me is None:
        return 0
    civ = civ_of(state, state.tribes[tid])
    best = None
    for h in sorted(pops):
        if h == tid or pops[h] < need or is_human(state, h) or state.tribes[h].is_player:
            continue
        same = civ_of(state, state.tribes[h]) == civ
        if not same and not diplo.in_contact(state, tid, h):
            continue
        if guerre.declared_war(state, tid, h) or diplo._recent_raid(state, tid, h, 52) is not None or diplo._recent_raid(state, h, tid, 52) is not None:
            continue
        home = _home(state, h)
        if home is None:
            continue
        d = points.lieux(state.world, me, home)
        if d > HOST_RANGE:
            continue
        key = (0 if same else 1, d, h)
        if best is None or key < best[0]:
            best = (key, h)
    return best[1] if best else 0


def fuse(state, host: int, target: int, why: str = "") -> bool:
    """La releve : `target` se fond dans `host` (un peuple a village). Rend
    True si c'est fait."""
    home = _home(state, host)
    if home is None or target == host or target not in state.tribes:
        return False
    t, h = state.tribes[target], state.tribes[host]
    years = vassal_years(state, target, host)
    gone = sorted((b for b in state.bands.values() if b.tribe_id == target and b.population > 0), key=lambda b: b.id)
    people = sum(b.population for b in gone)
    lost_sites = sorted(s.id for s in state.sites.values() if s.tribe_id == target)
    for band in gone:
        # Les familles viennent vivre au village de l'autre ; leur chef y
        # devient un ancien (chiefs.on_merge).
        band.village = 0
        bands._absorb(state, home, band)
    for sid in lost_sites:
        state.sites.pop(sid, None)
    # Ce qu'ils savaient et qu'on ne sait pas : la moitie du chemin (l'union).
    for k in sorted(t.knowledge - h.knowledge):
        if k in tech.TECHS:
            h.progress[k] = max(h.progress.get(k, 0.0), tech.TECHS[k].cost * 0.5)
    h.granary += t.granary
    t.granary = 0.0
    if t.money > 0:
        money.earn(state, host, "tribut", t.money)
        t.money = 0.0
    t.small_since = -1
    chiefs.after_absorb(state, host, target)
    diplo.forget(state, target)
    site = places.site_of(state, home)
    where = places.name(site) if site is not None else "leur village"
    if why == "tribut":
        text = (
            f"Tributaires des {h.name} depuis {francais.nombre(round(years), 'an')}, les {t.name} se fondent en eux : leurs familles "
            f"({people} personnes) s'installent à {where}. Leur nom s'efface ; une place se libère dans le monde."
        )
    else:
        text = (
            f"Trop peu nombreux depuis des années, les {t.name} ({people} personnes) se fondent dans les {h.name}, "
            f"à {where}. Leur nom s'efface ; une place se libère dans le monde."
        )
    for me in humans(state):
        if diplo.in_contact(state, me, target) or diplo.in_contact(state, me, host):
            note(state, LogKind.POLITIQUE, text, site.hex if site is not None else None, to=me)
    return True


def _kin_join(state) -> None:
    """Un clan qui attend depuis WAIT_JOIN_YEARS ans rejoint un village frere
    (un par mois dans le monde, le plus ancien d'abord)."""
    for band in chiefs.waiting_clans(state):
        if state.tick_count - band.waits_since < WAIT_JOIN_YEARS * 52:
            return
        if join_kin(state, band):
            return


def join_kin(state, band) -> bool:
    """Faute de place pour fonder son peuple, le clan rejoint le village frere
    le plus proche : un autre peuple de sa civilisation, a KIN_RANGE lieues au
    plus, qui ne lui fait pas la guerre. Rend True s'il l'a rejoint."""
    if band.retreating or battle.in_battle(state, band):
        return False
    parent = state.tribes.get(band.tribe_id)
    if parent is None:
        return False
    civ = civ_of(state, parent)
    best = None
    for site in sorted((s for s in state.sites.values() if s.kind == "village"), key=lambda s: s.id):
        other = places.band_of(state, site)
        if other is None or other.population <= 0 or other.tribe_id == band.tribe_id or battle.in_battle(state, other):
            continue
        kin = state.tribes.get(other.tribe_id)
        if kin is None or civ_of(state, kin) != civ:
            continue
        if guerre.declared_war(state, parent.id, kin.id) or diplo._recent_raid(state, parent.id, kin.id, 52) is not None or diplo._recent_raid(state, kin.id, parent.id, 52) is not None:
            continue
        d = points.lieux(state.world, other, band)
        if d <= KIN_RANGE and (best is None or (d, other.id) < best[0]):
            best = ((d, other.id), other, site)
    if best is None:
        return False
    _key, home, site = best
    kin = state.tribes[home.tribe_id]
    years = (state.tick_count - band.waits_since) // 52
    who = band.leader.name if band.leader is not None else "un clan"
    n = band.population
    if parent.heir and band.leader is not None and parent.heir == band.leader.pid:
        parent.heir = 0
    band.waits_since = -1
    bands._absorb(state, home, band)
    where = places.name(site)
    if is_human(state, parent.id):
        note(
            state,
            LogKind.POLITIQUE,
            f"Faute de place pour fonder son village depuis {years} an{'s' if years > 1 else ''}, le clan {francais.de(who)} ({n} personnes) "
            f"rejoint {where}, chez les {kin.name}, de votre civilisation.",
            site.hex,
            to=parent.id,
        )
    if is_human(state, kin.id):
        note(state, LogKind.POLITIQUE, f"Le clan de {who}, des {parent.name}, s'installe à {where} ({n} personnes) : il n'avait pas de place pour fonder le sien.", site.hex, to=kin.id)
    return True
