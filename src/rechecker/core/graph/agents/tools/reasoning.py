from langchain_core.tools import tool


@tool
def do_reasoning(thought: str) -> str:
    """Изложить гипотезу, промежуточный вывод или план перед следующим действием."""
    return f"[REASONING]\n{thought}"


@tool
def fix_fact(fact: str) -> str:
    """Зафиксировать установленный факт об исследуемом коде (файл:строка + вывод).
    Факты сохраняются между итерациями — не нужно повторно исследовать то, что уже зафиксировано."""
    return f"FACT:{fact}"
