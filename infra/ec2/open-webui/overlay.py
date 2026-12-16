"""Generate read-only overlays from the deployed OpenWebUI v0.11.4 source."""
from pathlib import Path

def edit(file, changes):
    path = Path(file)
    source = path.read_text()
    for old, new in changes:
        if source.count(old) != 1:
            raise ValueError(f"unexpected {file} revision at {old[:60]}")
        source = source.replace(old, new)
    compile(source, file, "exec")
    path.write_text(source)

edit("main.py", [
    ("        initial_title_generation = None", """        from open_webui.bonsai_policy import UI_MODELS, local_title
        chat_title = 'New Chat'
        if (model_id in UI_MODELS and not metadata.get('direct') and message_ids
                and message_ids[0].get('model_id') == model_id):
            if is_new_chat and tasks and tasks.get(TASKS.TITLE_GENERATION):
                chat_title = local_title(user_message)
            tasks = {k: v for k, v in (tasks or {}).items()
                     if k not in (TASKS.TITLE_GENERATION,)}
        initial_title_generation = None"""),
    ("                                'title': 'New Chat',","                                'title': chat_title,"),
    ("                        data={'title': 'New Chat'},","                        data={'title': chat_title},"),
])
edit("middleware.py", [
    ("    if message and 'model' in message:\n        if tasks and messages:", """    from open_webui.bonsai_policy import UI_MODELS, local_aux
    local_metadata = form_data.get('model') in UI_MODELS and not metadata.get('direct')
    if message and 'model' in message:
        if tasks and messages:"""),
    ("                res = await generate_follow_ups(", "                res = local_aux(messages, 'follow_ups') if local_metadata else await generate_follow_ups("),
    ("                    res = await generate_chat_tags(", "                    res = local_aux(messages, 'tags') if local_metadata else await generate_chat_tags("),
    ("    use_builtin_tools = is_note_chat or (", """    from open_webui.bonsai_policy import apply as bonsai_policy
    omit_implicit = bonsai_policy(form_data, metadata, features,
        selected=bool(is_note_chat or tool_ids or files or skill_ids or terminal_id or payload_tools or inlet_filter_tools))
    use_builtin_tools = is_note_chat or (not omit_implicit and""")
])
root = Path.cwd()
mappings = {"main.py":"main.py", "middleware.py":"utils/middleware.py", "bonsai_policy.py":"bonsai_policy.py"}
compose = Path("../compose.yaml").read_text()
anchor = "      - /var/lib/ocs-open-webui:/app/backend/data"
assert compose.count(anchor) == 1
for target in mappings.values():
    # Replace only the three existing read-only bind mounts during upgrades.
    suffix = f":/app/backend/open_webui/{target}:ro"
    previous = [line for line in compose.splitlines() if line.endswith(suffix)]
    if previous:
        if len(previous) != 1 or not previous[0].startswith("      - /opt/ocs-open-webui/"):
            raise ValueError(f"Unexpected mount for {target}")
        compose = compose.replace(previous[0] + "\n", "")
Path("candidate.yaml").write_text(compose.replace(anchor, anchor + "".join(
    f"\n      - {root}/{key}:/app/backend/open_webui/{val}:ro" for key,val in mappings.items())))
