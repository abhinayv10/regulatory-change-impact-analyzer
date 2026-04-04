from llm.base import LLMProvider

class AnthropicProvider(LLMProvider):
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        # Stub for Anthropic implementation
        raise NotImplementedError("Anthropic provider not fully implemented yet. Use Ollama locally.")
