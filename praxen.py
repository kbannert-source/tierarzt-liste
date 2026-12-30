# Macht aus den OpenStreetMap-Abfragen (amenity=veterinary, Ordner osm) die Tierarzt-Liste der App.
# Zeile roh: ^Name~Betreiber~phone~contact:phone~contact:mobile~PLZ~Ort~Zeiten~website~contact:website~lat~lon;
# Zeile fertig: Name~PLZ~Ort (nur wenn anders als bei der PLZ)~Nummer~Internetseite~Zeiten~lat~lon~Art (g: nur grosse Tiere)
import re,json,math,glob,sys,collections
import os,time
H=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/';ORT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'plz.json')
# plz.json: Lage und Ort je Postleitzahl (GeoNames, CC BY 4.0), einmal aus der App gezogen
_=json.load(open(ORT,encoding='utf-8'));PZ=_['PZ'];ON=_['ON']
P={PZ[k:k+5]:(47+int(PZ[k+7:k+10])/100,int(PZ[k+10:k+14])/100) for k in range(0,len(PZ),14)}
def km(a,b,c,d):
    r=math.pi/180;x=math.sin((c-a)*r/2)**2+math.cos(a*r)*math.cos(c*r)*math.sin((d-b)*r/2)**2;return 12742*math.asin(math.sqrt(x))
NAH=collections.defaultdict(list)
for p,(a,o) in P.items():NAH[(int(a*5),int(o*5))].append(p)
def naechste(a,o):
    k=[p for i in(-1,0,1) for j in(-1,0,1) for p in NAH[(int(a*5)+i,int(o*5)+j)]];return min(((km(a,o,*P[p]),p) for p in k),default=(999,''))
TG=['Mo','Tu','We','Th','Fr','Sa','Su','PH'];TX={'Di':'Tu','Mi':'We','Do':'Th','So':'Su'}
TAG=r'(?:Mo|Tu|We|Th|Fr|Sa|Su|PH|SH|Di|Mi|Do|So)';TB=TAG+r'(?:-'+TAG+')?';ZT=r'\d{1,2}[:.]\d\d-\d{1,2}[:.]\d\d'
def tage(t):
    o=[]
    for x in t.split(','):
        a,_,b=x.partition('-');a=TX.get(a,a);b=TX.get(b,b)
        if a=='SH' or b=='SH':continue
        if b:
            i,j=TG.index(a),TG.index(b)
            if 'PH' in(a,b):return None
            o+=[TG[k%7] for k in range(i,(j if j>=i else j+7)+1)]
        else:o.append(a)
    return o
MO='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split();MD='('+'|'.join(MO)+')'
def urlaub(r):
    """„2026 Dec 24-2027 Jan 02 off“ oder „Dec 24,Dec 31 off“ -> ['20261224-20270102'] / ['1224-1224', ...], sonst None"""
    m=re.fullmatch(r'(.+?)\s*:?\s*(?:off|closed)',r.strip());o=[]
    if not m:return None
    j=mo=None
    for x in re.split(r',\s*',m[1]):
        q=re.fullmatch(r'(?:(\d{4}) )?(?:'+MD+r' )?(\d{1,2})(?:-(?:(\d{4}) )?(?:'+MD+r' )?(\d{1,2}))?',x.strip())
        if not q or not(q[2] or mo):return None
        j=q[1] or j;mo=q[2] or mo;a='%s%02d%02d'%(j or '',MO.index(mo)+1,int(q[3]));e=a
        if q[6]:
            k=q[5] or mo;j2=q[4] or(str(int(j)+1) if j and MO.index(k)<MO.index(mo) else j);e='%s%02d%02d'%(j2 or '',MO.index(k)+1,int(q[6]));mo=k;j=j2
        o.append(a+'-'+e)
    return o
def zeiten(t):
    """None: unbekannt. Sonst Tag -> Liste von (von, bis) in Minuten"""
    t=t.strip()
    if not t:return None
    if re.fullmatch(r'\s*(?:\\?"[^"]*(?:ereinb|bsprache|nmeldung|elefonisch|ermin|edarf)[^"]*\\?"[\s;,]*(?:PH off)?)+\s*',t):return'termin'
    if t.replace(' ','') in('24/7','Mo-Su00:00-24:00','00:00-24:00'):return'immer'
    t=re.sub(r'\\?"[^"]*"','',t.split('||')[0]);t=re.sub(r'\bopen\b','',t).replace('–','-');t=re.sub(r'\s*-\s*','-',t);t=re.sub(r'\s*,\s*',',',t);t=re.sub(r'(?<=\d)\s+(?='+TAG+')',',',t);t=re.sub(r'(?<='+'[a-zH]'+r')\s+(?='+TAG+')',',',t) if re.search(TAG+r'\s+'+TAG,t) else t
    W={};ok=False;U=[]
    for r in t.split(';'):
        r=r.strip(' ,')
        if not r:continue
        if re.search(r'\[|week|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b|sunrise|sunset',r):
            if '[' in r:continue
            u=urlaub(r)
            if u:U+=u;continue
            return None
        r=re.sub(r'(?<=\d)\+','',r)
        if re.fullmatch(TB+r'(?:\s*,\s*'+TB+r')*,?',r):continue # nur Tage, die Angabe stand in Anfuehrungszeichen (nach Vereinbarung)
        teile=re.findall(r'((?:'+TB+r')(?:,'+TB+r')*)?\s*:?\s*((?:'+ZT+r')(?:,'+ZT+r')*|off|closed)(\s*off)?',r);rest=re.sub(r'((?:'+TB+r')(?:,'+TB+r')*)?\s*:?\s*((?:'+ZT+r')(?:,'+ZT+r')*|off|closed)(\s*off)?','',r).strip(' ,')
        if not teile or rest:return None
        for n,(d,z,aus) in enumerate(teile):
            if not d:
                if len(teile)>1 or ';' in t.strip('; '):return None
                T=TG[:7]
            else:
                T=tage(d)
                if T is None:return None
            if z in('off','closed'):
                for x in T:W[x]=[]
                ok=True;continue
            Z=[]
            for y in z.split(','):
                a,b=[int(q)*60+int(w) for q,w in(re.split('[:.]',v) for v in y.split('-'))];b=1440 if b==0 else b
                if b<=a:b+=1440
                if a>=1440 or b>1800:return None
                Z.append((a,b))
            for x in T:
                if aus.strip():W[x]=[q for q in W.get(x,[]) if q not in Z]
                elif n==0:W[x]=list(Z) if not (len(teile)>1 and x in W and W[x] and n) else W[x]+Z
                else:W[x]=W.get(x,[])+Z
            ok=True
    if not ok or not any(W.values()):return None
    for x in W:
        m=[]
        for a,b in sorted(set(W[x])):
            if m and a<=m[-1][1]:m[-1]=(m[-1][0],max(m[-1][1],b))
            else:m.append((a,b))
        W[x]=m
    if U:W['u']=U
    return W
def kurz(W):
    if W is None:return''
    if W=='immer':return'!'
    if W=='termin':return'v'
    f=lambda m:('%.2f'%(m/60)).rstrip('0').rstrip('.');g={}
    for i,x in enumerate(TG):
        if x in W and(W[x] or x=='PH'):g.setdefault(','.join(f(a)+'-'+f(b) for a,b in W[x]),[]).append(str(i+1))
    return';'.join([''.join(v)+'a'+k for k,v in g.items()]+['u'+x for x in W.get('u',[]) if len(x)<17 or x[9:]>=time.strftime('%Y%m%d')])
NIX=re.compile(r'physio|osteopath|heilprakt|tierheilpr|thp\b|naturheil(?!.*tierarzt)|reit|rettung|labor|amt\b|veterinäramt|krematori|bestatt|friseur|salon|futter|nahrung|apotheke|zoo\b|zoohandl|hundeschule|pension|tierheim|tierschutz|barf|akupunkt(?!.*tierarzt)|tierpark|besamung|dental lab|gesellschaft für|universität(?!.*klini)|institut|uelzener|kremator|fitness|zahnpfleg|igelk|igelst|kuhkraft|healthcare|hundherum|pfotenfroh|reflexus|huf(?!eland)|sattel|therapiezentrum|tierfoto|zentrum für tierphysio|tiertherap|chiro(?!.*tierarzt)|homöopath(?!.*tierarzt)|heilpraxis|tierkommunik|wellness|laufband|lauftier|\breha\b|therapie ?zentrum|tierheilkunde|tiervital|tierwell|tierstadt',re.I);TIER=re.compile(r'tier ?(arzt|ärzt|arzt|klinik|medizin|praxis)|tierärzt|kleintier|praxis|vet\b|vet\.|veterin|dr\.|klinik|gemeinschaft',re.I)
GROSS=re.compile(r'pferd|equine|equi\w*|schafe|ziegen|kamelid|hippo|großtier|grosstier|rinder|nutztier|\bkuh|bestandsbetreu|geflügel|schwein|rinder',re.I);KLEIN=re.compile(r'klein|heimtier|hund|katze|hoftier',re.I)
VERZ=re.compile(r'onlineverzeichnis|gelbeseiten|telefonbuch|jameda|11880|golocal|meinestadt|branchen|google\.|facebook|instagram|yelp',re.I)
def nummer(*T):
    for t in T:
        for x in re.split(r'[;/]|,(?=\s*\+)',t):
            x=re.sub(r'\(0\)','',x).strip();x=re.sub(r'^(\+|00)?\s*49[\s\-/(]*','0',x) if re.match(r'^(\+\s*49|0049)',x) else x
            if x.startswith('+'):continue
            x=re.sub(r'[^\d ]+',' ',x);x=re.sub(r'\s+',' ',x).strip();x=re.sub(r'^0\s*0+','0',x);x=re.sub(r'^0 ','0',x);z=x.replace(' ','')
            if re.match(r'^0[1-9]\d{6,12}$',z):
                m=x.split(' ');return m[0]+' '+''.join(m[1:]) if len(m)>1 and 3<=len(m[0])<=6 else z
    return''
def seite(*T):
    for x in T:
        x=x.split(';')[0].strip()
        if not x:continue
        x=x if re.match('https?://',x,re.I) else 'https://'+x
        if VERZ.search(x) or not re.match(r'^https?://[^\s/~|"<>]+\.[a-zäöüß\d-]{2,}(?:[:/?#][^\s~|"<>]*)?$',x,re.I) or len(x)>120:continue
        return re.sub(r'^https://','',x.rstrip('/'))
    return''
def lies(T):
    A=[];Z=collections.Counter()
    for t in T:
        for x in re.split(r';?\^',t.replace('\\"','"')):
            f=x.strip().rstrip(';').split('~')
            if len(f)<12:
                if x.strip():Z['kaputt']+=1
                continue
            n,b,t1,t2,t3,p,o,zt,w1,w2,la,lo=[q.strip() for q in f[:12]];Z['alle']+=1
            try:a,l=float(la),float(lo)
            except ValueError:
                a=l=None
                if p in P:a,l=P[p]
            if a is None or math.isnan(a):Z['ohne Lage']+=1;continue
            d,q=naechste(a,l)
            if d>12:Z['nicht in Deutschland']+=1;continue
            if p and not re.fullmatch(r'\d{5}',p):Z['nicht in Deutschland']+=1;continue
            if p not in P or km(a,l,*P[p])>40:p=q;o=o if o and o==ON.get(p) else (o or '')
            nr=nummer(t1,t2,t3)
            w=seite(w1,w2)
            if not nr and(not w or t1+t2+t3):Z['ohne deutsche Nummer']+=1;continue
            if not nr and not re.search(r'tier|vet|klein|praxis|klinik|dr\.',n+' '+b+' '+w,re.I):Z['ohne Nummer, unklar']+=1;continue
            voll=n+' '+b
            if NIX.search(n) and not re.search(r'tierarzt|tierärzt|kleintier|tierklinik',n,re.I):Z['kein Tierarzt']+=1;continue
            if re.search(r'thp|heilprakti|physio',w1+w2,re.I) and not re.search(r'tierarzt|tierärzt',n,re.I):Z['kein Tierarzt']+=1;continue
            if not n:n=re.split(r'[;,]',b)[0]
            elif re.fullmatch(r'(gemischte |kleine )?(tierarzt(praxis)?|kleintierpraxis|tierärztin|praxis|tierklinik|tierärztliche (gemeinschafts)?praxis|kleintierklinik|tierärztliche klinik|gemeinschaftspraxis)',n,re.I) and b and len(b)<48:n+=' '+re.split(r';',b)[0]
            n=re.sub(r'\s+',' ',(n or 'Tierarztpraxis').replace('|','/').replace('~','-')).strip(' ,;')[:70]
            if n.isupper() and len(n)>5:n=n.title()
            if not re.search(r'tier|vet|klinik|praxis|dres?\.|\bdr\b|pferde|anicura|zentrum',n,re.I):n=('Tierarztpraxis '+(n[0].upper()+n[1:] if n.islower() else n))[:70]
            g='g' if GROSS.search(n) and not KLEIN.search(n) else ''
            A.append(dict(n=n,p=p,o='' if o.split(' ')[:1]==(ON.get(p) or '').split(' ')[:1] else re.split(r';',o)[0],t=nr,w=w,z=kurz(zeiten(zt)),a=a,l=l,g=g,roh=zt))
    B={}
    for x in A:
        k=x['t'].replace(' ','') or 'w:'+re.sub(r'^(http://)?(www\.)?','',x['w']).split('/')[0]+x['p'];y=B.get(k)
        if y and km(x['a'],x['l'],y['a'],y['l'])<3:
            Z['doppelt']+=1;s_=lambda q:bool(q['w'])*2+bool(q['z'])*2+len(q['n'])/99
            if s_(x)>s_(y):x['w']=x['w'] or y['w'];x['z']=x['z'] or y['z'];B[k]=x
            else:y['w']=y['w'] or x['w'];y['z']=y['z'] or x['z']
        elif y:B[k+'#%d'%len(B)]=x
        else:B[k]=x
    return list(B.values()),Z
def zeile(x):return'~'.join([x['n'],x['p'],x['o'],x['t'],x['w'],x['z'],'%d'%round(x['a']*1000),'%d'%round(x['l']*1000),x['g']]).rstrip('~')
if __name__=='__main__':
    F=sys.argv[1:] or sorted(glob.glob(H+'notd/osm/*.txt'));F=[f for f in F if 'probe' not in f or len(sys.argv)>1];A,Z=lies([open(f,encoding='utf-8').read() for f in F]);A.sort(key=lambda x:(x['p'],x['n']))
    print(len(A),dict(Z),'ohne Nummer',sum(not x['t'] for x in A),'mit Seite',sum(bool(x['w']) for x in A),'mit Zeiten',sum(bool(x['z']) for x in A),'Zeiten nicht gelesen',sum(bool(x['roh']) and not x['z'] for x in A),'nur große Tiere',sum(bool(x['g']) for x in A))
    if len(sys.argv)<2:open(H+'notd/praxen.txt','w',encoding='utf-8').write('|'.join(map(zeile,A)));print(sum(map(len,map(zeile,A)))//1024,'KB')
    if len(A)<60:
        for x in A:print(zeile(x),'   <-',x['roh'])
