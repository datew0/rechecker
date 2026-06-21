from pydantic import BaseModel, Field


class SymbolDefinition(BaseModel):
    name: str
    kind: str
    file: str
    start_line: int
    end_line: int
    code_snippet: list[str] = Field(default_factory=list)
    truncated: bool = False


class SymbolDefinitionsResponse(BaseModel):
    symbol: str
    matches: list[SymbolDefinition] = Field(default_factory=list)


class SymbolReference(BaseModel):
    name: str
    kind: str
    file: str
    line: int
    column: int
    code_line: str


class SymbolReferencesResponse(BaseModel):
    symbol: str
    truncated: bool = False
    references: list[SymbolReference] = Field(default_factory=list)


class GrepMatch(BaseModel):
    path: str
    line: int
    text: str


class GrepResponse(BaseModel):
    matches: list[GrepMatch] = Field(default_factory=list)


class FileContent(BaseModel):
    path: str
    start_line: int
    end_line: int
    total_lines: int
    content: list[str] = Field(default_factory=list)


class CallSite(BaseModel):
    function: str
    file: str
    line: int
    column: int
    code_line: str
    caller: str | None = None


class CallSitesResponse(BaseModel):
    function: str
    truncated: bool = False
    call_sites: list[CallSite] = Field(default_factory=list)


class EnclosingFunction(BaseModel):
    name: str
    signature: str
    kind: str
    file: str
    start_line: int
    end_line: int


class EnclosingFunctionResponse(BaseModel):
    file: str
    line: int
    function: EnclosingFunction | None = None
