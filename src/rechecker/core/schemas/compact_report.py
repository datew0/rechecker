from pydantic import BaseModel, Field


class CompactCodeSnippet(BaseModel):
    before: list[str] = Field(default_factory=list)
    line: str = ""
    after: list[str] = Field(default_factory=list)


class CompactTraceStep(BaseModel):
    step: int
    location: str
    code: CompactCodeSnippet
    message: str


class CompactDefect(BaseModel):
    location: str
    message: str


class CompactReport(BaseModel):
    checker: str
    defect: CompactDefect
    trace: list[CompactTraceStep] = Field(default_factory=list)
