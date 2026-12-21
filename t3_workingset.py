"""Working set for local OpenCode requests. No transcript storage or secondary LLM."""
import hashlib
import json
import logging
import re
import time
from collections import OrderedDict
from pathlib import Path

LOG = logging.getLogger('t3-working-set')
DISABLED = Path(__file__).with_name('working-set.off')
MODELS = {'nemochonk-nano', 'Qwen4-35B-A3B'}
READ = {'read', 'read_file', 'glob', 'grep', 'list', 'ls', 'search', 'list_files', 'find'}
COMMAND = {'bash', 'shell', 'run_command'}
FAILURE = re.compile(r'(?i)\b(?:error|failed|failure|exception|panic|traceback|fatal|denied|timeout|ошибка|ошибки|отказано)\b|exit(?: code| status)?[ :=]+[1-9]')
PIN = re.compile(r'(?i)\b(?:warning|TODO|FIXME|passed|tests?|expected|actual|summary|decision|requirement|blocked|constraint|решение|важно|обязательно|итого)\b')
STRUCTURE = re.compile(r'^\s*(?:\d+[:|]\s*)?(?:export |public |private |async |def |function |class |interface |struct |fn |#{1,3} )')
PROTECTED = re.compile(r'(?i)(?:^|[/\\])(?:agents\.md|claude\.md|instructions\.md|rules\.md|\.cursorrules|skill\.md)(?:$|[\s"\'])')
MARK = re.compile(r'(?im)^\s*#(full|ws)(?=\s|$)')
FENCE = re.compile(r'(?ms)^```[^\n]*\n(.*?)^```[ \t]*$')
# The ledger holds digests, counters and timestamps only. No text crosses requests.
LEDGER = OrderedDict()
WARM_SECONDS = 900
MAX_SESSIONS = 512

def string(content):
    if isinstance(content,str):return content
    if isinstance(content,list) and all(isinstance(x,dict) and x.get('type')=='text' and isinstance(x.get('text'),str) for x in content):
        return '\n'.join(x['text'] for x in content)
    return ''

def replace_text(msg,value):
    if isinstance(msg['content'],str):return dict(msg,content=value)
    return dict(msg,content=[dict(msg['content'][0],text=value)])

def digest(parts):
    h=hashlib.blake2s(digest_size=16)
    for p in parts:
        h.update(str(p).encode('utf-8')); h.update(b'\0')
    return h.digest()

def excerpt(s):
    # Only copy verbatim material from the original tool, in the same role.
    head=s[:1000]; tail=s[-750:]; middle=s[1000:-750]
    chosen=[]; room=1000
    for line in middle.splitlines():
        if len(line)>320 or not (PIN.search(line) or STRUCTURE.search(line)):continue
        if len(line)+1>room:break
        chosen.append(line);room-=len(line)+1
    note='[WorkingSet: excerpt only. Re-read the source for exact content before editing.]'
    return '\n'.join([head,note,*chosen,'[... omitted ...]',tail])


WORD = re.compile(r"\w+")
def request_terms(user):
    # Ignore very short words and constrain work even for pasted files.
    text=user if len(user)<=4096 else user[:2048]+' '+user[-2048:]
    return frozenset(w.casefold() for w in WORD.findall(text) if 4<=len(w)<=72)

def focused_excerpt(s,terms):
    """Reserve space for rare exact matches from a previous file read.
    All copied text stays in the original tool result. No new role or authority.
    """
    basic=excerpt(s)
    if not terms or len(s)>750000:return basic
    hits={}
    for i,line in enumerate(s.splitlines()):
        if len(line)>512:continue
        common=terms.intersection(w.casefold() for w in WORD.findall(line) if 4<=len(w)<=72)
        for w in common:
            bucket=hits.setdefault(w,[])
            if len(bucket)<5:bucket.append((i,line))
    score={};valid={}
    for lines in hits.values():
        if len(lines)>4:continue
        for i,line in lines:
            if line in basic:continue
            valid[i]=line
            score[i]=score.get(i,0)+1/len(lines)
    room=1024;chosen=[]
    for i in sorted(score,key=lambda i:(-score[i],i)):
        size=len(valid[i])+1
        if size>room:continue
        room-=size
        chosen.append(i)
    if not chosen:return basic
    note='[WorkingSet: excerpt only. Re-read the source for exact content before editing.]'
    marker='[WorkingSet: matching source lines, original numbering if present. Verify coordinates against the source when uncertain.]'
    evidence='\n'.join(valid[i] for i in sorted(chosen))
    return basic.replace(note,note+'\n'+marker+'\n'+evidence+'\n[... omitted ...]',1)

def history(s):
    # Preserve ordinary replies and decisions, including text outside code fences.
    def sub(match):
        src=match[1]
        if len(src)<6144 or FAILURE.search(src):return match[0]
        return match[0][:match.start(1)-match.start()]+excerpt(src)+'\n```'
    return FENCE.sub(sub,s)

def prepare(body,now=None):
    now=time.monotonic() if now is None else now
    msgs=body.get('messages')
    if body.get('model') not in MODELS or not isinstance(msgs,list) or not msgs or DISABLED.exists():return body,None,{}
    if not all(isinstance(m,dict) for m in msgs):return body,None,{}
    users=[i for i,m in enumerate(msgs) if m.get('role')=='user']
    if not users:return body,None,{}
    last=users[-1]
    user=string(msgs[last].get('content'))
    if not user:return body,None,{}
    flag=MARK.search(user)
    mode=flag[1].lower() if flag else 'auto'
    calls={};tools=[]
    for i,m in enumerate(msgs):
        if m.get('role')=='assistant':
            for c in m.get('tool_calls') or []:
                if not isinstance(c,dict) or not c.get('id') or c['id'] in calls:return body,None,{}
                calls[c['id']]=c.get('function') or {}
        elif m.get('role')=='tool':
            if m.get('tool_call_id') not in calls:return body,None,{}
            tools.append(i)
    if not tools and (len(users)<2 or not body.get('tools')):return body,None,{}
    sid=digest([body['model'],string(msgs[users[0]].get('content')),next(iter(calls),''),string(msgs[0].get('content'))])
    previous=LEDGER.get(sid)
    warm=bool(previous and 0<=now-previous[0]<WARM_SECONDS)
    # Never slide a boundary on every tool invocation. Round very long single
    # turns to blocks of 12 tools and keep at least eight recent results.
    current=[i for i in tools if i>last]
    block=max(0,(len(current)-8)//12)*12
    stop=current[block-1]+1 if block else last
    older=[i for i in tools if i<last]
    if not block and older:stop=min(stop,older[-1])
    prior=previous[1] if previous else 0
    cutoff=min(prior,stop)
    focus=(body.get('model')=='nemochonk-nano' and body.get('reasoning_effort','low')=='low'
           and body.get('tools') and len(users)>=2 and mode!='full'
           and '## T3 Code orchestration' in string(msgs[0].get('content')))
    terms=request_terms(user) if focus else None
    focused=0
    proposals={}
    if mode!='full':
        for i,m in enumerate(msgs[:stop]):
            value=m.get('content')
            if not isinstance(value,str) and not (isinstance(value,list) and len(value)==1 and set(value[0])=={'type','text'}):continue
            s=string(value)
            if len(s)<4096:continue
            role=m.get('role')
            if role=='tool':
                fn=calls[m['tool_call_id']]
                name=fn.get('name','').lower()
                if name not in READ|COMMAND:continue
                if m.get('is_error') or FAILURE.search(s) or PROTECTED.search(str(fn.get('arguments',''))+' '+s[:400]):continue
                if name in COMMAND and not re.search(r'(?i)\b(?:pass(?:ed)?|success(?:ful)?|exit (?:code )?0)\b',s):continue
                if name in READ:
                    try:args=json.loads(fn.get('arguments','{}'))
                    except (ValueError,TypeError):continue
                    if not isinstance(args,dict):continue
                    path=str(args.get('path') or args.get('filePath') or args.get('file_path') or '')
                    leaf=path.rsplit('/',1)[-1]
                    if len(leaf)>3 and leaf.casefold() in user.casefold():continue
                if terms and i<last and name in ('read','read_file'):
                    compact=focused_excerpt(s,terms)
                    focused+=int('[WorkingSet: matching source lines,' in compact)
                else:
                    compact=excerpt(s)
            elif role=='assistant' and i<last and not m.get('tool_calls') and len(users)>2 and i<users[-2]:
                compact=history(s)
            else:continue
            if len(compact)+1024<len(s):proposals[i]=(compact,len(s)-len(compact))
    # Commit a new boundary only when enough additional bulk is eligible.
    gain=sum(n for i,(_,n) in proposals.items() if i>=cutoff)
    if mode=='full':cutoff=0
    elif (mode=='ws' and gain) or gain>=(96000 if warm or block else 18000):cutoff=stop
    changed={i:v for i,v in proposals.items() if i<cutoff}
    if mode=='full':changed={}
    out=body
    if changed:
        updated=msgs.copy()
        for i,(val,_) in changed.items():updated[i]=replace_text(msgs[i],val)
        out=dict(body,messages=updated)
    stats=dict(mode=mode,warm=warm,results=len(tools),tools=sum(msgs[i]['role']=='tool' for i in changed),
               history=sum(msgs[i]['role']=='assistant' for i in changed),saved_chars=sum(n for _,n in changed.values()))
    if focused and changed:
        stats['focused_reads']=sum('[WorkingSet: matching source lines,' in val for val,_ in changed.values())
    return out,(sid,cutoff),stats

def commit(ticket):
    if not ticket:return
    key,cutoff=ticket
    LEDGER[key]=(time.monotonic(),cutoff)
    LEDGER.move_to_end(key)
    while len(LEDGER)>MAX_SESSIONS:LEDGER.popitem(last=False)

def apply(body):
    try:
        out,ticket,stats=prepare(body)
        if stats:LOG.info('WorkingSet %s %s',body['model'],json.dumps(stats,separators=(',',':')))
        return out,ticket
    except Exception as exc:
        LOG.warning('WorkingSet bypass %s',type(exc).__name__)
        return body,None
