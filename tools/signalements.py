"""LES SIGNALEMENTS « CA CLOCHE » (la touche F8 du mode debug : cloche.py),
relus par une session de travail.

    python tools/signalements.py liste [DOSSIER]
        chaque signalement, le plus recent d'abord : sa date, sa version, son
        ecran, sa phrase
    python tools/signalements.py ouvrir NOM [OU] [--de DOSSIER]
        le deplie dans OU/NOM (par defaut : le dossier temporaire de la
        machine) et dit l'essentiel ; NOM : un nom de la liste, un bout de
        ce nom (20h57m57 ; s'il en designe plusieurs, l'outil les liste et
        n'ouvre rien), ou le chemin d'un zip

CE QU'IL Y A DEDANS : image.png (l'ecran a l'appui), avant/ (les secondes
d'avant), gestes/ (l'ecran juste avant chacun des derniers clics et touches),
partie.json (la partie a l'appui), partie_avant.json (celle d'avant le dernier
choix ou le dernier ordre : les "ordres" de signalement.json, rejoues dessus,
refont le defaut), signalement.json. Et, fait ici : souris/, les memes images
avec la place de la souris et des clics (1 : le dernier) ; les originales ne
sont pas touchees.

DOSSIER : %APPDATA%\\Kora\\signalements par defaut (ceux du joueur). On lit, on
n'y ecrit jamais.

UN ZIP PEUT VENIR D'UN INCONNU (un testeur, Discord) : seuls les fichiers
qu'un signalement contient se deplient, sous leur nom exact (PERMIS) ; un
zip trop gros, trop plein ou qui ment sur sa taille est refuse en entier ;
son texte se lit comme du json, rien ne s'execute, et ce qui s'affiche n'a
pas de signe de commande du terminal. partie.json se rejoue par une COPIE :
python tools/partie_pilotee.py lancer DOSSIER .../partie.json
"""

from __future__ import annotations

import io
import json
import math
import os
import re
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

PERMIS = re.compile(r"(?:image\.png|partie(?:_avant)?\.json|signalement\.json|(?:avant|gestes)/\d{2}\.jpg)\Z")
FICHIERS_MAX = 40
ZIP_MAX = 64 * 1024 * 1024
FICHIER_MAX = 64 * 1024 * 1024
TOTAL_MAX = 160 * 1024 * 1024
FICHE_MAX = 4 * 1024 * 1024
# Une image a marquer : tant de points au plus (elle se lit en entier).
POINTS_MAX = 24_000_000


class Refus(Exception):
    """Ce zip n'est pas un signalement, ou il est piege."""


def dossier_du_joueur() -> Path:
    return Path(os.environ.get("APPDATA") or Path.home()) / "Kora" / "signalements"


def _lire(z: zipfile.ZipFile, info: zipfile.ZipInfo, most: int) -> bytes:
    """Un fichier du zip, `most` octets au plus : la taille annoncee peut
    mentir, on compte ce qui sort."""
    with z.open(info) as f:
        octets = f.read(most + 1)
    if len(octets) > most:
        raise Refus(f"{info.filename!r} est trop gros")
    return octets


def verifier(z: zipfile.ZipFile) -> list:
    """Les fichiers du zip, tous attendus ; sinon Refus."""
    infos = z.infolist()
    if len(infos) > FICHIERS_MAX:
        raise Refus(f"{len(infos)} fichiers (au plus {FICHIERS_MAX})")
    noms = [i.filename for i in infos]
    # orig_filename : le nom tel qu'il est ecrit dans le zip (zipfile le
    # raccourcit a un zero, et change ses barres).
    intrus = [n for i in infos for n in (i.filename, i.orig_filename) if not PERMIS.match(n)]
    if intrus:
        raise Refus(f"un fichier inattendu : {intrus[0][:80]!r}")
    if len(set(noms)) != len(noms):
        raise Refus("deux fichiers du meme nom")
    if any(i.flag_bits & 0x1 for i in infos):
        raise Refus("un fichier chiffre")
    if any((i.external_attr >> 16) & 0o170000 == 0o120000 for i in infos):
        raise Refus("un lien")
    if any(i.file_size > FICHIER_MAX for i in infos) or sum(i.file_size for i in infos) > TOTAL_MAX:
        raise Refus("trop gros une fois deplie")
    if "signalement.json" not in noms:
        raise Refus("pas de signalement.json")
    return infos


def _fiche(z: zipfile.ZipFile) -> dict:
    try:
        fiche = json.loads(_lire(z, z.getinfo("signalement.json"), FICHE_MAX).decode("utf-8"))
    except (ValueError, RecursionError) as err:
        raise Refus(f"signalement.json ne se lit pas ({type(err).__name__})") from None
    if not isinstance(fiche, dict):
        raise Refus("signalement.json n'est pas une fiche")
    return fiche


def _ouvrir(chemin: Path) -> zipfile.ZipFile:
    if chemin.stat().st_size > ZIP_MAX:
        raise Refus(f"un zip de plus de {ZIP_MAX // 2 ** 20} Mo")
    return zipfile.ZipFile(chemin)


def lire(chemin: Path) -> dict:
    """La fiche d'un signalement (signalement.json), le zip verifie."""
    try:
        with _ouvrir(Path(chemin)) as z:
            verifier(z)
            return _fiche(z)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, NotImplementedError, EOFError, OSError, RuntimeError) as err:
        raise Refus(f"le zip ne se lit pas ({type(err).__name__})") from None


def deplier(chemin: Path, ou: Path) -> tuple[Path, dict]:
    """Le signalement dans ou/<son nom> (un dossier neuf) ; rend (le
    dossier, la fiche). Tout se lit et se verifie AVANT d'ecrire."""
    chemin = Path(chemin)
    contenu, total = {}, 0
    try:
        with _ouvrir(chemin) as z:
            for info in verifier(z):
                octets = _lire(z, info, FICHIER_MAX)
                total += len(octets)
                if total > TOTAL_MAX:
                    raise Refus("trop gros une fois deplie")
                contenu[info.filename] = octets
            fiche = _fiche(z)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, NotImplementedError, EOFError, OSError, RuntimeError) as err:
        raise Refus(f"le zip ne se lit pas ({type(err).__name__})") from None
    cible = Path(ou) / re.sub(r"[^\w-]", "_", chemin.stem)
    n = 2
    while cible.exists():
        cible = Path(ou) / (re.sub(r"[^\w-]", "_", chemin.stem) + f"-{n}")
        n += 1
    for nom, octets in contenu.items():
        fichier = cible / nom
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_bytes(octets)
    return cible, fiche


# --- la souris et les clics, sur une copie des images ------------------------------------


def _taille(octets: bytes) -> tuple[int, int] | None:
    """La taille qu'annonce un PNG ou un JPEG, sans le decoder."""
    if octets[:8] == b"\x89PNG\r\n\x1a\n" and len(octets) > 24:
        return struct.unpack(">II", octets[16:24])
    i = 2
    while octets[:2] == b"\xff\xd8" and i + 9 < len(octets) and octets[i] == 0xFF:
        if octets[i + 1] in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", octets[i + 5: i + 9])
            return w, h
        i += 2 + struct.unpack(">H", octets[i + 2: i + 4])[0]
    return None


def _nombre(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and abs(v) < 1e6 else None


def _point(v) -> tuple[float, float] | None:
    if not isinstance(v, list) or len(v) != 2:
        return None
    x, y = _nombre(v[0]), _nombre(v[1])
    return (x, y) if x is not None and y is not None else None


def _dire_le_geste(g: dict) -> str:
    sur = g.get("sur") if isinstance(g.get("sur"), dict) else {}
    chose = [f"bouton « {sur['bouton']} »"] if sur.get("bouton") else []
    chose += [str(sur[k]) for k in ("vise", "dans") if sur.get(k)]
    touche = f" {g['touche']}" if g.get("touche") else ""
    return dit(f"{g.get('geste', '?')}{touche}{' : ' + ', '.join(chose) if chose else ''}", 110)


def marquer(octets: bytes, echelle: tuple, souris, clics: list, note: str) -> bytes | None:
    """Une copie de l'image (PNG) : une fleche a la place de la souris, un
    rond numerote par clic (1 : le dernier ; un trait pour un glisser), et
    dessous, hors de l'image, ce que chacun etait. None : une image qui ne se
    lit pas. souris : (x, y) ou None ; clics : [(x, y, de ou None, mots)]."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    import pygame

    taille = _taille(octets)
    if taille is None or min(taille) < 1 or taille[0] * taille[1] > POINTS_MAX:
        return None
    pygame.font.init()
    try:
        image = pygame.image.load(io.BytesIO(octets), "image.png" if octets[:1] == b"\x89" else "image.jpg")
    except pygame.error:
        return None
    w, h = image.get_size()
    if w < 800:  # une petite image : agrandie, les marques cachent moins
        image, echelle = pygame.transform.smoothscale(image, (w * 2, h * 2)), (echelle[0] * 2, echelle[1] * 2)
        w, h = image.get_size()
    police, gras = pygame.font.Font(None, 20), pygame.font.Font(None, 22)
    lignes = [note, *(f"{k + 1} : {mots}" for k, (_x, _y, _de, mots) in enumerate(clics))]
    out = pygame.Surface((max(w, 900), h + 8 + 18 * len(lignes)))
    out.fill((20, 20, 24))
    out.blit(image, (0, 0))
    out.set_clip((0, 0, w, h))
    vif, noir = (255, 60, 200), (0, 0, 0)
    a = lambda x, y: (round(x * echelle[0]), round(y * echelle[1]))  # noqa: E731
    for k in reversed(range(len(clics))):
        x, y, de, _mots = clics[k]
        px, py = a(x, y)
        if de is not None:
            pygame.draw.line(out, noir, a(*de), (px, py), 4)
            pygame.draw.line(out, vif, a(*de), (px, py), 2)
        for rayon, epais, teinte in ((14, 4, noir), (13, 2, vif)):
            pygame.draw.circle(out, teinte, (px, py), rayon, epais)
        mot = gras.render(str(k + 1), True, (255, 255, 255), noir)
        out.blit(mot, (px + 12, py - 24))
    if souris is not None:
        px, py = a(*souris)
        fleche = [(px, py), (px, py + 20), (px + 5, py + 16), (px + 9, py + 24), (px + 12, py + 22), (px + 9, py + 15), (px + 15, py + 15)]
        pygame.draw.polygon(out, (255, 255, 0), fleche)
        pygame.draw.polygon(out, noir, fleche, 2)
    out.set_clip(None)
    for k, texte in enumerate(lignes):
        out.blit(police.render(texte, True, (235, 235, 235)), (6, h + 6 + 18 * k))
    sortie = io.BytesIO()
    pygame.image.save(out, sortie, "a.png")
    return sortie.getvalue()


CLICS_VUS = 6


def marquer_tout(cible: Path, fiche: dict) -> int:
    """souris/ : image.png, avant-NN.png et geste-NN.png (dans l'ordre de
    signalement.json), chacune avec la
    souris a son moment et les clics faits juste avant (sur une image d'avant :
    ceux des deux secondes d'avant elle ; sur celle d'un geste : ce geste).
    Rend le nombre d'images faites."""
    ecran = _point(fiche.get("taille_de_l_ecran"))
    if ecran is None or min(ecran) < 1:
        return 0
    clics = []
    for g in _liste(fiche.get("gestes")):
        place, t = _point(g.get("place")), _nombre(g.get("secondes"))
        if place is not None and t is not None and str(g.get("geste", "")).startswith(("clic", "glissé")):
            clics.append((t, g, place))
    clics.sort(key=lambda c: -c[0])

    def _avant(t: float) -> str:
        return f"{max(0.0, -t):.1f} s avant l'appui"

    def ronds(ceux) -> list:
        return [(*place, _point(g.get("de")), f"{_avant(t)} : {_dire_le_geste(g)}") for t, g, place in ceux[:CLICS_VUS]]

    souris = _point(fiche.get("souris"))
    faire = [("image.png", "image", souris, ronds(clics), "L'écran à l'appui sur F8. Flèche : la souris.")]
    for a in _liste(fiche.get("avant")):
        t = _nombre(a.get("secondes"))
        if t is not None:
            ceux = [c for c in clics if t - 2.0 <= c[0] <= t]
            faire.append((str(a.get("image")), "avant", _point(a.get("souris")), ronds(ceux), _avant(t)))
    for g in _liste(fiche.get("gestes")):
        t, place = _nombre(g.get("secondes")), _point(g.get("place"))
        if g.get("image") and t is not None:
            faire.append((str(g["image"]), "geste", None, ronds([(t, g, place)]) if place else [], f"L'écran juste avant ce geste, {_avant(t)} : {_dire_le_geste(g)}"))
    faites, compte = 0, {}
    for nom, sorte, fleche, ceux, note in faire[: FICHIERS_MAX]:
        # Deux moments peuvent partager un fichier (un ecran qui n'a pas
        # change) : chacun a son image marquee, numerotee dans son ordre.
        compte[sorte] = compte.get(sorte, 0) + 1
        source = cible / nom
        if not PERMIS.match(nom) or nom.endswith(".json") or not source.is_file():
            continue
        octets = source.read_bytes()
        taille = _taille(octets)
        if taille is None:
            continue
        marquee = marquer(octets, (taille[0] / ecran[0], taille[1] / ecran[1]), fleche, ceux, note)
        if marquee is not None:
            fichier = cible / "souris" / (f"{sorte}.png" if sorte == "image" else f"{sorte}-{compte[sorte]:02d}.png")
            fichier.parent.mkdir(exist_ok=True)
            fichier.write_bytes(marquee)
            faites += 1
    return faites


# --- dire -----------------------------------------------------------------------------


def dit(chose, most: int = 2000) -> str:
    """Un texte du zip, sans signe de commande (un terminal les suivrait)."""
    texte = "".join(c if c.isprintable() else " " for c in str(chose))
    return texte if len(texte) <= most else texte[:most] + "..."


def lister(dossier: Path) -> list:
    """[(chemin, fiche ou None, pourquoi)], le plus recent d'abord."""
    out = []
    for chemin in Path(dossier).glob("*.zip"):
        try:
            out.append((chemin, lire(chemin), ""))
        except Refus as err:
            out.append((chemin, None, str(err)))
    out.sort(key=lambda it: (str((it[1] or {}).get("quand", "")), it[0].stat().st_mtime), reverse=True)
    return out


def ligne(chemin: Path, fiche: dict | None, pourquoi: str) -> str:
    if fiche is None:
        return f"{dit(chemin.stem, 80)}\n    REFUSÉ : {dit(pourquoi, 200)}"
    jeu = f" · {dit(fiche['date_du_jeu'], 40)}" if fiche.get("date_du_jeu") else ""
    phrase = dit(fiche.get("phrase") or "(sans phrase)", 700)
    return f"{dit(chemin.stem, 80)}\n    {dit(fiche.get('quand'), 30)} · version {dit(fiche.get('version'), 20)} · {dit(fiche.get('ecran'), 80)}{jeu}\n    « {phrase} »"


def _liste(chose) -> list:
    return [x for x in chose if isinstance(x, dict)] if isinstance(chose, list) else []


def resume(fiche: dict) -> str:
    """L'essentiel d'une fiche, en quelques lignes."""
    out = [f"« {dit(fiche.get('phrase') or '(sans phrase)')} »", ""]
    for cle, mot in (
        ("quand", "Le"), ("version", "Version"), ("ecran", "Écran"), ("ouvert", "Ouvert"), ("carte", "Carte"), ("date_du_jeu", "Date du jeu"),
        ("vitesse", "Vitesse"), ("pause", "Pause"), ("raison_de_la_pause", "Raison de la pause"), ("unite_choisie", "Unité choisie"),
        ("peuple", "Peuple"), ("a_plusieurs", "À plusieurs"), ("camera", "Caméra"), ("souris", "Souris"), ("taille_de_l_ecran", "Fenêtre"),
        ("carte_graphique", "Carte graphique"), ("style_de_carte", "Style de carte"), ("images_par_seconde", "Images par seconde (10 s)"),
        ("pire_image_ms", "Pire image (ms)"), ("fiche_impossible", "FICHE IMPOSSIBLE"), ("partie_impossible", "PARTIE IMPOSSIBLE À SAUVER"),
    ):
        if fiche.get(cle) not in (None, "", {}, []):
            out.append(f"{mot} : {dit(fiche[cle], 300)}")
    for b in _liste(fiche.get("bulles"))[:3]:
        lignes = b.get("texte") if isinstance(b.get("texte"), list) else []
        out.append(f"La bulle ouverte : {dit(' / '.join(str(x) for x in lignes), 600)}")
    for f in _liste(fiche.get("fiches_precedentes"))[-1:]:
        out.append(f"Une autre fiche F8 était ouverte de {dit(f.get('ouverte'), 12)} à {dit(f.get('fermee'), 12)} s ({'gardée' if f.get('gardee') else 'annulée'}) : les images d'avant elle le disent.")
    avant = fiche.get("partie_avant")
    if isinstance(avant, dict):
        out.append(f"partie_avant.json : {dit(avant.get('secondes'), 12)} s, semaine {dit(avant.get('semaine'), 12)}, juste avant l'ordre {dit(avant.get('ordre'), 120)}")
    ordres = _liste(fiche.get("ordres"))
    if ordres:
        out += ["", f"Les derniers ordres (semaine {dit(fiche.get('semaine_absolue'), 12)} à l'appui) :"]
        out += [f"  {dit(o.get('secondes'), 12)} s  semaine {dit(o.get('semaine'), 12)}  {dit(o.get('ordre'), 160)}" for o in ordres[-12:]]
    out += ["", "Les derniers gestes (secondes avant l'appui) :"]
    for g in _liste(fiche.get("gestes"))[-15:]:
        sur = g.get("sur") if isinstance(g.get("sur"), dict) else {}
        reste = ", ".join(str(v) if cle in ("touche", "image") else f"{cle} {v}" for cle, v in g.items() if cle not in ("secondes", "geste", "sur"))
        reste += "".join(f" | {cle} : {v}" for cle, v in sur.items())
        out.append(f"  {dit(g.get('secondes'), 12)} s  {dit(g.get('geste'), 60)}{'  ' + dit(reste, 420) if reste else ''}")
    out += ["", "Le journal :"]
    out += [f"  {dit(e.get('date'), 40)} : {dit(e.get('texte'), 300)}" for e in _liste(fiche.get("journal"))[-10:]]
    erreur = fiche.get("derniere_erreur")
    if isinstance(erreur, dict):
        lignes = [dit(x, 300) for x in str(erreur.get("texte", "")).splitlines()]
        out += ["", f"La dernière erreur (kora_erreur.txt, {dit(erreur.get('date'), 30)}) :"] + [f"  {x}" for x in lignes[-12:]]
    return "\n".join(out)


def trouver(nom: str, dossier: Path) -> list:
    """Les zips que ce nom designe, le plus recent d'abord : le chemin d'un
    zip, un nom entier, sinon un bout du nom."""
    direct = Path(nom)
    if direct.suffix == ".zip" and direct.is_file():
        return [direct]
    tous = sorted(Path(dossier).glob("*.zip"), reverse=True)
    exacts = [c for c in tous if nom in (c.stem, c.name)]
    return exacts or [c for c in tous if nom and nom.lower() in c.stem.lower()]


def main(argv) -> int:
    args = list(argv)
    dossier = dossier_du_joueur()
    if "--de" in args:
        i = args.index("--de")
        dossier = Path(args[i + 1])
        del args[i:i + 2]
    if args[:1] == ["liste"] and len(args) <= 2:
        dossier = Path(args[1]) if len(args) == 2 else dossier
        rangs = lister(dossier)
        print(f"{len(rangs)} signalement{'s' if len(rangs) > 1 else ''} dans {dossier}\n")
        print("\n\n".join(ligne(*r) for r in rangs))
        return 0
    if args[:1] == ["ouvrir"] and len(args) in (2, 3):
        trouves = trouver(args[1], dossier)
        if not trouves:
            print(f"Pas de signalement « {args[1]} » dans {dossier}")
            return 1
        if len(trouves) > 1:
            print(f"{len(trouves)} signalements répondent à « {args[1]} », rien n'est ouvert. Lequel ?\n")
            for c in trouves:
                try:
                    print(ligne(c, lire(c), ""))
                except Refus as err:
                    print(ligne(c, None, str(err)))
            return 1
        (chemin,) = trouves
        try:
            cible, fiche = deplier(chemin, Path(args[2]) if len(args) == 3 else Path(tempfile.gettempdir()) / "kora-signalements")
        except Refus as err:
            print(f"REFUSÉ, rien n'est déplié : {dit(err, 200)}")
            return 1
        marquer_tout(cible, fiche)
        print(resume(fiche))
        print(f"\nDéplié dans : {cible}")
        for f in sorted(p for p in cible.rglob("*") if p.is_file()):
            print(f"  {f.relative_to(cible).as_posix()}  {f.stat().st_size // 1024} Ko")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
