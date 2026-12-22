"""Le LANGAGE VISUEL : les gens, les vivres, le temps, le lien, le danger, les
gestes. Chaque chose se dessine ici, une seule fois, pour tous les ecrans."""
from socle import *
from src.kora.theme import _mix as mel
OR = (226, 172, 72); OCRE = mel(C.ocre, C.braise, .12); OR_SOMBRE = (150, 104, 38); ROUGE = (226, 84, 62); ROUGE_SOMBRE = (96, 30, 22); AMBRE = C.alerte; VERT = (150, 190, 104)
SAISONS = {"printemps": ((72, 100, 58), "Printemps"), "ete": ((126, 94, 34), "Été"), "automne": ((132, 66, 36), "Automne"), "hiver": ((74, 100, 126), "Hiver")}
_mem = {}
def lisse(w, h, fn, k=6):
    """Dessine en grand puis reduit : des bords lisses (alpha juste)."""
    w, h = max(1, int(w)), max(1, int(h))
    g = pygame.Surface((w * k, h * k), pygame.SRCALPHA); fn(g, k)
    g = g.premul_alpha(); return pygame.transform.smoothscale(g, (w, h))
def poser(s, im, x, y): s.blit(im, (int(x), int(y)), None, pygame.BLEND_PREMULTIPLIED)
# --- les mots ---------------------------------------------------------------------------
def mot(s, t, role, col, x, y, ancre="g", ombre=False):
    f = theme.font(role); w = f.size(t)[0]
    x = int(x - (w if ancre == "d" else w / 2 if ancre == "c" else 0))
    if ombre: s.blit(f.render(t, True, C.nuit), (x + 1, y + 2)); s.textes.pop() if getattr(s, "textes", None) else None
    s.blit(f.render(t, True, col), (x, int(y))); return w
def larg(t, role): return theme.font(role).size(t)[0]
def phrase(s, morceaux, x, y, role="texte", col=C.lin):
    """Une ligne en plusieurs couleurs : [(texte, couleur|None, role|None)]."""
    for m in morceaux:
        t, c, ro = (m if isinstance(m, tuple) else (m,)) + (None,) * (3 - (len(m) if isinstance(m, tuple) else 1))
        x += mot(s, t, ro or role, c or col, x, y)
    return x
def para(s, t, role, col, x, y, w, pas=None):
    f = theme.font(role)
    for l in theme.wrap(f, t, w): mot(s, l, role, col, x, y); y += pas or f.get_height() + 1
    return y
# --- les gens : 1 pion = 1 personne ; 3 pions serres = 10 personnes ------------------------
def _pion(g, cx, y0, h, col, bord=None, e=0):
    r = h * 0.17; w = h * 0.30
    pts = [(cx - w * .50, y0 + h * .44), (cx - w * .34, y0 + h * .36), (cx + w * .34, y0 + h * .36), (cx + w * .50, y0 + h * .44), (cx + w, y0 + h * .93), (cx + w * .8, y0 + h), (cx - w * .8, y0 + h), (cx - w, y0 + h * .93)]
    for c, d in (((bord, e), (col, 0)) if bord else ((col, 0),)):
        if d:
            pygame.draw.circle(g, c, (cx, y0 + r), r + d); pygame.draw.polygon(g, c, pts); pygame.draw.lines(g, c, True, pts, int(2 * d)); [pygame.draw.circle(g, c, p, d) for p in pts]
        else: pygame.draw.circle(g, c, (cx, y0 + r), r); pygame.draw.polygon(g, c, pts)
def personne(h, col=C.os, bord=None):
    cle = ("p", h, col, bord)
    if cle not in _mem: _mem[cle] = lisse(h * .72 + 2, h + 2, lambda g, k: _pion(g, g.get_width() / 2, k, h * k, col, bord, k * 1.2))
    return _mem[cle]
def dizaine(h, col=C.os, bord=None):
    cle = ("d", h, col, bord)
    if cle not in _mem:
        fond = mel(col, C.nuit, .42) if not bord else col
        def f(g, k):
            m = g.get_width() / 2
            for dx in (-.34, .34): _pion(g, m + dx * h * k, k + h * k * .14, h * k * .84, fond, bord or C.charbon, k * 1.1)
            _pion(g, m, k, h * k, col, bord or C.charbon, k * 1.3)
        _mem[cle] = lisse(h * 1.28 + 2, h + 2, f)
    return _mem[cle]
def gens(s, n, x, y, h=22, col=C.os, danger=0, largeur=9999, pas=None):
    """n personnes, en dizaines puis unites ; les `danger` dernieres en rouge creux. Rend (x, y) de la fin."""
    dz, un = int(n // 10), int(n % 10); dd = round(danger / 10); x0 = x
    im = dizaine(h, col); wd = im.get_width() + (pas if pas is not None else 1)
    for i in range(dz):
        if x + wd > x0 + largeur: x = x0; y += h + 7
        rouge = i >= dz - dd
        poser(s, dizaine(h, ROUGE_SOMBRE, ROUGE) if rouge else im, x, y); x += wd
    x += 3
    for _ in range(un):
        p = personne(int(h * .8), col); poser(s, p, x, y + h - int(h * .8)); x += p.get_width() - 1
    return x, y + h
# --- le danger : une forme ET une couleur ---------------------------------------------------
def sceau(s, x, y, r, niveau):
    """niveau : "bien" (coche verte), "veille" (triangle orange !), "grave" (rond rouge, crane). (x, y) : le centre."""
    cle = ("s", r, niveau)
    if cle not in _mem:
        def f(g, k):
            c = g.get_width() / 2; R = r * k
            if niveau == "grave":
                pygame.draw.circle(g, C.nuit, (c, c), R + 1.5 * k); pygame.draw.circle(g, ROUGE, (c, c), R)
            elif niveau == "veille":
                pts = [(c + R * 1.12 * math.sin(a), c + R * .14 - R * 1.12 * math.cos(a)) for a in (0, 2 * math.pi / 3, -2 * math.pi / 3)]
                pygame.draw.polygon(g, AMBRE, pts); pygame.draw.lines(g, AMBRE, True, pts, int(R * .26)); [pygame.draw.circle(g, AMBRE, p, R * .13) for p in pts]
                pygame.draw.line(g, C.nuit, (c, c - R * .34), (c, c + R * .22), int(R * .24)); pygame.draw.circle(g, C.nuit, (c, c + R * .54), R * .15)
            else:
                pygame.draw.circle(g, mel(C.charbon, VERT, .28), (c, c), R); pygame.draw.circle(g, VERT, (c, c), R, int(1.6 * k))
                pygame.draw.lines(g, VERT, False, [(c - R * .45, c + R * .02), (c - R * .1, c + R * .38), (c + R * .5, c - R * .34)], int(R * .24))
        _mem[cle] = lisse(2 * r + 8, 2 * r + 8, f)
    im = _mem[cle]; poser(s, im, x - im.get_width() / 2, y - im.get_height() / 2)
    if niveau == "grave":
        i = theme.icon("danger", int(r * 1.45), C.os); s.blit(i, (int(x - i.get_width() / 2), int(y - i.get_height() / 2)))
# --- le lien : une corde ----------------------------------------------------------------------
def corde(s, x0, y0, x1, y1, force):
    """force 0..1 : epaisse et claire (solide), maigre et effilochee, rompue (< 0,12). Des torons couches l'un sur l'autre."""
    import random
    dx, dy = x1 - x0, y1 - y0; L = max(8, math.hypot(dx, dy)); k = 5; ep = 3.0 + 11.0 * min(1, max(0, force))
    clair, fonce = ((222, 194, 142), (128, 94, 54)) if force >= .33 else ((236, 172, 84), (136, 82, 32)) if force >= .2 else ((230, 106, 80), (116, 44, 32))
    faible = max(0.0, min(1.0, (.42 - force) / .3)); trou = .075 if force < .12 else 0
    H = int(ep + 24); im = pygame.Surface((int(L * k), H * k), pygame.SRCALPHA); m = H * k / 2; rd = random.Random(int(L) * 7 + int(force * 100))
    def demi(u):
        d = ep * k / 2 * (1 - .78 * faible * math.exp(-((u - .5) / .15) ** 2))
        return d * (max(0, min(1, (abs(u - .5) - trou) / .05)) if trou else 1)
    if faible > .15:
        for i in range(int(5 + 9 * faible)):
            u = .5 + rd.choice((-1, 1)) * (trou + rd.uniform(.0, .11)); sens = rd.choice((-1, 1)); X = u * L * k; h = rd.uniform(3.5, 9) * k * (.45 + faible * .55); v = rd.uniform(1, 6) * k * (1 if u < .5 else -1)
            pygame.draw.lines(im, clair if i % 2 else fonce, False, [(X, m + sens * demi(u) * .5), (X + v * .6, m + sens * h * .55), (X + v * 1.5, m + sens * h)], max(3, int(k * .9)))
    pas = max(4.2, ep * .62) * k; X = -pas
    while X < L * k + pas:
        u = X / (L * k)
        if abs(u - .5) >= trou:
            d = max(k * .9, demi(u)); a, b, inc = d * 1.32, d * .56, .62
            for c, e in ((C.nuit, 1.5 * k), (fonce, .5 * k), (clair, -.12 * d)):
                P = []
                for j in range(18):
                    t = j * math.pi / 9; ex, ey = (a + e) * math.cos(t), (b + e) * math.sin(t); P.append((X + ex * math.cos(inc) + ey * math.sin(inc), m - ex * math.sin(inc) + ey * math.cos(inc)))
                pygame.draw.polygon(im, c, P)
        X += pas
    im = im.premul_alpha(); im = pygame.transform.rotozoom(im, -math.degrees(math.atan2(dy, dx)), 1 / k)
    poser(s, im, (x0 + x1) / 2 - im.get_width() / 2, (y0 + y1) / 2 - im.get_height() / 2)
def jeton(s, x, y, r, col, lettre="", village=False, choisi=False):
    """Un peuple ou un clan : un rond ; un village : une hutte sur le meme rond."""
    cle = ("j", r, col, village, choisi)
    if cle not in _mem:
        def f(g, k):
            c = g.get_width() / 2; R = r * k
            if choisi: pygame.draw.circle(g, C.os, (c, c), R + 3.4 * k)
            pygame.draw.circle(g, C.nuit, (c, c), R + 1.6 * k); pygame.draw.circle(g, mel(col, C.nuit, .18), (c, c), R); pygame.draw.circle(g, mel(col, C.os, .18), (c, c - R * .1), R * .82); pygame.draw.circle(g, col, (c, c), R * .8)
        _mem[cle] = lisse(2 * r + 10, 2 * r + 10, f)
    im = _mem[cle]; poser(s, im, x - im.get_width() / 2, y - im.get_height() / 2)
    if village: i = theme.icon("hutte", int(r * 1.35), C.nuit); s.blit(i, (int(x - i.get_width() / 2), int(y - i.get_height() / 2 - 1)))
    elif lettre: mot(s, lettre, "h2" if r >= 14 else "petit_gras", C.nuit if theme.contrast(col, C.nuit) >= theme.contrast(col, C.os) else C.os, x, y - theme.font("h2" if r >= 14 else "petit_gras").get_height() / 2 - 1, "c")
# --- le temps et les vivres : la frise ----------------------------------------------------------
def hachures(s, rect, fond=ROUGE_SOMBRE, trait=ROUGE, pas=9, ep=3, bord=True):
    x, y, w, h = (int(v) for v in rect)
    if w < 2 or h < 2: return
    def f(g, k):
        g.fill(fond); W_, H_ = g.get_size(); X = -H_
        while X < W_: pygame.draw.line(g, trait, (X, H_), (X + H_, 0), int(ep * k * .7)); X += pas * k
    poser(s, lisse(w, h, f, 3), x, y)
    if bord: pygame.draw.rect(s, trait, (x, y, w, h), 2)
def bande_saisons(s, x, y, w, h, saisons, total, role="mini_gras", noms=True):
    X = x; reste = total
    for i, (nom, n) in enumerate(saisons):
        n = min(n, reste); reste -= n
        if n <= 0: break
        W_ = w * n / total; col, lib = SAISONS[nom]
        pygame.draw.rect(s, col, (int(X), y, int(X + W_) - int(X), h)); pygame.draw.line(s, mel(col, C.os, .28), (int(X), y), (int(X + W_) - 1, y))
        if i: pygame.draw.line(s, C.nuit, (int(X), y), (int(X), y + h - 1), 2)
        f = theme.font(role)
        if noms and f.size(lib)[0] + 10 < W_: mot(s, lib, role, (244, 236, 214), X + W_ / 2, y + (h - f.get_height()) / 2, "c")
        X += W_
def vivres(s, x, y, w, h, points, total, recolte=None, vide=None, plein=None, rouge=True, base=True):
    """Le grain qui s'amincit : points [(semaine, semaines de vivres)] ; vide : la semaine ou il n'y a plus rien ; recolte : quand il en revient."""
    plein = plein or max(f for _w, f, *_ in points) or 1; px = w / total
    if base: pygame.draw.rect(s, mel(C.nuit, C.bois, .35), (x, y, int(w), h))
    haut = [(x + p[0] * px, y + h - max(0, min(1, p[1] / plein)) * h) for p in points if vide is None or p[0] <= vide]
    if vide is None and recolte is not None and points[-1][0] < recolte: haut.append((x + recolte * px, haut[-1][1]))
    if len(haut) > 1:
        def f(g, k):
            P = [((a - x) * k, (b - y) * k) for a, b in haut]; pygame.draw.polygon(g, OR, [(P[0][0], h * k)] + P + [(P[-1][0], h * k)])
            pygame.draw.lines(g, mel(OR, C.os, .45), False, P, int(1.6 * k))
        poser(s, lisse(w, h, f, 3), x, y)
    fin = recolte if recolte is not None else total
    if vide is not None and rouge: hachures(s, (x + vide * px, y, (fin - vide) * px, h))
def mini_frise(s, x, y, w, serie, total, h=14):
    """La meme image, en petit : ce que devient le grenier si l'on fait ce geste."""
    p = serie["points"]; v = serie["vide"] if serie["vide"] >= 0 else None
    vivres(s, x, y, w, h, p, total, serie["recolte"], v, plein=p[0][1])
    X = x + serie["recolte"] * w / total; i = theme.icon("ble", h + 6, OR); s.blit(i, (int(X + 3), int(y - 3)))
def cale(s, texte, icone, x, y, col, role="petit_gras"):
    """Une consequence : son signe, ses mots. Rend sa largeur."""
    i = theme.icon(icone, 18, col); s.blit(i, (int(x), int(y + 1))); return 23 + mot(s, texte, role, col, x + 23, y)
# --- les panneaux (et la part de la carte qu'ils cachent) -------------------------------------
def appel_(s, x, y, r=9):
    """« ? » : on attend votre choix."""
    im = lisse(2 * r + 4, 2 * r + 4, lambda g, k: (pygame.draw.circle(g, C.nuit, ((r + 2) * k, (r + 2) * k), (r + 1.6) * k), pygame.draw.circle(g, C.braise, ((r + 2) * k, (r + 2) * k), r * k)))
    poser(s, im, x - r - 2, y - r - 2); f = theme.font("petit_gras"); mot(s, "?", "petit_gras", C.nuit, x, y - f.get_height() / 2, "c")
def dalle(s, rect, genre="peau"):
    s.pose.append(tuple(int(v) for v in rect)); theme.panel(s, rect, genre)
def geste(s, rect, icone, verbe, effet, ton=None, principal=False, touche=""):
    """UN GESTE : un verbe, et ce que ca change, dans la langue du dessin."""
    x, y, w, h = (int(v) for v in rect); poly = theme.chamfer((x, y, w, h), 6)
    if principal: theme.glow(s, rect, C.braise, .8)
    pygame.draw.polygon(s, OCRE if principal else C.cuir_clair, poly); pygame.draw.polygon(s, C.braise if principal else C.bois_clair, poly, 1)
    t = h - 18 if h < 60 else 34; enc = C.nuit if principal else C.os
    i = theme.icon(icone, t, enc); s.blit(i, (x + 11, y + (h - t) // 2)); X = x + t + 22
    fh = theme.font("texte_gras").get_height(); eh = theme.font("petit").get_height() if effet else 0
    Y = y + (h - fh - eh) // 2 - 1
    mot(s, verbe, "texte_gras", enc, X, Y)
    if effet: mot(s, effet, "petit_gras" if principal else "petit", C.nuit if principal else (ton or C.lin), X, Y + fh)
def couverture(s, haut=52):
    """La part de la carte (hors les 52 pixels de la barre d'aujourd'hui) que cachent nos panneaux."""
    return carte_couverte.union_area(s.pose, (0, haut, W, H - haut)) / (W * (H - haut))
