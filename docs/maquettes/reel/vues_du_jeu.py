"""LES IMAGES DU VRAI JEU de ce dossier, dans un APPDATA a part : aucune partie du joueur n'est
touchee, les copies donnees non plus.
usage : python vues_du_jeu.py DOSSIER_DES_PARTIES [nom...]   (an20.json et an48.json, des copies)
noms : jeu_an20 jeu_an48 echelles pays_gens foule hiver_gens guerre marche (sans nom : toutes).
Le sol, les figures, les plaques, l'interface : tout est dessine par le jeu. Les situations (une
foule, une guerre) sont montees en deplacant des gens de la partie avant de regarder."""
import json, os, shutil, sys, tempfile
from pathlib import Path
ICI = Path(__file__).resolve().parent; sys.path.insert(0, str(ICI.parents[2]))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy"); os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
TMP = Path(tempfile.mkdtemp()); os.environ["APPDATA"] = str(TMP)
import pygame
from src.kora import app, bands, chiefs, glisse, globe, guerre, partie, persist, planets, points, render, render_gens, siege, theme, vision
from src.kora.types import Hex, Order, OrderKind, Season
from src.kora.world import offset_to_axial
W, H = 1536, 864


class Partie:
    def __init__(self, chemin, ordres=(), choisie=None):
        """La partie, en pause ; ordres : (nombre de gens, dq, dr)."""
        pygame.init(); save = TMP / "p.json"; shutil.copy(chemin, save); self.r = render.Renderer(pygame.display.set_mode((W, H)))
        pid = (json.loads(save.read_text(encoding="utf-8")).get("map") or {}).get("id") or "aurane"
        self.st, view = persist.load_game(save, planets.load(pid)); self.st.pid = pid
        self.play = partie.Play(self.r, pygame.time.Clock(), app._start_view(self.st, view.get("selected"), W, H), save_path=str(TMP / "x.json")); self.play.sw, self.play.sh = W, H
        pygame.event.get = lambda *a, **k: []; pygame.mouse.get_pos = lambda: (3, 3)
        st = self.st
        self.nous = {b.population: b for b in st.bands.values() if b.tribe_id == st.viewer}
        for n, dq, dr in ordres: self.ordre(self.nous[n], dq, dr)
        if choisie: self.play.selected = self.nous[choisie].id
        self.site = next(s for s in st.sites.values() if s.kind == "village" and s.tribe_id == st.viewer)
        self.lon, self.lat = globe.lonlat_from_offset(*points.to_colrow(*points.site_point(self.site)), st.world.width, st.world.height)

    def ordre(self, b, dq, dr):
        b.order = Order(OrderKind.GOTO, target_hex=Hex(b.position.q + dq, b.position.r + dr))

    def cadre(self, dist, dx=0.0, dy=0.0):
        z = max(1e-3, ((2.15 / (dist - 1.022)) - .40) / 5.4) ** (1 / 1.45)
        for k in ("zoom", "zoom_goal", "zoom_to"):
            if hasattr(self.play, k): setattr(self.play, k, z)
        self.play.globe_yaw, self.play.globe_pitch = -self.lon + dx, self.lat + dy

    def vue(self, dist, dx=0.0, dy=0.0, images=12):
        self.cadre(dist, dx, dy); render_gens.preparer(self.r, self.st, dist)
        for _ in range(images): self.play._frame(1 / 60)
        return self.r.screen.copy()

    def mener(self, b, dq, dr, de=None):
        """La bande (et son village) a tant de cases du notre, au centre de sa case."""
        o = de or self.site.hex; h = Hex(o.q + dq, o.r + dr); b.position, b.fu, b.fv, b.path = h, -1, -1, []
        if b.village and b.village in self.st.sites:
            s = self.st.sites[b.village]; s.hex, s.u, s.v = h, -1, -1
        self.st.__dict__.pop("_glisse", None); self.st.__dict__.pop("_shown_heads", None); self.st.__dict__.pop("_rive_unites", None)
        return b

    def peuples(self, n, villages):
        """Les bandes de n autres peuples ; les premiers ont un village."""
        par = {}
        for b in sorted(self.st.bands.values(), key=lambda b: (not b.village, b.id)):
            if b.tribe_id != self.st.viewer and b.population > 0: par.setdefault(b.tribe_id, []).append(b)
        a = [t for t in par if par[t][0].village]; rest = [t for t in par if t not in a]
        return [par[t] for t in a[:villages] + sorted(rest, key=lambda t: -len(par[t]))[: n - villages]]


def nom_image(s, texte, x, y, f):
    s.blit(f.render(texte, True, (20, 16, 12)), (x + 1, y + 1)); s.blit(f.render(texte, True, (255, 250, 235)), (x, y))


def faire(nom, D):
    marches = [(48, -3, -4), (31, 5, 1), (57, -6, 4)]
    if nom == "jeu_an20": return Partie(D / "an20.json", marches, 50).vue(1.10)
    if nom == "jeu_an48": return Partie(D / "an48.json").vue(1.11, .012, .006)
    if nom == "pays_gens": return Partie(D / "an20.json", (), 50).vue(1.068)
    if nom == "echelles":
        p = Partie(D / "an20.json", marches, 50); out = pygame.Surface((W, H)); f = theme.font_file("sans-bold", 16)
        for i, (d, t) in enumerate(((1.075, "de près"), (1.135, "plus haut"), (1.25, "de loin"), (1.55, "de très loin"))):
            x, y = i % 2 * 768, i // 2 * 432; out.blit(p.vue(d, images=40), (x, y), (384, 242, 768, 432)); nom_image(out, t, x + 10, y + 8, f)
        for a, b in (((768, 0), (768, H)), ((0, 432), (W, 432))): pygame.draw.line(out, (240, 235, 220), a, b)
        return out
    if nom == "foule":
        p = Partie(D / "an20.json", marches, 50); lieux = [(-7, 1), (6, -6), (-3, 6), (-5, -2), (4, 4), (8, -3), (-8, 5), (1, -7), (3, -2), (-2, -4), (-9, 8), (6, 1), (0, 5), (-6, 7), (9, -7)]
        for i, bs in enumerate(p.peuples(4, 2)):
            for b in bs[:4]:
                if lieux: p.mener(b, *lieux.pop(0)); b.population = max(b.population, 14)
                if b.id % 3 == 0 and not b.village: p.ordre(b, 3, -2)
        return p.vue(1.082)
    if nom == "hiver_gens":
        # Le meme peuple mene dans une vallee du nord, a la fin de decembre.
        p = Partie(D / "an20.json", (), 50); st, w = p.st, p.st.world; vieux = p.site.hex; best = None
        for row in range(int(w.height * .10), int(w.height * .20)):
            for col in range(0, w.width, 2):
                h = offset_to_axial(col, row)
                if not w.passable(h) or not w.rivers[row * w.width + col] or bands.local_season(w, h, 51) is not Season.HIVER: continue
                autour = [w.canonicalize(Hex(h.q + a, h.r + b)) for a in range(-7, 8, 2) for b in range(-6, 7, 2)]
                t = [w.terrain(x).value if x is not None else "eau" for x in autour]
                note = sum(x in ("foret", "plaine", "vallee", "colline") for x in t) + 2 * (len(set(t)) > 3) - 3 * sum(x in ("eau", "glace") for x in t)
                if best is None or note > best[0]: best = (note, h)
        for b in p.nous.values(): p.mener(b, b.position.q - vieux.q, b.position.r - vieux.r, best[1])
        for n, dq, dr in marches: p.ordre(p.nous[n], dq, dr)
        st.clock.week, st.tick_count = 51, st.tick_count + 15; w.fill_season(st.clock.season()); vision.recompute_vision(st)
        p.lon, p.lat = globe.lonlat_from_offset(*points.to_colrow(*points.site_point(p.site)), w.width, w.height)
        return p.vue(1.082)
    if nom == "guerre":
        p = Partie(D / "an20.json", [(48, -3, -4)], 50); st = p.st; loin = p.peuples(2, 1)[0]; eux = loin[0].tribe_id
        p.mener(loin[0], 7, -5)
        print("guerre :", guerre.declare_war(st, eux, st.viewer) or "declaree")
        troupe = p.nous[60]; troupe.tribe_id, troupe.kind = eux, "armee"; p.mener(troupe, 1, 0)
        b = p.nous[31]; b.kind = "armee"; p.mener(b, 5, -4); p.ordre(b, 2, -1)
        q = p.nous[57]; q.tribe_id = eux; q.kind = "armee"; p.mener(q, -3, 5); p.ordre(q, 3, -4)
        p.site.data.siege = 4
        p.nous[48].stock = 0.0; p.nous[48].famine_in_period = True
        return p.vue(1.082)
    if nom == "marche":
        # Le jeu tourne a la vitesse 1, son horloge avancee image par image (60 par seconde) ;
        # une vue toutes les cinq images.
        p = Partie(D / "an20.json"); st, b, h = p.st, p.nous[48], [100.0]
        glisse._clock = lambda: h[0]; pygame.time.get_ticks = lambda: int(h[0] * 1000)
        bands.set_goto(st, b.id, Hex(b.position.q + 14, b.position.r + 1)); p.vue(1.075)
        st.clock.paused = False; st.clock.speed = 1; vues = []
        for i in range(260):
            h[0] += 1 / 60; p.play._frame(1 / 60)
            if i >= 64 and i % 5 == 0: vues.append((p.r.screen.copy(), p.r.pawn_boxes[b.id]))
            if len(vues) == 8: break
        x = vues[0][1][0] - 30; y = vues[3][1][1] - 26; out = pygame.Surface((W, H)); f = theme.font_file("sans-bold", 15)
        for i, (v, _box) in enumerate(vues[:8]):
            q = pygame.Rect(x, y, 384, 108).clamp(v.get_rect()); at = (i % 2 * 768, i // 2 * 216)
            out.blit(pygame.transform.scale(v.subsurface(q), (768, 216)), at); nom_image(out, f"{i / 12:.2f} s".replace(".", ","), at[0] + 8, at[1] + 6, f)
        for a, c in [((0, 216 * i), (W, 216 * i)) for i in (1, 2, 3)] + [((768, 0), (768, H))]: pygame.draw.line(out, (240, 235, 220), a, c)
        return out


if __name__ == "__main__":
    D = Path(sys.argv[1])
    for nom in sys.argv[2:] or ["jeu_an20", "jeu_an48", "echelles", "pays_gens", "foule", "hiver_gens", "guerre", "marche"]:
        pygame.image.save(faire(nom, D), str(ICI / f"{nom}.jpg")); print(nom, flush=True)
    shutil.rmtree(TMP, ignore_errors=True)
