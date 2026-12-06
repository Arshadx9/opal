import json 
from . import settings

CHARS_PER_TOKEN = 4

def as_dict(item):
    if isinstance(item , dict):
        return item
    return item.model_dump(mode="json" , exclude_none = True)


def estimate_item(item):
    return len(json.dumps(as_dict(item))) // CHARS_PER_TOKEN + 1 

def estimate_items(items):
    return sum(estimate_item(item) for item in items)

def context_size(chat , last_tokens , last_len):
    if last_tokens is None:
        return estimate_items(chat)
    return last_tokens + estimate_items(chat[last_len: ])

def should_compact(size):
    return settings.ENABLED and size > settings.CONTEXT_WINDOW - settings.RESERVE_TOKENS