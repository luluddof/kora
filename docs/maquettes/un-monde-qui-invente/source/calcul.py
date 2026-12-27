"""Relit les fichiers JSON de ce dossier et refait les nombres du RAPPORT.
  python calcul.py verifier   : aucune loi ne nomme une technique ; tout ce qu'une loi lit existe
  python calcul.py societes   : 12 societes de reglage, 6 d'epreuve, et le temoin melange
  python calcul.py chaines    : les techniques imaginaires, chacune sur deux peuples, 300 ans
  python calcul.py chaine NOM PEUPLE
  python calcul.py liens      : quel lien tient, a chaque etage d'un peuple
  python calcul.py boucles    : les exemples des boucles lentes et de l'adaptation
Python seul, aucune dependance. Aucun hasard, sauf le temoin (graine fixe).
Rien ne CHOISIT ici : tout est une part ou un curseur de 0 a 1, qui glisse avec un retard.
"""
import json,math,copy,random,sys,os,re
ICI=os.path.dirname(os.path.abspath(__file__))
def lire(n):
    with open(os.path.join(ICI,n),encoding='utf-8') as f: return json.load(f)
GR=lire('grandeurs.json'); LO=lire('lois.json'); GM=lire('grammaire.json'); SO=lire('societes.json'); PEUPLES=lire('peuples.json'); TECHS=lire('techniques.json')
G_IDS=[g['id'] for g in GR['grandeurs']]
ORDRE=LO['ordre_de_calcul']; PAR_ID={l['id']:l for l in LO['lois']+LO['etapes']}
CURS={c['score']:c for c in LO['curseurs']}; ETATS=[c['id'] for c in LO['curseurs']]
RETARD={c['id']:c['retard'] for c in LO['curseurs']}; RETARD['impot']=LO['retard_impot']; MEMOIRE=LO['memoire']
def sig(x): return 1/(1+math.exp(-max(-60,min(60,x))))
def borne(x,a,b): return max(a,min(b,x))
def melange(**k):
    """des parts, pas un choix : la forme qui coute moins prend plus de place, les autres restent."""
    bas=min(k.values()); p={n:math.exp(-(v-bas)/0.15) for n,v in k.items()}; t=sum(p.values())
    return dict(sorted(((n,v/t) for n,v in p.items()),key=lambda t:-t[1]))
OUTILS=dict(sig=sig,borne=borne,melange=melange,log=math.log,log10=math.log10,exp=math.exp,sqrt=math.sqrt,min=min,max=max,abs=abs)
COD=[(PAR_ID[i]['sortie'],compile(PAR_ID[i]['calcul'],i,'eval')) for i in ORDRE]
def cible(score,largeur,x): return sig(4*(score/largeur+MEMOIRE*(2*x-1)))

# --- 1. une societe : grandeurs + lieu -> sorties
def juger(G,L,avant=None,densite=None,aise=0.1,dt=None):
    """avant : ou etaient les curseurs. dt : annees passees (None : une photo, sans memoire)."""
    o=dict(G); o.update({'l_'+k:v for k,v in L.items()}); o['aise']=aise; et={}
    for k,v in (('l_ordre',1.0),('l_melange',.5),('l_colere',0.0)): o.setdefault(k,v)
    for s,c in COD:
        v=eval(c,{'__builtins__':{}},{**OUTILS,**o}); o[s]=v
        if s=='densite':
            o['densite_permise']=v
            if densite is not None: o[s]=densite
        if s in CURS:
            nom,w=CURS[s]['id'],CURS[s]['largeur']; et[nom]='haut' if v>w else('bas' if v<-w else 'les deux')
            if avant is None: o[nom]=sig(4*v/w)
            elif dt is None: o[nom]=avant[nom]
            else: x=avant[nom]; o[nom]=x+(cible(v,w,x)-x)*(1-math.exp(-dt/RETARD[nom]))
        if s=='impot' and avant and avant.get('impot') and dt is not None:
            k=1-math.exp(-dt/RETARD['impot']); o[s]=dict(sorted(((n,avant['impot'][n]*(1-k)+v[n]*k) for n in v),key=lambda t:-t[1]))
    o['_etats']=et; return o

# --- 2. des procedes en usage -> les grandeurs. Rien ici ne connait le nom d'une technique.
def meilleur(l,k): return min(l,key=lambda p:p[k])
def grandeurs(p):
    S=p['S']; L=p['lieu']
    ab=meilleur(S['abriter'],'perdus')['perdus']; lum=meilleur(S['eclairer'],'prix')['prix']
    heures=(9.2+.5*min(3,.02/lum))*(1-ab); jours=150*heures/8.2
    cr=S['creuser']; terre=min(c['terre'] for c in cr); roche=min(c['roche'] for c in cr)
    t=p['terre_a_gagner']; cout=t['terre']*terre+t['roche']*roche
    ref=S['nourrir'][0]; benef=ref['kcal_ha']*ref['repos']*(t['gain']-1)/850*150
    u=t['part_max']/(1+(cout/max(1,benef))**2) if t['part_max'] else 0
    pic=lambda f:1+(1-f['moisson']/12)*1.2
    N=[]
    for f in S['nourrir']:
        k=f['kcal_ha']*(1+(u*(t['gain']-1) if f['ancre']>=.15 else 0)); N.append([f,k,850/k*f['jours_ha']*pic(f)+850/(k*f['repos'])*8])
    anc=[x for x in N if x[0].get('part') is not None]; neuf=[x for x in N if x[0].get('part') is None]
    ca=sum(x[0]['part']*x[2] for x in anc); pn=min(.9,sum(x[0].get('part_max',.8)/(1+(x[2]/ca)**3) for x in neuf))
    parts=[(x[0],x[1],x[0]['part']*(1-pn)) for x in anc]+[(x[0],x[1],pn/len(neuf)) for x in neuf]
    tpb=sum(a*850/(k*f['repos'])*(.1 if (f['kcal_ha']<150 and a<.5) else 1) for f,k,a in parts)
    tr=sum(a*850/k*f['jours_ha']*pic(f) for f,k,a in parts); bras=borne(p['cuisine']+tr/jours,.05,.95)
    sais=mois=kg=0
    for f,k,a in parts:
        m,dn=f['garde'],f['dense']
        for g in S['garder']:
            v=g['humide'] if f['humide'] else g['sec']; m=max(m,v)
            if v>=m and g.get('seche') and f['humide']: dn=max(dn,3100)
        moi=f['moisson'] if m<=f['moisson'] or m<9 else min(f['moisson'],3)
        vis=max(f['visible'],.9 if m>=9 else 0)
        sais+=a*(vis*max(.05,1-moi/12)*min(1,m/12)*min(1,dn/3000))**.25; mois+=a*min(30,m); kg+=a*2900/dn
    al=sum(a*f['alea'] for f,k,a in parts)*math.sqrt(.5+.5*sum(a*a for _,_,a in parts))*(1-.4*u)
    cp=borne((sum(a*f['ancre'] for f,k,a in parts)+.45*u+.1*min(1,mois/12))*(1-.45*L['terre_libre']),.03,.98)
    ct=lambda c:(c['hommes']+c.get('capital',0)/250+c.get('bete',0))/(c['charge']/1000*c['vitesse']*.6)/(1-ab)*.86
    cl=p['cl'] if 'cl' in p else min(ct(c) for c in S['porter_terre']); e=L['eau'] if S['porter_eau'] else 0
    ce=min(cl,p['ce'] if 'ce' in p else min([ct(c) for c in S['porter_eau']] or [cl])); km=math.exp((1-e)*math.log(cl)+e*math.log(ce))
    b=max(S['porter_terre'],key=lambda c:c['charge'])
    if b.get('bete',0)==0: jv=(8+.5*b['charge'])/(kg*1.5)
    else: jv=(8+.5*b['charge']/max(1,b['hommes']))/(kg+.5*(.4 if b.get('herbe') else 3.0))
    jv*=1+4*e*max(0,1-ce/cl)
    if b.get('herbe') and L['cavaliers']>=.9: jv*=4
    m=max(S['dire'],key=lambda c:c['vitesse']*min(1,(c['mots']/100)**1.5)); m={'vitesse':m['vitesse']*min(1,(m['mots']/100)**1.5),'mots':max(100,m['mots'])}  # la vitesse d'un ORDRE ENTIER : un feu sur la colline va vite, mais ne dit qu'un mot
    dispo=616*(1-bras); H=[]
    for w in S['frapper']:
        pa=1/(1+((w['prix']+250*w['annees'])/dispo)**1.2); H.append((w['puissance']*pa**w['nombre'],w))
    # Le combattant de ce pays : la moyenne de ceux qui comptent. Avec « le meilleur » seul, un bouclier un peu plus cher faisait sauter tout le pays d'une arme a l'autre.
    top=max(x for x,_w in H); H=[((x/top)**8,w) for x,w in H]; hs=sum(x for x,_w in H)
    w={k:math.exp(sum(x*math.log(max(1e-3,y[k])) for x,y in H)/hs) for k in ('prix','annees','nombre')}; mur=max(S['murer'],key=lambda x:x['tenue']/x['batir']**.8); ouv=max(S['ouvrir'],key=lambda x:x['force']/(1+x['mise']/200000))
    sape=1+(.6 if mur['contact'] else 1.5)*max(0,math.log10(12/roche)); O=S['ouvrer']; tot=sum(o['part'] for o in O)
    fa=sum(a*850/k*f['jours_ha']*f['force'] for f,k,a in parts)/max(1e-6,sum(a*850/k*f['jours_ha'] for f,k,a in parts))
    es=S['espacer']; b0=meilleur(es,'ecart')['ecart']; eb=max([b0]+[b0+x.get('choix',0)*(x.get('ecart_voulu',b0)-b0) for x in es])
    return dict(bras_nourriture=bras,terre_par_bouche=tpb,recolte_saisissable=sais,mois_reserve=mois,alea_recolte=al,cout_tonne_km=km,rayon_vivres=min(1500,jv*11),
     vitesse_nouvelle=m['vitesse'],mots_nouvelle=m['mots'],vitesse_alerte=max(c.get('alerte',c['vitesse']) for c in S['dire']),
     prix_combattant=w['prix'],annees_combattant=w['annees'],avantage_nombre=w['nombre'],mur_contre_assaut=mur['tenue']/(mur['batir']*ouv['force']*sape),mise_decisive=max(ouv['mise'],100),
     atelier_min=max(o['gens'] for o in O if o['part']>=.02),outil_par_tete=sum(o['part']*o['outil'] for o in O)/tot,savoir_a_porter=p['savoir'],
     qui_peut_faire=1-(.55*fa+.45*sum(o['part']*o['force'] for o in O)/tot),travail_visible=sum(o['part']*o['visible'] for o in O)/tot,
     force_par_tete=p['force'],gisement_rare=borne(p['gisement']*(roche/12)**.25*(1.0 if p['profondeur']<2 else 1.24),0,1),
     prix_noter=meilleur(S['noter'],'prix')['prix'],prix_copie=meilleur(S['copier'],'prix')['prix'],temps_lire=meilleur(S['lire'],'jours')['jours'],
     precision_mesure=meilleur(S['mesurer'],'err')['err'],prix_verifier=meilleur(S['verifier'],'prix')['prix'],part_ecrite=p.get('ecrite',0),
     eau_sale=meilleur(S['boire'],'sale')['sale'],prix_captif=meilleur(S['captif'],'prix')['prix'],ecart_naissances=eb,cout_partir=cp,
     usure_nature=sum(a*f['sol'] for f,k,a in parts)*(1-.15*u),foule_unie=max(x['foule'] for x in S['rassembler']),pire_accident=max(x['morts'] for x in S['danger']))
def avec(p,tech):
    q=copy.deepcopy(p)
    for s,l in tech['procedes'].items(): q['S'][s]=q['S'][s]+copy.deepcopy(l)
    q['savoir']+=tech.get('savoir',4); return q

# --- 3. le temps
def frein(G0,G1,o):
    """qui perd se defend. Calcule sur les grandeurs, sans connaitre la technique."""
    b=lambda k:math.log(max(1e-4,G0[k])/max(1e-4,G1[k]))
    f={"la peur de ce qui tue":o['interdits']*max(0,math.log10(G1['pire_accident']/G0['pire_accident'])),
       "le chef y perd le grain qu'il saisit":.8*o['hierarchie']*max(0,b('recolte_saisissable')),
       "le maitre a deja des bras forces":2.5*o['contrainte']*max(0,b('bras_nourriture')),
       "les gardiens du texte":.5*(1-o['verites'])*max(0,b('prix_copie')),
       "les peres et les maris":1.5*max(0,-b('ecart_naissances'))*o['patrilineaire'],
       "ceux qui verifiaient pour les autres":.25*max(0,b('prix_verifier'))*(1-o['marche']),
       "les seigneurs des murs":.3*max(0,b('mur_contre_assaut'))*borne((.6-o['part_armee'])/.4,0,1)}
    return {k:v*(1-.5*o['plusieurs']) for k,v in f.items()}
def moitie(marche,freins,menace=0): return (25+45/(.5+marche))*(1+freins)/(1+2*menace)
def usage(t,t50): return 0 if t<=0 else 1/(1+math.exp(-(t-t50)/(t50/3.5)))
def besoins(o):
    s=lambda x:borne(x,0,1); com=15*o['vitesse_nouvelle']*min(1,(o['mots_nouvelle']/100)**1.5)
    vivre=3*o['rayon_vivres']*(1+0.8*min(1,o['mois_reserve']/12)*min(1,o['hierarchie']/3)); chef=min(1,o['hierarchie']/2); m=o['mur_contre_assaut']
    return {'compter et se souvenir':s(o['besoin_de_compter']*(1-o['compte'])),'garder la nourriture':s((0.35+2*o['alea_recolte'])*(1-min(1,o['mois_reserve']/12))),
     'porter':s((1-math.exp(-o['cout_tonne_km']/1.5))*(0.3+0.35*o['hierarchie'])),'donner des ordres au loin':s((1-com/vivre)*chef),'nourrir une troupe au loin':s((1-vivre/com)*chef),
     'se garder des voleurs':s(o['pillage']),'verifier, faire confiance':s(4*o['prix_verifier']*min(1,3*o['bras_libres'])),'ouvrir les murs':s(0.6*math.log10(max(1,m))+0.1*(m>1)),
     'tenir un mur':s(0.6*math.log10(max(1,1/m))),'la fievre des villes':s(o['eau_sale']*min(1,3*o['urbain'])),'trouver des bras':s(1.6*(o['aise']-0.05)),
     'epargner le sol':s(3*(o['usure_nature']-1)),'passer la mauvaise annee':s(3*(o['choc']-1))}
def plafond(o,G):
    ch=max(0,min(1,(G['ecart_naissances']-36)/16)); return o['densite_permise']*.93*(1-.2*o['pillage'])/(1+.45*ch)
def jouer(p,tech=None,ans=300,pas=5,menace=0,geste=None):
    return jouer_suite(p,[tech] if tech else [None],ans,ans,pas,menace,geste)
def jouer_suite(p,techs,chaque,dernier,pas=5,menace=0,geste=None,chocs=None):
    """geste : {grandeur: facteur}, ce que le joueur batit ou provoque, a partir de l'an 50. chocs : {an: {curseur: deplacement}}."""
    L=p['lieu']; f=lambda G,t:{k:v*((geste or {}).get(k,1) if t>=50 else 1) for k,v in G.items()}
    q=p; A=A0=grandeurs(p); o=juger(A,L); et={k:o[k] for k in ETATS+['impot']}
    for _ in range(60): o=juger(A,L,et,dt=10); et={k:o[k] for k in ETATS+['impot']}   # se poser
    D=plafond(o,A); out=[]; t0=0
    for n,T in enumerate(techs):
        dur=dernier if n==len(techs)-1 else chaque
        q=avec(q,T) if T else q; B=grandeurs(q); o=juger(f(A,t0),L,et,densite=D); fr=frein(A,B,o); t50=moitie(o['marche'],sum(fr.values()),menace)
        for t in range(0 if not out else pas,dur+1,pas):
            a=usage(t,t50); G=f({k:math.exp((1-a)*math.log(max(1e-4,A[k]))+a*math.log(max(1e-4,B[k]))) for k in A},t0+t); d=pas if t else 0
            o=juger(G,L,et,densite=D,dt=0); ai=o['densite_permise']/D-1
            o=juger(G,L,et,densite=D,aise=ai,dt=d)
            for k,v in (chocs or {}).get(t0+t,{}).items(): o[k]=borne(o[k]+v,0,1)
            et={k:o[k] for k in ETATS+['impot']}; o['usage']=a; o['besoins']=besoins(o); out.append((t0+t,o))
            if t<dur:
                g=min(1.2,max(.3,o['croissance']))/100; m=plafond(o,G)
                D*=math.exp((g*(1-D/m)*2 if D<m else -.006*min(1,2*(D/m-1)))*pas)
        t0+=dur; A=B
    return A0,B,fr,t50,out

# --- 4. les liens des institutions, a une echelle N
def liens(o,N=None):
    N=max(100,N or o['pop_etat']); E={k:v for k,v in o.items() if k not in('impot','_etats','besoins')}
    E.update(OUTILS); E['tient']=lambda R:1/(1+(N/R)**.5)
    return dict(sorted(((l['id'],borne(eval(l['calcul'],{'__builtins__':{}},E),0,1)) for l in GM['liens']),key=lambda t:-t[1]))

def parts_des_liens(o,N,parts=None,dt=None,retard=60):
    """une institution n'est pas remplacee : la part des gens que chaque lien tient glisse vers le plus fort."""
    v={k:x**3 for k,x in liens(o,N).items()}; t=sum(v.values()); v={k:x/t for k,x in v.items()}
    if parts is None: return v
    k=1-math.exp(-dt/retard); return {n:parts[n]*(1-k)+v[n]*k for n in v}

# --- 5. les boucles lentes
def verrou(gain,horizon,capital,part_restante,apprentissage,reseau,part_des_autres): return gain*horizon, capital*part_restante+apprentissage+reseau*part_des_autres
def perte(n,q,patron): return patron+(1-patron)*(1-q)**n
def entretien(K,invest,usure=.03,ans=100):
    for _ in range(ans): K=K*(1-usure)+invest
    return K
def blocage(m,rente): return 4*m*(1-m)*rente
def cout_de_refaire(ruine,texte,voisin,maitre): return (1-.35*ruine)*(1-.3*texte)*(1-.6*voisin)*(1-.8*maitre)

# ------------------------------------------------------------------ affichage
SORT=["densite","aise","urbain","plus_grande_ville","marche","hierarchie","part_armee","nombre_decide","defenseurs_un_jour","pillage","rayon_direct","rayon_tribut","pop_etat","prelevement","pop_min_souveraine","gini","rang_femmes","patrilineaire","maladie_installee","solde_ville","choc","partage_vivres","annees_de_ruine","besoin_de_compter","monnaie","lecteurs","interdits","dieu_juge","rite_frequent","trouvailles","croissance","duree_etat","annees_avant_la_fin"]
def fmt(v): return format(int(round(v)),',').replace(',',' ') if abs(v)>=100 else ('%.2f'%v if abs(v)<10 else '%.1f'%v)
def raconter(tid,pid):
    p=PEUPLES[pid]; T=TECHS[tid]; A,B,fr,t50,out=jouer(p,T); tem=jouer(p)[4]; b=out[-1][1]; c=tem[-1][1]; L=['%s / %s'%(T['nom'],p['nom'])]
    L.append('  grandeurs : '+' ; '.join('%s %s > %s'%(k,fmt(A[k]),fmt(B[k])) for k in A if abs(B[k]-A[k])>.04*max(1e-6,abs(A[k]))))
    f=[(k,v) for k,v in fr.items() if v>.05]; L.append('  usage     : la moitie des gens en %d ans (en %d sous une menace pressante)%s'%(t50,t50/3,(' ; freine par : '+' ; '.join('%s (+%d%%)'%(k,100*v) for k,v in sorted(f,key=lambda t:-t[1]))) if f else ''))
    L.append('  a 300 ans, sans > avec : '+' ; '.join('%s %s > %s'%(k,fmt(c[k]),fmt(b[k])) for k in SORT if abs(b[k]-c[k])>.07*max(.02,abs(c[k]))))
    L.append('  curseurs  : '+(' ; '.join('%s %.2f > %.2f'%(k,c[k],b[k]) for k in ETATS if abs(b[k]-c[k])>.05) or 'aucun ne bouge')+' ; impot : '+', '.join('%s %d%% > %d%%'%(k,100*c['impot'][k],100*b['impot'][k]) for k in c['impot']))
    d=sorted(((k,c['besoins'][k],b['besoins'][k]) for k in b['besoins']),key=lambda t:-abs(t[2]-t[1]))[:4]
    L.append('  ou cela coince : '+(' ; '.join('%s %.2f > %.2f'%x for x in d if abs(x[2]-x[1])>.03) or 'comme avant'))
    L.append('  temps     : '+' | '.join('%d ans : usage %d%%, %.1f hab/km2, chefs %.1f'%(t,100*o['usage'],o['densite'],o['hierarchie']) for t,o in out if t in(0,50,100,200,300)))
    return '\n'.join(L)
def note(n,g,l):
    o=juger(g,l); pts=0; rat=[]; A=SO['attendus'][n]
    for k,c in A.items():
        if k in ETATS: v=o['_etats'][k]; p=1 if v==c else (.5 if v=='les deux' else 0)
        elif k=='impot': v=list(o['impot'])[0]; p=1 if v in c else (.5 if max(o['impot'][q] for q in c)>.21 else 0)
        else: v=o[k]; p=1 if c[0]<=v<=c[1] else 0
        pts+=p
        if p<1: rat.append('%s %s (attendu %s)'%(k,v if isinstance(v,str) else fmt(v),c))
    return pts,len(A),rat
def cmd_societes():
    S={s['nom']:s for s in SO['societes']}
    for lot in('reglage','epreuve'):
        P=N=0; print('==',lot)
        for n,s in S.items():
            if s['lot']!=lot: continue
            p,k,r=note(n,s['grandeurs'],s['lieu']); P+=p;N+=k; print('%-44s %4.1f / %2d  %s'%(n,p,k,' ; '.join(r)))
        L=[n for n in S if S[n]['lot']==lot]; random.seed(5); q=[]
        for _ in range(400):
            m=L[:]; random.shuffle(m); r=[note(a,S[b]['grandeurs'],S[b]['lieu'])[:2] for a,b in zip(L,m)]; q.append(sum(x[0] for x in r)/sum(x[1] for x in r))
        q.sort(); print('TOTAL %s : %.1f / %d = %d %% ; temoin melange (400 tirages) : moyenne %d %%, 95 %% des tirages sous %d %%, au plus %d %%'%(lot,P,N,round(100*P/N),100*sum(q)/400,100*q[380],100*q[-1]))
def cmd_verifier():
    pb=0; mots=set(OUTILS)|set(ETATS)|{'aise','densite_permise','corvee','nature','argent','and','if','else','e'}
    connus=set(G_IDS)|{'l_'+k for k in SO['lieu']}|mots
    for i in ORDRE:
        l=PAR_ID[i]; v=set(re.findall(r'[a-zA-Z_][a-zA-Z_0-9]*',l['calcul']))
        for x in v-connus: print('INCONNU',i,x); pb+=1
        if set(l['entrees'])!=(v-mots)|(v&set(ETATS+['aise'])): print('ENTREES',i); pb+=1
        connus.add(l['sortie'])
    txt=json.dumps(LO['lois']+LO['etapes'],ensure_ascii=False)
    for t in TECHS:
        if t in txt: print('UNE LOI NOMME UNE TECHNIQUE',t); pb+=1
    lus={x for i in ORDRE for x in PAR_ID[i]['entrees']}
    print('grandeurs',len(G_IDS),'; lois',len(LO['lois']),'; etapes de calcul',len(LO['etapes']),'; boucles lentes',len(LO['boucles_lentes']),'; grandeurs lues par aucune loi :',[g for g in G_IDS if g not in lus]); print('problemes :',pb)
def cmd_liens():
    for pid,p in PEUPLES.items():
        o=juger(grandeurs(p),p['lieu']); print(p['nom'])
        for nom,N in(('le hameau, 150',150),('la contree, 5 000',5000),("l'Etat, %s"%fmt(o['pop_etat']),o['pop_etat'])): print('   %-22s'%nom,' ; '.join('%s %.2f'%x for x in list(liens(o,N).items())[:4]))
def cmd_boucles():
    for nom,a in(("un four neuf",(6,15,400,.7,60,0,0)),("le meme four, use",(6,15,400,.05,60,0,0)),("un ecartement de roues, tous les autres sur l'ancien",(6,15,20,.5,30,200,.9)),("le meme, un tiers des autres sur l'ancien",(6,15,20,.5,30,200,.33))): g,c=verrou(*a); print('verrou, %s : gagne %d, jette %d -> %s'%(nom,g,c,'glisse' if g>c else 'reste'))
    for n,q,pa in((60,.8,.0),(60,.8,.12),(6,.8,0),(3,.7,0),(400,.8,.01)): x=perte(n,q,pa); print('perte : %d maitres, transmission %.1f, patron unique %.2f : %.4f par generation, %d %% en dix generations'%(n,q,pa,x,100*(1-(1-x)**10)))
    for inv in(3000,1500,500): print('entretien : 100 000 jours de routes, %d par an : %d apres un siecle'%(inv,entretien(100000,inv)))
    for m in(.05,.25,.5,.75,.95): print('blocage : chance de garder sa place %.2f : %.2f'%(m,blocage(m,1)))
    for n,a in(('une ruine',(1,0,0,0)),('une ruine et un texte',(1,1,0,0)),('un voisin qui sait',(0,0,1,0)),('un maitre vivant',(0,0,0,1))): print('refaire avec %s : %d %% du premier cout'%(n,100*cout_de_refaire(*a)))
    print("l'usage selon la menace, marche .10, frein .3 : ",{m:round(moitie(.1,.3,m)) for m in(0,.5,1)})
    print('part des gens adaptes quand la guerre arrive a 40 ans : ',{h:'%d %%'%(100*usage(40,h)) for h in(20,35,60,100,150)})
if __name__=="__main__":
    a=sys.argv[1] if len(sys.argv)>1 else 'verifier'
    if a=='chaines':
        for t in TECHS:
            for p in TECHS[t]['peuples']: print(raconter(t,p)+'\n')
    elif a=='chaine': print(raconter(sys.argv[2],sys.argv[3]))
    else: {'verifier':cmd_verifier,'societes':cmd_societes,'liens':cmd_liens,'boucles':cmd_boucles}[a]()
