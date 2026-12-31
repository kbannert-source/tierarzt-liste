# Endgueltige Tierarzt-Liste: nur, was sich belegen laesst (Kurt: "nur aktuelle die es auch wirklich gibt")
import json,collections,re,sys,os
import praxen as X
from waehlen import *
import phonenumbers as PN
# Keine Homepage, die zu einem Versicherer oder Vergleichsportal fuehrt (Kurt, 31.12.2026: "was zur Agila fuehrt, fliegt raus").
# Die Praxis bleibt, nur der Link faellt weg. Gleiche Liste in der App (PXW in lotte/einbau44.py).
FREMD=re.compile(r'^(?:https?://)?(?:[^/]*\.)?(?:agila|uelzener|petplan|hansemerkur|allianz|helvetia|barmenia|ergo|gothaer|figopet|dalma|lassie|petprotect|santevet|getsafe|check24|verivox)\.[a-z.]{2,}(?:[/:?#]|$)|^(?:https?://)?[^/]*versicher',re.I)
def schoen(t):
    """Vorwahl abtrennen und pruefen, ob es so eine Nummer in Deutschland ueberhaupt gibt"""
    try:n=PN.parse(t,'DE')
    except PN.NumberParseException:return''
    if not PN.is_valid_number(n) or PN.number_type(n) in(PN.PhoneNumberType.PREMIUM_RATE,):return''
    return PN.format_number(n,PN.PhoneNumberFormat.NATIONAL).replace('/',' ').replace('-',' ')
def titel(n,b=''):
    n=re.sub(r'\s+',' ',n).strip(' ,;-');n=re.sub(r'\b[Dd]r\. ?[Mm]ed\. ?[Vv]et\.? ?','Dr. med. vet. ',n);n=re.sub(r'\b(Und|Fuer|Für|Der|Die|Das|Am|Im|In|An|Von|Zu|Zur|Zum)\b(?=.)',lambda m:m[0].lower() if m.start() else m[0],n) if re.search(r' (Und|Für|Von) ',n) else n
    n=re.sub(r'\s*[-,|]?\s*\b(GmbH( & Co\.? KG)?|UG( \(haftungsbeschränkt\))?|e\.K\.|GbR|PartG(mbB)?|KG)\b\.?','',n,flags=re.I).strip(' ,;-') or n
    if n.isupper() and len(n)>5:n=n.title()
    if b and re.fullmatch(r'(gemischte |kleine )?(tierarzt(praxis)?|kleintierpraxis|tierärztin|praxis|tierklinik|pferdeklinik|pferdepraxis|tierärztliche (gemeinschafts)?praxis|kleintierklinik|tierärztliche klinik|gemeinschaftspraxis)',n,re.I) and len(b)<48:n+=' '+re.split(r';',b)[0]
    elif b and not JA.search(n) and re.search(r'dr\.|tier',b,re.I) and len(n)<14:n+=' '+b
    if not re.search(r'tier|vet|klinik|praxis|dres?\.|\bdr\b|pferde|anicura|zentrum',n,re.I):n='Tierarztpraxis '+n
    return n.replace('|','/').replace('~','-')[:70].strip()
def baue(ERG,laut=1):
    A=lade();C=collections.Counter()
    for x in A:
        if x['t'] and not schoen(x['t']):x['t']='';C['Nummer gibt es so nicht']+=1
    G=[fasse(g) for g in gruppen(A)];Z=[]
    leb=lambda d:ERG.get(d) or ERG.get('www.'+d) or ''
    for r in G:
        g=r['g'];osm=r['osm'];S=r['q']-{'F'}
        if r['zu'] and not(osm and r['ts']>='2026-06'):C['geschlossen']+=1;continue
        if r['nein']>=r['ja'] and r['nein'] or not(r['ja'] or osm):C['kein Tierarzt']+=1;continue
        if osm and not r['ja'] and not any(X.TIER.search(x['n']+x['b']) for x in g) and len(S)<2 and not r['t']:C['kein Tierarzt']+=1;continue
        W=[x['w'] for x in sorted(g,key=lambda x:('O' not in x['q'],-x['c'])) if x['w']];st=[leb(d) for d in W];lebt=next((d for d,s in zip(W,st) if s[:1]=='L'),'');halb=next((d for d,s in zip(W,st) if s[:1] in('H','?')),'');tot=bool(W) and all(s=='D' for s in st)
        neu=r['ts']>='2025-01'
        if not r['t'] and not lebt:C['ohne Nummer und Homepage']+=1;continue
        if tot and not(neu or len(S)>2):C['Homepage gibt es nicht mehr']+=1;continue
        if len(S)>=2:grund='zwei Quellen'
        elif osm and neu and(lebt or r['ts']>='2026-01' and r['t']):grund='OSM frisch'
        elif osm and lebt and r['ts']>='2022-01':grund='OSM mit Homepage'
        elif not osm and lebt and r['ja'] and r['c']>=(.8 if r['offen'] else .9):grund='offen mit Homepage'
        else:C['nicht bestaetigt']+=1;continue
        C['+ '+grund]+=1
        o=osm[0] if osm else None;best=max(g,key=lambda x:('O' in x['q'] and bool(JA.search(x['n'])),bool(JA.search(x['n'])),'meta' in x['q'],x['c']));pl=o or best
        w='';wd=lebt or halb
        if wd:
            w=next((X.seite(*[re.sub(r'^h:','http://',y) if y.startswith('h:') else y for y in x['wr'] if y]) for x in g if x['w']==wd),'') or wd
            if ERG.get(wd,'')[:1]=='L' or ERG.get('www.'+wd,'')[:1]=='L':w=re.sub(r'^http://','',w)
        if w and FREMD.search(w.strip()):w='';C['Homepage beim Versicherer weggelassen']+=1
        oh=next((x['oh'] for x in osm if x['oh']),'');n=titel(best['n'],best['b'])
        gr='g' if X.GROSS.search(n) and not X.KLEIN.search(n) else ''
        ort=(o['o'] if o else '') or best['o'];p=pl['p'];ON=X.ON.get(p,'')
        Z.append(dict(n=n,p=p,o='' if ort.split(' ')[:1]==ON.split(' ')[:1] else re.split(r'[;,(]',ort)[0].strip(),t=schoen(r['t']) if r['t'] else '',w=w,z=X.kurz(X.zeiten(oh)),a=pl['a'],l=pl['l'],g=gr,grund=grund))
    B={}
    for x in sorted(Z,key=lambda x:(not x['z'],not x['w'])):
        k=x['t'].replace(' ','') or x['w'];y=B.get(k)
        if y and X.km(x['a'],x['l'],y['a'],y['l'])<6:C['doppelt']+=1;continue
        B[k if not y else k+str(len(B))]=x
    for x in B.values(): # Nummer ohne Vorwahl ist keine
        if x['t'] and x['t'][0]!='0':x['t']=''
    B={k:x for k,x in B.items() if x['t'] or x['w']}
    Z=sorted(B.values(),key=lambda x:(x['p'],x['n']))
    # sperre.txt: Praxen, die nicht in der Liste stehen wollen (eine Nummer oder Internetadresse je Zeile)
    f=os.path.join(os.path.dirname(os.path.abspath(__file__)),'sperre.txt')
    if os.path.exists(f):
        W={re.sub(r'[^\d]','',z) or z.strip().lower() if not re.search('[a-z]',z,re.I) else dom(z)[0] or z.strip().lower() for z in open(f,encoding='utf-8') if z.strip() and z[0]!='#'};n=len(Z)
        Z=[x for x in Z if not(x['t'].replace(' ','') in W or x['w'] and dom(x['w'])[0] in W)];C['auf Wunsch entfernt']=n-len(Z)
    if laut:
        for k,v in C.most_common():print('  ',v,k)
        print(len(Z),'Praxen, mit Nummer',sum(bool(x['t']) for x in Z),'mit Homepage',sum(bool(x['w']) for x in Z),'mit Zeiten',sum(bool(x['z']) for x in Z),'Nummer ohne Vorwahl-Trennung',sum(bool(x['t']) and ' ' not in x['t'] for x in Z))
    return Z
if __name__=='__main__':
    E={}
    for f in('roh/domains1.json','roh/domains2.json'):
        try:E.update(json.load(open(f)))
        except FileNotFoundError:print('fehlt',f)
    Z=baue(E)
    if '-s' in sys.argv:
        Q='|'.join(map(X.zeile,Z)).replace('<','');open('praxen.txt','w',encoding='utf-8').write(Q);print(len(Q)//1024,'KB')
    import random;random.seed(11)
    for x in random.sample(Z,30):print(x['grund'],'::',X.zeile(x))
