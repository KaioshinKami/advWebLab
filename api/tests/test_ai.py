"""Live-mode decisions with a fake SDK: no network, keys or paid requests."""

import hashlib
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from openai import APITimeoutError, InternalServerError

import ai
from problem import ServiceError


class AIRegressionTests(unittest.TestCase):
    def setUp(self):
        for field, value in (
            ("ai_mode", "live"),
            ("ai_provider", "openai"),
            ("embedding_provider", "auto"),
            ("openai_api_key", "unit-test-placeholder"),
            ("embedding_dimensions", 128),
        ):
            patcher = patch.object(ai.settings, field, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.course = SimpleNamespace(
            id="unit-course", title="Unit Course", description="Python backend", credits=4, level="beginner"
        )
        self.hit = {"courseId": self.course.id, "title": self.course.title, "score": 0.8}
        self.db = Mock()
        self.db.scalars.return_value.all.return_value = [self.course]

    def parsed(self, value):
        return SimpleNamespace(output_parsed=value, usage=SimpleNamespace(total_tokens=4))

    def embedding(self, dimensions):
        content = f"{self.course.title}\n{self.course.description}\n{self.course.level}"
        return SimpleNamespace(
            model=ai.embedding_model(),
            content_hash=hashlib.sha256(content.encode()).hexdigest(),
            embedding=[1.0] * dimensions,
        )

    def test_reindex_refreshes_changed_live_dimensions(self):
        self.db.execute.return_value.all.return_value = [(self.course, self.embedding(64))]
        with patch.object(ai, "update_embedding") as update:
            self.assertEqual(ai.reindex(self.db), 1)
            update.assert_called_once_with(self.db, self.course)

    def test_reindex_preserves_current_embedding(self):
        self.db.execute.return_value.all.return_value = [(self.course, self.embedding(128))]
        with patch.object(ai, "update_embedding") as update:
            self.assertEqual(ai.reindex(self.db), 0)
            update.assert_not_called()

    def test_rag_discards_invented_sources_and_duplicates(self):
        client = Mock()
        client.responses.parse.return_value = self.parsed(
            ai.Answer(answer="Catalog answer", sources=[self.course.id, "invented-course", self.course.id])
        )
        with patch.object(ai, "sdk", return_value=client), patch.object(ai, "search", return_value=[self.hit]):
            self.assertEqual(
                ai.ask(self.db, "Python"),
                {"answer": "Catalog answer", "sources": [self.hit], **ai.response_info()},
            )
        client.responses.parse.assert_called_once()

    def test_rag_all_invented_sources_are_removed(self):
        client = Mock()
        client.responses.parse.return_value = self.parsed(
            ai.Answer(answer="Catalog answer", sources=["invented-course"])
        )
        with patch.object(ai, "sdk", return_value=client), patch.object(ai, "search", return_value=[self.hit]):
            self.assertEqual(ai.ask(self.db, "Python")["sources"], [])

    def test_recommendation_invalid_ids_share_one_retry_budget(self):
        self.db.scalars.side_effect = [[], SimpleNamespace(all=lambda: [self.course])]
        client = Mock()
        client.responses.parse.return_value = self.parsed(
            ai.Recommendations(recommendations=[ai.Recommendation(courseId="invented-course", reason="Invalid ID")])
        )
        with patch.object(ai, "sdk", return_value=client), self.assertRaises(ServiceError) as raised:
            ai.recommend(self.db, SimpleNamespace(student_id=1), "Python")
        self.assertEqual(raised.exception.code, "AI_BAD_RESPONSE")
        self.assertEqual(client.responses.parse.call_count, 2)

    def test_provider_server_error_returns_503_without_retry(self):
        request = httpx.Request("POST", "https://provider.invalid/responses")
        client = Mock()
        client.responses.parse.side_effect = InternalServerError(
            "test failure", response=httpx.Response(503, request=request), body=None
        )
        with patch.object(ai, "sdk", return_value=client), self.assertRaises(ServiceError) as raised:
            ai.model_response(ai.Answer, "catalog.md", {})
        self.assertEqual(raised.exception.code, "AI_UNAVAILABLE")
        client.responses.parse.assert_called_once()

    def test_provider_timeout_returns_503_without_retry(self):
        client = Mock()
        client.responses.parse.side_effect = APITimeoutError(
            request=httpx.Request("POST", "https://provider.invalid/responses")
        )
        with patch.object(ai, "sdk", return_value=client), self.assertRaises(ServiceError) as raised:
            ai.model_response(ai.Answer, "catalog.md", {})
        self.assertEqual(raised.exception.code, "AI_UNAVAILABLE")
        client.responses.parse.assert_called_once()
