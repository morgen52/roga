from pathlib import Path
from typing import Optional

class OfficeProblem:
    def __init__(
        self, file_path: Path, context: Optional[str], instruction: str
    ) -> None:
        self.file_path = file_path
        self.context = context
        self.instruction = instruction
        self.office_type = self._infer_office_type(file_path)

    def _infer_office_type(self, file_path: Path) -> str:
        if file_path == "":
            return "No Provided File"
        
        suffix = file_path.suffix.lower()
        if suffix in [".xlsx", ".xlsm", ".xlsb", ".xls"]:
            return "excel"
        elif suffix in [".docx", ".doc"]:
            return "word"
        elif suffix in [".pptx", ".ppt"]:
            return "powerpoint"
        else:
            return "unknown"

def load_problem(file_path: Path, context: Optional[str], instruction: str) -> OfficeProblem:
    return OfficeProblem(
        file_path=file_path, context=context, instruction=instruction
    )
