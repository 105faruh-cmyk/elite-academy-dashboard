import json,re,collections,os,sys
# usage: PW=... LAST=2026-12-21 python3 build_inputs.py <in_dir>   (in_dir: ssp_pf.json, scrape.txt, amo_cw.txt [, ag3.txt])
OUT=sys.argv[1]; HERE=os.path.dirname(os.path.abspath(__file__))
V=json.load(open(f'{OUT}/ssp_pf.json')); V=[r+['']*30 for r in V]
cols={}
for j,h in enumerate(V[2]):
    m=re.match(r'(\d+)/12/2026',h)
    if m: cols[j]=f'2026-12-{int(m.group(1)):02d}'
def num(x):
    x=(x or '').replace('$','').replace(',','').replace('\xa0','').strip()
    try: return float(x)
    except: return None
def R(i,j): return num(V[i-1][j])
LAST=os.environ['LAST']
# countries
blocks={'США':(38,57),'Италия Foundation':(58,77),'Италия':(78,97),'Германия':(98,116),'Кипр':(117,132),'Малайзия':(133,152),'Китай':(153,172),'Польша':(173,188)}
F=['l','lt','lo','q','qt','qo','naz','prov','sal','rev','sp']
pat={'l':r'^Лиды( в общем)?\s*$|^Лиды в общем','lt':r'^Лиды таргет','lo':r'^Лиды органик','q':r'^Квалы( в общ.*)?\s*$','qt':r'^Квалы таргет','qo':r'^Квалы органи','naz':r'^Назначено','prov':r'^Проведено','sal':r'^Продажи','rev':r'^Выручка','sp':r'^Затраты'}
C={}
for c,(a,b) in blocks.items():
    rows={}
    for i in range(a,b+1):
        lab=V[i-1][2].strip()
        for f,p in pat.items():
            if f not in rows and re.search(p,lab): rows[f]=i
    C[c]={d:[(R(rows[f],j) or 0) if f in rows else 0 for f in F] for j,d in cols.items() if d<=LAST}
for d,v in C.pop('Италия Foundation').items():
    C['Италия'][d]=[round(x+y,2) for x,y in zip(C['Италия'][d],v)]
json.dump({'fields':F,'c':C},open(f'{OUT}/countries.json','w'),ensure_ascii=False)
# ssp: [лт,ло,квалОП,квалAI,кт,ко,назн,продажи,выручка,затраты, назнAI, пров, провAI]
S={}
for j,d in cols.items():
    if d>LAST: continue
    v=[R(i,j) for i in (9,10,11,13,14,15,16,21,25,36,18,19,20)]
    v=[0 if x is None else (round(x,2) if k==9 else int(x)) for k,x in enumerate(v)]
    if not v[9]: v[9]=round(sum(C[c][d][10] for c in C),2)  # затраты не внесены в ССП — сумма по странам
    if R(14,j) is None and R(15,j) is None:  # общие квалы дня не заполнены — сумма по странам
        v[4]=int(sum(C[c][d][4] for c in C)); v[5]=int(sum(C[c][d][5] for c in C))
    S[d]=v
json.dump(S,open(f'{OUT}/ssp.json','w'))
print('ssp last',S.get(LAST))
def _cur():  # текущие данные дашборда (нужен PW), чтобы не хранить план в открытом виде
    import base64,hashlib
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    e=json.load(open(os.path.join(HERE,'..','..','data.enc.json'))); b=base64.b64decode
    k=hashlib.pbkdf2_hmac('sha256',os.environ['PW'].encode(),b(e['salt']),300000,32)
    return json.loads(AESGCM(k).decrypt(b(e['iv']),b(e['ct']),None))
_D=_cur(); pl=dict(_D['plan']); pl['_tsales']=dict(_D.get('tsales',{})); pl['_fact']=dict(_D.get('pfact',{}))
# продажи таргет за месяц — всегда из ССП: строка 22; суммы = кол-во × средний чек (строки 21, 25, 26)
def _sm(i): return sum(R(i,j) or 0 for j,d in cols.items() if d<=LAST)
_n,_all=_sm(22),_sm(21)
if any(R(22,j) is not None for j,d in cols.items() if d<=LAST):
    pl['_tsales'][LAST[:7]]={'n':int(_n),'u':round(_n*_sm(25)/_all) if _all else 0,'f':round(_n*_sm(26)/_all) if _all else 0}
print('tsales',pl['_tsales'].get(LAST[:7]),'всего продаж',_all)
fa=collections.Counter()
for d,v in S.items():
    fa['lt']+=v[0];fa['lo']+=v[1];fa['l']+=v[0]+v[1];fa['qt']+=v[4];fa['qo']+=v[5];fa['naz']+=v[6];fa['prov']+=v[11]
    j=[k for k,dd in cols.items() if dd==d][0];fa['q']+=R(12,j) or 0
pl['_fact']['2026-12']={k:int(v) for k,v in fa.items()};print('fact',pl['_fact']['2026-12'])
json.dump(pl,open(f'{OUT}/plan.json','w'),ensure_ascii=False)
# meta 17-18
CAMP={'FO':'"Вовлеченность" РК Италия Foundation (Ин Ша Аллах будет много лидов и мы план выполним) — Копия — Копия',
 'IT':'"Вовлеченность" РК Италия (Ин Ша Аллах будет много лидов и мы план выполним) — Копия',
 'DE':'"Вовлеченность" Все рк на Германию (Ин Ша Аллах выполним план за декабрь !)',
 'US':'"Вовлеченность" Все рк на США (Ин Ша Аллах выполним план за декабрь !)',
 'LIT':'"Лиды" ВСЕ РК НА ИТАЛИЮ (ИН ША АЛЛАХ ОБЯЗАТЕЛЬНО ПЛАН ВЫПОЛНИМ)',
 'LITC':'"Лиды" ВСЕ РК НА ИТАЛИЮ (ИН ША АЛЛАХ ОБЯЗАТЕЛЬНО ПЛАН ВЫПОЛНИМ) — Копия',
 'TRM':'"Трафик" МИКС','TRU':'"Трафик" Отзыв по США'}
def key(n): return re.sub(r'[^a-zа-яё0-9]','',re.sub(r'^\s*"[^"]*"\s*','',n).lower().replace('ё','е'))
M=[]
for l in open(f'{OUT}/scrape.txt'):
    if l.startswith('#') or not l.strip(): continue
    d,c,ad,st,rc,im,res,sp,cl=l.rstrip('\n').split('|')
    if c=='TRM': ad,aid='Трафик · все объявления','csv_трафиквсеобъявления'
    elif c=='TRU': ad,aid='Трафик · Отзыв по США (все объявления)','csv_трафикотзывпосша'
    else: aid='csv_'+key(ad)
    M.append({'date_start':f'2026-12-{d}','id':aid,'name':ad,'campaign_name':CAMP[c],'adset_name':ad,'effective_status':st,
      'amount_spent':{'value':sp},'impressions':int(im),'reach':int(rc),'clicks':int(cl),
      'actions:onsite_conversion.messaging_conversation_started_7d':int(res)})
json.dump(M,open(f'{OUT}/meta.json','w'),ensure_ascii=False)
for d in sorted({r['date_start'] for r in M}): print('meta',d,round(sum(float(r['amount_spent']['value']) for r in M if r['date_start']==d),2))
# skv 17-18 из amo по кодовым словам
CW={'сша🧡':'новостьдляребят','италия💙':'родители20092010','магистр💙':'намагистрновостной','поступление':'новостноевидео1','акш🔥':'баймурата3','30💙':'этостранагдепиццукушают','магистр🔥':'магистрсактаном','страна🔥':'топ3страны','италия🇮🇹':'осталось4месяца','сша🇺🇸':'этотвузкручегарварда','30🔥':'этостранагдепиццукушаютдубль','рим🔥':'никтонегарантирует','германия💙':'годмагистрагермания','италия💜':'зачем','германия🔥':'этосамаялегкаястрана','+++':'есливашребенок','рим':'никтонегарантирует','вуз🧡':'ркнаколледж'}
act=collections.defaultdict(set)
for r in M:
    if float(r['amount_spent']['value'])>0: act[r['date_start'][-2:]].add(key(r['name']))
SK={}; Z=collections.Counter(); TJ={}
naz={}
for l in open(f'{OUT}/amo_cw.txt'):
    d,rest=l.strip().split('|',1); w,v=rest.rsplit(':',1); z,ld,q,x=map(int,v.split(','))
    if w=='TILDA': Z[(d,'T')]+=z+ld+q+x; TJ[d]=[0,ld+q,q,0,0,0,0,0,0]; continue
    Z[(d,'t')]+=z+ld+q+x
    k=CW.get(w); k=k if k and k in act[d] else 'безактивногообъявления'
    e=SK.setdefault(f'2026-12-{d}',{}).setdefault(k,[0,0,0]); e[0]+=z+ld+q+x; e[1]+=ld+q; e[2]+=q
skv={d:[[k,v[0],v[1],v[2]] for k,v in m.items()] for d,m in SK.items()}
json.dump(skv,open(f'{OUT}/skv.json','w'),ensure_ascii=False)
for d,v in skv.items(): print('skv',d,sorted(v,key=lambda x:-x[1]))
A={'Z':{f'12-{d}|{t}':n for (d,t),n in Z.items()},'J':{f'12-{d}':{'T':v} for d,v in TJ.items()}}
json.dump(A,open(f'{OUT}/amo.json','w'),ensure_ascii=False);print(A)
print('done')
