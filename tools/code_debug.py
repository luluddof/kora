"""LE CODE DU MODE DEBUG (Kora.exe --debug : cloche.py, signalement.py).

    python tools/code_debug.py            demande un nouveau code (rien : il en tire un)
    python tools/code_debug.py --tirer    en tire un, sans rien demander

Le depot est PUBLIC : le code n'y est jamais. L'outil change, dans
src/kora/signalement.py, le sel et l'empreinte lente (CODE_SEL,
CODE_EMPREINTE), et ecrit le code en clair dans code-debug.txt, a la racine
de cette copie, que git ignore. Il ne le montre pas a l'ecran : on lit le
fichier. Les exe deja construits gardent leur ancien code ; un nouveau code
vaut a la prochaine construction.
"""

from __future__ import annotations

import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.kora import signalement  # noqa: E402

SOURCE = ROOT / "src" / "kora" / "signalement.py"
CLAIR = ROOT / "code-debug.txt"


def tirer() -> str:
    """Un code de CODE_LONGUEUR signes faciles a lire et a taper."""
    return "".join(secrets.choice(signalement.CODE_LETTRES) for _ in range(signalement.CODE_LONGUEUR))


def poser(code: str, source: Path = SOURCE, clair: Path = CLAIR) -> None:
    """Le nouveau code : son sel et son empreinte dans le source, lui dans
    le fichier que git ignore."""
    ecrit = signalement.code_ecrit(code)
    if len(ecrit) < signalement.CODE_LONGUEUR:
        raise SystemExit(f"Un code a au moins {signalement.CODE_LONGUEUR} lettres ou chiffres.")
    sel = secrets.token_hex(16)
    empreinte = signalement.empreinte(ecrit, sel, signalement.CODE_TOURS)
    texte = source.read_text(encoding="utf-8")
    for nom, valeur in (("CODE_SEL", sel), ("CODE_EMPREINTE", empreinte)):
        texte, n = re.subn(rf'^{nom} = "[0-9a-f]*"$', f'{nom} = "{valeur}"', texte, flags=re.MULTILINE)
        if n != 1:
            raise SystemExit(f"{nom} introuvable dans {source.name} : rien n'est change.")
    clair.write_text(f"{ecrit}\n", encoding="utf-8")
    source.write_text(texte, encoding="utf-8", newline="\n")


def main(argv) -> int:
    code = ""
    if "--tirer" not in argv:
        code = input("Nouveau code (Entrée : il est tiré au hasard) : ").strip()
    poser(code or tirer())
    print(f"Le code est changé. En clair, ici seulement : {CLAIR.name}, à la racine de cette copie (git l'ignore).")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
