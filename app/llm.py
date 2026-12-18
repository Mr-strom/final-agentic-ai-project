"""Swappable LLM provider factory supporting Ollama (local), OpenAI-compatible, and Anthropic."""
from __future__ import annotations

from crewai import LLM as CrewLLM
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

from app.config import get_settings


def get_langchain_llm(temperature: float = 0.1) -> BaseChatModel:
    """Return a LangChain chat model according to LLM_PROVIDER in .env."""
    s = get_settings()
    provider = s.llm_provider.strip().lower()

    if provider == "ollama":
        return ChatOllama(
            model=s.ollama_model,
            base_url=s.ollama_base_url,
            temperature=temperature,
        )
    if provider == "openai":
        if not s.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER=openai")
        return ChatOpenAI(
            model=s.openai_model,
            api_key=s.openai_api_key,
            base_url=s.openai_base_url or None,
            temperature=temperature,
        )
    if provider == "anthropic":
        if not s.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is required when LLM_PROVIDER=anthropic")
        return ChatAnthropic(
            model=s.anthropic_model,
            api_key=s.anthropic_api_key,
            temperature=temperature,
        )
    raise ValueError(f"Unsupported LLM_PROVIDER: {s.llm_provider}")


def get_crewai_llm(temperature: float = 0.1) -> CrewLLM:
    """Return a CrewAI LLM instance (LiteLLM-backed) according to LLM_PROVIDER in .env."""
    s = get_settings()
    provider = s.llm_provider.strip().lower()

    if provider == "ollama":
        return CrewLLM(
            model=f"ollama/{s.ollama_model}",
            base_url=s.ollama_base_url,
            temperature=temperature,
        )
    if provider == "openai":
        if not s.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER=openai")
        return CrewLLM(
            model=f"openai/{s.openai_model}",
            api_key=s.openai_api_key,
            base_url=s.openai_base_url or None,
            temperature=temperature,
        )
    if provider == "anthropic":
        if not s.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is required when LLM_PROVIDER=anthropic")
        return CrewLLM(
            model=f"anthropic/{s.anthropic_model}",
            api_key=s.anthropic_api_key,
            temperature=temperature,
        )
    raise ValueError(f"Unsupported LLM_PROVIDER: {s.llm_provider}")
