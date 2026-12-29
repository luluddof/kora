"""Diplomatie : contacts, relations, pactes, propositions, diffusion.

Relation entre deux peuples en contact : de -100 a +100, somme de raisons
lisibles (Mod), chacune avec sa valeur et son usure mensuelle, plus des
raisons "du moment" recalculees (terres qui se chevauchent, pactes,
ennemi commun). La relation est la meme dans les deux sens ; le libelle
d'une raison depend de qui l'a causee (actor).

Pactes : treve (2 ans), alliance (sans fin), tribut (2 ans, le payeur
donne une semaine de vivres par saison). Raider un peuple avec qui l'on
a un pacte : trahison.

LA GUERRE DECLAREE (qui est en paix, qui est en guerre, les buts, la
lassitude, la fin) : guerre.py ; ici, les pactes qui la font tomber
(drop_for_war, add_pact).

Propositions : evaluate() rend le score de l'autre peuple et ses raisons
(le panneau les montre AVANT de cliquer), perform() l'execute.
Diffusion : un savoir connu d'un voisin en contact (pas ennemi) s'apprend
plus vite, ses semaines vecues comptent double (tech.py).
N'importe ni pygame ni render.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src.kora import francais
from src.kora import points
from src.kora import approach, battle, chiefdom, chiefs, confed, events, goods, influence, money, population, systems, tech
from src.kora.log import LogKind
# Les donnees (contacts, relations, pactes, routes) : types.py.
from src.kora.types import Diplomacy, Mod, Pact, TradeRoute  # noqa: F401
from src.kora.types import stay_order
from src.kora.gamestate import PLAYER_TRIBE_ID, note
from src.kora.peoples import culture_of, living_tribe_ids
from src.kora.vision import is_visible
from src.kora.bands import gain_prestige, stock_max
from src.kora import guerre

CONTACT_RANGE = 16
NEIGHBOR_RANGE = 40
TRUCE_WEEKS = 104
TRIBUTE_WEEKS = 104
TRIBUTE_EVERY = 13
GIFT_RANGE = 30
GIFT_SIZES = (50, 150, 400)
# Les presents en sicles (money.py) : pas besoin d'une bande a cote, des
# envoyes les portent ; un peuple sans argent n'y voit que des parures
# (moitie moins).
PRESENT_SIZES = (5, 15, 40)
PRESENT_NO_MONEY = 0.5
AI_PRESENT = 5
INVITE_COST = 10
BETRAYAL_PRESTIGE = 10
DIFFUSE_NEIGHBOR = 0.35
DIFFUSE_ALLY = 0.70
DIFFUSE_CAP = 1.0
OFFER_COOLDOWN = 26

# key -> (vu par celui qui a agi, vu par l'autre, usure par mois)
MOD_TEXT = {
    "raid": ("Vous les avez attaqués", "Ils vous ont attaqués", 1.0),
    "accrochage": ("Accrochage", "Accrochage", 1.0),
    "cadeau": ("Vos cadeaux", "Leurs cadeaux", 1.0),
    "meme_souche": ("Même souche", "Même souche", 0.2),
    "separation": ("Séparation", "Séparation", 0.5),
    "en_freres": ("Quittés en frères", "Quittés en frères", 0.2),
    "trahison": ("Vous les avez trahis", "Ils vous ont trahis", 0.4),
    "reputation": ("Votre réputation de traître", "Leur réputation de traîtres", 0.3),
    "mariage": ("Mariages entre vos chefs", "Mariages entre vos chefs", 0.3),
    "pillage": ("Vous avez pillé leurs vivres", "Ils ont pillé vos vivres", 1.0),
    "tribut_refuse": ("Ils ont refusé votre tribut", "Vous avez refusé leur tribut", 0.8),
    "debauchage": ("Vous avez pris leurs gens", "Ils ont pris vos gens", 0.6),
    "rupture": ("Vous avez rompu un pacte", "Ils ont rompu un pacte", 0.6),
    "accueil": ("Vous les avez bien accueillis", "Ils vous ont bien accueillis", 0.8),
    "chasses": ("Vous les avez chassés", "Ils vous ont chassés", 0.8),
    "entraide": ("Entraide", "Entraide", 0.6),
    # Le grain des disettes (grain.py) : on s'en souvient, sans cumuler.
    "grain": ("Vous leur avez vendu du grain dans la disette", "Ils vous ont vendu du grain dans la disette", 0.5),
    "echanges": ("Échanges réguliers", "Échanges réguliers", 0.3),
    "route_fermee": ("Vous avez fermé une de leurs routes", "Ils ont fermé une de vos routes", 0.5),
    # Le pillage d'une route de commerce (decisions.py).
    "routes_pillees": ("Vous avez pillé leurs porteurs", "Ils ont pillé vos porteurs", 0.5),
    # Les champs ravages (ravage.py).
    "ravage": ("Vous avez ravagé leurs champs", "Ils ont ravagé vos champs", 0.5),
    "union_refusee": ("Union refusée", "Union refusée", 0.8),
    # Les situations (situations.py).
    "passage": ("Rivaux au grand passage", "Rivaux au grand passage", 0.5),
    "chasse_partagee": ("Vous leur avez laissé la chasse", "Ils vous ont laissé la chasse", 0.5),
    "rassemblement": ("Le rassemblement des clans", "Le rassemblement des clans", 0.3),
    "carrefour": ("Ils passent par vous", "Vous passez par eux", 0.3),
    "intimidation": ("Vous les avez menacés", "Ils vous ont menacés", 0.6),
    "domination": ("Vous dominez la vallée", "Ils dominent la vallée", 0.2),
    "monument": ("Vous les avez reçus au pied du monument", "Ils vous ont reçus au pied de leur monument", 0.3),
    "brade": ("Vous leur avez cédé vos surplus", "Ils vous ont cédé leurs surplus", 0.5),
    "soutien": ("Vous les avez soutenus dans l'effondrement", "Ils vous ont soutenus dans l'effondrement", 0.3),
    "soumis": ("Vous les avez soumis", "Ils vous ont soumis", 0.2),
    "revolte": ("Ils se sont révoltés", "Vous vous êtes révoltés", 0.3),
    "affranchi": ("Vous les avez affranchis", "Ils vous ont affranchis", 0.2),
    "protection": ("Ils sont sous votre protection", "Vous êtes sous leur protection", 0.2),
    # Les grandes chefferies.
    "festin": ("Ils ont mangé à votre table", "Vous avez mangé à leur table", 0.4),
    "oblige": ("Vos dons les obligent", "Leurs dons vous obligent", 0.5),
    "freres": ("Un village né du vôtre", "Votre village est né du leur", 0.1),
    # La confederation (confed.py).
    "raid_confedere": ("Vous avez attaqué leurs confédérés", "Ils ont attaqué vos confédérés", 1.0),
    "raid_pays": ("Vous avez attaqué leur pays", "Ils ont attaqué votre pays", 1.0),
    "confed_refusee": ("Confédération refusée", "Confédération refusée", 0.8),
    # La guerre declaree.
    "guerre_declaree": ("Vous leur avez déclaré la guerre", "Ils vous ont déclaré la guerre", 0.5),
    "agresseur": ("Vous avez déclaré une guerre sans motif", "Ils ont déclaré une guerre sans motif", 0.3),
}


def pair(a: int, b: int) -> tuple[int, int]:
    return (a, b) if a < b else (b, a)


def of(state) -> Diplomacy:
    d = getattr(state, "diplo", None)
    if d is None:
        d = Diplomacy()
        state.diplo = d
    return d


def copy_diplo(d: Diplomacy) -> Diplomacy:
    return Diplomacy(
        contacts=set(d.contacts),
        mods={k: [Mod(m.key, m.value, m.actor, m.year) for m in v] for k, v in d.mods.items()},
        pacts={k: [Pact(p.kind, p.since, p.until, p.payer, p.paid) for p in v] for k, v in d.pacts.items()},
        cooldown=dict(d.cooldown),
        casus=dict(d.casus),
        betrayed=dict(d.betrayed),
        raids=dict(d.raids),
        neighbors={k: list(v) for k, v in d.neighbors.items()},
        routes=[TradeRoute(**vars(r)) for r in d.routes],
        casus_why=dict(d.casus_why),
        goals=dict(d.goals),
        scores=dict(d.scores),
    )


# --- contacts -------------------------------------------------------------------


def in_contact(state, a: int, b: int) -> bool:
    return a != b and pair(a, b) in of(state).contacts


def contacts_of(state, tid: int) -> list[int]:
    out = []
    for a, b in of(state).contacts:
        if a == tid and b in state.tribes:
            out.append(b)
        elif b == tid and a in state.tribes:
            out.append(a)
    return sorted(out)


def contact_count(state, tid: int) -> int:
    alive = _living(state)
    return sum(1 for t in contacts_of(state, tid) if t in alive)


def friend_count(state, tid: int) -> int:
    return sum(1 for t in contacts_of(state, tid) if relation(state, tid, t) >= 20)


def ally_count(state, tid: int) -> int:
    return sum(1 for t in contacts_of(state, tid) if allied(state, tid, t))


def _living(state) -> set[int]:
    return living_tribe_ids(state)


def make_contact(state, a: int, b: int, quiet: bool = False) -> bool:
    if a == b or a not in state.tribes or b not in state.tribes:
        return False
    key = pair(a, b)
    d = of(state)
    if key in d.contacts:
        return False
    d.contacts.add(key)
    # Chaque joueur de la paire (deux, si deux joueurs se rencontrent).
    for player in [t for t in (a, b) if state.tribes[t].is_player]:
        if quiet:
            break
        other = b if player == a else a
        _note(state, LogKind.POLITIQUE, f"Premier contact avec les {state.tribes[other].name}.", to=player)
        found = gift_carrier(state, player, other)
        band_id = found[0].id if found is not None else next(
            (x.id for x in sorted(state.bands.values(), key=lambda x: x.id) if x.tribe_id == player), 0
        )
        events.hook(state, "contact", tribe_id=player, band_id=band_id, other=other)
    return True


def update_contacts(state) -> None:
    """Deux peuples dont des bandes se sont approchees (16 cases), ou dont
    les zones se touchent, se connaissent desormais."""
    systems.drive(update_contacts_steps(state))


def update_contacts_steps(state):
    """update_contacts en morceaux : un peuple (et tous ceux d'apres) a la
    fois."""
    alive = _living(state)
    bands = [b for b in sorted(state.bands.values(), key=lambda b: b.id) if b.population > 0]
    by_tribe: dict[int, list] = {}
    for b in bands:
        by_tribe.setdefault(b.tribe_id, []).append(b)
    tids = sorted(t for t in by_tribe if t in alive)
    d = of(state)
    world = state.world
    for i, a in enumerate(tids):
        yield
        for b in tids[i + 1 :]:
            if (a, b) in d.contacts:
                continue
            if influence.touchent(state, a, b) or any(
                points.lieux(world, x, y) <= CONTACT_RANGE
                for x in by_tribe[a]
                for y in by_tribe[b]
            ):
                make_contact(state, a, b)


# --- relation ---------------------------------------------------------------------


def add_mod(state, a: int, b: int, key: str, value: float, actor: int = 0) -> None:
    if a == b or a not in state.tribes or b not in state.tribes:
        return
    d = of(state)
    k = pair(a, b)
    mods = d.mods.setdefault(k, [])
    same = next((m for m in mods if m.key == key and m.actor == actor), None)
    if same is not None and key in ("cadeau", "pillage", "raid", "accrochage", "entraide", "echanges"):
        # Les raisons de meme nature s'additionnent, avec un plafond.
        same.value = max(-60.0, min(40.0, same.value + value))
        same.year = state.clock.year
    elif same is not None:
        same.value = value if abs(value) > abs(same.value) else same.value
        same.year = state.clock.year
    else:
        mods.append(Mod(key, float(value), actor, state.clock.year))


def pacts_between(state, a: int, b: int) -> list[Pact]:
    return of(state).pacts.get(pair(a, b), [])


def has_pact(state, a: int, b: int, kind: str | None = None) -> bool:
    """Un pacte (kind None : un pacte de paix, pas la guerre)."""
    if kind is None:
        return any(p.kind != guerre.WAR for p in pacts_between(state, a, b))
    return any(p.kind == kind for p in pacts_between(state, a, b))


def allied(state, a: int, b: int) -> bool:
    return has_pact(state, a, b, "alliance")


# Les pactes qui empechent la guerre : l'accord commercial n'en est pas un
# (des partenaires peuvent se brouiller ; la guerre le fait tomber).
PEACE_PACTS = ("treve", "alliance", "tribut", "vassal", "confederation")


def peace_pact(state, a: int, b: int) -> bool:
    return any(p.kind in PEACE_PACTS for p in pacts_between(state, a, b))


def _base(state, a: int, b: int) -> list[tuple[str, float]]:
    """Raisons sans l'ennemi commun (qui a besoin des autres relations)."""
    d = of(state)
    out: list[tuple[str, float]] = []
    for m in d.mods.get(pair(a, b), []):
        text = MOD_TEXT.get(m.key, (m.key, m.key, 1.0))
        label = text[0] if m.actor == a else text[1] if m.actor == b else text[0]
        out.append((label, m.value))
    shared = getattr(state, "overlap", {}).get(pair(a, b), 0)
    if shared and not allied(state, a, b):
        out.append(("Terres qui se chevauchent", -min(25.0, shared / 3.0)))
    for p in pacts_between(state, a, b):
        if p.kind == guerre.WAR:
            out.append(("En guerre", -20.0))
        elif p.kind == "treve":
            out.append(("Trêve", 10.0))
        elif p.kind == "alliance":
            out.append(("Alliance", 25.0))
        elif p.kind == "tribut":
            out.append(("Tribut", -5.0))
        elif p.kind == "vassal":
            out.append(("Suzerain et tributaire", -8.0))
        elif p.kind == "commerce":
            out.append(("Accord commercial", 8.0))
        elif p.kind == confed.KIND:
            out.append(("Même confédération", 20.0))
    # Villages freres : la meme civilisation, ou suzerain et tributaire.
    if chiefdom.is_kin(state, a, b) or chiefdom.is_kin(state, b, a):
        out.append(("Villages frères", 15.0))
    for t in (a, b):
        chief = _chief_traits(state, t)
        if "querelleur" in chief:
            out.append(("Chef querelleur", -5.0))
        if "genereux" in chief:
            out.append(("Chef généreux", 3.0))
        if approach.of(state, t) == "conquerant":
            out.append(("Chef conquérant", -4.0))
    return out


def _chief_traits(state, tid: int) -> tuple:
    person = chiefs.chief_of(state, tid)
    return person.traits if person is not None else ()


def _clamp(v: float) -> float:
    return max(-100.0, min(100.0, v))


def base_relation(state, a: int, b: int) -> float:
    memo = getattr(state, "rel_memo", None)
    if memo is not None:
        key = ("b", a, b)
        hit = memo.get(key)
        if hit is None:
            hit = memo[key] = _clamp(sum(v for _l, v in _base(state, a, b)))
        return hit
    return _clamp(sum(v for _l, v in _base(state, a, b)))


class frozen_relations:
    """Le temps d'une phase ou aucune relation ne change (decisions de l'IA,
    apprentissage, voisinages du mois), on garde les relations calculees.
    Meme resultat, beaucoup moins de calcul quand les peuples sont nombreux."""

    def __init__(self, state):
        self.state = state
        self.owner = False

    def __enter__(self):
        if getattr(self.state, "rel_memo", None) is None:
            self.state.rel_memo = {}
            self.owner = True
        return self

    def __exit__(self, *exc):
        if self.owner:
            self.state.rel_memo = None
        return False


def reasons(state, a: int, b: int) -> list[tuple[str, float]]:
    """Raisons de la relation, vues par a, de la plus forte a la plus faible."""
    out = _base(state, a, b)
    if _common_enemy(state, a, b):
        out.append(("Ennemi commun", 10.0))
    out = [(label, v) for label, v in out if abs(v) >= 0.5]
    out.sort(key=lambda it: -abs(it[1]))
    return out


def _common_enemy(state, a: int, b: int) -> bool:
    for t in contacts_of(state, a):
        if t == b or not in_contact(state, b, t):
            continue
        if base_relation(state, a, t) <= -30 and base_relation(state, b, t) <= -30:
            return True
    return False


def relation(state, a: int, b: int) -> float:
    if a == b:
        return 100.0
    if not in_contact(state, a, b):
        return 0.0
    memo = getattr(state, "rel_memo", None)
    if memo is not None:
        hit = memo.get((a, b))
        if hit is not None:
            return hit
    total = base_relation(state, a, b)
    if _common_enemy(state, a, b):
        total += 10.0
    total = _clamp(total)
    if memo is not None:
        memo[(a, b)] = total
    return total


def level_of(rel: float) -> str:
    if rel <= -50:
        return "Ennemis"
    if rel <= -15:
        return "Hostiles"
    if rel < 15:
        return "Méfiants"
    if rel < 50:
        return "Cordiaux"
    return "Amis"


def level(state, a: int, b: int) -> str:
    if allied(state, a, b):
        return "Alliés"
    return level_of(relation(state, a, b))


def status_line(state, a: int, b: int) -> str:
    parts = []
    for p in pacts_between(state, a, b):
        left = max(0, p.until - state.tick_count) if p.until else 0
        if p.kind == guerre.WAR:
            weeks = state.tick_count - p.since
            text = f"En guerre (depuis {weeks} sem.)"
            if guerre.goal_of(state, a, b):
                text += " pour les soumettre"
            elif guerre.goal_of(state, b, a):
                text += " : ils veulent vous soumettre"
            adv = guerre.score(state, a, b)
            if adv:
                text += f", avantage {'+' if adv > 0 else ''}{adv:.0f}"
            parts.append(text)
        elif p.kind == "treve":
            parts.append(f"Trêve ({left} sem.)")
        elif p.kind == "alliance":
            left = alliance_left(state, p)
            parts.append("Alliance" + (f" (sans ennemi commun, se dénoue dans {left} sem.)" if left is not None else ""))
        elif p.kind == "tribut":
            who = "ils vous paient" if p.payer == b else "vous payez"
            parts.append(f"Tribut : {who} ({left} sem.)")
        elif p.kind == "vassal":
            parts.append("Vos tributaires" if p.payer == b else "Vous êtes leurs tributaires")
        elif p.kind == "commerce":
            parts.append("Accord commercial")
        elif p.kind == confed.KIND:
            parts.append("Confédérés")
    mine, theirs = guerre.casus_of(state, a, b), guerre.casus_of(state, b, a)
    if mine:
        parts.append(f"Votre motif : {mine[0].lower() + mine[1:]}")
    if theirs:
        parts.append(f"Leur motif : {theirs[0].lower() + theirs[1:]}")
    return " · ".join(parts)


# --- raids -----------------------------------------------------------------------


def on_fight(state, attacker: int, defender: int, attacker_won: bool, hunted: bool, since: int | None = None) -> None:
    """Appele apres chaque combat entre deux peuples. Leurs pactes d'avant le
    combat tombent (un pacte de paix rompu : une trahison, sauf motif), sauf
    le serment d'un tributaire : il ne tombe que par guerre.rebel ou
    guerre.free (se battre malgre lui reste une trahison). Un pacte ne
    pendant le combat (since : la semaine ou la bataille a commence ; le
    village pris et soumis, chiefdom.village_taken, fait son serment avant
    cet appel, la semaine meme) ne tombe pas et ne compte pas."""
    if attacker == defender:
        return
    make_contact(state, attacker, defender)
    d = of(state)
    d.raids[(attacker, defender)] = (state.tick_count, attacker_won)
    if not hunted:
        add_mod(state, attacker, defender, "accrochage", -8, actor=attacker)
        return
    add_mod(state, attacker, defender, "raid", -25, actor=attacker)
    # Un raid contre l'un est un raid contre tout son pays (ses confederes,
    # son suzerain, ses tributaires) : les deux pays sont en guerre, leurs
    # pactes tombent (sauf entre suzerain et tributaire).
    for m in sorted(chiefdom.country(state, defender)):
        if m != defender and m != attacker:
            add_mod(state, attacker, m, "raid_pays", -10, actor=attacker)
    for x, y in confed.war_pairs(state, attacker, defender):
        drop_for_war(state, x, y)
    # L'avantage dans la guerre (la soumission se demande au vainqueur).
    guerre.add_score(state, attacker, defender, guerre.WIN_SCORE if attacker_won else -guerre.WIN_SCORE)
    k = pair(attacker, defender)
    pacts = d.pacts.get(k, [])
    # Les pactes d'avant le combat : un pacte de la semaine ou il a commence
    # en est (signe avant lui), sauf un serment : celui de cette semaine est
    # ne du combat (le village pris et soumis).
    old = [
        p for p in pacts
        if p.kind != guerre.WAR and (since is None or p.since < since or (p.since == since and p.kind != "vassal"))
    ]
    falls = [p for p in old if p.kind != "vassal"]
    if falls:
        kept = [p for p in pacts if not any(p is f for f in falls)]
        if kept:
            d.pacts[k] = kept
        else:
            d.pacts.pop(k, None)
    # Rompre un accord commercial n'est pas une trahison (P4) ; se battre
    # contre son suzerain ou son tributaire, si (le serment reste).
    sworn = any(p.kind in PEACE_PACTS for p in old)
    if sworn and d.casus.get((attacker, defender), -1) < state.tick_count:
        betray(state, attacker, defender)


def betray(state, traitor: int, victim: int) -> None:
    d = of(state)
    add_mod(state, traitor, victim, "trahison", -50, actor=traitor)
    d.betrayed[traitor] = state.tick_count
    tribe = state.tribes.get(traitor)
    if tribe is not None:
        tribe.prestige = max(0, tribe.prestige - BETRAYAL_PRESTIGE)
    for other in contacts_of(state, traitor):
        if other != victim:
            add_mod(state, traitor, other, "reputation", -10, actor=traitor)
    names = (state.tribes[traitor].name, state.tribes[victim].name)
    if state.tribes[traitor].is_player:
        _note(state, LogKind.POLITIQUE, f"Vous avez trahi les {names[1]} : prestige -{BETRAYAL_PRESTIGE}, tous s'en souviendront.", to=traitor)
    if state.tribes[victim].is_player:
        _note(state, LogKind.POLITIQUE, f"Les {names[0]} ont trahi leur parole.", to=victim)


def hostile_intent(state, a: int, b: int) -> bool:
    """Deux peuples qui se battraient en se croisant (un tributaire ne se bat
    pas de lui-meme contre qui son pays ne combat pas)."""
    if guerre.at_peace(state, a, b):
        return False
    return not guerre.may_start(state, a, b) and not guerre.may_start(state, b, a)


# --- l'usure des alliances (P1) -------------------------------------------------------
# Une alliance vit d'un ennemi commun : tant que les deux allies en ont un
# (une relation <= -30 avec le meme peuple) ou font la meme guerre, elle se
# renouvelle (Pact.paid). Sans ennemi commun pendant ALLIANCE_WEAR semaines,
# elle se denoue ; le journal previent ALLIANCE_WARN semaines avant.
ALLIANCE_WEAR = 416
ALLIANCE_WARN = 52


def _shared_war(state, a: int, b: int) -> bool:
    return any(guerre.declared_war(state, b, t) for t in guerre.wars_of(state, a) if t != b)


def alliance_bound(state, a: int, b: int) -> bool:
    """Un ennemi commun, ou une meme guerre : l'alliance a une raison."""
    return _common_enemy(state, a, b) or _shared_war(state, a, b)


def alliance_left(state, p) -> int | None:
    """Semaines avant que l'alliance se denoue, si c'est bientot (None sinon)."""
    left = ALLIANCE_WEAR - (state.tick_count - max(p.paid, p.since))
    return max(0, left) if left <= ALLIANCE_WARN else None


def _wear_alliances(state) -> None:
    d = of(state)
    for (a, b), pacts in sorted(d.pacts.items()):
        ally = next((p for p in pacts if p.kind == "alliance"), None)
        if ally is None or a not in state.tribes or b not in state.tribes:
            continue
        if alliance_bound(state, a, b):
            ally.paid = state.tick_count
            continue
        idle = state.tick_count - max(ally.paid, ally.since)
        if idle >= ALLIANCE_WEAR:
            d.pacts[(a, b)] = [p for p in pacts if p is not ally]
            if not d.pacts[(a, b)]:
                d.pacts.pop((a, b), None)
            for me, other in ((a, b), (b, a)):
                d.cooldown[f"alliance:{me}:{other}"] = state.tick_count
                if state.tribes[me].is_player:
                    _note(state, LogKind.POLITIQUE, f"Faute d'ennemi commun, l'alliance avec les {state.tribes[other].name} s'est dénouée.", to=me)
        elif ALLIANCE_WEAR - ALLIANCE_WARN <= idle < ALLIANCE_WEAR - ALLIANCE_WARN + 4:
            # Une fois (le mois passe une fois dans cette fenetre).
            for me, other in ((a, b), (b, a)):
                if state.tribes[me].is_player:
                    _note(state, LogKind.POLITIQUE, f"Sans ennemi commun, l'alliance avec les {state.tribes[other].name} se dénouera dans un an.", to=me)


# --- pactes et paiements -------------------------------------------------------------


def add_pact(state, a: int, b: int, kind: str, weeks: int = 0, payer: int = 0, shared: bool = True) -> None:
    """Le pacte ; une treve ou une alliance engage aussi les confederes des
    deux peuples (confed.py : une seule diplomatie exterieure)."""
    _set_pact(state, a, b, kind, weeks, payer)
    if shared and kind in confed.SHARED:
        pairs = confed.outside_pairs(state, a, b)
        for x, y in pairs:
            _set_pact(state, x, y, kind, weeks, payer)
        if pairs:
            confed.shared_note(state, a, b, kind, pairs)


def drop_for_war(state, a: int, b: int) -> None:
    """La guerre entre deux pays : plus de treve, d'alliance, de commerce
    (une guerre declaree reste declaree)."""
    d = of(state)
    k = pair(a, b)
    kept = [p for p in d.pacts.get(k, []) if p.kind in ("vassal", guerre.WAR)]
    if kept:
        d.pacts[k] = kept
    else:
        d.pacts.pop(k, None)


def _drop_shared(state, a: int, b: int) -> None:
    d = of(state)
    k = pair(a, b)
    kept = [p for p in d.pacts.get(k, []) if p.kind not in confed.SHARED]
    if kept:
        d.pacts[k] = kept
    else:
        d.pacts.pop(k, None)


def _set_pact(state, a: int, b: int, kind: str, weeks: int = 0, payer: int = 0) -> None:
    d = of(state)
    k = pair(a, b)
    pacts = [p for p in d.pacts.get(k, []) if p.kind != kind]
    if kind != guerre.WAR:
        # Un pacte de paix (treve, tribut, tributaire...) met fin a la guerre.
        pacts = [p for p in pacts if p.kind != guerre.WAR]
    if kind == "alliance":
        pacts = [p for p in pacts if p.kind != "treve"]
    until = state.tick_count + weeks if weeks else 0
    pacts.append(Pact(kind, state.tick_count, until, payer, state.tick_count))
    d.pacts[k] = pacts
    make_contact(state, a, b)


def break_pact(state, actor: int, other: int, kind: str | None = None) -> bool:
    d = of(state)
    k = pair(actor, other)
    pacts = d.pacts.get(k, [])
    # Tout rompre (kind None) garde le serment d'un tributaire, dans les deux
    # sens : le tributaire ne s'en libere qu'en se revoltant (guerre.rebel),
    # le suzerain le delie en l'affranchissant (guerre.free).
    kept = [p for p in pacts if (kind is not None and p.kind != kind) or (kind is None and p.kind == "vassal")]
    if len(kept) == len(pacts):
        return False
    if kept:
        d.pacts[k] = kept
    else:
        d.pacts.pop(k, None)
    add_mod(state, actor, other, "rupture", -20, actor=actor)
    tribe = state.tribes.get(actor)
    if tribe is not None:
        tribe.prestige = max(0, tribe.prestige - 3)
    # Rompre la paix avec le dehors : tout le pays la rompt.
    if kind is None or kind in confed.SHARED:
        for x, y in confed.outside_pairs(state, actor, other):
            _drop_shared(state, x, y)
    return True


def _pay_tribute(state, pact: Pact, a: int, b: int) -> None:
    payer = pact.payer
    receiver = b if payer == a else a
    payer_bands = [x for x in state.bands.values() if x.tribe_id == payer and x.population > 0]
    recv_bands = [x for x in state.bands.values() if x.tribe_id == receiver and x.population > 0]
    if not payer_bands or not recv_bands:
        return
    # On ne paie que ce que les bandes qui recoivent peuvent porter (le
    # reste se serait perdu, alors que le journal annoncait la somme).
    room = {x.id: max(0.0, stock_max(x, state) - x.stock) for x in recv_bands}
    due = min(float(sum(x.population for x in payer_bands)), sum(room.values()))
    paid = 0.0
    for band in sorted(payer_bands, key=lambda x: -x.stock):
        if paid >= due:
            break
        take = min(due - paid, max(0.0, band.stock - band.population))
        band.stock -= take
        paid += take
    if paid <= 0:
        return
    left = paid
    for target in sorted(recv_bands, key=lambda x: (-room[x.id], x.id)):
        give = min(left, room[target.id])
        target.stock += give
        left -= give
        if left <= 0:
            break
    if state.tribes[receiver].is_player:
        _note(state, LogKind.POLITIQUE, f"Tribut des {state.tribes[payer].name} : {paid:.0f} vivres.", to=receiver)
    if state.tribes[payer].is_player:
        _note(state, LogKind.POLITIQUE, f"Tribut verse aux {state.tribes[receiver].name} : {paid:.0f} vivres.", to=payer)


def monthly(state) -> None:
    """Usure des raisons, fin des pactes, tributs, voisins, contacts, IA."""
    systems.drive(monthly_steps(state))


def monthly_steps(state):
    """monthly en morceaux (sim._week_steps) : les contacts et les voisins
    peuple par peuple (25 ms d'une traite sur une partie de l'an 48)."""
    d = of(state)
    alive = _living(state)
    for k in list(d.mods):
        kept = []
        for m in d.mods[k]:
            decay = MOD_TEXT.get(m.key, ("", "", 1.0))[2]
            if m.value > 0:
                m.value = max(0.0, m.value - decay)
            else:
                m.value = min(0.0, m.value + decay)
            if abs(m.value) >= 0.5:
                kept.append(m)
        if kept and k[0] in state.tribes and k[1] in state.tribes:
            d.mods[k] = kept
        else:
            d.mods.pop(k, None)
    for k in list(d.pacts):
        a, b = k
        live = []
        for p in d.pacts[k]:
            if a not in alive or b not in alive:
                continue
            if p.until and state.tick_count >= p.until:
                what = {"treve": "La trêve", "tribut": "Le tribut", "alliance": "L'alliance", "commerce": "L'accord commercial"}.get(p.kind, "Le pacte")
                for me, other in ((a, b), (b, a)):
                    if state.tribes[me].is_player:
                        _note(state, LogKind.POLITIQUE, f"{what} avec les {state.tribes[other].name} prend fin.", to=me)
                continue
            if p.kind == "tribut" and state.tick_count - p.paid >= TRIBUTE_EVERY:
                _pay_tribute(state, p, a, b)
                p.paid = state.tick_count
            live.append(p)
        if live:
            d.pacts[k] = live
        else:
            d.pacts.pop(k, None)
    d.casus = {k: v for k, v in d.casus.items() if v >= state.tick_count}
    d.casus_why = {k: v for k, v in d.casus_why.items() if k in d.casus}
    d.goals = {k: v for k, v in d.goals.items() if guerre.declared_war(state, *k)}
    d.scores = {k: v for k, v in d.scores.items() if guerre.declared_war(state, *k)}
    yield
    with frozen_relations(state):
        _wear_alliances(state)
    guerre.fade_wars(state)
    yield
    yield from update_contacts_steps(state)
    with frozen_relations(state):
        yield from _update_neighbors_steps(state)
    yield
    # Routes du sel et du silex : on commerce avec ses voisins.
    for tid, near in d.neighbors.items():
        tribe = state.tribes.get(tid)
        if tribe is None or not tech.bonuses(tribe).trade:
            continue
        for other in near:
            mods = d.mods.get(pair(tid, other), [])
            now = next((m.value for m in mods if m.key == "echanges"), 0.0)
            if now < 10.0:
                add_mod(state, tid, other, "echanges", min(1.3, 10.0 - now))


def _update_neighbors(state) -> None:
    with frozen_relations(state):
        _update_neighbors_now(state)


def _update_neighbors_now(state) -> None:
    systems.drive(_update_neighbors_steps(state))


def _update_neighbors_steps(state):
    """_update_neighbors_now en morceaux : un peuple a la fois ; la liste des
    voisins ne remplace l'ancienne qu'a la fin."""
    d = of(state)
    alive = _living(state)
    bands: dict[int, list] = {}
    for b in state.bands.values():
        if b.population > 0:
            bands.setdefault(b.tribe_id, []).append(b.position)
    for site in getattr(state, "sites", {}).values():
        if site.kind == "village":
            bands.setdefault(site.tribe_id, []).append(site.hex)
    traders = set()
    for r in d.routes:
        if r.units > 0:
            traders.add((r.exporter, r.importer))
            traders.add((r.importer, r.exporter))
    out: dict[int, list] = {}
    for tid in sorted(alive):
        yield
        near = []
        for other in contacts_of(state, tid):
            if other not in alive:
                continue
            if relation(state, tid, other) <= -15 and not allied(state, tid, other):
                continue
            if (
                allied(state, tid, other)
                or influence.touchent(state, tid, other)
                or (tid, other) in traders
                or _close(state, bands.get(tid, []), bands.get(other, []), NEIGHBOR_RANGE)
            ):
                # Les porteurs des routes commerciales apportent aussi les
                # savoirs, de loin.
                near.append(other)
        out[tid] = near
    d.neighbors = out


def _close(state, xs, ys, limit: int) -> bool:
    world = state.world
    return any(world.distance(x, y) <= limit for x in xs for y in ys)


# --- diffusion des savoirs ------------------------------------------------------------


def teachers(state, tid: int, tech_id: str) -> list[int]:
    d = getattr(state, "diplo", None)
    if d is None:
        return []
    return [t for t in d.neighbors.get(tid, []) if t in state.tribes and tech_id in state.tribes[t].knowledge]


def diffusion_bonus(state, tid: int, tech_id: str) -> float:
    found = teachers(state, tid, tech_id)
    if not found:
        return 0.0
    extra = tech.bonuses(state.tribes[tid]).diffusion
    total = 0.0
    for t in found:
        total += (DIFFUSE_ALLY if allied(state, tid, t) else DIFFUSE_NEIGHBOR) + extra
    return min(DIFFUSE_CAP, total)


# --- forces et distances ------------------------------------------------------------------


def power(state, tid: int) -> float:
    return sum(battle.band_force(state, b) for b in state.bands.values() if b.tribe_id == tid and b.population > 0)


def gap(state, a: int, b: int) -> int:
    """Distance entre les bandes les plus proches des deux peuples."""
    xs = [x.position for x in state.bands.values() if x.tribe_id == a and x.population > 0]
    ys = [y.position for y in state.bands.values() if y.tribe_id == b and y.population > 0]
    world = state.world
    return min((world.distance(x, y) for x in xs for y in ys), default=10**6)


def pop_of(state, tid: int) -> int:
    return sum(b.population for b in state.bands.values() if b.tribe_id == tid and b.population > 0)


# --- propositions -----------------------------------------------------------------------

ACTIONS = (
    "cadeau", "present", "guerre", "guerre_pays", "soumission", "treve", "alliance", "commerce", "tribut", "proteger",
    "confederer", "union", "rompre", "revolte", "affranchir",
)
# Pas d'attente entre deux fois : ce ne sont pas des propositions.
NO_COOLDOWN = ("rompre", "revolte", "affranchir")
ACTION_LABELS = {
    "proteger": "Prendre sous sa protection",
    "cadeau": "Offrir des vivres",
    "present": "Offrir des sicles",
    "guerre": "Déclarer la guerre",
    "guerre_pays": "Guerre à tout leur pays",
    "soumission": "Exiger leur soumission",
    "treve": "Proposer une trêve",
    "alliance": "Proposer une alliance",
    "commerce": "Proposer des échanges",
    "tribut": "Exiger un tribut",
    "confederer": "Proposer la confédération",
    "union": "Proposer l'union",
    "rompre": "Rompre le pacte",
    "revolte": "Se révolter",
    "affranchir": "Affranchir",
}


@dataclass
class Verdict:
    """Reponse probable d'un peuple : bloque (raison), ou score et raisons."""

    blocked: str = ""
    score: int = 0
    reasons: list = field(default_factory=list)

    @property
    def accepted(self) -> bool:
        return not self.blocked and self.score > 0


def _warlike(state, tid: int) -> bool:
    return culture_of(state.tribes[tid]).raid_prestige <= 30


def _recent_raid(state, attacker: int, defender: int, weeks: int = 26):
    hit = of(state).raids.get((attacker, defender))
    if hit is None or state.tick_count - hit[0] > weeks:
        return None
    return hit[1]


def _other_enemy(state, tid: int, but: int) -> bool:
    return any(t != but and relation(state, tid, t) <= -40 for t in contacts_of(state, tid))


def _obliged(state, actor: int, target: int) -> bool:
    """`target` a recu des dons de `actor` (Biens de prestige) : il lui doit."""
    return any(m.key == "oblige" and m.actor == actor and m.value > 0 for m in of(state).mods.get(pair(actor, target), []))


def _betrayer(state, tid: int, weeks: int = 156) -> bool:
    last = of(state).betrayed.get(tid)
    return last is not None and state.tick_count - last <= weeks


def evaluate(state, actor: int, target: int, action: str) -> Verdict:
    """Ce que `target` repondrait a `actor` (score > 0 : oui)."""
    if actor not in state.tribes or target not in state.tribes or actor == target:
        return Verdict(blocked="Personne a qui parler")
    if target not in _living(state):
        return Verdict(blocked="Ce peuple a disparu")
    if not in_contact(state, actor, target):
        return Verdict(blocked="Vous ne les connaissez pas encore")
    bonus = tech.bonuses(state.tribes[actor])
    rel = relation(state, actor, target)
    p_actor = max(1.0, power(state, actor))
    p_target = max(1.0, power(state, target))
    ratio = p_actor / p_target
    out: list[tuple[str, int]] = []
    if action == "cadeau":
        carrier = gift_carrier(state, actor, target)
        if carrier is None:
            return Verdict(blocked=f"Aucune de vos bandes à moins de {GIFT_RANGE} lieues d'eux")
        return Verdict(score=1, reasons=[("Un cadeau est toujours accepté", 1)])
    if action == "present":
        if not money.has_money(state, actor):
            return Verdict(blocked=systems.fn("learning.il_faut")(state, "valeurs", actor))
        if state.tribes[actor].money < PRESENT_SIZES[0]:
            return Verdict(blocked=f"Il faut {PRESENT_SIZES[0]} sicles au trésor")
        out = [("Un présent est toujours accepté", 1)]
        if not money.has_money(state, target):
            out.append(("Ils ne connaissent pas l'argent : des parures, moitié moins", 0))
        return Verdict(score=1, reasons=out)
    if action == "guerre":
        return guerre.war_verdict(state, actor, target)
    if action == "guerre_pays":
        lord = chiefdom.top_lord(state, target)
        if lord == target:
            return Verdict(blocked="Ils ne sont les tributaires de personne : « Déclarer la guerre » vise déjà tout leur pays")
        return guerre.war_verdict(state, actor, lord)
    if action == "soumission":
        return guerre.submit_verdict(state, actor, target)
    if action == "rompre":
        if not has_pact(state, actor, target):
            return Verdict(blocked="Aucun pacte avec eux")
        # Le serment d'un tributaire ne se rompt pas : il faut se revolter, ou
        # (le suzerain) l'affranchir.
        if all(p.kind == "vassal" for p in pacts_between(state, actor, target) if p.kind != guerre.WAR):
            if any(p.payer == actor for p in pacts_between(state, actor, target) if p.kind == "vassal"):
                return Verdict(blocked="Un tributaire ne rompt pas son serment : il se révolte (Se révolter)")
            return Verdict(blocked="Ce sont vos tributaires : on ne rompt pas, on affranchit (Affranchir)")
        return Verdict(score=1, reasons=[("Rompre coûte du prestige (-3) et de la relation (-20)", 0)])
    if action == "revolte":
        return guerre.revolt_verdict(state, actor, target)
    if action == "affranchir":
        return guerre.free_verdict(state, actor, target)
    if action == "treve":
        if guerre.at_peace(state, actor, target):
            return Verdict(blocked="Vous êtes déjà en paix")
        lord = peace_partner(state, actor, target)
        if lord != target:
            # La paix vaut pour les deux pays (guerre.make_peace) : c'est le
            # grand suzerain qui repond.
            seen = evaluate(state, actor, lord, "treve")
            if seen.blocked:
                return seen
            why = (f"Ils sont tributaires des {state.tribes[lord].name} : leur suzerain répond pour tout leur pays", 0)
            return Verdict(score=seen.score, reasons=[why] + seen.reasons)
        out.append(("Base", -10))
        out.append(("Relation", round(rel * 0.5)))
        if ratio > 1.3:
            out.append(("Vous êtes plus forts", 15))
        elif ratio < 0.6:
            out.append(("Vous êtes plus faibles", -10))
        if _recent_raid(state, target, actor):
            out.append(("Leurs raids réussissent", -15))
        if _recent_raid(state, actor, target):
            out.append(("Vos raids les épuisent", 15))
        if _other_enemy(state, target, actor):
            out.append(("Ils ont d'autres ennemis", 10))
        if _warlike(state, target):
            out.append(("Peuple guerrier", -5))
        out.extend(guerre.truce_mood(state, actor, target))
    elif action == "alliance":
        if not bonus.alliance:
            return Verdict(blocked=systems.fn("learning.il_faut")(state, "mariages", actor))
        if allied(state, actor, target):
            return Verdict(blocked="Vous êtes déjà alliés")
        if rel < 20:
            return Verdict(blocked=f"Relation trop basse ({rel:.0f}, il faut 20)")
        out.append(("Base", -30))
        out.append(("Relation", round(rel * 0.8)))
        if _common_enemy(state, actor, target):
            out.append(("Ennemi commun", 20))
        if 0.5 <= ratio <= 2.0:
            out.append(("Forces comparables", 10))
        elif ratio < 0.5:
            out.append(("Vous êtes trop faibles", -10))
        if ally_count(state, target) >= 2:
            out.append(("Ils ont déjà deux alliés", -15))
    elif action == "commerce":
        if not bonus.commerce:
            return Verdict(blocked=systems.fn("learning.il_faut")(state, "echanges", actor))
        if has_pact(state, actor, target, "commerce"):
            return Verdict(blocked="Un accord commercial est déjà en place")
        if not goods.has_village(state, actor):
            return Verdict(blocked="Il vous faut un village")
        if not goods.has_village(state, target):
            return Verdict(blocked="Ils n'ont pas de village : rien a échanger")
        dist, reach = goods.trade_distance(state, actor, target), goods.trade_range(state, actor, target)
        if dist > reach:
            return Verdict(blocked=f"Trop loin : {dist} lieues entre vos villages ({reach} au plus)")
        if rel < -15:
            return Verdict(blocked=f"Relation trop basse ({rel:.0f}, il faut -15)")
        out.append(("Base", -10))
        out.append(("Relation", round(rel * 0.6)))
        if goods.offers(state, actor, target):
            out.append(("Vous avez ce qui leur manque", 15))
        if goods.offers(state, target, actor):
            out.append(("Ils ont de quoi vendre", 5))
        if tech.bonuses(state.tribes[target]).commerce:
            out.append(("Ils connaissent les échanges", 10))
        if dist <= 20:
            out.append(("Voisins", 5))
        if _recent_raid(state, actor, target, 52):
            out.append(("Vos raids récents", -20))
    elif action == "tribut":
        if has_pact(state, actor, target, "tribut"):
            return Verdict(blocked="Un tribut est déjà en place")
        if allied(state, actor, target):
            return Verdict(blocked="On n'exige rien d'un allié")
        out.append(("Base", -40))
        out.append(("Rapport de forces", max(-30, min(50, round((ratio - 1.0) * 25)))))
        # En guerre declaree : l'avantage (batailles, champs ravages, sieges)
        # fait payer le tribut, qui finit la guerre.
        lead = guerre.score(state, actor, target)
        if lead:
            out.append(("Votre avantage dans la guerre", round(lead)))
        dist = gap(state, actor, target)
        if dist <= 20:
            out.append(("Vous êtes à leur porte", 10))
        elif dist > 40:
            out.append(("Vous êtes loin", -20))
        out.append(("Relation", round(rel * 0.2)))
        if state.tribes[target].prestige >= 50:
            out.append(("Trop fiers pour payer", -10))
        if _obliged(state, actor, target):
            out.append(("Vos dons les obligent", 8))
    elif action == "proteger":
        if not chiefdom.has_chiefdom(state, actor):
            return Verdict(blocked="Il vous faut un village")
        if not chiefdom.has_chiefdom(state, target):
            return Verdict(blocked="Ils n'ont pas de village")
        if chiefdom.overlord_of(state, target) == actor:
            return Verdict(blocked="Ils sont déjà vos tributaires")
        if chiefdom.overlord_of(state, target):
            return Verdict(blocked="Ils sont déjà tributaires d'un autre peuple")
        if chiefdom.overlord_of(state, actor) == target:
            return Verdict(blocked="Vous êtes leurs tributaires")
        need = chiefdom.protect_ratio(state, actor)
        if ratio < need:
            times = "deux fois et demie" if need >= 2.45 else "deux fois"
            return Verdict(blocked=f"Vous n'êtes pas assez puissants (il faut {times} leur force)")
        if len(chiefdom.vassals_of(state, actor)) >= chiefdom.vassal_cap(state, actor):
            return Verdict(blocked="Vous avez déjà autant de tributaires que vous pouvez en tenir")
        out.append(("Base", -60))
        out.append(("Rapport de forces", max(-20, min(30, round((ratio - need) * 10)))))
        if chiefdom.feasted(state, actor, target):
            out.append(("Ils ont mangé à votre table", 10))
        if _obliged(state, actor, target):
            out.append(("Vos dons les obligent", 12))
        out.append(("Relation", round(rel * 0.3)))
        gap_p = state.tribes[actor].prestige - state.tribes[target].prestige
        out.append(("Votre prestige", max(-15, min(20, round(gap_p * 0.3)))))
        if allied(state, actor, target):
            out.append(("Mariages entre vos familles", 15))
        if gap(state, actor, target) <= 20:
            out.append(("Vous êtes à leur porte", 10))
        if state.tribes[target].prestige >= 50:
            out.append(("Trop fiers pour plier", -10))
    elif action == "confederer":
        why = confed.block(state, actor, target)
        if why:
            return Verdict(blocked=why)
        out.extend(confed.reasons(state, actor, target))
    elif action == "union":
        if not bonus.union:
            return Verdict(blocked=systems.fn("learning.il_faut")(state, "confederation", actor))
        if state.tribes[target].is_player:
            return Verdict(blocked="Un peuple mené par un joueur ne se fond pas dans un autre")
        if rel < 50:
            return Verdict(blocked=f"Relation trop basse ({rel:.0f}, il faut 50)")
        pa, pt = max(1, pop_of(state, actor)), pop_of(state, target)
        if pt > 0.4 * pa:
            return Verdict(blocked="Ils sont trop nombreux (40 % de votre peuple au plus)")
        out.append(("Base", -20))
        out.append(("Relation", round((rel - 50) * 0.8)))
        out.append(("Vous êtes bien plus nombreux", round((1.0 - pt / pa) * 30)))
        out.append(("Fiers de leur nom", -round(state.tribes[target].prestige * 0.3)))
        if state.tribes[target].minor:
            out.append(("Petit peuple", 10))
    else:
        return Verdict(blocked="?")
    seen = approach.accept(state, target, action)
    if seen is not None:
        out.append(seen)
    if bonus.diplo:
        out.append(("Votre art de la parole (vos savoirs)", bonus.diplo))
    if _betrayer(state, actor):
        out.append(("Vous avez trahi une parole", -25))
    out = [(label, v) for label, v in out if v]
    return Verdict(score=sum(v for _l, v in out), reasons=out)


def peace_partner(state, actor: int, target: int) -> int:
    """Avec qui actor traite la paix quand il la propose a target : le grand
    suzerain de target, si son pays est en guerre avec actor (traiter avec un
    tributaire, c'est traiter avec son suzerain : guerre.make_peace) ; sinon
    target lui-meme."""
    lord = chiefdom.top_lord(state, target)
    if lord != target and lord != actor and in_contact(state, actor, lord) and not guerre.at_peace(state, actor, lord):
        return lord
    return target


def gift_carrier(state, actor: int, target: int):
    """(bande qui porte, bande qui recoit) : les plus proches, a portee."""
    world = state.world
    best = None
    for x in state.bands.values():
        if x.tribe_id != actor or x.population <= 0 or x.retreating:
            continue
        for y in state.bands.values():
            if y.tribe_id != target or y.population <= 0:
                continue
            d = points.lieux(world, x, y)
            if d <= GIFT_RANGE and (best is None or d < best[0]):
                best = (d, x, y)
    return None if best is None else (best[1], best[2])


def gift_sizes(state, actor: int, target: int) -> list[int]:
    found = gift_carrier(state, actor, target)
    if found is None:
        return []
    carrier = found[0]
    spare = carrier.stock - 2 * carrier.population
    return [s for s in GIFT_SIZES if s <= spare]


def present_sizes(state, actor: int) -> list[int]:
    have = state.tribes[actor].money if money.has_money(state, actor) else 0.0
    return [s for s in PRESENT_SIZES if s <= have]


def present_value(state, actor: int, target: int, sicles: float) -> float:
    """Ce qu'un present en sicles vaut en relation (comme des vivres)."""
    v = gift_value(state, actor, target, sicles * money.VPS)
    return v if money.has_money(state, target) else v * PRESENT_NO_MONEY


def gift_value(state, actor: int, target: int, amount: float) -> float:
    base = 40.0 * amount / (4.0 * max(1, pop_of(state, target)) + 40.0)
    return min(25.0, base) * tech.bonuses(state.tribes[actor]).gifts


# Proposer a un autre joueur : il recoit la carte que l'IA lui enverrait.
HUMAN_OFFERS = {
    "treve": "offre_treve", "alliance": "offre_alliance", "commerce": "offre_commerce", "tribut": "exige_tribut",
    "proteger": "offre_protection", "confederer": "offre_confederation", "soumission": "exige_soumission",
}


def perform(state, actor: int, target: int, action: str, amount: float = 0.0) -> str:
    """Executer une proposition ; rend le texte du resultat. Si `target` est
    un autre joueur, il decide lui-meme (carte d'evenement). Une treve
    proposee a un tributaire se traite avec son grand suzerain
    (peace_partner)."""
    if action == "treve" and target in state.tribes and actor in state.tribes and not guerre.at_peace(state, actor, target):
        target = peace_partner(state, actor, target)
    verdict = evaluate(state, actor, target, action)
    if verdict.blocked:
        return verdict.blocked
    d = of(state)
    names = state.tribes[target].name
    human = state.tribes[target].is_player and actor != target
    if action == "cadeau":
        carrier, receiver = gift_carrier(state, actor, target)
        amount = min(amount, max(0.0, carrier.stock - 2 * carrier.population))
        if amount <= 0:
            return "Pas assez de vivres à donner"
        carrier.stock -= amount
        receiver.stock = min(stock_max(receiver, state), receiver.stock + amount)
        add_mod(state, actor, target, "cadeau", gift_value(state, actor, target, amount), actor=actor)
        if tech.bonuses(state.tribes[actor]).obligations:
            # Biens de prestige : qui recoit doit.
            add_mod(state, actor, target, "oblige", 6.0, actor=actor)
        if human:
            _note(state, LogKind.POLITIQUE, f"Les {state.tribes[actor].name} vous offrent {amount:.0f} vivres.", receiver.position, to=target)
        return f"Les {names} acceptent vos {amount:.0f} vivres."
    if action == "present":
        tribe = state.tribes[actor]
        amount = min(float(amount), tribe.money)
        if amount <= 0:
            return "Le trésor est vide"
        tribe.money -= amount
        money.book(state, actor, "presents", -amount)
        if money.has_money(state, target):
            money.earn(state, target, "presents", amount)
        add_mod(state, actor, target, "cadeau", present_value(state, actor, target, amount), actor=actor)
        if tech.bonuses(tribe).obligations:
            add_mod(state, actor, target, "oblige", 6.0, actor=actor)
        if human:
            _note(state, LogKind.POLITIQUE, f"Les {tribe.name} vous offrent {amount:.0f} sicles.", to=target)
        return f"Les {names} acceptent vos {amount:.0f} sicles."
    if action == "guerre":
        goal = target if chiefdom.has_chiefdom(state, actor) and chiefdom.has_chiefdom(state, target) else 0
        return guerre.declare_war(state, actor, target, goal)
    if action == "guerre_pays":
        lord = chiefdom.top_lord(state, target)
        return guerre.declare_war(state, actor, lord, lord if chiefdom.has_chiefdom(state, actor) else 0)
    if action == "revolte":
        return guerre.rebel(state, actor, target)
    if action == "affranchir":
        return guerre.free(state, actor, target)
    if action == "rompre":
        break_pact(state, actor, target)
        if human:
            _note(state, LogKind.POLITIQUE, f"Les {state.tribes[actor].name} rompent leur pacte avec vous.", to=target)
        return f"Pacte rompu avec les {names}."
    if human and action in HUMAN_OFFERS:
        found = gift_carrier(state, target, actor)
        band_id = found[0].id if found is not None else next(
            (x.id for x in sorted(state.bands.values(), key=lambda x: x.id) if x.tribe_id == target and x.population > 0), 0
        )
        if not events.hook(state, HUMAN_OFFERS[action], tribe_id=target, band_id=band_id, other=actor):
            return f"Les {names} ne peuvent pas examiner cette proposition pour l'instant."
        d.cooldown[f"{action}:{actor}:{target}"] = state.tick_count
        return f"Proposition portée aux {names} : à eux de décider."
    d.cooldown[f"{action}:{actor}:{target}"] = state.tick_count
    if action == "soumission" and verdict.accepted:
        guerre.submit(state, actor, target)
        return f"Les {names} se soumettent : ils sont vos tributaires."
    if not verdict.accepted:
        if action == "soumission":
            return f"Les {names} refusent de se soumettre : la guerre continue."
        if action == "tribut":
            add_mod(state, actor, target, "tribut_refuse", -10, actor=target)
            d.casus[(actor, target)] = state.tick_count + 52
            return f"Les {names} refusent de payer. Vous pouvez les raider sans trahir (1 an)."
        if action == "union":
            add_mod(state, actor, target, "union_refusee", -5, actor=target)
        if action == "confederer":
            add_mod(state, actor, target, "confed_refusee", -5, actor=target)
        return f"Les {names} refusent."
    if action == "treve":
        # La paix des deux pays (guerre.make_peace : une seule regle).
        guerre.make_peace(state, actor, target)
        return f"Trêve conclue avec les {names} (2 ans)."
    if action == "alliance":
        add_pact(state, actor, target, "alliance")
        add_mod(state, actor, target, "mariage", 15)
        chiefs.marriage_note(state, actor, target)
        return f"Alliance scellée avec les {names} par des mariages."
    if action == "tribut":
        # Le tribut de guerre : ils paient, la guerre finit.
        peace = guerre.tribute_peace(state, actor, target)
        add_pact(state, actor, target, "tribut", TRIBUTE_WEEKS, payer=target)
        if peace:
            return f"Les {names} paieront un tribut chaque saison (2 ans) : la guerre finit."
        return f"Les {names} paieront un tribut chaque saison (2 ans)."
    if action == "commerce":
        add_pact(state, actor, target, "commerce")
        add_mod(state, actor, target, "echanges", 5)
        return f"Accord commercial avec les {names} : vos villages échangeront leurs biens chaque mois."
    if action == "union":
        absorb(state, actor, target)
        return f"Les {names} rejoignent votre peuple."
    if action == "confederer":
        confed.form(state, actor, target)
        return f"Confédération conclue avec les {names} : un seul pays au dehors, chacun maître chez soi."
    if action == "proteger":
        chiefdom.make_vassal(state, actor, target, "protection")
        add_mod(state, actor, target, "protection", 5)
        return f"Les {names} se placent sous votre protection : ils deviennent vos tributaires."
    return ""


INVITE_RANGE = 12


def invitable(state, actor: int, target: int) -> list:
    """Clans du peuple `target` qui se detachent de leur chef, assez pres de
    chez vous pour qu'on sache leur mecontentement."""
    mine = [b.position for b in state.bands.values() if b.tribe_id == actor and b.population > 0]
    out = []
    for band in sorted(state.bands.values(), key=lambda b: b.id):
        if band.tribe_id != target or band.population <= 0 or chiefs.is_chief_band(state, band):
            continue
        if band.loyalty >= chiefs.OBEY:
            continue
        if state.tribes[actor].is_player and not is_visible(state, band.position, actor):
            continue
        near = influence.part_au_point(state.world, points.point_of(state.world, band), actor) >= influence.ZONE_MIN or any(
            points.lieux(state.world, band, p) <= INVITE_RANGE for p in mine
        )
        if near:
            out.append(band)
    return out


def invite_chance(state, actor: int, band) -> float:
    target = band.tribe_id
    chance = (45.0 - band.loyalty) / 45.0 + (state.tribes[actor].prestige - state.tribes[target].prestige) / 100.0
    return max(0.05, min(0.9, chance))


def invite(state, actor: int, band_id: int) -> str:
    """Debaucher un clan indocile : il quitte son peuple pour le votre."""
    band = state.bands.get(band_id)
    if band is None or band not in invitable(state, actor, band.tribe_id):
        return "Ce clan ne peut pas être invite"
    tribe = state.tribes[actor]
    if tribe.prestige < INVITE_COST:
        return f"Il faut {INVITE_COST} de prestige"
    target = band.tribe_id
    tribe.prestige -= INVITE_COST
    who = band.leader.name if band.leader else "ce clan"
    if state.story_rng.random() < invite_chance(state, actor, band):
        influence.suivre(state, band, actor)
        population.change_people(state, band, actor)
        band.loyalty = 55.0
        band.order = stay_order()
        band.path = []
        band.intent_prey = 0
        if band.leader is not None and state.tribes[target].heir == band.leader.pid:
            state.tribes[target].heir = 0
        add_mod(state, actor, target, "debauchage", -25, actor=actor)
        chiefs.ensure(state)
        return f"Le clan {francais.de(who)} rejoint votre peuple !"
    add_mod(state, actor, target, "debauchage", -10, actor=actor)
    return f"Le clan {francais.de(who)} refuse, et les {state.tribes[target].name} l'ont appris."


def on_cooldown(state, actor: int, target: int, action: str) -> int:
    """Semaines avant de pouvoir reproposer (0 = libre)."""
    last = of(state).cooldown.get(f"{action}:{actor}:{target}")
    if last is None:
        return 0
    return max(0, OFFER_COOLDOWN - (state.tick_count - last))


def absorb(state, actor: int, target: int) -> None:
    """Un petit peuple se fond dans un autre : ses bandes, ses lieux, une
    partie de ses savoirs."""
    for band in state.bands.values():
        if band.tribe_id == target:
            influence.suivre(state, band, actor)
            population.change_people(state, band, actor)
            band.order = stay_order()
            band.path = []
            band.loyalty = 55.0
            band.intent_prey = 0
    for site in getattr(state, "sites", {}).values():
        if site.tribe_id == target:
            site.tribe_id = actor
    a, t = state.tribes[actor], state.tribes[target]
    for tid in sorted(t.knowledge - a.knowledge):
        a.progress[tid] = max(a.progress.get(tid, 0.0), tech.TECHS[tid].cost * 0.5)
    gain_prestige(state, a, 8)
    chiefs.after_absorb(state, actor, target)
    forget(state, target)


def forget(state, tid: int) -> None:
    """Un peuple disparu : ses pactes tombent (les raisons s'useront)."""
    d = of(state)
    for k in list(d.pacts):
        if tid in k:
            d.pacts.pop(k, None)


# --- IA ------------------------------------------------------------------------------


def ai_monthly(state) -> None:
    """Chaque mois, un peuple IA sur quatre regarde ses voisins (IA) :
    treve quand les raids coutent, alliance entre amis, tribut du fort au
    faible. Les propositions au joueur passent par les evenements."""
    systems.drive(ai_monthly_steps(state))


def ai_monthly_steps(state):
    """ai_monthly en morceaux (sim._week_steps) : un peuple et un voisin a
    la fois."""
    alive = _living(state)
    for tid in sorted(alive):
        tribe = state.tribes.get(tid)
        if tribe is None or tribe.is_player or (state.tick_count // 4 + tid) % 4:
            continue
        for other in contacts_of(state, tid):
            if other not in alive:
                continue
            yield
            if state.tribes[other].is_player:
                _propose_to_player(state, tid, other)
                continue
            if on_cooldown(state, tid, other, "treve") or on_cooldown(state, tid, other, "alliance"):
                continue
            rel = relation(state, tid, other)
            fought = _recent_raid(state, tid, other, 52) is not None or _recent_raid(state, other, tid, 52) is not None
            war = next((p for p in pacts_between(state, tid, other) if p.kind == guerre.WAR), None)
            weary = war is not None and state.tick_count - war.since >= AI_WAR_WEEKS
            # La paix blanche : une relation au plus bas ne l'empeche plus
            # apres un an de guerre (la lassitude ; la reponse decide).
            if not guerre.at_peace(state, tid, other) and (fought or weary) and (rel > -60 or guerre.long_war(state, tid, other)):
                if evaluate(state, tid, other, "treve").accepted:
                    perform(state, tid, other, "treve")
                    continue
            if (
                rel >= 45 + approach.factor(state, tid, "alliance_rel")
                and not allied(state, tid, other)
                and tech.bonuses(tribe).alliance
                and (rel >= AI_ALLY_FRIENDS or alliance_bound(state, tid, other))
            ):
                if evaluate(state, tid, other, "alliance").accepted:
                    perform(state, tid, other, "alliance")
                    continue
            if not on_cooldown(state, tid, other, "confederer") and confed.ai_wants(state, tid, other):
                if evaluate(state, tid, other, "confederer").accepted:
                    perform(state, tid, other, "confederer")
                    continue
                of(state).cooldown[f"confederer:{tid}:{other}"] = state.tick_count
            if rel >= 10 + approach.factor(state, tid, "commerce_rel") and tech.bonuses(tribe).commerce and not has_pact(state, tid, other, "commerce"):
                if not on_cooldown(state, tid, other, "commerce") and evaluate(state, tid, other, "commerce").accepted:
                    perform(state, tid, other, "commerce")
                    continue
            # Prendre sous sa protection un voisin faible et ami (la chefferie).
            if (
                rel >= 0
                and gap(state, tid, other) <= 30
                and not on_cooldown(state, tid, other, "proteger")
                and power(state, tid) > chiefdom.protect_ratio(state, tid) * max(1.0, power(state, other))
                and state.story_rng.random() < 0.1 * approach.factor(state, tid, "protect")
                and evaluate(state, tid, other, "proteger").accepted
            ):
                perform(state, tid, other, "proteger")
                continue
            if (
                not has_pact(state, tid, other)
                and power(state, tid) > 2.5 * max(1.0, power(state, other))
                and rel <= 10
                and state.story_rng.random() < 0.15 * approach.factor(state, tid, "tribute")
            ):
                perform(state, tid, other, "tribut")
                continue
            # Un chef protecteur (ou genereux) fait des dons a ses voisins plus
            # faibles : ils lui seront obliges (Biens de prestige).
            if (
                rel < 60
                and approach.factor(state, tid, "gift") > 1.0
                and power(state, tid) > 1.5 * max(1.0, power(state, other))
                and not on_cooldown(state, tid, other, "cadeau")
                and state.story_rng.random() < 0.05 * approach.factor(state, tid, "gift")
                and gift_carrier(state, tid, other) is not None
            ):
                # Un tresor riche donne des sicles plutot que des vivres (le
                # meme don, en argent : AI_PRESENT sicles = 100 vivres).
                if money.has_money(state, tid) and tribe.money > 2 * money.reserve(state, tid) + AI_PRESENT:
                    perform(state, tid, other, "present", AI_PRESENT)
                    of(state).cooldown[f"cadeau:{tid}:{other}"] = state.tick_count
                    continue
                found = gift_carrier(state, tid, other)
                spare = found[0].stock - 8 * found[0].population if found is not None else 0.0
                if spare >= 60:
                    perform(state, tid, other, "cadeau", min(150.0, spare / 2))
                    d_ = of(state)
                    d_.cooldown[f"cadeau:{tid}:{other}"] = state.tick_count


AI_WAR_WEEKS = 78
# Sans ennemi commun, l'IA ne s'allie qu'a un grand ami.
AI_ALLY_FRIENDS = 75


PROPOSE_EVERY = 52


def _propose_to_player(state, ai: int, player: int) -> None:
    """Un peuple IA fait une proposition au joueur (un evenement a decider).
    Il ne propose que ce qu'il accepterait lui-meme."""
    d = of(state)
    key = f"propose:{ai}:{player}"
    if state.tick_count - d.cooldown.get(key, -10**6) < PROPOSE_EVERY:
        return
    rel = relation(state, ai, player)
    fought = _recent_raid(state, ai, player, 52) is not None or _recent_raid(state, player, ai, 52) is not None
    kind = ""
    war = next((p for p in pacts_between(state, ai, player) if p.kind == guerre.WAR), None)
    weary = war is not None and state.tick_count - war.since >= AI_WAR_WEEKS
    data = {}
    if (
        not guerre.at_peace(state, ai, player)
        and (fought or weary)
        and (rel > -60 or guerre.long_war(state, ai, player))
        and evaluate(state, player, ai, "treve").accepted
    ):
        kind = "offre_treve"
        # Une guerre declaree qui dure depuis un an : ils sont las, et le disent.
        if guerre.long_war(state, ai, player):
            kind = "offre_paix_blanche"
            data = {"mois": (state.tick_count - war.since) * 12 // 52}
    elif rel >= 45 + approach.factor(state, ai, "alliance_rel") and not allied(state, ai, player) and tech.bonuses(state.tribes[ai]).alliance:
        if evaluate(state, player, ai, "alliance").accepted or rel >= 60:
            kind = "offre_alliance"
    elif confed.ai_wants(state, ai, player) and not evaluate(state, ai, player, "confederer").blocked:
        kind = "offre_confederation"
    elif (
        rel >= 10 + approach.factor(state, ai, "commerce_rel")
        and tech.bonuses(state.tribes[ai]).commerce
        and not has_pact(state, ai, player, "commerce")
        and not evaluate(state, ai, player, "commerce").blocked
        and state.story_rng.random() < 0.5
    ):
        kind = "offre_commerce"
    elif (
        rel >= 0
        and power(state, ai) > 2.0 * max(1.0, power(state, player))
        and not evaluate(state, ai, player, "proteger").blocked
        and gap(state, ai, player) <= 30
        and state.story_rng.random() < 0.15 * approach.factor(state, ai, "protect")
    ):
        kind = "offre_protection"
    elif (
        not has_pact(state, ai, player)
        and power(state, ai) > 2.5 * max(1.0, power(state, player))
        and rel <= 10
        and gap(state, ai, player) <= 30
        and state.story_rng.random() < 0.2 * approach.factor(state, ai, "tribute")
    ):
        kind = "exige_tribut"
    elif (
        rel >= 25
        and money.has_money(state, ai)
        and state.tribes[ai].money > 2 * money.reserve(state, ai) + AI_PRESENT
        and gift_carrier(state, ai, player) is not None
        and state.story_rng.random() < 0.05 * approach.factor(state, ai, "gift")
    ):
        perform(state, ai, player, "present", AI_PRESENT)
        d.cooldown[key] = state.tick_count
        return
    elif rel >= 25 and state.story_rng.random() < 0.08 * approach.factor(state, ai, "gift") and gift_carrier(state, ai, player) is not None:
        carrier, receiver = gift_carrier(state, ai, player)
        spare = carrier.stock - 6 * carrier.population
        if spare >= 40:
            amount = min(150.0, spare)
            carrier.stock -= amount
            receiver.stock = min(stock_max(receiver, state), receiver.stock + amount)
            add_mod(state, ai, player, "cadeau", gift_value(state, ai, player, amount), actor=ai)
            _note(state, LogKind.POLITIQUE, f"Les {state.tribes[ai].name} vous offrent {amount:.0f} vivres.", receiver.position, to=player)
            d.cooldown[key] = state.tick_count
        return
    if not kind:
        return
    d.cooldown[key] = state.tick_count
    found = gift_carrier(state, player, ai)
    band_id = found[0].id if found is not None else 0
    events.hook(state, kind, tribe_id=player, band_id=band_id, other=ai, data=data)


# --- sauvegarde ------------------------------------------------------------------------


def to_json(d: Diplomacy) -> dict:
    # L'ORDRE D'ARRIVEE, pas un tri : la partie parcourt ces dicts dans cet
    # ordre (monthly : les tributs se paient pacte apres pacte) ; une partie
    # rechargee doit faire la meme suite qu'une partie jamais sauvee. Une
    # liste JSON le garde ; une vieille sauvegarde (triee) se relit pareil.
    return {
        "contacts": sorted([list(k) for k in d.contacts]),
        "mods": [[list(k), [[m.key, m.value, m.actor, m.year] for m in v]] for k, v in d.mods.items()],
        "pacts": [
            [list(k), [[p.kind, p.since, p.until, p.payer, p.paid] for p in v]] for k, v in d.pacts.items()
        ],
        "cooldown": dict(d.cooldown),
        "casus": [[a, b, v] for (a, b), v in d.casus.items()],
        "betrayed": {str(k): v for k, v in d.betrayed.items()},
        "raids": [[a, b, t, won] for (a, b), (t, won) in d.raids.items()],
        "neighbors": {str(k): v for k, v in d.neighbors.items()},
        "routes": [
            [r.exporter, r.importer, r.good, r.level, r.by, r.since, round(r.units, 3), round(r.paid, 2), r.status, r.idle]
            for r in d.routes
        ],
        "casus_why": [[a, b, v] for (a, b), v in d.casus_why.items()],
        "goals": [[a, b, v] for (a, b), v in d.goals.items()],
        "scores": [[a, b, round(v, 2)] for (a, b), v in d.scores.items()],
    }


def from_json(data) -> Diplomacy:
    d = Diplomacy()
    if not isinstance(data, dict):
        return d
    d.contacts = {tuple(int(x) for x in k) for k in data.get("contacts", [])}
    for k, rows in data.get("mods", []):
        d.mods[tuple(int(x) for x in k)] = [Mod(str(r[0]), float(r[1]), int(r[2]), int(r[3])) for r in rows]
    for k, rows in data.get("pacts", []):
        d.pacts[tuple(int(x) for x in k)] = [
            Pact(str(r[0]), int(r[1]), int(r[2]), int(r[3]), int(r[4])) for r in rows
        ]
    d.cooldown = {str(k): int(v) for k, v in data.get("cooldown", {}).items()}
    d.casus = {(int(a), int(b)): int(v) for a, b, v in data.get("casus", [])}
    d.betrayed = {int(k): int(v) for k, v in data.get("betrayed", {}).items()}
    d.raids = {(int(a), int(b)): (int(t), bool(w)) for a, b, t, w in data.get("raids", [])}
    d.neighbors = {int(k): [int(x) for x in v] for k, v in data.get("neighbors", {}).items()}
    d.casus_why = {(int(a), int(b)): str(v) for a, b, v in data.get("casus_why", [])}
    d.goals = {(int(a), int(b)): int(v) for a, b, v in data.get("goals", [])}
    d.scores = {(int(a), int(b)): float(v) for a, b, v in data.get("scores", [])}
    for row in data.get("routes", []):
        try:
            exp, imp, good, level, by, since, units, paid, status, idle = row
            d.routes.append(TradeRoute(int(exp), int(imp), str(good), int(level), int(by), int(since), float(units), float(paid), str(status), int(idle)))
        except (TypeError, ValueError):
            continue
    return d


def _note(state, kind, text: str, where=None, to: int | None = None) -> None:
    """Au journal du joueur `to` (par defaut le joueur solo)."""
    note(state, kind, text, where, to=PLAYER_TRIBE_ID if to is None else to)
