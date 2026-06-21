import logging

import httpx
from deepagents.backends.protocol import (
    BackendProtocol,
    EditResult,
    FileData,
    FileDownloadResponse,
    FileInfo,
    FileUploadResponse,
    GlobResult,
    GrepMatch,
    GrepResult,
    LsResult,
    ReadResult,
    WriteResult,
)

logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT = httpx.Timeout(30.0, connect=5.0)
_DOWNLOAD_LIMIT = 10_000


class ExplorerHTTPBackend(BackendProtocol):
    """Бэкенд deepagents поверх HTTP API Explorer (только чтение)."""

    def __init__(
        self,
        base_url: str,
        api_prefix: str = "",
        timeout: httpx.Timeout = _DEFAULT_TIMEOUT,
    ) -> None:
        self._client = httpx.Client(base_url=base_url, timeout=timeout)
        self._prefix = api_prefix.rstrip("/")

    def close(self) -> None:
        self._client.close()

    def _url(self, path: str) -> str:
        return f"{self._prefix}/{path.lstrip('/')}"

    @staticmethod
    def _detail(resp: httpx.Response, fallback: str) -> str:
        try:
            return str(resp.json().get("detail", fallback))
        except ValueError:
            return fallback

    def ls(self, path: str) -> LsResult:
        try:
            resp = self._client.get(self._url("/directories"), params={"path": path})
        except httpx.HTTPError as exc:
            logger.warning("Ошибка обращения к /directories для %s: %s", path, exc)
            return LsResult(error="invalid_path")

        if resp.status_code == 404:
            return LsResult(error="file_not_found")
        if resp.status_code == 403:
            return LsResult(error="permission_denied")
        if not resp.is_success:
            return LsResult(error=self._detail(resp, "invalid_path"))

        data = resp.json()
        prefix = path.rstrip("/")
        entries = [
            FileInfo(
                path=f"{prefix}/{e['name']}",
                is_dir=(e["type"] == "directory"),
            )
            for e in data["entries"]
        ]
        return LsResult(entries=entries)

    def read(self, file_path: str, offset: int = 0, limit: int = 2000) -> ReadResult:
        try:
            resp = self._client.get(
                self._url("/files"),
                params={"path": file_path, "start": offset + 1, "limit": limit},
            )
        except httpx.HTTPError as exc:
            logger.warning("Ошибка обращения к /files для %s: %s", file_path, exc)
            return ReadResult(error="invalid_path")

        if resp.status_code == 404:
            return ReadResult(error="file_not_found")
        if resp.status_code == 403:
            return ReadResult(error="permission_denied")
        if not resp.is_success:
            return ReadResult(error=self._detail(resp, "invalid_path"))

        data = resp.json()
        return ReadResult(
            file_data=FileData(
                content="\n".join(data["content"]),
                encoding="utf-8",
            )
        )

    def grep(
        self,
        pattern: str,
        path: str | None = None,
        glob: str | None = None,
    ) -> GrepResult:
        params = {"pattern": pattern}
        if path is not None:
            params["path"] = path
        if glob is not None:
            params["glob"] = glob

        try:
            resp = self._client.get(self._url("/grep"), params=params)
        except httpx.HTTPError as exc:
            logger.warning("Ошибка обращения к /grep для шаблона %s: %s", pattern, exc)
            return GrepResult(error="invalid_path")

        if resp.status_code == 403:
            return GrepResult(error="permission_denied")
        if not resp.is_success:
            return GrepResult(error=self._detail(resp, "invalid_path"))

        matches = [
            GrepMatch(path=m["path"], line=m["line"], text=m["text"])
            for m in resp.json()["matches"]
        ]
        return GrepResult(matches=matches)

    def glob(self, pattern: str, path: str = "/") -> GlobResult:
        params = {"pattern": pattern}
        if path != "/":
            params["path"] = path

        try:
            resp = self._client.get(self._url("/glob"), params=params)
        except httpx.HTTPError as exc:
            logger.warning("Ошибка обращения к /glob для шаблона %s: %s", pattern, exc)
            return GlobResult(error="invalid_path")

        if resp.status_code == 403:
            return GlobResult(error="permission_denied")
        if not resp.is_success:
            return GlobResult(error=self._detail(resp, "invalid_path"))

        entries = [
            FileInfo(path=e["path"], is_dir=e["is_dir"])
            for e in resp.json()["entries"]
        ]
        return GlobResult(matches=entries)

    def write(self, file_path: str, content: str) -> WriteResult:
        return WriteResult(error="permission_denied")

    def edit(
        self,
        file_path: str,
        old_string: str,
        new_string: str,
        replace_all: bool = False,
    ) -> EditResult:
        return EditResult(error="permission_denied")

    def upload_files(self, files: list[tuple[str, bytes]]) -> list[FileUploadResponse]:
        return [FileUploadResponse(path=p, error="permission_denied") for p, _ in files]

    def download_files(self, paths: list[str]) -> list[FileDownloadResponse]:
        results: list[FileDownloadResponse] = []
        for path in paths:
            result = self.read(path, offset=0, limit=_DOWNLOAD_LIMIT)
            if result.error:
                results.append(FileDownloadResponse(path=path, error=result.error))
            else:
                content_bytes = result.file_data["content"].encode("utf-8")
                results.append(FileDownloadResponse(path=path, content=content_bytes))
        return results
