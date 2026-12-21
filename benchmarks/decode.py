import json,os,sys,statistics,hashlib,pathlib,urllib.request as u
from time import perf_counter as clock
p=pathlib.Path(__file__).parent
rows=[]
tag='local-'+(sys.argv[1] if len(sys.argv)>1 else 'test')
if not tag[6:].isalnum():raise SystemExit('Use an alphanumeric run label')
port=int(os.environ.get('ENGINE_PORT','8000'))
code='\n'.join(f'  item_{n}: {{size: {7*n}, mode: "offline", retries: {n%5}}},' for n in range(40))
prompts=[
('ru','Подробно объясни почему холодный старт модели дольше прогретого запроса. Приведи 5 примеров для новичка и примеры измерений.'),
('code','Write a robust Python implementation of a log aggregator with file rotation and per-user counting and include edge case tests.'),
('edit','Return this configuration with mode online for the first three entries only. No other edits.\nconst config = {\n'+code+'\n};'),
('long','\n'.join(f'entry {i}: processed {i*7} tasks after {i%11} retries' for i in range(820))+'\nExplain what stands out about the retry counts and write a detailed test plan to verify the processing.')]
def probe(k,prompt,n=256):
    data=dict(model='nemochonk-nano',messages=[dict(role='user',content=prompt)],temperature=0,top_p=1.0,min_p=0.0,reasoning_effort='low',thinking_token_budget=384,max_tokens=n,stream=True,stream_options=dict(include_usage=True),seed=42)
    req=u.Request(f'http://127.0.0.1:{port}/v1/chat/completions',json.dumps(data).encode(),{'Content-Type':'application/json'})
    t=clock();first=None;output=[]
    try:
        with u.urlopen(req,timeout=150) as r:
            for line in r:
                if not line.startswith(b'data: {'):continue
                obj=json.loads(line[6:])
                if obj.get('usage'):usage=obj['usage']
                for c in obj['choices']:
                    for field,part in c['delta'].items():
                        if field in ('reasoning','reasoning_content','content') and part:
                            if first is None:first=clock()
                            output.append(part)
    except u.HTTPError as e:print(e.read()[:500]);raise
    stop=clock();total=usage['completion_tokens']
    ret=dict(test=k,out=total,inp=usage['prompt_tokens'],first=first-t,elapsed=stop-t,decode=stop-first,tps=(total-1)/(stop-first),sha=hashlib.sha256(''.join(output).encode()).hexdigest())
    print(k,total,round(ret['tps'],2),round(ret['first'],3),ret['sha'][:9],flush=True)
    return ret
probe('warmup','Describe a desert garden.',32)
for i in range(int(sys.argv[2]) if len(sys.argv)>2 else 2):
    for j in range(len(prompts)):
        rows.append(probe(*prompts[(j+i)%len(prompts)]))
        (p/(tag+'.json')).write_text(json.dumps(rows,indent=1))
print('total',sum(r['out']-1 for r in rows)/sum(r['decode'] for r in rows),statistics.median(r['tps'] for r in rows))
