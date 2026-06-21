import json
import logging
from threading import Lock

import httpx
from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field, ValidationError

from rechecker.core.graph.agents.tools.schemas import (
    CallSitesResponse,
    EnclosingFunctionResponse,
    SymbolDefinitionsResponse,
    SymbolReferencesResponse,
)

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(30.0, connect=5.0)

_lock = Lock()
_client: httpx.Client | None = None
_prefix = ""


def _configure(base_url: str, api_prefix: str) -> None:
    global _client, _prefix
    with _lock:
        if _client is None:
            _client = httpx.Client(base_url=base_url, timeout=_TIMEOUT)
            _prefix = api_prefix.rstrip("/")


def _client_or_raise() -> httpx.Client:
    if _client is None:
        raise RuntimeError("Клиент Explorer не сконфигурирован")
    return _client


def _url(path: str) -> str:
    return f"{_prefix}/{path.lstrip('/')}"


def _error(message: str) -> str:
    return json.dumps({"error": message}, ensure_ascii=False)


def _http_error(resp: httpx.Response, subject: str) -> str:
    if resp.status_code == 404:
        return _error(f"Файл не найден: {subject}")
    if resp.status_code == 403:
        return _error(f"Доступ запрещён: {subject}")
    if resp.status_code == 400:
        try:
            detail = resp.json().get("detail", resp.text)
        except ValueError:
            detail = resp.text
        return _error(f"Некорректный запрос: {detail}")
    return _error(f"Ошибка сервера ({resp.status_code})")


def _request_json(endpoint: str, params: dict[str, object], subject: str):
    client = _client_or_raise()
    try:
        resp = client.get(_url(endpoint), params=params)
    except httpx.HTTPError as exc:
        logger.warning("Ошибка обращения к %s: %s", endpoint, exc)
        return _error(f"Ошибка: {exc}")

    if not resp.is_success:
        return _http_error(resp, subject)

    try:
        return resp.json()
    except ValueError as exc:
        logger.warning("Ответ %s не является JSON: %s", endpoint, exc)
        return _error(f"Некорректный ответ Explorer: {exc}")


def _validate(model: type[BaseModel], payload: dict | str, endpoint: str) -> BaseModel | str:
    if isinstance(payload, str):
        return payload
    try:
        return model.model_validate(payload)
    except ValidationError as exc:
        logger.warning("Ответ %s не соответствует ожидаемой схеме: %s", endpoint, exc)
        return _error(f"Не удалось разобрать ответ Explorer: {exc}")


class _DefinitionsInput(BaseModel):
    path: str = Field(description="Абсолютный путь к C/C++ исходному файлу")
    symbol: str = Field(
        description="Имя символа в виде fullmatch regex"
    )
    line: int = Field(
        default=0,
        ge=0,
        description="Номер строки с символом, начиная с 1. 0 - поиск совпадений по всему файлу",
    )


def make_find_symbol_definitions_tool(
    base_url: str,
    api_prefix: str = "",
) -> BaseTool:
    _configure(base_url, api_prefix)

    @tool(args_schema=_DefinitionsInput)
    def find_symbol_definitions(path: str, symbol: str, line: int = 0) -> str:
        """Найти определения переменной, типа или функции в указанном файле."""
        payload = _request_json(
            "/definitions",
            {"path": path, "symbol": symbol, "line": line},
            path,
        )
        result = _validate(SymbolDefinitionsResponse, payload, "/definitions")
        if isinstance(result, str):
            return result
        return result.model_dump_json()

    return find_symbol_definitions


class _ReferencesInput(BaseModel):
    path: str = Field(description="Абсолютный путь к C/C++ исходному файлу")
    symbol: str = Field(description="Имя символа в виде fullmatch regex")
    line: int = Field(
        default=0,
        ge=0,
        description="Номер строки с символом, начиная с 1. 0 - поиск совпадений по всему файлу",
    )


@tool(args_schema=_ReferencesInput)
def find_symbol_references(path: str, symbol: str, line: int = 0) -> str:
    """Найти обращения к указанному символу."""
    payload = _request_json(
        "/references",
        {"path": path, "symbol": symbol, "line": line},
        path,
    )
    data = _validate(SymbolReferencesResponse, payload, "/references")
    if isinstance(data, str):
        return data
    return data.model_dump_json()


class _CallSitesInput(BaseModel):
    function: str = Field(
        description="Имя функции в формате regex fullmatch."
    )
    path: str | None = Field(
        default=None,
        description="Опционально: ограничить поиск директорией или файлом",
    )


@tool(args_schema=_CallSitesInput)
def find_call_sites(function: str, path: str | None = None) -> str:
    """Найти вызовы указанной функции."""
    params = {"function": function}
    if path:
        params["path"] = path

    payload = _request_json("/call-sites", params, path or "/")
    data = _validate(CallSitesResponse, payload, "/call-sites")
    if isinstance(data, str):
        return data
    return data.model_dump_json()


class _EnclosingFunctionInput(BaseModel):
    path: str = Field(description="Абсолютный путь к C/C++ исходному файлу")
    line: int = Field(ge=1, description="Номер строки, начиная с 1")


@tool(args_schema=_EnclosingFunctionInput)
def find_enclosing_function(path: str, line: int) -> str:
    """Найти функцию, которой принадлежит указанная строка."""
    payload = _request_json(
        "/enclosing-function",
        {"path": path, "line": line},
        path,
    )
    data = _validate(EnclosingFunctionResponse, payload, "/enclosing-function")
    if isinstance(data, str):
        return data
    return data.model_dump_json()
