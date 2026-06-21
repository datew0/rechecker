from typing import TypedDict, Literal
from pydantic import BaseModel


class Result(BaseModel):
    decision: Literal["FP", "TP"]
    comment: str


class CriticReview(BaseModel):
    accepted: bool
    review: str


class InvestigationResult(BaseModel):
    findings: str


class AgentState(TypedDict, total=False):
    report_hash: str
    report: str
    result: Result | None
    accepted: bool
    review: str
    iteration: int
    facts: list[str]
