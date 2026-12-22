"""Mes extractions (copie du kit, mes dossiers) :
  python extraire_moi.py zoom 1 5 9 13          des images du zoom (sur 16, de 1.6 a 4.0), partie an20, 960x540
  python extraire_moi.py vue PARTIE NOM ZOOM X Y   le village du joueur pose en (X, Y) de l'ecran"""
import math, sys
from pathlib import Path
ICI = Path(__file__).resolve().parent; src = (ICI.parent / "kit/extraire.py").read_text(encoding="utf-8"); mode, args = sys.argv[1], sys.argv[2:]
src = src.replace("ICI = Path(__file__).resolve().parent.parent", f"ICI = Path({str(ICI)!r})").replace('cache = ICI / "vues"', 'cache = ICI.parent / "vues"')
if mode == "zoom": src = src.replace("W, H, SS = 1536, 864, 2", "W, H, SS = 960, 540, 2")
A, B = src.split("for _ in range(4):\n    for k in (\"jetons\"", 1); B = "for _ in range(4):\n    for k in (\"jetons\"" + B
partie = "an20" if mode == "zoom" else args[0]
sys.argv = ["x", str(ICI.parent / "parties" / f"{partie}.json"), "x", "1.6", "village:"]
g = {"__name__": "x", "__file__": str(ICI / "x.py")}; exec(compile(A, "A", "exec"), g); play = g["play"]; B = compile(B, "B", "exec")
def zoomer(z):
    for k in ("zoom", "zoom_goal", "zoom_to", "zoom_left"):
        if hasattr(play, k): setattr(play, k, z)
if mode == "zoom":
    for i in args: i = int(i); zoomer(1.6 * (4.0 / 1.6) ** ((i - 1) / 15)); g["nom"] = f"zoom_{i:02d}"; g["obj"]["noms"].clear(); exec(B, g)
else:
    nom, z, X, Y = args[1], float(args[2]), float(args[3]), float(args[4]); zoomer(z); g["nom"] = nom; W, H = g["W"], g["H"]
    for _ in range(3): play._frame(1 / 60)
    st = g["st"]; site = next(s for s in st.sites.values() if s.kind == "village" and s.tribe_id == st.viewer); lon, lat = play.globe_yaw * -1, play.globe_pitch
    w = (math.cos(lat) * math.sin(lon), math.sin(lat), math.cos(lat) * math.cos(lon))
    def ou(yaw, pitch):
        _, _, _, cx, cy, f, d = g["got"]["cam"]; q = g["globe_draw"]._screen_of(*w, (yaw, pitch, 0.0, cx, cy, f, d)); return float(q[0]), float(q[1])
    yaw, pitch = -lon, lat
    for _ in range(20):
        x, y = ou(yaw, pitch); e = 1e-4; ax = (ou(yaw + e, pitch)[0] - x) / e; by = (ou(yaw, pitch + e)[1] - y) / e; yaw += (X - x) / ax; pitch += (Y - y) / by
    play.globe_yaw, play.globe_pitch = yaw, pitch; exec(B, g)
