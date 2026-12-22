"""WorkingSet for the low-effort local Mistral T3 profile."""
import re
from . import pack, guard
import logging
READ_REQUEST=re.compile(r'(?i)\b(?:read|inspect|review|open|прочти|прочита\w*|чита\w*|изуч\w*|откро\w*|ознаком\w*)\b')

TEST_REQUEST=re.compile(r'(?is)\b(?:write|add|build|create|implement|expand|напиш\w*|реализу\w*|добав\w*|покро\w*|расшир\w*|состав\w*|созда\w*)\b.{0,150}?\b(?:tests?|specs?|assertions?|тест\w*|проверк\w*)\b')
TEST_RULES="""For test-writing tasks, prove the assertions can detect defects. Select concrete cases that isolate each requirement, including edge cases and values that should stay unchanged. Check expected values independently. Run the real suite and, if feasible, verify representative wrong implementations fail in a temporary copy outside tracked files. Never change the implementation under test or depend on its source text."""
# State-changing commands and final verification have ordering dependencies.
# This is policy for the model; the relay never edits or reorders actual calls.
ORDER = """For a request about one resource, keep every postcondition scoped to that exact resource, including checks for absence or inactivity. Never widen the target set based on a discovery result. No global sweep unless the user explicitly requests one. Run the authoritative confirmation alone, in its own tool call and its own turn. Never batch a final confirmation with a second query, even inside a shell command. Check the returned fields before considering any more tools. If one record answers all requested checks, finish immediately. Respect explicitly requested extra checks."""

def apply(body):
    if body.get('model')!='nemochonk-nano' or body.get('reasoning_effort','low')!='low':return body
    msgs=body['messages']
    s=msgs[0].get('content')
    if not isinstance(s,str) or pack.ws.DISABLED.exists():return body
    user=next((pack.ws.string(m.get('content')) for m in reversed(msgs) if m.get('role')=='user'),'')
    if not user or re.search(r'(?im)^\s*#full\b',user):return body
    rules=ORDER
    if any(READ_REQUEST.search(pack.ws.string(m.get('content'))) for m in msgs if m.get('role')=='user'):
        rules=("Execute all requested reads before acknowledging completion. Use actual tool calls for the named sources, even if you already know the answer. Keep any acknowledgment until all results have arrived.\n"+ORDER)
    if TEST_REQUEST.search(user):
        rules=rules+'\n'+TEST_RULES
    repeat=guard.detect(body,rounds=2)
    if repeat:
        logging.getLogger("packws").info("WS22 loop warning period=%d",repeat)
        rules+="\nLoop warning: the last tool sequence already ran twice with identical inputs and results. Do not repeat it again. Use the evidence you have. For a failing test, inspect its cause and change the implementation before testing again. If work remains, take a different concrete step. Only claim success on verified results."
    result=dict(body,messages=[dict(msgs[0],content=s+'\n\n'+rules),*msgs[1:]])
    # Bound private deliberation, leaving the answer and tool-call budgets unchanged.
    cap=192 if msgs[-1].get('role')=='tool' and not repeat else 384
    old=result.get('thinking_token_budget')
    if isinstance(old,int) and old>cap:result['thinking_token_budget']=cap
    return pack.apply(result)
