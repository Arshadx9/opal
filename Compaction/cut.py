from .tokens import as_dict, estimate_item
from .summary import is_summary

def is_user_message(item):
    return as_dict(item).get("role") == "user" and not is_summary(item)


def is_valid_cut(chat , i):
    if i<= 0 or i > len(chat):
        return False
    if as_dict(chat[i]).get("type") == "function_call_output":
        return False
    if as_dict(chat[i]).get("type") == "reasoning":
        return False 
    return True

def find_cut(chat, keep_tokens):
    total = 0
    i = len(chat) - 1
    while i > 0:
        total = total + estimate_item(chat[i])
        if total >= keep_tokens and is_valid_cut(chat ,i):
            return i 
        i = i - 1
    return None

def find_turn_start(chat ,cut):
    i = cut
    while i >= 0:
        if is_user_message(chat[i]):
            return i 
        i = i - 1
    return None

def split(chat , cut):
    start = find_turn_start(chat ,cut)

    turn_message = None
    if start is not None and start < cut:
        turn_message = chat[start]
    old_part = chat[:cut]
    kept_part = chat[cut:]
    return old_part , kept_part , turn_message