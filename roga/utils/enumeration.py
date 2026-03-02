from enum import Enum

class EXEC_CODE(Enum):
    FAIL = -1
    SUCCESS = 0

class ROLE(Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
