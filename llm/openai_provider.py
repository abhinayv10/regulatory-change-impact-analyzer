from llm.base import LLMProvider

class OpenAIProvider(LLMProvider):
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        # Stub for OpenAI implementation
        raise NotImplementedError("OpenAI provider not fully implemented yet. Use Ollama locally.")
