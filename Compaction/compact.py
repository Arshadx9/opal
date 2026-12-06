from . import settings
from .cut import find_cut, split
from .summary import summarize, make_summary_item, is_summary
from .tokens import as_dict, estimate_items


def compact(client, chat, previous=None):
    cut = find_cut(chat, settings.KEEP_RECENT_TOKENS)
    if cut is None:
        return None

    old, kept, turn_message = split(chat, cut)

    real_old = []
    for item in old:
        if not is_summary(item):
            real_old.append(item)
    old = real_old

    if len(old) == 0:
        return None

    previous_summary = None
    if previous:
        previous_summary = previous["summary"]

    text = summarize(client, old, previous_summary)

    new_chat = []
    new_chat.append(make_summary_item(text))
    if turn_message is not None:
        new_chat.append(turn_message)
    new_chat = new_chat + kept

    turn_message_dict = None
    if turn_message is not None:
        turn_message_dict = as_dict(turn_message)

    record = {
        "summary": text,
        "turn_message": turn_message_dict,
        "keep_last": len(kept),
        "tokens_before": estimate_items(chat),
        "tokens_after": estimate_items(new_chat),
    }
    return new_chat, record