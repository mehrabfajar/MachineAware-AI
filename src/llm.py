"""Modular LLM provider boundary and Ollama implementation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import json


class LLMProvider(Protocol):
    def generate(self, prompt: str) -> str: ...


@dataclass
class OllamaError(RuntimeError):
    message: str
    def __str__(self) -> str:
        return self.message


class OllamaProvider:
    def __init__(self, model: str = "qwen2.5:1.5b", base_url: str = "http://127.0.0.1:11434", timeout: float = 600.0, num_predict: int = 512, num_ctx: int = 4096) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.num_predict = num_predict
        self.num_ctx = num_ctx

    def generate(self, prompt: str) -> str:
        body = json.dumps({
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "keep_alive": "30m",
            "options": {
                "temperature": 0.1,
                "num_predict": self.num_predict,
                "num_ctx": self.num_ctx,
            },
        }).encode("utf-8")
        request = Request(f"{self.base_url}/api/generate", data=body, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                status = response.status
                raw = response.read()
        except HTTPError as exc:
            if exc.code == 404:
                raise OllamaError(f"Ollama model '{self.model}' is unavailable. Run: ollama pull {self.model}") from exc
            raise OllamaError(f"Ollama returned an error (HTTP {exc.code}).") from exc
        except TimeoutError as exc:
            raise OllamaError(f"Ollama generation timed out after {self.timeout:g} seconds. The local model may still be loading or generating slowly.") from exc
        except URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise OllamaError(f"Ollama generation timed out after {self.timeout:g} seconds. The local model may still be loading or generating slowly.") from exc
            raise OllamaError("Ollama is unavailable. Start Ollama and confirm it is listening at the configured URL.") from exc
        except OSError as exc:
            raise OllamaError("Ollama is unavailable. Start Ollama and confirm it is listening at the configured URL.") from exc
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise OllamaError(f"Ollama returned an invalid response (HTTP {status}).") from exc
        answer = str(payload.get("response", "")).strip()
        if not answer:
            raise OllamaError("Ollama returned an empty response.")
        return answer
