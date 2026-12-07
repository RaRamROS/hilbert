"""Núcleo aislado del agente instructor de demostraciones matemáticas Hilbert.

Invariante de arquitectura:
Este paquete NO debe importar FastAPI, SQLite ni módulos de `app.*`.
"""

from hilbert_agent.engine import (
    AgentOutputParseError,
    HilbertAgentEngine,
    extract_json_object,
    render_prompt_template,
)
from hilbert_agent.providers import (
    LLMProvider,
    LLMProviderError,
    LLMRequest,
    LLMResponse,
    ProviderConnectionSpec,
    create_provider,
)
from hilbert_agent.schemas import (
    AgentTuningConfig,
    ContextPack,
    HintResponse,
    ProofEvaluation,
    StepFeedback,
)

__all__ = [
    "AgentOutputParseError",
    "AgentTuningConfig",
    "ContextPack",
    "HilbertAgentEngine",
    "HintResponse",
    "LLMProvider",
    "LLMProviderError",
    "LLMRequest",
    "LLMResponse",
    "ProofEvaluation",
    "ProviderConnectionSpec",
    "StepFeedback",
    "create_provider",
    "extract_json_object",
    "render_prompt_template",
]
