"""Join classifier labels with extracted turns and compute the tables.

Dedup: exact cross-file duplicates (same ts+text, forked sessions) keep the
first; a turn resubmitted in the same session (same first 120 chars) keeps
the later text's label but the earlier turn's reply gap.
Writes chats/joined.jsonl and prints tables used in chat-findings.md.
"""
import json, glob, collections, statistics, os
from datetime import datetime
D = os.path.dirname(os.path.abspath(__file__))
T = {json.loads(l)['id']: json.loads(l) for l in open(f'{D}/turns.jsonl')}
A = {json.loads(l)['id']: json.loads(l) for l in open(f'{D}/asks.jsonl')}
L = []
# v1 labels, except rows whose context changed in v2: those use labels_v2
RE = set(json.load(open(f'{D}/reclass_ids.json')))
for f in sorted(glob.glob(f'{D}/labels/batch*.jsonl')):
    for l in open(f):
        l = l.strip()
        if l and json.loads(l)['id'] not in RE: L.append(json.loads(l))
for f in sorted(glob.glob(f'{D}/labels_v2/reclass*.jsonl')):
    for l in open(f):
        l = l.strip()
        if l: L.append(json.loads(l))

# dedup
order = sorted(T.values(), key=lambda r: r['id'])
drop, gap_from = set(), {}
seen = {}
for r in order:
    k = (r['ts'], r['reply'][:200])
    if k in seen: drop.add(r['id'])
    else: seen[k] = r['id']
for a, b in zip(order, order[1:]):
    if a['session'] == b['session'] and a['reply'][:120] and a['reply'][:120] == b['reply'][:120]:
        drop.add(a['id']); gap_from[b['id']] = a['reply_gap_s']; gap_from.setdefault(b['id'] + '_q', a['prev_asst_chars'])

def src(i):
    if i.startswith('H'):
        r = T[i]
        return dict(path=r['path'], line=r['line'], ts=r['ts'], project=r['project'], session=r['session'],
                    gap=gap_from.get(i, r['reply_gap_s']), qchars=gap_from.get(i + '_q', r['prev_asst_chars']),
                    queued=r['prompt_source'] == 'queued', rchars=r['reply_chars'])
    r = A[i]
    return dict(path=r['path'], line=r['line'], ts=r['ts_q'], project=r['project'], session=r['session'],
                gap=r['gap_s'], qchars=len(json.dumps(r.get('questions'))) + len(r['context']), queued=False,
                rchars=len(json.dumps(r.get('answers') or '')))

J = []
for x in L:
    if x['id'] in drop: continue
    if x['id'] not in T and x['id'] not in A: continue
    x.update(src(x['id'])); J.append(x)
with open(f'{D}/joined.jsonl', 'w') as w:
    for x in J: w.write(json.dumps(x) + '\n')

turn_ids = {x['id'] for x in J}
print('labelled objects', len(L), 'after dedup', len(J), 'distinct turns', len(turn_ids), 'dropped dup turns', len(drop))
missing = (set(T) | set(A)) - drop - turn_ids
print('unlabelled turns', len(missing), sorted(missing)[:20])

# turn-level type: a turn is its first object's type
first = {}
for x in J: first.setdefault(x['id'], x)
tt = collections.Counter(x['turn_type'] for x in first.values())
print('\nTurn types (per turn):', dict(tt), 'total', sum(tt.values()))
print('Turn types H only:', dict(collections.Counter(x['turn_type'] for x in first.values() if x['id'].startswith('H'))))

dec = [x for x in J if x['turn_type'] == 'decision']
print('\nDecision points (objects):', len(dec), 'in turns:', len({x['id'] for x in dec}))
OUT = ['accepted', 'accepted_amended', 'other_option', 'rejected_redirected', 'open_answered', 'unclear']
cats = collections.Counter(x.get('asked') for x in dec)
def med(v):
    v = [y for y in v if y is not None]
    return round(statistics.median(v)) if v else None
print('\n| asked | n | ' + ' | '.join(OUT) + ' | rec given | accept rate (of rec) | median reply s | median q chars | outward |')
rows = []
for c, n in cats.most_common():
    xs = [x for x in dec if x.get('asked') == c]
    oc = collections.Counter(x.get('outcome') for x in xs)
    rec = [x for x in xs if x.get('rec') == 'yes']
    acc = sum(1 for x in rec if x.get('outcome') == 'accepted')
    rate = f"{acc}/{len(rec)} = {acc/len(rec):.0%}" if rec else '-'
    gaps = [x['gap'] for x in xs if not x['queued']]
    print(f"| {c} | {n} | " + ' | '.join(str(oc.get(o, 0)) for o in OUT) +
          f" | {len(rec)} | {rate} | {med(gaps)} | {med([x['qchars'] for x in xs])} | {sum(1 for x in xs if x.get('stakes')=='outward')} |")
oc = collections.Counter(x.get('outcome') for x in dec)
rec = [x for x in dec if x.get('rec') == 'yes']
acc = sum(1 for x in rec if x.get('outcome') == 'accepted')
print(f"| ALL | {len(dec)} | " + ' | '.join(str(oc.get(o, 0)) for o in OUT) + f" | {len(rec)} | {acc}/{len(rec)} = {acc/len(rec):.0%} | {med([x['gap'] for x in dec if not x['queued']])} | {med([x['qchars'] for x in dec])} | {sum(1 for x in dec if x.get('stakes')=='outward')} |")

print('\nMechanism x outcome')
for m, n in collections.Counter(x.get('mechanism') for x in dec).most_common():
    xs = [x for x in dec if x.get('mechanism') == m]; r = [x for x in xs if x.get('rec') == 'yes']
    a = sum(1 for x in r if x.get('outcome') == 'accepted')
    print(m, n, dict(collections.Counter(x.get('outcome') for x in xs)), f'accept {a}/{len(r)}')
print('\nStakes x outcome')
for s in ('cheap', 'outward'):
    xs = [x for x in dec if x.get('stakes') == s]; r = [x for x in xs if x.get('rec') == 'yes']
    a = sum(1 for x in r if x.get('outcome') == 'accepted')
    print(s, len(xs), f'accept {a}/{len(r)}')

# rubber-stamp signals: long question answered fast with plain accept
print('\nRubber-stamp check (accepted, not queued): question chars vs reply seconds')
acc_x = [x for x in dec if x.get('outcome') == 'accepted' and not x['queued'] and x['gap'] is not None]
seen_t = {}
for x in acc_x: seen_t.setdefault(x['id'], x)
acc_t = list(seen_t.values())
for lo, hi in ((0, 1000), (1000, 3000), (3000, 6000), (6000, 10**9)):
    xs = [x for x in acc_t if lo <= x['qchars'] < hi]
    if xs:
        fast = sum(1 for x in xs if x['gap'] < 30)
        print(f'q {lo}-{hi}: n={len(xs)} median s={med([x["gap"] for x in xs])} replied<30s={fast} '
              f'cps(median chars per sec)={med([x["qchars"]/max(x["gap"],1) for x in xs])}')
long_fast = [x for x in acc_t if x['qchars'] >= 3000 and x['gap'] < 60]
print('long (>=3000 chars) accepted within 60 s:', len(long_fast), [(x['id'], x['qchars'], round(x['gap'])) for x in long_fast][:15])
nonacc = {x['id']: x for x in dec if x.get('outcome') in ('accepted_amended', 'other_option', 'rejected_redirected') and not x['queued'] and x['gap'] is not None}
print('median reply s, accepted turns:', med([x['gap'] for x in acc_t]), ' changed turns:', med([x['gap'] for x in nonacc.values()]))
print('median reply chars, accepted:', med([x['rchars'] for x in acc_t]), ' changed:', med([x['rchars'] for x in nonacc.values()]))

# weekly acceptance
print('\nWeekly acceptance (rec given)')
wk = collections.defaultdict(list)
for x in rec: wk[datetime.fromisoformat(x['ts'][:10]).isocalendar()[1]].append(x['outcome'] == 'accepted')
for k in sorted(wk): print('week', k, f'{sum(wk[k])}/{len(wk[k])}')
print('\nPer project decisions / acceptance')
for p, n in collections.Counter(x['project'] for x in dec).most_common():
    r = [x for x in rec if x['project'] == p]
    print(p, n, f'{sum(x["outcome"]=="accepted" for x in r)}/{len(r)}')

# turn-level: decision turn fully accepted (every sub accepted)
print('\nDecision turns: all subs accepted vs any changed')
byturn = collections.defaultdict(list)
for x in dec: byturn[x['id']].append(x.get('outcome'))
allacc = sum(1 for v in byturn.values() if all(o == 'accepted' for o in v))
anych = sum(1 for v in byturn.values() if any(o in ('accepted_amended', 'other_option', 'rejected_redirected') for o in v))
print(f'turns {len(byturn)} all-accepted {allacc} ({allacc/len(byturn):.0%}) any-changed {anych} ({anych/len(byturn):.0%})')
print('\nTurn share (turn_type of first object, all objects per turn counted once):')
tt_any = collections.Counter()
for i in {x['id'] for x in J}:
    types = {x['turn_type'] for x in J if x['id'] == i}
    tt_any['answers a question' if 'decision' in types else ('pushback' if 'pushback' in types else
           ('preference' if 'preference' in types else ('new_intent' if 'new_intent' in types else
           ('status_question' if 'status_question' in types else 'other'))))] += 1
tot = sum(tt_any.values())
for k, v in tt_any.most_common(): print(f'  {k}: {v} ({v/tot:.0%})')
# pushback/preference inside decision turns
print('decision objects that change the answer:', sum(1 for x in dec if x.get('outcome') in ('accepted_amended','other_option','rejected_redirected')))

# asked x rec x outcome finer cut: plain-accept rate by asked & mechanism
print('\nAccept rate by asked x mechanism (rec given, n>=8)')
g = collections.defaultdict(list)
for x in rec: g[(x.get('asked'), x.get('mechanism'))].append(x.get('outcome') == 'accepted')
for k, v in sorted(g.items(), key=lambda kv: -sum(kv[1])/len(kv[1])):
    if len(v) >= 8: print(k, f'{sum(v)}/{len(v)} = {sum(v)/len(v):.0%}')

# judgement rows for clustering
with open(f'{D}/judgements.jsonl', 'w') as w:
    for x in J:
        if x['turn_type'] in ('pushback', 'preference') or (x['turn_type'] == 'decision' and x.get('outcome') in ('accepted_amended', 'other_option', 'rejected_redirected')):
            w.write(json.dumps(dict(id=x['id'], sub=x.get('sub'), kind=x['turn_type'] if x['turn_type'] != 'decision' else x.get('outcome'),
                asked=x.get('asked'), project=x['project'].replace('-Users-ba-', '').replace('workspace-', ''), ptr=f"{x['path']}:{x['line']}",
                quote=x.get('quote') or x.get('reason'), rule=x.get('rule') or x.get('judgment'), theme=x.get('theme'), scope=x.get('scope_of_rule'))) + '\n')
with open(f'{D}/autonomy.jsonl', 'w') as w:
    for x in J:
        if x.get('autonomy'):
            w.write(json.dumps(dict(id=x['id'], ts=x['ts'][:10], project=x['project'], ptr=f"{x['path']}:{x['line']}", quote=x.get('autonomy_quote'))) + '\n')
