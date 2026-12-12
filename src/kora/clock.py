"""L'HORLOGE de la partie : l'annee, la semaine (1 a 52), la pause et la
vitesse (1 a 5 : 2, 4, 6, 8 ou 10 semaines par seconde, ticks_per_second).

La saison CALENDAIRE est une tranche de 13 semaines (Clock.season) ; la
saison LOCALE d'une case, qui avance sur la carte, est dans world.py
(World.hex_season). L'hiver commence a la semaine 40 (weeks_until_winter).
Une semaine de jeu = un tick (sim.tick) ; en bataille d'un joueur, un pas
dure un jour (state.step : voir gamestate.py). N'importe pas pygame.
"""

from src.kora.types import Season

# Les semaines de jeu par seconde a chaque vitesse (l'interface les dit aussi :
# la fiche des boutons du temps, render.Renderer._draw_time).
WEEKS_PER_SECOND = {1: 2, 2: 4, 3: 6, 4: 8, 5: 10}
# UN SEUL NOMBRE POUR LE PAS D'UNE VITESSE (2026-12-12, tour 8 ter ; le testeur
# A, en pause, une fois sur trois : la bulle du bouton 5 disait « 10 semaines
# par seconde », F3 « la vitesse 5 tenait 8,4 (10 voulues) » ; la bulle ne
# disait le pas tenu que sous 80 % de celui voulu, F3 toujours). La bulle des
# boutons, celle de la pause et F3 disent pace_shown, ecrit par pace_text :
# celui qu'elle veut quand elle le tient, a PACE_FULL pres (le pas se mesure
# sur quatre semaines, a une image pres : sim.PACE_WEEKS), sinon celui qu'elle
# tient.
PACE_FULL = 0.9


def pace_shown(got: float | None, speed: int) -> float:
    """Le pas de cette vitesse tel que l'ecran le dit (semaines par seconde) :
    got, le pas tenu (sim.TickRunner.pace ; None : pas encore mesure)."""
    wanted = WEEKS_PER_SECOND.get(speed, 0)
    if got is None or wanted <= 0 or got >= PACE_FULL * wanted:
        return float(wanted)
    return got


def pace_text(rate: float) -> str:
    """Un pas en semaines par seconde, ecrit pareil partout : "8,4", "1,5",
    "10" (2026-12-11, tour 8 bis : la bulle arrondissait a l'unite, F3 non)."""
    text = f"{rate:.1f}".replace(".", ",")
    return text[:-2] if text.endswith(",0") else text


class Clock:
    def __init__(self) -> None:
        self.year = 1
        self.week = 1
        self.paused = True
        self.speed = 1
        self._finished_winter = False

    def season(self) -> Season:
        if self.week <= 13:
            return Season.PRINTEMPS
        if self.week <= 26:
            return Season.ETE
        if self.week <= 39:
            return Season.AUTOMNE
        return Season.HIVER

    def advance_week(self) -> None:
        self._finished_winter = False
        if self.week == 52:
            self.week = 1
            self.year += 1
            self._finished_winter = True
        else:
            self.week += 1

    def just_finished_winter(self) -> bool:
        return self._finished_winter

    def ticks_per_second(self) -> int:
        if self.paused:
            return 0
        return WEEKS_PER_SECOND[self.speed]

    def set_speed(self, value: int) -> None:
        if value in (1, 2, 3, 4, 5):
            self.speed = value
            self.paused = False

    def toggle_pause(self) -> None:
        self.paused = not self.paused

    def weeks_until_winter(self) -> int:
        if self.week >= 40:
            return 0
        return 40 - self.week
