# Gleicht zwei Quellen ab (OpenStreetMap und Overture Maps) und behaelt nur Praxen, die es nachweislich noch gibt.
import re,math,collections,json,sys,os
import praxen as X
ROH=os.path.join(os.path.dirname(os.path.abspath(__file__)),'roh/')
JA=re.compile(r'tier-? ?(a?ä?r?arzt|ärzt|aerzt|artzt|ärtz|klinik|medizin|spital|gesundheits)|tierarzt|tierärzt|tieraerzt|kleintier|groß- ?und|tierklinik|pferde(klinik|praxis|arzt|ärzt)|vet\b|vet\.|veterin|\bdvm\b|tierpraxis|tierzahn|vogelpraxis|reptilienpraxis|katzenpraxis|hundepraxis|anicura|tierdoc|tierdok|evidensia|\bfilu\b|felmo|rex tier|vetzentrum|vets?\b',re.I)
NEIN=re.compile(r'physio|osteo|heilprak|heilpraxis|tierheilkund|\bthp\b|hundeschul|hundetrain|hundesport|hundesalon|friseur|pflegesalon|groom|fressnapf|futterhaus|zoo\b|zooladen|zoohandl|zoologisch|akademie|bildung|schulung|seminar|institut für talent|verlag|bestatt|kremat|tierheim|tierschutz|tierpension|hundepension|katzenpension|reitstall|reiterhof|reitschule|\blabor\b|veterinäramt|landratsamt|gesundheitsamt|landkreis|stadtverwaltung|amt für|ministerium|hufschmied|hufpfleg|hufbearb|sattler|barf|futter|nahrung|pharma|\bgmbh & co\. kg\b(?!.*tier)|tierkommunik|tierpsych|verhaltensth|tiertrain|züchter|zucht\b|kennel|apotheke(?!.*tierarzt)|tierfoto|ernährungsber|versicherung|software|großhandel|vertrieb|medizintechnik|tierpark|wildpark|aquar|gnadenhof|kosmetik|massage|akupunkt(?!.*tierarzt)|homöop(?!.*tierarzt)|chiroprak(?!.*tierarzt)|besamung|igel|wildtierstation|auffangstation|kammer\b|verband|verein|\be\. ?v\.|universität(?!.*klini)|hochschule(?!.*klini)|studier|jobcenter|agentur|human|zahnarzt|frauenarzt|hautarzt|kinderarzt|augenarzt|orthopäd(?!.*tier)|hausarzt|allgemeinmed|therapiezentrum|fitness|reha\b|laufband|hundherum|gassi|tiersitt|hundebetreu|tierbetreu|mobile hunde|dogsitt|tierbedarf|tiernahrung|tierladen|naturheil(?!.*tier(arzt|ärzt|klinik))|klinikshop|\bshop\b|veterinärinstitut|untersuchungsamt|laves\.nieder|hunde ?reha|rehazentrum|q-feeling|kardiobewegt|evidensia deutschland|holding|hauptverwaltung|zentralverwaltung',re.I)
VERZ=re.compile(r'facebook|instagram|google|gelbeseiten|jameda|11880|golocal|meinestadt|dasoertliche|dastelefonbuch|petsxl|petleo|yelp|linktr|business\.site|wixsite|jimdo(site)?\.com$|branchen|cylex|tiere?arzt-?(suche|finder|onlineverzeichnis)|onlineverzeichnis|vetfinder|t-online|web\.de$|werkenntdenbesten|provenexpert|fressnapf|petolo|idexx|vetstoria|terminland|doctolib')
def nr(t):
    for x in re.split(r'[;/]|,(?=\s*\+)',t or ''):
        x=re.sub(r'\(0\)','',x).strip();x=re.sub(r'[^\d+]','',x);x=re.sub(r'^\+','00',x);x=re.sub(r'\D','',x)
        x=re.sub(r'^0049(0?49(?=[1-9]\d{7}))?0*','0',x) if x.startswith('0049') else x
        if x.startswith('00'):continue
        if re.fullmatch(r'0[1-9]\d{5,12}',x):return x
    return''
def dom(*W):
    for w in W:
        for x in (w or '').split(';'):
            x=re.sub(r'^h:','',x.strip());x=re.sub(r'^https?://','',x,flags=re.I);d=re.sub(r'^www\d?\.','',x.split('/')[0].split('?')[0].split(':')[0].lower()).strip('. ')
            if re.fullmatch(r'[a-z0-9äöüß.-]+\.[a-zäöü]{2,}',d) and not VERZ.search(d):return d,w.split(';')[0] if len(W)==1 else x
    return'',''
def lade():
    A=[]
    for z in open(ROH+'osm.tsv',encoding='utf-8').read().split('\n'):
        f=z.split('\t');n,b,t1,t2,t3,plz,ort,oh,w1,w2,de,no,ed,cd,cdo,od,sd,la,lo,ts,ver=f
        if ed or re.search(r'dauerhaft geschlossen|ehemalig|permanently closed|praxis geschlossen|gibt es nicht mehr',' '.join((n,de,no,oh)),re.I):continue
        frisch=max([ts]+[x for x in(cd,cdo,sd) if re.match(r'20\d\d',x)])[:10]
        a,l=float(la),float(lo);d,q=X.naechste(a,l)
        if d>12 or plz and not re.fullmatch(r'\d{5}',plz) or any(re.match(r'\s*(\+|00)\s*(?!49)\d\d',t) for t in(t1,t2,t3)) or not(t1 or t2 or t3) and re.search(r'\.(at|ch|nl|pl|cz|fr|be|dk|lu|li)(/|$|;)',w1+';'+w2):continue # Ausland
        A.append(dict(q={'O'},n=n or b.split(';')[0],b=b,t=nr(t1) or nr(t2) or nr(t3),tr=(t1,t2,t3),w=dom(w1,w2)[0],wr=(w1,w2),p=plz if re.fullmatch(r'\d{5}',plz) and plz in X.P else q,o=ort,a=a,l=l,oh=oh,ts=frisch,st='',c=0,s=''))
    for z in open(ROH+'overture.tsv',encoding='utf-8').read().split('\n'):
        n,t,w,s,plz,o,c,st,qs,la,lo,k=z.split('\t');
        if k not in('v','h','c','veterinarian','animal_hospital','veterinary_care'):continue
        a,l=float(la),float(lo);d,q=X.naechste(a,l)
        if d>12:continue
        Q={re.sub(r'\d.*','',x.replace('*','')) for x in qs.split(',') if x}-{''}
        if Q<={'F'}:continue # Foursquare allein: zu alt, und eigene Lizenz
        A.append(dict(q=Q,n=n,b='',t=nr(t),tr=(t,'',''),w=dom(w)[0],wr=(w,''),p=plz if plz in X.P else q,o=o,a=a,l=l,oh='',ts='',st=st,c=float(c),s=s,k=k))
    return A
if __name__=='__main__':
    A=lade();print(len(A),'Eintraege');print('unlesbare Nummern',sum('redacted' in x['tr'][0] for x in A))
    C=collections.Counter()
    for x in A:C[('OSM' if 'O' in x['q'] else '+'.join(sorted(x['q'])))]+=1
    print(C.most_common(20));T=[x for x in A if 'O' not in x['q']]
    print('Overture: klar Tierarzt',sum(bool(JA.search(x['n']+' '+x['w'])) and not NEIN.search(x['n']+' '+x['w']) for x in T),'raus',sum(bool(NEIN.search(x['n']+' '+x['w'])) for x in T))
    u=[x for x in T if not JA.search(x['n']+' '+x['w']) and not NEIN.search(x['n']+' '+x['w'])];print('unklar',len(u));import random;random.seed(3);print(' | '.join(x['n']+' ~ '+x['w'] for x in random.sample(u,70)))
