"""Per-request loop breaker for T3. Inspects raw messages before any compaction."""
import hashlib, json, re, time, uuid
ROUNDS=3
MAX_PERIOD=6
MAX_CALLS=ROUNDS*MAX_PERIOD
BYPASS=re.compile(r'(?im)^\s*#allow-repeat\s*$')
def text(v):
    if isinstance(v,str):return v
    if isinstance(v,list):
        return '\n'.join(x['text'] for x in v if isinstance(x,dict) and isinstance(x.get('text'),str))
    return ''
def t3(body):
    msgs=body.get('messages')
    return (isinstance(msgs,list) and bool(msgs) and bool(body.get('tools')) and isinstance(msgs[0],dict)
            and msgs[0].get('role')=='system' and '## T3 Code orchestration' in text(msgs[0].get('content')))
def key(name,args,result):
    if not isinstance(name,str) or not name or result is None or result==[]:return None
    if isinstance(args,str):
        try:args=json.loads(args)
        except (ValueError,RecursionError):return None
    if not isinstance(args,dict):return None
    # Keep whitespace in source code and order of result arrays intact.
    raw=json.dumps([name,args,result],sort_keys=True,separators=(',',':'),ensure_ascii=False)
    return hashlib.sha256(raw.encode('utf8','surrogatepass')).digest()
def period(seq,rounds=ROUNDS):
    for n in range(1,min(len(seq)//rounds,MAX_PERIOD)+1):
        tail=seq[-n:]
        if None not in tail and seq[-n*rounds:]==tail*rounds:return n
    return 0
def detect(body,rounds=ROUNDS):
    if not t3(body):return 0
    msgs=body['messages']
    if len(msgs)<5 or msgs[-1].get('role')!='tool':return 0
    stop=next((i for i in range(len(msgs)-2,0,-1) if msgs[i].get('role')=='user'),None)
    if stop is None or BYPASS.search(text(msgs[stop].get('content'))):return 0
    calls={}; seq=[]
    for m in msgs[max(stop+1,len(msgs)-2*MAX_CALLS-1):]:
        role=m.get('role')
        if role=='assistant':
            if calls or not m.get('tool_calls'):seq=[]
            calls={}
            for call in m.get('tool_calls') or []:
                cid=call.get('id')
                if not cid or cid in calls:return 0
                calls[cid]=call.get('function') or {}
        elif role=='tool':
            fn=calls.pop(m.get('tool_call_id'),{})
            seq.append(key(fn.get('name'),fn.get('arguments'),m.get('content')))
        else:
            calls={};seq=[]
    if calls:return 0
    return period(seq,rounds)
def response(body,n):
    """Explicit interruption, never invent a completed operation or tool output."""
    from aiohttp import web
    note=(f'Защита T3 остановила повтор. Одна и та же последовательность вызовов '
          f'(длина {n}) вернулась с одинаковыми результатами {ROUNDS} раза подряд. '
          'Выполнение прервано. Проверьте состояние задачи перед продолжением.')
    base=dict(id='chatcmpl-loop-'+uuid.uuid4().hex,created=int(time.time()),model=body['model'])
    h={'Cache-Control':'no-store','X-T3-Loop-Period':str(n)}
    if not body.get('stream'):
        return web.json_response(dict(**base,object='chat.completion',choices=[dict(index=0,
              message=dict(role='assistant',content=note),finish_reason='stop')]),headers=h)
    def chunk(delta,finish=None):
        row=dict(**base,object='chat.completion.chunk',choices=[dict(index=0,delta=delta,finish_reason=finish)])
        return 'data: '+json.dumps(row,ensure_ascii=False)+'\n\n'
    out=chunk(dict(role='assistant',content=note))+chunk({},'stop')+'data: [DONE]\n\n'
    return web.Response(body=out.encode(),headers=h,content_type='text/event-stream')
