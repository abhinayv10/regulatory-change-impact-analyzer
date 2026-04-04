import ollama
from llm.base import LLMProvider
import yaml

class OllamaProvider(LLMProvider):
    def __init__(self):
        try:
            with open('config.yaml', 'r') as f:
                cfg = yaml.safe_load(f).get('llm', {})
                self.model = cfg.get('model', 'mistral')
                self.temperature = cfg.get('temperature', 0.1)
        except Exception:
            self.model = 'mistral'
            self.temperature = 0.1

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        try:
            response = ollama.chat(
                model=self.model,
                messages=[
                    {'role': 'system', 'content': system_prompt},
                    {'role': 'user', 'content': user_prompt}
                ],
                options={'temperature': self.temperature}
            )
            return response['message']['content']
        except Exception as e:
            raise Exception(f"Ollama generation failed: {e}")
