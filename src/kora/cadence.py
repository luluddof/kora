"""LA CADENCE (2026-12-03) : 60 images par seconde, pour de vrai.

Pourquoi : pygame.time.Clock.tick(60) attend avec SDL_Delay, dont la
precision est celle du minuteur de Windows. Des que le jeu calcule fort (la
premiere image d'un monde), Windows 11 ne garde plus le minuteur fin : il
retombe a 15,6 ms (mesure : SDL_Delay(1) dure alors 15,5 ms), et l'attente de
9 ms qui restait dans l'image en devenait 15 ou 31. Le jeu plafonnait a 30 a
48 images par seconde AU REPOS, alors qu'une image coutait 7 ms. Mesure dans
une vraie fenetre, sur sa partie : 48 images/s (pire 33 ms) avec
Clock.tick(60), 58 images/s (95 % des images sous 17,6 ms) avec la cadence.

Ce qu'elle fait : time.sleep (Python 3.11 et plus : le minuteur haute
resolution de Windows, precis au dixieme de milliseconde) jusqu'a l'heure de
l'image suivante, puis l'horloge de pygame ne fait que mesurer (tick(0)). Une
image en retard ne fait pas courir les suivantes : l'heure repart de
maintenant. Une horloge d'essai (les tests, qui n'attendent pas) n'est pas
cadencee ; une horloge de mesure qui veut le temps vrai (tools/essai_joueur.py,
tools/partie_pilotee.py) le dit par real_time = True. La simulation prend le
temps qui reste dans l'image APRES le dessin (partie.Play._advance_time).
"""

from __future__ import annotations

import time

import pygame

FPS = 60


class Cadence:
    """Le rythme des images d'une boucle (Play.run, l'ecran titre, le salon)."""

    def __init__(self, fps: int = FPS) -> None:
        self.period = 1.0 / fps
        self.next: float | None = None

    def tick(self, clock) -> int:
        """Attendre l'heure de l'image, puis rendre les millisecondes depuis la
        precedente (clock.tick(0) : l'horloge mesure, elle n'attend pas)."""
        # Une horloge de pygame (la classe peut etre remplacee par un outil
        # d'essai : tools/partie_pilotee.py, qui dit alors real_time).
        kind = pygame.time.Clock
        if getattr(clock, "real_time", False) or (isinstance(kind, type) and isinstance(clock, kind)):
            now = time.perf_counter()
            if self.next is not None and now < self.next:
                time.sleep(self.next - now)
                now = time.perf_counter()
            if self.next is None or now > self.next + self.period:
                self.next = now + self.period
            else:
                self.next += self.period
        return clock.tick(0)
