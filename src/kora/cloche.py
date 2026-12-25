"""« CA CLOCHE » (2026-12-25) : le mode debug, a l'ecran. Quand l'auteur ou un
testeur voit un defaut, il appuie sur F8, ecrit une phrase, et le jeu garde
de quoi comprendre sans deviner (signalement.py : un zip a cote des
sauvegardes ; rien n'est envoye).

SANS --debug, RIEN : MODE reste None, et chaque fonction que les boucles du
jeu appellent (trier, tient, poser, charge, cacher) rend la main aussitot :
ni touche, ni marque, ni image gardee, ni fichier. Avec --debug (app.run),
entrer demande le code puis allume le mode, pour ce lancement seulement.

Les boucles (app.title_screen, app._multiplayer, partie.Play.run) :
  for event in cloche.trier(pygame.event.get(), lieu)   F8, la marque, la
      fiche prennent les leurs ; le jeu recoit les autres ; les gestes et les
      images d'avant se notent la. lieu (Lieu) : ce que cet ecran sait dire ;
  if cloche.tient(): cloche.image_tenue(); continue     la fiche ouverte,
      l'ecran est une image fixe : le jeu entier attend (ni le temps, ni
      l'horloge du joueur, ni une nouvelle n'avancent), et reprend au meme
      point. A plusieurs (Lieu.vivant), le monde continue : la fiche se pose
      par-dessus ;
  cloche.poser(screen)                                  juste avant
      theme.end_frame : la marque, le mot apres « Garder », la fiche.

A L'APPUI : l'image de l'ecran d'abord (celle qu'il voyait), puis la partie
(Lieu.fiche), puis la fiche s'ouvre. Les images d'avant (AVANT_CHAQUE,
AVANT_TAILLE) : un defaut a souvent disparu quand on appuie. CE QUI NE SE
GARDE PAS : ce qu'on tape dans un champ (Lieu.saisie), et une adresse
dessinee a l'ecran (cacher : un rectangle noir sur les images).
"""

from __future__ import annotations

import io
import json
import struct
import time
import zlib
from collections import deque

import numpy as np
import pygame

from src.kora import __version__, events, fenetres, glisse, globe_gpu, reel, signalement, situations, theme
from src.kora.cadence import Cadence
from src.kora.gamestate import log_of
from src.kora.layout import HUD_HEIGHT, MAP_MODES, TAB_W
from src.kora.theme import C

# Le mode debug allume (Cloche), ou None.
MODE = None

TOUCHE = pygame.K_F8
# Les images d'avant l'appui : une tous les tiers de seconde, cinq secondes,
# a la moitie de son ecran (reduire coute 2 ms : 0,1 ms par image en moyenne).
AVANT_CHAQUE = 1.0 / 3.0
AVANT_IMAGES = 15
AVANT_TAILLE = (768, 432)
# Ce que garde un signalement : les gestes, les lignes du journal, les
# secondes d'images par seconde.
GESTES = 40
JOURNAL = 30
CADENCE_S = 10
# La phrase : tant de lettres au plus.
PHRASE_MAX = 600
# Le mot apres « Garder » reste tant de secondes.
MOT_VIE = 8.0
# Un bouton de souris relache a plus de tant de pixels de l'appui : un glisser.
GLISSER_PX = 6

QUESTION = "Qu'est-ce qui cloche ?"
EXEMPLE = "Par exemple : j'ai cliqué sur la bande et la carte a sauté."


# --- ce que les boucles appellent -----------------------------------------------------------


class Lieu:
    """Ce qu'un ecran sait dire de lui : fiche() un dict (« ecran », et ce
    qu'il veut ; « partie » : son texte), lu a l'appui seulement ; date() la
    date du jeu ; saisie() ecrit-on dans un champ ; lacher() rien ne reste
    tenu a la souris ni au clavier ; vivant : le monde continue derriere la
    fiche (a plusieurs)."""

    def __init__(self, fiche, saisie=None, date=None, lacher=None, vivant=False) -> None:
        self.fiche = fiche
        self.saisie = saisie or (lambda: False)
        self.date = date or (lambda: "")
        self.lacher = lacher or (lambda: None)
        self.vivant = vivant


def trier(evenements, lieu):
    """Les evenements que le jeu recoit (tous, sans le mode debug)."""
    return evenements if MODE is None else MODE.trier(evenements, lieu)


def tient() -> bool:
    """La fiche est ouverte et l'ecran attend (image_tenue)."""
    return MODE is not None and MODE.prise is not None and not MODE.prise["vivant"]


def image_tenue() -> None:
    """Une image pendant que l'ecran attend : le fond fige, la fiche."""
    screen = pygame.display.get_surface()
    MODE.fond_fige(screen)
    MODE.dessiner(screen)
    theme.end_frame(screen)
    pygame.display.flip()


def poser(screen, renderer=None) -> None:
    """La marque, le mot et la fiche, par-dessus l'image (avant
    theme.end_frame). renderer : celui de la partie, pour que la carte sache
    ce qui la couvre."""
    if MODE is not None:
        MODE.poser(screen, renderer)


def charge(texte: str) -> None:
    """Un ecran de chargement vient d'etre montre (app._loading) : une image
    d'avant. F8 appuyee pendant un chargement se lit a sa fin, sur lui."""
    if MODE is not None:
        MODE.charge(texte)


def cacher(rect) -> None:
    """Ce rectangle de l'ecran montre une adresse : noir sur les images
    gardees."""
    if MODE is not None:
        MODE.caches_en_cours.append(tuple(int(v) for v in rect))


def _dans(rect, x, y) -> bool:
    return bool(rect) and rect[0] <= x < rect[0] + rect[2] and rect[1] <= y < rect[1] + rect[3]


# --- un champ de texte --------------------------------------------------------------------------


class Champ:
    """Un champ de texte : les lettres viennent de TEXTINPUT (les accents
    faits de deux touches, « ê », y sont tout faits), les touches de KEYDOWN ;
    fleches, Debut, Fin, Suppr, retour arriere qui se repete quand on le
    tient, Ctrl+V."""

    REPETE_APRES = 0.4
    REPETE = 0.035

    def __init__(self, longueur: int) -> None:
        self.texte = ""
        self.curseur = 0
        self.longueur = longueur
        self.tenue = None  # (la touche tenue, quand elle agira de nouveau)
        self.plein = False
        self.lignes: list = []  # [(debut, fin)] de la derniere image
        self.haut = 0  # la premiere ligne montree
        self.boite = None
        self.t0 = time.perf_counter()

    def ecrire(self, texte: str) -> None:
        texte = "".join(c if c.isprintable() else " " for c in texte.replace("\r\n", "\n"))
        reste = self.longueur - len(self.texte)
        self.plein = len(texte) > reste
        texte = texte[:reste]
        self.texte = self.texte[: self.curseur] + texte + self.texte[self.curseur:]
        self.curseur += len(texte)
        self.t0 = time.perf_counter()

    def _agir(self, key: int) -> bool:
        n = self.curseur
        self.t0 = time.perf_counter()
        if key == pygame.K_BACKSPACE:
            self.texte, self.curseur = self.texte[: max(0, n - 1)] + self.texte[n:], max(0, n - 1)
            self.plein = False
        elif key == pygame.K_DELETE:
            self.texte = self.texte[:n] + self.texte[n + 1:]
            self.plein = False
        elif key == pygame.K_LEFT:
            self.curseur = max(0, n - 1)
        elif key == pygame.K_RIGHT:
            self.curseur = min(len(self.texte), n + 1)
        elif key in (pygame.K_UP, pygame.K_DOWN):
            self._ligne(-1 if key == pygame.K_UP else 1)
        elif key == pygame.K_HOME:
            self.curseur = 0
        elif key == pygame.K_END:
            self.curseur = len(self.texte)
        else:
            return False
        return True

    def _ligne(self, pas: int) -> None:
        """Le curseur, une ligne plus haut ou plus bas."""
        i = self._ligne_du_curseur()
        j = i + pas
        if 0 <= j < len(self.lignes):
            debut, fin = self.lignes[j]
            self.curseur = min(debut + self.curseur - self.lignes[i][0], fin)

    def _ligne_du_curseur(self) -> int:
        return max((i for i, (debut, _fin) in enumerate(self.lignes) if debut <= self.curseur), default=0)

    def touche(self, event) -> None:
        mod = getattr(event, "mod", 0)
        ctrl = mod & pygame.KMOD_CTRL and not mod & pygame.KMOD_ALT
        if (ctrl and event.key == pygame.K_v) or (mod & pygame.KMOD_SHIFT and event.key == pygame.K_INSERT):
            self.ecrire(coller())
        elif self._agir(event.key):
            self.tenue = (event.key, time.perf_counter() + self.REPETE_APRES)

    def lache(self, key: int) -> None:
        if self.tenue is not None and self.tenue[0] == key:
            self.tenue = None

    def viser(self, x: int, y: int) -> None:
        """Un clic dans le champ : le curseur s'y met."""
        if not self.lignes or self.boite is None:
            return
        bx, by, pas, police = self.boite
        i = max(0, min(len(self.lignes) - 1, self.haut + (y - by) // pas))
        debut, fin = self.lignes[i]
        self.curseur = min(range(debut, fin + 1), key=lambda k: abs(bx + police.size(self.texte[debut:k])[0] - x))
        self.t0 = time.perf_counter()

    def dessiner(self, surf, rect, rows: int, vide: str = "", role: str = "texte") -> None:
        now = time.perf_counter()
        if self.tenue is not None and now >= self.tenue[1]:
            self._agir(self.tenue[0])
            self.tenue = (self.tenue[0], now + self.REPETE)
        x, y, w, h = rect
        theme.panel(surf, rect, "creux")
        pygame.draw.rect(surf, C.ocre, rect, 2, border_radius=4)
        police = theme.font(role)
        pas = (h - 12) // rows
        bx, by = x + 12, y + 6
        self.boite = (bx, by, pas, police)
        self.lignes = couper(police, self.texte, w - 24)
        i = self._ligne_du_curseur()
        self.haut = max(0, min(self.haut, len(self.lignes) - rows), i - rows + 1)
        self.haut = min(self.haut, i)
        decal = (pas - police.get_height()) // 2
        if not self.texte and vide:
            surf.blit(police.render(theme.fit(police, vide, w - 30), True, C.eteint), (bx + 6, by + decal))
        for k, (debut, fin) in enumerate(self.lignes[self.haut: self.haut + rows]):
            if fin > debut:
                surf.blit(police.render(self.texte[debut:fin], True, C.os), (bx, by + k * pas + decal))
        if int((now - self.t0) * 2) % 2 == 0:
            debut = self.lignes[i][0]
            cx = bx + police.size(self.texte[debut:self.curseur])[0]
            cy = by + (i - self.haut) * pas
            pygame.draw.line(surf, C.braise, (cx, cy + 3), (cx, cy + pas - 4), 2)


def couper(police, texte: str, largeur: int) -> list:
    """[(debut, fin)] : les lignes d'un texte qu'on ecrit. Coupe apres un
    espace, sinon dans le mot (une adresse collee) ; rien ne se perd."""
    lignes, debut = [], 0
    while True:
        lo, hi = debut, len(texte)
        # La plus longue suite qui tient, par moitie (l'espace qui la suit
        # peut deborder : il ne se voit pas).
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if police.size(texte[debut:mid].rstrip(" "))[0] <= largeur:
                lo = mid
            else:
                hi = mid - 1
        if lo >= len(texte):
            lignes.append((debut, len(texte)))
            return lignes
        espace = texte.rfind(" ", debut, lo)
        fin = espace + 1 if espace >= debut else max(lo, debut + 1)
        lignes.append((debut, fin))
        debut = fin


def coller() -> str:
    """Le texte du presse-papiers ("" s'il n'y en a pas)."""
    try:
        return pygame.scrap.get_text() or ""
    except (pygame.error, AttributeError):
        return ""


# --- les images gardees -----------------------------------------------------------------------------


def png(brut: bytes, w: int, h: int) -> bytes:
    """Le fichier PNG d'une image (ses pixels rouge, vert, bleu). Ici plutot
    que pygame.image.save : zlib laisse tourner le jeu pendant qu'il
    compresse (0,3 s), pygame non."""
    lignes = np.frombuffer(brut, dtype=np.uint8).reshape(h, w * 3)
    filtre = np.empty((h, w * 3 + 1), dtype=np.uint8)
    filtre[:, 0] = 2  # chaque ligne moins celle du dessus (le filtre « Up »)
    filtre[0, 1:] = lignes[0]
    filtre[1:, 1:] = lignes[1:] - lignes[:-1]

    def bloc(nom: bytes, corps: bytes) -> bytes:
        return struct.pack(">I", len(corps)) + nom + corps + struct.pack(">I", zlib.crc32(nom + corps))

    return b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(filtre.tobytes(), 6)) + bloc(b"IEND", b"")


def _jpg(surf) -> bytes:
    sortie = io.BytesIO()
    pygame.image.save(surf, sortie, "avant.jpg")
    return sortie.getvalue()


def _noircir(surf, caches, sx: float = 1.0, sy: float = 1.0) -> None:
    for x, y, w, h in caches:
        surf.fill(C.nuit, (int(x * sx), int(y * sy), int(w * sx) + 2, int(h * sy) + 2))


# --- le mode ------------------------------------------------------------------------------------------

_TOUCHES = {"return": "entrée", "space": "espace", "escape": "échap", "backspace": "retour arrière", "left": "flèche gauche", "right": "flèche droite", "up": "flèche haut", "down": "flèche bas"}
_BOUTONS = {1: "gauche", 2: "du milieu", 3: "droit"}


def _nom_de_touche(event) -> str:
    nom = pygame.key.name(event.key)
    return _TOUCHES.get(nom, nom or str(event.key))


class Cloche:
    """Le mode debug d'un lancement : ce qu'il retient image apres image, la
    fiche ouverte (prise), le mot apres « Garder »."""

    def __init__(self) -> None:
        self.avant: deque = deque(maxlen=AVANT_IMAGES)  # (quand, image reduite, la souris, la date du jeu)
        self.gestes: deque = deque(maxlen=GESTES)
        self.cadence: deque = deque(maxlen=CADENCE_S * 60)
        self.derniere = 0.0
        # Les adresses de l'image a l'ecran, et de celle qui se dessine (cacher).
        self.caches: list = []
        self.caches_en_cours: list = []
        self.chargement = ""
        # Ce qui a ete pris a l'appui (ouvrir), tant que la fiche est ouverte.
        self.prise: dict | None = None
        self.champ: Champ | None = None
        # Les boutons de souris dont l'appui a ete pris ici : leur relachement aussi.
        self.appuis_pris: set = set()
        self.appuis: dict = {}
        self.depot = signalement.Depot()
        self.mot: dict | None = None
        self.marque = None
        self.places: dict = {}

    # -- image apres image ----------------------------------------------------------------

    def trier(self, evenements, lieu):
        now = time.perf_counter()
        self.cadence.append(now)
        if self.prise is None and now - self.derniere >= AVANT_CHAQUE:
            self._image_d_avant(now, lieu.date())
        for event in evenements:
            if not self._prend(event, lieu):
                yield event

    def _image_d_avant(self, now: float, date: str) -> None:
        screen = pygame.display.get_surface()
        if screen is None:
            return
        self.derniere = now
        w, h = screen.get_size()
        k = min(1.0, AVANT_TAILLE[0] / w, AVANT_TAILLE[1] / h)
        petite = pygame.transform.smoothscale(screen, (max(1, int(w * k)), max(1, int(h * k))))
        _noircir(petite, self.caches, k, k)
        self.avant.append((now, petite, tuple(pygame.mouse.get_pos()), date))

    def charge(self, texte: str) -> None:
        self.chargement = texte
        self.caches = []
        self._image_d_avant(time.perf_counter(), "")

    def _prend(self, event, lieu) -> bool:
        """L'evenement est pour le mode debug : le jeu ne le recoit pas."""
        kind = event.type
        if kind == pygame.MOUSEBUTTONUP and event.button in self.appuis_pris:
            self.appuis_pris.discard(event.button)
            return True
        if self.prise is not None:
            return self._sur_la_fiche(event)
        if kind == pygame.KEYDOWN and event.key == TOUCHE:
            self.ouvrir(lieu)
            return True
        if kind == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pris = self._sur_la_marque(event.pos, lieu)
            if pris:
                self.appuis_pris.add(1)
                return True
        self._note(event, lieu)
        return False

    def _sur_la_marque(self, pos, lieu) -> bool:
        if _dans(self.marque, *pos):
            self.ouvrir(lieu)
            return True
        if self.mot is None or not _dans(self.places.get("mot"), *pos):
            return False
        if _dans(self.places.get("mot_bouton"), *pos):
            if self.mot.get("a_refaire"):
                self._ecrire(self.mot["a_refaire"])
            elif not signalement.montrer_dossier():
                self.mot["texte"] = "Le dossier ne s'ouvre pas : %APPDATA%\\Kora\\signalements"
        elif _dans(self.places.get("mot_fermer"), *pos):
            self.mot = None
        return True

    def _note(self, event, lieu) -> None:
        """Un geste, garde avec son moment et sa place ; jamais ce qui se
        tape dans un champ."""
        now = time.perf_counter()
        kind = event.type
        if kind == pygame.MOUSEBUTTONDOWN and event.button in _BOUTONS:
            self.appuis[event.button] = event.pos
            self.gestes.append({"t": now, "geste": f"clic {_BOUTONS[event.button]}", "place": list(event.pos)})
        elif kind == pygame.MOUSEBUTTONUP and event.button in self.appuis:
            x, y = self.appuis.pop(event.button)
            if abs(event.pos[0] - x) + abs(event.pos[1] - y) > GLISSER_PX:
                self.gestes.append({"t": now, "geste": f"glissé {_BOUTONS[event.button]}", "de": [x, y], "place": list(event.pos)})
        elif kind == pygame.MOUSEWHEEL:
            crans = getattr(event, "precise_y", 0.0) or event.y
            dernier = self.gestes[-1] if self.gestes else None
            if dernier is not None and dernier["geste"] == "molette" and now - dernier["t"] < 1.0:
                dernier.update(t=now, crans=round(dernier["crans"] + crans, 2))
            else:
                self.gestes.append({"t": now, "geste": "molette", "crans": round(float(crans), 2), "place": list(pygame.mouse.get_pos())})
        elif kind == pygame.KEYDOWN:
            if lieu.saisie() and event.key not in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE, pygame.K_TAB):
                if not self.gestes or self.gestes[-1]["geste"] != "écrit dans un champ (non gardé)":
                    self.gestes.append({"t": now, "geste": "écrit dans un champ (non gardé)"})
                return
            geste = {"t": now, "geste": "touche", "touche": _nom_de_touche(event)}
            mod = getattr(event, "mod", 0)
            avec = [nom for bit, nom in ((pygame.KMOD_CTRL, "ctrl"), (pygame.KMOD_SHIFT, "maj"), (pygame.KMOD_ALT, "alt")) if mod & bit]
            if avec:
                geste["avec"] = avec
            self.gestes.append(geste)
        elif kind == pygame.VIDEORESIZE:
            self.gestes.append({"t": now, "geste": "fenêtre redimensionnée", "place": [event.w, event.h]})
        elif kind == pygame.WINDOWFOCUSLOST:
            self.gestes.append({"t": now, "geste": "fenêtre quittée"})

    # -- l'appui -----------------------------------------------------------------------------

    def ouvrir(self, lieu) -> None:
        """L'appui : l'image de l'ecran tel qu'il est, puis la partie, puis la
        fiche."""
        screen = pygame.display.get_surface()
        fond = screen.copy()
        now, quand, souris = time.perf_counter(), time.localtime(), tuple(pygame.mouse.get_pos())
        image = fond
        if self.caches:
            image = fond.copy()
            _noircir(image, self.caches)
        avant, gestes = list(self.avant), [dict(g) for g in self.gestes]
        try:
            fiche = dict(lieu.fiche())
        except Exception as err:  # noqa: BLE001 : un etat casse est justement ce qu'on signale
            fiche = {"ecran": "?", "fiche_impossible": signalement.propre(f"{type(err).__name__} : {err}", noms=True)}
        if self.chargement:
            fiche["ecran"] = f"chargement : {self.chargement}"
        self.prise = {
            "t": now, "quand": quand, "image": image, "fond": fond, "souris": souris, "avant": avant, "gestes": gestes,
            "fiche": fiche, "cadence": self._cadence(now), "caches": len(self.caches), "vivant": lieu.vivant, "bouge": False, "partie": "partie" in fiche,
        }
        self.champ = Champ(PHRASE_MAX)
        self.mot = None
        lieu.lacher()
        self.appuis.clear()
        pygame.key.start_text_input()

    def _cadence(self, now: float) -> dict:
        """Les images des dernieres secondes, la plus ancienne d'abord."""
        temps = list(self.cadence)
        par_s = [0] * CADENCE_S
        for t in temps:
            k = int(now - t)
            if 0 <= k < CADENCE_S:
                par_s[CADENCE_S - 1 - k] += 1
        ecarts = [(b - a) * 1000.0 for a, b in zip(temps, temps[1:]) if now - b < CADENCE_S]
        return {"images_par_seconde": par_s, "pire_image_ms": round(max(ecarts, default=0.0), 1)}

    # -- la fiche ouverte ------------------------------------------------------------------------

    def _sur_la_fiche(self, event) -> bool:
        """La fiche prend tout, sauf ce que la fenetre doit savoir (sa
        taille, sa fermeture) et ce qui finit un geste d'avant (un bouton,
        une touche qu'on relache)."""
        kind = event.type
        if kind == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.annuler()
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.garder()
            elif event.key != TOUCHE:
                self.champ.touche(event)
            return True
        if kind == pygame.TEXTINPUT:
            self.champ.ecrire(event.text)
            return True
        if kind == pygame.MOUSEBUTTONDOWN:
            self.appuis_pris.add(event.button)
            if event.button == 1:
                self._clic(event.pos)
            return True
        if kind == pygame.KEYUP:
            self.champ.lache(event.key)
            return False
        return kind in (pygame.MOUSEMOTION, pygame.MOUSEWHEEL, pygame.TEXTEDITING)

    def _souris_immobile(self, x: int, y: int) -> bool:
        """La fiche s'est ouverte sous la souris, qui n'a pas bouge depuis :
        un clic ne l'a pas visee (la regle de fenetres.hold_still)."""
        if not self.prise["bouge"]:
            sx, sy = self.prise["souris"]
            self.prise["bouge"] = abs(x - sx) + abs(y - sy) > fenetres.STILL_PX or time.perf_counter() - self.prise["t"] > fenetres.STILL_SEEN
        return not self.prise["bouge"]

    def _clic(self, pos) -> None:
        if _dans(self.places.get("boite"), *pos) and self._souris_immobile(*pos):
            theme.mouse_note(fenetres.STILL_NOTE, pos)
        elif _dans(self.places.get("garder"), *pos):
            self.garder()
        elif _dans(self.places.get("annuler"), *pos):
            self.annuler()
        elif _dans(self.places.get("champ"), *pos):
            self.champ.viser(*pos)

    def _fermer(self) -> None:
        self.prise = self.champ = None
        self.avant.clear()
        self.cadence.clear()

    def annuler(self) -> None:
        self._fermer()

    def garder(self) -> None:
        prise, phrase = self.prise, self.champ.texte.strip()
        self._fermer()
        self._ecrire({"contenu": contenu(prise, phrase), "quand": prise["quand"]})

    def _ecrire(self, paquet: dict) -> None:
        self.depot.start(paquet["contenu"], paquet["quand"])
        self.mot = {"texte": "On garde tout cela...", "t": time.perf_counter(), "attend": paquet}

    def _fini(self) -> None:
        """Ce que le fil de l'ecriture a fini : le mot le dit."""
        for chemin, octets, pourquoi in self.depot.take():
            paquet = (self.mot or {}).get("attend")
            now = time.perf_counter()
            if chemin is not None:
                poids = f"{max(0.1, octets / 1e6):.1f}".replace(".", ",")
                self.mot = {"texte": f"C'est gardé, {poids} Mo : {chemin.stem}", "t": now, "bouton": "Ouvrir le dossier"}
            else:
                self.mot = {"texte": f"Le signalement n'a pas pu être écrit ({pourquoi}).", "t": now, "alerte": True}
                if paquet:
                    self.mot.update(bouton="Réessayer", a_refaire=paquet)

    # -- le dessin ---------------------------------------------------------------------------------

    def fond_fige(self, screen) -> None:
        fond = self.prise["fond"]
        if fond.get_size() != screen.get_size():
            fond = pygame.transform.smoothscale(fond, screen.get_size())
        screen.blit(fond, (0, 0))

    def poser(self, screen, renderer=None) -> None:
        self.chargement = ""
        self.caches, self.caches_en_cours = self.caches_en_cours, []
        self.dessiner(screen)
        if renderer is not None:
            for rect in (self.marque, self.places.get("mot")):
                if rect:
                    renderer.cover.append(rect)

    def dessiner(self, screen) -> None:
        self._fini()
        self.places = {}
        if self.prise is None:
            self._dessiner_marque(screen)
            self._dessiner_mot(screen)
        else:
            self._dessiner_fiche(screen)

    def _dessiner_marque(self, screen) -> None:
        """EN BAS A DROITE, SOUS LES ONGLETS : la seule place que rien
        n'occupe, dans la partie comme aux menus (les panneaux, les grands
        ecrans et les nouvelles s'arretent avant le rail des onglets)."""
        w, h = screen.get_size()
        rect = (w - TAB_W - 4, h - 46, TAB_W, 40)
        self.marque = rect
        vise = _dans(rect, *pygame.mouse.get_pos())
        theme.panel(screen, rect, "infobulle")
        for k, (ligne, couleur) in enumerate((("Debug · F8", C.cendre), ("ça cloche", C.braise if vise else C.ocre_jaune))):
            theme.text_at(screen, ligne, "onglet", couleur, rect[0] + TAB_W // 2, rect[1] + 4 + k * 16, TAB_W - 2, "center")

    def _dessiner_mot(self, screen) -> None:
        mot = self.mot
        if mot is None:
            return
        now, souris = time.perf_counter(), pygame.mouse.get_pos()
        w, _h = screen.get_size()
        police = theme.font("petit_gras")
        bouton = mot.get("bouton", "")
        bw = theme.font("bouton_petit").size(bouton)[0] + 26 if bouton else 0
        large = min(w - 40, police.size(mot["texte"])[0] + 32 + (bw + 10 if bouton else 0) + 34)
        rect = ((w - large) // 2, HUD_HEIGHT + 30, large, 42)
        if _dans(rect, *souris) or mot.get("attend"):
            mot["t"] = max(mot["t"], now - MOT_VIE + 2.0)
        if now - mot["t"] > MOT_VIE:
            self.mot = None
            return
        x, y, _w, haut = rect
        theme.panel(screen, rect, "infobulle")
        pygame.draw.rect(screen, C.mauvais if mot.get("alerte") else C.ocre, rect, 1, border_radius=5)
        fermer = (x + large - 34, y + 8, 26, 26)
        theme.text(screen, mot["texte"], "petit_gras", C.mauvais if mot.get("alerte") else C.os, (x + 16, y + (haut - police.get_height()) // 2), large - 32 - 34 - (bw + 10 if bouton else 0))
        self.places["mot"] = rect
        if bouton:
            place = (fermer[0] - bw - 8, y + 8, bw, 26)
            theme.button(screen, place, bouton, "principal", True, _dans(place, *souris))
            self.places["mot_bouton"] = place
        theme.button(screen, fermer, "×", "second", True, _dans(fermer, *souris))
        self.places["mot_fermer"] = fermer

    def _dessiner_fiche(self, screen) -> None:
        w, h = screen.get_size()
        theme.flat_veil(screen, (6, 8, 12, 120))
        # Loin de la souris (elle est sur ce qui cloche) : la fiche en haut
        # si elle est en bas, en bas si elle est en haut.
        bw, bh = min(660, w - 40), 306
        by = h - bh - 54 if self.prise["souris"][1] < h // 2 else HUD_HEIGHT + 40
        bx, by = (w - bw) // 2, max(8, min(h - bh - 8, by))
        boite = (bx, by, bw, bh)
        theme.panel(screen, boite, "pierre")
        theme.text(screen, QUESTION, "h1", C.ocre_jaune, (bx + 28, by + 16))
        quoi = "l'image de l'écran et la partie" if self.prise["partie"] else "l'image de l'écran"
        theme.text(screen, f"Le jeu garde {quoi} avec votre phrase, sur ce PC. Rien n'est envoyé.", "petit", C.lin, (bx + 28, by + 54), bw - 56)
        champ = (bx + 28, by + 84, bw - 56, 136)
        self.champ.dessiner(screen, champ, 5, EXEMPLE)
        if self.champ.plein:
            theme.text(screen, f"La phrase s'arrête à {PHRASE_MAX} lettres.", "mini", C.alerte, (bx + 28, by + 226), bw - 56)
        elif self.prise["vivant"]:
            theme.text(screen, "À plusieurs, la partie continue pendant que vous écrivez.", "mini", C.lin, (bx + 28, by + 226), bw - 56)
        garder = (bx + bw - 28 - 190, by + bh - 54, 190, 36)
        annuler = (garder[0] - 12 - 170, garder[1], 170, 36)
        mx, my = pygame.mouse.get_pos()
        libre = not (_dans(boite, mx, my) and self._souris_immobile(mx, my))
        theme.button(screen, annuler, "Annuler", "second", True, libre and _dans(annuler, mx, my), key_hint="Échap")
        theme.button(screen, garder, "Garder", "principal", True, libre and _dans(garder, mx, my), key_hint="Entrée")
        self.places.update(boite=boite, champ=champ, garder=garder, annuler=annuler)


def contenu(prise: dict, phrase: str):
    """La fonction qui fait les fichiers du zip, dans le fil de l'ecriture ;
    ce qui a besoin de pygame est fait ici, tout de suite."""
    image = prise["image"]
    brut, taille = pygame.image.tobytes(image, "RGB"), image.get_size()
    avant = [(f"avant/{k + 1:02d}.jpg", _jpg(surf), t, souris, date) for k, (t, surf, souris, date) in enumerate(prise["avant"])]
    fiche = dict(prise["fiche"])
    texte = fiche.pop("partie", None)
    t0 = prise["t"]
    bureau = pygame.display.get_desktop_sizes()
    infos = {
        "format": 1,
        "phrase": phrase,
        "version": __version__,
        "quand": time.strftime("%Y-%m-%d %H:%M:%S", prise["quand"]),
        **{cle: fiche.pop(cle) for cle in ("date_du_jeu", "ecran") if cle in fiche},
        "souris": list(prise["souris"]),
        "taille_de_l_ecran": list(taille),
        "bureau": [list(b) for b in bureau],
        "adresses_noircies": prise["caches"],
        "carte_graphique": globe_gpu.REASON or "le processeur",
        "style_de_carte": "réaliste" if reel.on() else "ancien",
        **prise["cadence"],
        **fiche,
        "partie": texte is not None,
        "avant": [{"image": nom, "secondes": round(t - t0, 2), "souris": list(souris), "date_du_jeu": date} for nom, _octets, t, souris, date in avant],
        "gestes": [{"secondes": round(g["t"] - t0, 2)} | {k: v for k, v in g.items() if k != "t"} for g in prise["gestes"]],
        "machine": signalement.machine(),
        "derniere_erreur": signalement.derniere_erreur(),
    }

    def faire() -> dict:
        fichiers = {
            "signalement.json": json.dumps(signalement.propre_tout(infos), ensure_ascii=False, indent=1, default=str).encode("utf-8"),
            "image.png": png(brut, *taille),
        }
        fichiers.update((nom, octets) for nom, octets, _t, _s, _d in avant)
        if texte is not None:
            fichiers["partie.json"] = texte.encode("utf-8")
        return fichiers

    return faire


# --- la partie ----------------------------------------------------------------------------------------


def lieu_de_la_partie(play) -> Lieu:
    """Ce que dit une partie a l'ecran (partie.Play)."""

    def date() -> str:
        return f"an {play.state.clock.year}, semaine {play.state.clock.week}"

    def lacher() -> None:
        play.let_go()
        if play.mp is None:
            glisse.hold(play.state)

    return Lieu(lambda: fiche_de_la_partie(play) | {"date_du_jeu": date()}, lambda: play.chat_text is not None, date, lacher, play.mp is not None)


def _ouvert(play) -> tuple[str, dict]:
    """(l'ecran du dessus, en mots ; tout ce qui est ouvert)."""
    ui, state = play.ui, play.state
    tout: dict = {}
    if play.settings.open:
        tout["réglages"] = True
    if play.menu_open:
        tout["menu"] = True
    if ui["event_open"] is not None:
        inst = events.find(state, ui["event_open"])
        tout["carte à décider"] = events.EVENTS[inst.event_id].title if inst is not None else str(ui["event_open"])
    if ui["situation_open"] is not None:
        inst = situations.find(state, ui["situation_open"])
        tout["crise"] = inst.sid if inst is not None else str(ui["situation_open"])
    if ui["found"] is not None:
        tout["fondation du village"] = ui["found"]
    if play.open_fight is not None:
        tout["combat"] = True
    grand = play.covering_screen()
    if grand is not None:
        tout["grand écran"] = grand
    if play.side_panel:
        tout["panneau"] = play.side_panel
    if play.pinned_hex is not None:
        tout["lieu épinglé"] = [play.pinned_hex.q, play.pinned_hex.r]
    if ui.get("tuto") is not None:
        tout["tutoriel"] = True
    if play.show_engine:
        tout["fiche du moteur (F3)"] = True
    dessus = next(iter(tout.items()), None)
    if dessus is None:
        return "la carte", tout
    return dessus[0] + (f" : {dessus[1]}" if dessus[1] is not True else ""), tout


def fiche_de_la_partie(play) -> dict:
    state, ck = play.state, play.state.clock
    ecran, ouvert = _ouvert(play)
    bande = state.bands.get(play.selected) if play.selected is not None else None
    unite = None
    if bande is not None:
        unite = {
            "numero": bande.id, "gens": bande.population, "lieu": [bande.position.q, bande.position.r], "peuple": bande.tribe_id,
            "chef": bande.leader.name if bande.leader is not None else "",
        }
    peuple = state.tribes.get(state.viewer)
    journal = log_of(state, state.viewer).entries[-JOURNAL:]
    # La vitesse et la pause AVANT la partie : son texte defait la semaine
    # commencee (Play.debug_text), rien de plus.
    out = {
        "ecran": ecran,
        "ouvert": ouvert,
        "carte": dict(MAP_MODES).get(play.renderer.map_mode, play.renderer.map_mode),
        "unite_choisie": unite,
        "camera": {"yaw": play.globe_yaw, "pitch": play.globe_pitch, "roll": play.globe_roll, "zoom": play.zoom},
        "vitesse": ck.speed,
        "pause": ck.paused,
        "raison_de_la_pause": [str(v) for v in play.pause_why] if play.pause_why is not None else None,
        "a_plusieurs": play.mp.role if play.mp is not None else None,
        "peuple": {"numero": state.viewer, "nom": peuple.name if peuple is not None else "", "couleur": list(peuple.color) if peuple is not None else []},
        "moteur": [texte for texte, _ton in play.engine_lines()],
        "journal": [{"date": f"an {e.year}, semaine {e.week}", "sorte": e.kind.value, "texte": e.text, "detail": e.detail} for e in journal],
    }
    out["semaine_absolue"] = state.tick_count
    try:
        out["partie"] = play.debug_text()
    except Exception as err:  # noqa: BLE001 : une partie qui ne se sauve pas est un defaut a dire, pas une fermeture
        out["partie_impossible"] = signalement.propre(f"{type(err).__name__} : {err}", noms=True)
    return out


# --- entrer dans le mode ----------------------------------------------------------------------------------


def allumer() -> None:
    global MODE
    MODE = Cloche()


def eteindre() -> None:
    global MODE
    MODE = None


def entrer(renderer, horloge, args) -> bool:
    """Au lancement (app.run) : rien sans --debug ; avec, le code (donne avec
    lui, ou demande a l'ecran). Bon : le mode s'allume. Rend False si le
    joueur ferme la fenetre."""
    eteindre()
    voulu, code = signalement.demande(args)
    if not voulu:
        return True
    if code and signalement.code_bon(code):
        allumer()
        return True
    return _demander_le_code(renderer, horloge, "Ce n'est pas le bon code. Réessayez, ou jouez sans le mode debug." if code else "")


def _demander_le_code(renderer, horloge, note: str = "") -> bool:
    """Le petit ecran du code, avant le titre."""
    champ = Champ(signalement.CODE_MAX)
    cadence = Cadence()
    places: dict = {}
    pygame.key.start_text_input()
    essai = False  # l'image « on verifie » d'abord, puis le calcul (0,4 s)
    while True:
        cadence.tick(horloge)
        if essai:
            essai = False
            if signalement.code_bon(champ.texte):
                allumer()
                return True
            note = "Ce n'est pas le bon code. Réessayez, ou jouez sans le mode debug."
            champ = Champ(signalement.CODE_MAX)
        for event in pygame.event.get():
            geste = None
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.VIDEORESIZE:
                renderer.screen = pygame.display.set_mode((event.w, event.h), pygame.RESIZABLE)
            elif event.type == pygame.TEXTINPUT:
                champ.ecrire(event.text)
            elif event.type == pygame.KEYDOWN:
                geste = {pygame.K_ESCAPE: "sans", pygame.K_RETURN: "valider", pygame.K_KP_ENTER: "valider"}.get(event.key)
                if geste is None:
                    champ.touche(event)
            elif event.type == pygame.KEYUP:
                champ.lache(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                geste = next((nom for nom, rect in places.items() if _dans(rect, *event.pos)), None)
            if geste == "sans":
                return True
            if geste == "valider" and champ.texte.strip():
                essai = True
        screen = renderer.screen
        places = _dessiner_le_code(screen, champ, "On vérifie..." if essai else note, essai)
        theme.end_frame(screen)
        pygame.display.flip()


def _dessiner_le_code(screen, champ, note: str, essai: bool) -> dict:
    w, h = screen.get_size()
    screen.fill(C.nuit)
    bw, bh = min(520, w - 20), 238
    bx, by = (w - bw) // 2, (h - bh) // 2
    theme.panel(screen, (bx, by, bw, bh), "pierre")
    theme.text(screen, "Mode debug", "h1", C.ocre_jaune, (bx + 28, by + 16))
    theme.text(screen, "Écrivez le code pour jouer avec la touche F8 « ça cloche ».", "petit", C.lin, (bx + 28, by + 54), bw - 56)
    champ.dessiner(screen, (bx + 28, by + 84, bw - 56, 40), 1, "Le code", "h3")
    if note:
        theme.text(screen, note, "petit", C.lin if essai else C.alerte, (bx + 28, by + 134), bw - 56)
    valider = (bx + bw - 28 - 170, by + bh - 54, 170, 36)
    sans = (valider[0] - 12 - 230, valider[1], 230, 36)
    mx, my = pygame.mouse.get_pos()
    theme.button(screen, sans, "Jouer sans debug", "second", True, _dans(sans, mx, my), key_hint="Échap")
    pret = bool(champ.texte.strip())
    theme.button(screen, valider, "Valider", "principal", pret, pret and _dans(valider, mx, my), key_hint="Entrée")
    return {"valider": valider, "sans": sans}
