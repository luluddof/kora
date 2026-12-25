import sys
import traceback

if __name__ == "__main__":
    try:
        from src.kora import essai

        # KORA_ESSAI=hote|ami : l'essai du multijoueur sans fenetre
        # (tools/essai_reseau.py --exe) ; sinon, le jeu.
        if not essai.from_env():
            from src.kora.app import run

            # --debug (cloche.py) : le mode debug, avec son code ; tout autre
            # argument est ignore.
            run(sys.argv[1:])
    except Exception:
        # L'exe n'a pas de console : l'erreur est ecrite a cote des sauvegardes
        # (%APPDATA%\Kora\kora_erreur.txt), pour qu'on sache pourquoi il s'est ferme.
        from src.kora import __version__
        from src.kora.persist import default_save_path

        path = default_save_path().parent.parent / "kora_erreur.txt"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"Kora {__version__}\n\n" + traceback.format_exc(), encoding="utf-8")
        except OSError:
            pass
        raise
