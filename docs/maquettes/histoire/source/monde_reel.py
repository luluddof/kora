"""monde_reel.py [graine] [fin] : le moteur sur les quatorze vraies regions du banc."""
import sys, time, moteur as M
def corrige(D):
    """Une bete de guerre se dresse pendant des generations : c'est une capacite a part (une roue a eau ne part pas en guerre)."""
    for i, v in dict(chars=2.2, char_leger=2.2, cheval_monte=2.4, archers_montes=2.4, cavaliers_empruntes=0, confederation_steppe=2.4, etrier=2.4, cataphractes=2.4, cavalerie_lourde=2.4, ost_feodal=2.4, chameau_guerre=2.3).items():
        if i in D.arme: D.arme[i]["demande"].pop("force", 0); D.arme[i]["demande"]["dresser"] = v
    for i, v, g in (("nomades", 2.2, 0.15), ("bete_attelee", 2.0, 0.2), ("collier_cheval", 3.0, 0), ("bete_de_bat", 1.7, 0.1)):
        t = D.tech[i]; t["fournit"]["dresser"] = v
        if g: t.setdefault("par_generation", {})["dresser"] = g
    betes = {"boeuf", "buffle", "ane", "cheval", "chameau"}
    for t in D.tech.values():                                                         # ce qu'une bete tire demande une bete dressee, pas un moulin
        m = [g if isinstance(g, list) else [g] for g in t.get("matieres", [])]
        if "force" in t["demande"] and any(set(g) <= betes for g in m): t["demande"]["dresser"] = t["demande"].pop("force")
    # la poudre vient des remedes et des sels qu'on chauffe, pas du haut fourneau
    D.phen["poudre_qui_eclate"] = dict(id="poudre_qui_eclate", nom="Le mélange qui brûle sans air", vu_en=["soin_plantes", "eau_de_vie"], demande={"chimie": 2.9, "memoire": 3.8, "mesurer": 2.6}, rarete=4, matieres=["salpetre_soufre"],
                                       histoire="On cherchait un remède de longue vie. On a brûlé la maison.")
    for i in D.arme.values():
        if "combustion_vive" in i.get("phenomenes", ()):
            i["phenomenes"] = [p if p != "combustion_vive" else "poudre_qui_eclate" for p in i["phenomenes"]]
            if i["demande"].get("chimie", 0) > 2.4: i["demande"]["chimie"] = 2.6 if i["id"] == "lance_a_feu" else 3.0
    for x in list(D.arme.values()) + [D.phen["tube_qui_pousse"]]:                       # les armes comptaient les melanges sur une autre echelle que les metiers
        if x["demande"].get("chimie", 0) > 2.6: x["demande"]["chimie"] = round(2.2 + (x["demande"]["chimie"] - 2) * 0.3, 2)
    D.phen["cheval_refuse"]["matieres"] = ["cheval"]
    D.arme["trebuchet"]["demande"].update(batir=3.5, mesurer=2.8, coordonner=4.2)                  # cent hommes qui tirent ensemble, devant des murs de pierre
    D.tech["jetons_argile"]["matieres"] = [["argile"]]
    for x in list(D.tech.values()) + list(D.idee.values()):
        for m in (" (quipu)", " (mita)", " (ayllu)"): x["nom"] = x["nom"].replace(m, "")            # un mot des Andes n'a rien a faire au Proche-Orient
    if "bronze" in D.repere: D.repere["bronze"]["dates"]["afrique_ouest"] = 850; D.repere["monnaie"]["dates"]["steppe"] = 1250    # Igbo-Ukwu ; la Horde d'or
    D.tech["variolisation"]["demande"]["compter"] = 2.6
    D.tech["zero_positionnel"]["demande"].update(compter=3, memoire=3.6, echanger=3.4)
    D.tech["voile_carree"]["demande"].update(fil=2.8, porter_eau=2)
    D.tech["terrasses"]["demande"].update(coordonner=2.8)
    D.arme["cavaliers_empruntes"]["sauf"] = "cheval"
    D.tech["nomades"]["fournit"]["conserver"] = 2.0                                  # le troupeau est une reserve qui marche
    D.tech["bete_de_bat"]["matieres"] = [["ane", "lama", "cheval", "boeuf", "buffle", "chameau"]]        # un chien ne porte pas la charge d'un ane
    D.tech["puddlage"]["demande"].update(mesurer=4.2, chimie=3.2)
    for t in D.tech.values():                                                         # un creuset n'est qu'une boule d'argile : c'est le feu qui compte
        if t["filiere"] == "metal" and 0 < t["demande"].get("contenir", 0) <= 2: del t["demande"]["contenir"]
    # des choses venues bien trop tot : les donnees oubliaient ce qu'elles demandent vraiment (la meme regle partout, jamais une date)
    for i, d in dict(quarantaine=dict(coordonner=4.6, memoire=4, porter_eau=3.8), salaison_tonneau=dict(contenir=3.6, porter_eau=3.8, echanger=4), maison_malades=dict(memoire=3.8, coordonner=4.6, echanger=4),     # il faut une ville, un registre, un port
                     cordes_nouees=dict(compter=2.4, conserver=2.6, coordonner=4), pont_de_corde=dict(coordonner=4), ligue_conseils=dict(coordonner=2.6, memoire=2.4), chuno=dict(coordonner=2.2),                      # il faut deja un Etat, ou presque
                     pilon_bascule=dict(tranchant=3.6, batir=2, rotation=1.5), moulin_vent=dict(rotation=3.1, force=4, batir=2.8), batteuse=dict(force=4.5, rotation=3.9, tranchant=6, mesurer=3.8),                 # il faut un charpentier de moulins
                     dorure_surface=dict(chaleur=3.6, chimie=2.2), verre_clair=dict(chaleur=4.1, chimie=2.2), eaux_fortes=dict(chaleur=3.6), cheminee_tirage=dict(chaleur=4.1), biere_au_houblon=dict(contenir=3.8, memoire=3.6),
                     partie_double=dict(compter=3, memoire=4.1, echanger=4.6), alphabet=dict(memoire=3.1, echanger=2.8), papier=dict(memoire=3.8), variolisation=dict(memoire=4.2, coordonner=4.6), charbon_terre=dict(extraire=3.3, chaleur=4.2),
                     bete_de_bat=dict(fil=2, conserver=2, echanger=2), etang_carpes=dict(coordonner=3)).items():                                                                                                # il faut deja des troupeaux et de quoi troquer
        D.tech[i]["demande"].update(d)
    D.phen["elasticite"] = dict(id="elasticite", nom="Ce qui plie et revient d'un coup", vu_en=["arc_simple", "foret_a_archet", "tour_a_perche"], demande={}, rarete=2, histoire="La corne et le tendon reviennent plus vite que le bois. On les colle ensemble pour voir.")
def monde(D, graine=1, dt=20, sans=(), couper=False, retire=()):
    P = {}
    for r in D.region.values():
        if r["id"] in retire: continue
        p = M.Peuple(D, r["id"], {k: v for k, v in r["ressources"].items() if k not in sans}, r.get("isolement", 0.3), max(0.12, min(4.0, (r.get("millions_an1", 5) / 8) ** 0.8)))
        p.arrive = {k: tuple(v) for k, v in (r.get("arrive") or {}).items() if k not in sans}; P[r["id"]] = p
    if not couper:
        for r in D.region.values():
            if r["id"] in P: P[r["id"]].voisins = [P[v] for v in r["voisins"] if v in P]
    return M.Monde(D, list(P.values()), graine, -10000, dt)
if __name__ == "__main__":
    D = M.Donnees(corrige=corrige); g = int(sys.argv[1]) if len(sys.argv) > 1 else 1; fin = int(sys.argv[2]) if len(sys.argv) > 2 else 1850
    print({k: len(v) for k, v in dict(fil=D.fil, tech=D.tech, phen=D.phen, arme=D.arme, idee=D.idee, quest=D.quest, region=D.region).items()}, "transversales", len(D.trans))
    t = time.time(); m = monde(D, g).court(fin); print("temps", round(time.time() - t, 1), "s")
    for p in m.p:
        print(f"{p.nom:18} P={p.P:6.1f} K={p.K:6.1f} surplus={p.surplus:.2f} connus={len(p.connu):3} phen={len(p.phen):2} armes={len(p.a):2} idees={sum(len(d) for d in p.idees.values())}", " ".join(f"{k[:5]}{v:.1f}" for k, v in p.F.items()))
