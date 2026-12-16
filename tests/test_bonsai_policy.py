import importlib.util
from pathlib import Path

path = Path(__file__).resolve().parents[1]/"infra/ec2/open-webui/bonsai_policy.py"
spec = importlib.util.spec_from_file_location("bonsai_policy",path)
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)

def run(text, features=None, selected=False, **kw):
    body = {"model":policy.MODEL,"messages":[{"role":"user","content":text}],**kw}
    omit = policy.apply(body, {"session_id":"test"}, features or {},selected)
    return omit, body.get("chat_template_kwargs",{}).get("enable_thinking")

def test_ordinary_chat():
    assert run("write me a haiku about a cat", {"memory":True})==(True,False)
    assert run("What is a black hole?")==(True,None)
    assert run("write me a haiku",chat_template_kwargs={"enable_thinking":True})==(True,True)
    assert run("write me a haiku",reasoning_effort="medium")==(True,None)
    assert policy.local_title({"content":"hi  \nthere"})=="hi there"

def test_explicit_tools_and_other_models():
    for kw in ({"model":"qwen3.8:27b"},{"features":{"web_search":True}},{"selected":True},
               {"tools":[{"type":"function"}]},{"files":["x"]}):
        assert run("tell me a joke",**kw)==(False,None)
    for text in ("search the web", "remember my name", "write a Python function",
                 "make an image", "debug this code", "write a haiku using my notes"):
        assert run(text)==(False,None)
    assert not policy.apply({"model":policy.MODEL}, {}, {})

def test_local_metadata():
    import json
    messages=[{'role':'user','content':'write me a haiku about a cat'}]
    for kind in ('tags','follow_ups'):
        payload=policy.local_aux(messages,kind)
        items=json.loads(payload['choices'][0]['message']['content'])[kind]
        assert items and all(isinstance(item,str) and item for item in items)
    assert policy.local_title({'content':['image']})=='New Chat'
    assert len(policy.local_title({'content':'x'*128}))==72

def test_preserve_tools_and_reasoning():
    history=[{'role':'tool','content':'ok'},{'role':'user','content':'hi'}]
    assert run('hi',messages=history)==(False,None)
    assert run('hello',features={'thinking':True})==(True,None)
    assert run('translate the attached file')==(False,None)
    assert run('write a poem',tool_choice='auto')==(False,None)
    assert run('write a haiku',chat_template_kwargs={'enable_thinking':False})==(True,False)

def test_qwen4_scoping():
    assert run("write me a haiku", model=policy.QWEN4)==(True,False)
    assert run("say hello", model=policy.QWEN4,chat_template_kwargs={"reasoning_effort":"high"})==(True,None)
    assert run("tell me a joke", model=policy.QWEN4,reasoning_effort="low")==(True,None)
    assert run("What is inertia?", model=policy.QWEN4)==(True,None)
    for text in ["patch my API", "look up weather", "write SQL", "compile tests", "debug code"]:
        assert run(text, model=policy.QWEN4)==(False,None)
    for kw in [{"selected":True},{"features":{"web_search":True}},{"files":["f"]},
               {"response_format":{"type":"json_object"}},{"tools":[{}]},{"tool_choice":"required"}]:
        assert run("write me a haiku", model=policy.QWEN4,**kw)==(False,None)
    for meta in [{},{"session_id":"test","direct":True},{"session_id":"test","terminal_id":"term"}]:
        body={"model":policy.QWEN4,"messages":[{"role":"user","content":"hi"}]}
        assert not policy.apply(body,meta,{})
        assert "chat_template_kwargs" not in body
