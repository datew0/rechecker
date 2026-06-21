import logging

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import BaseTool, tool
from langgraph.errors import GraphRecursionError

logger = logging.getLogger(__name__)


def make_investigate_code_tool(investigator_agent) -> BaseTool:

    @tool
    def investigate_code(task: str) -> str:
        """Поручить исследователю вопрос, требующий изучения кода. Субагент проведёт ReAct-анализ и вернёт выводы."""
        try:
            res = investigator_agent.invoke(
                {"messages": [HumanMessage(content=task)]},
                config={"recursion_limit": 100},
            )
        except GraphRecursionError:
            logger.warning("investigate_code: субагент достиг лимита шагов, возвращаю частичный результат")
            return "Анализ прерван: превышен лимит шагов. Собранные данные недостаточны для полного вывода."

        rsp = res.get("structured_response")
        if rsp is not None:
            return rsp.findings

        msgs = res.get("messages", [])
        last_ai = next((m for m in reversed(msgs) if isinstance(m, AIMessage)), None)
        if last_ai:
            return last_ai.content

        logger.error("investigate_code: субагент не вернул результат")
        return "Субагент не вернул результат."

    return investigate_code
