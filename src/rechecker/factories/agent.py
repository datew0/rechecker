from typing import Sequence

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.tools import BaseTool
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel

from rechecker.config.schema import AgentConfig
from rechecker.core.graph.agents.prompts.loader import load_prompt
from rechecker.factories.llm import build_llm


def build_agent(
    config: AgentConfig,
    tools: Sequence[BaseTool],
    middlewares: Sequence[AgentMiddleware],
    prompt: str,
    response_format: type[BaseModel],
) -> CompiledStateGraph:
    return create_agent(
        model=build_llm(config.llm),
        tools=list(tools),
        middleware=list(middlewares),
        system_prompt=load_prompt(prompt),
        response_format=response_format,
    )
