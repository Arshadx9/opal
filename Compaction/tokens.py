import json 
from . import settings

CHARS_PER_TOKEN = 4

def as_dict(item):
    if isinstance(item , dict):
        return item
    return item.model_dump(mode="json" , exclude_none = True)