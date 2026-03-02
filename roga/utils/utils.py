import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')

import json
import re
from io import StringIO
from typing import Optional
try:
    import tiktoken
except Exception:
    tiktoken = None

from llm.openai_utils import MODEL_TYPE
from .enumeration import *
from .exceptions import *

def clean_format(msg_item) -> dict:
    """
    Clean the format of the message dictionary.
    """

    if isinstance(msg_item, str):
        msg_item = msg_item.replace("@@", "\n")
    elif isinstance(msg_item, list):
        for i in range(len(msg_item)):
            msg_item[i] = clean_format(msg_item[i])
    elif isinstance(msg_item, dict):
        for key, value in msg_item.items():
            msg_item[key] = clean_format(value)

    return msg_item

def parse_json_msg(msg: str):

    # remove ```json and ```
    if msg.startswith("```json"):
        msg = msg[7:]
    if msg.endswith("```"):
        msg = msg[:-3]
    
    # change the string into dictionary
    try:
        msg_dict = eval(msg.strip())
    except Exception as e:
        # If eval fails, try to parse it as JSON
        try:
            msg_dict = json.loads(msg.strip())
        except json.JSONDecodeError as e:
            # If both eval and JSON parsing fail, print an error message
            print(f"Error parsing message: {e}")
            return None
    
    # msg_dict = clean_format(msg_dict)
    return msg_dict

# def parse_tool_chain(gpt_msg: str) -> list:
#     code_content = re.search(r'```python(.*?)```', gpt_msg, re.DOTALL)
#     if code_content:
#         code_content = code_content.group(1).strip()
#     else:
#         code_content = gpt_msg
#     return code_content
    
#     pattern = r'''
#         (?:^|\n)
#         \s*                             
#         (?P<think>                      
#             (?:                         
#                 \#\s*.*?
#                 | \'\'\'.*?\'\'\'      
#                 | """.*?"""            
#             )
#         )?
#         \s*                             
#         (?P<tool>                       
#             [^\n(]*\([^)]*\)                         
#         )
#     '''

#     matches = re.finditer(pattern, code_content, re.VERBOSE | re.DOTALL)

#     result = []
#     for match in matches:
#         think = match.group("think") or ""
#         tool = match.group("tool").strip()
        
#         result.append({
#             "think": think.strip(),
#             "tool": tool
#         })
    
#     return result

def num_tokens_from_messages(msgs: list, model: MODEL_TYPE) -> int:
    """
    Calculates the token cost of a string using character approximation for testing.
    Uses ~3 characters per token as a rough approximation.
    """
    # Simple character-based approximation: ~4 characters per token
    char_count = sum(len(msg.get("content", "")) for msg in msgs)
    token_count = max(1, char_count // 4)  # Ensure at least 1 token for non-empty text
    
    return token_count

# def num_tokens_from_messages(msgs, model: MODEL_TYPE):
#     try:
#         encoding = tiktoken.encoding_for_model(model.value)
#     except:
#         encoding = tiktoken.get_encoding("cl100k_base")

#     return count_tokens_openai_chat_models(msgs, encoding)

# def count_tokens_openai_chat_models(messages, encoding) -> int:
#     num_tokens = 0
#     for message in messages:
#         # message follows <im_start>{role/name}\n{content}<im_end>\n
#         num_tokens += 4
#         for key, value in message.items():
#             num_tokens += len(encoding.encode(value))
#             if key == "name":  # if there's a name, the role is omitted
#                 num_tokens += -1  # role is always 1 token
#     num_tokens += 2  # every reply is primed with <im_start>assistant
#     return num_tokens
