import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_TEMP_DIR = tempfile.TemporaryDirectory()
_IMPORT_DB_PATH = Path(_TEMP_DIR.name) / "rec_bootstrap.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_IMPORT_DB_PATH.as_posix()}")

from app.database import Base, engine as bootstrap_engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.catalog import Programme, University  # noqa: E402


def tearDownModule():
    bootstrap_engine.dispose()
    _TEMP_DIR.cleanup()


class RecommendationEngineTests(unittest.TestCase):
    def setUp(self):
        self.db_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.db_dir.name) / "rec_test.db"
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

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.db_dir.cleanup()

    def _create_profile(self, **overrides):
        payload = {
            "full_name": "Priya Nair",
            "email": "priya@example.com",
            "current_degree": "Bachelors",
            "field_of_study": "Biology",
            "graduation_year": 2026,
            "cgpa": 8.4,
            "target_degree": "Master's",
            "target_country": "Germany",
            "budget": 3000000,
            "english_test": "IELTS",
            "english_score": "7.5",
        }
        payload.update(overrides)
        resp = self.client.post("/api/profiles/", json=payload)
        self.assertEqual(resp.status_code, 200, resp.text)
        return resp.json()

    def test_related_and_unrelated_disciplines(self):
        with self.TestingSessionLocal() as db:
            uni = University(name="TU Munich", country="Germany", country_code="DE", city="Munich", is_active=True)
            db.add(uni)
            db.flush()

            db.add_all([
                Programme(
                    university_id=uni.id,
                    name="Biology",
                    degree_level="MSc",
                    field_of_study="Biology",
                    tuition_amount=4000,
                    tuition_currency="EUR",
                    tuition_period="per semester",
                    last_verified_at=date(2026, 12, 14),
                    official_program_url="https://www.tum.de/biology",
                    is_active=True,
                ),
                Programme(
                    university_id=uni.id,
                    name="Ecology and Conservation",
                    degree_level="MSc",
                    field_of_study="Ecology and Conservation",
                    is_active=True,
                ),
                Programme(
                    university_id=uni.id,
                    name="Computer Science",
                    degree_level="MSc",
                    field_of_study="Computer Science",
                    is_active=True,
                ),
            ])
            db.commit()

        profile = self._create_profile(field_of_study="Biology", target_country="Germany")
        resp = self.client.get(f"/api/recommendations/{profile['id']}")
        self.assertEqual(resp.status_code, 200, resp.text)
        recs = resp.json()["recommendations"]

        names = [r["programme"] for r in recs]
        self.assertEqual(names, ["Biology", "Ecology and Conservation"])
        self.assertEqual(recs[0]["programme_relevance"]["match_type"], "direct_match")
        self.assertEqual(recs[1]["programme_relevance"]["match_type"], "related_discipline")
        self.assertGreater(recs[0]["programme_relevance"]["score"], recs[1]["programme_relevance"]["score"])

    def test_missing_gpa_tuition_and_incompatible_currency(self):
        with self.TestingSessionLocal() as db:
            uni = University(name="University of Groningen", country="Netherlands", country_code="NL", is_active=True)
            db.add(uni)
            db.flush()

            db.add_all([
                Programme(
                    university_id=uni.id,
                    name="Biology",
                    degree_level="MSc",
                    field_of_study="Biology",
                    tuition_amount=24900,
                    tuition_currency="EUR",
                    tuition_period="per academic year",
                    is_active=True,
                ),
                Programme(
                    university_id=uni.id,
                    name="Marine Biology",
                    degree_level="MSc",
                    field_of_study="Marine Biology",
                    is_active=True,
                ),
            ])
            db.commit()

        profile = self._create_profile(field_of_study="Biology", target_country="Netherlands", budget=3000000)
        resp = self.client.get(f"/api/recommendations/{profile['id']}")
        self.assertEqual(resp.status_code, 200)
        by_name = {r["programme"]: r for r in resp.json()["recommendations"]}

        bio = by_name["Biology"]
        # Insufficient overall coverage -> null (never misleading number)
        self.assertIsNone(bio["overall_fit_score"])
        self.assertEqual(bio["score_coverage"], 65)
        # Academic fit is not scored without GPA scales / minimum GPA
        self.assertIsNone(bio["academic_fit_score"])
        self.assertEqual(bio["academic_eligibility_evidence"]["status"], "minimum_gpa_unavailable")
        # Incompatible currency INR vs EUR is NOT compared
        self.assertFalse(bio["financial_comparison_available"])
        self.assertEqual(bio["financial_suitability"]["status"], "currency_mismatch_not_compared")

        marine = by_name["Marine Biology"]
        self.assertFalse(marine["financial_comparison_available"])
        self.assertEqual(marine["financial_suitability"]["status"], "tuition_unavailable")
        self.assertIn("Tuition fee and currency", marine["missing_information"])

    def test_missing_student_profile_fields(self):
        with self.TestingSessionLocal() as db:
            uni = University(name="University of Helsinki", country="Finland", country_code="FI", is_active=True)
            db.add(uni)
            db.flush()
            db.add(Programme(
                university_id=uni.id,
                name="Ecology",
                degree_level="MSc",
                field_of_study="Ecology",
                minimum_gpa=3.0,
                tuition_amount=15000,
                tuition_currency="EUR",
                tuition_period="per academic year",
                is_active=True,
            ))
            db.commit()

        profile = self._create_profile(
            email="minimal@example.com",
            field_of_study=None,
            target_degree=None,
            target_country=None,
            cgpa=None,
            budget=None,
        )
        resp = self.client.get(f"/api/recommendations/{profile['id']}")
        self.assertEqual(resp.status_code, 200, resp.text)
        rec = resp.json()["recommendations"][0]

        self.assertIsNone(rec["overall_fit_score"])
        self.assertIsNone(rec["programme_relevance"]["score"])
        self.assertEqual(rec["score_coverage"], 0)
        self.assertEqual(rec["score_confidence"], "Limited")
        self.assertEqual(rec["academic_eligibility_evidence"]["status"], "student_gpa_unavailable")
        self.assertEqual(rec["financial_suitability"]["status"], "student_budget_unavailable")
        self.assertIn("Student field of study", rec["missing_information"])
        self.assertIn("Student target degree", rec["missing_information"])

    def test_duplicate_programmes_and_response_shape(self):
        with self.TestingSessionLocal() as db:
            uni = University(name="University of South Florida", country="United States", country_code="US", is_active=True)
            db.add(uni)
            db.flush()
            db.add_all([
                Programme(
                    university_id=uni.id,
                    name="MS in Computer Science",
                    degree_level="Master's",
                    field_of_study="Computer Science",
                    official_program_url="https://www.usf.edu/mscs",
                    is_active=True,
                ),
                Programme(
                    university_id=uni.id,
                    name="Master of Science in Computer Science",
                    degree_level="Master's",
                    field_of_study="Computer Science",
                    official_program_url="https://usf.edu/mscs/",
                    duration_months=24,
                    academic_requirements="Bachelor's degree required",
                    last_verified_at=date(2026, 12, 13),
                    is_active=True,
                ),
            ])
            db.commit()

        profile = self._create_profile(
            email="cs@example.com",
            field_of_study="Computer Science",
            target_country="USA",
        )
        resp = self.client.get(f"/api/recommendations/{profile['id']}")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()

        self.assertEqual(body["recommendation_count"], 1)
        rec = body["recommendations"][0]
        self.assertEqual(rec["programme"], "Master of Science in Computer Science")

        # Verify expected API shape keys
        expected_keys = {
            "programme_id",
            "university_id",
            "programme",
            "degree_level",
            "field_of_study",
            "university",
            "country",
            "overall_fit_score",
            "academic_fit_score",
            "field_fit_score",
            "degree_fit_score",
            "score_coverage",
            "score_confidence",
            "fit_label",
            "score_breakdown",
            "available_scoring_criteria",
            "programme_relevance",
            "academic_eligibility_evidence",
            "financial_suitability",
            "missing_information",
            "recommendation_reasons",
            "financial_comparison_available",
            "demo_data",
        }
        self.assertTrue(expected_keys.issubset(rec.keys()))
        self.assertIsInstance(rec["recommendation_reasons"], list)
        self.assertIsInstance(rec["missing_information"], list)
        self.assertIsInstance(rec["available_scoring_criteria"], list)

        # Confirm DB rows were NOT deleted
        with self.TestingSessionLocal() as db:
            self.assertEqual(db.query(Programme).count(), 2)


if __name__ == "__main__":
    unittest.main()
