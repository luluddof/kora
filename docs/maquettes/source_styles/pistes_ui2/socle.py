"""Le socle : charger une partie (copie), dessiner une image du jeu, et NOTER
tout ce qui s'ecrit a l'ecran (mots, tailles, places) pour le mesurer."""
import json, os, re, sys, tempfile
os.environ["SDL_VIDEODRIVER"] = "dummy"; os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = "."
sys.path.insert(0, ROOT); sys.path.insert(0, ROOT + "/tools"); sys.dont_write_bytecode = True
from pathlib import Path
import pygame
from src.kora import app, partie, persist, planets, theme
from src.kora.render import Renderer
from src.kora.theme import C
import carte_couverte
W, H = 1536, 864
ICI = Path(__file__).resolve().parent
PARTIES = ICI.parent / "parties"
SORTIE = Path(ROOT) / "docs/maquettes/interface2"
TMP = Path(tempfile.gettempdir()) / "kora-maquettes"
TMP.mkdir(exist_ok=True)
persist.default_save_path = lambda: TMP / "kora.json"
_ecrit = {}
_rendu = theme.Police.render
def _render(self, text, aa, color, *a, **k):
    s = _rendu(self, text, aa, color, *a, **k); _ecrit[id(s)] = (str(text), int(self.point_size), s, tuple(color)[:3]); return s
theme.Police.render = _render
class Ecran(pygame.Surface):
    """L'ecran qui note : chaque texte pose (texte, hauteur, x, y, w, h)."""
    def noter(self): self.textes = []
    def blit(self, src, dest=(0, 0), area=None, special_flags=0):
        e = _ecrit.get(id(src))
        if e and e[2] is src and getattr(self, "textes", None) is not None and e[0].strip():
            x, y = (dest[0], dest[1]); c = self.get_clip(); w, h = src.get_size()
            if x < c.right and y < c.bottom and x + w > c.x and y + h > c.y: self.textes.append((e[0], e[1], int(x), int(y), w, h, e[3]))
        return super().blit(src, dest, area, special_flags)
    def blits(self, seq, doreturn=1):
        return [self.blit(*s) for s in seq]
def jeu(nom):
    pygame.init(); pygame.display.set_mode((W, H))
    ecran = Ecran((W, H)); ecran.noter()
    pygame.display.get_surface = lambda: ecran
    pygame.display.flip = lambda *a: None
    guet = carte_couverte.Watch().install()
    r = Renderer(ecran)
    save = PARTIES / f"{nom}.json"
    d = json.loads(save.read_text(encoding="utf-8")); pid = (d.get("map") or {}).get("id") or d.get("planet") or "aurane"
    st, view = persist.load_game(save, planets.load(pid))
    boot = app._start_view(st, view.get("selected"), W, H)
    play = partie.Play(r, pygame.time.Clock(), boot, save_path=str(TMP / "x.json"))
    play.sw, play.sh = W, H
    pygame.event.get = lambda *a, **k: []
    pygame.mouse.get_pos = lambda: (3, 3)
    r.guet = guet
    return st, play, r
def image(play, r, n=3, dt=1 / 60):
    for _ in range(n):
        play.now += dt; r.screen.noter(); play._frame(dt)
    return r.screen
MOT = re.compile(r"[A-Za-zÀ-ÿœŒ]+(?:['’][A-Za-zÀ-ÿœŒ]+)?")
NOMBRE = re.compile(r"\d+(?:[  .,]\d+)*")
def mesurer(ecran, dans=None):
    vus = set(); mots = nombres = 0; tailles = {}
    for t, h, x, y, w, hh, c in ecran.textes:
        cle = (t, x // 3, y // 3)
        if cle in vus or (dans and not pygame.Rect(dans).collidepoint(x + w / 2, y + hh / 2)): continue
        vus.add(cle)
        m = [k for k in MOT.findall(t) if len(k) > 1 or k.lower() in ("à", "y", "a")]; n = NOMBRE.findall(t)
        mots += len(m); nombres += len(n); tailles[h] = tailles.get(h, 0) + len(m) + len(n)
    return mots, nombres, tailles
# --- LA CARTE SEULE (sans interface), centree ou l'on veut -----------------------------
import math
from src.kora import globe, points, render, render_battle, render_fiche, render_objectifs, render_situations, render_tutoriel, screens
_NUE = False
def _taire(objet, nom):
    vrai = getattr(objet, nom)
    def f(*a, **k): return None if _NUE else vrai(*a, **k)
    setattr(objet, nom, f)
for _n in ("draw_hud", "draw_map_modes", "draw_toasts", "draw_inspect", "draw_band_card", "draw_under_tabs", "draw_side", "draw_hover", "draw_card_tip", "draw_polity_labels", "draw_map_menu", "draw_advice_marks", "_draw_finder", "draw_path"): _taire(Renderer, _n)
for _o, _n in ((render_objectifs, "draw_column"), (render_objectifs, "draw_alert_tip"), (render_battle, "draw"), (render_situations, "draw_banner"), (screens, "draw"), (render_tutoriel, "draw")): _taire(_o, _n)
_tags = Renderer._place_tags
Renderer._place_tags = lambda self, tags, *a: [] if _NUE else _tags(self, tags, *a)
_seen = {}
_dessine = Renderer.draw
ECHELLE = [0.0, 0.0]
def place(st, depuis, x, y, lieu):
    """Ou tombe un lieu qui n'a pas de jeton visible, quand `depuis` est en (x, y)."""
    a, b = (globe.lonlat_from_offset(*points.to_colrow(*points.site_point(q)), st.world.width, st.world.height) for q in (depuis, lieu))
    return x + ECHELLE[0] * (b[0] - a[0]), y - ECHELLE[1] * (b[1] - a[1])
def carte(st, play, r, lieu, x, y, zoom=None, vers=None):
    """Une image de la carte seule, le lieu (site ou bande) pose en (x, y)."""
    global _NUE
    u, v = points.site_point(lieu) if hasattr(lieu, "kind") and hasattr(lieu, "hex") else points.point_of(st.world, lieu)
    lon, lat = globe.lonlat_from_offset(*points.to_colrow(u, v), st.world.width, st.world.height)
    if zoom:
        for k in ("zoom", "zoom_goal", "zoom_to"):
            if hasattr(play, k): setattr(play, k, zoom)
    from src.kora.partie import fresh_ui
    play.ui = fresh_ui(); play.side_panel = None; _NUE = True
    bande = next(b for b in st.bands.values() if b.id == (lieu.data.band if hasattr(lieu, "data") else lieu.id))
    yaw, pitch = -lon, lat
    for _ in range(6):
        play.globe_yaw, play.globe_pitch, play.globe_roll = yaw, pitch, 0.0
        image(play, r, 1); sx, sy, _rad = r.pawn_spots[bande.id]
        if abs(sx - x) < 1 and abs(sy - y) < 1: break
        play.globe_yaw = yaw + 0.01; image(play, r, 1); px = (r.pawn_spots[bande.id][0] - sx) / 0.01
        play.globe_yaw = yaw; play.globe_pitch = pitch + 0.01; image(play, r, 1); py = (r.pawn_spots[bande.id][1] - sy) / 0.01
        yaw += (x - sx) / px; pitch += (y - sy) / py; ECHELLE[:] = [px, py]
    if vers is not None:  # un lieu sans jeton visible : on s'y rend depuis le premier
        bx, by = place(st, lieu, x, y, vers); yaw += (x - bx) / ECHELLE[0]; pitch += (y - by) / ECHELLE[1]
    play.globe_yaw, play.globe_pitch = yaw, pitch
    r._gpu_key = None; image(play, r, 2); _NUE = False
    r.screen.noter(); r.screen.pose = []
    return dict(r.pawn_spots)
