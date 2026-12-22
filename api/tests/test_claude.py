"""Claude provider, privacy, failure handling and independent retrieval; no network."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx2
from anthropic import APITimeoutError as ClaudeTimeoutError
from anthropic import AuthenticationError as ClaudeAuthenticationError
from anthropic import BadRequestError as ClaudeBadRequestError

import ai
from problem import ServiceError


class ClaudeIntegrationTests(unittest.TestCase):
    def setUp(self):
        for field, value in (
            ("ai_mode", "live"),
            ("ai_provider", "anthropic"),
            ("anthropic_api_key", "unit-test-placeholder"),
            ("anthropic_model", "claude-haiku-5-5"),
            ("openai_api_key", ""),
            ("embedding_provider", "auto"),
            ("embedding_dimensions", 128),
        ):
            patcher = patch.object(ai.settings, field, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.client = Mock()
        self.client.messages.parse.return_value = SimpleNamespace(
            parsed_output=ai.Answer(answer="Claude answer", sources=["python"]),
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
        )

    def test_claude_uses_structured_output_and_separate_system_prompt(self):
        data = {"question": "Python", "courses": []}
        with patch.object(ai, "anthropic_sdk", return_value=self.client), patch.object(ai, "sdk") as openai_sdk:
            result = ai.model_response(ai.Answer, "catalog.md", data)
        self.assertEqual(result.answer, "Claude answer")
        openai_sdk.assert_not_called()
        args = self.client.messages.parse.call_args.kwargs
        self.assertEqual(args["model"], "claude-haiku-5-5")
        self.assertEqual(args["output_format"], ai.Answer)
        self.assertEqual(args["max_tokens"], 1500)
        self.assertIn("supplied course catalogue", args["system"])
        self.assertEqual(args["messages"], [{"role": "user", "content": ai.json.dumps(data, ensure_ascii=False)}])

    def test_claude_recommendations_only_send_public_course_fields(self):
        course = SimpleNamespace(id="python", title="Python", description="Backend", credits=4, level="beginner")
        db = Mock()
        db.scalars.side_effect = [[], SimpleNamespace(all=lambda: [course])]
        self.client.messages.parse.return_value.parsed_output = ai.Recommendations(
            recommendations=[ai.Recommendation(courseId="python", reason="Fits backend interests")]
        )
        user = SimpleNamespace(student_id=1, email="private@example.test")
        with patch.object(ai, "anthropic_sdk", return_value=self.client):
            result = ai.recommend(db, user, "Backend")
        self.assertEqual(result["provider"], "anthropic")
        self.assertEqual(result["mode"], "live")
        payload = ai.json.loads(self.client.messages.parse.call_args.kwargs["messages"][0]["content"])
        self.assertEqual(set(payload["courses"][0]), {"id", "title", "description", "credits", "level"})
        self.assertNotIn(user.email, str(payload))

    def test_claude_recommendation_business_validation_retries_only_once(self):
        course = SimpleNamespace(id="python", title="Python", description="Backend", credits=4, level="beginner")
        db = Mock()
        db.scalars.side_effect = [[], SimpleNamespace(all=lambda: [course])]
        self.client.messages.parse.return_value.parsed_output = ai.Recommendations(
            recommendations=[ai.Recommendation(courseId="invented", reason="Unknown course")]
        )
        with patch.object(ai, "anthropic_sdk", return_value=self.client), self.assertRaises(ServiceError) as raised:
            ai.recommend(db, SimpleNamespace(student_id=1), "Backend")
        self.assertEqual(raised.exception.code, "AI_BAD_RESPONSE")
        self.assertEqual(self.client.messages.parse.call_count, 2)

    def test_claude_provider_failures_return_503_without_retry(self):
        request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
        failures = [
            ClaudeTimeoutError(request=request),
            ClaudeAuthenticationError("test", response=httpx2.Response(401, request=request), body=None),
            ClaudeBadRequestError("test", response=httpx2.Response(400, request=request), body=None),
        ]
        for failure in failures:
            with self.subTest(error=type(failure).__name__):
                self.client.reset_mock()
                self.client.messages.parse.side_effect = failure
                with (
                    patch.object(ai, "anthropic_sdk", return_value=self.client),
                    self.assertRaises(ServiceError) as raised,
                ):
                    ai.model_response(ai.Answer, "catalog.md", {})
                self.assertEqual(raised.exception.code, "AI_UNAVAILABLE")
                self.client.messages.parse.assert_called_once()

    def test_claude_missing_key_does_not_fall_back_to_mock(self):
        with patch.object(ai.settings, "anthropic_api_key", ""), self.assertRaises(ServiceError) as raised:
            ai.ask(Mock(), "Python")
        self.assertEqual(raised.exception.code, "AI_UNAVAILABLE")

    def test_claude_local_vectors_never_call_openai(self):
        with patch.object(ai, "sdk") as openai_sdk:
            self.assertEqual(ai.vector("питон"), ai.vector("python"))
            self.assertEqual(len(ai.vector("Python")), 128)
            self.assertEqual(ai.embedding_model(), "mock-bow-128")
        openai_sdk.assert_not_called()

    def test_claude_can_use_separate_openai_embeddings_when_explicit(self):
        client = Mock()
        client.embeddings.create.return_value = SimpleNamespace(data=[SimpleNamespace(embedding=[0.5] * 128)])
        with patch.object(ai.settings, "embedding_provider", "openai"), patch.object(ai, "sdk", return_value=client):
            self.assertEqual(ai.vector("Python"), [0.5] * 128)
            self.assertEqual(ai.embedding_model(), ai.settings.openai_embedding_model)
        client.embeddings.create.assert_called_once_with(
            model=ai.settings.openai_embedding_model, input="Python", dimensions=128
        )

    def test_no_rag_matches_does_not_call_claude(self):
        with patch.object(ai, "search", return_value=[]), patch.object(ai, "anthropic_sdk") as claude:
            result = ai.ask(Mock(), "Unrelated question")
        self.assertEqual(result["answer"], "В каталоге нет подходящих курсов")
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["provider"], "anthropic")
        claude.assert_not_called()

    def test_mock_mode_does_not_call_claude_even_with_provider_selected(self):
        with (
            patch.object(ai.settings, "ai_mode", "mock"),
            patch.object(ai, "search", return_value=[{"courseId": "python", "title": "Python", "score": 1.0}]),
            patch.object(ai, "anthropic_sdk") as claude,
        ):
            result = ai.ask(Mock(), "Python")
        self.assertEqual(result["mode"], "mock")
        self.assertEqual(result["provider"], "mock")
        claude.assert_not_called()
