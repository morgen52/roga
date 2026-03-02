import json
import requests
import time
from typing import Optional
from enum import Enum

class MODEL_TYPE(Enum):
    GPT_O3 = "dev-o3-2025-04-16"
    GPT_41 = "dev-gpt-41-longco-2025-04-14"
    GPT_4o = "dev-gpt-4o-gg"
    GPT_5 = "dev-gpt-5-reasoning"
    CLAUDE_4 = "dev-anthropic-claude-sonnet-4-0"
    # CLAUDE_OPUS = "claude-3-opus-20240229"
    # CLAUDE_SONNET = "claude-3-sonnet-20240229"
    # CLAUDE_HAIKU = "claude-3-haiku-20240307"

    def label(self) -> str:
        return self.name

    def __str__(self) -> str:
        return self.value
    
def get_model_max_tokens(model: MODEL_TYPE) -> Optional[int]:
    if model == MODEL_TYPE.GPT_O3:
        return 32768
    if model == MODEL_TYPE.GPT_41:
        return 32768
    if model == MODEL_TYPE.GPT_4o:
        return 16384
    if model == MODEL_TYPE.GPT_5:
        return 32768
    if model == MODEL_TYPE.CLAUDE_4:
        return 32768
    return None

def get_model_token_limit(model: MODEL_TYPE) -> Optional[int]:
    if model == MODEL_TYPE.GPT_O3:
        return 200000
    if model == MODEL_TYPE.GPT_41:
        return 1280000
    if model == MODEL_TYPE.GPT_4o:
        return 128000
    if model == MODEL_TYPE.GPT_5:
        return 200000
    if model == MODEL_TYPE.CLAUDE_4:
        return 200000
    return None