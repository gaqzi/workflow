"""Extract human-typed turns and AskUserQuestion answers from Claude Code
transcripts in ~/.claude/projects/*/*.jsonl within the window.

Human turn = type=user, not isSidechain, not isMeta, origin.kind=='human',
text content (not tool_result). Each row carries the assistant text that
preceded it since the previous human turn (v2: notifications no longer reset it).
Output: chats/turns.jsonl, chats/asks.jsonl
"""
import json, glob, os, re, sys
from datetime import datetime
LO, HI = '2026-10-18', '2026-11-18'
OUT = os.path.dirname(os.path.abspath(__file__))
SKIP_PROJ = re.compile(r'^-private-|^-var-')  # eval/probe sandboxes, not the user's chats

def text_of(content):
    if isinstance(content, str): return content
    return '\n'.join(b.get('text', '') for b in content if b.get('type') == 'text')

def strip_noise(t):
    t = re.sub(r'<system-reminder>.*?</system-reminder>', '', t, flags=re.S)
    return t.strip()

def ts(s): return datetime.fromisoformat(s.replace('Z', '+00:00'))

turns, asks = [], []
files = sorted(glob.glob(os.path.expanduser('~/.claude/projects/*/*.jsonl')))
stats = {'files_scanned': 0, 'skipped_sandbox_files': 0}
for f in files:
    proj = f.split('/')[-2]
    if os.path.getmtime(f) < datetime.fromisoformat(LO+'T00:00:00+00:00').timestamp(): continue
    stats['files_scanned'] += 1
    if SKIP_PROJ.match(proj): stats['skipped_sandbox_files'] += 1; continue
    buf = []           # assistant text since last input
    last_asst_ts = None
    pending_ask = {}   # tool_use_id -> row
    for ln, line in enumerate(open(f), 1):
        try: o = json.loads(line)
        except Exception: continue
        if o.get('isSidechain'): continue
        t = o.get('type')
        if t == 'assistant':
            last_asst_ts = o.get('timestamp') or last_asst_ts
            for b in o['message'].get('content', []) if isinstance(o['message'].get('content'), list) else []:
                if b.get('type') == 'text' and b.get('text', '').strip():
                    buf.append(b['text'])
                if b.get('type') == 'tool_use' and b.get('name') == 'AskUserQuestion':
                    pending_ask[b['id']] = dict(project=proj, session=o.get('sessionId'), path=f, line=ln,
                        ts_q=o.get('timestamp'), cwd=o.get('cwd'), questions=b.get('input', {}).get('questions'),
                        context='\n\n'.join(buf)[-2500:])
            continue
        if t != 'user': continue
        c = o['message']['content']
        if isinstance(c, list):
            for b in c:
                if b.get('type') == 'tool_result' and b.get('tool_use_id') in pending_ask:
                    r = pending_ask.pop(b['tool_use_id'])
                    r['answer'] = text_of(b.get('content')) if not isinstance(b.get('content'), str) else b['content']
                    r['ts_a'] = o.get('timestamp'); r['answer_line'] = ln
                    tr = o.get('toolUseResult')
                    if isinstance(tr, dict) and 'answers' in tr: r['answers'] = tr['answers']
                    if LO <= (r['ts_q'] or '')[:10] <= HI: asks.append(r)
        org = o.get('origin'); kind = org.get('kind') if isinstance(org, dict) else None
        if isinstance(c, list) and not any(b.get('type') == 'text' for b in c): continue
        if kind in ('peer', 'task-notification') or o.get('isMeta'):
            continue  # agent/system input: the question the human sees is still the text before it
        if kind != 'human': continue
        stamp = o.get('timestamp', '')
        if not (LO <= stamp[:10] <= HI):
            buf = []; continue
        txt = strip_noise(text_of(c))
        prev = '\n\n'.join(buf)
        gap = (ts(stamp) - ts(last_asst_ts)).total_seconds() if last_asst_ts else None
        turns.append(dict(id=None, project=proj, session=o.get('sessionId'), path=f, line=ln, ts=stamp,
            cwd=o.get('cwd'), prompt_source=o.get('promptSource'), reply=txt, reply_chars=len(txt),
            prev_asst=prev[-3000:], prev_asst_chars=len(prev), reply_gap_s=gap))
        buf = []
for i, r in enumerate(turns): r['id'] = f'H{i+1:04d}'
for i, r in enumerate(asks):
    r['id'] = f'A{i+1:03d}'
    r['gap_s'] = (ts(r['ts_a']) - ts(r['ts_q'])).total_seconds() if r.get('ts_a') else None
json.dump(stats, sys.stdout); print()
with open(os.path.join(OUT, 'turns.jsonl'), 'w') as w:
    for r in turns: w.write(json.dumps(r) + '\n')
with open(os.path.join(OUT, 'asks.jsonl'), 'w') as w:
    for r in asks: w.write(json.dumps(r) + '\n')
print(len(turns), 'human turns;', len(asks), 'AskUserQuestion answered;',
      len({r['session'] for r in turns}), 'sessions;', len({r['project'] for r in turns}), 'projects')
