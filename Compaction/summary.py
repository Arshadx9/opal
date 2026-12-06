from . import settings
from .tokens import as_dict

SUMMARY_TAG = "<conversation-summary>"

SYSTEM = """You summarize a coding agent's conversation so the agent can keep working.
Do not continue the conversation. Do not answer questions in it. Only write the summary."""

TEMPLATE = """## Goal
## Constraints and preferences
## Progress
### Done
### In progress
### Blocked
## Key decisions
## Next steps
## Critical context"""

SUMMARY_PROMPT = f"""Summarize the conversation below using exactly this structure:

{TEMPLATE}

Keep exact file paths, function names and error messages. Be short.

<conversation>
{{conversation}}
</conversation>"""

UPDATE_PROMPT = f"""Here is the existing summary:

<previous-summary>
{{previous}}
</previous-summary>

Update it with the new messages below. Keep what is still true, change what changed,
move finished work to Done. Use exactly this structure:

{TEMPLATE}

<new-messages>
{{conversation}}
</new-messages>"""


def is_summary(item):
    content = as_dict(item).get("content")
    return isinstance(content, str) and content.startswith(SUMMARY_TAG)


def message_text(content):
    if isinstance(content, str):
        return content

    result = ""
    for part in content:
        result = result + part.get("text", "")
    return result


def serialize(items):
    lines = []
    for item in items:
        item = as_dict(item)
        kind = item.get("type", "message")
        if kind == "message" and item.get("role") == "user":
            lines.append(f"[User]: {message_text(item['content'])}")
        elif kind == "message":
            lines.append(f"[Assistant]: {message_text(item['content'])}")
        elif kind == "function_call":
            lines.append(f"[Tool call]: {item['name']}({item['arguments']})")
        elif kind == "function_call_output":
            output = item["output"]
            if len(output) > settings.TOOL_RESULT_CHARS:
                output = output[:settings.TOOL_RESULT_CHARS] + "\n...[cut]"
            lines.append(f"[Tool result]: {output}")
    return "\n\n".join(lines)


def summarize(client, items, previous=None):
    conversation = serialize(items)
    if previous:
        prompt = UPDATE_PROMPT.format(previous=previous, conversation=conversation)
    else:
        prompt = SUMMARY_PROMPT.format(conversation=conversation)

    response = client.responses.create(
        model=settings.SUMMARY_MODEL,
        instructions=SYSTEM,
        input=prompt,
        max_output_tokens=settings.SUMMARY_MAX_TOKENS,
    )

    if response.status != "completed":
        raise RuntimeError(f"summary failed: status {response.status}")
    if any(item.type == "function_call" for item in response.output):
        raise RuntimeError("summary failed: model tried to call a tool")
    text = response.output_text.strip()
    if not text:
        raise RuntimeError("summary failed: empty text")
    return text


def make_summary_item(text, files_text=""):
    body = (
        f"{SUMMARY_TAG}\n"
        "The earlier part of this conversation was compacted. Here is a summary of it.\n\n"
        f"{text}\n\n{files_text}\n</conversation-summary>"
    )
    return {"role": "user", "content": body}