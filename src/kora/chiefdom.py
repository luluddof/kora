"""La CHEFFERIE (age des villages) : le grenier du chef, les familles, les
tributaires.

LE GRENIER COMMUN. Le chef preleve une part de chaque recolte (Tribe.levy_rate :
0, 10, 20 ou 30 %) dans le grenier du peuple (Tribe.granary). Il nourrit les
villages en disette (de lui-meme), paie les fetes (feast), les vivres des
troupes levees et le grand monument. Prendre beaucoup (l'accaparement) :
du prestige, des guerriers mieux nourris, mais la stabilite baisse et les
familles grondent ; au-dela, la revolte (situations.Revolte).

LES FAMILLES. 2 a 4 familles comptent (Tribe.families), chacune avec un trait
(riches en betail, maitres potiers, lignee de guerriers, gardiens des rites,
familles marchandes) et une faveur (0 a 100). Le chef leur donne une CHARGE
(garde du grenier, chef de guerre, maitre des echanges, gardien des rites,
maitre des metiers) : la charge fait son effet, plus fort si la famille a le
trait qui va avec et si elle est contente. Une famille ecartee et un
prelevement lourd font baisser la faveur ; une famille furieuse peut partir
avec les siens.

LES TRIBUTAIRES. Un peuple vaincu dans son village (battle.py : le village est
pris, on ne tue pas ses familles) peut etre SOUMIS : il devient tributaire
(diplo, pacte "vassal") ; ou PILLE. Un peuple faible peut aussi se placer
sous la protection d'un plus grand (diplo "proteger" : la force, le
prestige, les mariages). Le tributaire paie chaque mois une part de ses
reserves, suit son suzerain a la guerre (battle.helpers_of) et peut se
revolter quand le suzerain faiblit.

N'importe pas pygame.
"""

from __future__ import annotations

from src.kora import francais
from src.kora import points
from src.kora.log import LogKind
from src.kora.gamestate import is_human, note
from src.kora.peoples import civ_of, culture_of, make_name
from src.kora.vision import vision_of
from src.kora import approach, chiefs, confed, diplo, events, familles, places, sites, situations, systems, tech, villages
from src.kora.bands import gain_prestige, stock_max
from src.kora import guerre

RATES = (0, 10, 20, 30)
DEFAULT_RATE = 10
# Stabilite perdue par point de prelevement (au-dela de rien).
RATE_STABILITY = 0.4
GRANARY_ROT = 0.01
# Une fete : deux semaines de vivres de tous les villageois.
FEAST_WEEKS = 2.0
FEAST_STABILITY = 8
FEAST_TERM = 52
FEAST_PRESTIGE = 3
# Le grenier nourrit un village dont le grenier tombera sous RELIEF_WEEKS.
RELIEF_WEEKS = 2.0
# Le Journal dit le premier don, puis se tait tant qu'ils se suivent a moins de
# tant de semaines (Tribe.flags).
RELIEF_TOLD = 26
# Le tributaire paie chaque mois cette part de ce qui depasse 6 semaines.
VASSAL_SHARE = 0.10
REVOLT_UNREST = 40.0

TRAITS = {
    "eleveurs": "Riches en bétail",
    "potiers": "Maîtres potiers",
    "guerriers": "Lignée de guerriers",
    "rites": "Gardiens des rites",
    "marchands": "Familles marchandes",
}
CHARGES = {
    "grenier": "Garde du grenier",
    "guerre": "Chef de guerre",
    "echanges": "Maître des échanges",
    "rites": "Gardien des rites",
    "metiers": "Maître des métiers",
}
CHARGE_TRAIT = {"grenier": "eleveurs", "guerre": "guerriers", "echanges": "marchands", "rites": "rites", "metiers": "potiers"}
CHARGE_TEXT = {
    "grenier": "Le grenier se gâte moins et rentre plus ; la stabilité souffre deux fois moins du prélèvement.",
    "guerre": "Vos troupes ont un meilleur général (+1, +2 pour une lignée de guerriers).",
    "echanges": "Vos ventes sur les routes : +5 % (+10 % pour des familles marchandes).",
    "rites": "Stabilité de vos villages : +3 (+6 pour des gardiens des rites).",
    "metiers": "Production des métiers : +5 % (+12 % pour des maîtres potiers).",
}


def kin_villages(state, tid: int) -> int:
    """Villages freres : ceux des autres peuples de sa civilisation, et ceux
    de ses tributaires."""
    tribe = state.tribes.get(tid)
    if tribe is None:
        return 0
    civ = civ_of(state, tribe)
    vs = set(vassals_of(state, tid))
    n = 0
    for s in state.sites.values():
        if s.kind != "village" or s.tribe_id == tid or s.tribe_id not in state.tribes:
            continue
        if s.tribe_id in vs or civ_of(state, state.tribes[s.tribe_id]) == civ:
            n += 1
    return n


def kin_of(state, tid: int) -> set:
    """Les peuples freres d'un peuple qui connait Villages freres : ceux de
    sa civilisation qui ne se sont pas razzies l'un l'autre depuis un an, et
    ses tributaires ; jamais un peuple en guerre declaree avec lui (il se
    battrait dans les deux camps : battle.helpers_of). (Pas la relation :
    elle compte deja les freres.)"""
    tribe = state.tribes.get(tid)
    if tribe is None or not tech.bonuses(tribe).kin:
        return set()
    civ = civ_of(state, tribe)
    alive = {b.tribe_id for b in state.bands.values() if b.population > 0}
    out = set(vassals_of(state, tid))
    for t, other in state.tribes.items():
        if t == tid or t not in alive or civ_of(state, other) != civ:
            continue
        if diplo._recent_raid(state, tid, t, 52) is None and diplo._recent_raid(state, t, tid, 52) is None:
            out.add(t)
    return {t for t in out if not guerre.declared_war(state, tid, t)}


def is_kin(state, tid: int, other: int) -> bool:
    """`other in kin_of(state, tid)`, sans construire tout l'ensemble : la
    relation (diplo._base) le demande pour chaque paire de peuples, des
    milliers de fois par mois. Le meme resultat : un tributaire de tid (le
    pacte "vassal" a toujours pour payeur l'un des deux), ou un peuple vivant
    de sa civilisation qui ne s'est pas razzie avec lui depuis un an ; jamais
    en guerre declaree avec lui."""
    tribe = state.tribes.get(tid)
    if tribe is None or not tech.bonuses(tribe).kin:
        return False
    if guerre.declared_war(state, tid, other):
        return False
    if any(p.kind == "vassal" and p.payer == other and p.payer != tid for p in diplo.pacts_between(state, tid, other)):
        return True
    o = state.tribes.get(other)
    if other == tid or o is None or civ_of(state, o) != civ_of(state, tribe):
        return False
    if diplo._recent_raid(state, tid, other, 52) is not None or diplo._recent_raid(state, other, tid, 52) is not None:
        return False
    return any(b.tribe_id == other and b.population > 0 for b in state.bands.values())


def split_extra_villages(state) -> None:
    """En cet age, un peuple ne tient qu'un village (anciennes parties : il en
    avait plusieurs). Le village du chef reste le sien ; chacun des autres
    devient un peuple frere, tributaire du premier."""
    for tid in sorted(state.tribes):
        mine = _village_bands(state, tid)
        if len(mine) <= 1:
            continue
        heart = chiefs.chief_band(state, tid)
        keep = heart if heart in mine else max(mine, key=lambda b: (b.population, -b.id))
        for band in sorted(mine, key=lambda b: b.id):
            if band is keep or chiefs.is_chief_band(state, band):
                continue
            site = places.site_of(state, band)
            new = chiefs.secede(state, band.id, independence=True)
            if not new or site is None:
                continue
            site.tribe_id = band.tribe_id
            tribe = state.tribes[tid]
            tribe.families = [f for f in tribe.families if f.get("village") != site.id]
            make_vassal(state, tid, band.tribe_id, "fondation")
            _note(state, tid, LogKind.POLITIQUE, f"{places.name(site)} a désormais son propre chef : un village frère, votre tributaire.", site.hex)


def has_chiefdom(state, tid: int) -> bool:
    return any(s.kind == "village" and s.tribe_id == tid for s in state.sites.values())


def _villages(state, tid: int) -> list:
    return sorted((s for s in state.sites.values() if s.kind == "village" and s.tribe_id == tid), key=lambda s: s.id)


def _village_bands(state, tid: int) -> list:
    out = []
    for site in _villages(state, tid):
        band = places.band_of(state, site)
        if band is not None and band.population > 0:
            out.append(band)
    return out


# --- les familles -------------------------------------------------------------------


def families(state, tid: int) -> list:
    tribe = state.tribes.get(tid)
    return list(getattr(tribe, "families", None) or []) if tribe is not None else []


def holder(state, tid: int, charge: str):
    return next((f for f in families(state, tid) if f.get("charge") == charge), None)


def charge_power(state, tid: int, charge: str) -> float:
    """0 : personne ; 1 : la charge tenue ; 2 : par la famille qui a le trait
    ; x1,5 si elle est contente (faveur 70 et plus)."""
    fam = holder(state, tid, charge)
    if fam is None:
        return 0.0
    power = 2.0 if fam.get("trait") == CHARGE_TRAIT[charge] else 1.0
    if fam.get("favour", 50) >= 70:
        power *= 1.5
    return power


def war_chief_bonus(state, tid: int) -> int:
    return int(charge_power(state, tid, "guerre"))


def _effect(state, tid: int, charge: str, base: float, matched: float) -> float:
    """L'effet d'une charge : `base`, ou `matched` si la famille a le trait
    qui va avec ; une fois et demie si elle est contente."""
    fam = holder(state, tid, charge)
    if fam is None:
        return 0.0
    v = matched if fam.get("trait") == CHARGE_TRAIT[charge] else base
    return v * (1.5 if fam.get("favour", 50) >= 70 else 1.0)


def trade_mult(state, tid: int) -> float:
    return 1.0 + _effect(state, tid, "echanges", 0.05, 0.10)


def craft_mult(state, tid: int) -> float:
    return 1.0 + _effect(state, tid, "metiers", 0.05, 0.12)


def craft_output(state, site, craft) -> float:
    """Le maitre des metiers aide les artisans, pas les pecheurs
    (systems.CRAFT_OUTPUT)."""
    return 1.0 if craft.food else craft_mult(state, site.tribe_id)


def _make_families(state, tribe) -> None:
    """Les familles qui comptent naissent avec les villages (2, puis une de
    plus tous les deux villages, 4 au plus)."""
    want = min(4, 2 + len(_villages(state, tribe.id)) // 2)
    fams = list(tribe.families or [])
    if len(fams) >= want:
        return
    rng = state.story_rng
    mine = _villages(state, tribe.id)
    taken = [f["name"] for f in fams]
    order = sorted(TRAITS)
    while len(fams) < want:
        free = [t for t in order if t not in {f["trait"] for f in fams}] or order
        trait = free[int(rng.random() * len(free)) % len(free)]
        name = make_name(rng, culture_of(tribe), taken)
        taken.append(name)
        nid = 1 + max([f["id"] for f in fams], default=0)
        home = mine[(nid - 1) % len(mine)].id if mine else 0
        fams.append({"id": nid, "name": name, "trait": trait, "charge": "", "favour": 50.0, "village": home})
    tribe.families = fams


def set_charge(state, tid: int, fam_id: int, charge: str) -> str:
    """Donner une charge a une famille ("" : la lui retirer). Celle qui la
    tenait la perd (et le prend mal)."""
    tribe = state.tribes.get(tid)
    if tribe is None:
        return "?"
    fams = tribe.families or []
    fam = next((f for f in fams if f["id"] == fam_id), None)
    if fam is None:
        return "Cette famille n'est plus là"
    if charge and charge not in CHARGES:
        return "?"
    if charge:
        for other in fams:
            if other is not fam and other.get("charge") == charge:
                other["charge"] = ""
                other["favour"] = max(0.0, other["favour"] - 10.0)
    if fam.get("charge") and not charge:
        fam["favour"] = max(0.0, fam["favour"] - 10.0)
    fam["charge"] = charge
    tech.invalidate()
    if charge:
        return f"La famille {fam['name']} devient {CHARGES[charge].lower()}."
    return f"La famille {fam['name']} n'a plus de charge."


def favour_word(v: float) -> str:
    if v >= 70:
        return "dévouée"
    if v >= 45:
        return "fidèle"
    if v >= 25:
        return "réservée"
    return "furieuse"


# --- le grenier ---------------------------------------------------------------------


def set_rate(state, tid: int, rate: int) -> str:
    tribe = state.tribes.get(tid)
    if tribe is None or rate not in RATES:
        return "?"
    tribe.levy_rate = rate
    tech.invalidate()
    return f"Le chef prélèvera {rate} % des récoltes." if rate else "Le chef ne prélève plus rien."


def take_from_harvest(state, band, amount: float) -> float:
    """Appele par villages.harvest : la part du chef part au grenier commun.
    Rend ce qui reste au village."""
    tribe = state.tribes.get(band.tribe_id)
    if tribe is None or amount <= 0:
        return amount
    rate = getattr(tribe, "levy_rate", 0)
    if not rate:
        return amount
    take = amount * rate / 100.0
    keep = 1.1 if holder(state, tribe.id, "grenier") else 1.0
    tribe.granary = getattr(tribe, "granary", 0.0) + take * keep
    return amount - take


def granary_pay(state, tid: int, amount: float) -> float:
    """Payer avec le grenier commun ce qu'il peut (rend ce qu'il a paye)."""
    tribe = state.tribes.get(tid)
    if tribe is None or amount <= 0:
        return 0.0
    paid = min(tribe.granary, amount)
    tribe.granary -= paid
    return paid


def feast_cost(state, tid: int) -> float:
    cost = FEAST_WEEKS * sum(b.population for b in _village_bands(state, tid))
    return cost * tech.bonuses(state.tribes[tid]).feast_cost


def feast_block(state, tid: int) -> str:
    tribe = state.tribes.get(tid)
    if tribe is None or not has_chiefdom(state, tid):
        return "Il faut un village"
    if state.tick_count < getattr(tribe, "feast_until", -1) - FEAST_TERM + 26:
        return "Une fête a eu lieu il y a peu"
    cost = feast_cost(state, tid)
    if tribe.granary < cost:
        return f"Il faut {cost:.0f} vivres au grenier du chef"
    return ""


def feast(state, tid: int) -> str:
    """Une grande fete : le grenier du chef nourrit tout le peuple ; la
    stabilite monte un an, les familles sont contentes."""
    why = feast_block(state, tid)
    if why:
        return why
    tribe = state.tribes[tid]
    tribe.granary -= feast_cost(state, tid)
    tribe.feast_until = state.tick_count + FEAST_TERM
    gain_prestige(state, tribe, FEAST_PRESTIGE)
    for fam in tribe.families or []:
        fam["favour"] = min(100.0, fam["favour"] + 15.0)
    _note(state, tid, LogKind.POLITIQUE, "Grande fête : le grenier du chef nourrit tout le peuple. Les familles s'en souviendront.")
    if tech.bonuses(tribe).feasts:
        # Festins de prestige : les voisins sont invites, et s'en souviennent.
        guests = [
            o for o in diplo.contacts_of(state, tid)
            if o in state.tribes and diplo.gap(state, tid, o) <= FEAST_RANGE
        ]
        for o in guests:
            diplo.add_mod(state, tid, o, "festin", FEAST_NEIGHBORS, actor=tid)
            if is_human(state, o):
                _note(state, o, LogKind.POLITIQUE, f"Les {tribe.name} vous ont invités à leur grande fête.")
        tribe.flags["festin_voisins"] = state.tick_count + FEAST_SPELL
        if guests:
            _note(state, tid, LogKind.POLITIQUE, f"{len(guests)} peuple{'s' if len(guests) > 1 else ''} voisin{'s' if len(guests) > 1 else ''} ont mangé à votre table.")
    return "La fête est donnée."


def stability_parts(state, tid: int) -> list[tuple[str, float]]:
    """Ce que la chefferie fait a la stabilite des villages (villages.py)."""
    tribe = state.tribes.get(tid)
    if tribe is None:
        return []
    out = []
    rate = getattr(tribe, "levy_rate", 0)
    if rate:
        cut = RATE_STABILITY * rate * (0.5 if holder(state, tid, "grenier") else 1.0)
        out.append(("Le prélèvement du chef", -round(cut)))
    if state.tick_count < getattr(tribe, "feast_until", -1):
        out.append(("La grande fête", FEAST_STABILITY))
    p = charge_power(state, tid, "rites")
    if p:
        out.append(("Gardien des rites", round(3 * p)))
    angry = sum(1 for f in tribe.families or [] if f.get("favour", 50) < 25)
    if angry:
        out.append(("Des familles furieuses", -4 * angry))
    return out


def army_morale(state, tid: int) -> float:
    """Un chef qui preleve beaucoup nourrit bien ses guerriers."""
    tribe = state.tribes.get(tid)
    return 5.0 if tribe is not None and getattr(tribe, "levy_rate", 0) >= 20 else 0.0


# --- tributaires -----------------------------------------------------------------------


def overlord_of(state, tid: int) -> int:
    for (a, b), pacts in getattr(state.diplo, "pacts", {}).items():
        for p in pacts:
            if p.kind == "vassal" and p.payer == tid and tid in (a, b):
                return b if a == tid else a
    return 0


def top_lord(state, tid: int) -> int:
    """Le suzerain au bout de la chaine (un tributaire d'un tributaire
    remonte au grand suzerain) ; le peuple lui-meme s'il est libre."""
    seen = {tid}
    lord = overlord_of(state, tid)
    while lord and lord not in seen:
        seen.add(lord)
        tid = lord
        lord = overlord_of(state, tid)
    return tid


def lords_of(state, tid: int) -> list[int]:
    """Ses suzerains, du plus proche au grand suzerain."""
    out = []
    lord = overlord_of(state, tid)
    while lord and lord not in out and lord != tid:
        out.append(lord)
        lord = overlord_of(state, lord)
    return out


def descendants(state, tid: int) -> list[int]:
    """Ses tributaires, et les tributaires de ses tributaires."""
    out, todo = [], [tid]
    while todo:
        for v in vassals_of(state, todo.pop()):
            if v not in out and v != tid:
                out.append(v)
                todo.append(v)
    return sorted(out)


def followers(state, tid: int) -> set:
    """Ceux que la diplomatie de tid engage : ses confederes (confed.py) et
    leurs tributaires a tous (un tributaire suit son suzerain)."""
    out = set()
    for m in confed.members(state, tid):
        out.add(m)
        out.update(descendants(state, m))
    return out


def country(state, tid: int) -> set:
    """Le PAYS de tid : son grand suzerain, la confederation de celui-ci et
    tous leurs tributaires. Une guerre contre l'un est une guerre contre
    tous."""
    return followers(state, top_lord(state, tid))


def countries(state) -> dict[int, list]:
    """{peuple: les peuples de son pays, tries} pour tous les peuples lies a
    d'autres, en une passe (country pour chacun relit tous les pactes)."""
    lords: dict[int, int] = {}
    for (a, b), pacts in state.diplo.pacts.items():
        for p in pacts:
            if p.kind == "vassal" and p.payer in (a, b):
                lords.setdefault(p.payer, b if a == p.payer else a)
    folk: dict[int, list] = {}
    for vassal, lord in lords.items():
        folk.setdefault(lord, []).append(vassal)
    out: dict[int, list] = {}
    allies = confed.groups(state)
    for tid in sorted(set(folk) | set(allies)):
        if tid in lords or tid in out:
            continue
        got, todo = set(), list(allies.get(tid, (tid,)))
        while todo:
            t = todo.pop()
            if t not in got:
                got.add(t)
                todo += folk.get(t, ())
        group = sorted(got)
        for t in group:
            out[t] = group
    return out


def sight_partners(state, tid: int) -> list[int]:
    """Ceux dont tid partage la vue (systems.SIGHT) : ses suzerains et ses
    tributaires (eux voient aussi ce qu'il voit)."""
    return lords_of(state, tid) + descendants(state, tid)


def vassals_of(state, tid: int) -> list[int]:
    out = []
    for (a, b), pacts in getattr(state.diplo, "pacts", {}).items():
        for p in pacts:
            if p.kind == "vassal" and tid in (a, b) and p.payer != tid:
                out.append(p.payer)
    return sorted(set(out))


VASSAL_BASE = 3
PROTECT_RATIO = tech.BASE_PROTECT_RATIO
FEAST_NEIGHBORS = 8.0
FEAST_RANGE = 40
FEAST_SPELL = 52


def vassal_cap(state, tid: int) -> int:
    """Les tributaires qu'un chef peut tenir : 3, +1 par 40 de prestige, et
    Chef des chefs."""
    tribe = state.tribes[tid]
    return VASSAL_BASE + tribe.prestige // 40 + tech.bonuses(tribe).vassal_cap


def protect_ratio(state, tid: int) -> float:
    """Combien de fois plus fort il faut etre pour prendre un peuple sous sa
    protection (deux fois et demie ; deux avec Chef des chefs)."""
    return PROTECT_RATIO * tech.bonuses(state.tribes[tid]).protect_ratio


def feasted(state, actor: int, target: int) -> bool:
    """`target` a ete honore par une grande fete de `actor` cette annee
    (Festins de prestige)."""
    until = (state.tribes[actor].flags or {}).get("festin_voisins", -1)
    return until > state.tick_count and target in diplo.contacts_of(state, actor)


def make_vassal(state, lord: int, vassal: int, how: str = "force") -> None:
    d = state.diplo

    def drop(a: int, b: int, kinds) -> None:
        k = diplo.pair(a, b)
        kept = [p for p in d.pacts.get(k, []) if p.kind not in kinds]
        if kept:
            d.pacts[k] = kept
        else:
            d.pacts.pop(k, None)

    # Ceux que cela regarde (lu avant : les guerres d'un pays neuf tombent).
    told = _tied_to(state, lord, vassal)
    drop(lord, vassal, ("tribut", "treve", "vassal"))
    # Le vaincu change de suzerain : il quitte l'ancien (il garde ses propres
    # tributaires).
    old = overlord_of(state, vassal)
    if old:
        drop(old, vassal, ("vassal",))
    # Pas de cercle : si le vaincu etait au-dessus du vainqueur (son suzerain,
    # ou celui de son suzerain), le vainqueur s'en libere.
    chain = []
    up = overlord_of(state, lord)
    while up and up not in chain:
        chain.append(up)
        up = overlord_of(state, up)
    if vassal in chain:
        # Il conquiert un peuple au-dessus de lui : il se libere de son
        # propre suzerain d'abord.
        drop(lord, chain[0], ("vassal",))
    # Un tributaire ne parle plus pour lui-meme : sa confederation est rompue.
    confed.on_vassal(state, vassal)
    diplo.add_pact(state, lord, vassal, "vassal", 0, payer=vassal)
    # Un seul pays : plus de guerre entre ses peuples (deux tributaires du
    # meme suzerain ne se ravagent pas).
    guerre.end_inner_wars(state, lord)
    if how == "force":
        diplo.add_mod(state, lord, vassal, "soumis", -15, actor=lord)
    elif how == "fondation":
        diplo.add_mod(state, lord, vassal, "freres", 30, actor=lord)
    lname, vname = state.tribes[lord].name, state.tribes[vassal].name
    _note(state, lord, LogKind.POLITIQUE, f"Les {vname} sont vos tributaires : ils paieront chaque mois et vous suivront à la guerre.")
    _note(state, vassal, LogKind.POLITIQUE, f"Vous voilà tributaires des {lname} : vous leur paierez chaque mois une part de vos réserves.")
    for me, what in told:
        who = f"des {lname}" if lord in diplo.contacts_of(state, me) else "d'un peuple inconnu"
        _note(state, me, LogKind.POLITIQUE, f"Les {vname}, {what}, sont maintenant tributaires {who}.")


def _on_map(state, me: int, other: int) -> bool:
    """Son pays est sur la carte de ce joueur (vu, ou de memoire)."""
    vis = vision_of(state, me)
    return any(other in z[::2] for z in getattr(vis, "zones", {}).values())


def _tied_to(state, lord: int, vassal: int) -> list[tuple[int, str]]:
    """Les joueurs a qui dire que ce peuple change de pays : ses allies, ses
    ennemis, ses partenaires (2026-12-25 : un allie devenait tributaire sans un
    mot, et son pays prenait la couleur d'un autre)."""
    out = []
    for me in sorted(state.tribes):
        if me in (lord, vassal) or not is_human(state, me):
            continue
        if diplo.allied(state, me, vassal):
            out.append((me, "vos alliés"))
        elif guerre.declared_war(state, me, vassal):
            out.append((me, "que vous combattez"))
        elif diplo.has_pact(state, me, vassal, "commerce"):
            out.append((me, "avec qui vous commercez"))
        elif vassal in diplo.of(state).neighbors.get(me, ()) or _on_map(state, me, vassal):
            out.append((me, "que vous connaissez"))
    return out


def village_taken(state, winner, loser, site_id: int) -> str:
    """Le village de `loser` est pris par `winner` (battle._end). Un joueur
    choisit (carte : soumettre ou piller) ; l'IA decide. Rend le batiment
    perdu (pillage tout de suite)."""
    w, l = winner.tribe_id, loser.tribe_id
    # Un village pris : un grand avantage dans la guerre.
    guerre.add_score(state, w, l, guerre.VILLAGE_SCORE)
    if overlord_of(state, l) == w:
        # Deja son tributaire (il s'etait dresse contre lui) : on pille.
        return conquer(state, w, l, site_id, "piller")
    if is_human(state, w):
        if events.hook(state, "conquete", tribe_id=w, band_id=winner.id, other=l, site_id=site_id):
            return ""
        return conquer(state, w, l, site_id, "piller")
    return conquer(state, w, l, site_id, ai_choice(state, w, l))


def parleys(state, a: int, b: int) -> bool:
    """UN VILLAGE PRIS, ON PARLE (2026-12-20, le testeur 2 de la 0.37 : sa
    carte « Le village est à vous » attendait son choix, le temps ne
    s'arretait plus, et une troupe du vaincu a detruit la sienne la semaine
    d'apres) : tant que le vainqueur n'a pas choisi, les deux peuples ne se
    battent pas (battle._will_fight, guerre.attack_block)."""
    return any(p.event_id == "conquete" and {p.tribe_id, p.other} == {a, b} for p in getattr(state.events, "pending", ()))


def ai_choice(state, w: int, l: int) -> str:
    # Sa guerre etait pour les soumettre (ou soumettre leur pays) : il soumet.
    if guerre.goal_of(state, w, l) or guerre.goal_of(state, w, top_lord(state, l)):
        return "soumettre" if len(vassals_of(state, w)) < vassal_cap(state, w) else "piller"
    # Un chef aux abois veut du grain, pas des tributaires.
    if diplo.relation(state, w, l) < -60 or approach.of(state, w) == "affame":
        return "piller"
    return "soumettre" if has_chiefdom(state, w) else "piller"


def conquer(state, w: int, l: int, site_id: int, choice: str) -> str:
    """Soumettre (tributaire) ou piller le village pris."""
    site = state.sites.get(site_id)
    band = places.band_of(state, site) if site is not None else None
    if l not in state.tribes or w not in state.tribes:
        return ""
    if choice == "soumettre":
        # On ne sert qu'un suzerain : il quitte l'ancien, qui fait la treve
        # (le but de guerre est atteint, guerre.submit).
        guerre.submit(state, w, l, "conquete")
        gain_prestige(state, state.tribes[w], 5)
        return ""
    if band is None:
        return ""
    lost = villages.pillaged(state, band, state.story_rng)
    tribe = state.tribes[l]
    if getattr(tribe, "granary", 0.0) > 0:
        stolen = tribe.granary * 0.5
        tribe.granary -= stolen
        lord = state.tribes[w]
        lord.granary = getattr(lord, "granary", 0.0) + stolen
    name = places.name(site)
    _note(state, w, LogKind.COMBAT, f"{name} est pillé" + (f" ({lost} perdu)." if lost else "."), site.hex)
    _note(state, l, LogKind.COMBAT, f"Les {state.tribes[w].name} pillent {name}" + (f" : {lost} perdu." if lost else "."), site.hex)
    return lost


def protection_power(state, a: int, b: int) -> float:
    return diplo.power(state, a) / max(1.0, diplo.power(state, b))


def unrest(state, vassal: int, lord: int) -> float:
    """Ce qui pousse un tributaire a se revolter (0 a 100)."""
    u = 0.0
    rel = diplo.relation(state, vassal, lord)
    if rel < 0:
        u += -rel / 2.0
    ratio = protection_power(state, vassal, lord)
    if ratio > 0.8:
        u += 30.0 * min(2.0, ratio / 0.8)
    if state.tribes[lord].prestige < state.tribes[vassal].prestige:
        u += 10.0
    lord_near = any(
        b.tribe_id == lord and b.kind == "armee" and any(points.lieux(state.world, b, s) <= 12 for s in _villages(state, vassal))
        for b in state.bands.values()
    )
    if lord_near:
        u -= 20.0
    # Otages et serments.
    u *= tech.bonuses(state.tribes[lord]).vassal_unrest
    return max(0.0, min(100.0, u))


def _pay_vassal(state, vassal: int, lord: int) -> float:
    bands = _village_bands(state, vassal) or [b for b in state.bands.values() if b.tribe_id == vassal and b.population > 0]
    paid = 0.0
    for band in sorted(bands, key=lambda b: b.id):
        spare = band.stock - 6.0 * band.population
        if spare > 0:
            # Chef des chefs : un tribut plus lourd.
            take = spare * VASSAL_SHARE * tech.bonuses(state.tribes[lord]).vassal_tribute
            band.stock -= take
            paid += take
    if paid > 0:
        lord_t = state.tribes[lord]
        if has_chiefdom(state, lord):
            lord_t.granary = getattr(lord_t, "granary", 0.0) + paid
        else:
            mine = [b for b in state.bands.values() if b.tribe_id == lord and b.population > 0]
            if mine:
                t = max(mine, key=lambda b: (stock_max(b, state) - b.stock, -b.id))
                t.stock = min(stock_max(t, state), t.stock + paid)
    return paid


# --- le mois ---------------------------------------------------------------------------


def monthly(state) -> None:
    systems.drive(monthly_steps(state))


def monthly_steps(state):
    """monthly en morceaux (systems.run_steps) : un peuple a la fois
    (2026-12-02, l'an 48 : 22 ms d'une traite)."""
    split_extra_villages(state)
    for tid in sorted(state.tribes):
        yield
        tribe = state.tribes[tid]
        if not has_chiefdom(state, tid):
            continue
        _make_families(state, tribe)
        # Le grenier se gate un peu (moins avec son garde).
        if tribe.granary > 0 and not holder(state, tid, "grenier"):
            tribe.granary *= 1.0 - GRANARY_ROT
        # Il nourrit les villages qui vont manquer : au creux d'avant la
        # recolte (villages.food_low), pas seulement le jour de la recolte.
        for band in _village_bands(state, tid):
            site = places.site_of(state, band)
            if site is None or tribe.granary <= 0:
                continue
            weeks, margin = villages.food_low(state, site, band)
            if margin < RELIEF_WEEKS:
                # DE QUOI PASSER LE CREUX, DES QU'IL SE VOIT (2026-12-21 : quatre
                # semaines de vivres par mois, sans regarder ce qui manquait ; et
                # le Journal ne le disait qu'un mois sur trois, des semaines
                # apres) : ce qui manque, d'un coup, et ce qui s'en gatera d'ici
                # la ; dit au premier don.
                room = max(0.0, stock_max(band, state) - band.stock)
                lack = (RELIEF_WEEKS - margin) * band.population / sites.keep_rate(state, site) ** weeks
                give = min(tribe.granary, lack, room)
                if give > 1:
                    band.stock += give
                    tribe.granary -= give
                    flag = f"secours:{site.id}"
                    if flag not in tribe.flags:
                        _note(state, tid, LogKind.SURVIE, f"Le grenier du chef nourrit {places.name(site)} ({give:.0f} vivres).", site.hex)
                    tribe.flags[flag] = state.tick_count + RELIEF_TOLD
        # L'accaparement : du prestige.
        if tribe.levy_rate >= 20 and (state.tick_count // 4) % 2 == 0:
            gain_prestige(state, tribe, 1)
        # Les familles.
        for fam in tribe.families or []:
            f = fam["favour"]
            f += 2.0 if fam.get("charge") else -1.0
            rate = tribe.levy_rate
            if rate > 10:
                f -= (rate - 10) / 10.0 * (0.5 if fam.get("charge") == "grenier" else 1.0)
            elif rate < 10:
                f += 0.5
            if state.tick_count < getattr(tribe, "feast_until", -1):
                f += 1.0
            fam["favour"] = round(max(0.0, min(100.0, f)), 2)
        # Une famille furieuse peut partir avec les siens.
        for fam in list(tribe.families or []):
            if fam["favour"] >= 20:
                continue
            if situations._rand(state, "famille", tid, fam["id"]) < 0.04:
                _family_leaves(state, tribe, fam)
        if not is_human(state, tid):
            _ai(state, tribe)
    # Les tributaires paient ; ceux qui grondent se revoltent.
    for (a, b), pacts in sorted(getattr(state.diplo, "pacts", {}).items()):
        for p in list(pacts):
            if p.kind != "vassal":
                continue
            vassal = p.payer
            lord = b if a == vassal else a
            if vassal not in state.tribes or lord not in state.tribes:
                continue
            paid = _pay_vassal(state, vassal, lord)
            if paid and state.tick_count % 12 == 0:
                _note(state, lord, LogKind.POLITIQUE, f"Le tribut des {state.tribes[vassal].name} : {paid:.0f} vivres.")
            # Qui gronde : une crise du suzerain (situations.RevolteTributaires).


def overthrow(state, tid: int) -> None:
    """Une revolte ratee, dans un peuple d'un seul village : le chef est
    renverse. Un autre prend sa place ; le prelevement est aboli, la moitie
    du grenier revient au village ; le peuple perd du prestige."""
    tribe = state.tribes.get(tid)
    if tribe is None:
        return
    heart = chiefs.chief_band(state, tid)
    tribe.prestige = max(0, tribe.prestige - 15)
    tribe.levy_rate = 0
    give = tribe.granary / 2.0
    tribe.granary -= give
    bands = _village_bands(state, tid)
    if bands:
        bands[0].stock += give
    for fam in tribe.families or []:
        fam["favour"] = max(fam["favour"], 50.0)
    site = places.site_of(state, bands[0]) if bands else None
    _note(state, tid, LogKind.POLITIQUE, "La révolte l'emporte : le chef est renversé. Le nouveau chef abolit le prélèvement.", site.hex if site else None)
    if heart is not None and heart.leader is not None:
        chiefs.leader_dies(state, heart, "renversé par les siens")


def village_secedes(state, tid: int) -> int:
    """Une revolte ratee : le plus grand village qui n'est pas celui du chef
    fait secession, avec ses familles. Rend le peuple ne (0 : aucun)."""
    tribe = state.tribes.get(tid)
    cands = [b for b in _village_bands(state, tid) if not chiefs.is_chief_band(state, b)]
    if tribe is None or not cands:
        return 0
    band = max(cands, key=lambda b: (b.population, -b.id))
    site = places.site_of(state, band)
    new = chiefs.secede(state, band.id, independence=True)
    if not new or site is None:
        return 0
    site.tribe_id = band.tribe_id
    tribe.families = [f for f in tribe.families if f.get("village") != site.id]
    _note(state, tid, LogKind.POLITIQUE, f"{places.name(site)} fait sécession : ses familles ne reconnaissent plus votre chef.", site.hex)
    return new


def _family_leaves(state, tribe, fam) -> None:
    site = state.sites.get(fam.get("village", 0))
    band = places.band_of(state, site) if site is not None else None
    tribe.families = [f for f in tribe.families if f["id"] != fam["id"]]
    if band is None:
        return
    # Elle va vivre dans le pays (familles.py) : personne ne disparait.
    gone = familles.leave(state, band, max(1, round(band.population * 0.08)))
    _note(state, tribe.id, LogKind.POLITIQUE, f"La famille {fam['name']}, furieuse, quitte {places.name(site)} avec les siens ({francais.nombre(gone, 'personne')}).", site.hex)


def _ai(state, tribe) -> None:
    """L'IA : son prelevement selon son chef, ses charges aux familles qui
    ont le trait qui va avec."""
    chief = chiefs.chief_of(state, tribe.id)
    traits = chief.traits if chief is not None else ()
    want = 20 if "ambitieux" in traits else 0 if "genereux" in traits else 10
    if tribe.levy_rate != want:
        tribe.levy_rate = want
    fams = tribe.families or []
    free = set(CHARGES) - {f["charge"] for f in fams if f.get("charge")}
    for fam in sorted(fams, key=lambda f: f["id"]):
        if fam.get("charge"):
            continue
        match = next((c for c in sorted(free) if CHARGE_TRAIT[c] == fam["trait"]), None) or (sorted(free)[0] if free else None)
        if match:
            fam["charge"] = match
            free.discard(match)
    # Un chef protecteur donne la fete plus tot (approach.py).
    if tribe.granary > feast_cost(state, tribe.id) * 3 / approach.factor(state, tribe.id, "feast") and not feast_block(state, tribe.id):
        feast(state, tribe.id)


def _note(state, tid: int, kind, text: str, where=None) -> None:
    if tid in state.tribes and is_human(state, tid):
        note(state, kind, text, where, to=tid)


def lines(state, tid: int) -> list[str]:
    tribe = state.tribes.get(tid)
    if tribe is None:
        return []
    out = [f"Grenier du chef : {tribe.granary:.0f} vivres · prélèvement {tribe.levy_rate} %"]
    lord = overlord_of(state, tid)
    if lord:
        out.append(f"Tributaires des {state.tribes[lord].name}")
    vs = vassals_of(state, tid)
    if vs:
        out.append("Tributaires : " + ", ".join(state.tribes[v].name for v in vs if v in state.tribes))
    return out
