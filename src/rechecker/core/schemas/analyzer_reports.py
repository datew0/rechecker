from typing import List, Optional
from pydantic import BaseModel


class FileRef(BaseModel):
    id: str
    path: str
    original_path: str


class Range(BaseModel):
    start_line: int
    start_col: int
    end_line: int
    end_col: int


class BugPathEvent(BaseModel):
    file: FileRef
    line: int
    column: int
    message: str
    range: Range


class Report(BaseModel):
    analyzer_result_file_path: str
    file: FileRef
    line: int
    column: int
    message: str
    checker_name: str
    severity: str
    report_hash: str
    analyzer_name: str
    category: str
    type: Optional[str] = None
    review_status: str
    bug_path_events: List[BugPathEvent]


class AnalyzerReports(BaseModel):
    version: int
    reports: List[Report]

    def get(self, report_hash: str) -> Optional[Report]:
        return next((r for r in self.reports if r.report_hash == report_hash), None)