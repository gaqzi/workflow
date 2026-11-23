import json, os, re, collections
rows=[json.loads(l) for l in open('themed.jsonl')]
cache={}
def loaded(path):
    if path in cache: return cache[path]
    res=[]
    if os.path.exists(path):
        with open(path,errors='replace') as f:
            for i,l in enumerate(f,1):
                for s in ('majordomo','dispatch','story-definition','commit-style','test-design'):
                    if ('Launching skill: workflow:'+s) in l or ('"skill":"workflow:'+s) in l.replace(' ',''):
                        res.append((i,s))
    else: res=None
    cache[path]=res; return res
out=collections.Counter(); per=collections.defaultdict(collections.Counter)
mark={}
for r in rows:
    p,ln=r['ptr'].rsplit(':',1); ln=int(ln)
    L=loaded(p)
    if L is None: k='missing'
    else:
        ss={s for i,s in L if i<=ln}
        k='maj' if 'majordomo' in ss else ('other-wf' if ss else 'none')
    mark[f"{r['id']}.{r['sub']}"]=k
    out[k]+=1; per[r['project']][k]+=1
print(out); 
for p,c in per.items(): print(p,dict(c))
json.dump(mark,open('../reach.json','w'))
