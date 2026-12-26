import re,json,collections,sys,os
# usage: DAYS=18,19,20 python3 skv_blocks.py <in_dir>  -> <in_dir>/skv_new.json (строки A:Q для «Сквозная аналитика»)
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from cwmap import key,split
os.chdir(sys.argv[1])
LBL={'ужескорошкола':'ИТАЛИЯ 💛','баймурат5':'VISA 💙','родители20092010':'ИТАЛИЯ 💙','намагистрновостной':'МАГИСТР 💙','новостьдляребят':'США 🧡','баймурата3':'АКШ 🔥','этостранагдепиццукушают':'30 💙 / 30 🔥','магистрсактаном':'МАГИСТР 🔥','топ3страны':'СТРАНА 🔥','новостноевидео1':'ПОСТУПЛЕНИЕ 🇩🇪','рксбахой':'ИТАЛИЯ 💙','этотвузкручегарвардадаткайым':'ИТАЛИЯ 💜','3годаобучения':'ИТАЛИЯ 🇮🇹','этотвузкручегарварда2':'ИТАЛИЯ 🇮🇹','италияготова':'РИМ 🔥','баймурата4':'МАГИСТР 🔥','баймурата5':'ВУЗ 🧡','всего1шаг':'США 🇺🇸','100кзаконтракт':'ИТАЛИЯ 💚','всего1год':'ИТАЛИЯ 🧡','осталось4месяца':'ИТАЛИЯ 🇮🇹'}
CAMP={'FO':'Вовлечённость · Италия Foundation','IT':'Вовлечённость · Италия','DE':'Вовлечённость · Германия','US':'Вовлечённость · США','LIT':'Лид-формы · Италия','LITC':'Лид-формы · Италия (квал. лиды)'}
def f(x,n=2):
    s=('%.*f'%(n,x)).rstrip('0').rstrip('.') if n else str(int(round(x)))
    return s.replace('.',',')
def pct(a,b): return ('%.2f%%'%(100*a/b)).replace('.',',') if b else ''
ads=collections.defaultdict(list)
for l in open('scrape.txt'):
    d,c,n,st,reach,imp,res,sp,_=l.strip().split('|')
    if c in CAMP: ads[d].append(dict(c=c,n=n,st=st,imp=int(imp),res=int(res),sp=float(sp)))
amo=collections.defaultdict(lambda: collections.defaultdict(lambda:[0,0,0]))
for l in open('amo_cw.txt'):
    if not l.strip(): continue
    d,rest=l.strip().split('|',1); w,v=rest.rsplit(':',1); z,ld,q,x=map(int,v.split(','))
    if w=='TILDA': continue
    e=amo[d][w]; e[0]+=z+ld+q+x; e[1]+=ld+q; e[2]+=q
out={}
DAYS=os.environ['DAYS'].split(',')
for d in DAYS:
    act={key(a['n']):a['res'] for a in ads[d] if a['sp']>0}
    per=collections.defaultdict(lambda:[0,0,0]); rest=[0,0,0]; restw=collections.Counter()
    for w,v in amo[d].items():
        if w.startswith('UTM '):  # сделки Тильды с utm_content = название объявления
            k=key(w[4:]); m={k:v} if k in act else None
        else: m=split(w,v,act)
        if m is None: restw[w.replace('UTM ','сайт: ')]+=v[0]; m={None:v}
        for k,vv in m.items():
            t=per[k] if k else rest
            for i in range(3): t[i]+=vv[i]
    rows=[]; T=[0,0,0,0,0,0]
    L=sorted(ads[d],key=lambda a:(a['c'] in('LIT','LITC'),-per[key(a['n'])][1],-per[key(a['n'])][2],-per[key(a['n'])][0],-a['sp'])  # вовлечённость, потом лид-формы; внутри по убыванию лидов, потом квалов, заявок, расхода
        )
    for i,a in enumerate(L):
        k=key(a['n']); z,ld,q=per[k]
        rows.append([f'{d}.12.2026' if i==0 else '',CAMP[a['c']],a['n'],LBL.get(k,''),'Активно' if a['st']=='ACTIVE' else 'Пауза',
          f(a['sp']),str(a['imp']),f(a['sp']/a['imp']*1000) if a['imp'] else '','',str(a['res']),str(z),
          f(a['sp']/z) if z else '',str(ld),pct(ld,z),f(a['sp']/ld) if ld else '',str(q),pct(q,ld)])
        T[0]+=a['sp'];T[1]+=a['imp'];T[2]+=a['res'];T[3]+=z;T[4]+=ld;T[5]+=q
    z,ld,q=rest
    top=', '.join(w for w,_ in restw.most_common(6)).replace('SHARED','репосты')
    rows.append(['','Кодовые слова без активного РК','Репосты, старые кодовые слова',top,'','','','','','',str(z),'',str(ld),pct(ld,z),'',str(q),pct(q,ld)])
    T[3]+=z;T[4]+=ld;T[5]+=q
    lab=f'Итого {d}.12'+((' (неполный день, на '+os.environ['NOW']+')' if d==DAYS[-1] and os.environ.get('NOW') else ''))
    rows.append(['',lab,'','','',f(T[0]),str(T[1]),f(T[0]/T[1]*1000),'',str(T[2]),str(T[3]),f(T[0]/T[3]) if T[3] else '',str(T[4]),pct(T[4],T[3]),f(T[0]/T[4]) if T[4] else '',str(T[5]),pct(T[5],T[4])])
    out[d]=rows
allrows=sum(out.values(),[])
json.dump(allrows,open('skv_new.json','w'),ensure_ascii=False)
for r in allrows: print(' | '.join(r[1:4]+r[5:6]+r[9:17]))
print(len(allrows))
