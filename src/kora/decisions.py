"""LES DECISIONS (l'onglet Decisions, a la Crusader Kings 3, Europa
Universalis 5, Victoria 3 ; sa demande du 2026-11-10).

Une decision se prend QUAND le peuple le veut, des que ses conditions sont
remplies (certaines remplacent des evenements qui tombaient au hasard). Elle
a un nom, une famille, un texte, des CONDITIONS lisibles (avec les chiffres
du peuple), un COUT, des EFFETS, un REPOS (on ne la reprend pas avant N
ans), parfois une CIBLE (un village, une route, un peuple). L'IA prend aussi
les siennes (ai_monthly), avec les memes regles ; celles qui coutent des
vivres attendent que le creux avant la recolte le permette (_spare). Sans
village (l'age tribal), la bande du chef chasse, envoie des eclaireurs, paie
la dot (_seat).

  La soudure (les semaines avant la recolte, quand le grenier ne tiendra
  pas) : RATIONNER (chacun mange RATION de sa part : moins de naissances, un
  peu de grogne, mais le grenier dure plus), ACHETER DU GRAIN (grain.py),
  MANGER LES SEMENCES (pas de faim maintenant, moins de champs ensuite), une
  RAZZIA sur un village (une troupe part : s'il peut etre pris, elle
  l'attaque - vaincu, on le pille ou on le soumet ; si ses murs sont trop
  forts, elle ravage ses champs : ravage.py), PILLER LES ROUTES de commerce (une troupe se poste sur une
  route d'autres peuples et prend une part de ce qui passe : seize), une
  GRANDE CHASSE.
  Le peuple et ses chefs : la grande fete (chiefdom.feast), le conseil des
  clans (remplace l'evenement du grand rassemblement), les eclaireurs.
  Le sacre : la fete des morts, les recits des anciens (remplace
  l'evenement du dernier des anciens).
  Les voisins : proposer un mariage.
  Les grands desseins : devenir le chef des chefs.

Ce qu'une decision laisse : Tribe.decided (id -> semaine prise : le repos),
Tribe.decision_effects (effet -> semaine de fin : des effets comme des
savoirs, "dec:...", systems.EFFECT_FIELDS), Tribe.ration_until (le
rationnement), Band.raid_route (une troupe qui pille une route).
Tout passe par commands.py ("decide").
N'importe pas pygame.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from typing import Callable

from src.kora import francais
from src.kora import points
from src.kora import annees, battle, chiefdom, chiefs, diplo, goods, grain, guerre, money, places, population, ravage, sites, systems, tech, troupes, villages
from src.kora.bands import gain_prestige, set_goto, set_march_to_band, stock_max
from src.kora.gamestate import is_human, note
from src.kora.log import LogKind
from src.kora.resources import GAME, PRESENT
from src.kora.vision import vision_of

WEEKS_PER_YEAR = 52
# La soudure : la part de chacun quand on rationne ; les naissances.
RATION = villages.RATION
# La soudure se voit quand il restera moins de tant de semaines de vivres a
# la recolte (villages.food_outlook).
LEAN_MARGIN = grain.PLAN_MARGIN
RATION_GROWTH = 0.5
RATION_STABILITY = -2
# Razzia et routes : jusqu'ou une troupe va (cases du village).
RAID_RANGE = 15
ROUTE_REACH = 12
# Une troupe postee a moins de tant de cases d'une route la pille ; la part
# de chaque mois qu'elle prend.
ROUTE_POST = 2
ROUTE_SEIZE = 0.5
ROUTE_RELATION = -15
ROUTE_CASUS_WEEKS = 104
# La grande chasse : semaines de vivres (par personne), le gibier a portee.
HUNT_RADIUS = 6
HUNT_MIN_MEN = 40
HUNT_WEEKS = (2.0, 5.0)
# Sans village (l'age tribal), la bande du chef chasse : ses hommes (une
# bande de 30 en a 5 a 8) ; l'IA y pense quand ses reserves tombent sous tant
# de semaines.
HUNT_BAND_MEN = 5
HUNT_BAND_HUNGRY = 4.0
# L'envie de l'IA, chaque mois ou elle le peut (dans la soudure).
HUNT_AI = 0.8
ROUTE_AI = 0.25
# Les autres.
COUNCIL_FOOD_WEEKS = 2.0
COUNCIL_LOYALTY = 10.0
SCOUTS_POP = 60
# Sans village : la bande du chef (les jeunes partent d'elle).
SCOUTS_BAND_POP = 30
SCOUTS_FOOD = 80.0
SCOUTS_RADIUS = 22
SCOUTS_CONTACT = 34
DEAD_FEAST_FOOD_WEEKS = 1.0
# L'IA fait la fete des morts quand son village, sans le culte des ancetres
# qu'elle exige, ne serait pas florissant (75 : villages.stability_word) : le
# seuil compte ce que le culte donne deja. Sous 50, ou meme 60, jamais : a
# l'an 48 de sa partie, les 64 villages qui ont le culte sont a 62 ou plus.
DEAD_AI_STABILITY = 75 + tech.TECHS["ancetres"].effects.get("stability", 0)
MARRIAGE_FOOD_WEEKS = 2.0
MARRIAGE_RELATION = 20.0
# L'IA y pense un mois sur MARRIAGE_EVERY (decale d'un peuple a l'autre :
# chercher un peuple ami coute), avec cette envie.
MARRIAGE_EVERY = 6
MARRIAGE_AI = 0.9
FRIEND = 20.0
HIGH_CHIEF_VASSALS = 3
HIGH_CHIEF_PRESTIGE = 80
HIGH_CHIEF_COST = 20
TALES_WINTERS = 10
FOREVER = 10 ** 9

FAMILIES = ("Les vivres", "Le peuple et ses chefs", "Le sacré", "Les voisins", "Les grands desseins")

# Les effets "comme des savoirs" que laissent les decisions (EFFECT_SPECS).
EFFECTS = {
    "ration": ("Rationnement jusqu'à la récolte", {"stability": RATION_STABILITY, "births": RATION_GROWTH}),
    "fete_morts": ("La fête des morts", {"stability": 4}),
    "recits": ("Les récits des anciens", {"learn": 1.1}),
    "chef_des_chefs": ("Chef des chefs", {"vassal_cap": 1, "loyalty": 5}),
}


# Une ligne d'effet qui est un risque, pas un gain : l'ecran la marque d'une
# pointe rouge (2026-12-03, le testeur : "Ils peuvent sortir la combattre"
# portait la fleche verte d'un gain).
RISK = "Risque : "


@dataclass(frozen=True)
class Decision:
    id: str
    family: str
    icon: str
    name: str
    text: str
    # (state, tid, cible) -> [(condition, remplie)]
    needs: Callable
    # (state, tid, cible) -> texte
    cost: Callable
    # (state, tid, cible) -> [lignes]
    effects: Callable
    # (state, tid, cible) -> message (la decision est prise)
    take: Callable
    repose_years: int = 0
    # (state, tid) -> [cibles] ; None : sans cible.
    targets: Callable | None = None
    # (state, tid, cible) -> son nom
    target_name: Callable | None = None
    # (state, tid) -> envie de l'IA (0 : jamais) ; la meme cible que le joueur.
    ai: Callable | None = None
    # L'evenement qu'elle remplace (il ne tombe plus au hasard).
    replaces: str = ""
    extra: dict = field(default_factory=dict)


# --- les briques ------------------------------------------------------------------
# Les recherches lourdes (le village, les cibles) se gardent le temps d'une
# semaine : l'IA et l'ecran les demandent plusieurs fois. Une decision prise
# ou un ordre du joueur les oublie (forget).
_MEMO: dict = {}


def forget() -> None:
    _MEMO.clear()


def swap_memo(memo: dict) -> dict:
    """Pose cette memoire des recherches, rend celle d'avant : sim.TickRunner
    donne a l'ecran la sienne entre deux morceaux d'une semaine (une
    recherche faite a l'ecran a mi-semaine ne doit pas servir au reste de la
    semaine)."""
    global _MEMO
    old, _MEMO = _MEMO, memo
    return old


_TOKENS = itertools.count(1)


def _memo(state, key, fn):
    # Un jeton propre a chaque partie (jamais son adresse en memoire : une
    # autre partie peut la reprendre et lire une memoire qui n'est pas la
    # sienne - le multijoueur, les essais).
    token = state.__dict__.get("_dec_token")
    if token is None:
        token = state.__dict__["_dec_token"] = next(_TOKENS)
    stamp = (token, state.tick_count)
    if _MEMO.get("stamp") != stamp:
        _MEMO.clear()
        _MEMO["stamp"] = stamp
    if key not in _MEMO:
        _MEMO[key] = fn()
    return _MEMO[key]


def _village(state, tid: int):
    """(lieu, bande) du village du peuple, ou (None, None)."""
    return _memo(state, ("village", tid), lambda: _find_village(state, tid))


def _find_village(state, tid: int):
    for site in sites.of_tribe(state, tid, "village"):
        band = places.band_of(state, site)
        if band is not None and band.population > 0:
            return site, band
    return None, None


def _seat(state, tid: int):
    """(lieu, bande) d'ou part une decision : le village du peuple ; sans
    village (l'age tribal), (None, la bande du chef) : la grande chasse, les
    eclaireurs, la dot d'un mariage se font aussi entre nomades (avant, les
    13 decisions etaient fermees a l'age tribal : revue du 2026-11-27)."""
    site, band = _village(state, tid)
    if band is not None:
        return site, band
    chief = chiefs.chief_band(state, tid)
    if chief is not None and chief.population > 0 and chief.kind != "armee" and not chief.village:
        return None, chief
    return None, None


def _spare(state, site, band, weeks: float) -> bool:
    """L'IA peut-elle payer `weeks` semaines de vivres sans tomber dans la
    soudure ? (regle 4.5 : une decision IA qui coute des vivres regarde
    d'abord la prevision.) Un village : son CREUX avant la recolte
    (villages.food_low), moins ce qu'elle coute, garde LEAN_MARGIN ; une bande
    nomade : ses reserves."""
    if band is None:
        return False
    if site is not None:
        return _low(state, site, band) - weeks >= LEAN_MARGIN
    return _weeks(band) - weeks >= LEAN_MARGIN


def _weeks(band) -> float:
    return band.stock / max(1, band.population)


def _to_harvest(state, site, band) -> int:
    return villages.food_outlook(state, site, band)[0]


def _lean(state, site, band) -> bool:
    """La soudure : le grenier ne tiendra pas (ou tout juste) jusqu'a la
    recolte. Au CREUX (villages.food_low, 2026-11-27) : un hiver vide que
    l'ete rattrape est une soudure ; il ouvre le grain, les semences, la chasse."""
    return _low(state, site, band) < LEAN_MARGIN


def _margin_text(state, site, band) -> str:
    # Ce que dit la soudure : le creux (_low_text), pas le jour de la recolte.
    return _low_text(state, site, band)


def _now(state) -> int:
    return state.tick_count


def resting(state, tid: int, did: str) -> int:
    """Les semaines de repos qui restent (0 : on peut la reprendre)."""
    d = DECISIONS[did]
    if not d.repose_years:
        return 0
    taken = state.tribes[tid].decided.get(did)
    if taken is None:
        return 0
    return max(0, taken + d.repose_years * WEEKS_PER_YEAR - _now(state))


def rationing(state, tid: int) -> bool:
    tribe = state.tribes.get(tid)
    return tribe is not None and _now(state) < tribe.ration_until


def _set_effect(state, tid: int, key: str, weeks: int) -> None:
    tribe = state.tribes[tid]
    tribe.decision_effects[key] = FOREVER if weeks >= FOREVER else _now(state) + weeks
    tech.invalidate()


def _men(band) -> int:
    return int(population.men_force(band))


def _feed(band, weeks: float) -> None:
    band.stock = max(0.0, band.stock - weeks * band.population)


def _tech_need(state, tribe_id: int, tid: str) -> str:
    """Une condition qui est un savoir le dit (2026-12-03 : "Mariages entre
    clans", seul et barre de rouge, ne disait pas que c'est un savoir a
    apprendre)."""
    if systems.fn("arbre.allume")(state):
        # Personne ne l'apprend : les gestes qui le donnent (learning.nom_exige).
        if tid in state.tribes[tribe_id].knowledge:
            return f"Savoir faire : {systems.fn('arbre_lu.vient_de')(tid, 1)}"
        dit = systems.fn("learning.il_faut")(state, tid, tribe_id).removeprefix("Il faut ")
        return dit[:1].upper() + dit[1:]
    return f"{tech.TECHS[tid].name} (savoir)"


def _food_need(bands, weeks: float) -> tuple[str, bool]:
    """LA CONDITION D'UN COUT EN VIVRES (2026-12-03, le testeur : "Reunir le
    conseil des clans" marque Possible avec 0 vivre, alors qu'il coute 2
    semaines de vivres a chaque clan ; _feed s'arretait a 0 et le conseil
    etait gratuit). Chaque bande qui paie doit avoir `weeks` semaines de
    vivres ; la condition dit ce qu'a la plus juste. L'IA ne s'en apercoit
    pas : elle garde deja LEAN_MARGIN de plus (_spare)."""
    bands = [b for b in bands if b is not None]
    need = f"{francais.nombre(weeks, 'semaine')} de vivres"
    if not bands:
        return need, False
    if len(bands) == 1:
        have = _weeks(bands[0])
        return f"{need} ({_weeks_text(have)})", have >= weeks
    poor = min(bands, key=lambda b: (_weeks(b), b.id))
    have = _weeks(poor)
    who = "le plus juste" if have >= weeks else "le plus pauvre"
    return f"{need} dans chaque clan ({who} : {_weeks_text(have)})", have >= weeks


def _weeks_text(weeks: float) -> str:
    """Des semaines de vivres qu'on a : "aucun vivre", "2,5 semaines"."""
    if weeks < 0.05:
        return "aucun vivre"
    return francais.nombre(round(weeks, 1), "semaine")


def _log(state, tid: int, text: str, where=None, kind=LogKind.POLITIQUE) -> None:
    if is_human(state, tid):
        note(state, kind, text, where=where, to=tid)


# --- la soudure -------------------------------------------------------------------


def _ration_needs(state, tid, _t):
    site, band = _village(state, tid)
    if band is None:
        return [("Un village", False)]
    left = _to_harvest(state, site, band)
    # Le creux (food_low) dit seul quand rationner : des la recolte, si elle
    # ne suffira pas (on attendait 40 semaines avant la recolte : un village
    # qui savait manquer de 22 semaines a l'automne attendait l'hiver).
    # Une mauvaise annee (annees), on s'y prend d'avance : le grenier d'avant
    # la moisson nourrira apres elle.
    lean = _low(state, site, band) < LEAN_MARGIN
    if lean or not annees.bad(state, site.hex):
        why = f"Un grenier trop juste avant la récolte, moins de {LEAN_MARGIN:.0f} sem. de vivres au plus bas ({_low_text(state, site, band).removeprefix('au plus bas, ')})"
    else:
        why = f"{francais.maj(annees.word(state, site.hex))} : garder des vivres, la récolte sera petite"
    return [
        (f"Avant la récolte (dans {left} sem.)", 0 < left),
        (why, lean or annees.bad(state, site.hex)),
        ("Pas déjà en rationnement", not rationing(state, tid)),
    ]


def _low(state, site, band) -> float:
    """Le CREUX avant la recolte (villages.food_low) : les semaines de vivres
    au point le plus bas du grenier (negatif : la faim). Le rationnement le
    lit, pas la marge du jour de la recolte (un hiver vide que l'ete
    rattrape n'y passe plus pour sur)."""
    return villages.food_low(state, site, band)[1]


def _low_text(state, site, band) -> str:
    at, m = villages.food_low(state, site, band)
    when = "dès maintenant" if at <= 0 else f"dans {at} sem."
    if m <= -0.5:
        return f"au plus bas, {when}, il manquera {-m:.0f} sem. de vivres"
    if m < 0:
        return f"au plus bas, {when}, il manquera quelques jours de vivres"
    return f"au plus bas, {when}, il restera {francais.decimal(m)} sem. de vivres"


def _ration_take(state, tid, _t):
    site, band = _village(state, tid)
    weeks = max(1, _to_harvest(state, site, band))
    tribe = state.tribes[tid]
    tribe.ration_until = _now(state) + weeks
    tribe.decision_effects["ration"] = tribe.ration_until
    tech.invalidate()
    _log(state, tid, f"Rationnement : chacun mange les trois quarts de sa part jusqu'à la récolte ({francais.nombre(weeks, 'semaine')}).", site.hex, LogKind.SURVIE)
    return "Le rationnement commence."


def _ration_effects(state, tid, _t) -> list:
    """CE QUE CA FAIT, EN GENS (2026-12-22, joue : l'alerte disait « environ
    46 perdus », et la decision seulement « Moins de morts de faim ») : ce que
    la faim prendra d'ici la recolte sans et avec (villages.hunger_toll, le
    compte de l'alerte)."""
    out = ["Chacun mange les trois quarts de sa part : le grenier dure un tiers de plus"]
    site, band = _village(state, tid)
    if band is None or rationing(state, tid):
        return out + ["Moins de morts de faim avant la récolte"]
    lost = villages.hunger_toll(state, site, band)[1]
    kept = villages.hunger_toll(state, site, band, villages.ration_weeks(state, site, band))[1]
    if not lost:
        return out + ["Plus de vivres au grenier à la récolte"]
    after = f"environ {kept}" if kept else "personne"
    return out + [f"Moins de morts de faim : environ {francais.nombre(lost, 'perdu')} avant la récolte sans rationner, {after} en rationnant"]


def _ration_ai(state, tid):
    site, band = _village(state, tid)
    return 1.0 if band is not None and _low(state, site, band) < 0 else 0.0


def _grain_seller(state, tid, site) -> str:
    """Pourquoi aucun peuple ne vend ("" : un vendeur a portee a du grain de
    trop). La condition du vendeur se juge SEULE (2026-12-21, le troisieme
    testeur : sa ligne disait « Pas de disette… », la raison de la premiere)."""
    if not money.has_money(state, tid):
        return "il faut un trésor (Valeurs d'échange)"
    sellers = grain.sellers(state, tid)
    if not sellers:
        return "aucun partenaire, allié ni peuple de votre pays n'a de trésor"
    if not any(grain._near(state, site, s) and grain.spare(state, s) >= grain.MIN_BUY for s in sellers):
        return "personne à portée n'a de grain de trop"
    return ""


def _grain_needs(state, tid, _t):
    site, band = _village(state, tid)
    if band is None:
        return [("Un village", False)]
    need = grain.in_dearth(state, band) or _lean(state, site, band)
    out = [(f"La disette, ou la soudure en vue ({_margin_text(state, site, band)})", need)]
    why = _grain_seller(state, tid, site)
    sell = "Un peuple qui vend (accord de commerce, allié, votre pays), à portée"
    out.append((sell + (f" : {why}" if why else ""), not why))
    if need and not why:
        # Le reste (le grenier plein, le tresor vide) : ce que l'achat dit.
        rest = grain.quote(state, tid, site.id)["why"]
        if rest:
            out.append((rest, False))
    return out


def _grain_cost(state, tid, _t):
    """CE QUE CA COUTE, jamais pourquoi c'est ferme (2026-12-21, le troisieme
    testeur : « Ce que ça coûte : Personne à portée n'a de grain de trop ») :
    le prix du jour, sinon comment il se fait ; la raison est dans « Ce qu'il
    faut »."""
    site, _band = _village(state, tid)
    q = grain.quote(state, tid, site.id) if site is not None else {"why": "pas de village"}
    if q["why"]:
        # Pas "—" (gratuit ?) : ce qu'il coutera (le testeur).
        return f"Des sicles d'argent : plus cher que le marché ({money.VPS:.0f} vivres le sicle), et plus encore en pleine disette"
    seller = state.tribes.get(q["seller"])
    return f"{q['sicles']:.0f} sicles aux {seller.name if seller else '?'}, pour {q['vivres']:.0f} vivres"


def grain_possible(state, tid: int) -> bool:
    """ACHETER DU GRAIN SE PEUT-IL, MAINTENANT ? La decision meme (status), une
    fois par semaine (3 ms sur une vieille partie : jamais a chaque image).
    LES CONSEILS LA LISENT (objectifs.village_tips, sim.hunger_line, la tuile du
    grenier) : un vendeur ne suffit pas, il lui faut du grain de trop et a
    portee (2026-12-21, le troisieme testeur : « achetez du grain », puis
    « Personne à portée n'a de grain de trop »)."""
    return _memo(state, ("grain_possible", tid), lambda: status(state, tid, "acheter_grain")[0] == "possible")


def _grain_take(state, tid, _t):
    site, _band = _village(state, tid)
    why = grain.buy(state, tid, site.id)
    return why or "Le grain est acheté."


def _seed_needs(state, tid, _t):
    site, band = _village(state, tid)
    if band is None:
        return [("Un village", False)]
    return [
        (f"Des semences au grenier ({site.data.seed:.0f})", site.data.seed > 0),
        (f"La faim, ou la soudure en vue ({_margin_text(state, site, band)})", grain.in_dearth(state, band) or _lean(state, site, band)),
    ]


def _seed_take(state, tid, _t):
    _site, band = _village(state, tid)
    got = villages.eat_seed(state, band)
    _log(state, tid, f"On mange les semences ({got:.0f} vivres) : il faudra en trouver d'autres pour semer.", band.position, LogKind.SURVIE)
    return "Les semences sont mangées."


def _raid_targets(state, tid):
    """Les villages d'autres peuples a portee, qu'on peut attaquer."""
    return _memo(state, ("razzia", tid), lambda: _find_raid_targets(state, tid))


def _find_raid_targets(state, tid):
    site, band = _village(state, tid)
    if band is None:
        return []
    out = []
    for other in sorted(state.sites.values(), key=lambda s: s.id):
        if other.kind != "village" or other.tribe_id == tid or other.tribe_id not in state.tribes:
            continue
        if points.lieux(state.world, site, other) > RAID_RANGE:
            continue
        if places.band_of(state, other) is None:
            continue
        if guerre.may_start(state, tid, other.tribe_id) and not guerre.at_war(state, tid, other.tribe_id):
            continue
        out.append(other.id)
    out.sort(key=lambda sid: (points.lieux(state.world, site, state.sites[sid]), sid))
    return out


def _raid_name(state, tid, sid):
    other = state.sites.get(sid)
    if other is None:
        return "?"
    people = state.tribes[other.tribe_id].name
    site, _b = _village(state, tid)
    d = points.lieux(state.world, site, other) if site is not None else 0
    return f"{other.name or 'un village'} (les {people}, {francais.a_lieues(d)})"


def _raid_needs(state, tid, sid):
    site, band = _village(state, tid)
    target = (f"Un village à prendre à moins de {RAID_RANGE} lieues", sid is not None and sid in _raid_targets(state, tid))
    if band is None:
        # Toutes les conditions, meme sans village : "Il manque 1" quand la
        # cible manquait aussi (2026-12-03, le testeur).
        return [("Un village (la troupe s'y lève)", False), target]
    why = troupes.army_block(state, band.id)
    return [
        ("Une troupe à lever au village" + (f" ({why})" if why else ""), not why),
        target,
    ]


def _raid_cost(state, tid, sid):
    other = state.sites.get(sid) if sid is not None else None
    # Ses vivres : le grenier du chef, puis le village (troupes.raise_army).
    # Rien dans l'un ni l'autre : elle part sans, et le texte le dit
    # (2026-12-03 : "avec des vivres" se lisait aussi au grenier vide).
    # Sans village, rien a dire des vivres (le grenier "vide" n'existait pas).
    _site, band = _village(state, tid)
    tribe = state.tribes.get(tid)
    fed = (band is not None and band.stock >= 1.0) or (tribe is not None and tribe.granary >= 1.0)
    if band is None:
        text = "Une troupe part du village (le quart de ses hommes)"
    else:
        text = "Une troupe part (le quart des hommes du village), " + ("avec des vivres" if fed else "sans vivres : le grenier est vide")
    if other is not None and guerre.needs_declaration(state, tid, other.tribe_id) and not guerre.at_war(state, tid, other.tribe_id):
        text += f" ; la guerre est déclarée aux {state.tribes[other.tribe_id].name} et à leur pays"
    return text


def _raid_take(state, tid, sid):
    site, band = _village(state, tid)
    other = state.sites[sid]
    them = other.tribe_id
    if guerre.needs_declaration(state, tid, them) and not guerre.at_war(state, tid, them):
        why = guerre.declare_war(state, tid, them)
        if why and not guerre.at_war(state, tid, them):
            return why
    army = troupes.raise_army(state, band.id)
    if army is None:
        return "Personne ne part"
    target = places.band_of(state, other)
    if battle.band_force(state, army) > battle.defense_force(state, target, tid):
        set_march_to_band(state, army.id, target.id)
        _log(state, tid, f"Une razzia part sur {other.name or 'leur village'} : vaincu, le village sera pillé ou soumis.", other.hex, LogKind.COMBAT)
        return "La troupe part."
    # Ses murs sont trop forts pour cette troupe : elle ravage ses champs
    # et emmene ce qu'elle peut (ravage.py).
    if not ravage.send(state, army, other):
        set_march_to_band(state, army.id, target.id)
    _log(state, tid, f"Une razzia part sur {other.name or 'leur village'} : ses murs sont trop forts, la troupe ravagera ses champs et emmènera son troupeau.", other.hex, LogKind.COMBAT)
    return "La troupe part ravager leurs champs."


def _route_key(route) -> str:
    return f"{route.exporter}:{route.importer}:{route.good}"


def _route_line(state, route) -> list:
    """Les cases d'une route (la ligne entre ses deux villages) : goods.route_line,
    la meme que celle du peage (money.toll_owner)."""
    return goods.route_line(state, route)


def _route_post(state, tid, route):
    """La case de la route la plus proche du village (ou None si trop loin)."""
    site, _band = _village(state, tid)
    if site is None:
        return None
    line = _route_line(state, route)
    if not line:
        return None
    best = min(line, key=lambda h: (points.lieux(state.world, site, h), h.q, h.r))
    return best if points.lieux(state.world, site, best) <= ROUTE_REACH else None


def _route_targets(state, tid):
    return _memo(state, ("routes", tid), lambda: _find_route_targets(state, tid))


def _find_route_targets(state, tid):
    site, _band = _village(state, tid)
    if site is None:
        return []
    world = state.world
    out = []
    for r in sorted(goods.all_routes(state), key=lambda r: (r.exporter, r.importer, r.good)):
        if tid in (r.exporter, r.importer):
            continue
        ends = _memo(state, ("bouts", r.exporter, r.importer), lambda r=r: goods.trade_ends(state, r.exporter, r.importer))
        if ends is None:
            continue
        # Trop loin de toute la route (le point le plus proche est a moins
        # d'une demi-route d'un des bouts) : pas besoin de la tracer.
        near = min(points.lieux(world, site, ends[0]), points.lieux(world, site, ends[1]))
        if near - world.distance(ends[0], ends[1]) / 2 > ROUTE_REACH:
            continue
        if any(diplo.allied(state, tid, x) or diplo.has_pact(state, tid, x, "vassal") for x in (r.exporter, r.importer)):
            continue
        if _route_post(state, tid, r) is not None:
            out.append(_route_key(r))
    return out


def _route_of(state, key):
    for r in goods.all_routes(state):
        if _route_key(r) == key:
            return r
    return None


def _route_name(state, tid, key):
    r = _route_of(state, key)
    if r is None:
        return "?"
    a, b = state.tribes.get(r.exporter), state.tribes.get(r.importer)
    good = goods.GOOD_NAMES.get(r.good, r.good).lower()
    post = _route_post(state, tid, r)
    site, _b = _village(state, tid)
    d = points.lieux(state.world, site, post) if post is not None and site is not None else 0
    return f"{good}, des {a.name if a else '?'} aux {b.name if b else '?'} ({francais.a_lieues(d)})"


def _route_needs(state, tid, key):
    _site, band = _village(state, tid)
    target = (f"Une route d'autres peuples à moins de {ROUTE_REACH} lieues (ni alliés ni tributaires)", key is not None and key in _route_targets(state, tid))
    if band is None:
        return [("Un village (la troupe s'y lève)", False), target]
    why = troupes.army_block(state, band.id)
    return [
        ("Une troupe à lever au village" + (f" ({why})" if why else ""), not why),
        target,
    ]


def _route_take(state, tid, key):
    _site, band = _village(state, tid)
    r = _route_of(state, key)
    post = _route_post(state, tid, r)
    army = troupes.raise_army(state, band.id)
    if army is None:
        return "Personne ne part"
    army.raid_route = key
    set_goto(state, army.id, post, max_nodes=6000)
    _log(state, tid, f"Une troupe part se poster sur la route ({_route_name(state, tid, key)}) : elle prendra une part de ce qui passe.", post, LogKind.COMBAT)
    return "La troupe part."


def seize(state, route) -> float:
    """Le pillage d'une route (goods.monthly, apres le passage des convois) :
    une troupe postee pres de la route prend ROUTE_SEIZE de ce qui est passe
    ce mois ; les deux peuples s'en souviennent (et ont un motif de guerre)."""
    if route.units <= 0:
        return 0.0
    key = _route_key(route)
    raiders = [
        b for b in sorted(state.bands.values(), key=lambda b: b.id)
        if b.raid_route == key and b.population > 0 and not b.path
    ]
    if not raiders:
        return 0.0
    line = _route_line(state, route)
    raiders = [b for b in raiders if any(points.lieux(state.world, b, h) <= ROUTE_POST for h in line)]
    if not raiders:
        return 0.0
    thief = raiders[0].tribe_id
    importer = state.tribes.get(route.importer)
    taken = route.units * ROUTE_SEIZE
    if importer is not None:
        have = importer.goods.get(route.good, 0.0)
        taken = min(taken, have)
        importer.goods[route.good] = have - taken
    if taken <= 0:
        return 0.0
    tribe = state.tribes[thief]
    tribe.goods[route.good] = min(goods.CAP, tribe.goods.get(route.good, 0.0) + taken)
    route.status = "pillée"
    for victim in (route.exporter, route.importer):
        diplo.add_mod(state, victim, thief, "routes_pillees", ROUTE_RELATION, actor=thief)
        guerre.set_casus(state, victim, thief, ROUTE_CASUS_WEEKS, "pillage")
        if is_human(state, victim):
            note(state, LogKind.COMBAT, f"Les {tribe.name} pillent la route : {francais.nombre(round(taken), 'charge')} de {goods.GOOD_NAMES.get(route.good, route.good).lower()} perdues.", where=raiders[0].position, to=victim)
    _log(state, thief, f"La troupe a pillé la route : {francais.nombre(round(taken), 'charge')} de {goods.GOOD_NAMES.get(route.good, route.good).lower()}.", raiders[0].position, LogKind.COMBAT)
    return taken


def _lean_ai(state, tid) -> bool:
    site, band = _village(state, tid)
    return band is not None and _lean(state, site, band)


def _hunt_ai(state, tid):
    site, band = _seat(state, tid)
    if band is not None and site is None:
        # Une bande nomade chasse quand ses reserves baissent.
        return HUNT_AI if _weeks(band) < HUNT_BAND_HUNGRY else 0.0
    return HUNT_AI if _lean_ai(state, tid) else 0.0


def _route_ai(state, tid):
    """Piller une route : seulement affame, et sans grain a acheter."""
    site, band = _village(state, tid)
    if band is None or _low(state, site, band) >= 0:
        return 0.0
    return ROUTE_AI if grain.quote(state, tid, site.id)["why"] else 0.0


def _hunt_game(state, where) -> int:
    """Les lieux a gibier autour du village, ou de la bande du chef (de son
    point : points.around)."""
    world = state.world
    return sum(1 for h in points.around(world, where, HUNT_RADIUS) if any(world.resource(h, g) >= PRESENT for g in GAME))


# La grande chasse : il faut du gibier dans tant de lieux a portee ; quand il
# en manque, la condition dit ou est le gibier le plus proche, jusqu'a
# HUNT_LOOK lieues.
HUNT_MIN_GAME = 3
HUNT_LOOK = 24


def _game_text(n: int) -> str:
    """ "aucun", "1 seul", "2" : les lieux a gibier trouves (jamais "0 lieu"
    a cote de "6 lieues" : on lisait "le gibier est a 0 lieue")."""
    return "aucun" if n == 0 else ("1 seul" if n == 1 else str(n))


def game_map(world) -> bytes:
    """LA CARTE DU GIBIER : un octet par lieu (1 : un gibier y est, PRESENT
    au moins), faite une fois par monde (ses ressources ne changent jamais :
    World.resources, des octets). Le meme test que world.resource(h, g) >=
    PRESENT, lu d'un coup (2026-12-08, cinquieme tour : chercher le gibier le
    plus proche lisait 300 000 ressources, 30 ms, chaque semaine : une
    saccade du temps qui tourne)."""
    hit = world.__dict__.get("_game_map")
    if hit is not None:
        return hit
    n = world.width * world.height
    # La plus petite valeur d'octet v telle que v / 255.0 >= PRESENT.
    cut = next((v for v in range(256) if v / 255.0 >= PRESENT), 256)
    table = bytes(1 if v >= cut else 0 for v in range(256))
    found = 0
    for g in GAME:
        layer = world.resources.get(g)
        if layer is not None and len(layer) == n:
            found |= int.from_bytes(bytes(layer).translate(table), "big")
    mask = found.to_bytes(n, "big")
    world.__dict__["_game_map"] = mask
    return mask


# EN MORCEAUX (2026-12-10 : 25 a 30 ms d'un bloc dans le plan d'hiver, qui
# lit les conseils de la faim, donc la grande chasse) : un `yield` apres la
# carte du gibier, apres la liste des lieux, puis tous les NEAR_SLICE lieux.
NEAR_SLICE = 500


def _nearest_game_steps(state, where):
    """_nearest_game en morceaux ; le meme calcul, dans le meme ordre."""
    world = state.world
    best = None
    mask = game_map(world)
    width = world.width
    yield
    cells = points.around(world, where, HUNT_LOOK)
    yield
    for k, h in enumerate(cells):
        if k % NEAR_SLICE == NEAR_SLICE - 1:
            yield
        idx = world._index(h)
        if idx is None or not mask[idx[1] * width + idx[0]]:
            continue
        d = points.lieux(world, where, h)
        if best is None or (d, h.q, h.r) < best[:3]:
            best = (d, h.q, h.r, h)
    if best is None:
        return None
    return best[0], francais.au_cap(points.heading8(world, where, best[3]))


def _nearest_game(state, where):
    """(distance en lieues, cap en mots) du lieu a gibier le plus proche,
    jusqu'a HUNT_LOOK lieues, ou None."""
    return systems.drive(_nearest_game_steps(state, where))


# Le gibier le plus proche (une recherche sur HUNT_LOOK lieues : 30 ms) ne
# depend que du monde et du lieu (la carte du gibier ne change jamais :
# game_map), jamais d'un ordre : il est garde a part de _MEMO, que tout ordre
# du joueur oublie (2026-12-08, troisieme tour : apres Apprendre, la premiere
# image prenait 70 ms, dont 30 pour lui ; l'ecran le redemandait a chaque
# ordre). Plus la semaine dans sa cle (2026-12-10) : il se refait quand le
# lieu change, pas chaque semaine. Un texte pour le joueur : rien ne change
# au jeu.
_NEAR: dict = {}


def _near_key(state, where) -> tuple:
    token = state.__dict__.get("_dec_token")
    if token is None:
        token = state.__dict__["_dec_token"] = next(_TOKENS)
    # Son point (points.where : une bande, son point fin dans le lieu).
    spot = (
        getattr(where, "position", None) or getattr(where, "hex", None), getattr(where, "u", None), getattr(where, "v", None),
        getattr(where, "fu", None), getattr(where, "fv", None),
    )
    return (token, type(where).__name__, where.id, spot)


def _nearest_game_kept(state, where):
    key = _near_key(state, where)
    if key not in _NEAR:
        if len(_NEAR) >= 64:
            _NEAR.clear()
        _NEAR[key] = _nearest_game(state, where)
    return _NEAR[key]


def nearest_game_steps(state, tid: int):
    """Le gibier le plus proche du siege du peuple, celui que la grande
    chasse dira (_hunt_needs : quand il en manque autour), garde, EN
    MORCEAUX : le plan d'hiver le fait avant les conseils de la faim, qui le
    lisent (situations._band_plan_steps)."""
    if not is_human(state, tid):
        return
    site, band = _seat(state, tid)
    if band is None:
        return
    where = site or band
    key = _near_key(state, where)
    if key in _NEAR or _hunt_game(state, where) >= HUNT_MIN_GAME:
        return
    value = yield from _nearest_game_steps(state, where)
    if len(_NEAR) >= 64:
        _NEAR.clear()
    _NEAR[key] = value


def _hunt_needs(state, tid, _t):
    site, band = _seat(state, tid)
    if band is None:
        return [("Un village, ou la bande du chef", False)]
    where = site or band
    game = _hunt_game(state, where)
    men = HUNT_MIN_MEN if site is not None else HUNT_BAND_MEN
    # LE GIBIER (2026-12-03, le testeur : "Du gibier a moins de 6 lieues (0
    # lieu)" se lisait "le gibier est a 0 lieue, donc c'est bon") : le seuil
    # (3 lieux), ce qu'on a, et, pour le joueur, ou est le gibier quand il
    # en manque (l'IA n'a pas besoin de le lire : rien a chercher pour elle).
    text = f"Du gibier dans {HUNT_MIN_GAME} lieux au moins, à moins de {HUNT_RADIUS} lieues ({_seat_words(site, band)} : {_game_text(game)})"
    if game < HUNT_MIN_GAME and is_human(state, tid):
        near = _nearest_game_kept(state, where)
        if near is None:
            text += f" ; aucun à {HUNT_LOOK} lieues"
        elif near[0] > HUNT_RADIUS:
            text += f" ; le plus proche : {francais.a_lieues(near[0])}" + (f" {near[1]}" if near[1] else "")
    return [
        (text, game >= HUNT_MIN_GAME),
        (f"{francais.nombre(men, 'chasseur')} au moins ({francais.nombre(_men(band), 'homme')} valides)", _men(band) >= men),
    ]


def _seat_words(site, band) -> str:
    """Ou part la decision, en mots (2026-12-08, troisieme tour : « ici »
    ne disait pas ou) : "autour du village de Kora", "autour de la bande
    d'Ilta"."""
    if site is not None:
        return f"autour du village {francais.de(site.name)}" if site.name else "autour du village"
    if band is not None and band.leader is not None:
        return f"autour de la bande {francais.de(band.leader.name)}"
    return "autour de votre bande"


def _hunt_gain(state, tid, _t):
    """Ce que rapporte la grande chasse, et ce que la reserve de la bande en
    gardera (2026-12-08 : une reserve presque pleine ne prend pas tout ; la
    carte le dit, comme events.SHORT)."""
    lo, hi = HUNT_WEEKS
    line = f"Vivres : {lo:.0f} à {hi:.0f} semaines (plus il y a de gibier, plus on en rapporte)"
    site, band = _seat(state, tid)
    if band is None:
        return [line]
    # En vivres, comme la fiche et la jauge (2026-12-10, tour 7, le testeur :
    # "+6 sem. de vivres" sur une carte, 199 vivres sur la fiche).
    line = f"Vivres : {lo * band.population:.0f} à {hi * band.population:.0f} (plus il y a de gibier, plus on en rapporte)"
    room = max(0.0, stock_max(band, state) - band.stock)
    if room >= min(hi * band.population - 0.5, 0.9 * hi * band.population):
        return [line]
    if site is not None:
        whose = f"La réserve du village {francais.de(site.name)}" if site.name else "La réserve du village"
    elif band.leader is not None:
        whose = f"La réserve de la bande {francais.de(band.leader.name)}"
    else:
        whose = "La réserve de votre bande"
    if room < 0.5:
        return [line, f"{whose} est pleine : rien n'y entrera"]
    return [line, f"{whose} est presque pleine : {room:.0f} vivres au plus y entreront"]


def _hunt_take(state, tid, _t):
    site, band = _seat(state, tid)
    lo, hi = HUNT_WEEKS
    rich = min(1.0, _hunt_game(state, site or band) / 20.0)
    weeks = lo + (hi - lo) * (0.5 * rich + 0.5 * state.rng.random())
    got = min(weeks * band.population, max(0.0, stock_max(band, state) - band.stock))
    band.stock = min(stock_max(band, state), band.stock + got)
    hurt = population.kill_fighters(band, max(0, int(state.rng.random() * 3)), population.MISHAP)
    where = site.hex if site is not None else band.position
    _log(state, tid, f"La grande chasse rapporte {got:.0f} vivres" + ((" ; un chasseur ne revient pas." if hurt == 1 else f" ; {hurt} chasseurs ne reviennent pas.") if hurt else "."), where, LogKind.SURVIE)
    return "Les chasseurs reviennent."


# --- le peuple et ses chefs ---------------------------------------------------------


def _feast_needs(state, tid, _t):
    why = chiefdom.feast_block(state, tid)
    return [(why or "Le grenier du chef peut la payer", not why)]


def _feast_cost(state, tid, _t):
    cost = chiefdom.feast_cost(state, tid)
    if cost < 1:
        # Sans village, personne a nourrir : pas "0 vivres" (le testeur,
        # 2026-12-03), ce qu'elle coutera.
        return f"{francais.nombre(chiefdom.FEAST_WEEKS, 'semaine')} de vivres pour chaque villageois, du grenier du chef"
    return f"{cost:.0f} vivres du grenier du chef"


def _feast_ai(state, tid):
    return 0.0  # l'IA donne ses fetes elle-meme (chiefdom)


def _clans(state, tid) -> list:
    return [b for b in state.bands.values() if b.tribe_id == tid and b.population > 0 and b.kind != "armee"]


def _council_needs(state, tid, _t):
    clans = _clans(state, tid)
    n = len(clans)
    # Le cout (COUNCIL_FOOD_WEEKS de vivres a chaque clan) est une condition :
    # sans vivres, pas de conseil (2026-12-03 : "Possible" avec 0 vivre).
    return [(f"Au moins 2 clans ({n})", n >= 2), _food_need(clans, COUNCIL_FOOD_WEEKS)]


def _council_take(state, tid, _t):
    for b in _clans(state, tid):
        _feed(b, COUNCIL_FOOD_WEEKS)
        if not chiefs.is_chief_band(state, b):
            b.loyalty = min(100.0, b.loyalty + COUNCIL_LOYALTY)
    _log(state, tid, "Le conseil des clans s'est tenu : les chefs de clan repartent avec des présents et des promesses.")
    return "Le conseil s'est tenu."


def _council_ai(state, tid):
    clans = [b for b in _clans(state, tid) if not chiefs.is_chief_band(state, b)]
    if not clans or min(b.loyalty for b in clans) >= 50:
        return 0.0
    # Chaque clan paie COUNCIL_FOOD_WEEKS : pas en pleine soudure (regle 4.5).
    for b in _clans(state, tid):
        site = places.site_of(state, b)
        if not _spare(state, site, b, COUNCIL_FOOD_WEEKS):
            return 0.0
    return 1.0


def _scouts_needs(state, tid, _t):
    site, band = _seat(state, tid)
    if band is None:
        return [("Un village, ou la bande du chef", False)]
    need = SCOUTS_POP if site is not None else SCOUTS_BAND_POP
    # D'ou ils partent, le dire : la bande du chef seule, pas tout le peuple
    # (2026-12-03, le testeur : "30 personnes (47)" quand la barre disait 89).
    where = _scouts_from(site)
    return [
        (f"{_cap(where)} : {francais.nombre(need, 'personne')} au moins ({band.population})", band.population >= need),
        (f"{_cap(where)} : {SCOUTS_FOOD:.0f} vivres au moins ({band.stock:.0f})", band.stock >= SCOUTS_FOOD),
    ]


def _scouts_from(site) -> str:
    return "au village" if site is not None else "dans la bande du chef"


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _scouts_cost(state, tid, _t):
    site, band = _seat(state, tid)
    where = "du village" if site is not None else ("de la bande du chef" if band is not None else "du village, ou de la bande du chef")
    return f"{SCOUTS_FOOD:.0f} vivres {where} ; parfois un ou deux ne reviennent pas"


def _scouts_take(state, tid, _t):
    site, band = _seat(state, tid)
    band.stock -= SCOUTS_FOOD
    world = state.world
    # Ils partent du village, ou de la bande du chef (de son point).
    origin = site if site is not None else band
    vis = vision_of(state, tid)
    if vis is not None:
        vis.explored.update(points.around(world, origin, SCOUTS_RADIUS))
    met = []
    for other in sorted({b.tribe_id for b in state.bands.values() if b.population > 0}):
        if other == tid or other in diplo.contacts_of(state, tid):
            continue
        near = min((points.lieux(world, origin, b) for b in state.bands.values() if b.tribe_id == other and b.population > 0), default=999)
        if near <= SCOUTS_CONTACT:
            diplo.make_contact(state, tid, other)
            met.append(state.tribes[other].name)
    lost = population.kill_fighters(band, int(state.rng.random() * 3), population.MISHAP)
    text = "Les éclaireurs sont revenus : la carte se découvre loin."
    if met:
        text += " Ils ont rencontré les " + ", ".join(met) + "."
    if lost:
        text += " Un ne revient pas." if lost == 1 else f" {lost} ne sont pas revenus."
    _log(state, tid, text, site.hex if site is not None else band.position, LogKind.DECOUVERTE)
    return "Les éclaireurs sont revenus."


# --- le sacre -----------------------------------------------------------------------


def _dead_needs(state, tid, _t):
    known = state.tribes[tid].knowledge
    _site, band = _village(state, tid)
    out = [(_tech_need(state, tid, "ancetres"), "ancetres" in known), ("Un village", band is not None)]
    if band is not None:
        out.append(_food_need([band], DEAD_FEAST_FOOD_WEEKS))
    return out


def _dead_take(state, tid, _t):
    _site, band = _village(state, tid)
    _feed(band, DEAD_FEAST_FOOD_WEEKS)
    _set_effect(state, tid, "fete_morts", 2 * WEEKS_PER_YEAR)
    gain_prestige(state, state.tribes[tid], 3)
    _log(state, tid, "La fête des morts : on a ouvert la tombe des ancêtres, on leur a parlé. Ils veillent sur le village.")
    return "La fête des morts est faite."


def _dead_ai(state, tid):
    site, band = _village(state, tid)
    if band is None or not _spare(state, site, band, DEAD_FEAST_FOOD_WEEKS):
        return 0.0
    # Le culte des ancetres, qu'il faut pour la fete, donne deja sa stabilite :
    # le seuil la compte (sous 50 seulement, l'IA ne la prenait jamais).
    return 1.0 if villages.stability(state, site) < DEAD_AI_STABILITY else 0.0


def _tales_needs(state, tid, _t):
    tribe = state.tribes[tid]
    winters = tribe.practice.get("hivers", 0)
    return [
        (_tech_need(state, tid, "conte"), "conte" in tribe.knowledge),
        (f"Un peuple qui a traversé {TALES_WINTERS} hivers au moins ({winters})", winters >= TALES_WINTERS),
    ]


def _tales_take(state, tid, _t):
    _set_effect(state, tid, "recits", WEEKS_PER_YEAR)
    _log(state, tid, "Les plus vieux racontent, les enfants retiennent : le peuple apprend plus vite cette année.", kind=LogKind.DECOUVERTE)
    return "Les récits sont recueillis."


# --- les voisins --------------------------------------------------------------------


def _marriage_targets(state, tid):
    return _memo(state, ("mariage", tid), lambda: _find_marriage_targets(state, tid))


def _find_marriage_targets(state, tid):
    out = [o for o in sorted(diplo.contacts_of(state, tid)) if o in state.tribes and diplo.relation(state, tid, o) >= FRIEND and not guerre.at_war(state, tid, o)]
    out.sort(key=lambda o: (-diplo.relation(state, tid, o), o))
    return out


def _marriage_name(state, tid, o):
    t = state.tribes.get(o)
    return f"les {t.name} (relation {diplo.relation(state, tid, o):.0f})" if t else "?"


def _marriage_needs(state, tid, o):
    _site, band = _seat(state, tid)
    out = [
        (_tech_need(state, tid, "mariages"), "mariages" in state.tribes[tid].knowledge),
        (_cordial_text(state, tid), o is not None and o in _marriage_targets(state, tid)),
    ]
    if band is None:
        out.append(("Un village ou la bande du chef (la dot)", False))
    else:
        need, ok = _food_need([band], MARRIAGE_FOOD_WEEKS)
        out.append((f"La dot : {need}", ok))
    return out


def _cordial_text(state, tid) -> str:
    """Un peuple ami : le seuil (relation FRIEND), et, s'il n'y en a pas, le
    plus proche de l'etre (2026-12-03 : "Un peuple cordial (relation 20)"
    se lisait comme la relation qu'on a)."""
    text = f"Un peuple cordial : relation {FRIEND:.0f} au moins"
    if _marriage_targets(state, tid):
        return text
    best = None
    for o in sorted(diplo.contacts_of(state, tid)):
        if o in state.tribes and not guerre.at_war(state, tid, o):
            rel = diplo.relation(state, tid, o)
            if best is None or rel > best[0]:
                best = (rel, o)
    if best is None:
        return text + " (aucun peuple connu)"
    return text + f" (le meilleur : les {state.tribes[best[1]].name}, {best[0]:.0f})"


def _marriage_take(state, tid, o):
    _site, band = _seat(state, tid)
    _feed(band, MARRIAGE_FOOD_WEEKS)
    diplo.add_mod(state, tid, o, "mariage", MARRIAGE_RELATION, actor=tid)
    diplo.add_mod(state, o, tid, "mariage", MARRIAGE_RELATION, actor=tid)
    them = state.tribes[o]
    _log(state, tid, f"Un mariage lie votre chef aux {them.name} : deux familles, puis deux peuples.")
    if is_human(state, o):
        note(state, LogKind.POLITIQUE, f"Un mariage lie votre chef aux {state.tribes[tid].name}.", to=o)
    return "Le mariage est fait."


def _marriage_ai(state, tid):
    if "mariages" not in state.tribes[tid].knowledge or (state.tick_count // 4 + tid) % MARRIAGE_EVERY:
        return 0.0
    # La dot coute des vivres : pas en pleine soudure (regle 4.5 ; avant, 31
    # mariages sur 78 se faisaient dans la soudure).
    site, band = _seat(state, tid)
    if not _spare(state, site, band, MARRIAGE_FOOD_WEEKS):
        return 0.0
    return MARRIAGE_AI if _marriage_targets(state, tid) else 0.0


# --- les grands desseins ------------------------------------------------------------


def _chief_needs(state, tid, _t):
    tribe = state.tribes[tid]
    n = len(chiefdom.vassals_of(state, tid))
    return [
        (_tech_need(state, tid, "grand_chef"), "grand_chef" in tribe.knowledge),
        (f"{HIGH_CHIEF_VASSALS} tributaires au moins ({n})", n >= HIGH_CHIEF_VASSALS),
        (f"Prestige {HIGH_CHIEF_PRESTIGE} au moins ({tribe.prestige})", tribe.prestige >= HIGH_CHIEF_PRESTIGE),
        ("Pas déjà chef des chefs", "chef_des_chefs" not in tribe.decision_effects),
    ]


def _chief_take(state, tid, _t):
    tribe = state.tribes[tid]
    tribe.prestige = max(0, tribe.prestige - HIGH_CHIEF_COST)
    _set_effect(state, tid, "chef_des_chefs", FOREVER)
    _log(state, tid, "Les chefs des villages tributaires ont ployé le genou : votre chef est le chef des chefs.")
    for h in sorted(state.tribes):
        if h != tid and is_human(state, h) and tid in diplo.contacts_of(state, h):
            note(state, LogKind.POLITIQUE, f"Le chef des {tribe.name} est devenu le chef des chefs.", to=h)
    return "Votre chef est le chef des chefs."


def _always(_state, _tid):
    return 1.0


def _const(text):
    return lambda _s, _t, _x: text


def _lines(*lines):
    return lambda _s, _t, _x: list(lines)


def _build() -> dict:
    out = (
        Decision(
            "rationner", "Les vivres", "grenier", "Rationner jusqu'à la récolte",
            "Quand le grenier ne tiendra pas jusqu'à la moisson : chacun mange moins, mais tout le monde voit l'été.",
            _ration_needs, _const(f"Naissances −{100 - round(100 * RATION_GROWTH)} % et stabilité −{-RATION_STABILITY}, jusqu'à la récolte"),
            _ration_effects,
            _ration_take, ai=_ration_ai,
        ),
        Decision(
            "acheter_grain", "Les vivres", "pieces", "Acheter du grain",
            "Un voisin qui a du grain de trop le vend : plus cher quand on en manque, moins cher si l'on s'y prend d'avance.",
            _grain_needs, _grain_cost, _lines("Le grain arrive au grenier tout de suite"), _grain_take,
        ),
        Decision(
            "semences", "Les vivres", "ble", "Manger les semences",
            "Au fond du grenier, dans les jarres, on garde les semences de l'an prochain : en dernier recours, on les mange.",
            _seed_needs, _const("Moins de champs aux prochaines semailles (sauf à trouver d'autres graines)"),
            _lines("Les semences vont au grenier : pas de faim tout de suite"), _seed_take,
        ),
        Decision(
            "razzia", "Les vivres", "combat", "Une razzia sur un village",
            "Une troupe part chez un voisin. Si elle peut prendre son village, elle l'attaque ; si ses murs sont trop forts, elle ravage ses champs et emmène son troupeau.",
            _raid_needs, _raid_cost,
            _lines(
                "Le village peut être pris : la troupe l'attaque (butin, puis piller ou soumettre)",
                "Ses murs sont trop forts : elle ravage ses champs (la récolte brûle, le troupeau est emmené, la troupe vit sur le pays)",
                RISK + "ils peuvent sortir la combattre",
            ),
            _raid_take, targets=_raid_targets, target_name=_raid_name,
        ),
        Decision(
            "piller_routes", "Les vivres", "commerce", "Piller les routes de commerce",
            "Quand les porteurs des autres passent près de chez vous, chargés, une troupe postée sur leur chemin prend sa part.",
            _route_needs, _const("Une troupe part (le quart des hommes) ; les deux peuples de la route vous en voudront, et auront un motif de guerre"),
            _lines("Chaque mois, la moitié de ce qui passe sur la route", f"Relation {ROUTE_RELATION} avec les deux peuples, à chaque pillage"),
            # Un an de repos : l'IA en reprenait une chaque mois de faim (37
            # decisions pour 17 pillages en 6 ans).
            _route_take, repose_years=1, targets=_route_targets, target_name=_route_name, ai=_route_ai,
        ),
        Decision(
            "grande_chasse", "Les vivres", "chasse", "Organiser une grande chasse",
            "Tous les chasseurs ensemble, une semaine durant : la viande de toute une saison, si les bêtes sont là.",
            _hunt_needs, _const("Quelques chasseurs ne reviennent pas"),
            _hunt_gain,
            _hunt_take, repose_years=1, ai=_hunt_ai,
        ),
        Decision(
            "grande_fete", "Le peuple et ses chefs", "feu", "Donner une grande fête",
            "Le grenier du chef nourrit tout le peuple : les familles s'en souviendront.",
            _feast_needs, _feast_cost,
            _lines(f"Stabilité +{chiefdom.FEAST_STABILITY} pendant un an", f"Prestige +{chiefdom.FEAST_PRESTIGE}, les familles contentes"),
            lambda s, t, _x: chiefdom.feast(s, t), ai=_feast_ai,
        ),
        Decision(
            "conseil_clans", "Le peuple et ses chefs", "reunir", "Réunir le conseil des clans",
            "Les chefs de clan viennent auprès du chef : on parle, on promet, on échange des présents.",
            _council_needs, _const(f"{COUNCIL_FOOD_WEEKS:.0f} semaines de vivres pour chaque clan"),
            _lines(f"Attachement de chaque clan +{COUNCIL_LOYALTY:.0f}"),
            _council_take, repose_years=3, ai=_council_ai, replaces="rassemblement",
        ),
        Decision(
            "eclaireurs", "Le peuple et ses chefs", "boussole", "Envoyer des éclaireurs",
            "Dix jeunes partent vers l'horizon ; ils reviendront avec des nouvelles, ou ne reviendront pas.",
            _scouts_needs, _scouts_cost,
            _lines(f"La carte se découvre à {SCOUTS_RADIUS} lieues", f"Les peuples à {SCOUTS_CONTACT} lieues sont rencontrés"),
            _scouts_take, repose_years=2,
        ),
        Decision(
            "fete_morts", "Le sacré", "dolmen", "La fête des morts",
            "On ouvre la tombe des ancêtres, on leur parle, on leur donne à manger : ils veillent sur nous.",
            _dead_needs, _const(f"{DEAD_FEAST_FOOD_WEEKS:.0f} semaine de vivres"),
            _lines("Stabilité des villages +4 pendant deux ans", "Prestige +3"),
            _dead_take, repose_years=5, ai=_dead_ai,
        ),
        Decision(
            "recits", "Le sacré", "honorer", "Recueillir les récits des anciens",
            "Les plus vieux racontent ; les enfants retiennent. Un peuple qui se souvient apprend plus vite.",
            _tales_needs, _const("Rien"), _lines("On apprend plus vite : +10 % pendant un an"),
            _tales_take, repose_years=5, ai=_always, replaces="ancien",
        ),
        Decision(
            "mariage", "Les voisins", "gens", "Proposer un mariage",
            "Une fille ou un fils du chef pour un peuple ami : deux familles, puis deux peuples, liés.",
            _marriage_needs, _const(f"Une dot : {MARRIAGE_FOOD_WEEKS:.0f} semaines de vivres"),
            _lines(f"Relation +{MARRIAGE_RELATION:.0f} avec ce peuple, des deux côtés", "Une alliance leur plaira plus"),
            _marriage_take, repose_years=5, targets=_marriage_targets, target_name=_marriage_name, ai=_marriage_ai,
        ),
        Decision(
            "chef_des_chefs", "Les grands desseins", "couronne", "Devenir le chef des chefs",
            "Les chefs de trois villages au moins ploient le genou : le chef devient le premier d'entre eux.",
            _chief_needs, _const(f"Prestige −{HIGH_CHIEF_COST} (une grande fête)"),
            _lines("Un titre pour toujours", "Un tributaire de plus possible", "Attachement des clans +5"),
            _chief_take, ai=_always,
        ),
    )
    return {d.id: d for d in out}


DECISIONS = _build()
REPLACED = {d.replaces for d in DECISIONS.values() if d.replaces}


# --- ce que l'ecran et les ordres demandent -----------------------------------------


def targets_of(state, tid: int, did: str) -> list:
    d = DECISIONS[did]
    return d.targets(state, tid) if d.targets is not None else []


def pick_target(state, tid: int, did: str, want=None):
    """La cible voulue si elle est possible, sinon la premiere (ou None)."""
    options = targets_of(state, tid, did)
    if want is not None and want in options:
        return want
    return options[0] if options else None


def needs(state, tid: int, did: str, target=None) -> list:
    d = DECISIONS[did]
    out = list(d.needs(state, tid, target))
    rest = resting(state, tid, did)
    if rest:
        out.append((f"En repos encore {math.ceil(rest / WEEKS_PER_YEAR)} an{'s' if rest > WEEKS_PER_YEAR else ''}", False))
    return out


def status(state, tid: int, did: str, target=None) -> tuple[str, str]:
    """("possible" | "manque" | "repos", texte)."""
    rest = resting(state, tid, did)
    if rest:
        years = math.ceil(rest / WEEKS_PER_YEAR)
        return "repos", f"En repos : {years} an{'s' if years > 1 else ''}"
    missing = sum(1 for _c, ok in DECISIONS[did].needs(state, tid, target) if not ok)
    if missing == 0:
        return "possible", "Possible"
    return "manque", f"Il manque {missing}"


def block(state, tid: int, did: str, target=None) -> str:
    """"" si la decision peut se prendre, sinon pourquoi."""
    if did not in DECISIONS or tid not in state.tribes:
        return "Décision inconnue"
    d = DECISIONS[did]
    if d.targets is not None and target is None:
        return "Il faut choisir une cible"
    for cond, ok in needs(state, tid, did, target):
        if not ok:
            return cond
    return ""


def take(state, tid: int, did: str, target=None) -> str:
    """Prend la decision (rend le message : ce qui s'est passe, ou pourquoi
    rien)."""
    why = block(state, tid, did, target)
    if why:
        return why
    d = DECISIONS[did]
    msg = d.take(state, tid, target)
    state.tribes[tid].decided[did] = _now(state)
    forget()
    return msg


def hunt_feeds(state, tid: int, band) -> bool:
    """La grande chasse se prend maintenant ET nourrit cette bande (celle
    d'ou elle part : _seat). Les conseils de vivres (situations,
    objectifs) ne disent "organisez une grande chasse" qu'alors (2026-12-02,
    le testeur : des conseils impossibles, "achetez du grain" sans
    village ni commerce)."""
    _site, seat = _seat(state, tid)
    return seat is not None and seat.id == band.id and status(state, tid, "grande_chasse")[0] == "possible"


def food_advice(state, band, prov=None) -> list[tuple[str, bool]]:
    """systems.FOOD_ADVICE : la grande chasse, si elle nourrit cette bande
    (sans dire si elle suffit seule)."""
    return [("organisez une grande chasse (Décisions)", False)] if hunt_feeds(state, band.tribe_id, band) else []


def warm_hunt(state) -> None:
    """Sous l'ecran de chargement (app._warm_tables ; 2026-12-10, le premier
    plan d'hiver apres le chargement : un morceau de 14 ms) : la carte du
    gibier, le disque de HUNT_LOOK lieux autour du siege du joueur (ses
    decalages se calculent une fois par rayon) et son gibier le plus proche
    (garde par lieu). Rien ne change au jeu : des memoires."""
    game_map(state.world)
    site, band = _seat(state, state.viewer)
    if band is None:
        return
    points.around(state.world, site or band, HUNT_LOOK)
    systems.drive(nearest_game_steps(state, state.viewer))


def food_advice_steps(state, band, prov=None):
    """food_advice en morceaux (systems.parts_steps, le plan d'hiver) : le
    gibier le plus proche d'abord (nearest_game_steps, garde), puis le
    meme conseil."""
    yield from nearest_game_steps(state, band.tribe_id)
    return food_advice(state, band, prov)


def possible_count(state, tid: int) -> int:
    """Combien de decisions sont possibles maintenant (l'onglet)."""
    n = 0
    for did in DECISIONS:
        if status(state, tid, did, pick_target(state, tid, did))[0] == "possible":
            n += 1
    return n


def soudure_alert(state, tid: int) -> bool:
    """La soudure est la : rationner est possible et pas encore fait (l'onglet
    s'allume). Une mauvaise annee, le grenier encore plein : possible, sans
    l'appeler."""
    site, band = _village(state, tid)
    return band is not None and _low(state, site, band) < LEAN_MARGIN and status(state, tid, "rationner")[0] == "possible"


# --- le mois : les effets qui finissent, l'IA ------------------------------------------


def monthly(state) -> None:
    """Les effets finis s'en vont ; l'IA prend ses decisions (systems.MONTHLY)."""
    systems.drive(monthly_steps(state))


def monthly_steps(state):
    """monthly en morceaux (sim._week_steps) : un peuple de l'IA a la fois
    (40 a 90 ms d'une traite sur une partie de l'an 48)."""
    forget()
    now = _now(state)
    changed = False
    for tribe in state.tribes.values():
        gone = [k for k, until in tribe.decision_effects.items() if until <= now]
        for k in gone:
            del tribe.decision_effects[k]
            changed = True
    if changed:
        tech.invalidate()
    _route_raiders(state)
    yield from ai_monthly_steps(state)


def _route_raiders(state) -> None:
    """Les troupes postees sur une route : la route disparue, elles n'ont
    plus rien a piller ; celles de l'IA rentrent quand la faim est passee."""
    keys = {_route_key(r) for r in goods.all_routes(state)}
    for band in sorted(state.bands.values(), key=lambda b: b.id):
        if not band.raid_route or band.population <= 0:
            continue
        gone = band.raid_route not in keys
        fed = not is_human(state, band.tribe_id) and not _lean_ai(state, band.tribe_id)
        if gone or fed:
            band.raid_route = ""
            if fed:
                troupes.dissolve(state, band.id)


def ai_monthly(state) -> None:
    """Chaque peuple de l'IA prend au plus une decision par mois : celle qui
    lui va le mieux, si elle est possible (les memes regles que le joueur)."""
    systems.drive(ai_monthly_steps(state))


def ai_monthly_steps(state):
    """ai_monthly en morceaux : un peuple, une decision examinee a la fois."""
    alive = sorted({b.tribe_id for b in state.bands.values() if b.population > 0})
    for tid in alive:
        tribe = state.tribes.get(tid)
        if tribe is None or is_human(state, tid):
            continue
        best = None
        for did in sorted(DECISIONS):
            d = DECISIONS[did]
            if d.ai is None or resting(state, tid, did):
                continue
            yield
            want = d.ai(state, tid)
            if want <= 0:
                continue
            yield
            target = pick_target(state, tid, did)
            if block(state, tid, did, target):
                continue
            if best is None or want > best[0]:
                best = (want, did, target)
        if best is not None and state.rng.random() < best[0]:
            yield
            take(state, tid, best[1], best[2])


# --- les effets comme des savoirs (systems.EFFECT_FIELDS, EFFECT_SPECS) ---------------


def effect_ids(tribe) -> list:
    return ["dec:" + k for k in sorted(tribe.decision_effects) if k in EFFECTS]


def effect_specs() -> dict:
    return {"dec:" + k: v for k, v in EFFECTS.items()}
