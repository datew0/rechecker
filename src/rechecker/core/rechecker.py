import json
import logging

from openinference.semconv.trace import SpanAttributes
from opentelemetry import trace
from opentelemetry.trace import StatusCode

from rechecker.config.schema import ReCheckerConfig
from rechecker.core.reporter import Reporter
from rechecker.factories.graph import build_graph

from .graph.schemas import Result

logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)


def setup_tracing(config: ReCheckerConfig) -> None:
    if not config.enable_phoenix_tracing:
        return
    try:
        from phoenix.otel import register
        from openinference.instrumentation.langchain import LangChainInstrumentor
    except ImportError as exc:
        logger.warning("Зависимости Phoenix не установлены: %s", exc)
        return

    register(
        project_name=config.phoenix_project_name or "ReChecker",
        endpoint="http://127.0.0.1:6006/v1/traces",
        batch=True,
        verbose=False,
    )
    LangChainInstrumentor().instrument()
    logger.info("Phoenix трассировка включена")


class ReChecker:

    def __init__(self, config: ReCheckerConfig) -> None:
        self.config = config
        explorer_url = str(config.explorer_url)
        self.reporter = Reporter(explorer_url, config.project)
        self.graph = build_graph(config.graph, explorer_url)
        logger.info("ReChecker инициализирован")

    def review(self, report_hash: str) -> Result | None:
        cr = self.reporter.get_compact_report(report_hash)
        if cr is None:
            logger.warning("Отчёт %s не найден", report_hash)
            return None

        logger.info(
            "Отчёт: %s | %s | трасса: %d шагов | %s",
            report_hash, cr.defect.location, len(cr.trace), cr.defect.message,
        )

        with tracer.start_as_current_span(f"{cr.checker} @ {cr.defect.location}") as span:
            span.set_attribute(SpanAttributes.OPENINFERENCE_SPAN_KIND, "AGENT")
            span.set_attribute("report.hash", report_hash)
            span.set_attribute("defect.checker", cr.checker)
            span.set_attribute("defect.location", cr.defect.location)
            span.set_attribute("defect.message", cr.defect.message)
            span.set_attribute("defect.trace_length", len(cr.trace))
            span.set_attribute(
                SpanAttributes.INPUT_VALUE,
                f"{cr.checker} | {cr.defect.location}\n{cr.defect.message}",
            )

            state = self.graph.invoke({
                "report_hash": report_hash,
                "report": json.dumps(cr.model_dump(), ensure_ascii=False, indent=2),
            })

            result = state.get("result")
            iterations = state.get("iteration", 0)

            if result is None:
                logger.error("Агент не вернул результат для отчёта %s", report_hash)
                span.set_status(StatusCode.ERROR, "Агент не вернул результат")
                return None

            span.set_attribute("result.decision", result.decision)
            span.set_attribute("result.iterations", iterations)
            span.set_attribute("result.comment", result.comment)
            span.set_attribute(
                SpanAttributes.OUTPUT_VALUE,
                f"{result.decision}\n{result.comment}",
            )
            span.set_status(StatusCode.OK)

        logger.info(
            "decision=%s iters=%d %s — %s",
            result.decision, iterations, cr.defect.location, result.comment,
        )
        return result
