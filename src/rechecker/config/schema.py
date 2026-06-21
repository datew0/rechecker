from pydantic import BaseModel, HttpUrl, Field
from typing import List, Optional, Union, Literal

class OpenAIConfig(BaseModel):
    provider: Literal["openai"]
    model: str
    temperature: float
    api_key: str | None = None
    provider_only: str | None = None
    extra_body: dict | None = None

LLMConfig = Union[OpenAIConfig]

class AgentConfig(BaseModel):
    llm: LLMConfig = Field(
        discriminator="provider"
    )

class GraphConfig(BaseModel):
    agents: dict[str, AgentConfig]

class ReCheckerConfig(BaseModel):
    project: str
    explorer_url: HttpUrl

    graph: GraphConfig
    enable_phoenix_tracing: bool = Field(default=False)
    phoenix_project_name: str | None = Field(default=None)

class AppConfig(BaseModel):
    rechecker: ReCheckerConfig
