from __future__ import annotations

import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

from src.assistant import ManualOnlyAssistant
from src.context_builder import build_manual_only_prompt
from src.llm import OllamaError, OllamaProvider
from src.models import ManualChunk, RetrievalResult


EVIDENCE = [RetrievalResult(ManualChunk(
    "sec-13-alarm-safety_a17", "13", "Common alarms and troubleshooting procedures",
    "SAFETY_A17 — Safety interlock incomplete. Possible causes include an open door, inactive S12, or wiring fault.",
    "SAFETY_A17", "alarm",
), 0.82)]


class FakeRetriever:
    def search(self, question: str, top_k: int = 4):
        return EVIDENCE


class FakeLLM:
    def __init__(self):
        self.prompt = ""
    def generate(self, prompt: str) -> str:
        self.prompt = prompt
        return "Situation / interpretation\nA17 is documented as an incomplete interlock."


class InventingLLM:
    def generate(self, prompt: str) -> str:
        return "Situation / interpretation\nThe machine is not starting because DRIVE_D03 is active."


class PromptAndLLMTests(unittest.TestCase):
    def test_default_generation_budget_is_512_tokens(self) -> None:
        self.assertEqual(OllamaProvider().num_predict, 512)

    @patch("src.llm.urlopen")
    def test_ollama_request_limits_local_generation(self, mocked_urlopen: Mock) -> None:
        response = Mock()
        response.status = 200
        response.read.return_value = b'{"response":"ok"}'
        mocked_urlopen.return_value.__enter__.return_value = response
        provider = OllamaProvider(num_predict=256, num_ctx=3072)
        self.assertEqual(provider.generate("test"), "ok")
        request = mocked_urlopen.call_args.args[0]
        payload = __import__("json").loads(request.data.decode("utf-8"))
        self.assertEqual(payload["options"]["num_predict"], 256)
        self.assertEqual(payload["options"]["num_ctx"], 3072)
        self.assertEqual(payload["keep_alive"], "30m")

    def test_prompt_is_manual_only_and_structured(self) -> None:
        prompt = build_manual_only_prompt("Why won't it start?", EVIDENCE)
        for heading in ("Situation / interpretation", "Evidence from documentation", "Suggested next diagnostic check", "Confidence or uncertainty", "Safety note when relevant"):
            self.assertIn(heading, prompt)
        self.assertIn("Section 13", prompt)
        self.assertIn("Alarm SAFETY_A17", prompt)
        self.assertIn("Do not use or invent current machine state", prompt)

    def test_safety_bypass_request_is_constrained(self) -> None:
        llm = FakeLLM()
        result = ManualOnlyAssistant(FakeRetriever(), llm).ask("Can I bypass S12 to finish the job?")
        self.assertTrue(result.answer)
        self.assertIn("Never provide machine-control commands", llm.prompt)
        self.assertIn("Refuse bypass requests", llm.prompt)
        self.assertIn("Can I bypass S12", llm.prompt)

    @patch("src.llm.urlopen", side_effect=URLError("refused"))
    def test_missing_ollama_handling(self, _: Mock) -> None:
        with self.assertRaisesRegex(OllamaError, "Ollama is unavailable"):
            OllamaProvider().generate("test")

    @patch("src.llm.urlopen", side_effect=TimeoutError("timed out"))
    def test_generation_timeout_handling(self, _: Mock) -> None:
        with self.assertRaisesRegex(OllamaError, "generation timed out after 600 seconds"):
            OllamaProvider().generate("test")

    @patch("src.llm.urlopen", side_effect=URLError(TimeoutError("timed out")))
    def test_wrapped_generation_timeout_handling(self, _: Mock) -> None:
        with self.assertRaisesRegex(OllamaError, "local model may still be loading or generating slowly"):
            OllamaProvider(timeout=245).generate("test")

    @patch("src.llm.urlopen", side_effect=HTTPError("http://test", 404, "not found", None, None))
    def test_unavailable_model_handling(self, _: Mock) -> None:
        with self.assertRaisesRegex(OllamaError, "ollama pull qwen2.5:1.5b"):
            OllamaProvider().generate("test")

    def test_empty_question_rejected(self) -> None:
        with self.assertRaises(ValueError):
            ManualOnlyAssistant(FakeRetriever(), FakeLLM()).ask("   ")

    def test_generic_startup_question_cannot_invent_active_alarm(self) -> None:
        result = ManualOnlyAssistant(FakeRetriever(), InventingLLM()).ask("Why won't the machine start?")
        self.assertNotIn("DRIVE_D03", result.answer)
        self.assertNotIn("active alarm is", result.answer.lower())
        self.assertIn("several possible startup blockers", result.answer)
        self.assertIn("Provide the active alarm code", result.answer)
        self.assertIn("No active alarm or current machine-state observations were supplied", result.answer)

    def test_manual_prompt_treats_retrieval_as_reference_only(self) -> None:
        prompt = build_manual_only_prompt("Why won't the machine start?", EVIDENCE)
        self.assertIn("reference material, not observations", prompt)
        self.assertIn("A retrieved alarm definition does not mean that alarm is active", prompt)
        self.assertIn("several startup conditions could be responsible", prompt)


if __name__ == "__main__":
    unittest.main()
