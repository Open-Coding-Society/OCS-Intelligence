"""OpenWebUI policy for the two internal aliases. Preserve explicit capabilities."""
import re

MODEL = 'bonsai2.5:27b'
QWEN4 = 'qwen4:35b-a3b'
UI_MODELS = frozenset((MODEL, QWEN4))
TOOLS = re.compile(r'\b(search|find|look up|browse|web|latest|today|current|weather|news|time|date|'
                   r'remember|forget|memor(?:y|ies)|saved|my name|note[s]?|tool[s]?|calendar|'
                   r'fetch|download|upload|file[s]?|attachment|image|picture|draw|run|execute|'
                   r'terminal|shell|repo|github|skill[s]?|knowledge|source[s]?|cite|link[s]?|'
                   r'email|schedule|remind|history|previous|past chat|you know about me)\b|https?://', re.I)
SIMPLE = re.compile(r'^(?:(?:please|can you|could you|would you)\s+)*'
                    r'(?:(?:hi|hey|hello|thanks|good (?:morning|evening))[\W]*$|'
                    r'(?:write|make|give|tell|compose|create|generate)(?: me)? (?:a |an |one |short |funny |quick )*'
                    r'(?:haiku|poem|joke|limerick|greeting|pun|slogan|riddle|story)\b|'
                    r'(?:translate|rephrase|rewrite|correct the spelling|say|repeat|reply with)\b)', re.I)
COMPLEX = re.compile(r'\b(code|function|implement|solve|reason\w*|think\w*|step by step|'
                     r'prove|math|explain|analy[sz]e|debug|calculate|algorithm|python|javascript)\b|[{};\x60]', re.I)

def local_title(user_message):
    text = (user_message or {}).get('content', '')
    if not isinstance(text, str):
        return 'New Chat'
    return ' '.join(text.split())[:72] or 'New Chat'

def apply(body, meta, features, selected=False):
    """Return True to omit implicit schemas. Called after permissions and inlet filters."""
    if (body.get('model') not in UI_MODELS or not meta.get('session_id') or meta.get('direct')
            or selected or body.get('tools') or body.get('tool_choice') or body.get('files')
            or any(meta.get(k) for k in ('files','tool_ids','tool_servers','terminal_id','automation_id','folder_id'))
            or any(v for k, v in features.items() if k not in ('memory','thinking','reasoning'))):
        return False
    history = body.get('messages') or []
    if not history or history[-1].get('role') != 'user':
        return False
    text = history[-1].get('content')
    if not isinstance(text, str) or not text.strip() or len(text)>1000 or TOOLS.search(text):
        return False
    if body['model'] == QWEN4 and (
        any(body.get(k) for k in ('functions', 'function_call', 'response_format', 'tool_ids', 'tool_servers'))
        or re.search(r'\b(?:coding|program|compile|patch|git|diff|tests?|sql|api|script|class|rust|typescript|java|css|html|logs?|refactor|project|workspace)\b', text, re.I)
        or any(isinstance(m.get('content'), list) for m in history)
    ):
        return False
    if any(m.get('role')=='tool' or m.get('tool_calls') for m in history):
        return False
    simple = bool(SIMPLE.search(text.strip())) and len(text)<=240 and not COMPLEX.search(text)
    if not simple and (len([m for m in history if m.get('role')=='user'])>1 or COMPLEX.search(text)):
        return False
    if (simple and not features.get('thinking') and not features.get('reasoning')
            and not any(k in body for k in ('reasoning_effort','reasoning','enable_thinking','thinking'))):
        opts = body.get('chat_template_kwargs') or {}
        if body['model'] == QWEN4 and (not isinstance(opts, dict) or 'reasoning_effort' in opts):
            return True
        if isinstance(opts, dict) and 'enable_thinking' not in opts:
            body['chat_template_kwargs'] = dict(opts, enable_thinking=False)
    return True

def local_aux(messages, key):
    """Small, deterministic suggestions for enabled tasks. No network or history storage."""
    import json
    text = next((m.get('content','') for m in reversed(messages) if m.get('role')=='user'),'')
    text = text if isinstance(text,str) else ''
    if re.search(r'\b(haiku|poem|lim[e]?rick|story|lyrics|poetry)\b',text,re.I):
        tag, ideas = 'Writing', ['Try a different mood.', 'Can you explain the imagery?']
    elif COMPLEX.search(text):
        tag, ideas = 'Technical', ['Show a concrete example.', 'What edge cases should I check?']
    elif re.search(r'\b(translate|rewrite|rephrase|grammar)\b',text,re.I):
        tag, ideas = 'Language', ['Make it more conversational.', 'Give me a more formal version.']
    else:
        tag, ideas = 'General', ['Give me a short summary.', 'Can you give another example?']
    payload = {key: [tag] if key=='tags' else ideas}
    return {'choices':[{'message':{'content':json.dumps(payload)}}]}
