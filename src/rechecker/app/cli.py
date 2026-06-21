import logging
from pathlib import Path

import typer

from rechecker.config.loader import load_config
from rechecker.core.rechecker import ReChecker, setup_tracing

from .logging import configure_logging
from .validators import validate_hash

logger = logging.getLogger(__name__)

DEFAULT_CONFIG_PATH = Path("config.yml")

app = typer.Typer(
    name="ReChecker",
    help="Ассистент разметки результатов статического анализа",
    no_args_is_help=True,
)


@app.callback()
def app_callback(
    debug: bool = typer.Option(
        False,
        "--debug",
        "-d",
        help="Включить подробный вывод диагностических сообщений",
    ),
) -> None:
    configure_logging(debug=debug)


@app.command()
def review(
    report_hash: str = typer.Option(
        ...,
        "--report-hash",
        "-r",
        callback=validate_hash,
        help="MD5-хеш отчёта",
    ),
    config_path: Path = typer.Option(
        DEFAULT_CONFIG_PATH,
        "--config",
        "-c",
        exists=True,
        dir_okay=False,
        readable=True,
        help="Путь к файлу конфигурации",
    ),
) -> None:
    logger.debug("Хеш отчёта: %s", report_hash)

    cfg = load_config(str(config_path))
    setup_tracing(cfg.rechecker)

    rc = ReChecker(cfg.rechecker)
    result = rc.review(report_hash)

    if result is None:
        raise typer.Exit(code=1)


def main() -> None:
    app()
