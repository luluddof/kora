"""Le LEXIQUE : les mots du jeu qu'un joueur ne devine pas (2026-12-04, le
joueur : « Stabilité », « renommée du chef » ; personne ne disait ce que
c'etait ni a quoi cela servait ; de meme l'attachement d'un clan et
l'emprise du chef). Chaque mot a une definition en phrases
simples, faite des vrais nombres du jeu (villages.UNREST, chiefs.FAITHFUL,
battle.RENOWN_STEP...) : elle suit le jeu quand il change.

find(texte) : les mots du lexique qu'un texte contient (dans l'ordre).
define(cle) : la definition d'un mot.

L'interface en fait des bulles (theme) : un texte pose qui contient un mot
se survole (theme.end_frame donne sa definition), et une bulle qui le
contient l'explique a sa fin (theme.tooltip). Ni pygame ni partie : des
textes.
"""

from __future__ import annotations

from src.kora import battle, chiefs, events, francais, villages

# (cle, ce qu'on cherche dans un texte, en minuscules). L'ordre : celui des
# definitions dans une bulle.
WORDS = (
    ("stabilite", "stabilité"),
    ("renommee", "renommée"),
    ("attachement", "attachement"),
    ("emprise", "emprise"),
)


def _growth(stab: float) -> str:
    low, high = villages.STABILITY_GROWTH
    return francais.decimal(low + (high - low) * stab / 100.0, 2)


def define(key: str) -> str:
    """La definition d'un mot du lexique, en phrases simples."""
    if key == "stabilite":
        return (
            f"Stabilité : le calme d'un village, de 0 à 100 ({villages.STABILITY_BASE:.0f} au départ). "
            f"Un village calme grandit plus vite (naissances x{_growth(0)} à 0, x{_growth(100)} à 100). "
            f"Sous {villages.UNREST:.0f}, il est agité : des familles s'en vont. "
            "Le chef tout proche, les bâtiments et le prestige la montent ; "
            "la faim, le manque de toits et un chef trop loin la font baisser."
        )
    if key == "renommee":
        return (
            "Renommée : la gloire d'un meneur (le chef, ou le chef d'un clan). "
            f"Elle se gagne aux victoires (+{battle.RENOWN_WIN}, +{battle.RENOWN_WIPE} si l'ennemi est anéanti) et aux exploits. "
            f"Elle le rend meilleur à la guerre (+1 tous les {battle.RENOWN_STEP} points, +{battle.RENOWN_SKILL_MAX} au plus), "
            "elle compte pour succéder au chef, et un meneur qui a "
            f"{events.RIVAL_RENOWN} de renommée de plus que le chef peut lui disputer sa place."
        )
    if key == "attachement":
        return (
            "Attachement : ce qui tient un clan à votre tribu, de 0 à 100. "
            f"Sous {chiefs.OBEY:.0f}, il n'obéit plus. Dès votre premier village, sous {chiefs.FAITHFUL:.0f}, "
            "il prépare son départ, d'autant plus vite qu'il est bas. "
            f"L'honorer le monte de {chiefs.HONOR_GAIN:.0f} (contre {chiefs.HONOR_COST} de prestige) et recule son départ. "
            f"Le chef vit loin, au village : un clan resté nomade s'en éloigne, jusqu'à −{chiefs.HEART_MAX:.0f} en "
            f"{round((chiefs.HEART_MAX - chiefs.HEART_BASE) / chiefs.HEART_YEAR)} ans environ "
            f"(−{chiefs.HEART_MAX * chiefs.HEART_NEAR:.0f} près d'un village)."
        )
    if key == "emprise":
        return (
            "Emprise du chef : jusqu'où porte sa parole, en lieues autour de son clan "
            "(les savoirs l'allongent). Un clan plus loin s'attache moins."
        )
    raise KeyError(key)


def brief(key: str) -> str:
    """LA DEFINITION D'UN COUP D'OEIL (2026-12-10, septieme tour, le testeur :
    la bulle « renommee du chef +3 » faisait dix lignes, deux definitions
    entieres a sa fin) : une ligne, ce qu'est le mot et le seuil qui compte.
    La definition entiere (define) reste au survol du mot lui-meme."""
    if key == "stabilite":
        return f"Stabilité : le calme d'un village, de 0 à 100 ; sous {villages.UNREST:.0f}, on part."
    if key == "renommee":
        return "Renommée : la gloire d'un meneur (guerre, succession)."
    if key == "attachement":
        return f"Attachement : de 0 à 100 ; distant sous {chiefs.FAITHFUL:.0f}, indocile sous {chiefs.OBEY:.0f}."
    if key == "emprise":
        return "Emprise du chef : jusqu'où porte sa parole, en lieues."
    raise KeyError(key)


def find(text: str) -> tuple:
    """Les cles des mots du lexique que contient `text` (dans l'ordre de
    WORDS), sans doublon."""
    low = str(text).lower()
    return tuple(key for key, word in WORDS if word in low)
