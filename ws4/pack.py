"""Reversible packing of long homogeneous numeric text records, before prefill."""
import json,re,logging
import t3_workingset as ws
from itertools import groupby
digits=re.compile(r'([0-9]+)')
log=logging.getLogger("packws")
def template(row):
    return tuple(digits.split(row)[::2]) if len(row)<=256 else ()
def encode(rows,shape):
    if len(rows)<48 or not 2<=len(shape)<=11 or not any(re.search('[a-zA-Zа-яА-Я]',p) for p in shape):
        return None
    cols=list(zip(*(digits.split(r)[1::2] for r in rows)))
    if any(len(s)>12 or len(s)>1 and s[0]=='0' for c in cols for s in c):return None
    form=shape[0]
    data={}
    for j,c in enumerate(cols):
        key=chr(65+j)
        if len(set(c))==1:
            form+=c[0]+shape[j+1]
            continue
        form+='{{'+key+'}}'+shape[j+1]
        v=[int(x) for x in c]
        if all(n==v[0]+k for k,n in enumerate(v)):
            data[key]=f'{v[0]}..{v[-1]}'
        else:data[key]=v
    if any('{{' in part or '}}' in part for part in shape):return None
    return dict(rows=len(rows),template=form,columns=data)
def decode(d):
    values={k:(range(int(v.split('..')[0]),int(v.split('..')[1])+1) if isinstance(v,str) else v) for k,v in d['columns'].items()}
    return [re.sub(r'\{\{([A-J])\}\}',lambda m:str(values[m[1]][i]),d['template']) for i in range(d['rows'])]
def pack(s):
    out=[]
    for key,g in groupby(s.split('\n'),template):
        a=list(g)
        d=encode(a[2:-2],key)
        if not d or decode(d)!=a[2:-2]:
            out.extend(a)
            continue
        v='[WorkingSet lossless rows, substitute columns in parallel, ranges inclusive] '+json.dumps(d,separators=(',',':'),ensure_ascii=False)
        if len(v)*2<len('\n'.join(a[2:-2])):out.extend([*a[:2],v,*a[-2:]])
        else:out.extend(a)
    return '\n'.join(out)
def apply(body):
    if ws.DISABLED.exists() or body.get('model')!='nemochonk-nano' or body.get('reasoning_effort','low')!='low':return body
    msgs=body.get('messages',[])
    if not msgs or '## T3 Code orchestration' not in ws.string(msgs[0].get('content')):return body
    user=next((ws.string(m.get('content')) for m in reversed(msgs) if m.get('role')=='user'),'')
    if not user or re.search(r'(?im)^\s*#full\b',user):return body
    reads={c.get('id'):c['function'] for m in msgs if m.get('role')=='assistant' for c in m.get('tool_calls',[]) or [] if (c.get('function') or {}).get('name') in ('read','read_file') and c.get('id')}
    changed=0
    out=list(msgs)
    for i,m in enumerate(msgs):
        fn=reads.get(m.get('tool_call_id'))
        if m.get('role')!='tool' or not fn or m.get('is_error'):continue
        v=m.get('content')
        if not isinstance(v,str) and not (isinstance(v,list) and len(v)==1 and set(v[0])=={'type','text'}):continue
        s=ws.string(v)
        if not 8192<=len(s)<=500000 or ws.PROTECTED.search(str(fn.get('arguments',''))+' '+s[:400]) or ws.FAILURE.search(s):continue
        p=pack(s)
        if len(p)+2048<len(s):
            out[i]=ws.replace_text(m,p)
            changed+=len(s)-len(p)
    if not changed:return body
    log.info("packed chars saved=%d",changed)
    return dict(body,messages=out)
