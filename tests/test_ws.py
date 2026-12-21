import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import copy,json,pathlib,time
import t3_workingset as w
text='\n'.join(f'{i}: key=routine status busy batch {i}' if i!=188 else '188: key=turquoise статус отклонён' for i in range(850))
msg=[dict(role='system',content='## T3 Code orchestration'),dict(role='user',content='Read inputs'),dict(role='assistant',tool_calls=[{'id':str(i),'function':{'name':'read','arguments':json.dumps({'path':f'test{i}.txt'})}} for i in range(2)])]+[dict(role='tool',tool_call_id=str(i),content=text) for i in range(2)]+[dict(role='user',content='Где turquoise?')]
b=dict(model='nemochonk-nano',tools=[{'type':'function'}],messages=msg)
base=copy.deepcopy(b)
out,_,stats=w.prepare(b)
assert b==base
assert stats['focused_reads']==1 and stats['saved_chars']>20000 and '188: key=turquoise статус отклонён' in out['messages'][3]['content']
assert out['messages'][4]==msg[4] and out['messages'][3]['role']=='tool'
def changed(model='nemochonk-nano',q='turquoise',level='low',system='## T3 Code orchestration'):
    call=copy.deepcopy(b);call['model']=model;call['reasoning_effort']=level;call['messages'][-1]['content']=q;call['messages'][0]['content']=system
    return w.prepare(call)[0]['messages'][3]['content']
assert changed(q='#full turquoise')==text
assert changed(q='статус')==changed(q='TURQUOISE')
for r in (changed('Qwen4-35B-A3B'),changed(level='high'),changed(system='other client'),changed(q='routine batch'),changed(q='[.*]+ ?*?')):
    assert r==w.excerpt(text)
assert changed(q='test0.txt turquoise')==text
assert w.focused_excerpt(text*30,{'turquoise'})==w.excerpt(text*30)
print('OK',stats)
