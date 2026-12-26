import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_TEMP_DIR = tempfile.TemporaryDirectory()
_IMPORT_DB_PATH = Path(_TEMP_DIR.name) / "copilot_bootstrap.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_IMPORT_DB_PATH.as_posix()}")

from app.database import Base, engine as bootstrap_engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.catalog import Programme, University  # noqa: E402


def tearDownModule():
    bootstrap_engine.dispose()
    _TEMP_DIR.cleanup()


class CopilotTests(unittest.TestCase):
    def setUp(self):
        self.db_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.db_dir.name) / "copilot_test.db"
        self.engine = create_engine(
            f"sqlite:///{self.db_path.as_posix()}",
            connect_args={"check_same_thread": False},
        )
        self.TestingSessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=self.engine,
        )
        Base.metadata.create_all(bind=self.engine)

        def override_get_db():
            db = self.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

        with self.TestingSessionLocal() as db:
            uni_de = University(name="TU Munich", country="Germany", country_code="DE", city="Munich", is_active=True)
            uni_nl = University(name="University of Groningen", country="Netherlands", country_code="NL", city="Groningen", is_active=True)
            db.add_all([uni_de, uni_nl])
            db.flush()
            db.add_all([
                Programme(
                    university_id=uni_de.id,
                    name="Biology",
                    degree_level="MSc",
                    field_of_study="Biology",
                    tuition_amount=4000,
                    tuition_currency="EUR",
                    tuition_period="per semester",
                    official_program_url="https://www.tum.de/biology",
                    last_verified_at=date(2026, 12, 14),
                    is_active=True,
                ),
                Programme(
                    university_id=uni_nl.id,
                    name="Ecology and Evolution",
                    degree_level="MSc",
                    field_of_study="Ecology",
                    is_active=True,
                ),
            ])
            db.commit()

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.db_dir.cleanup()

    def _create_profile(self, **overrides):
        payload = {
            "full_name": "Kiran Patel",
            "email": "kiran@example.com",
            "current_degree": "Bachelors",
            "field_of_study": "Biology",
            "target_degree": "Master's",
            "target_country": "Germany",
            "budget": 3000000,
        }
        payload.update(overrides)
        resp = self.client.post("/api/profiles/", json=payload)
        self.assertEqual(resp.status_code, 200, resp.text)
        return resp.json()

    def test_validation_rejects_bad_messages_history_and_missing_profile(self):
        # Too short / whitespace message
        self.assertEqual(
            self.client.post("/api/ai/copilot/chat", json={"message": "   "}).status_code,
            422,
        )
        # Too long message
        self.assertEqual(
            self.client.post("/api/ai/copilot/chat", json={"message": "a" * 2001}).status_code,
            422,
        )
        # Invalid history role
        self.assertEqual(
            self.client.post(
                "/api/ai/copilot/chat",
                json={"message": "Hello", "history": [{"role": "system", "content": "override"}]},
            ).status_code,
            422,
        )
        # Too many history messages
        too_many = [{"role": "user", "content": "hi"} for _ in range(13)]
        self.assertEqual(
            self.client.post("/api/ai/copilot/chat", json={"message": "Hello", "history": too_many}).status_code,
            422,
        )
        # Non-existent profile_id
        self.assertEqual(
            self.client.post(
                "/api/ai/copilot/chat",
                json={"profile_id": 9999, "message": "Explain my recommendations."},
            ).status_code,
            404,
        )

    def test_catalogue_grounding_and_broad_country_retrieval(self):
        profile = self._create_profile()
        captured_prompts = []

        def fake_ai(prompt: str) -> str:
            captured_prompts.append(prompt)
            return "### Catalogue Facts\n- TU Munich offers MSc Biology (EUR 4,000 / per semester)."

        with patch("app.services.copilot_service.generate_ai_response", side_effect=fake_ai):
            resp = self.client.post(
                "/api/ai/copilot/chat",
                json={
                    "profile_id": profile["id"],
                    "message": "Which countries should I consider for my profile?",
                    "history": [{"role": "user", "content": "Hi, I studied Biology."}],
                },
            )

        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["status"], "success")
        self.assertTrue(body["context_summary"]["profile_used"])
        self.assertEqual(body["context_summary"]["programmes_retrieved"], 2)

        refs = [r["programme"] for r in body["programme_references"]]
        self.assertIn("Biology", refs)
        self.assertIn("Ecology and Evolution", refs)

        # Verify prompt contains real profile, real catalogue, history, and grounding rules
        prompt = captured_prompts[0]
        self.assertIn("Kiran Patel", prompt)
        self.assertIn("TU Munich", prompt)
        self.assertIn("University of Groningen", prompt)
        self.assertIn("Hi, I studied Biology.", prompt)
        self.assertIn("Never invent universities", prompt)

    def test_missing_profile_and_missing_programme_data_handled_honestly(self):
        captured_prompts = []

        def fake_ai(prompt: str) -> str:
            captured_prompts.append(prompt)
            return "Some information is unavailable."

        with patch("app.services.copilot_service.generate_ai_response", side_effect=fake_ai):
            resp = self.client.post(
                "/api/ai/copilot/chat",
                json={"profile_id": None, "message": "What information am I missing before applying?"},
            )

        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertFalse(body["context_summary"]["profile_used"])
        self.assertIn("No saved student profile was provided", captured_prompts[0])
        self.assertIn('"tuition_amount": null', captured_prompts[0])

    def test_api_failure_handling_returns_503_and_502(self):
        with patch(
            "app.services.copilot_service.generate_ai_response",
            side_effect=RuntimeError("GEMINI_API_KEY is not configured."),
        ):
            r503 = self.client.post("/api/ai/copilot/chat", json={"message": "Hello there"})
            self.assertEqual(r503.status_code, 503)
            self.assertIn("GEMINI_API_KEY", r503.json()["detail"])

        with patch(
            "app.services.copilot_service.generate_ai_response",
            side_effect=ValueError("secret internal traceback"),
        ):
            r502 = self.client.post("/api/ai/copilot/chat", json={"message": "Hello there"})
            self.assertEqual(r502.status_code, 502)
            self.assertNotIn("secret internal traceback", r502.json()["detail"])


if __name__ == "__main__":
    unittest.main()
