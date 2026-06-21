import json
import logging

from deepagents.middleware.filesystem import FilesystemMiddleware
from langchain.agents.middleware.todo import TodoListMiddleware
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from rechecker.config.schema import GraphConfig
from rechecker.core.graph.agents.backend import ExplorerHTTPBackend
from rechecker.core.graph.agents.tools.reasoning import do_reasoning, fix_fact
from rechecker.core.graph.agents.tools.subagent import make_investigate_code_tool
from rechecker.core.graph.agents.tools.symbols import (
    find_call_sites,
    find_enclosing_function,
    find_symbol_references,
    make_find_symbol_definitions_tool,
)
from rechecker.core.graph.schemas import (
    AgentState,
    CriticReview,
    InvestigationResult,
    Result,
)
from rechecker.factories.agent import build_agent

logger = logging.getLogger(__name__)

DEFAULT_MAX_CRITIC_ITERATIONS = 2


def _extract_facts(messages: list) -> list[str]:
    facts = []
    for msg in messages:
        if not isinstance(msg, ToolMessage):
            continue
        content = msg.content
        if isinstance(content, str) and content.startswith("FACT:"):
            facts.append(content[5:])
    return facts


def build_graph(
    config: GraphConfig,
    explorer_url: str,
    max_critic_iterations: int = DEFAULT_MAX_CRITIC_ITERATIONS,
) -> CompiledStateGraph:
    backend = ExplorerHTTPBackend(base_url=explorer_url)
    investigator_cfg = config.agents.get("investigator") or config.agents["coordinator"]

    def make_investigator():
        agent = build_agent(
            investigator_cfg,
            [
                make_find_symbol_definitions_tool(explorer_url),
                find_symbol_references,
                find_call_sites,
                find_enclosing_function,
                do_reasoning,
            ],
            [FilesystemMiddleware(backend=backend)],
            "investigator.xml",
            InvestigationResult,
        )
        return make_investigate_code_tool(agent)

    coordinator = build_agent(
        config.agents["coordinator"],
        [do_reasoning, fix_fact, make_investigator()],
        [TodoListMiddleware()],
        "coordinator.xml",
        Result,
    )

    critic = build_agent(
        config.agents["critic"],
        [do_reasoning, make_investigator()],
        [FilesystemMiddleware(backend=backend)],
        "critic.xml",
        CriticReview,
    )

    def coordinator_node(state: AgentState) -> dict:
        messages = [HumanMessage(content=state["report"])]

        facts: list[str] = state.get("facts") or []
        if facts:
            block = "\n".join(f"  - {f}" for f in facts)
            messages.append(HumanMessage(content=f"Факты, установленные ранее:\n{block}"))

        prev = state.get("result")
        if state.get("review") and prev is not None:
            messages.append(HumanMessage(content=(
                f"Твоё предыдущее решение: {prev.decision}\n"
                f"Обоснование: {prev.comment}\n\n"
                "Критик отклонил это решение. Его замечания:\n\n"
                f"{state['review']}\n\n"
                "Проведи дополнительный анализ с учётом замечаний. "
                "Не исследуй уже установленные факты."
            )))

        res = coordinator.invoke({"messages": messages})
        rsp: Result | None = res.get("structured_response")
        if rsp is None:
            logger.error("Координатор не вернул structured_response. Ключи: %s", list(res.keys()))
            return {}

        merged = facts + _extract_facts(res.get("messages", []))
        logger.info("Координатор: %s (фактов: %d)", rsp.decision, len(merged))

        return {
            "result": rsp,
            "facts": merged,
            "review": "",
            "accepted": False,
        }

    def critic_node(state: AgentState) -> dict:
        prev: Result | None = state.get("result")
        if prev is None:
            logger.error("Критик пропущен: нет результата координатора.")
            return {"accepted": True, "review": ""}

        payload = {
            "report": state["report"],
            "preliminary_result": {"decision": prev.decision, "comment": prev.comment},
        }
        res = critic.invoke({"messages": [
            HumanMessage(content=json.dumps(payload, ensure_ascii=False, indent=2))
        ]})

        iteration = state.get("iteration", 0) + 1
        rsp: CriticReview | None = res.get("structured_response")
        if rsp is None:
            logger.error("Критик не вернул structured_response. Ключи: %s", list(res.keys()))
            return {"accepted": True, "review": "", "iteration": iteration}

        logger.info("Критик: accepted=%s | %s", rsp.accepted, rsp.review[:120])
        return {"accepted": rsp.accepted, "review": rsp.review, "iteration": iteration}

    def route_after_critic(state: AgentState) -> str:
        if state.get("accepted"):
            return END
        if state.get("iteration", 0) >= max_critic_iterations:
            logger.warning(
                "Достигнут лимит итераций (%d). Принимаем последнее решение координатора.",
                max_critic_iterations,
            )
            return END
        return "coordinator"

    g = StateGraph(AgentState)
    g.add_node("coordinator", coordinator_node)
    g.add_node("critic", critic_node)
    g.add_edge(START, "coordinator")
    g.add_edge("coordinator", "critic")
    g.add_conditional_edges("critic", route_after_critic)

    return g.compile()
