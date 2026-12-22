"""Qui sont les gens d'une bande : LES AGES (2026-12-21, les generations).

Chaque bande garde ses gens par AGE et par SEXE, en nombres entiers :
Band.males[a] et Band.females[a], ceux de a ans, donc nes la meme annee
(la case 0 : nes cette annee). Au nouvel an, tout le monde glisse d'une
case (new_year). Les ages sont REELS : une annee de jeu fait vieillir d'un
an, un enfant ne aujourd'hui est adulte dans quinze ans.

VIDE (deux listes vides) : la structure ordinaire d'un peuple qui grandit
doucement (ordinary), creee sans tirage. Band.population est TOUJOURS la
somme des ages. CE MODULE EST LA SEULE PORTE : personne d'autre n'ecrit
Band.population (tests/test_architecture.py ; units.py la redit apres les
pertes d'une troupe). Les listes ne se modifient jamais sur place (_put en
pose de neuves) : une copie de la bande (copy.copy, la prevision) reste
juste.

LES GESTES (personne ne change d'age ni de sexe en route) :
  grow       des naissances (la case 0)
  add        des gens qui arrivent : "hommes", "femmes", "enfants",
             "anciens", "familles" (de jeunes familles), "" (comme la bande)
  join       des gens dont on connait l'age reviennent (ce que leave a rendu)
  leave      des gens partent ; rend qui part ([hommes, femmes] par age)
  split      n personnes passent d'une bande a une autre, une part de chaque
             age, et leur part des blesses
  take_men   n hommes valides partent (la levee, la desertion) ; to : la
             bande ou la troupe qu'ils rejoignent, avec leur age
  mix        deux bandes n'en font qu'une
  kill       des morts (weights : la faim prend les faibles d'abord)
  kill_fighters, wound, lose_wounded  le combat
  die_at     un mort de cet age (un chef)
  vanish     plus personne ; settle : les ages ecrits (une troupe devient un
             clan) ; sized : une COPIE a n personnes (une prevision)

LE MOIS (monthly_steps) : on meurt en paix, selon son age (DEATHS : surtout
les petits et les anciens), au hasard de la partie (state.rng) ; les blesses
guerissent ou meurent. Les naissances viennent des femmes de 15 a 44 ans
(mothers ; la regle entiere : villages.births_due ; sim les fait).

LE COMPTE DE L'ANNEE : chaque geste se note sur la bande (Band.tally : nes,
morts, dont de faim, arrives, partis) ; sweep le range chaque mois dans le
peuple (Tribe.vital) ; year_of le rend pour la barre du haut.

LES CLASSES SE LISENT DANS LES AGES (counts) : enfants avant 15 ans, hommes
et femmes de 15 a 59, anciens a partir de 60. Ce qui en sort :
  - les COMBATTANTS : les hommes valides (fit_men) ; une troupe n'a que des
    hommes ;
  - les LEVABLES : une part des hommes valides seulement (LEVY_MAX) ; les
    enfants, les femmes, les anciens et les blesses ne partent pas ;
  - les BRAS (workers) : les adultes valides, pour les champs et les
    metiers (labor_pop : ACTIVE_NORM).

N'importe pas pygame.
"""

from __future__ import annotations

from bisect import bisect_right
from functools import lru_cache
from itertools import accumulate
from math import sumprod
from operator import add as _plus, mul as _times

from src.kora import francais
from src.kora import systems, units

# Famine progressive : part de la bande qui meurt par semaine = part de
# nourriture manquante x FAMINE_RATE (minimum 1 mort). Ici (et non dans sim)
# pour que la prevision des vivres (bands.forecast : "dead") compte les morts
# avec la meme regle (2026-12-09, tour 6).
FAMINE_RATE = 0.15


def famine_loss(population: int, missing_share: float) -> int:
    if population <= 0 or missing_share <= 0:
        return 0
    return min(population, max(1, round(population * missing_share * FAMINE_RATE)))


def lost_words(n: int, band=None) -> str:
    """CE QU'UNE FAIM PREDITE PREND : « 12 morts ou partis » (2026-12-22, joue :
    la bulle disait « 12 morts », et la moitie s'en va, sim.famine_leave) ; une
    troupe, elle, meurt : « 12 morts »."""
    if band is not None and band.kind == "armee":
        return francais.nombre(n, "mort")
    return francais.nombre(n, "mort ou parti", "morts ou partis")


CLASSES = ("enfants", "hommes", "femmes", "anciens")
NAMES = {"enfants": "Enfants", "hommes": "Hommes", "femmes": "Femmes", "anciens": "Anciens", "blesses": "Blessés"}
# Les bornes des classes ; la derniere case (99) garde les plus vieux.
ADULT = 15
ELDER = 60
AGES = 100
# Les meres : de 15 a 44 ans.
MOTHER_END = 45
MONTHS = 13

# LES NAISSANCES, par mere et par an (villages.births_due les multiplie par
# les savoirs et les freins). Se fixer : plus de naissances.
BIRTHS_NOMAD = 0.20
BIRTHS_VILLAGE = 0.24
# Moins de naissances s'il reste moins d'un homme pour deux femmes.
WIVES = 2.0
# 512 garcons pour 488 filles.
BOYS = 0.512

# LES MORTS EN PAIX : (avant cet age, la part qui meurt dans l'annee).
DEATHS = ((1, 0.20), (5, 0.045), (ADULT, 0.008), (MOTHER_END, 0.011), (ELDER, 0.028), (70, 0.07), (AGES, 0.16))
MILLION = 1_000_000
# Un nouveau-ne est tire six fois en moyenne avant le nouvel an ou il prend
# un an (ne au mois m, il l'est de m + 1 a 13) : son risque du mois est fait
# pour qu'un sur cinq meure avant.
INFANT_DRAWS = 6.0

# Une part des hommes valides seulement peut partir en guerre (les autres
# chassent, gardent, travaillent). 0,5 et non plus 0,7 (2026-12-21) : la part
# des hommes est de 27 %, elle etait de 18 % dans une vraie partie (des
# classes ou les enfants s'entassaient) ; une levee garde la meme taille, 13 %
# des gens. Les jeunes partent d'abord (LEVY_YOUNG contre 1 des 45 ans).
LEVY_MAX = 0.5
LEVY_YOUNG = 3
# LES BRAS (labor_pop, les champs) : ce que l'on demande d'adultes pour une
# population donnee. 0,75 et non plus 0,56 (2026-12-21) : les adultes sont 53 %
# des gens, ils etaient 39 % dans une vraie partie ; a gens egaux, un village
# garde les memes recoltes et autant de metiers (la terre, elle, se recale
# dans le morceau suivant).
ACTIVE_NORM = 0.75
# Chaque mois, les blesses guerissent (HEAL) ou meurent (WOUND_DEATH).
HEAL = 0.3
WOUND_DEATH = 0.04
# La faim tue d'abord les plus faibles.
FAMINE_WEIGHTS = {"enfants": 1.4, "hommes": 0.7, "femmes": 0.8, "anciens": 1.8}
# Une poursuite rattrape aussi les familles (battle).
FAMILIES = {"enfants": 1.0, "femmes": 1.0, "anciens": 1.0}

# Ceux qui arrivent (add) : leurs ages (de, avant).
ARRIVALS = {"enfants": (0, ADULT), "hommes": (18, 40), "femmes": (16, 38), "anciens": (ELDER, 72)}
# Une jeune famille : un homme, une femme, deux enfants.
FAMILY = ("hommes", "femmes", "enfants", "enfants")


# --- la vie et la mort, par age --------------------------------------------------


def yearly_risk(age: int) -> float:
    """La part de ceux de cet age qui meurt dans l'annee, en paix (les chefs
    aussi : chiefs._death_risk)."""
    return next((q for top, q in DEATHS if age < top), DEATHS[-1][1])


# Le risque du mois, par age, en millioniemes (des entiers : le meme compte
# sur toutes les machines).
RISK = tuple(
    round(MILLION * (1.0 - (1.0 - yearly_risk(a)) ** (1.0 / (INFANT_DRAWS if a == 0 else MONTHS)))) for a in range(AGES)
)
# La structure ordinaire : un peuple qui grandit de 1,8 % par an (BIRTHS_NOMAD
# et un peu d'aide), au premier jour de l'an : personne encore dans la case 0.
ORDINARY_GROWTH = 1.018


def _pyramid() -> tuple:
    out, alive = [], 1.0
    for a in range(AGES):
        out.append(round(MILLION * (0.0 if a == 0 else alive)))
        alive *= (1.0 - yearly_risk(a)) / ORDINARY_GROWTH
    return tuple(out)


PYRAMID = _pyramid()


def _even(cells, n: int) -> list[int]:
    """n personnes prises au meme pas dans toutes les cases : une part de
    chaque age (sans tirage ; n plus grand que la foule : la meme forme, en
    plus grand). Jamais plus que la case tant que n tient dans la foule."""
    total = sum(cells)
    out, seen, done = [], 0, 0
    for c in cells:
        seen += c
        upto = (2 * n * seen + total) // (2 * total)
        out.append(upto - done)
        done = upto
    return out


def _pick(cells, n: int, phase: int, weights=None) -> list[int]:
    """n personnes tirees dans les cases (weights : le poids de chacun, par
    case) : un rang de depart (`phase`), puis au meme pas ; chacun a sa
    chance, et une case ne perd jamais plus qu'elle n'a (le reste se tire de
    nouveau)."""
    left = list(cells)
    out = [0] * len(left)
    while n > 0:
        upto = list(accumulate(left if weights is None else map(_times, left, weights)))
        total = upto[-1] if upto else 0
        if total <= 0:
            if weights is None:
                break
            weights = None
            continue
        rank, more = phase % total, 0
        for _ in range(n):
            i = bisect_right(upto, rank // n)
            rank += total
            if left[i]:
                left[i] -= 1
                out[i] += 1
            else:
                more += 1
        n = more
    return out


@lru_cache(maxsize=512)
def ordinary(n: int) -> tuple:
    """n personnes de la structure ordinaire : (hommes, femmes) par age, a
    LIRE. La meme pour le meme nombre : creee sans tirage."""
    if n <= 0:
        return (), ()
    men = (n * 512 + 500) // 1000
    return tuple(_even(PYRAMID, men)), tuple(_even(PYRAMID, n - men))


@lru_cache(maxsize=256)
def _troop(n: int) -> tuple:
    """Une troupe dont on ne sait rien (vieille partie, essai) : des hommes
    de 18 a 40 ans."""
    lo, hi = ARRIVALS["hommes"]
    return tuple([0] * lo + _even([1] * (hi - lo), n)), ()


def _sized(males, females, n: int) -> tuple:
    size = max(len(males), len(females))
    got = _even(_padded(males, size) + _padded(females, size), n)
    return got[:size], got[size:]


def _padded(cells, size: int) -> list[int]:
    return list(cells) + [0] * (size - len(cells))


def people(band) -> tuple:
    """(hommes, femmes) de la bande par age, a LIRE seulement (jamais ecrit
    ici : l'ecran lit aussi). Vide : la structure ordinaire. Un essai qui pose
    Band.population a la main : la meme forme, a ce nombre."""
    males, females = band.males, band.females
    n = band.population
    have = sum(males) + sum(females)
    if have == n:
        return males, females
    if n <= 0:
        return (), ()
    if have <= 0:
        return _troop(n) if band.kind == "armee" else ordinary(n)
    return _sized(males, females, n)


def _put(band, males, females) -> None:
    """LES GENS DE LA BANDE, ecrits : deux listes neuves, sans les cases
    vides du bout ; Band.population, leur somme. La seule ecriture."""
    males, females = list(males), list(females)
    for cells in (males, females):
        while cells and not cells[-1]:
            cells.pop()
    band.males, band.females = males, females
    band.population = sum(males) + sum(females)
    band.wounded = max(0, min(band.wounded, band.population))


def _dice(band, males, females) -> int:
    """Un nombre tire des gens eux-memes (qui ils sont, combien, dans quelle
    bande) : qui part, qui meurt, sans parti pris. Aucun etat de plus a
    sauver, le meme sur toutes les machines (des entiers)."""
    x = band.id * 0x9E3779B97F4A7C15 + sumprod(males, _SALT[:len(males)]) + sumprod(females, _SALT[AGES:AGES + len(females)])
    x &= 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    x = ((x ^ (x >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return x ^ (x >> 31)


# Des poids de 20 bits : leur somme reste un petit entier, vite faite.
_SALT = tuple((((a + 1) * 0xD6E8FEB86659FD93 >> 24) & 0xFFFFF) | 1 for a in range(2 * AGES))


@lru_cache(maxsize=64)
def _weights(who: tuple) -> tuple:
    """Le poids de chaque age, hommes puis femmes, d'apres des classes
    (("enfants", 1.4), ...) : en dixiemes."""
    w = dict(who)
    kids, elders = round(10 * w.get("enfants", 0)), round(10 * w.get("anciens", 0))
    return tuple(
        kids if a < ADULT else elders if a >= ELDER else round(10 * w.get(sex, 0)) for sex in ("hommes", "femmes") for a in range(AGES)
    )


_MEN = tuple(int(ADULT <= a < ELDER) for a in range(AGES)) + (0,) * AGES
_LEVY = tuple((LEVY_YOUNG if a < MOTHER_END else 1) if ADULT <= a < ELDER else 0 for a in range(AGES)) + (0,) * AGES
# Pour _out : une part de chaque age, sans hasard.
_EVEN = object()


def _out(band, n: int, weights=None, phase: int | None = None, exposed: bool = False) -> list:
    """n personnes quittent la bande : rend [hommes, femmes], par age. Une
    troupe : ses compagnies suivent (exposed : les exposees d'abord)."""
    males, females = people(band)
    size = max(len(males), len(females))
    cells = _padded(males, size) + _padded(females, size)
    if weights is _EVEN:
        took = _even(cells, n)
    else:
        by = None if weights is None else weights[:size] + weights[AGES:AGES + size]
        took = _pick(cells, n, _dice(band, males, females) if phase is None else phase, by)
    if exposed and band.kind == "armee" and band.units:
        units.remove(band, n)
    rest = [c - t for c, t in zip(cells, took)]
    _put(band, rest[:size], rest[size:])
    if band.kind == "armee" and band.units:
        units.normalize(band)
    return [took[:size], took[size:]]


def _in(band, males, females) -> None:
    """Ces gens entrent dans la bande, avec leur age."""
    mine, hers = people(band)
    _put(band, together(mine, males), together(hers, females))


# --- le compte de l'annee ---------------------------------------------------------

# Band.tally, Tribe.tally ; Tribe.vital : [semaine, ces nombres]. Les cinq
# premiers font le total ; les autres disent DE QUOI l'on est mort (dans
# DEAD) et QUI est parti (dans LEFT) : la fievre, le combat, l'accident ; les
# clans entiers, et leurs gens (2026-12-21, le testeur : « 178 partis », sans
# qu'on sache que six clans avaient fonde leur peuple) ; et LES MORTS EN PAIX,
# PAR AGE : les enfants, les adultes, les anciens (le deuxieme testeur : « 11
# de leur belle mort » melangeait les nouveau-nes et les vieux ; il a cru que
# personne ne mourait petit). Une ligne d'avant, plus courte, se lit avec des
# zeros ; ce qu'elle ne disait pas reste « autres ».
BORN, DEAD, STARVED, CAME, LEFT, SICK, FOUGHT, MISHAP, CLANS, CLAN_GENS, YOUNG, ILL, OLD = range(13)
COUNTS = 13
YEAR = 52


def _row(raw) -> list:
    """Un compte a sa taille (COUNTS)."""
    row = list(raw or ())
    return row + [0] * (COUNTS - len(row))


def _tell(band, what: int, n: int) -> None:
    if n > 0:
        row = _row(band.tally)
        row[what] += n
        band.tally = row


def _tell_ages(band, gone) -> None:
    """Des morts en paix (gone : [hommes, femmes] par age, ce que rend _out) :
    combien d'enfants, d'adultes, d'anciens."""
    for what, lo, hi in ((YOUNG, 0, ADULT), (ILL, ADULT, ELDER), (OLD, ELDER, AGES)):
        _tell(band, what, sum(sum(cells[lo:hi]) for cells in gone))


def _merged(a, b) -> list:
    return list(map(_plus, _row(a), _row(b))) if a or b else []


def change_people(state, band, tid: int) -> None:
    """UN CLAN ENTIER CHANGE DE PEUPLE (il fonde le sien, il en rejoint un
    autre) : partis d'un cote (un clan, et non des familles), arrives de
    l'autre ; son compte ouvert reste a l'ancien. LA SEULE PORTE : hors d'ici,
    personne n'ecrit Band.tribe_id d'un clan qui existe."""
    old, new = state.tribes.get(band.tribe_id), state.tribes.get(tid)
    n = band.population + camped(band)
    if old is not None:
        row = _merged(old.tally, band.tally) or _row(())
        for what, more in ((LEFT, n), (CLANS, 1), (CLAN_GENS, n)):
            row[what] += more
        old.tally = row
    if new is not None:
        row = _row(new.tally)
        row[CAME] += n
        new.tally = row
    band.tally = []
    band.tribe_id = tid
    # Il commence aujourd'hui dans ce peuple (chiefs.apart_since).
    band.apart = state.tick_count


def bury(state, band) -> None:
    """Une bande disparait : son compte passe a son peuple."""
    tribe = state.tribes.get(band.tribe_id)
    if tribe is not None:
        tribe.tally = _merged(tribe.tally, band.tally)
    band.tally = []


def _open(state, tribe, bands) -> list:
    """Le compte ouvert (depuis le dernier mois range) : ce que les bandes
    ont note, et ce qui aurait change sans elles : le total tombe toujours
    juste."""
    row = _row(tribe.tally)
    pop = 0
    for band in bands:
        # Ceux qui campent au loin (camp_out) sont toujours des siens.
        pop += band.population + camped(band)
        if band.tally:
            row = _merged(row, band.tally)
    if tribe.counted >= 0:
        other = pop - tribe.counted - (row[BORN] - row[DEAD] + row[CAME] - row[LEFT])
        row[CAME if other > 0 else LEFT] += abs(other)
    return row


def sweep(state) -> None:
    """Le mois se range : le compte des bandes passe dans celui du peuple
    (Tribe.vital, une ligne par mois, gardee un an)."""
    mine: dict = {}
    for band in state.bands.values():
        mine.setdefault(band.tribe_id, []).append(band)
    tick = state.tick_count
    for tid, tribe in state.tribes.items():
        bands = mine.get(tid)
        if not bands:
            tribe.tally, tribe.counted = [], -1
            continue
        tribe.vital = [r for r in tribe.vital if tick - r[0] < YEAR] + [[tick, *_open(state, tribe, bands)]]
        tribe.counted = sum(b.population + camped(b) for b in bands)
        tribe.tally = []
    for band in state.bands.values():
        if band.tally:
            band.tally = []


def year_row(state, tid: int) -> list:
    """Le compte entier de ce peuple depuis un an (BORN... CLAN_GENS)."""
    tribe = state.tribes[tid]
    out = _open(state, tribe, [b for b in state.bands.values() if b.tribe_id == tid])
    for row in tribe.vital:
        if state.tick_count - row[0] < YEAR:
            out = _merged(out, row[1:])
    return out


def year_of(state, tid: int) -> tuple:
    """(nes, morts, dont morts de faim, arrives, partis) de ce peuple depuis
    un an. nes - morts + arrives - partis : ce que le peuple a gagne."""
    return tuple(year_row(state, tid)[:5])


def year_months(state, tid: int) -> int:
    """Les mois que ce compte couvre : 12 ou plus, un an (une partie qui
    commence, ou venue d'une version sans compte : moins)."""
    return sum(state.tick_count - row[0] < YEAR for row in state.tribes[tid].vital)


# De quoi l'on meurt, en mots, dans l'ordre ou cela se dit ; et combien de
# causes au plus (year_line).
CAUSES = (
    (STARVED, "de faim"), (SICK, "de fièvre"), (FOUGHT, "au combat"), (MISHAP, "par accident"),
    (YOUNG, "enfants"), (ILL, "de maladie"), (OLD, "de vieillesse"),
)
CAUSES_SAID = 4


def death_causes(row) -> list[tuple[int, str]]:
    """[(combien, "de faim")] : les morts d'un compte (year_row), par cause ;
    leur somme est le nombre des morts, toujours. CAUSES_SAID au plus : les plus
    lourdes, et le reste en « autres » ; ceux dont le compte ne dit rien (une
    vieille partie) y sont aussi."""
    row = _row(row)
    known = [(row[k], word) for k, word in CAUSES if row[k] > 0]
    rest = row[DEAD] - sum(n for n, _w in known)
    if len(known) + (rest > 0) > CAUSES_SAID:
        # La faim reste, meme petite : elle se combat.
        kept = sorted(known, key=lambda it: (it[1] != "de faim", -it[0]))[: CAUSES_SAID - 1]
        rest += sum(n for n, w in known if (n, w) not in kept)
        known = [it for it in known if it in kept]
    if rest > 0:
        known.append((rest, "autre" if rest == 1 else "autres"))
    return [(n, "enfant" if (n, w) == (1, "enfants") else w) for n, w in known]


def year_line(row, nobody: str = "") -> str:
    """ "14 nés, 9 morts (2 de faim, 5 enfants, 2 de vieillesse), 4 arrivés" ;
    "" : rien n'a bouge. Les morts, par cause (death_causes) ; un clan entier qui
    part se dit a part des familles. nobody : pourquoi personne n'arrive
    (familles.none_come), dit seulement alors."""
    row = _row(row)
    dead, left = row[DEAD], row[LEFT] - row[CLAN_GENS]
    why = death_causes(row)
    parts = []
    if row[BORN]:
        parts.append(francais.nombre(row[BORN], "né"))
    if dead:
        alone = why[0][1] if len(why) == 1 else ""
        if alone.startswith("enfant"):
            parts.append(f"{francais.nombre(dead, 'enfant')} mort{'s' if dead > 1 else ''}")
        elif alone:
            parts.append(francais.nombre(dead, "mort") + ("" if alone.startswith("autre") else f" {alone}"))
        else:
            parts.append(francais.nombre(dead, "mort") + " (" + ", ".join(f"{n} {w}" for n, w in why) + ")")
    if row[CAME]:
        parts.append(francais.nombre(row[CAME], "arrivé"))
    elif nobody:
        parts.append(f"aucune famille n'arrive ({nobody})")
    if left > 0:
        parts.append(francais.nombre(left, "parti"))
    if row[CLANS]:
        parts.append(f"{francais.nombre(row[CLANS], 'clan')} parti{'s' if row[CLANS] > 1 else ''} ({row[CLAN_GENS]} personnes)")
    return ", ".join(parts)


# --- ceux qui campent au loin -------------------------------------------------------


def camp_out(band, n: int, until: int) -> int:
    """n personnes du village vont vivre au loin jusqu'a cette semaine (la
    fievre : villages) : elles n'y sont plus, mais elles sont toujours des
    siens (ni parties, ni arrivees au retour). Rend combien."""
    n = max(0, min(n, band.population - 1))
    if n <= 0:
        return 0
    gone = _out(band, n, _EVEN if n >= len(FAMILY) else None)
    mine = band.away or [[], []]
    band.away = [together(a, b) for a, b in zip(mine, gone)]
    band.away_until = until
    return n


def camped(band) -> int:
    """Combien campent au loin."""
    return size(band.away) if band.away else 0


def camp_lost(band) -> int:
    """Leur village n'est plus : ils quittent ce peuple. Rend combien."""
    n = camped(band)
    band.away, band.away_until = [], 0
    _tell(band, LEFT, n)
    return n


def camp_back(band) -> int:
    """Ils reviennent, les memes. Rend combien."""
    n = camped(band)
    if n:
        _in(band, *band.away)
    band.away, band.away_until = [], 0
    return n


# --- lire les gens ----------------------------------------------------------------


def _read(band) -> tuple:
    """Les ages de la bande, lus une fois : (enfants, hommes, femmes, anciens,
    femmes de moins de MOTHER_END ans, le risque du mois en millioniemes, ceux
    nes cette annee). Garde sur la bande, hors de l'etat sauve, tant que ses
    listes sont LES MEMES (elles ne se modifient jamais sur place) : les
    previsions le demandent des centaines de fois par semaine."""
    males, females, n = band.males, band.females, band.population
    seen = band.__dict__.get("_ages_lus")
    if seen is not None and seen[0] is males and seen[1] is females and seen[2] == n and seen[3] == band.kind:
        return seen[4]
    m, f = people(band)
    kids = sum(m[:ADULT]) + sum(f[:ADULT])
    men, women = sum(m[ADULT:ELDER]), sum(f[ADULT:ELDER])
    out = (
        kids, men, women, max(0, n) - kids - men - women, sum(f[ADULT:MOTHER_END]),
        sumprod(m, RISK[:len(m)]) + sumprod(f, RISK[:len(f)]), sum(m[:1]) + sum(f[:1]),
    )
    band.__dict__["_ages_lus"] = (males, females, n, band.kind, out)
    return out


def _classes(band) -> tuple:
    """(enfants, hommes, femmes, anciens). Une troupe : tous des hommes."""
    if band.kind == "armee":
        return 0, max(0, band.population), 0, 0
    return _read(band)[:4]


def counts(band) -> dict:
    """Les gens de la bande par classe (leur somme = population), et les
    blesses (parmi les adultes)."""
    out = dict(zip(CLASSES, _classes(band)))
    out["blesses"] = min(max(0, band.wounded), out["hommes"] + out["femmes"])
    return out


def shares(band) -> dict:
    """La part de chaque classe."""
    n = max(1, band.population)
    return {c: k / n for c, k in zip(CLASSES, _classes(band)) if k}


def fit_men(band) -> int:
    _kids, men, _women, _elders = _classes(band)
    return max(0, men - max(0, band.wounded))


def fit_women(band) -> int:
    # Les blesses sont d'abord des hommes.
    _kids, men, women, _elders = _classes(band)
    return max(0, women - max(0, band.wounded - men))


def men_force(band) -> float:
    """Les hommes valides (calculs de force)."""
    return float(fit_men(band))


def women_force(band) -> float:
    return float(fit_women(band))


def workers(band) -> int:
    """Les adultes valides : les bras des champs, de la chasse, des metiers."""
    _kids, men, women, _elders = _classes(band)
    return max(0, men + women - max(0, band.wounded))


def labor_pop(band) -> float:
    """Les bras, comptes comme une population (ACTIVE_NORM)."""
    if band.kind == "armee":
        return float(workers(band))
    return workers(band) / ACTIVE_NORM


def levable(band) -> int:
    """Les hommes qui peuvent partir en guerre (une part des valides)."""
    if band.kind == "armee":
        return 0
    return int(fit_men(band) * LEVY_MAX)


def mothers(band) -> float:
    """Les femmes de 15 a 44 ans, comptees pour moins s'il reste moins d'un
    homme pour deux femmes (aucun homme, aucune naissance). Une troupe : 0."""
    if band.kind == "armee" or band.population <= 0:
        return 0.0
    _kids, men, women, _elders, young, _risk, _new = _read(band)
    return young * min(1.0, WIVES * men / women) if young else 0.0


def month_drift(band, yearly: float) -> float:
    """La part de gens que la bande gagne par mois, a `yearly` naissances par
    mere et par an, moins les morts en paix (le creux du grenier)."""
    if band.kind == "armee" or band.population <= 0:
        return 0.0
    _kids, men, women, _elders, young, risk, _new = _read(band)
    born = young * min(1.0, WIVES * men / women) * yearly / MONTHS if young else 0.0
    return (born - risk / MILLION) / band.population


def deaths_due(band, infants: bool = True) -> float:
    """Les morts en paix attendus ce mois-ci : la regle que monthly_steps
    applique et que les previsions lisent (villages.month_drift). infants
    False : sans ceux nes cette annee."""
    *_classes, risk, new = _read(band)
    return (risk if infants else risk - new * RISK[0]) / MILLION


def ordinary_rates() -> tuple[float, float]:
    """D'ordinaire (PYRAMID), pour une personne : (les meres, les morts en paix
    d'un mois) : a quoi l'ecran compare un village (villages.growth_causes)."""
    everyone = sum(PYRAMID)
    return (
        (1.0 - BOYS) * sum(PYRAMID[ADULT:MOTHER_END]) / everyone,
        sum(n * r for n, r in zip(PYRAMID, RISK)) / everyone / MILLION,
    )


# --- les gestes -------------------------------------------------------------------


def grow(band, n: int, who: str = "enfants", boys: int | None = None) -> None:
    """n naissances (boys : combien de garcons ; sinon la moitie, a peu
    pres). Une autre classe : des gens qui arrivent (add)."""
    if who != "enfants":
        add(band, n, who)
        return
    if n <= 0:
        return
    if boys is None:
        boys = (n * 512 + _dice(band, *people(band)) % 1000) // 1000
    _in(band, [boys], [n - boys])
    _tell(band, BORN, n)


def add(band, n: int, who: str = "hommes", wounded: int = 0) -> None:
    """Des gens qui arrivent (et leurs blesses) : "hommes" (de 18 a 39 ans),
    "femmes" (de 16 a 37), "enfants", "anciens" ; "familles" : de jeunes
    familles ; "" : comme les gens de la bande."""
    if n <= 0:
        return
    mine = people(band)
    if not who:
        males, females = _sized(*mine, n) if band.population > 0 else ordinary(n)
    else:
        males, females = [0] * AGES, [0] * AGES
        dice = _dice(band, *mine)
        for k in range(n):
            cls = FAMILY[k % len(FAMILY)] if who == "familles" else who
            lo, hi = ARRIVALS[cls]
            # Des ages bien repartis (le pas du nombre d'or, en entiers).
            age = lo + ((((dice + k * 2654435769) & 0xFFFFFFFF) * (hi - lo)) >> 32)
            boy = cls == "hommes" or (cls != "femmes" and ((dice >> 32) + k) % 2 == 0)
            (males if boy else females)[age] += 1
    _in(band, males, females)
    band.wounded += min(max(0, wounded), n)
    _tell(band, CAME, n)


def together(a, b) -> list[int]:
    """Deux foules comptees par age, en une."""
    n = max(len(a), len(b))
    return list(map(_plus, _padded(a, n), _padded(b, n)))


def size(gens) -> int:
    """Combien ils sont ([hommes, femmes] par age : ce que rend leave)."""
    return sum(gens[0]) + sum(gens[1])


def leave(band, n: int, weights: dict | None = None) -> list:
    """n personnes partent (une part de chaque age ; weights : des classes
    plutot que d'autres). Rend QUI part : [hommes, femmes] par age, de quoi
    les rendre a une autre bande (join) ou les garder ailleurs (du JSON)."""
    n = max(0, min(n, band.population))
    if n <= 0:
        return [[], []]
    # Une part de chaque age ; une a trois personnes, au hasard : les memes
    # ages partiraient toujours.
    gone = _out(band, n, _weights(tuple(sorted(weights.items()))) if weights else _EVEN if n >= len(FAMILY) else None)
    _tell(band, LEFT, n)
    return gone


def join(band, gens, wounded: int = 0) -> int:
    """Des gens dont on connait l'age rejoignent la bande (leave)."""
    n = size(gens)
    if n > 0:
        _in(band, gens[0], gens[1])
        band.wounded += min(max(0, wounded), n)
        _tell(band, CAME, n)
    return n


def split(band, new, n: int) -> int:
    """n personnes passent de `band` a `new`, une part de chaque age, avec
    leur part des blesses. Rend combien. D'un peuple a un autre : partis d'un
    cote, arrives de l'autre."""
    before = band.population
    n = max(0, min(n, before))
    if n <= 0:
        return 0
    hurt = max(0, band.wounded)
    moved = min(n, int(round(hurt * n / before)))
    gone = _out(band, n, _EVEN)
    _in(new, *gone)
    new.wounded = max(0, new.wounded) + moved
    band.wounded = min(hurt - moved, band.population)
    _crossed(band, new, n)
    return n


def _crossed(band, new, n: int) -> None:
    if new.tribe_id != band.tribe_id:
        _tell(band, LEFT, n)
        _tell(new, CAME, n)


def take_men(band, n: int, to=None) -> int:
    """n hommes valides quittent la bande (la levee : les jeunes d'abord ;
    une troupe : des deserteurs) et rejoignent `to` avec leur age. Rend
    combien. Les compagnies de la troupe qui les recoit : a l'appelant
    (units.attach, avant)."""
    n = max(0, min(n, fit_men(band)))
    if n <= 0:
        return 0
    gone = _out(band, n, None if band.kind == "armee" else _LEVY)
    if to is None:
        _tell(band, LEFT, n)
    else:
        _in(to, *gone)
        _crossed(band, to, n)
    return n


def mix(keep, gone) -> None:
    """Les gens de `gone` et leurs blesses entrent dans `keep` (le nombre
    compris) ; `gone` garde les siens : l'appelant l'enleve (ou vanish)."""
    n = gone.population
    if n > 0:
        _in(keep, *people(gone))
        keep.wounded = max(0, keep.wounded) + max(0, gone.wounded)
        _crossed(gone, keep, n)
    if keep.tribe_id == gone.tribe_id:
        keep.tally, gone.tally = _merged(keep.tally, gone.tally), []
    if gone.away:
        mine = keep.away or [[], []]
        keep.away = [together(a, b) for a, b in zip(mine, gone.away)]
        keep.away_until, gone.away = max(keep.away_until, gone.away_until), []


def vanish(band) -> None:
    """Plus personne : la bande n'est plus (sim.remove_dead_bands l'enleve)."""
    _put(band, (), ())


def settle(band) -> None:
    """Les ages de la bande ecrits, s'ils etaient sous-entendus : a appeler
    AVANT de changer son genre (une troupe d'hommes ne devient pas un clan
    avec des enfants)."""
    _put(band, *people(band))


def sized(band, n: int):
    """UNE COPIE de bande (une prevision, un conseil : jamais une bande du
    jeu) a n personnes, de la meme forme ; la rend."""
    males, females = people(band)
    _put(band, *(_sized(males, females, max(0, n)) if band.population > 0 else ordinary(n)))
    return band


def kill(band, n: int, weights: dict | None = None, why: int | None = None) -> int:
    """n morts, au hasard des gens ; weights : le poids de chaque classe (la
    faim : les faibles d'abord) ; why : de quoi (SICK, FOUGHT, MISHAP,
    STARVED ; la famine de la semaine se dit par record_famine). Rend le
    nombre de morts."""
    n = max(0, min(n, band.population))
    if n <= 0:
        return 0
    _out(band, n, _weights(tuple(sorted(weights.items()))) if weights and band.kind != "armee" else None)
    _tell(band, DEAD, n)
    if why is not None:
        _tell(band, why, n)
    return n


# Les morts de faim d'une bande, gardes un an (Band.famine_dead) : la fiche
# de la bande les dit (chiefs.band_lines_extra), le journal aussi.
FAMINE_MEMORY = 52


def record_famine(band, tick: int, n: int, gone: int = 0) -> None:
    """n morts de faim cette semaine, et `gone` partis chercher a manger
    (sim.collect_food_steps)."""
    if n <= 0 and gone <= 0:
        return
    rows = [r for r in band.famine_dead if tick - r[0] < FAMINE_MEMORY]
    if not rows or rows[-1][0] != tick:
        rows.append([tick, 0])
    rows[-1][1] += n
    if gone > 0:
        rows[-1][2:] = [famine_left(rows[-1]) + gone]
    band.famine_dead = rows
    _tell(band, STARVED, n)


def famine_left(row) -> int:
    """Les partis d'une semaine de faim (Band.famine_dead : [semaine, morts],
    et les partis s'il y en a)."""
    return row[2] if len(row) > 2 else 0


def famine_gone(band, tick: int) -> int:
    """Partis chercher a manger depuis un an."""
    return sum(famine_left(r) for r in band.famine_dead if tick - r[0] < FAMINE_MEMORY)


def famine_dead(band, tick: int) -> tuple[int, int]:
    """(morts de faim depuis un an, semaines depuis la derniere famine)."""
    rows = [r for r in band.famine_dead if tick - r[0] < FAMINE_MEMORY]
    if not rows:
        return 0, 0
    return sum(r[1] for r in rows), tick - rows[-1][0]


def famine_line(band, tick: int) -> str:
    """LES MORTS DE FAIM, LES DERNIERS D'ABORD (2026-12-12, tour 8 ter, le
    testeur A : « 15 morts depuis un an » pour un clan de 15 dont le premier
    mort de l'hiver venait de tomber ; on lisait le nombre de la bande) :
    "Faim : 1 mort cette semaine, 15 en un an" ; "Faim : 3 morts il y a 4
    sem." (tous la meme semaine ; court : la ligne de la fiche la prend a la
    suite de ce qui vient) ; "" s'il n'y en a pas eu."""
    dead, _ago = famine_dead(band, tick)
    if dead <= 0:
        return ""
    # Les derniers MORTS : une semaine ou l'on est seulement parti n'en est pas.
    rows = [r for r in band.famine_dead if tick - r[0] < FAMINE_MEMORY and r[1] > 0]
    ago = tick - rows[-1][0]
    when = "cette semaine" if ago == 0 else f"il y a {ago} sem."
    last = sum(r[1] for r in rows if r[0] == rows[-1][0])
    gone = famine_gone(band, tick)
    left = f", {francais.nombre(gone, 'parti')}" if gone else ""
    if last >= dead:
        return f"Faim : {francais.nombre(dead, 'mort')}{left} {when}"
    return f"Faim : {francais.nombre(last, 'mort')} {when}, {dead} en un an{left}"


def kill_fighters(band, n: int, why: int = FOUGHT) -> int:
    """Morts au combat : des hommes valides (une troupe : ses guerriers, les
    compagnies exposees d'abord). why : ou a la chasse, en route (MISHAP)."""
    n = max(0, min(n, fit_men(band)))
    if n <= 0:
        return 0
    _out(band, n, None if band.kind == "armee" else _MEN, exposed=True)
    _tell(band, DEAD, n)
    _tell(band, why, n)
    return n


def wound(band, n: int) -> int:
    """Des combattants blesses : ils ne se battent plus, ne travaillent plus,
    jusqu'a guerir."""
    n = max(0, min(n, fit_men(band)))
    band.wounded += n
    return n


def lose_wounded(band, n: int) -> int:
    """n blesses meurent (ou restent sur le terrain) : des hommes d'abord.
    Rend leur nombre."""
    n = max(0, min(n, band.wounded, band.population))
    if n <= 0:
        return 0
    hurt = band.wounded - n
    _out(band, n, None if band.kind == "armee" else _MEN, exposed=True)
    band.wounded = min(hurt, band.population)
    _tell(band, DEAD, n)
    _tell(band, FOUGHT, n)
    return n


def die_at(band, age: int) -> int:
    """Une personne de cet age meurt (un chef : chiefs._deaths) ; personne de
    cet age : le plus proche. La derniere personne d'une bande ne meurt pas
    ainsi. Rend 1, ou 0."""
    if band.population <= 1:
        return 0
    males, females = people(band)
    there = [a for a in range(max(len(males), len(females))) if (a < len(males) and males[a]) or (a < len(females) and females[a])]
    near = min(there, key=lambda a: (abs(a - age), a))
    _tell_ages(band, _out(band, 1, tuple(int(a % AGES == near) for a in range(2 * AGES))))
    _tell(band, DEAD, 1)
    return 1


# --- l'annee et le mois -----------------------------------------------------------


def new_year(state) -> None:
    """LE NOUVEL AN : chacun prend un an (toutes les cases glissent)."""
    for band in state.bands.values():
        if band.males or band.females:
            _put(band, _older(band.males), _older(band.females))
        if band.away:
            band.away = [_older(cells) for cells in band.away]


def _older(cells) -> list:
    if len(cells) < AGES:
        return [0, *cells]
    return [0, *cells[: AGES - 2], cells[AGES - 2] + cells[AGES - 1]]


def monthly(state) -> None:
    """Les morts en paix ; les blesses guerissent ou meurent."""
    systems.drive(monthly_steps(state))


def monthly_steps(state):
    """monthly en morceaux (sim._week_steps) : une bande a la fois."""
    rng = state.rng
    for band in sorted(state.bands.values(), key=lambda b: b.id):
        yield
        if band.population <= 0:
            continue
        hurt = min(band.wounded, band.population)
        if hurt:
            dead = int(round(hurt * WOUND_DEATH))
            healed = max(1, int(round(hurt * HEAL)))
            lose_wounded(band, dead)
            band.wounded = max(0, min(band.wounded - healed, band.population))
        # ON MEURT EN PAIX, selon son age : le nombre attendu, sa fraction au
        # hasard (la partie en tire un nombre par bande), puis qui.
        risk = _read(band)[5]
        dead = (risk + rng.randrange(MILLION)) // MILLION
        if dead:
            _tell_ages(band, _out(band, dead, RISK + RISK, phase=rng.randrange(risk)))
            _tell(band, DEAD, dead)


# --- les vieilles parties ---------------------------------------------------------


def from_shares(band, demo: dict) -> None:
    """UNE PARTIE D'AVANT LES AGES (Band.demo : la part de chaque classe).
    Ces parts venaient d'un modele ou les enfants s'entassaient : 51 a 55 %
    d'enfants dans TOUS les peuples, 16 meres pour 100 gens (22 d'ordinaire).
    Lues comme des ages (2026-12-21, le troisieme testeur : 1 a 4 naissances
    par an pour 70 a 90 gens, 0 a 3 pour un village de 200), elles faisaient
    un quart de naissances de moins, moins de bras et moins d'hommes, quinze
    ans durant ; et des trous (personne de 20 a 24 ans) la ou les petites
    bandes tombaient toutes aux memes ages. CHAQUE BANDE PREND DONC LA
    STRUCTURE ORDINAIRE (ordinary : enfants, adultes et anciens par age, sans
    tirage) ; de la partie, elle garde l'equilibre de ses adultes (OLD_SEXES) :
    une guerre qui a pris les hommes se voit encore. Une troupe : ses classes,
    comme avant (old_classes)."""
    pop = max(0, band.population)
    if pop <= 0:
        return
    if band.kind == "armee":
        old_classes(band, demo)
        return
    men_w, women_w = (max(0.0, float(demo.get(c, 0.0))) for c in OLD_SEXES)
    males, females = (list(cells) for cells in ordinary(pop))
    if men_w + women_w > 0:
        adults = sum(males[ADULT:ELDER]) + sum(females[ADULT:ELDER])
        men = int(adults * men_w / (men_w + women_w) + 0.5)
        shape = PYRAMID[ADULT:ELDER]
        males[ADULT:ELDER] = _even(shape, men)
        females[ADULT:ELDER] = _even(shape, adults - men)
    _put(band, males, females)


# Ce qu'une vieille partie garde de ses classes (from_shares) : l'equilibre des
# adultes, rien d'autre.
OLD_SEXES = ("hommes", "femmes")


def old_classes(band, demo: dict) -> None:
    """Chaque classe, a son nombre, prend les ages de la structure ordinaire
    (55 % d'enfants restent 55 %, repartis de 1 a 14 ans) : une troupe d'une
    vieille partie, et les essais qui posent des classes a la main."""
    pop = max(0, band.population)
    raw = {c: pop * max(0.0, float(demo.get(c, 0.0))) for c in CLASSES}
    scale = sum(max(0.0, float(demo.get(c, 0.0))) for c in CLASSES)
    if pop <= 0 or scale <= 0:
        return
    out = {c: int(raw[c] / scale) for c in CLASSES}
    left = pop - sum(out.values())
    for c in sorted(CLASSES, key=lambda c: (-(raw[c] / scale - out[c]), CLASSES.index(c)))[: max(0, left)]:
        out[c] += 1

    def spread(n: int, lo: int, hi: int) -> list:
        return [0] * lo + _even(PYRAMID[lo:hi], n) + [0] * (AGES - hi)

    kids, elders = out["enfants"], out["anciens"]
    rows = (
        (spread(kids - kids // 2, 0, ADULT), spread(out["hommes"], ADULT, ELDER), spread(elders // 2, ELDER, AGES)),
        (spread(kids // 2, 0, ADULT), spread(out["femmes"], ADULT, ELDER), spread(elders - elders // 2, ELDER, AGES)),
    )
    _put(band, *([sum(cells) for cells in zip(*row)] for row in rows))


# --- pour l'ecran ----------------------------------------------------------------


def lines(band) -> list[str]:
    """Pour l'ecran : qui sont les gens de la bande."""
    c = counts(band)
    parts = [f"{c[k]} {NAMES[k].lower()}" for k in ("enfants", "hommes", "femmes", "anciens") if c[k]]
    out = [" · ".join(parts)]
    extra = []
    if c["blesses"]:
        extra.append(f"{francais.nombre(c['blesses'], 'blessé')}")
    if band.kind != "armee" and band.village:
        extra.append(f"{francais.nombre(levable(band), 'homme')} levables")
    if extra:
        out.append(" · ".join(extra))
    return out


# --- qui fait quoi : les metiers de la population active ---------------------------
#
# Les adultes valides travaillent : la chasse (des hommes), la cueillette
# (des femmes), les champs (les deux), les metiers (chacun selon son metier),
# et, le temps d'une levee, la guerre (des hommes : soldat est un metier tant
# que la troupe existe ; dissoute, ils retournent a leurs autres travaux).

# Les metiers et le sexe de ceux qui les font ("" : les deux).
CRAFT_SEX = {
    "potiers": "femmes", "tisserands": "femmes", "tailleurs": "hommes", "pecheurs": "hommes", "sauniers": "", "pelletiers": "", "calculateurs": "", "mineurs": "hommes",
    "bucherons": "hommes", "teinturiers": "femmes", "obsidiennes": "hommes", "ambriers": "", "fondeurs": "hommes",
}
CRAFT_WORKERS = {
    "potiers": "potières", "tisserands": "tisserandes", "tailleurs": "tailleurs de silex", "pecheurs": "pêcheurs", "sauniers": "sauniers", "pelletiers": "pelletiers",
    "calculateurs": "calculateurs", "mineurs": "mineurs",
    "bucherons": "bûcherons", "teinturiers": "teinturières", "obsidiennes": "tailleurs d'obsidienne", "ambriers": "polisseurs d'ambre", "fondeurs": "batteurs de cuivre",
}
SEX_WORD = {"hommes": "des hommes", "femmes": "des femmes", "": "hommes et femmes"}


def _craft_take(cid: str, need: int, men: int, women: int) -> tuple[int, int]:
    """(hommes, femmes) pris par une equipe de ce metier."""
    sex = CRAFT_SEX.get(cid, "")
    if sex == "hommes":
        return min(need, men), 0
    if sex == "femmes":
        return 0, min(need, women)
    m = min(men, need // 2)
    w = min(women, need - m)
    m = min(men, need - w)
    return m, w

