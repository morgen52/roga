from utils.enumeration import EXEC_CODE

try:
    from colorama import Fore
except Exception:
    class _FallbackFore:
        RED = ''
        GREEN = ''
        YELLOW = ''
        BLUE = ''
        RESET = ''

    Fore = _FallbackFore()


class ColorWrapper:
    def __init__(self, enable_color=True):
        self.RED = Fore.RED if enable_color else ''
        self.GREEN = Fore.GREEN if enable_color else ''
        self.YELLOW = Fore.YELLOW if enable_color else ''
        self.BLUE = Fore.BLUE if enable_color else ''
        self.RESET = Fore.RESET if enable_color else ''


class SandboxResponse:
    def __init__(self, code: EXEC_CODE, msg: str) -> None:
        self.code = code
        self.msg = msg

    def __str__(self) -> str:
        return f"Sandbox Response: {self.code}, {self.msg}"

    def __repr__(self) -> str:
        return self.__str__()
