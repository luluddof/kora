"""LES ECRANS REFAITS, sur les vraies parties. python ecrans.py jeu_A jeu_B village ..."""
import sys
from outils import *
from donnees import *
from src.kora import goods
SORTIE.mkdir(parents=True, exist_ok=True)
MESURES = {}
def rendre(s, nom, clics, gestes=None):
    pygame.image.save(s, str(SORTIE / f"{nom}.png")); m, n, t = mesurer(s)
    petit = min(t) if t else 0
    MESURES[nom] = dict(mots=m, nombres=n, carte=round(100 * couverture(s), 1), clics=clics, tailles=t)
    print(f"{nom}: {m} mots, {n} nombres, carte cachee {100 * couverture(s):.1f} %, {clics} choses a cliquer, tailles {dict(sorted(t.items()))}")
    verifier(s, nom); contrastes(s, nom)
def verifier(s, nom):
    """Rien qui se chevauche, rien qui sort, rien sous 14 px."""
    vus = []
    for t, h, x, y, w, hh, c in s.textes:
        if h < 14: print("  PETIT", h, repr(t))
        if x < 0 or y < 0 or x + w > W or y + hh > H: print("  SORT", repr(t), (x, y, w, hh))
        r = pygame.Rect(x, y + int(hh * .22), w, int(hh * .6))
        for t2, r2 in vus:
            if r.colliderect(r2) and not (t == t2 and abs(r.x - r2.x) < 3): print("  CHEVAUCHE", repr(t), repr(t2))
        vus.append((t, r))
def contrastes(s, nom):
    """Chaque texte contre la couleur la plus frequente derriere lui."""
    from collections import Counter
    for tx, h, x, y, w, hh, c in s.textes:
        if not s.get_rect().contains((x, y, max(1, w), hh)): continue
        n = Counter(tuple(s.get_at((x + i, y + j)))[:3] for i in range(0, w, 2) for j in range(3, hh - 3, 2)); fond = n.most_common(1)[0][0]; k = theme.contrast(c, fond)
        if k < 4.5: print(f"  CONTRASTE {k:.1f} {tx!r} {c} sur {fond}")
_parties = {}
def partie_(nom):
    if nom not in _parties: _parties[nom] = jeu(nom)
    st, play, r = _parties[nom]; pygame.display.get_surface = lambda: r.screen; return st, play, r
def couleur(st, r, tid): return tuple(r._people_color(st, tid))[:3]
def etiquette(s, x, y, nom, nb=None, ancre="c", signe=None, clair=False):
    """Le nom d'un lieu ou d'un clan, le MEME que dans les phrases, et ses gens."""
    fn, fb = theme.font("petit_gras"), theme.font("petit"); w = fn.size(nom)[0] + (fb.size(str(nb))[0] + 7 if nb is not None else 0) + 14 + (22 if signe else 0); h = 22
    x = int(x - (w / 2 if ancre == "c" else w if ancre == "d" else 0)); y = int(y)
    p = pygame.Surface((w, h), pygame.SRCALPHA); pygame.draw.polygon(p, (*C.nuit, 215), theme.chamfer((0, 0, w, h), 4)); s.blit(p, (x, y))
    X = x + 7
    if signe: sceau(s, X + 8, y + 11, 8, signe); X += 22
    X += mot(s, nom, "petit_gras", C.os, X, y + 1)
    if nb is not None: mot(s, str(nb), "petit", C.lin, X + 7, y + 1)
    return x, y, w, h
def jouer(s, x, y, vitesse, n=36):
    """Le temps : un bouton, cinq crans."""
    theme.button(s, (x, y, n, n), "", "second", icon_key="jouer", active=True)
    for i in range(5):
        h = 9 + i * 4; pygame.draw.rect(s, C.braise if i < vitesse else C.bois_clair, (x + n + 9 + i * 9, y + n - 4 - h, 6, h))
PORTES = (("village", "Nous"), ("peuples", "Voisins"), ("couronne", "Décider"), ("savoir", "Savoirs"))
def portes_bas(s, x, y, w=92, h=60, ouverte=None, appel=("Savoirs",)):
    X = x - 66; s.pose.append((X, y, 60, h)); poly = theme.chamfer((X, y, 60, h), 6); pygame.draw.polygon(s, C.charbon, poly); pygame.draw.polygon(s, C.bois, poly, 1)
    s.blit(theme.icon("voir", 24, C.lin), (X + 18, y + 9)); mot(s, "Vues", "petit", C.lin, X + 30, y + 37 - (60 - h) // 2 * 0, "c")
    for i, (ic, nom) in enumerate(PORTES):
        X = x + i * (w + 6); on = nom == ouverte
        s.pose.append((X, y, w, h)); poly = theme.chamfer((X, y, w, h), 6)
        pygame.draw.polygon(s, mel(C.cuir, C.ocre, .35) if on else C.charbon, poly); pygame.draw.polygon(s, C.braise if on else C.bois_clair, poly, 1)
        im = theme.icon(ic, 28, C.braise if on else C.os); s.blit(im, (X + w // 2 - 14, y + 7)); mot(s, nom, "petit_gras", C.os, X + w / 2, y + 37, "c")
        if nom in appel: appel_(s, X + w - 14, y + 14)
def barre(s, h):
    s.pose.append((0, 0, W, h)); pygame.draw.rect(s, C.charbon, (0, 0, W, h))
    g = theme.grain() if False else None
    pygame.draw.line(s, C.ocre_sombre, (0, h - 1), (W, h - 1)); pygame.draw.line(s, C.nuit, (0, h), (W, h), 2)
def compte(s, x, y, dessin, nombre, nom, fleche=None):
    s.blit(dessin, (x, y + 4), None, pygame.BLEND_PREMULTIPLIED if dessin.get_width() != 26 else 0); X = x + dessin.get_width() + 6
    w = mot(s, str(nombre), "chiffre", C.os, X, y - 2)
    if fleche: pygame.draw.polygon(s, VERT, [(X + w + 6, y + 13), (X + w + 11, y + 5), (X + w + 16, y + 13)])
    mot(s, nom, "mini", C.lin, X, y + 18)
# ===================================================================== A : la corde des jours
HB, X0, X1, SEM = 74, 392, 1190, 52
def tablette(s, x, y, titre, note, ic, ton=None, h=32):
    """Une chose qui vient : son signe, ses mots. Une question est un choix a faire."""
    sab = 18 if "sem" in note else 0; w = 40 + larg(titre, "petit_gras") + (8 + sab + larg(note, "petit") if note else 0) + 12
    s.pose.append((x, y, w, h)); poly = theme.chamfer((x, y, w, h), 5); pygame.draw.polygon(s, C.charbon, poly); pygame.draw.polygon(s, ton or C.bois_clair, poly, 1)
    if ic in ("veille", "grave"): sceau(s, x + 20, y + h // 2, 11, ic)
    else: s.blit(theme.icon(ic, 22, C.os), (x + 9, y + 5))
    X = x + 40 + mot(s, titre, "petit_gras", C.os, x + 40, y + 5)
    if sab: s.blit(theme.icon("sablier", 16, C.lin), (X + 7, y + 8))
    if note: mot(s, note, "petit", C.lin, X + 8 + sab, y + 5)
    return w
def barre_temps(s, st, site, b, nom, an, vitesse, saison, frise=True, choses=(), sicles=None, prestige=100, monte=None):
    """La barre : le temps, et ce que l'annee apporte. choses : (semaine, titre, note, signe, ton)."""
    barre(s, HB); s.blit(theme.medallion(saison, 19), (12, 15)); mot(s, SAISONS[saison][1], "h2", C.os, 62, 10); mot(s, f"an {an} · pause", "petit", C.braise, 62, 36); jouer(s, 184, 19, vitesse)
    n = sum(q.population for q in st.bands.values() if q.tribe_id == st.viewer); x = 1232
    poser(s, dizaine(26), x, 21); X = x + 40 + mot(s, str(n), "chiffre", C.os, x + 40, 15); mot(s, "gens", "petit", C.lin, x + 40, 37)
    if monte is not None: pygame.draw.polygon(s, VERT if monte else ROUGE, [(X + 6, 31), (X + 11, 23), (X + 16, 31)] if monte else [(X + 6, 24), (X + 11, 32), (X + 16, 24)])
    if sicles is not None: s.blit(theme.icon("pieces", 26, (196, 204, 222)), (1336, 23)); mot(s, str(sicles), "chiffre", C.os, 1370, 15); mot(s, "argent", "petit", C.lin, 1370, 37)
    s.blit(theme.icon("prestige", 26, C.ocre_jaune), (1432, 23)); mot(s, str(prestige), "chiffre", C.os, 1466, 15); mot(s, "prestige", "petit", C.lin, 1466, 37)
    if not frise: return
    a = serie(st, site, b); P = a["points"]; vide = next((w for w, f, *_ in P if f < .05), None); pw = (X1 - X0) / SEM
    mot(s, "Grenier", "petit_gras", OR, X0 - 12, 9, "d"); mot(s, ("d'" if nom[0] in "AEIOU" else "de ") + nom, "petit_gras", OR, X0 - 12, 28, "d")
    vivres(s, X0, 9, X1 - X0, 34, P, SEM, a["recolte"], vide); bande_saisons(s, X0, 45, X1 - X0, 20, saisons(st, site.hex), SEM)
    pygame.draw.rect(s, C.braise, (X0 - 2, 5, 3, 64)); s.blit(theme.icon("ble", 32, OR), (int(X0 + a["recolte"] * pw + 6), 10))
    if vide is not None:
        f = theme.font("mini_gras"); xf = X0 + (vide + a["recolte"]) / 2 * pw; ww = f.size("faim")[0] + 10
        pygame.draw.rect(s, ROUGE_SOMBRE, (int(xf - ww / 2), 16, ww, 19)); mot(s, "faim", "mini_gras", C.os, xf, 16, "c")
    # chacune pendue a sa date, ecartees pour ne pas se couvrir
    larges = [40 + larg(c[1], "petit_gras") + (8 + (18 if "sem" in c[2] else 0) + larg(c[2], "petit") if c[2] else 0) + 12 for c in choses]; xs = [X0 + (vide if c[0] == "vide" else c[0]) * pw - l / 2 for c, l in zip(choses, larges)]
    for _ in range(40):
        for i in range(len(xs) - 1):
            trop = xs[i] + larges[i] + 10 - xs[i + 1]
            if trop > 0: xs[i] -= trop / 2; xs[i + 1] += trop / 2
    for c, l, x in zip(choses, larges, xs):
        px = X0 + (vide if c[0] == "vide" else c[0]) * pw; y = HB + 10
        pygame.draw.line(s, C.nuit, (px, HB), (px, y), 4); pygame.draw.line(s, C.lin, (px, HB), (px, y), 2); pygame.draw.circle(s, C.lin, (int(px), 66), 4); pygame.draw.circle(s, C.nuit, (int(px), 66), 4, 1)
        tablette(s, int(x), y, *c[1:])
def nombre_carte(s, x, y, n): mot(s, str(n), "petit_gras", C.os, x, y, ombre=True)
def jeu_A():
    st, play, r = partie_("an20"); s = r.screen; site, b = village(st); play.selected = 63
    sp = carte(st, play, r, site, 800, 470); col = couleur(st, r, 1)
    for i, (x, y, rad) in sp.items():
        q = st.bands[i]
        if q.tribe_id != 1: continue
        if q.village: etiquette(s, x, y + 17, "Anmae", 116, signe="veille")
        elif i == 63:
            pygame.draw.circle(s, C.os, (int(x), int(y)), 15, 2); _x, _y, w, _h = etiquette(s, x + 18, y - 11, "Nera", 50, "g"); s.blit(theme.medallion("troupeau", 13), (_x + w + 3, _y - 4))
        else: etiquette(s, x + 14, y - 11, q.leader.name, q.population, "g")
    barre_temps(s, st, site, b, "Anmae", 20, 3, "automne", monte=True, choses=((3, "Chasser le troupeau ?", "3 semaines", "troupeau", None), (16, "Manger les semences ?", "16 semaines", "ble", None), ("vide", "Grenier vide", "personne ne mourra", "veille", AMBRE)))
    fiche_clan(s, 14, H - 178, col)
    portes_bas(s, W - 14 - 4 * 92 - 18, H - 66, h=54)
    rendre(s, "jeu_A", 1 + 5 + 3 + 5 + 4)
def boutons(s, x, y, liste, h=28):
    for ic, t in liste:
        w = larg(t, "bouton") + (h - 10 + 24 if ic else 22); theme.button(s, (x, y, w, h), t, "second", icon_key=ic, role="bouton"); x += w + 8
def fiche_clan(s, x, y, col, w=404, h=166):
    """Une bande choisie : qui, comment elle va, trois ordres probables, les autres derriere un bouton."""
    dalle(s, (x, y, w, h)); jeton(s, x + 32, y + 32, 14, col); X = x + 56 + mot(s, "Clan de Nera", "h1", C.os, x + 56, y + 12)
    gens(s, 50, X + 14, y + 18, 24)
    sceau(s, x + 32, y + 66, 9, "bien"); mot(s, "Nera passera l'hiver", "texte", C.os, x + 56, y + 54)
    jeton(s, x + 258, y + 66, 6, col); corde(s, x + 266, y + 66, x + 318, y + 66, .62); jeton(s, x + 328, y + 66, 9, col, village=True); mot(s, "fidèle", "petit_gras", VERT, x + 344, y + 55)
    geste(s, (x + 14, y + 84, w - 28, 42), "deposer", "Nourrir Anmae", "son surplus évite la faim", principal=True)
    boutons(s, x + 14, y + 131, (("camp", "Camper"), ("honorer", "Honorer"), (None, "…")), 26)
# ===================================================================== B : les signes sur les lieux
def jeu_B():
    st, play, r = partie_("an20"); s = r.screen; site, b = village(st); play.selected = 63
    sp = carte(st, play, r, site, 860, 500); col = couleur(st, r, 1); a = serie(st, site, b); vide = next(w for w, f, *_ in a["points"] if f < .05)
    vx, vy, _ = sp[1]
    force = lambda q: max(.05, min(1, (q.loyalty - 20) / 70))
    for i, (x, y, rad) in sp.items():
        q = st.bands[i]
        if q.tribe_id == 1 and not q.village:
            d = math.hypot(vx - x, vy - y); ux, uy = (vx - x) / d, (vy - y) / d; corde(s, x + ux * 15, y + uy * 15, vx - ux * 24, vy - uy * 24, force(q))
    def jarre(x, y, plein, ton):
        im = lisse(16, 24, lambda g, k: (pygame.draw.rect(g, C.nuit, (0, 0, 16 * k, 24 * k), border_radius=5 * k), pygame.draw.rect(g, mel(C.nuit, C.bois, .7), (2 * k, 2 * k, 12 * k, 20 * k), border_radius=4 * k), pygame.draw.rect(g, ton, (2 * k, (2 + 20 * (1 - plein)) * k, 12 * k, 20 * plein * k), border_radius=int(3 * k))))
        poser(s, im, x, y)
    for i, (x, y, rad) in sp.items():
        q = st.bands[i]
        if q.tribe_id != 1: continue
        if q.village: jeton(s, x, y, 20, col, village=True); etiquette(s, x, y + 27, "Anmae", 116); jarre(x + 26, y - 14, .43, AMBRE)
        else: jeton(s, x, y, 11, col, choisi=i == 63); jarre(x + 17, y - 13, 1.0, OR); etiquette(s, x + 37, y - 12, q.leader.name, q.population, "g") if i != 63 else None
    # la barre, mince : le temps, les quatre portes, les gens
    HB = 46; barre(s, HB); jouer(s, 12, 7, 3, 32); mot(s, "Automne, an 20", "h2", C.os, 106, 9); mot(s, "en pause", "petit", C.braise, 262, 13)
    x = 520
    for ic, nom in PORTES:
        s.blit(theme.icon(ic, 24, C.os), (x, 11)); w = 32 + mot(s, nom, "texte_gras", C.os, x + 32, 10)
        if nom == "Savoirs": appel_(s, x + w + 13, 22)
        x += w + 36
    poser(s, dizaine(26), 1266, 9); X = 1304 + mot(s, "362", "chiffre", C.os, 1304, 11); pygame.draw.polygon(s, VERT, [(X + 6, 27), (X + 11, 19), (X + 16, 27)]); s.blit(theme.icon("prestige", 24, C.ocre_jaune), (1424, 10)); mot(s, "100", "chiffre", C.os, 1454, 11)
    # les signes poses sur les lieux
    def panneau(px, py, x, y, signe, titre, note, ton, bouton=None):
        w = 52 + max(larg(titre, "petit_gras"), larg(note, "petit")) + 14; h = 50
        s.pose.append((x, y, w, h)); cx = min(max(px, x + 20), x + w - 20)
        pts = [(cx - 9, y + h - 1), (px, py), (cx + 9, y + h - 1)] if py > y else [(cx - 9, y + 1), (px, py), (cx + 9, y + 1)]
        poly = theme.chamfer((x, y, w, h), 6); pygame.draw.polygon(s, ton, pts, 3); pygame.draw.polygon(s, C.charbon, poly); pygame.draw.polygon(s, ton, poly, 1); pygame.draw.polygon(s, C.charbon, pts)
        sceau(s, x + 26, y + 25, 14, "veille") if signe == "veille" else s.blit(theme.icon(signe, 30, C.os), (x + 11, y + 10))
        mot(s, titre, "petit_gras", C.os, x + 52, y + 5); mot(s, note, "petit", C.lin, x + 52, y + 24); return x, y, w, h
    panneau(vx + 6, vy - 24, int(vx + 10), int(vy - 118), "veille", "Grenier vide l'été prochain", "personne ne mourra", AMBRE)
    panneau(vx + 40, vy - 150, int(vx + 10), int(vy - 169), "ble", "Manger les semences ?", "encore 16 semaines", C.bois_clair)
    nx, ny, _ = sp[63]
    panneau(nx - 4, ny - 18, int(nx - 60), int(ny - 104), "troupeau", "Chasser le troupeau ?", "encore 3 semaines", C.bois_clair)
    # la bulle de la bande choisie, accrochee a elle
    x, y, w, h = int(nx - 384), int(ny - 30), 340, 236; dalle(s, (x, y, w, h)); pygame.draw.polygon(s, C.charbon, [(x + w - 6, ny - 9), (nx - 16, ny), (x + w - 6, ny + 9)]); pygame.draw.lines(s, C.ocre, False, [(x + w - 3, ny - 9), (nx - 16, ny), (x + w - 3, ny + 9)], 1)
    X = x + 20 + mot(s, "Clan de Nera", "h1", C.os, x + 20, y + 12); gens(s, 50, X + 12, y + 19, 20, pas=-3)
    sceau(s, x + 30, y + 60, 9, "bien"); mot(s, "Nera passera l'hiver", "texte", C.os, x + 50, y + 48)
    geste(s, (x + 14, y + 80, w - 28, 46), "deposer", "Nourrir Anmae", "son surplus évite la faim", principal=True)
    geste(s, (x + 14, y + 132, w - 28, 46), "honorer", "Honorer", "le lien se renforce", VERT)
    boutons(s, x + 14, y + 188, (("camp", "Camper"), (None, "Autres ordres")), 30)
    mot(s, "Pour marcher : cliquez la carte.", "petit", C.lin, x + 20, y + h + 4) if False else None
    rendre(s, "jeu_B", 1 + 5 + 4 + 2 + 4)
# ===================================================================== un grand ecran : a gauche, la carte reste a droite
GX, GY, GW, GH = 14, 84, 1002, 768
def cadre(s, h=GH, x=GX, y=GY, w=GW):
    dalle(s, (x, y, w, h)); theme.button(s, (x + w - 52, y + 16, 36, 36), "", "second", icon_key="fermer")
def titre_grave(s, x, y, niveau, titre, sous=None, role="titre"):
    """La phrase de l'ecran : que se passe-t-il, est-ce grave."""
    sceau(s, x + 25, y + 26, 24, niveau); mot(s, titre, role, C.os, x + 64, y + (0 if sous else 6))
    if sous: phrase(s, sous, x + 64, y + 38)
def cas(st, site, b):
    """Les vrais « et si » d'Ilsen : ce que le jeu calcule pour chaque geste."""
    d = {"rien": serie(st, site, b), "ration": serie(st, site, b, ration=villages.ration_weeks(st, site, b))}
    base = dict(site.data.teams); site.data.teams = {"pecheurs": 3}; d["peche"] = serie(st, site, b); site.data.teams = base
    vrai = goods.output; goods.output = lambda a, c, k, *z: vrai(a, c, k, *z) + (22.5 if k == "pecheurs" else 0); d["achats"] = serie(st, site, b); goods.output = vrai
    return d
def perdus(s, n, x, y, h=24, col=ROUGE):
    """Ceux que l'on perdra : les memes pions, en rouge creux. Rend le bord droit."""
    for _ in range(n // 10): im = dizaine(h, ROUGE_SOMBRE, col); poser(s, im, x, y); x += im.get_width() - 3
    x += 2
    for _ in range(n % 10): p = personne(int(h * .82), ROUGE_SOMBRE, col); poser(s, p, x, y + h - int(h * .82)); x += p.get_width() - 1
    return x
def questions(s, x, y, liste):
    """Un grand ecran est ouvert : ce qui attend une reponse reste dans la barre."""
    for ti, note, ic in liste: x += tablette(s, x, y, ti, note, ic) + 12
Q48 = (("Soigner la fièvre ?", "10 sem.", "epidemie"), ("S'allier aux Lilimae ?", "10 sem.", "peuples"))
def rang_geste(s, x, y, w, icone, verbe, note, serie_, total, sort, ton, principal=False, h=66):
    """Un geste et son annee : le meme dessin que la grande frise, en petit."""
    poly = theme.chamfer((x, y, w, h), 7)
    if principal: theme.glow(s, (x, y, w, h), C.braise, .7)
    pygame.draw.polygon(s, OCRE if principal else C.cuir_clair, poly); pygame.draw.polygon(s, C.braise if principal else C.bois_clair, poly, 1)
    enc = C.nuit if principal else C.os; s.blit(theme.icon(icone, 38, enc), (x + 16, y + (h - 38) // 2))
    vw = mot(s, verbe, "h3", enc, x + 70, y + 11)
    if principal: mot(s, "conseillé", "petit", C.nuit, x + 70 + vw + 10, y + 13)
    mot(s, note, "petit_gras" if principal else "petit", C.nuit if principal else C.lin, x + 70, y + 35)
    fx, fw = x + 372, 300; pygame.draw.polygon(s, C.charbon, theme.chamfer((fx - 10, y + 9, w - 372 - 0, h - 18), 6)); mini_frise(s, fx, y + h // 2 - 9, fw, serie_, total, 18)
    X = fx + fw + 26; i = sort[0]
    if i: X = perdus(s, i, X, y + h // 2 - 12, 24) + 10
    else: sceau(s, X + 12, y + h // 2, 11, "bien"); X += 32
    mot(s, sort[1], "texte_gras", ton, X, y + h // 2 - 13)
def village_():
    st, play, r = partie_("an48"); s = r.screen; site, b = village(st); carte(st, play, r, site, 1290, 380); col = couleur(st, r, 1)
    d = cas(st, site, b); a = d["rien"]; N = 30; print({k: (v["vide"], v["perdus"], v["recolte"]) for k, v in d.items()})
    etiquette(s, 1290, 398, "Ilsen", 200, signe="grave")
    barre_temps(s, st, site, b, "Ilsen", 48, 1, "printemps", frise=False, sicles=121, prestige=99, monte=False)
    questions(s, 470, 21, Q48)
    cadre(s, 696); x, y, w = GX + 28, GY + 18, GW - 56
    jeton(s, x + 20, y + 22, 18, col, village=True); X = x + 52 + mot(s, "Ilsen", "titre", C.os, x + 52, y + 1); mot(s, "200 habitants", "texte", C.lin, X + 16, y + 12)
    y += 66; titre_grave(s, x, y, "grave", "La faim arrive dans 14 semaines", [("Si rien ne change, ",), ("70 personnes", ROUGE, "texte_gras"), (" mourront ou partiront.",)])
    gens(s, 200, x + w - 330, y + 1, 26, danger=70, largeur=332, pas=-2)
    # la preuve : l'annee, le grain, le trou
    y += 88; fx, fw = x + 4, w - 8; P = a["points"]; px = fw / N; hv = 118
    vivres(s, fx, y, fw, hv, P, N, a["recolte"], a["vide"]); bande_saisons(s, fx, y + hv, fw, 26, saisons(st, site.hex), N, "petit_gras")
    mot(s, "Le grain du village", "petit_gras", C.nuit, fx + 14, y + hv - 26)
    xf = fx + (a["vide"] + a["recolte"]) / 2 * px; f = theme.font("h3"); ww = f.size("8 semaines")[0] + 20
    pygame.draw.rect(s, ROUGE_SOMBRE, (int(xf - ww / 2), y + 34, ww, 50)); mot(s, "Rien à manger", "petit_gras", C.os, xf, y + 37, "c"); mot(s, "8 semaines", "h3", C.os, xf, y + 57, "c")
    xr = fx + a["recolte"] * px; s.blit(theme.icon("ble", 56, OR), (int(xr + 22), y + 20)); mot(s, "Récolte", "texte_gras", OR, xr + 50, y + 80, "c")
    pygame.draw.line(s, C.braise, (fx, y - 6), (fx, y + hv + 28), 3)
    # que faire
    y += hv + 48; mot(s, "Que faire ?", "h2", C.ocre_jaune, x, y); y += 34
    rang_geste(s, x, y, w, "vivres", "Manger moins", "deux fois moins de naissances", d["ration"], N, (0, "Tout le monde vit"), VERT, True, 70); y += 78
    rang_geste(s, x, y, w, "peche", "Pêcher plus", "les bûcherons vont à la rivière", d["peche"], N, (18, "18 perdus"), C.os, h=70); y += 78
    rang_geste(s, x, y, w, "commerce", "Ne plus payer en grain", "les achats aux voisins s'arrêtent", d["achats"], N, (32, "32 perdus"), C.os, h=70); y += 92
    # le reste du village
    tw = (w - 30) / 4
    for i, (ic, nom, note) in enumerate((("hutte", "Bâtir", "rien en chantier"), ("poterie", "Métiers", "3 équipes"), ("chef", "Familles", "unies"), ("armee", "Se défendre", "palissade"))):
        X = int(x + i * (tw + 10)); poly = theme.chamfer((X, y, int(tw), 54), 6); pygame.draw.polygon(s, C.charbon, poly); pygame.draw.polygon(s, C.bois_clair, poly, 1)
        s.blit(theme.icon(ic, 28, C.lin), (X + 14, y + 13)); mot(s, nom, "texte_gras", C.os, X + 54, y + 5); mot(s, note, "petit", C.lin, X + 54, y + 27); mot(s, "›", "h2", C.lin, X + tw - 20, y + 13)
    portes_bas(s, W - 14 - 4 * 92 - 18, H - 66, h=54, ouverte="Nous")
    rendre(s, "village", 1 + 5 + 1 + 3 + 4 + 4)
# ===================================================================== une chose a decider
def rang_choix(s, x, y, w, icone, verbe, note, h=84):
    poly = theme.chamfer((x, y, w, h), 7); pygame.draw.polygon(s, C.cuir_clair, poly); pygame.draw.polygon(s, C.bois_clair, poly, 1)
    s.blit(theme.icon(icone, 40, C.os), (x + 18, y + (h - 40) // 2)); mot(s, verbe, "h3", C.os, x + 76, y + h // 2 - 23); mot(s, note, "petit", C.lin, x + 76, y + h // 2 + 2)
    pygame.draw.polygon(s, C.charbon, theme.chamfer((x + 330, y + 9, w - 340, h - 18), 6)); return x + 348, y + h // 2
def evenement():
    st, play, r = partie_("an48"); s = r.screen; site, b = village(st); carte(st, play, r, site, 1210, 470); col = couleur(st, r, 1)
    etiquette(s, 1210, 488, "Ilsen", 200); s.blit(theme.medallion("epidemie", 20, "alerte"), (1190, 412))
    barre_temps(s, st, site, b, "Ilsen", 48, 1, "printemps", sicles=121, prestige=99, monte=False, choses=((10, "S'allier aux Lilimae ?", "10 sem.", "peuples", None), ("vide", "Grenier vide", "70 perdus", "grave", ROUGE)))
    w, h = 860, 438; x0, y0 = 14, H - h - 14; dalle(s, (x0, y0, w, h)); x, y, w = x0 + 26, y0 + 22, w - 52
    s.blit(theme.medallion("epidemie", 32, "alerte"), (x, y - 2)); mot(s, "La fièvre est à Ilsen", "titre", C.os, x + 82, y - 4); mot(s, "Que faire des malades ?", "h3", C.ocre_jaune, x + 82, y + 36)
    s.blit(theme.icon("sablier", 22, C.lin), (x + w - 154, y + 6)); mot(s, "10 semaines", "texte_gras", C.os, x + w - 126, y + 3); mot(s, "pour répondre", "petit", C.lin, x + w - 126, y + 26)
    y += 84; X, m = rang_choix(s, x, y, w, "vivres", "Bien les nourrir", "un cinquième du grain")
    X = perdus(s, 6, X, m - 13, 26) + 10; mot(s, "6 morts", "texte_gras", C.os, X, m - 13)
    sceau(s, x + 536, m, 11, "veille"); mot(s, "la faim viendra 3 semaines plus tôt", "petit", C.lin, x + 554, m - 11)
    y += 94; X, m = rang_choix(s, x, y, w, "feu", "Rites de guérison", "un pari")
    mot(s, "7 chances sur 10", "petit", C.lin, X, m - 30); X2 = perdus(s, 4, X, m - 4, 26) + 8; mot(s, "4 morts", "texte_gras", C.os, X2, m - 3)
    pygame.draw.line(s, C.bois_clair, (X + 178, m - 26), (X + 178, m + 24)); X += 198
    mot(s, "3 chances sur 10", "petit", C.lin, X, m - 30); X2 = perdus(s, 16, X, m - 4, 26) + 8; mot(s, "16 morts", "texte_gras", C.os, X2, m - 3)
    y += 94; X, m = rang_choix(s, x, y, w, "camp", "S'éloigner", "40 bras en moins, 8 semaines")
    X = perdus(s, 4, X, m - 13, 26) + 10; mot(s, "4 morts", "texte_gras", C.os, X, m - 13)
    mot(s, "choisi si vous ne répondez pas", "petit", C.lin, x + w - 24, m - 11, "d")
    y += 94; theme.button(s, (x + w - 120, y - 2, 120, 32), "Plus tard", "second", role="bouton")
    portes_bas(s, W - 14 - 4 * 92 - 18, H - 66, h=54)
    rendre(s, "evenement", 1 + 5 + 2 + 3 + 1 + 4)
# ===================================================================== un voisin
VOISINS = ((64, "Lilimae"), (69, "Tadiil"), (0, "Liur"), (0, "Armae"), (0, "Illiil"), (0, "Raurta"), (0, "Tae"), (0, "Rail"))
def mot_lien(v): return ("Amis", VERT) if v >= 30 else ("Bons voisins", VERT) if v >= 12 else ("Distants", C.lin) if v > -8 else ("Méfiants", AMBRE) if v > -30 else ("Ennemis", ROUGE)
def force_lien(v): return max(.05, min(1, .42 + v / 70))
def peuple():
    from src.kora import render_peuples
    st, play, r = partie_("an48"); s = r.screen; me = st.viewer; site, b = village(st)
    arli = next(q for q in st.sites.values() if q.name == "Arli"); carte(st, play, r, site, 1290, 380, vers=arli); col, eux = couleur(st, r, me), couleur(st, r, 64)
    jeton(s, 1290, 380, 18, eux, village=True); etiquette(s, 1290, 402, "Lilimae", 110)
    barre_temps(s, st, site, b, "Ilsen", 48, 1, "printemps", frise=False, sicles=121, prestige=99, monte=False); questions(s, 470, 21, (("Ilsen : faim dans 14 semaines", "", "grave"), Q48[0]))
    GH = 612; cadre(s, GH); x, y = GX + 22, GY + 22; mot(s, "Voisins", "h1", C.os, x + 4, y - 2); y += 46; LW = 262
    ids = [q if isinstance(q, int) else q.id for q in render_peuples.known_peoples(st)][:8]
    for i, q in enumerate(ids):
        v = diplo.relation(st, me, q); Y = y + i * 62; on = q == 64; poly = theme.chamfer((x, Y, LW, 56), 6)
        pygame.draw.polygon(s, mel(C.cuir, C.ocre, .3) if on else C.cuir, poly); pygame.draw.polygon(s, C.braise if on else C.bois, poly, 1)
        jeton(s, x + 26, Y + 28, 14, couleur(st, r, q), st.tribes[q].name[0]); mot(s, st.tribes[q].name, "texte_gras", C.os, x + 50, Y + 5)
        m, c = mot_lien(v); mot(s, m, "petit", c, x + 50, Y + 28); corde(s, x + 160, Y + 28, x + LW - 32, Y + 28, force_lien(v))
        if on: appel_(s, x + LW - 16, Y + 28)
    # la fiche
    fx, fw = x + LW + 28, GW - LW - 22 - 28 - 28; y = GY + 22; pygame.draw.line(s, C.bois, (fx - 14, GY + 24), (fx - 14, GY + GH - 24))
    jeton(s, fx + 20, y + 18, 17, eux, "L"); X = fx + 50 + mot(s, "Lilimae", "titre", C.os, fx + 50, y - 3); mot(s, "110 personnes", "texte", C.lin, X + 16, y + 8)
    y += 62; s.blit(theme.medallion("peuples", 24), (fx - 4, y)); mot(s, "Ils vous offrent leur alliance", "h1", C.os, fx + 60, y - 2); mot(s, "Chacun se battra pour l'autre.", "texte", C.lin, fx + 60, y + 30)
    s.blit(theme.icon("sablier", 22, C.lin), (fx + fw - 154, y + 6)); mot(s, "10 semaines", "texte_gras", C.os, fx + fw - 126, y + 3); mot(s, "pour répondre", "petit", C.lin, fx + fw - 126, y + 26)
    y += 84; h = 118; pygame.draw.polygon(s, C.charbon, theme.chamfer((fx, y, fw, h), 7)); m = y + 46
    v = diplo.relation(st, me, 64); jeton(s, fx + 44, m, 22, col, village=True); jeton(s, fx + fw - 44, m, 22, eux, "L"); corde(s, fx + 72, m, fx + fw - 72, m, force_lien(v)); mt, c = mot_lien(v); mot(s, mt, "h3", c, fx + fw / 2, m - 36, "c")
    mot(s, "Vous", "petit_gras", C.os, fx + 44, m + 26, "c"); mot(s, "Eux", "petit_gras", C.os, fx + fw - 44, m + 26, "c"); mot(s, "échanges · villages frères", "petit", C.lin, fx + fw / 2, m + 22, "c")
    # la force : une hache = dix guerriers de force
    y += h + 16; mot(s, "Vous êtes deux fois plus forts", "h3", C.os, fx, y); y += 32
    for qui, n, cc in (("Vous", round(diplo.power(st, me) / 10), C.os), ("Eux", round(diplo.power(st, 64) / 10), C.lin)):
        mot(s, qui, "petit_gras", cc, fx, y + 4)
        for i in range(n): s.blit(theme.icon("hache", 26, cc), (fx + 52 + i * 34, y))
        y += 34
    y += 14; mot(s, "Que faire ?", "h2", C.ocre_jaune, fx, y); y += 34; g = 10; gw = (fw - g) // 2
    geste(s, (fx, y, gw, 64), "honorer", "Accepter", "le lien se renforce", principal=True); geste(s, (fx + gw + g, y, gw, 64), "scinder", "Refuser", "le lien s'use un peu", C.lin); y += 74
    geste(s, (fx, y, gw, 64), "vivres", "Offrir des vivres", "mais Ilsen en manque", AMBRE); geste(s, (fx + gw + g, y, gw, 64), "evenement", "Autres demandes", "tribut, trêve, guerre…", C.lin)
    portes_bas(s, W - 14 - 4 * 92 - 18, H - 66, h=54, ouverte="Voisins")
    rendre(s, "peuple", 1 + 5 + 2 + 1 + 8 + 4 + 4)
# ===================================================================== le langage, sur une planche
def feuille():
    pygame.init(); pygame.display.set_mode((W, H)); s = Ecran((W, H)); s.noter(); s.pose = []; s.fill(C.charbon); return s
def langage():
    st, play, r = partie_("an48"); site, b = village(st); s = feuille(); a = cas(st, site, b); S = saisons(st, site.hex)
    mot(s, "Cinq signes, partout les mêmes", "titre", C.os, 48, 26); LX, CX = 48, 300; Y = [92, 236, 392, 536, 690]; HH = [130, 142, 130, 140, 146]
    for y, h, nom, quoi in zip(Y, HH, ("Les gens", "Les vivres", "Le temps", "Le lien", "Le danger"), ("Qui ? Combien ?", "Jusqu'à quand ?", "Quand ?", "Tiendra-t-il ?", "Est-ce grave ?")):
        pygame.draw.polygon(s, C.cuir, theme.chamfer((28, y, W - 56, h), 8)); mot(s, nom, "h1", C.ocre_jaune, LX, y + h / 2 - 34); mot(s, quoi, "texte", C.lin, LX, y + h / 2 + 4)
    def case(i, n, y, t, dessin, w=None):
        w = w or (W - 56 - CX + 10) / n; x = CX + i * w; dessin(int(x), w); mot(s, t, "texte", C.os, x, y)
    # les gens
    y = Y[0]; im = lambda x, y_, h, *c: poser(s, personne(h, *c), x, y_)
    case(0, 5, y + 88, "une personne", lambda x, w: im(x, y + 34, 38)); case(1, 5, y + 88, "dix personnes", lambda x, w: poser(s, dizaine(44), x, y + 28))
    case(2, 5, y + 88, "23 personnes", lambda x, w: gens(s, 23, x, y + 34, 38)); case(3, 5, y + 88, "un clan de 50", lambda x, w: gens(s, 50, x, y + 38, 32)); case(4, 5, y + 88, "10 seront perdues", lambda x, w: gens(s, 50, x, y + 38, 32, danger=10))
    # les vivres
    y = Y[1]; w3 = 392
    def v(cle, x):
        d = a[cle]; p = d["points"]; vd = d["vide"] if d["vide"] >= 0 else None; vivres(s, x, y + 22, 330, 48, p, 30, d["recolte"], vd); bande_saisons(s, x, y + 70, 330, 20, S, 30); s.blit(theme.icon("ble", 36, OR), (int(x + d["recolte"] * 11 + 8), y + 26))
    case(0, 3, y + 104, "il y a de quoi manger", lambda x, w: v("ration", x), w3); case(1, 3, y + 104, "deux semaines de faim", lambda x, w: v("peche", x), w3); case(2, 3, y + 104, "huit semaines de faim", lambda x, w: v("rien", x), w3)
    # le temps
    y = Y[2]; x, w = CX, 1120; px = w / 52; pygame.draw.rect(s, C.charbon, (x, y + 20, w, 26)); bande_saisons(s, x, y + 46, w, 24, S, 52, "petit_gras"); pygame.draw.rect(s, C.braise, (x - 2, y + 14, 4, 62)); mot(s, "aujourd'hui", "texte", C.braise, x, y + 84)
    for sem, t, ic in ((10, "une réponse à donner", "peuples"), (22, "la récolte", "ble"), (35, "l'hiver", "hiver")):
        X = x + sem * px; pygame.draw.line(s, C.lin, (X, y + 36), (X, y + 92), 2); pygame.draw.circle(s, C.lin, (int(X), y + 36), 4); s.blit(theme.medallion(ic, 14), (int(X - 14), y + 14)); mot(s, t, "texte", C.os, X, y + 92, "c")
    # le lien
    y = Y[3]; col, eux = couleur(st, r, 1), couleur(st, r, 64)
    def l(f): return lambda x, w: (jeton(s, x + 16, y + 52, 14, col, village=True), corde(s, x + 38, y + 52, x + 168, y + 52, f), jeton(s, x + 190, y + 52, 14, (220, 70, 70)))
    for i, (f, t) in enumerate(((.95, "solide"), (.55, "tient bon"), (.27, "s'use"), (.16, "près de rompre"), (.03, "rompu : ils partent"))): case(i, 5, y + 94, t, l(f))
    # le danger
    y = Y[4]
    for i, (n, t, u) in enumerate((("bien", "Tout va bien", "rien à faire"), ("veille", "À surveiller", "vous avez le temps d'agir"), ("grave", "Des gens vont mourir", "agissez : on dit toujours combien"))):
        X = CX + i * w3; sceau(s, X + 28, y + 70, 26, n); mot(s, t, "h3", C.os, X + 72, y + 46); mot(s, u, "texte", C.lin, X + 72, y + 72)
    rendre(s, "langage", 0)
# ===================================================================== sa partie, an 3 : quand tout va, l'ecran se tait
def jeu_debut():
    st, play, r = partie_("debut"); s = r.screen; me = st.viewer; ilta = st.bands[1]; play.selected = 1
    sp = carte(st, play, r, ilta, 768, 458); col = couleur(st, r, me); S = saisons(st, points.cell_of(st.world, *points.point_of(st.world, ilta)))
    for i, (x, y, rad) in sp.items():
        q = st.bands[i]
        if q.tribe_id != me: continue
        if i == 1: pygame.draw.circle(s, C.os, (int(x), int(y)), 15, 2); etiquette(s, x + 18, y - 11, "Ilta", 15, "g")
        else: etiquette(s, x + 14, y - 11, q.leader.name, q.population, "g")
    barre_temps(s, st, None, None, "", 3, 1, "automne", frise=False, prestige=30, monte=True)
    pw = (X1 - X0) / SEM; bande_saisons(s, X0, 45, X1 - X0, 20, S, SEM); pygame.draw.rect(s, C.braise, (X0 - 2, 5, 3, 64)); h0 = S[0][1]; h1 = h0 + S[1][1]
    sceau(s, X0 + h0 * pw + 12, 26, 11, "bien"); mot(s, "Tous passeront l'hiver", "petit_gras", C.os, X0 + h0 * pw + 32, 15); mot(s, "L'année", "petit_gras", C.lin, X0 - 12, 44, "d")
    bw = tablette(s, X0 - 2, HB + 10, "But : fonder un village", "", "hutte", h=36); s.pose.append((X0 + bw + 2, HB + 10, 190, 36)); p = theme.chamfer((X0 + bw + 4, HB + 10, 180, 36), 6); pygame.draw.polygon(s, OCRE, p); pygame.draw.polygon(s, C.braise, p, 1); mot(s, "Apprendre à camper", "texte_gras", C.nuit, X0 + bw + 94, HB + 16, "c")
    x, y, w, h = 14, H - 154, 404, 140; dalle(s, (x, y, w, h)); jeton(s, x + 32, y + 32, 14, col); X = x + 56 + mot(s, "Bande d'Ilta", "h1", C.os, x + 56, y + 12); gens(s, 15, X + 14, y + 18, 24)
    sceau(s, x + 32, y + 66, 9, "bien"); mot(s, "Ilta passera l'hiver", "texte", C.os, x + 56, y + 54); geste(s, (x + 14, y + 84, w - 74, 42), "pas", "Marcher", "cliquez un lieu sur la carte"); boutons(s, x + w - 52, y + 90, ((None, "…"),), 30)
    portes_bas(s, W - 14 - 4 * 92 - 18, H - 66, h=54, appel=())
    rendre(s, "jeu_debut", 1 + 5 + 3 + 5)
# ===================================================================== les causes, prouvees en image
AVANT = ICI / "avant"
def coupe(s, nom, zone, x, y, k=1.0):
    im = pygame.image.load(str(AVANT / f"{nom}.png")).convert().subsurface(zone); w, h = int(zone[2] * k), int(zone[3] * k)
    if k != 1: im = pygame.transform.smoothscale(im, (w, h))
    s.blit(im, (x, y)); pygame.draw.rect(s, C.ocre, (x - 1, y - 1, w + 2, h + 2), 1); return h
def causes():
    partie_("an48"); s = feuille(); CW, CH = 752, 416
    for i, (titre, note) in enumerate((("Une seule faim, six endroits", "Chacun la dit avec d'autres mots. Les 70 perdus se lisent ailleurs."), ("Des chiffres sans mesure", "2,42 fois quoi ? 1439 vivres, est-ce beaucoup ?"), ("L'impossible cache le possible", "Huit lignes sur treize ne servent à rien aujourd'hui."), ("Le temps est écrit, jamais montré", "Il faut comparer 10, 21 et 22 de tête."))):
        x, y = 12 + (i % 2) * (CW + 8), 12 + (i // 2) * (CH + 8); pygame.draw.polygon(s, C.cuir, theme.chamfer((x, y, CW, CH), 8)); jeton(s, x + 34, y + 36, 17, C.ocre, str(i + 1)); mot(s, titre, "h1", C.os, x + 64, y + 14); mot(s, note, "texte", C.lin, x + 64, y + 46)
        X, Y = x + 24, y + 86
        if i == 0:
            coupe(s, "an48_carte", (10, 59, 273, 30), X, Y); coupe(s, "an48_village_village", (236, 151, 194, 58), X, Y + 42); coupe(s, "an48_village_batiments", (686, 222, 314, 58), X + 214, Y + 42); coupe(s, "an48_village_village", (186, 520, 252, 26), X + 300, Y + 2)
            coupe(s, "an48_village_village", (456, 361, 634, 21), X, Y + 114); coupe(s, "an48_decisions", (542, 304, 700, 24), X, Y + 149); coupe(s, "an48_decisions", (542, 467, 620, 22), X, Y + 214); mot(s, "ailleurs, au bas d'une fiche", "petit", C.lin, X, Y + 242)
        if i == 1: coupe(s, "an48_village_village", (838, 151, 596, 58), X, Y); coupe(s, "an48_village_village", (236, 151, 394, 58), X, Y + 72); coupe(s, "an48_village_village", (456, 380, 400, 56), X, Y + 144); coupe(s, "an48_village_metiers", (30, 215, 700, 100), X, Y + 214)
        if i == 2: coupe(s, "an48_decisions", (42, 214, 456, 212), X, Y, .92); coupe(s, "an48_village_batiments", (686, 458, 314, 206), X + 436, Y, .88); coupe(s, "an20_bande_depliee", (18, 710, 460, 98), X, Y + 206); coupe(s, "an20_bande", (18, 774, 390, 34), X, Y + 290) if False else None
        if i == 3: coupe(s, "an48_carte", (10, 95, 273, 62), X, Y); coupe(s, "an48_village_village", (34, 315, 380, 22), X, Y + 78); coupe(s, "an48_ev_fievre_village", (520, 346, 490, 22), X, Y + 114); coupe(s, "an48_decisions", (542, 304, 700, 24), X, Y + 150); coupe(s, "an48_village_village", (437, 151, 194, 58), X + 300, Y + 2)
    rendre(s, "causes", 0)
# ===================================================================== neuf portes -> quatre ; un ecran se lit toujours pareil
def portes():
    partie_("an48"); s = feuille(); mot(s, "Neuf portes deviennent quatre", "h1", C.os, 40, 22); mot(s, "Chaque écran se lit pareil", "h1", C.os, 700, 22)
    noms = ("Savoirs", "Village", "Peuples", "Journal", "Décisions", "Guerre", "Commerce", "Trésor", "Pays"); ic = ("savoir", "village", "peuples", "journal", "couronne", "combat", "commerce", "tresor", "balance"); vers = (3, 0, 1, 4, 2, 1, 1, 2, 2); ordre = (1, 2, 5, 6, 4, 7, 8, 0, 3)
    yd = [118, 288, 448, 608, 738]; ya = lambda i: 84 + i * 82
    for k, i in enumerate(ordre): pygame.draw.aaline(s, C.ocre, (180, ya(k) + 32), (330, yd[vers[i]] + 34)); pygame.draw.line(s, C.ocre, (180, ya(k) + 32), (330, yd[vers[i]] + 34), 2)
    for k, i in enumerate(ordre): p = theme.chamfer((40, ya(k), 140, 64), 6); pygame.draw.polygon(s, C.cuir, p); pygame.draw.polygon(s, C.bois_clair, p, 1); s.blit(theme.icon(ic[i], 26, C.lin), (52, ya(k) + 19)); mot(s, noms[i], "petit_gras", C.os, 88, ya(k) + 21)
    for j, ((icn, n), quoi) in enumerate(zip(PORTES + (("printemps", "La date"),), ("le village, les clans", "amitiés, échanges, guerres", "décisions, lois, budget", "l'arbre des savoirs", "ce qui s'est passé"))):
        p = theme.chamfer((330, yd[j], 310, 70), 7); pygame.draw.polygon(s, C.charbon if j < 4 else C.cuir, p); pygame.draw.polygon(s, C.braise if j < 4 else C.bois_clair, p, 1); s.blit(theme.icon(icn, 36, C.os), (346, yd[j] + 17)); mot(s, n, "h3", C.os, 398, yd[j] + 11); mot(s, quoi, "petit", C.lin, 398, yd[j] + 36)
    im = pygame.image.load(str(SORTIE / "village.png")).convert().subsurface((14, 84, 1002, 698)); k = .60; ww, hh = int(1002 * k), int(698 * k); x, y = 700, 84; s.blit(pygame.transform.smoothscale(im, (ww, hh)), (x, y)); pygame.draw.rect(s, C.ocre, (x - 1, y - 1, ww + 2, hh + 2), 1)
    for n, (yy, t, q) in enumerate(((66, "Que se passe-t-il ?", "une phrase, un signe"), (142, "La preuve", "une image"), (272, "Que faire ?", "trois gestes, leur suite"), (394, "Le reste", "rangé derrière"))):
        X = x + ww + 34; jeton(s, X, y + yy, 15, C.ocre, str(n + 1)); pygame.draw.line(s, C.ocre, (x + ww + 2, y + yy), (X - 17, y + yy), 2); mot(s, t, "texte_gras", C.os, X + 24, y + yy - 24); mot(s, q, "petit", C.lin, X + 24, y + yy)
    y = 560; mot(s, "Trois niveaux, jamais plus", "h1", C.os, 700, y)
    for n, (f, z, t) in enumerate((("jeu_A", (0, 0, 1536, 864), "la carte"), ("jeu_A", (0, 660, 440, 204), "la fiche : un clic"), ("village", (0, 0, 1536, 864), "l'écran : deux clics"))):
        im = pygame.image.load(str(SORTIE / f"{f}.png")).convert().subsurface(z); wv = 254; hv = 143; q = min(wv / z[2], hv / z[3]); im = pygame.transform.smoothscale(im, (int(z[2] * q), int(z[3] * q))); X = 700 + n * 274
        s.blit(im, (X, y + 50 + (hv - im.get_height()) // 2)); pygame.draw.rect(s, C.bois_clair, (X, y + 50 + (hv - im.get_height()) // 2, im.get_width(), im.get_height()), 1); mot(s, t, "texte", C.os, X, y + 200)
    rendre(s, "portes", 0)
# ===================================================================== aujourd'hui, pour comparer
def avant_():
    from src.kora.partie import fresh_ui
    def prise(nom, partie, choisi=None, plier=False, side=None, ev=None, **ui):
        st, play, r = partie_(partie); play.ui = fresh_ui(); play.side_panel = side
        if choisi: play.selected = choisi
        if partie == "an48" and not ev and not ui and not side: carte(st, play, r, village(st)[0], 790, 415); play.ui = fresh_ui()
        elif not ui and not side: carte(st, play, r, village(st)[0] or st.bands[1], 760, 470); play.ui = fresh_ui()
        play.ui.update(ui)
        if ev: play.open_event(next(i.uid for i in st.events.pending if i.event_id == ev))
        if plier: play.card_toggle()
        image(play, r, 4)
        if plier: play.card_toggle()
        s = r.screen; pygame.image.save(s, str(SORTIE / f"avant_{nom}.png")); m, n, t = mesurer(s); c = 100 * carte_couverte.measure(r, r.guet.rects)["tout"]
        cl = sum(len(v) for k, v in vars(r).items() if k.endswith("hits") and isinstance(v, (list, dict))); print(f"avant_{nom}: {m} mots, {n} nombres, carte cachee {c:.1f} %, a cliquer {cl}, tailles {dict(sorted(t.items()))}")
        print("   ", {k: len(v) for k, v in vars(r).items() if k.endswith("hits") and isinstance(v, (list, dict)) and v})
    vil = village(partie_("an48")[0])[0].id
    prise("jeu", "an20", 63); prise("jeu_deplie", "an20", 63, True); prise("debut", "debut", 1)
    prise("village", "an48", village_open=vil, village_page="village"); prise("peuple", "an48", side="peuples"); prise("evenement", "an48", ev="fievre_village")
if __name__ == "__main__":
    for n in sys.argv[1:]: globals()[{"village": "village_", "avant": "avant_"}.get(n, n)]()
