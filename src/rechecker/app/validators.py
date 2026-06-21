import typer
import re

def validate_hash(value: str) -> str:
    if not re.fullmatch(r"[a-f0-9]{32}", value):
        raise typer.BadParameter("Хеш не соответствует формату MD5")
    return value