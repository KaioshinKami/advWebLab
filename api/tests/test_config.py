import os
import unittest
from unittest.mock import Mock, patch

from pydantic import ValidationError

from config import Settings


class RequiredKeyTests(unittest.TestCase):
    def config(self, **values):
        return Settings(_env_file=None, database_url="postgresql+psycopg://unused/unused", **values)

    def test_missing_key_fails_even_with_existing_development_key_file(self):
        key_file = Mock()
        key_file.is_file.return_value = True
        key_file.read_text.return_value = "unit-test-persistent-value-long-enough"
        with (
            patch.dict(os.environ, {}, clear=True),
            patch("config.Path", return_value=key_file),
            self.assertRaises(ValidationError),
        ):
            self.config()

    def test_empty_key_fails_even_with_existing_development_key_file(self):
        key_file = Mock()
        key_file.is_file.return_value = True
        key_file.read_text.return_value = "unit-test-persistent-value-long-enough"
        with (
            patch.dict(os.environ, {}, clear=True),
            patch("config.Path", return_value=key_file),
            self.assertRaises(ValidationError),
        ):
            self.config(secret_key="")

    def test_production_rejects_development_generation_mode(self):
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(ValidationError):
            self.config(secret_key="generate", env="production")
