from pathlib import Path
import logging

from explorer_client import Client
from explorer_client.api.default import get_file_files_get
from explorer_client.models.file_content import FileContent

from .schemas.analyzer_reports import AnalyzerReports, Report
from .schemas.compact_report import (
    CompactCodeSnippet,
    CompactDefect,
    CompactReport,
    CompactTraceStep,
)

logger = logging.getLogger(__name__)


class Reporter:
    reports: AnalyzerReports | None = None

    exp_url: str
    project_name: str
    code_context_lines: int = 2

    def __init__(self, exp_url, project_name):
        self.exp_url = exp_url
        self.project_name = project_name

        self.client = Client(base_url = str(self.exp_url))

        reports_content = self._load_file_content(
            f"/usr/src/{self.project_name}/results.json",
        )

        self.reports = AnalyzerReports.model_validate_json(
            "\n".join(reports_content.content)
        )

        logger.debug(
            "Загружены отчеты статического анализатора: %s шт.",
            len(self.reports.reports),
        )

        logger.debug("Reporter инициализирован")

    def _load_file_content(self, path: str, start: int = 1, limit: int | None = None) -> FileContent:

        result = get_file_files_get.sync(
            client=self.client,
            path=path,
            start=start,
            limit=limit
        )

        if not isinstance(result, FileContent):
            raise RuntimeError(f"Не удалось загрузить файл: {path}")

        return result

    @staticmethod
    def _format_location(file_path: str, line: int) -> str:
        return f"{Path(file_path)}:{line}"

    def _build_compact_report(self, report: Report) -> CompactReport:

        def load_code(
            file_path: str,
            line_number: int,
        ) -> CompactCodeSnippet:

            start_line = max(
                1,
                line_number - self.code_context_lines,
            )

            limit = self.code_context_lines * 2 + 1

            file_content = self._load_file_content(
                path=file_path,
                start=start_line,
                limit=limit,
            )

            lines = file_content.content

            local_index = line_number - file_content.start_line

            if local_index < 0 or local_index >= len(lines):
                return CompactCodeSnippet()

            return CompactCodeSnippet(
                before=lines[:local_index],
                line=lines[local_index],
                after=lines[local_index + 1 :],
            )

        defect_path = report.file.original_path or report.file.path

        trace = [
            CompactTraceStep(
                step=index,
                location=self._format_location(
                    event.file.original_path or event.file.path,
                    event.line,
                ),
                code=load_code(
                    event.file.original_path or event.file.path,
                    event.line,
                ),
                message=event.message,
            )
            for index, event in enumerate(
                report.bug_path_events,
                start=1,
            )
        ]

        return CompactReport(
            checker=report.checker_name,
            defect=CompactDefect(
                location=self._format_location(
                    defect_path,
                    report.line,
                ),
                message=report.message,
            ),
            trace=trace,
        )

    def get_compact_report(self, report_hash):
        if self.reports is None:
            logger.error("Отчеты не загружены")
            return None

        report = self.reports.get(report_hash)

        if report is None:
            logger.warning(
                "Отчет с хешем %s не найден",
                report_hash,
            )
            return None

        logger.info("Найден отчет %s", report.report_hash)

        return self._build_compact_report(report)