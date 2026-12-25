"""LES SIGNALEMENTS « CA CLOCHE » (la touche F8 du mode debug : cloche.py),
relus par une session de travail.

    python tools/signalements.py liste [DOSSIER]
        chaque signalement, le plus recent d'abord : sa date, sa version, son
        ecran, sa phrase
    python tools/signalements.py ouvrir NOM [OU] [--de DOSSIER]
        le deplie dans OU/NOM (par defaut : le dossier temporaire de la
        machine) et dit l'essentiel ; NOM : un nom de la liste (ou son
        debut), ou le chemin d'un zip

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

import json
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

PERMIS = re.compile(r"(?:image\.png|partie\.json|signalement\.json|avant/\d{2}\.jpg)\Z")
FICHIERS_MAX = 40
ZIP_MAX = 64 * 1024 * 1024
FICHIER_MAX = 64 * 1024 * 1024
TOTAL_MAX = 160 * 1024 * 1024
FICHE_MAX = 4 * 1024 * 1024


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
    out += ["", "Les derniers gestes (secondes avant l'appui) :"]
    for g in _liste(fiche.get("gestes"))[-15:]:
        reste = ", ".join(str(v) if cle == "touche" else f"{cle} {v}" for cle, v in g.items() if cle not in ("secondes", "geste"))
        out.append(f"  {dit(g.get('secondes'), 12)} s  {dit(g.get('geste'), 60)}{'  ' + dit(reste, 160) if reste else ''}")
    out += ["", "Le journal :"]
    out += [f"  {dit(e.get('date'), 40)} : {dit(e.get('texte'), 300)}" for e in _liste(fiche.get("journal"))[-10:]]
    erreur = fiche.get("derniere_erreur")
    if isinstance(erreur, dict):
        lignes = [dit(x, 300) for x in str(erreur.get("texte", "")).splitlines()]
        out += ["", f"La dernière erreur (kora_erreur.txt, {dit(erreur.get('date'), 30)}) :"] + [f"  {x}" for x in lignes[-12:]]
    return "\n".join(out)


def trouver(nom: str, dossier: Path) -> Path | None:
    direct = Path(nom)
    if direct.suffix == ".zip" and direct.is_file():
        return direct
    return next((c for c in sorted(Path(dossier).glob("*.zip"), reverse=True) if c.stem == nom or c.stem.startswith(nom) or c.name == nom), None)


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
        chemin = trouver(args[1], dossier)
        if chemin is None:
            print(f"Pas de signalement « {args[1]} » dans {dossier}")
            return 1
        try:
            cible, fiche = deplier(chemin, Path(args[2]) if len(args) == 3 else Path(tempfile.gettempdir()) / "kora-signalements")
        except Refus as err:
            print(f"REFUSÉ, rien n'est déplié : {dit(err, 200)}")
            return 1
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
