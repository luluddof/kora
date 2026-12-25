"""LES CAUSES DE GUERRE et les guerres de soumission.

Des MOTIFS naissent (guerre.set_casus ; ils durent CASUS_WEEKS et se
renouvellent chaque mois tant que la cause dure) :
  - LA TERRE : deux peuples a villages qui se partagent LAND_SHARED terres
    ou plus (state.overlap) : le plus nombreux, a l'etroit, a un motif
    ("Terres disputées").
  - UNE RESSOURCE : un peuple qui connait un metier (silex, sel, argile,
    argent) sans gisement sur ses terres, quand il y en a un a RES_RADIUS
    lieues de son village, au coeur des terres d'un voisin (CLAIM_PART des
    gens d'ici le suivent ; "Le silex de leurs terres").
  - UNE SUCCESSION : un chef meurt ; les peuples dont les chefs sont lies
    au sien par des mariages (une alliance, des mariages passes) peuvent
    reclamer, un sur deux ("Succession disputée", SUCCESSION_WEEKS).
  Un motif : declarer la guerre sans honte (guerre.war_verdict), et l'IA
  raide un voisin meme cordial (ai_war.fair_game).
LES GUERRES DE SOUMISSION de l'IA (chaque mois, un peuple sur quatre) :
  - un chef CONQUERANT vise un voisin bien plus faible (WEAK_RATIO, son
    pays compte), a portee (AI_CONQUEST_GAP) : s'ils sont allies, il rompt
    l'alliance - une trahison (diplo.betray) - et lui declare la guerre
    pour le soumettre ;
  - les autres chefs, seulement avec un motif, selon leur envie de tribut
    (approach "tribute").
  En guerre, l'IA exige la soumission quand elle a l'avantage (diplo
  "soumission" ; un joueur recoit une carte) ; sinon, a TRIBUTE_SCORE
  d'avantage, un TRIBUT DE GUERRE qui finit la guerre (diplo "tribut" ;
  celui qui voulait soumettre ne s'y resout qu'apres un an).
N'importe pas pygame.
"""

from __future__ import annotations

from src.kora import approach, chiefdom, chiefs, diplo, goods, influence, situations, systems
from src.kora.gamestate import is_human
from src.kora.log import LogKind
from src.kora.resources import PRESENT
from src.kora import guerre

CASUS_WEEKS = 56
SUCCESSION_WEEKS = 104
# Des terres partagees (state.overlap, continu) : assez pour se les disputer.
LAND_SHARED = 2.0
RES_RADIUS = 8
CLAIM_PART = 0.75
# Les ressources qu'on se dispute (les betes et le poisson vont et viennent).
CLAIM_RES = {
    "silex": "Le silex de leurs terres",
    "sel": "Le sel de leurs terres",
    "argile": "L'argile de leurs terres",
    "argent": "L'argent de leurs collines",
}
SUCCESSION_CLAIM = 0.5
WEAK_RATIO = 2.0
AI_CONQUEST_GAP = 30
CONQUER_CHANCE = 0.08
MOTIVE_CHANCE = 0.05
AI_MAX_WARS = 2
# L'avantage a partir duquel l'IA exige un tribut de guerre.
TRIBUTE_SCORE = 15


def monthly(state) -> None:
    systems.drive(monthly_steps(state))


def monthly_steps(state):
    """monthly en morceaux (sim._week_steps) : un village, un peuple a la
    fois (20 a 40 ms d'une traite sur une partie de l'an 48)."""
    _land_claims(state)
    yield
    yield from _resource_claims_steps(state)
    _successions(state)
    with diplo.frozen_relations(state):
        yield from _ai_wars_steps(state)
    yield from _ai_submissions_steps(state)


# --- les motifs ----------------------------------------------------------------------


def _villagers(state) -> set:
    return {s.tribe_id for s in state.sites.values() if s.kind == "village" and s.tribe_id in state.tribes}


def _rivals(state, a: int, b: int) -> bool:
    """Deux peuples qui peuvent se disputer quelque chose."""
    return a != b and diplo.in_contact(state, a, b) and b not in chiefdom.country(state, a)


def _disputes(state) -> list:
    """[(celui que les terres partagees serrent, l'autre)] : le plus nombreux
    des deux y trouve un motif."""
    owners, out = _villagers(state), []
    for (a, b), n in sorted(getattr(state, "overlap", {}).items()):
        if n >= LAND_SHARED and a in owners and b in owners and _rivals(state, a, b):
            out.append((a, b) if diplo.pop_of(state, a) >= diplo.pop_of(state, b) else (b, a))
    return out


def terres_disputees(state, tid: int) -> list:
    """[(voisin, est-ce lui qui y trouve un motif)] : les terres partagees de
    ce peuple (l'ecran : influence_dite)."""
    return [(a, True) if b == tid else (b, False) for a, b in _disputes(state) if tid in (a, b)]


def _land_claims(state) -> None:
    for presser, other in _disputes(state):
        _claim(state, presser, other, CASUS_WEEKS, "Terres disputées")


def _deposits_near(world, h, res: str) -> list:
    """Les gisements de `res` a RES_RADIUS cases (la carte ne change pas)."""
    memo = getattr(world, "_lands", None)
    if memo is None:
        memo = world._lands = {}
    key = ("claim", world._index(h), res)
    hit = memo.get(key)
    if hit is None:
        hit = memo[key] = [x for x in world.hexes_in_radius(h, RES_RADIUS) if world.resource(x, res) >= PRESENT] if world.resources else []
    return hit


def _resource_claims(state) -> None:
    systems.drive(_resource_claims_steps(state))


def _resource_claims_steps(state):
    world = state.world
    owners = _villagers(state)
    for site in sorted(state.sites.values(), key=lambda s: s.id):
        if site.kind != "village" or site.tribe_id not in state.tribes:
            continue
        yield
        tribe = state.tribes[site.tribe_id]
        found = goods.riches(world, site.hex)
        for craft in goods.CRAFTS.values():
            wanted = [r for r in craft.res if r in CLAIM_RES]
            if not wanted or craft.needs not in tribe.knowledge or any(r in found for r in craft.res):
                continue
            for res in wanted:
                for h in _deposits_near(world, site.hex, res):
                    owner, v = influence.dominant(world, h)
                    if owner in owners and v >= CLAIM_PART and _rivals(state, tribe.id, owner):
                        _claim(state, tribe.id, owner, CASUS_WEEKS, CLAIM_RES[res])
                        break


def _successions(state) -> None:
    """Un chef mort : les mariages donnent un droit sur sa succession.

    Le chef vu le mois d'avant est dans Tribe.chief_seen (un champ a lui :
    range dans flags, il etait purge chaque semaine comme une date de fin,
    et le motif ne naissait jamais). Le tirage (un sur deux) est a part
    (situations._rand) : il ne deplace pas le hasard du recit."""
    for tid in sorted(state.tribes):
        tribe = state.tribes[tid]
        chief = chiefs.chief_of(state, tid)
        if chief is None:
            continue
        before = tribe.chief_seen
        tribe.chief_seen = chief.pid
        if not before or before == chief.pid:
            continue
        for other in diplo.contacts_of(state, tid):
            if other not in state.tribes or not _rivals(state, other, tid):
                continue
            married = diplo.allied(state, tid, other) or any(m.key == "mariage" for m in diplo.of(state).mods.get(diplo.pair(tid, other), []))
            if not married or situations._rand(state, "succession", tid, other, chief.pid) >= SUCCESSION_CLAIM:
                continue
            _claim(state, other, tid, SUCCESSION_WEEKS, "Succession disputée : le sang de vos chefs")
            if is_human(state, other):
                diplo._note(state, LogKind.POLITIQUE, f"Le chef des {tribe.name} est mort : les mariages entre vos chefs vous donnent un droit sur leur succession (un motif de guerre, 2 ans).", to=other)


def _claim(state, a: int, b: int, weeks: int, why: str) -> None:
    new = not guerre.casus_of(state, a, b)
    guerre.set_casus(state, a, b, weeks, why)
    if new and is_human(state, a) and not why.startswith("Succession"):
        diplo._note(state, LogKind.POLITIQUE, f"Un motif de guerre contre les {state.tribes[b].name} : {why[0].lower() + why[1:]}.", to=a)


# --- les guerres de soumission de l'IA ------------------------------------------------------


def country_power(state, tid: int) -> float:
    return sum(diplo.power(state, t) for t in chiefdom.country(state, tid))


def _ai_wars(state) -> None:
    systems.drive(_ai_wars_steps(state))


def _ai_wars_steps(state):
    owners = _villagers(state)
    for tid in sorted(owners):
        tribe = state.tribes[tid]
        if tribe.is_player or (state.tick_count // 4 + tid) % 4:
            continue
        yield
        if chiefdom.lords_of(state, tid) or not guerre.diplomatic(state, tid):
            continue
        if len(guerre.wars_of(state, tid)) >= AI_MAX_WARS:
            continue
        if len(chiefdom.vassals_of(state, tid)) >= chiefdom.vassal_cap(state, tid):
            continue
        style = approach.of(state, tid)
        mine = country_power(state, tid)
        for other in diplo.contacts_of(state, tid):
            if other not in owners or not _rivals(state, tid, other) or guerre.declared_war(state, tid, other):
                continue
            if diplo.gap(state, tid, other) > AI_CONQUEST_GAP:
                continue
            # Un tribut (de guerre) qu'ils paient encore, une treve : on ne
            # redeclare pas (guerre.bond).
            if _bound(state, tid, other):
                continue
            theirs = country_power(state, other) + sum(country_power(state, t) for t in guerre.war_allies(state, other, tid))
            if mine < WEAK_RATIO * max(1.0, theirs):
                continue
            motive = guerre.motive_against(state, tid, other)
            if style == "conquerant":
                chance = CONQUER_CHANCE
            elif motive:
                chance = MOTIVE_CHANCE * approach.factor(state, tid, "tribute")
            else:
                continue
            if state.story_rng.random() >= chance:
                continue
            if diplo.allied(state, tid, other):
                if style != "conquerant":
                    continue
                # Le conquerant rompt sa parole : une trahison.
                diplo.break_pact(state, tid, other, "alliance")
                diplo.betray(state, tid, other)
            if diplo.evaluate(state, tid, other, "guerre").blocked:
                continue
            guerre.declare_war(state, tid, other, other)
            break


def _bound(state, tid: int, other: int) -> bool:
    """Un pacte lie tid au pays de other (une alliance, une treve, un tribut :
    guerre.bond refuserait la guerre), hors son alliance avec other lui-meme,
    qu'un conquerant rompt (une trahison)."""
    for t in [other] + sorted(chiefdom.country(state, other) - {other}):
        for p in diplo.pacts_between(state, tid, t):
            if p.kind in guerre.BONDS and not (t == other and p.kind == "alliance"):
                return True
    return False


def _ai_submissions(state) -> None:
    systems.drive(_ai_submissions_steps(state))


def _ai_submissions_steps(state):
    """L'IA qui a l'avantage exige la soumission de ceux qu'elle combat."""
    for tid in sorted(state.tribes):
        tribe = state.tribes[tid]
        if tribe.is_player or (state.tick_count // 4 + tid) % 2:
            continue
        yield
        for other in guerre.wars_of(state, tid):
            lead = guerre.score(state, tid, other)
            if lead <= 0:
                continue
            if not diplo.on_cooldown(state, tid, other, "soumission"):
                verdict = diplo.evaluate(state, tid, other, "soumission")
                if not verdict.blocked and (verdict.accepted or is_human(state, other)):
                    diplo.perform(state, tid, other, "soumission")
                    break
            # Pas de soumission a attendre : un tribut, qui finit la guerre
            # (celui qui voulait soumettre ne s'y resout qu'apres un an).
            if lead < TRIBUTE_SCORE or diplo.on_cooldown(state, tid, other, "tribut"):
                continue
            if guerre.goal_of(state, tid, other) and not guerre.long_war(state, tid, other):
                continue
            tribute = diplo.evaluate(state, tid, other, "tribut")
            if not tribute.blocked and (tribute.accepted or is_human(state, other)):
                diplo.perform(state, tid, other, "tribut")
                break
