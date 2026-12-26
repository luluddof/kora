"""controle.py FICHIERS... : verifie le format des donnees du modele d'histoire (MODELE.txt)."""
import ast, sys, re, os
F="chaleur tranchant force rotation fil contenir conserver porter_terre porter_eau memoire compter mesurer coordonner batir extraire chimie echanger".split()
R="""silex obsidienne argile cuivre etain fer plomb_argent or charbon sel salpetre_soufre pierre bois bois_elastique bois_haut
cereales_seches mil riz mais tubercules legumineuses lin coton soie roseau vigne_olivier chien mouton_chevre porc volaille boeuf buffle cheval ane chameau lama
riviere crue mer steppe foret montagne desert pluie vent""".split()
G="maisons anciens guerriers pretres palais marchands maitres dependants ouvriers savants".split()
T="nombre inegalite etrangers sol_epuise faim epidemie dette conquete succession bois_rare doute travail_force guerre_longue marche ville goulot eau".split()
S="generation moyen court_circuit filiere transversale".split()
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lire import lire
def main(ps):
    E=[]; tout={}
    for p in ps:
        d=lire(p)
        for k,v in d.items():
            if isinstance(v,list): tout.setdefault(k,[]).extend((os.path.basename(p),x) for x in v if isinstance(x,dict))
    for k,v in tout.items():
        vu={}
        for p,x in v:
            i=x.get("id")
            if not i or not re.fullmatch(r"[a-z0-9_]+",i): E.append(f"{p} {k}: id invalide {i!r}")
            if i in vu: E.append(f"{p} {k}: {i} en double (aussi {vu[i]})")
            vu[i]=p
    fil={x["id"]:[o[0] for o in x["operations"]] for _,x in tout.get("FILIERES",[])}
    for p,x in tout.get("FILIERES",[]):
        s=sum(o[2] for o in x["operations"])
        if abs(s-1)>.011: E.append(f"{p} filiere {x['id']}: somme {s:.2f}")
    tech={x["id"] for _,x in tout.get("TECHNIQUES",[])}; prem={}
    for p,x in tout.get("TECHNIQUES",[]):
        i=x["id"]
        for c in "nom filiere operation sorte demande phenomenes matieres fournit par_generation travail echelle capital tient cree parents premier sur".split():
            if c not in x: E.append(f"{p} {i}: manque {c}")
        for c in ("demande","fournit","par_generation"):
            for f in x.get(c,{}):
                if f not in F: E.append(f"{p} {i}: fonction inconnue {f}")
        for g in x.get("tient",{}):
            if g not in G: E.append(f"{p} {i}: groupe inconnu {g}")
        if x.get("tient") and abs(sum(x["tient"].values())-1)>.011: E.append(f"{p} {i}: tient ne fait pas 1")
        for t in x.get("cree",[]):
            if t not in T: E.append(f"{p} {i}: tension inconnue {t}")
        for l in x.get("matieres",[]):
            for r in (l if isinstance(l,list) else [l]):
                if r not in R: E.append(f"{p} {i}: ressource inconnue {r}")
        if x.get("sorte") not in S: E.append(f"{p} {i}: sorte {x.get('sorte')}")
        f=x.get("filiere")
        if f in fil:
            if x.get("operation") not in fil[f]: E.append(f"{p} {i}: operation {x.get('operation')} pas dans {f}")
            if x.get("travail")==1.0 : prem.setdefault((f,x.get("operation")),i)
        elif f!="transversale": E.append(f"{p} {i}: filiere inconnue ici {f}")
        for q in x.get("parents",[]):
            if q not in tech: E.append(f"{p} {i}: parent absent {q} (permis si autre fichier)")
    for f,ops in fil.items():
        for o in ops:
            if (f,o) not in prem: E.append(f"filiere {f}, operation {o}: pas de facon de depart (travail=1.0)")
    print("\n".join(E) or "format correct"); print({k:len(v) for k,v in tout.items()}, f"{len(E)} remarque(s)")
if __name__=="__main__": main(sys.argv[1:])
