"""Une vue du jeu en COUCHES (un « G-buffer ») pour dessiner des styles.
python extraire.py PARTIE.json NOM [zoom] [lon lat en degres : centre] [dx dy]
Ecrit vues/NOM.npz (couches a 2x : 3072x1728), vues/NOM.json (objets, en pixels 1x),
vues/NOM_jeu.png (l'ecran du jeu aujourd'hui)."""
import json, math, os, sys, time
os.environ["SDL_VIDEODRIVER"] = "dummy"; os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = "."
sys.path.insert(0, ROOT)
from pathlib import Path
import numpy as np, pygame
from src.kora import app, chiefs, globe, globe_draw, look, mapgen, partie, persist, planets, points, render
from src.kora.render import Renderer
W, H, SS = 1536, 864, 2
ICI = Path(__file__).resolve().parent.parent
save, nom = Path(sys.argv[1]), sys.argv[2]
zoom = float(sys.argv[3]) if len(sys.argv) > 3 else None
centre = sys.argv[4] if len(sys.argv) > 4 else None
(ICI / "vues").mkdir(exist_ok=True)
pygame.init()
r = Renderer(pygame.display.set_mode((W, H)))
_d = json.loads(save.read_text(encoding="utf-8")); pid = (_d.get("map") or {}).get("id") or _d.get("planet") or "aurane"; print("planete", pid)
st, view = persist.load_game(save, planets.load(pid))
st.pid = pid
boot = app._start_view(st, view.get("selected"), W, H)
play = partie.Play(r, pygame.time.Clock(), boot, save_path=str(ICI / "vues" / "x.json"))
play.sw, play.sh = W, H
pygame.event.get = lambda *a, **k: []
pygame.mouse.get_pos = lambda: (3, 3)
print({k: v for k, v in vars(play).items() if isinstance(v, (int, float)) and any(s in k for s in ("yaw", "pitch", "zoom", "roll"))})
if zoom: 
    for k in ("zoom", "zoom_goal", "zoom_to"):
        if hasattr(play, k): setattr(play, k, zoom)
if centre:
    if centre.startswith("village:") or centre.startswith("bande:"):
        kind, name = centre.split(":")
        if kind == "village":
            site = next(s for s in st.sites.values() if s.name == name) if name else next(s for s in st.sites.values() if s.kind == "village" and s.tribe_id == st.viewer)
            u, v = points.site_point(site)
        else:
            band = next(b for b in st.bands.values() if b.tribe_id == st.viewer)
            u, v = points.point_of(st.world, band)
        lon, lat = globe.lonlat_from_offset(*points.to_colrow(u, v), st.world.width, st.world.height)
    else:
        lon, lat = (math.radians(float(x)) for x in centre.split(","))
    play.globe_yaw, play.globe_pitch = -lon, lat
# --- ce que le jeu dessine, note en passant
obj = {"rivieres": [], "jetons": [], "villages": [], "camps": [], "etiquettes": [], "noms": []}
got = {}
lines0 = pygame.draw.lines
P = globe_draw.Planet
dr0 = P._draw_rivers
def _dr(self, screen, rr, cc, fog, *a):
    if len(rr):
        grid = np.frombuffer(self.world.rivers, dtype=np.uint8).reshape(self.height, self.width)
        obj["rivieres"].clear()
        class L:  # intercepte les traits
            pass
        def rec(s, col, closed, pts, w=1):
            obj["rivieres"].append({"pts": [(round(float(x), 1), round(float(y), 1)) for x, y in pts], "large": int(w), "vu": tuple(col)[2] > 150})
            return lines0(s, col, closed, pts, w)
        pygame.draw.lines = rec
        try: dr0(self, screen, rr, cc, fog, *a)
        finally: pygame.draw.lines = lines0
P._draw_rivers = _dr
draw0 = P.draw_rivers
def _d(self, screen, state, *a):
    got["cam"] = [float(x) for x in a]; got["planet"] = self
    return draw0(self, screen, state, *a)
P.draw_rivers = _d
def note(modname, key, order):
    f0 = getattr(render, modname)
    def f(surf, *a):
        obj[key].append(order(*a)); return f0(surf, *a)
    setattr(render, modname, f)
note("_draw_token", "jetons", lambda x, y, c, rad, *k: {"x": x, "y": y, "couleur": list(c)[:3], "r": rad, "genre": "clan"})
note("_draw_troop", "jetons", lambda x, y, c, rad, *k: {"x": x, "y": y, "couleur": list(c)[:3], "r": rad, "genre": "troupe"})
note("_draw_camp", "camps", lambda x, y, c, s, *k: {"x": x, "y": y, "couleur": list(c)[:3], "taille": s})
box0 = Renderer._draw_village_box
def _box(self, x, y, color, size, walled):
    obj["villages"].append({"x": x, "y": y, "couleur": list(color)[:3], "taille": size, "enceinte": int(walled), "souvenir": True})
    return box0(self, x, y, color, size, walled)
Renderer._draw_village_box = _box
icon0 = Renderer.draw_village_icon
def _icon(self, site, x, y, color, size):
    n = len(obj["villages"]); out = icon0(self, site, x, y, color, size); del obj["villages"][n:]
    b = st.bands.get(site.data.band)
    obj["villages"].append({"x": x, "y": y, "couleur": list(color)[:3], "taille": size, "enceinte": int(site.data.buildings.get("palissade", 0) or 0) if site.data.buildings else 0,
        "nom": site.name, "gens": int(b.population) if b else 0, "a_moi": site.tribe_id == st.viewer, "peuple": st.tribes[site.tribe_id].name, "batiments": dict(site.data.buildings), "monument": site.data.monument, "souvenir": False})
    return out
Renderer.draw_village_icon = _icon
ot0 = Renderer._outlined_text
def _ot(self, font, text, color, x, y, *a):
    where = "noms" if a else "etiquettes"
    obj[where].append({"texte": text, "x": float(x), "y": float(y), "couleur": list(color)[:3], "taille": font.get_height()})
    return ot0(self, font, text, color, x, y, *a)
Renderer._outlined_text = _ot
for _ in range(4):
    for k in ("jetons", "villages", "camps", "etiquettes"): obj[k].clear()
    r._gpu_key = None; obj["noms"].clear()
    play._frame(1 / 60)
pygame.image.save(r.screen, str(ICI / "vues" / f"{nom}_jeu.png"))
yaw, pitch, roll, cx, cy, focal, dist = got["cam"]
pl = got["planet"]; world = st.world
if os.environ.get("APERCU"): print(nom, "case px", globe_draw.hex_screen_px(world, focal, dist)); sys.exit()
print("camera", got["cam"], "case px", globe_draw.hex_screen_px(world, focal, dist))
# bandes du joueur : chef
obj["chef"] = [i for i, b in enumerate(st.bands.values()) if chiefs.is_chief_band(st, b) and b.tribe_id == st.viewer]
# --- les couches, a SS points par pixel
t0 = time.time()
Wf, Hf = W * SS, H * SS
clip = pygame.Rect(0, 0, Wf, Hf)
rays = pl._ray_rows(0, 0, Wf, 0, Hf, 1, cx * SS, cy * SS, focal * SS, dist)
flat, hx, hy, hz = rays
cp, sp, cr, sr, cyw, syw = [np.float32(f(a)) for a in (pitch, roll, yaw) for f in (math.cos, math.sin)]
if roll: hx, hy = hx * cr + hy * sr, -hx * sr + hy * cr
y1 = hy * cp + hz * sp; z1 = -hy * sp + hz * cp
px, pz, py = hx * cyw - z1 * syw, hx * syw + z1 * cyw, y1
lon = np.arctan2(px, pz); lat = np.arcsin(np.clip(py, -1, 1))
xf, yf = pl._xy(lon, lat)
dx, dy = globe.warp(xf, yf, pl.width, np.sin, np.sqrt, np.minimum)
xw, yw = (xf + dx).astype(np.float32), (yf + dy).astype(np.float32)
n = len(flat); size = 400_000
code = np.zeros(n, np.uint8); own = np.full(n, -1, np.int16); alpha = np.zeros(n, np.uint8)
fogh = np.zeros(n, np.float32); hgt = np.zeros(n, np.float32); tint = np.zeros((n, 0)); champ = np.zeros(n, np.float32)
season = np.zeros(n, np.uint8); temp = np.zeros(n, np.float32); wet = np.zeros(n, np.float32)
cache = ICI / "vues" / f"relief_{pid}.npz"
if not cache.exists():
    seed = next(p["seed"] for p in json.loads(Path(ROOT, "data/planetes/index.json").read_text(encoding="utf-8")) if p["id"] == pid)
    grid, cl = mapgen._generate(seed, pl.width, pl.height)
    same = np.array([[globe_draw.TERRAIN_CODE[mapgen.CHAR_TO_TERRAIN[c]] for c in row] for row in grid.tolist()], np.uint8)
    print("sols identiques a la planete du jeu :", round(float((same == pl.terr).mean()), 4))
    np.savez_compressed(cache, hgt=cl["hgt"].astype(np.float32), temp=cl["temp"].astype(np.float32), wet=cl["wet"].astype(np.float32), uplift=cl["uplift"].astype(np.float32))
rel = np.load(cache); RH, RT, RW = rel["hgt"], rel["temp"], rel["wet"]
fields = np.zeros((pl.height, pl.width), np.float32)
try:
    got_f = r._seen_fields(st); print("champs", str(got_f)[:80]); fields = (np.asarray(pl._fields_soft) if pl._fields_soft is not None else fields)
except Exception as e: print("champs", e)
seas = pl.shown_seasons() if False else pl.seasons()
for a in range(0, n, size):
    s = slice(a, a + size)
    c_, rows, cols, w = pl._bake_codes(xw[s], yw[s]); code[s] = c_
    o, al = pl._bake_zones(rows, cols, w); own[s], alpha[s] = o, al
    fogh[s] = ((pl.fog[rows, cols] > 0) * w).sum(0); hgt[s] = (RH[rows, cols] * w).sum(0)
    temp[s] = (RT[rows, cols] * w).sum(0); wet[s] = (RW[rows, cols] * w).sum(0)
    champ[s] = (fields[rows, cols] * w).sum(0)
    lit = ((pl.fog[rows, cols] == 2) * w).sum(0); fogh[s] = np.where(lit > 0.5, 2.0, np.where(fogh[s] > 0.5, 1.0, 0.0))
    season[s] = seas[rows, cols][4]
def full(v, fill=0):
    out = np.full((Hf * Wf,) + v.shape[1:], fill, v.dtype); out[flat] = v; return out.reshape((Hf, Wf) + v.shape[1:])
code_f, own_f, fog_f = full(code, 255), full(own, -1), full(fogh.astype(np.uint8))
def distance(edge, most=192):
    """La distance (pixels 2x) au plus proche point de `edge` (sauts : JFA)."""
    hh, ww = edge.shape
    yy, xx = np.nonzero(edge)
    sy = np.full((hh, ww), -9999, np.int16); sx = sy.copy(); sy[yy, xx] = yy; sx[yy, xx] = xx
    Y, X = np.ogrid[:hh, :ww]; Y = Y.astype(np.float32); X = X.astype(np.float32)
    best = (Y - sy) ** 2 + (X - sx) ** 2
    step = 128
    while step:
        for oy in (-step, 0, step):
            for ox in (-step, 0, step):
                if not (oy or ox): continue
                y0, y1_ = max(0, oy), min(hh, hh + oy); x0, x1_ = max(0, ox), min(ww, ww + ox)
                csy = sy[y0 - oy:y1_ - oy, x0 - ox:x1_ - ox]; csx = sx[y0 - oy:y1_ - oy, x0 - ox:x1_ - ox]
                d = (Y[y0:y1_] - csy) ** 2 + (X[:, x0:x1_] - csx) ** 2
                m = d < best[y0:y1_, x0:x1_]
                best[y0:y1_, x0:x1_][m] = d[m]; sy[y0:y1_, x0:x1_][m] = csy[m]; sx[y0:y1_, x0:x1_][m] = csx[m]
        step //= 2
    return np.minimum(np.sqrt(best), most).astype(np.float32)
def bord(a):
    e = np.zeros(a.shape, bool); e[:, 1:] |= a[:, 1:] != a[:, :-1]; e[1:] |= a[1:] != a[:-1]; return e
EAU = globe_draw.TERRAIN_CODE[globe_draw.Terrain.EAU]; COTE = globe_draw.TERRAIN_CODE[globe_draw.Terrain.COTE]
eau = code_f == EAU
d_cote = distance(bord(eau) & (code_f != 255)); d_cote = np.where(eau, -d_cote, d_cote)
sol = np.where(code_f == COTE, 254, code_f)
d_sol = distance(bord(sol)); d_zone = distance(bord(own_f)); d_brume = distance(bord(fog_f > 0)); d_brume = np.where(fog_f > 0, d_brume, -d_brume)
d_vue = distance(bord(fog_f == 2)); d_vue = np.where(fog_f == 2, d_vue, -d_vue)
pos = np.stack([px, py, pz], 1).astype(np.float32)
f2 = lambda a: a.astype(np.float16)
np.savez_compressed(ICI / "vues" / f"{nom}.npz", sol=code_f, saison=full(season), brume=fog_f, zone=own_f, zone_force=full(alpha), champ=f2(full(champ)), hauteur=f2(full(hgt)), temperature=f2(full(temp)), humidite=f2(full(wet)),
    monde=full(pos), dans=full(np.ones(n, np.uint8)), z=f2(full(np.asarray(hz, np.float32))), d_cote=f2(d_cote), d_sol=f2(d_sol), d_zone=f2(d_zone), d_brume=f2(d_brume), d_vue=f2(d_vue), zone_couleurs=np.asarray(pl.zone_colors, np.float32))
obj["camera"] = dict(yaw=yaw, pitch=pitch, roll=roll, cx=cx, cy=cy, focal=focal, dist=dist, case_px=globe_draw.hex_screen_px(world, focal, dist))
obj["sols"] = [t.name for t in globe_draw.TERRAINS]; obj["saisons"] = [s.name for s in globe_draw.SEASONS]
obj["joueur"] = {"peuple": st.tribes[st.viewer].name, "zone": sorted(st.tribes).index(st.viewer)}
(ICI / "vues" / f"{nom}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=0), encoding="utf-8")
print(nom, "couches en", round(time.time() - t0, 1), "s ;", {k: len(v) for k, v in obj.items() if isinstance(v, list)}, "zones vues", len(np.unique(own_f)) - 1)
