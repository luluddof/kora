"""COMMENT UN PEUPLE APPREND : les conditions d'un savoir, son etat, le rythme.

tech.py porte l'arbre (les savoirs, leurs effets, les bonus) ; ici, ce qui
le fait avancer : ce qu'un peuple a vecu (update_practice : terrains,
ressources, hivers ; un village, toute sa zone : range_profile), ce qu'il
remplit (cond_progress ; un peuple FIXE apprend d'un voisin qui sait ce que
son pays ne montre pas : PLACE_KINDS, settled), l'etat de chaque
savoir (status, available), le rythme (learn_rate : population a l'ecoute,
chef, voisins qui savent), et la semaine (update_learning). Les VOIES de
l'age du bronze : la voie qui va a un peuple (preferred_voie : l'IA, le
conseil de la fiche) ; le MARQUEUR D'AGE (world_ages, age_lines).
Etage des systemes (tools/dependances.py). N'importe pas pygame.
"""

from __future__ import annotations

import heapq
import math

from src.kora import francais
from src.kora.gamestate import note
from src.kora.log import LogKind
from src.kora.peoples import children_alive, culture_of, living_tribe_ids
from src.kora.tech import (
    ERAS,
    VOIES,
    Cond,
    LEARN_POP,
    PIROGUE_COAST_WEEKS,
    SEE_RADIUS,
    TECHS,
    TROUPEAU_STEPPE_WEEKS,
    Tech,
    _plural,
    age_of,
    bonuses,
    effect_lines,
    lines_for,
    grant,
    missing_prereqs,
    closed,
    pan_of,
    summary,
    tick_memo,
    voie_of,
)
from src.kora.types import Hex, Season, Terrain
from src.kora.world import NEIGHBOR_DELTAS, axial_to_offset, cost_pct, is_inshore, offset_to_axial, river_pct
from src.kora import chiefdom, chiefs, diplo, draws, sites, systems, turning
from src.kora import points
from src.kora.places import influence_radius, site_of
from src.kora.resources import NAMES as RESOURCE_NAMES, PRESENT as RESOURCE_PRESENT
from src.kora.villages import land_profile


def _pop(state, tribe_id: int) -> int:
    return sum(b.population for b in state.bands.values() if b.tribe_id == tribe_id and b.population > 0)


def _lineage_all(state) -> dict:
    """Gens de chaque peuple et de tous les peuples nes de lui."""
    pop: dict = {}
    for b in state.bands.values():
        if b.population > 0:
            pop[b.tribe_id] = pop.get(b.tribe_id, 0) + b.population
    children: dict = {}
    for t in state.tribes.values():
        if t.origin and t.origin != t.id:
            children.setdefault(t.origin, []).append(t.id)
    out = {}
    for tid in state.tribes:
        total, seen, todo = 0, {tid}, [tid]
        while todo:
            cur = todo.pop()
            total += pop.get(cur, 0)
            for kid in children.get(cur, ()):
                if kid not in seen:
                    seen.add(kid)
                    todo.append(kid)
        out[tid] = total
    return out


def _lineage_pop(state, tribe_id: int) -> int:
    memo = tick_memo()
    if memo is None:
        return _lineage_all(state).get(tribe_id, 0)
    pops = memo.get("lineage")
    if pops is None:
        pops = memo["lineage"] = _lineage_all(state)
    return pops.get(tribe_id, 0)


def _bands(state, tribe_id: int) -> int:
    return sum(1 for b in state.bands.values() if b.tribe_id == tribe_id and b.population > 0)


def missing_lines(state, tribe_id: int, tech_id: str) -> list[str]:
    """Ce qui manque encore pour ce savoir (les lignes "manque" de
    detail_lines, sans leur retrait) : ce que le joueur doit voir d'abord."""
    return [text.strip() for text, kind in detail_lines(state, tribe_id, tech_id) if kind == "manque"]


# Les conditions de LIEU : des semaines sur un sol, pres d'une ressource,
# l'hiver, le rivage ou la steppe en vue. Un peuple FIXE (rien que des
# villages) ne va plus les vivre ailleurs que dans sa zone : un voisin qui
# sait le savoir le lui apprend (P2 : on apprend en vivant, et en vivant a
# cote de ceux qui savent ; sans cela, 49 peuples fixes sur 102 n'avaient
# jamais l'arc, 15 jamais l'epieu : revue du 2026-11-27).
PLACE_KINDS = ("weeks", "res", "tame", "seen")


def settled(state, tribe_id: int) -> bool:
    """Le peuple est FIXE : un village au moins, et plus aucune bande nomade
    (les troupes ne comptent pas : elles rentrent au village)."""
    memo = tick_memo()
    if memo is not None:
        found = memo.get("settled")
        if found is None:
            found = memo["settled"] = _settled_all(state)
        return tribe_id in found
    return tribe_id in _settled_all(state)


def _settled_all(state) -> frozenset:
    village, roaming = set(), set()
    for b in state.bands.values():
        if b.population <= 0:
            continue
        if b.village:
            village.add(b.tribe_id)
        elif b.kind != "armee":
            roaming.add(b.tribe_id)
    return frozenset(village - roaming)


def cond_progress(state, tribe, cond: Cond, eased: bool = False) -> tuple[int, int, str]:
    """(valeur, besoin, libelle) d'une condition pour cette tribu.
    eased : savoir vu chez un voisin, les semaines vecues comptent double ;
    et pour un peuple fixe, une condition de lieu est remplie (PLACE_KINDS)."""
    have, need, label = _cond_progress(state, tribe, cond, eased)
    if have < need and eased and cond.kind in PLACE_KINDS and settled(state, tribe.id):
        return need, need, f"{label} : un voisin qui le sait vous l'apprend"
    return have, need, label


def shown_progress(cond: Cond, have: int, need: int, label: str, sep: str = "") -> str:
    """Une condition et son compte, en mots. Remplie, LE VRAI COMPTE pour le
    peuple (2026-12-08, le testeur : "Un peuple de 30 (30/30)" quand il
    etait 46, et "Un peuple de 30" sans dire qu'il etait atteint) : "Un
    peuple de 30 : atteint, vous êtes 46" ; une autre condition remplie :
    "(1/1)" ; sinon "(have/need)", ou ": have sur need" (sep " : ", la
    colonne de l'objectif). Le rivage en vue, un fait : son nom seul."""
    if cond.kind in ("seen", "flag"):
        return label
    if have >= need:
        if cond.kind == "pop":
            base, _, why = label.partition(" (")
            return f"{base} : atteint, vous êtes {have}" + (f" ({why}" if why else "")
        return f"{label} : fait" if sep else f"{label} ({need}/{need})"
    if sep:
        base, _, why = label.partition(" (") if cond.kind == "pop" else (label, "", "")
        return f"{base}{sep}{have} sur {need}" + (f" ({why}" if why else "")
    return f"{label} ({have}/{need})"


def _cond_progress(state, tribe, cond: Cond, eased: bool = False) -> tuple[int, int, str]:
    kind = cond.kind
    if kind == "pop":
        # Les peuples nes du votre (clans partis fonder le leur) comptent :
        # un peuple fixe, reduit a ses villages, n'est pas sans savoirs.
        own = _pop(state, tribe.id)
        have = max(own, _lineage_pop(state, tribe.id))
        # Ce qu'il compte, en mots (2026-12-04, le testeur : "Peuple 120 : 56
        # sur 120" quand la barre du haut disait 54 gens) : vos gens (le
        # nombre de la barre) et ceux des peuples nes du votre.
        label = f"Un peuple de {cond.need}" + (f" (vos {own} gens et {have - own} des peuples nés du vôtre)" if have > own else "")
        return have, cond.need, label
    if kind in ("weeks", "res"):
        need = -(-cond.need // 2) if eased else cond.need
        prefix = "res:" if kind == "res" else ""
        have = sum(tribe.practice.get(prefix + _key(t), 0) for t in cond.terrains)
        if cond.label == "hiver local":
            return have, need, f"{need} sem. d'hiver local"
        if kind == "res":
            by_trade = trade_goods_for(cond.terrains)
            if by_trade:
                names = " ou ".join(_GOOD_NAMES[g] for g in by_trade)
                return have, need, f"{need} sem. {cond.label}, ou en ayant {names} par l'échange"
            return have, need, f"{need} sem. {cond.label}"
        # « 4 sem. en côte » : deux joueurs neufs ont campe des semaines dans un marais, au bord de la mer, sans que rien ne compte.
        return have, need, f"{need} sem. sur une case Côte" if cond.label == "côte" else f"{need} sem. en {cond.label}"
    if kind == "winters":
        return tribe.practice.get("hivers", 0), cond.need, f"{_plural(cond.need, 'hiver')} traversé{'s' if cond.need > 1 else ''}"
    if kind == "prestige":
        return tribe.prestige, cond.need, f"Prestige {cond.need}"
    if kind == "bands":
        # Les bandes qu'on a eues comptent : un peuple fixe n'en forme plus,
        # et ses clans partis etaient les siens.
        have = max(tribe.practice.get("bandes", 0), _bands(state, tribe.id) + children_alive(state, tribe.id))
        return have, cond.need, f"Avoir eu {_plural(cond.need, 'bande')}"
    if kind == "seen":
        seen = tribe.shore_seen if cond.label == "rivage" else tribe.steppe_seen
        return int(seen), 1, f"{cond.label.capitalize()} en vue"
    if kind == "flag":
        flags = getattr(tribe, "flags", {}) or {}
        have = 1 if cond.label in flags else 0
        return have, 1, _FLAG_LABELS.get(cond.label, cond.label)
    if kind == "camp_years":
        return sites.oldest_camp_years(state, tribe.id), cond.need, f"Un campement tenu {francais.nombre(cond.need, 'an')}"
    if kind in ("contacts", "friends", "allies"):
        have = {
            "contacts": diplo.contact_count,
            "friends": diplo.friend_count,
            "allies": diplo.ally_count,
        }[kind](state, tribe.id)
        label = {
            "contacts": f"Connaître {_plural(cond.need, 'autre peuple')}",
            # « 1 peuple cordial : 0 sur 1 », et l'ecran Peuples en compte trois : la, « cordial » commence a 15 (le onzieme joueur neuf, 2026-12-30).
            "friends": f"{_plural(cond.need, 'peuple')} à relation 20 ou plus",
            "allies": _plural(cond.need, "allié"),
        }[kind]
        return have, cond.need, label
    if kind == "vassals":
        n = len(chiefdom.vassals_of(state, tribe.id))
        return n, cond.need, f"{_plural(cond.need, 'tributaire')}"
    if kind == "kin_villages":
        return chiefdom.kin_villages(state, tribe.id), cond.need, f"{_plural(cond.need, 'village frère')} ou tributaire{'s' if cond.need > 1 else ''}"
    if kind == "tame":
        # Un evenement (le drapeau), ou le temps passe pres du gibier.
        flags = getattr(tribe, "flags", {}) or {}
        weeks = sum(tribe.practice.get("res:" + _key(t), 0) for t in cond.terrains)
        have = cond.need if cond.label in flags else min(weeks, cond.need)
        return have, cond.need, f"Apprivoiser des louveteaux (événement), ou {cond.need} sem. près du gibier"
    if kind == "town":
        return town_pop(state, tribe.id), cond.need, f"Un village de {cond.need} habitants"
    if kind in ("villages", "village_years"):
        if kind == "villages":
            return sites.village_count(state, tribe.id), cond.need, _plural(cond.need, "village")
        return sites.oldest_village_years(state, tribe.id), cond.need, f"Un village tenu {francais.nombre(cond.need, 'an')}"
    return 0, 1, "?"


# Drapeaux poses par les evenements, lus par les conditions de savoirs.
_FLAG_LABELS = {
    "louveteaux": "Avoir apprivoisé des louveteaux (événement)",
}


def _key(terrain) -> str:
    return terrain if isinstance(terrain, str) else terrain.value


def _neighbors_know(state, tribe_id: int, tech_id: str) -> list:
    return diplo.teachers(state, tribe_id, tech_id)


def conditions_met(state, tribe, tech: Tech) -> bool:
    eased = bool(_neighbors_know(state, tribe.id, tech.id))
    for cond in tech.conds:
        have, need, _label = cond_progress(state, tribe, cond, eased)
        if have < need:
            return False
    return True


def status(state, tribe_id: int, tech_id: str) -> str:
    """"connu", "en_cours", "disponible", "attente" (prerequis OK, pas les
    conditions ; un grand tournant : pas encore arrive chez lui),
    "verrouille" (prerequis manquants), "absent" (un tirage : il ne
    viendra pas, draws.py) ou "ferme" (d'une autre voie que celle du
    peuple : tech.closed)."""
    tribe = state.tribes[tribe_id]
    tech = TECHS[tech_id]
    if tech_id in tribe.knowledge:
        return "connu"
    if closed(tribe, tech):
        return "ferme"
    if systems.fn("arbre.allume")(state):
        # Rien ne s'etudie : la marque vient quand les mains savent (arbre.marquer).
        return "attente"
    # Les PREREQUIS d'abord, toujours : des points deja la (un peuple
    # absorbe, un evenement, un arbre d'une autre version) ne les
    # remplacent pas ; ils sont gardes pour plus tard (kept_points).
    blocked = bool(missing_prereqs(tribe, tech))
    if not blocked and tribe.learning == tech_id:
        # Un savoir commence se finit : les conditions (terrains, bandes...)
        # ne comptent que pour le commencer.
        return "en_cours"
    # Le sort et l'arrivee des grands tournants AVANT les points deja la : un
    # seul point (une carte, un peuple absorbe) ne rend pas "disponible" un
    # savoir que le sort a ecarte, ni un tournant pas encore arrive (revue
    # du 2026-11-27).
    if draws.absent(state, tribe_id, tech_id):
        return "absent"
    if blocked:
        return "verrouille"
    if tech.turning:
        # Un grand tournant s'adopte quand il est arrive chez soi.
        return "disponible" if turning.presence(tribe, tech_id) >= 100.0 else "attente"
    if tribe.progress.get(tech_id, 0.0) > 0:
        # Des points deja la : on le reprend sans en remplir les conditions.
        return "disponible"
    if not conditions_met(state, tribe, tech):
        return "attente"
    return "disponible"


def kept_points(state, tribe_id: int, tech_id: str) -> int:
    """Les points deja acquis sur un savoir (gardes meme s'il est verrouille)."""
    return int(state.tribes[tribe_id].progress.get(tech_id, 0.0))


def available(state, tribe_id: int) -> list[str]:
    """Les savoirs "disponible" ou "en_cours" (status), dans l'ordre de
    TECHS. Un savoir connu, ou dont un prerequis manque, ne l'est jamais
    (status : "connu", "absent" ou "verrouille") : passe sans chercher son
    tirage (draws.absent remonte tous ses prerequis ; 2026-12-10, tour 6
    quater : l'alerte la refaisait chaque semaine, 2 a 3 ms). La meme liste."""
    known = state.tribes[tribe_id].knowledge
    return [
        tid for tid, t in TECHS.items()
        if tid not in known and all(p in known for p in t.prereqs) and status(state, tribe_id, tid) in ("disponible", "en_cours")
    ]


def _learning_pop(state, tribe_id: int) -> int:
    """Les clans indociles n'apportent plus rien a la tribu."""
    return sum(
        b.population
        for b in state.bands.values()
        if b.tribe_id == tribe_id and b.population > 0 and chiefs.obeys(state, b)
    )


def base_rate(state, tribe_id: int) -> float:
    learn = bonuses(state.tribes[tribe_id]).learn if tribe_id in state.tribes else 1.0
    return (1.0 + _learning_pop(state, tribe_id) / LEARN_POP) * chiefs.learn_mult(state, tribe_id) * learn


def diffusion_bonus(state, tribe_id: int, tech_id: str | None) -> float:
    """Part d'apprentissage en plus quand des voisins connaissent le savoir."""
    if tech_id is None:
        return 0.0
    return diplo.diffusion_bonus(state, tribe_id, tech_id)


def learn_rate(state, tribe_id: int, tech_id: str | None = None) -> float:
    rate = base_rate(state, tribe_id)
    if tech_id is not None:
        rate *= 1.0 + diffusion_bonus(state, tribe_id, tech_id)
    return rate


def weeks_left(state, tribe_id: int, tech_id: str) -> int:
    tribe = state.tribes[tribe_id]
    left = max(0.0, TECHS[tech_id].cost - tribe.progress.get(tech_id, 0.0))
    rate = learn_rate(state, tribe_id, tech_id)
    return int(-(-left // rate)) if rate > 0 else 999


def _food_tip(state, band, prov: dict, tech_id: str, most: float, what: str) -> tuple[str, bool, bool] | None:
    """Un savoir qui garderait de quoi manger : seulement s'il peut s'etudier
    maintenant (status : pas verrouille, pas absent, pas d'une autre voie).
    Ce qu'il garderait (au plus "most") : ce que la reserve perd a son
    plafond APRES la fin de l'etude (bands.provisions "spill_weeks" ;
    weeks_left), pas avant. Le 2026-12-08 (tour 5, en jouant sa partie) :
    "apprenez Fumage et sechage, environ 145 vivres de plus pour l'hiver",
    24 semaines d'etude quand l'hiver venait dans 18 et que tout le
    debordement tombait avant : le conseil mentait. Fini trop tard pour cet
    hiver, il est dit pour les suivants (s'il garde au moins une semaine de
    plus). (conseil, suffit-il seul ?, trop tard pour cet hiver ?), ou None."""
    if tech_id not in TECHS or most < 1:
        return None
    now = status(state, band.tribe_id, tech_id)
    if now not in ("disponible", "en_cours"):
        return None
    study = weeks_left(state, band.tribe_id, tech_id)
    gain = min(most, sum(lost for k, lost in prov.get("spill_weeks", ()) if k > study))
    name = TECHS[tech_id].name
    if gain < 1:
        if prov.get("spill", 0) < 1 or study >= 999:
            return None
        when = francais.nombre(study, "semaine")
        doing = f"finissez {name}" if now == "en_cours" else f"apprenez {name} (Savoirs)"
        return f"{doing} pour les hivers suivants : {what}, mais {when} d'étude, trop tard pour celui-ci", False, True
    doing = f"finissez {name} (à l'étude)" if now == "en_cours" else f"apprenez {name} (Savoirs)"
    short = prov.get("short", 0) if prov.get("out") is not None else 0
    return f"{doing} : {what}, environ {gain:.0f} vivres de plus pour l'hiver", gain >= short, False


def food_advice(state, band, prov=None) -> list[tuple[str, bool]]:
    """systems.FOOD_ADVICE : APPRENDRE DE QUOI GARDER CE QUI DEBORDE (2026-12-08,
    tour 5, le testeur : chaque hiver tuait le quart du peuple, la reserve
    pleine au maximum avant l'hiver ; en mesurant sa partie, appris seul,
    Fumage ne sauvait pas l'hiver d'une bande trop nombreuse). Fumage et
    sechage (des semaines de reserve en plus), Huttes et campements (un
    campement garde le reste) : ce que la reserve perd a son plafond apres
    la fin de l'etude (_food_tip), et s'il suffit seul a combler le manque
    ("short"). Un savoir fini trop tard pour cet hiver : un seul conseil pour
    les suivants (Fumage d'abord : il garde sans geste), apres les autres."""
    if prov is None or prov.get("spill", 0) < 1 or band.village or band.kind == "armee":
        return []
    tribe = state.tribes.get(band.tribe_id)
    if tribe is None:
        return []
    need = max(1.0, prov["need"])
    spill = prov["spill"]
    tips = []
    add = TECHS["fumage"].effects.get("stock_weeks", 0) if "fumage" in TECHS else 0
    weeks = prov.get("cap_weeks") or round(prov.get("cap", 0) / need)
    tips.append(_food_tip(state, band, prov, "fumage", min(spill, add * need), f"{weeks + add} semaines de réserve par personne"))
    if bonuses(tribe).camps <= 0:
        tips.append(_food_tip(state, band, prov, "huttes", min(spill, sites.CAMP_STORE), "un campement garde le reste"))
    now = [(text, alone) for text, alone, late in filter(None, tips) if not late]
    later = [(text, alone) for text, alone, late in filter(None, tips) if late]
    return now + later[:1]


def choose(state, tribe_id: int, tech_id: str) -> bool:
    """Commencer (ou reprendre) l'apprentissage d'un savoir disponible."""
    if tech_id not in TECHS or status(state, tribe_id, tech_id) != "disponible":
        return False
    state.tribes[tribe_id].learning = tech_id
    return True


def shown(state, tribe_id: int, pick: str | None, goal: str | None = None) -> str | None:
    """LE SAVOIR DE LA FICHE (l'ecran des Savoirs, 2026-12-02) : celui qu'on
    a clique, sinon celui a l'etude, sinon celui que l'objectif demande
    (goal : objectifs.goal_tech ; 2026-12-03, la fiche s'ouvrait sur Chasse
    a l'epieu quand l'objectif demandait Huttes et campements), sinon le
    premier qu'on peut apprendre. Le dessin de la fiche ET son bouton
    Apprendre lisent cette regle : la fiche montrait Cueillette, Apprendre
    allume, et le clic ne faisait rien tant qu'on n'avait pas clique la
    carte dans l'arbre (le testeur)."""
    if pick in TECHS:
        return pick
    tribe = state.tribes.get(tribe_id)
    if tribe is None:
        return None
    if tribe.learning in TECHS:
        return tribe.learning
    if goal in TECHS and goal not in tribe.knowledge:
        return goal
    return next(iter(available(state, tribe_id)), None)


def il_faut(state, tech_id: str, tribe_id: int = 0) -> str:
    """CE QUI MANQUE A UN BATIMENT, UN METIER, UNE TROUPE (un savoir exige) : « Il faut connaître Poterie » ; quand
    l'arbre pousse tout seul, personne ne l'apprend : les gestes qui le donnent, « Il faut savoir faire : la poterie cuite ».
    tribe_id : ou en est CE peuple (« Il faut faire encore mieux : Serment (45 %) »)."""
    if systems.fn("arbre.allume")(state):
        dit = systems.fn("arbre_lu.manque")(state, tribe_id, tech_id) if tribe_id else ""
        dit = dit or (f"savoir faire : {vient}" if (vient := systems.fn("arbre_lu.vient_de")(tech_id)) else "")
        if dit:
            return f"Il faut {dit}"
    return f"Il faut connaître {TECHS[tech_id].name}"


def nom_exige(state, tech_id: str, tribe_id: int = 0) -> str:
    """Le meme, en un mot (une pastille, une parenthese) : « Poterie », ou « la poterie cuite », « le serment (45 %) »."""
    if tech_id not in TECHS:
        return tech_id
    dit = il_faut(state, tech_id, tribe_id)
    return dit.split(" : ", 1)[1] if " : " in dit else TECHS[tech_id].name


def why_not(state, tribe_id: int, tech_id: str) -> str:
    """Pourquoi ce savoir ne s'apprend pas maintenant ("" : il le peut) : le
    bouton Apprendre eteint le dit au clic (commands._learn)."""
    if tech_id not in TECHS or tribe_id not in state.tribes:
        return "Ce savoir n'existe pas."
    t = TECHS[tech_id]
    st = status(state, tribe_id, tech_id)
    if st == "disponible":
        return ""
    if st == "connu":
        return f"Votre peuple sait déjà {t.name}."
    if st == "en_cours":
        weeks = weeks_left(state, tribe_id, tech_id)
        return f"{t.name} est déjà à l'étude : encore {_plural(weeks, 'semaine')}."
    if st == "ferme":
        return f"{t.name} est fermé : votre peuple a pris une autre voie."
    if systems.fn("arbre.allume")(state):
        return f"Rien ne s'étudie : {t.name} vient tout seul, le jour où vos gens savent faire {systems.fn('arbre_lu.vient_de')(tech_id)}."
    if st == "absent":
        return f"{t.name} ne viendra pas : {draws.why_absent(state, tribe_id, tech_id)}"
    if st == "verrouille":
        names = ", ".join(p.name for p in missing_prereqs(state.tribes[tribe_id], t))
        return f"Pas encore : il faut d'abord {names}."
    if t.turning:
        return f"Pas encore : {t.name} n'est pas arrivé chez vous (un grand tournant vient de ceux qui l'ont adopté)."
    missing = missing_lines(state, tribe_id, tech_id)
    if missing:
        more = f" (et {_plural(len(missing) - 2, 'autre chose')})" if len(missing) > 2 else ""
        return "Pas encore : il manque " + " ; ".join(missing[:2]) + more + "."
    return "Pas encore : ses conditions ne sont pas remplies."


def auto_choose(state, tribe_id: int) -> str | None:
    """Choix de l'IA (et du robot des tests) : son gout, sinon le moins cher."""
    tribe = state.tribes[tribe_id]
    if tribe.learning:
        return tribe.learning
    ready = [tid for tid in TECHS if status(state, tribe_id, tid) == "disponible"]
    if not ready:
        return None
    taste = culture_of(tribe).taste
    # Les voies : l'IA prend celle qui lui va (preferred_voie) et l'attend ;
    # l'autre, seulement s'il n'y a plus rien d'autre a apprendre.
    entries = [tid for tid in ready if TECHS[tid].turning and TECHS[tid].voie]
    if entries:
        keep = VOIES[preferred_voie(state, tribe)].tournant
        ready = [tid for tid in ready if tid not in entries or tid == keep] or ready
    # Un grand tournant arrive chez soi passe avant tout : il ouvre un pan.
    ready.sort(key=lambda tid: (not TECHS[tid].turning, taste.index(tid) if tid in taste else 99, TECHS[tid].cost, tid))
    choose(state, tribe_id, ready[0])
    return ready[0]


def town_pop(state, tribe_id: int) -> int:
    """Les habitants du plus gros village d'un peuple (la condition "town")."""
    return max((b.population for b in state.bands.values() if b.tribe_id == tribe_id and b.village), default=0)


def preferred_voie(state, tribe) -> str:
    """La voie qui va a un peuple (l'IA, et le conseil de la fourche) : la
    steppe a qui a vecu en steppe et en plaine avec ses betes, la cite a qui
    a un gros village, ses champs et sa vallee. On compte la PART de sa vie
    passee sur chaque sol (Tribe.practice), pas les semaines : un vieux
    peuple n'est pas plus nomade qu'un jeune."""
    known = tribe.knowledge
    lived = sum(tribe.practice.get(_key(t), 0) for t in Terrain) or 1

    def share(key: str) -> float:
        return tribe.practice.get(key, 0) / lived

    steppe = 3.0 * (share("steppe") + 0.6 * share("plaine") + 0.3 * share("savane"))
    steppe += 0.4 * sum(1 for k in ("cheval", "troupeau", "lait", "bovins") if k in known)
    cite = town_pop(state, tribe.id) / 250.0 + 1.5 * share("vallee")
    cite += 0.4 * sum(1 for k in ("irrigation", "araire", "champs", "maisons") if k in known)
    return "steppe" if steppe > cite else "cite"


# La memoire des regards (GameState.scan_memo) : vide au-dela (elle se refait).
SCAN_MEMO_MAX = 100_000


# LA PORTEE D'UN VILLAGE : jusqu'ou vont ses chasseurs, ses betes, son bois.
VILLAGE_RADIUS = 5
# Un pas en biais (deux lieux en escalier, en ligne droite) : racine de 3 sur 2
# du cout des deux pas.
DIAGONAL = math.sqrt(3.0) / 2.0
# Ce que coute a la portee d'un village chaque lieu traverse (une plaine : 1).
RANGE_COST = {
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


def hunting_range(world, center, radius: int) -> tuple[list, list]:
    """Les lieux ou vont les chasseurs d'un village, et ce qu'il en coute pour
    y arriver (somme des RANGE_COST des lieux traverses, le centre compte 0) :
    le chemin le moins cher, dans le disque du rayon, sans depasser `radius` ;
    comme la marche, plus loin en descendant le cours d'une riviere, moins en
    le remontant ou en la passant (world.river_pct). Le sol ne change pas."""
    origin = world.canonicalize(center)
    if origin is None:
        return [], []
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
        # Le sol, et sa variation sur un meme sol (world.cost_pct, comme la
        # marche).
        (c0, r0), (c1, r1) = world._index(h), world._index(nb)
        step = RANGE_COST.get(world.terrain(nb), 1.0) * pct[r1][c1] / 100.0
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
        # cher des deux escaliers : la portee rayonne en rond.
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
    return hexes, costs


def range_profile(world, site) -> tuple:
    """Les sols et les ressources (0,4 et plus) du PAYS d'un village : la ou
    portent sa chasse, son bois, ses betes (hunting_range, a VILLAGE_RADIUS,
    plus avec la pierre levee). Plus large que ses champs
    (villages.land_profile) : un village vit de tout son pays. La carte ne
    change pas : memorise sur le monde, par lieu et par rayon."""
    radius = influence_radius(site, VILLAGE_RADIUS)
    memo = world.__dict__.get("_range_lands")
    if memo is None:
        memo = world.__dict__["_range_lands"] = {}
    key = (world._index(site.hex), radius)
    hit = memo.get(key)
    if hit is not None:
        return hit
    hexes, _costs = hunting_range(world, site.hex, radius)
    terrains, found = set(), set()
    for x in hexes:
        terrains.add(world.terrain(x))
        if world.resources:
            found.update(n for n in RESOURCE_NAMES if world.resource(x, n) >= RESOURCE_PRESENT)
    hit = memo[key] = (frozenset(terrains), frozenset(found))
    return hit


# Les lieux de rivage et de steppe, par bout de ligne de SIGHT_BLOCK
# colonnes (_seen_from) : un regard neuf ne fait que les bouts qu'il touche.
SIGHT_BLOCK = 32


def _sight_block(world, row: int, block: int) -> tuple:
    """Les colonnes d'un bout de ligne de la carte (SIGHT_BLOCK colonnes) :
    (le rivage : is_inshore ; la steppe ou la savane), dans l'ordre. La
    carte ne change pas : gardees sur le monde."""
    memo = world.__dict__.get("_sight_blocks")
    if memo is None:
        memo = world.__dict__["_sight_blocks"] = {}
    key = (row, block)
    got = memo.get(key)
    if got is None:
        line = world._terrains[row]
        first = block * SIGHT_BLOCK
        cols = range(first, min(world.width, first + SIGHT_BLOCK))
        shore = [c for c in cols if line[c] is Terrain.EAU and world.inshore_at(c, row)]
        steppe = [c for c in cols if line[c] is Terrain.STEPPE or line[c] is Terrain.SAVANE]
        got = memo[key] = (shore, steppe)
    return got


def _col_spans(lo: int, hi: int, width: int, wrap: bool) -> list:
    """Les colonnes de lo a hi : [(debut, fin)] dans la carte, le monde
    replie en largeur."""
    if not wrap:
        lo, hi = max(lo, 0), min(hi, width - 1)
        return [(lo, hi)] if lo <= hi else []
    if hi - lo + 1 >= width:
        return [(0, width - 1)]
    lo, hi = lo % width, hi % width
    return [(lo, hi)] if lo <= hi else [(lo, width - 1), (0, hi)]


def _seen_from(world, pt: tuple, radius: int, which: int) -> bool | None:
    """UN RIVAGE (which 0) OU UNE STEPPE (1 : steppe ou savane) DANS LE
    REGARD (points.around(..., radius) du point pt) ? Le meme disque
    (points.cells_near : a radius + 1 lieux ou moins de la case du point,
    world.distance, et a radius lieux ou moins du point, la vraie distance
    arrondie), sans le dresser : seulement les lieux de ce genre des bouts
    de ligne qu'il touche (2026-12-10, tour 6 quater : chaque point neuf
    d'une bande dressait un disque de 900 lieux, 10 a 25 ms ; jusqu'a 200 ms
    par semaine quand les bandes marchent ; 0,3 ms ainsi). Le disque est un
    cercle (world.true_distance) : les rangees, plus serrees, vont aussi loin
    que world._radius_deltas ; les colonnes, a radius + 2 ou moins. None :
    un monde trop etroit (le disque y fait le tour : regarder lieu par
    lieu)."""
    reach = radius + 1
    width = world.width
    if world.wrap_x and width <= 2 * reach:
        return None
    base = points.cell_of(world, pt[0], pt[1])
    bc, br = axial_to_offset(base)
    fine, half = points.FINE, points.FINE // 2
    rows = (2 * reach) * 10000 // 17320 + 2
    spans = _col_spans(bc - reach - 1, bc + reach + 1, width, world.wrap_x)
    for row in range(max(0, br - rows), min(world.height, br + rows + 1)):
        for lo, hi in spans:
            for block in range(lo // SIGHT_BLOCK, hi // SIGHT_BLOCK + 1):
                for c in _sight_block(world, row, block)[which]:
                    if lo <= c <= hi:
                        h = offset_to_axial(c, row)
                        if world.distance(base, h) <= reach and (points.length(world, pt, points.center(h)) + half) // fine <= radius:
                            return True
    return False


def update_practice(state, count: bool = True) -> None:
    """Ce que chaque tribu a vecu cette semaine : terrains sous ses bandes,
    hiver local, rivage et steppe en vue, ressources du pays."""
    systems.drive(update_practice_steps(state, count))


def update_practice_steps(state, count: bool = True):
    """update_practice en morceaux (sim._week_steps) : un peuple, un regard
    a la fois (la premiere semaine apres le chargement, les zones des
    villages se calculent : 280 ms d'une traite sur une partie de l'an 48)."""
    world = state.world
    by_tribe: dict[int, list] = {}
    for b in state.bands.values():
        if b.population > 0:
            by_tribe.setdefault(b.tribe_id, []).append(b)
    has_res = bool(getattr(world, "resources", None))
    vivant = systems.fn("arbre.allume")(state)
    for tribe in list(state.tribes.values()):
        yield
        if state.tribes.get(tribe.id) is not tribe:
            continue
        bands = by_tribe.get(tribe.id, [])
        if not tribe.shore_seen or not tribe.steppe_seen:
            for band in bands:
                yield
                if state.bands.get(band.id) is not band:
                    continue
                # La carte ne change pas : d'un POINT deja examine (le regard
                # part du point : points.around), avec ce que le peuple a
                # deja vu, rien de neuf a montrer. Ce qu'il a vu est dans la
                # cle : un retour en arriere (sim.snapshot) qui le lui fait
                # oublier fait regarder de nouveau (revue du 2026-11-27).
                seen_before = (tribe.shore_seen, tribe.steppe_seen)
                memo = (tribe.id, points.point_of(world, band)) + seen_before
                if memo in state.scan_memo:
                    continue
                if band.village:
                    # Un village voit toute sa zone (range_profile).
                    site = site_of(state, band)
                    if site is not None:
                        zone = range_profile(world, site)[0]
                        if Terrain.COTE in zone:
                            tribe.shore_seen = True
                        if Terrain.STEPPE in zone or Terrain.SAVANE in zone:
                            tribe.steppe_seen = True
                # Ce que le regard voit (_seen_from : seulement les lieux de
                # rivage et de steppe autour, pas tout le disque) ; le meme
                # resultat que de parcourir le disque.
                pt = memo[1]
                shore = tribe.shore_seen or _seen_from(world, pt, SEE_RADIUS, 0)
                steppe = tribe.steppe_seen or _seen_from(world, pt, SEE_RADIUS, 1)
                if shore is None or steppe is None:
                    for h in points.around(world, band, SEE_RADIUS):
                        if tribe.shore_seen and tribe.steppe_seen:
                            break
                        if not tribe.shore_seen and is_inshore(world, h):
                            tribe.shore_seen = True
                        if not tribe.steppe_seen and world.terrain(h) in (Terrain.STEPPE, Terrain.SAVANE):
                            tribe.steppe_seen = True
                else:
                    tribe.shore_seen, tribe.steppe_seen = shore, steppe
                if (tribe.shore_seen, tribe.steppe_seen) == seen_before:
                    if len(state.scan_memo) >= SCAN_MEMO_MAX:
                        state.scan_memo.clear()
                    state.scan_memo.add(memo)
        if not count:
            continue
        seen = set()
        winter = False
        near: set = set()
        for band in bands:
            if band.village:
                yield
            terrains, found = autour(state, band)
            seen |= terrains
            near |= found
            if world.hex_season(band.position) is Season.HIVER:
                winter = True
        if len(bands) > tribe.practice.get("bandes", 0):
            tribe.practice["bandes"] = len(bands)
        if has_res:
            near |= par_echange(tribe)
        if vivant:
            systems.fn("arbre.vu")(tribe, seen, near, state.tick_count)
        for terrain in seen:
            tribe.practice[terrain.value] = min(999, tribe.practice.get(terrain.value, 0) + 1)
        for res in near:
            key = "res:" + res
            tribe.practice[key] = min(999, tribe.practice.get(key, 0) + 1)
        if winter:
            tribe.practice["hiver"] = min(999, tribe.practice.get("hiver", 0) + 1)
        # Compteurs historiques de la pirogue et du troupeau (bornes).
        if Terrain.COTE in seen and tribe.coast_weeks < PIROGUE_COAST_WEEKS:
            tribe.coast_weeks += 1
        if (Terrain.STEPPE in seen or Terrain.SAVANE in seen) and tribe.steppe_weeks < TROUPEAU_STEPPE_WEEKS:
            tribe.steppe_weeks += 1


def autour(state, band) -> tuple:
    """(les sols, les ressources) pres de cette bande, cette semaine."""
    world = state.world
    if not band.village:
        return {world.terrain(band.position)}, world.resources_near(band.position) if getattr(world, "resources", None) else frozenset()
    # Un village vit de ses terres : chasse, peche, cueillette et glaise de tout son pays, ses champs (villages.FIELD_RADIUS) et toute sa zone
    # (range_profile : la ou vont ses chasseurs).
    terrains, found = land_profile(world, band.position)
    site = site_of(state, band)
    if site is not None:
        sols, pres = range_profile(world, site)
        terrains, found = terrains | sols, found | pres
    return terrains, found if getattr(world, "resources", None) else frozenset()


def par_echange(tribe) -> set:
    """Le sel, les pots, les haches qui arrivent par l'echange : on apprend a connaitre ce qu'on n'a pas chez soi."""
    goods = getattr(tribe, "goods", None) or {}
    return {r for good, found in _GOOD_RESOURCE.items() if goods.get(good, 0.0) > 0 for r in found}


# Les biens qui font connaitre une ressource qu'on n'a pas chez soi : tant
# qu'on en a en reserve (par l'echange), chaque semaine compte comme une
# semaine "pres de" cette ressource (les conditions "res" des savoirs).
_GOOD_RESOURCE = {
    "sel": ("sel",),
    "poteries": ("argile",),
    "haches": ("silex",),
    "etoffes": ("chevres",),
    "cuirs": ("aurochs", "chevaux", "chevres", "rennes"),
    "poutres": ("bois",),
    "teintures": ("ocre",),
    "lames": ("obsidienne",),
    "parures_ambre": ("ambre",),
    "objets_cuivre": ("cuivre",),
}
_GOOD_NAMES = {
    "sel": "du sel", "poteries": "des poteries", "haches": "des haches polies", "etoffes": "des étoffes", "cuirs": "des cuirs",
    "poutres": "du bois d'œuvre", "teintures": "des teintures", "lames": "des lames d'obsidienne", "parures_ambre": "des parures d'ambre",
    "objets_cuivre": "des objets de cuivre",
}


def trade_goods_for(terrains) -> list[str]:
    """Les biens qui, recus par l'echange, valent ces ressources."""
    return [g for g, found in _GOOD_RESOURCE.items() if any(r in found for r in terrains)]


def count_winter(state) -> None:
    """Fin de l'hiver : chaque tribu vivante a traverse un hiver de plus."""
    living = {b.tribe_id for b in state.bands.values() if b.population > 0}
    for tribe in state.tribes.values():
        if tribe.id in living:
            tribe.practice["hivers"] = tribe.practice.get("hivers", 0) + 1


def update_learning(state) -> None:
    """Chaque semaine : l'apprentissage avance ; l'IA choisit le suivant (une
    semaine sur quatre, decalee selon le peuple ; un peuple eteint ne
    cherche plus)."""
    systems.drive(update_learning_steps(state))


def update_learning_steps(state):
    """update_learning en morceaux (sim._week_steps) : un peuple a la fois."""
    with diplo.frozen_relations(state):
        yield from _update_learning_steps(state)


def _update_learning_steps(state):
    if systems.fn("arbre.allume")(state):
        # L'ARBRE QUI POUSSE remplace la recherche (arbre.py).
        yield from systems.fn("arbre.semaine_steps")(state)
        return
    living = {b.tribe_id for b in state.bands.values() if b.population > 0}
    for tribe in list(state.tribes.values()):
        if tribe.id not in living:
            continue
        yield
        if state.tribes.get(tribe.id) is not tribe:
            continue
        if not tribe.is_player and not tribe.learning and (state.tick_count + tribe.id) % 4 == 0:
            auto_choose(state, tribe.id)
        tid = tribe.learning
        if not tid:
            continue
        if tid in tribe.knowledge or tid not in TECHS or closed(tribe, TECHS[tid]):
            # Su, inconnu, ou d'une voie fermee : on n'etudie plus.
            tribe.learning = None
            continue
        missing = missing_prereqs(tribe, TECHS[tid])
        if missing:
            # Sans ses prerequis, on ne l'etudie pas : il s'arrete, ses
            # points restent acquis.
            tribe.learning = None
            if tribe.is_player:
                note(state, LogKind.DECOUVERTE, f"{TECHS[tid].name} s'arrête : il faut d'abord connaître " + ", ".join(m.name for m in missing) + " (ses points sont gardés).", to=tribe.id)
            continue
        tribe.progress[tid] = tribe.progress.get(tid, 0.0) + learn_rate(state, tribe.id, tid)
        if tribe.progress[tid] >= TECHS[tid].cost:
            grant(tribe, tid)
            if TECHS[tid].turning:
                # Un grand tournant est decouvert : le premier en est le berceau.
                turning.on_adopted(state, tribe, tid)
                continue
            if tribe.is_player:
                tech = TECHS[tid]
                note(state, LogKind.DECOUVERTE, f"Nouveau savoir : {tech.name}. {summary(tech)}", to=tribe.id)


def voie_lines(state, tribe, tech: Tech) -> list[tuple[str, str]]:
    """Ce que la fiche dit de la voie d'un savoir : la voie, et pour son
    grand tournant, le choix (ce qu'il ferme, ce qui va au peuple, qui l'a
    pris dans le monde)."""
    if not tech.voie:
        return []
    v = VOIES[tech.voie]
    out = [(f"{v.name} : {v.about}", "info")]
    if tech.turning and tech.id not in tribe.knowledge and not closed(tribe, tech):
        others = ", ".join(o.name.lower() for o in VOIES.values() if o.id != v.id)
        out.append((f"Un choix pour tout l'âge du bronze : l'adopter vous ferme {others}.", "info"))
        if preferred_voie(state, tribe) == v.id:
            out.append(("Vos anciens penchent pour celle-ci : elle va à votre façon de vivre.", "ok"))
    if tech.turning:
        taken = world_ages(state)[1].get(v.id, 0)
        out.append((f"Dans le monde : {taken} peuple{'s' if taken > 1 else ''} {'ont' if taken > 1 else 'a'} pris cette voie.", "info"))
    return out


def world_ages(state) -> tuple[list[int], dict]:
    """Le MARQUEUR D'AGE du monde : combien de peuples vivants dans chaque
    age (tech.ERAS), et dans chaque voie (tech.VOIES)."""
    ages = [0] * len(ERAS)
    voies = {v: 0 for v in VOIES}
    for tid in sorted(living_tribe_ids(state)):
        tribe = state.tribes.get(tid)
        if tribe is None:
            continue
        ages[age_of(tribe)] += 1
        mine = voie_of(tribe)
        if mine:
            voies[mine] += 1
    return ages, voies


def age_lines(state, tribe_id: int) -> list[tuple[str, str]]:
    """L'infobulle du marqueur d'age (la barre du haut) : l'age du peuple,
    sa voie, puis le monde. (texte, style) : "titre", "texte", "note"."""
    tribe = state.tribes[tribe_id]
    age = age_of(tribe)
    mine = voie_of(tribe)
    out = [(f"Votre peuple : {ERAS[age][0]}" + (f", {VOIES[mine].name.lower()}" if mine else ""), "titre")]
    if age + 1 < len(ERAS):
        out.append((f"L'âge suivant, {ERAS[age + 1][0].lower()}, s'ouvre avec ses premiers savoirs (l'arbre, touche T).", "note"))
    if age == 2 and not mine:
        out.append(("Aucune voie prise : la cité ou la steppe, deux grands tournants exclusifs.", "note"))
    ages, voies = world_ages(state)
    out.append(("Dans le monde :", "texte"))
    for i, (name, _tiers, _b) in enumerate(ERAS):
        if ages[i]:
            out.append((f"  {name} : {ages[i]} peuple{'s' if ages[i] > 1 else ''}", "texte"))
    for vid, n in voies.items():
        if n:
            out.append((f"  dont {VOIES[vid].name.lower()} : {n}", "note"))
    return out


def research_lines(state, tribe_id: int) -> list[tuple[str, str]]:
    """LA BULLE DE LA RECHERCHE (2026-12-08, le testeur : la barre du savoir
    en cours, en haut, ne disait rien au survol) : le savoir en cours (ou
    rien, et quoi faire), ce qu'il en reste, et ce qui fait la vitesse, avec
    les vrais nombres de base_rate. (texte, style) : "titre", "texte",
    "note", "ok"."""
    tribe = state.tribes[tribe_id]
    tid = tribe.learning if tribe.learning in TECHS else None
    rate = learn_rate(state, tribe_id, tid)
    out: list[tuple[str, str]] = []
    if tid:
        t = TECHS[tid]
        done = tribe.progress.get(tid, 0.0)
        out.append((f"En cours : {t.name}", "titre"))
        left = weeks_left(state, tribe_id, tid)
        out.append((f"{int(100 * done / t.cost)} % appris ({int(done)} points sur {t.cost}) : encore environ {francais.nombre(left, 'semaine')}.", "texte"))
    else:
        n = len(available(state, tribe_id))
        out.append(("Aucun savoir en cours", "titre"))
        if n:
            out.append((f"{francais.nombre(n, 'savoir disponible', 'savoirs disponibles')} : choisissez-en un dans l'arbre (touche T), puis Apprendre.", "texte"))
        else:
            out.append(("Aucun savoir disponible : l'arbre (touche T) dit ce qu'il manque à chacun.", "texte"))
    out.append((f"Recherche : {francais.decimal(rate)} points par semaine.", "texte"))
    pop = _learning_pop(state, tribe_id)
    out.append((f"1 point, plus 1 par {LEARN_POP} personnes à l'écoute des anciens (les gens des clans qui vous obéissent) : vous en avez {pop}.", "note"))
    mult = chiefs.learn_mult(state, tribe_id)
    if abs(mult - 1.0) > 1e-9:
        out.append((f"Votre chef : x{francais.decimal(mult, 2)}", "ok" if mult > 1.0 else "note"))
    learn = bonuses(tribe).learn
    if abs(learn - 1.0) > 1e-9:
        out.append((f"Vos savoirs, vos lois et les situations du pays : x{francais.decimal(learn, 2)}", "ok" if learn > 1.0 else "note"))
    if tid:
        bonus = diffusion_bonus(state, tribe_id, tid)
        if bonus > 0:
            out.append((f"Des voisins le connaissent : +{round(100 * bonus)} %.", "ok"))
    return out


def detail_lines(state, tribe_id: int, tech_id: str) -> list[tuple[str, str]]:
    """Fiche d'un savoir pour le panneau : (texte, style) ; style parmi
    "titre", "texte", "effet", "ok", "manque", "note"."""
    tribe = state.tribes[tribe_id]
    tech = TECHS[tech_id]
    st = status(state, tribe_id, tech_id)
    out: list[tuple[str, str]] = [(tech.name, "titre"), (tech.about, "texte")]
    out.append(("Effets :", "note"))
    out.extend((f"  {line}", "effet") for line in lines_for(tribe, tech))
    if tech.turning:
        out.extend(("  " + text, "effet") for text, kind in turning.lines(state, tribe_id, tech_id)[:1])
        out.append((f"  Au premier peuple qui l'adopte, son berceau : {turning.cradle_text(tech_id)}", "effet"))
    else:
        after = pan_of(tech_id)
        if after:
            out.append(("  Mène à : " + ", ".join(t.name for t in after), "effet"))
    out.extend(voie_lines(state, tribe, tech))
    if st == "connu":
        out.append(("Savoir connu.", "ok"))
        return out
    if st == "ferme":
        out.append((f"Fermé : vous avez pris {VOIES[voie_of(tribe)].name.lower()}, pour tout l'âge du bronze.", "manque"))
        return out
    if st == "absent":
        out.append(("Il ne viendra pas :", "note"))
        out.append(("  " + draws.why_absent(state, tribe_id, tech_id), "manque"))
        return out
    if tech.drawn:
        out.append(("Il faut le sort :", "note"))
        out.extend(("  " + text, kind if kind != "note" else "info") for text, kind in draws.lines(state, tribe_id, tech_id))
    if tech.turning:
        out.append(("Il faut qu'il soit arrivé chez vous :", "note"))
        out.extend(("  " + text, kind if kind != "note" else "info") for text, kind in turning.lines(state, tribe_id, tech_id)[1:])
    if tech.prereqs:
        out.append(("Il faut connaître :", "note"))
        for pid in tech.prereqs:
            out.append((f"  {TECHS[pid].name}", "ok" if pid in tribe.knowledge else "manque"))
        kept = int(tribe.progress.get(tech_id, 0.0))
        if kept and st == "verrouille":
            out.append((f"  Déjà {kept} pts sur {tech.cost} : gardés, mais rien n'avance avant ses prérequis", "info"))
    teachers = _neighbors_know(state, tribe_id, tech_id)
    if tech.conds:
        out.append(("Pour qu'il naisse chez vous :" if tech.turning else "Il faut avoir vécu :", "note"))
        for cond in tech.conds:
            have, need, label = cond_progress(state, tribe, cond, bool(teachers))
            shown = "  " + shown_progress(cond, have, need, label)
            out.append((shown, "ok" if have >= need else "manque"))
            if cond.kind == "res" and have < need:
                out.append(("  Où les trouver : la carte des Ressources (touche R)", "info"))
    if teachers:
        names = ", ".join(state.tribes[t].name for t in teachers[:3])
        bonus = round(100 * diffusion_bonus(state, tribe_id, tech_id))
        if settled(state, tribe_id):
            out.append((f"Connu de : {names}  -  apprentissage +{bonus} %, ils vous apprennent ce que votre pays ne montre pas", "ok"))
        else:
            out.append((f"Connu de : {names}  -  apprentissage +{bonus} %, semaines vécues divisées par 2", "ok"))
    if st in ("disponible", "en_cours"):
        done = tribe.progress.get(tech_id, 0.0)
        out.append(
            (
                f"Apprentissage : {int(100 * done / tech.cost)} %  -  encore environ {weeks_left(state, tribe_id, tech_id)} sem.",
                "note",
            )
        )
    return out
