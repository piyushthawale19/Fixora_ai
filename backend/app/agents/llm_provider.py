import os
from typing import Any, List, Optional

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langsmith import traceable

from app.core.config import get_settings


def configure_langsmith_env() -> bool:
    """Propagate LangSmith configuration to environment variables for LangChain/LangGraph tracing."""
    settings = get_settings()
    has_key = bool(settings.LANGSMITH_API_KEY and settings.LANGSMITH_API_KEY.strip())
    if settings.LANGSMITH_TRACING and has_key:
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGSMITH_API_KEY"] = settings.LANGSMITH_API_KEY.strip()
        os.environ["LANGCHAIN_API_KEY"] = settings.LANGSMITH_API_KEY.strip()
        os.environ["LANGSMITH_PROJECT"] = settings.LANGSMITH_PROJECT
        os.environ["LANGCHAIN_PROJECT"] = settings.LANGSMITH_PROJECT
        os.environ["LANGSMITH_ENDPOINT"] = settings.LANGSMITH_ENDPOINT
        os.environ["LANGCHAIN_ENDPOINT"] = settings.LANGSMITH_ENDPOINT
        os.environ["LANGSMITH_AGENT_ID"] = settings.LANGSMITH_AGENT_ID
        os.environ["LANGSMITH_AGENT_ENVIRONMENT"] = settings.LANGSMITH_AGENT_ENVIRONMENT
        return True
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    return False


class DeterministicFixoraChatModel(BaseChatModel):
    """
    Deterministic mock LangChain BaseChatModel used when live LLM credentials are unavailable.
    Never pretends a live remote model call occurred.
    """

    model_name: str = "fixora-deterministic-mock-v1"

    @property
    def _llm_type(self) -> str:
        return "fixora-deterministic-mock"

    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        last_content = str(messages[-1].content) if messages else ""
        summary = f"[Deterministic Mock Adapter] Processed: {last_content[:180]}"
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=summary))])


def get_chat_model() -> tuple[BaseChatModel, str]:
    """Return (chat_model, mode_label) based on configuration and available credentials."""
    settings = get_settings()
    provider = (settings.LLM_PROVIDER or "mock").lower()

    if provider == "openai" and settings.OPENAI_API_KEY:
        try:
            from langchain_openai import ChatOpenAI  # type: ignore

            return (
                ChatOpenAI(
                    model=settings.OPENAI_MODEL,
                    api_key=settings.OPENAI_API_KEY,
                    temperature=0,
                ),
                f"openai:{settings.OPENAI_MODEL}",
            )
        except Exception:
            pass

    if provider == "ollama":
        try:
            from langchain_ollama import ChatOllama  # type: ignore

            return (
                ChatOllama(
                    model=settings.OLLAMA_MODEL,
                    base_url=settings.OLLAMA_BASE_URL,
                    temperature=0,
                ),
                f"ollama:{settings.OLLAMA_MODEL}",
            )
        except Exception:
            pass

    return DeterministicFixoraChatModel(), "mock:deterministic"


def get_trace_decorator(name: str, tags: Optional[List[str]] = None):
    configure_langsmith_env()
    return traceable(name=name, tags=tags or [])

