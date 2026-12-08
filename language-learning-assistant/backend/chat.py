import json
import os
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
try:
    from mistralai import Mistral  # mistralai 1.x
except ImportError:
    from mistralai.client import Mistral  # mistralai >= 2

load_dotenv()
DEFAULT_MODEL = "mistral-large-latest"


class MistralChat:
    def __init__(self, model_id: str = DEFAULT_MODEL, api_key: Optional[str] = None):
        """Initialize the Mistral chat client"""
        api_key = api_key or os.getenv("MISTRAL_API_KEY")
        if not api_key:
            raise RuntimeError("MISTRAL_API_KEY is not set (add it to your environment or a .env file)")
        self.mistral_client = Mistral(api_key=api_key)
        self.model_id = model_id

    def _complete(self, messages: List[Dict[str, str]], temperature: float, **kwargs) -> Optional[Any]:
        try:
            return self.mistral_client.chat.complete(
                model=self.model_id,
                messages=messages,
                temperature=temperature,
                **kwargs,
            )
        except Exception as e:
            print(f"Error generating response: {str(e)}")
            return None

    def generate_response(self, message: str, inference_config: Optional[Dict[str, Any]] = None,
                          system: Optional[str] = None) -> Optional[Any]:
        """Generate a response with the Mistral chat completion API"""
        temperature = (inference_config or {}).get("temperature", 0.7)
        messages = [{"role": "system", "content": system}] if system else []
        messages.append({"role": "user", "content": message})
        return self._complete(messages, temperature)

    def generate_text(self, message: str, temperature: float = 0.7, system: Optional[str] = None) -> Optional[str]:
        """Same as generate_response but returns only the text."""
        response = self.generate_response(message, {"temperature": temperature}, system)
        return response.choices[0].message.content if response else None

    def generate_json(self, message: str, temperature: float = 0.2, system: Optional[str] = None) -> Optional[Dict]:
        """Ask the model for a JSON object (Mistral JSON mode) and parse it."""
        messages = [{"role": "system", "content": system}] if system else []
        messages.append({"role": "user", "content": message})
        response = self._complete(messages, temperature, response_format={"type": "json_object"})
        if not response:
            return None
        return parse_json(response.choices[0].message.content)


def parse_json(content: str) -> Optional[Dict]:
    """Parse a JSON object from a model answer, tolerating ```json fences."""
    if not content:
        return None
    text = content.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            data = json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            return None
    return data if isinstance(data, dict) else None


if __name__ == "__main__":
    chat = MistralChat()
    print("Chat initialized. Type '/exit' to end conversation.")
    while True:
        user_input = input("\nYou: ")
        if user_input.lower() == '/exit':
            break
        answer = chat.generate_text(user_input)
        if answer:
            print("Bot:", answer)
