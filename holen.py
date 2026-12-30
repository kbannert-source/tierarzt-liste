#!/usr/bin/env python3
# Baut einmal in der Woche die Tierarzt-Liste ganz neu, aus zwei unabhaengigen freien Quellen:
#   1. OpenStreetMap, ueber QLever der Uni Freiburg (eine Abfrage)
#   2. Overture Maps, monatlich neu
# Hinein kommt nur, was belegt ist (siehe auswahl.py): in beiden Quellen, oder als geoeffnet gefuehrt und die Homepage gibt es noch.
# Neue Praxen kommen so dazu, geschlossene fallen raus. Kommt zu wenig an, bleibt die alte Liste stehen.
import json,os,re,sys,time,hashlib,datetime,urllib.request,collections,concurrent.futures,socket,ssl
HIER=os.path.dirname(os.path.abspath(__file__));AUS=os.path.join(HIER,'docs');ROH=os.path.join(HIER,'roh');os.makedirs(ROH,exist_ok=True);os.makedirs(AUS,exist_ok=True)
PAUSE=float(os.environ.get('PAUSE','20'));MIN=int(os.environ.get('MINDESTENS','4500'));KENNUNG=os.environ.get('KENNUNG','tierarzt-liste/1.0')
QL=os.environ.get('QLEVER','https://qlever.dev/api/osm-planet');OV=os.environ.get('OVERTURE','https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/')
FELD=['name','operator','phone','contact:phone','contact:mobile','addr:postcode','addr:city','opening_hours','website','contact:website','description','note','end_date','check_date','check_date:opening_hours','opening_date','survey:date']
eine=lambda x:re.sub(r'[\t\n\r]+',' ',str(x if x is not None else ''))
def nochmal(f,was):
    for v in range(5):
        try:return f()
        except Exception as e:print('  nochmal',was,repr(e)[:200],flush=True);time.sleep(PAUSE*(v+1))
    raise SystemExit(was+' geht nicht. Die alte Liste bleibt.')
def osm():
    K='https://www.openstreetmap.org/wiki/Key:'
    q='PREFIX geo: <http://www.opengis.net/ont/geosparql#> PREFIX geof: <http://www.opengis.net/def/function/geosparql/> PREFIX m: <https://www.openstreetmap.org/meta/> SELECT ?o ?la ?lo ?t '+' '.join('?v%d'%i for i in range(len(FELD)))+' WHERE { ?o <'+K+'amenity> "veterinary" . ?o m:timestamp ?t . ?o geo:hasGeometry/geo:asWKT ?g . BIND(geof:centroid(?g) AS ?c) BIND(geof:longitude(?c) AS ?lo) BIND(geof:latitude(?c) AS ?la) FILTER(?lo > 5.7 && ?lo < 15.2 && ?la > 47.2 && ?la < 55.2) '+' '.join('OPTIONAL { ?o <%s%s> ?v%d }'%(K,k,i) for i,k in enumerate(FELD))+' }'
    def f():
        r=urllib.request.Request(QL,data=q.encode(),headers={'User-Agent':KENNUNG,'Accept':'application/sparql-results+json','Content-Type':'application/sparql-query'});return json.loads(urllib.request.urlopen(r,timeout=240).read())['results']['bindings']
    B=nochmal(f,'OpenStreetMap');L=['\t'.join([eine(b.get('v%d'%i,{}).get('value','')) for i in range(len(FELD))]+['%.5f'%float(b['la']['value']),'%.5f'%float(b['lo']['value']),b['t']['value'][:10],'1']) for b in B]
    if len(L)<4000:raise SystemExit(f'OpenStreetMap: nur {len(L)}. Die alte Liste bleibt.')
    open(ROH+'/osm.tsv','w',encoding='utf-8').write('\n'.join(L));print('OpenStreetMap:',len(L),'Stand',max(b['t']['value'] for b in B)[:10],flush=True);return max(b['t']['value'] for b in B)[:10]
def overture():
    import duckdb
    def f():
        if OV.startswith('http'):
            t=urllib.request.urlopen(OV+'?list-type=2&prefix=release/&delimiter=/',timeout=60).read().decode();R=sorted(re.findall(r'<Prefix>(release/[^<]+)</Prefix>',t))[-1]
            c=duckdb.connect();c.execute("INSTALL httpfs;LOAD httpfs;SET s3_region='us-west-2'");p='s3://overturemaps-us-west-2/'+R+'theme=places/type=place/*'
        else:c=duckdb.connect();R='probe';p=OV
        print('Overture:',R,flush=True)
        return c.execute(f"""SELECT names.primary,phones,websites,addresses[1].freeform,addresses[1].postcode,addresses[1].locality,confidence,operating_status,[s.dataset||'@'||coalesce(left(s.update_time::varchar,10),'') for s in sources],(bbox.ymin+bbox.ymax)/2,(bbox.xmin+bbox.xmax)/2,taxonomy.primary
          FROM read_parquet('{p}') WHERE bbox.xmin>5.8 AND bbox.xmin<15.1 AND bbox.ymin>47.2 AND bbox.ymin<55.1 AND taxonomy.primary IN ('veterinarian','animal_hospital','veterinary_care') AND addresses[1].country='DE'""").fetchall()
    B=nochmal(f,'Overture');U={'BrightQuery':'B','Foursquare':'F','Microsoft':'M'}
    L=[]
    for n,t,w,s,p,o,c,st,q,la,lo,k in B:
        Q=[re.sub(r'^\w+',lambda m:U.get(m[0],m[0]),x).replace('@20','').replace('@','') for x in(q or [])];Q=[x for x in Q if not x.startswith('Overture')] # Overture selbst ist keine eigene Quelle
        L.append('\t'.join(map(eine,(n,';'.join(t or []),';'.join((w or [])[:2]),s,p,o,round(c or 0,3),'o' if st=='open' else st or '',','.join(Q),'%.5f'%la,'%.5f'%lo,k))))
    if len(L)<10000 and OV.startswith('http'):raise SystemExit(f'Overture: nur {len(L)}. Die alte Liste bleibt.')
    open(ROH+'/overture.tsv','w',encoding='utf-8').write('\n'.join(L));print('Overture:',len(L),flush=True)
def lebt(d):
    """L: Homepage da, D: Adresse gibt es nicht mehr, H: Adresse da, Seite antwortet nicht"""
    h=[d,d[4:] if d.startswith('www.') else 'www.'+d];da=False
    for x in h:
        try:socket.getaddrinfo(x.encode('idna').decode(),443);da=True
        except (socket.gaierror,UnicodeError):continue
        for u in('https://','http://'):
            try:urllib.request.urlopen(urllib.request.Request(u+x.encode('idna').decode()+'/',headers={'User-Agent':KENNUNG}),timeout=12).read(200);return'L'
            except urllib.error.HTTPError as e:
                if e.code<500:return'L'
            except Exception:pass
    return'H' if da else'D'
def homepages():
    import abgleich
    abgleich.ROH=ROH+'/';D=sorted({x['w'] for x in abgleich.lade() if x['w'] and(abgleich.JA.search(x['n']+' '+x['w']) or 'O' in x['q'])});socket.setdefaulttimeout(15)
    with concurrent.futures.ThreadPoolExecutor(40) as p:E=dict(zip(D,p.map(lebt,D)))
    print('Homepages:',len(E),dict(collections.Counter(E.values())),flush=True);return E
def main():
    stand=osm();overture();E=json.load(open(os.environ['HOMEPAGES'])) if os.environ.get('HOMEPAGES') else homepages()
    if E and sum(v=='D' for v in E.values())>.25*len(E):raise SystemExit('Zu viele Homepages nicht gefunden, wohl eine Netzstoerung. Die alte Liste bleibt.')
    import auswahl,abgleich,praxen as X
    abgleich.ROH=ROH+'/';Q=[X.zeile(x) for x in auswahl.baue(E)]
    p=os.path.join(AUS,'praxen.txt');alt=[z for z in open(p,encoding='utf-8').read().split('|') if z] if os.path.exists(p) else [];R=lambda L:collections.Counter(z.split('~')[1][:1] for z in L);a,b=R(alt),R(Q)
    if len(Q)<MIN:raise SystemExit(f'Zu wenig: {len(Q)}. Die alte Liste bleibt.')
    if alt and len(Q)<.85*len(alt):raise SystemExit(f'Zu viele weg: {len(alt)} vorher, {len(Q)} jetzt. Die alte Liste bleibt.')
    for g in a:
        if a[g]>30 and b[g]<.7*a[g]:raise SystemExit(f'Gegend {g} fast leer: {a[g]} vorher, {b[g]} jetzt. Die alte Liste bleibt.')
    heute=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d');t='|'.join(Q).replace('<','')
    nr=lambda z:z.split('~')[3].replace(' ','') or z.split('~')[1]+z.split('~')[4];N={nr(z):z for z in Q};O={nr(z):z for z in alt};kz=lambda z:' '.join(z.split('~')[i] for i in(1,0))
    neu=[N[k] for k in N if k not in O] if O else [];weg=[O[k] for k in O if k not in N];anders=[N[k] for k in N if k in O and N[k]!=O[k]]
    open(p,'w',encoding='utf-8').write(t);json.dump({'v':1,'stand':stand or heute,'geholt':heute,'n':len(Q),'sha256':hashlib.sha256(t.encode()).hexdigest()},open(os.path.join(AUS,'stand.json'),'w'))
    open(os.path.join(AUS,'aenderungen.txt'),'w',encoding='utf-8').write(f'Stand {heute}: {len(Q)} Praxen\n\nNEU ({len(neu)})\n'+'\n'.join(map(kz,neu))+f'\n\nWEG ({len(weg)})\n'+'\n'.join(map(kz,weg))+f'\n\nGEÄNDERT ({len(anders)})\n'+'\n'.join(map(kz,anders))+'\n')
    print('Fertig:',len(Q),'Praxen,',len(neu),'neu,',len(weg),'weg,',len(anders),'geaendert,',len(t)//1024,'KB')
if __name__=='__main__':main()
