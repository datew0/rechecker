from rechecker.config.schema import LLMConfig, OpenAIConfig
from langchain_openai import ChatOpenAI

from rechecker.config.settings import settings

def build_llm(config: LLMConfig):
    match config:
        case OpenAIConfig():
            extra_body: dict = {}
            if config.provider_only:
                extra_body["provider"] = {
                    "only": [config.provider_only],
                    "allow_fallbacks": False,
                }
            if config.extra_body:
                extra_body.update(config.extra_body)
            return ChatOpenAI(
                model=config.model,
                temperature=config.temperature,
                base_url=settings.openai_base_url,
                api_key=settings.openai_api_key,
                **({"extra_body": extra_body} if extra_body else {}),
            )
        case _:
            raise ValueError(
                "Неподдерживаемый провайдер"
            )