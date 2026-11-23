"""Build classifier batch files from turns.jsonl and asks.jsonl."""
import json,re,random
T=[json.loads(l) for l in open('turns.jsonl')]; A=[json.loads(l) for l in open('asks.jsonl')]
CAND=re.compile(r'\?|open for you|approve|your call|want me to|shall i|should i|land|merge|options?:|\(a\)|\b1\.|recommend',re.I)
rows=[]
for r in T:
    tail=r['prev_asst'][-1200:]
    cand=bool(CAND.search(tail[-700:])) if tail else False
    rows.append(dict(id=r['id'],project=r['project'].replace('-Users-ba-','').replace('workspace-',''),
        ts=r['ts'][:16],cand=cand,agent_before=(r['prev_asst'][-1500:] if cand else r['prev_asst'][-400:]),
        user=r['reply'][:1200]))
for a in A:
    qs=a.get('questions') or []
    qtxt=json.dumps([{k:q.get(k) for k in ('question','options')} for q in qs])[:2000]
    rows.append(dict(id=a['id'],project=a['project'].replace('-Users-ba-','').replace('workspace-',''),ts=a['ts_q'][:16],cand=True,
        agent_before=a['context'][-600:]+'\n[AskUserQuestion dialog] '+qtxt, user=(json.dumps(a.get('answers')) if a.get('answers') else a.get('answer',''))[:1000]))
print(len(rows), sum(r['cand'] for r in rows), sum(len(r['agent_before'])+len(r['user']) for r in rows))
random.seed(7); random.shuffle(rows)
n=6; size=-(-len(rows)//n)
for i in range(n):
    with open(f'batch{i+1}.jsonl','w') as w:
        for r in sorted(rows[i*size:(i+1)*size],key=lambda r:r['id']): w.write(json.dumps(r)+'\n')
# agreement subset: 48 decision candidates spread over batches
cands=[r for r in rows if r['cand']]
sub=random.sample(cands,48)
with open('agree_subset.jsonl','w') as w:
    for r in sorted(sub,key=lambda r:r['id']): w.write(json.dumps(r)+'\n')
