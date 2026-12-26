import io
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
_IMPORT_DB_PATH = Path(_TEMP_DIR.name) / "catalog_bootstrap.db"
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_IMPORT_DB_PATH.as_posix()}")

from app.database import Base, engine as bootstrap_engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.catalog import FieldOfStudy, Programme, University  # noqa: E402


def tearDownModule():
    bootstrap_engine.dispose()
    _TEMP_DIR.cleanup()


class CatalogDataLayerTests(unittest.TestCase):
    def setUp(self):
        self.db_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.db_dir.name) / "catalog_test.db"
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

    def _create_university(self, name, country, country_code, city=None):
        resp = self.client.post(
            "/api/catalog/universities",
            json={
                "name": name,
                "country": country,
                "country_code": country_code,
                "city": city,
            },
        )
        self.assertEqual(resp.status_code, 201, resp.text)
        return resp.json()

    def test_validation_rejects_bad_currency_negative_amounts_bad_duration_and_missing_name(self):
        uni = self._create_university("TU Munich", "Germany", "DE", "Munich")

        invalid_payloads = [
            # Invalid currency
            {"university_id": uni["id"], "name": "Biology", "degree_level": "MSc", "tuition_amount": 4000, "tuition_currency": "EURO"},
            # Negative tuition
            {"university_id": uni["id"], "name": "Biology", "degree_level": "MSc", "tuition_amount": -100, "tuition_currency": "EUR"},
            # Amount without currency
            {"university_id": uni["id"], "name": "Biology", "degree_level": "MSc", "tuition_amount": 4000},
            # Negative living cost
            {"university_id": uni["id"], "name": "Biology", "degree_level": "MSc", "estimated_living_cost_amount": -50, "living_cost_currency": "EUR"},
            # Zero duration
            {"university_id": uni["id"], "name": "Biology", "degree_level": "MSc", "duration_months": 0},
            # Missing/blank programme name
            {"university_id": uni["id"], "name": "   ", "degree_level": "MSc"},
            # Invalid official URL
            {"university_id": uni["id"], "name": "Biology", "degree_level": "MSc", "official_program_url": "ftp://tum.de/bio"},
        ]

        for payload in invalid_payloads:
            resp = self.client.post("/api/catalog/programmes", json=payload)
            self.assertEqual(resp.status_code, 422, f"Expected 422 for {payload}, got {resp.status_code}: {resp.text}")

    def test_duplicate_detection_is_scoped_and_read_only(self):
        with self.TestingSessionLocal() as db:
            uni_a = University(name="Alpha University", country="Germany", country_code="DE", is_active=True)
            uni_b = University(name="Beta University", country="Germany", country_code="DE", is_active=True)
            db.add_all([uni_a, uni_b])
            db.flush()

            # True duplicate pair: same university, exact normalised official URL
            db.add(Programme(
                university_id=uni_a.id,
                name="MS in Data Science",
                degree_level="MS",
                field_of_study="Data Science",
                official_program_url="https://www.alpha.edu/ds",
                is_active=True,
            ))
            db.add(Programme(
                university_id=uni_a.id,
                name="Master of Science in Data Science",
                degree_level="MSc",
                field_of_study="Data Science",
                official_program_url="https://alpha.edu/ds/?utm=1",
                is_active=True,
            ))

            # NOT duplicates: same name at a DIFFERENT university
            db.add(Programme(
                university_id=uni_b.id,
                name="MS in Data Science",
                degree_level="MS",
                field_of_study="Data Science",
                official_program_url="https://beta.edu/ds",
                is_active=True,
            ))

            # NOT duplicates: same university + name, DIFFERENT degree level
            db.add(Programme(
                university_id=uni_a.id,
                name="Economics",
                degree_level="BSc",
                field_of_study="Economics",
                is_active=True,
            ))
            db.add(Programme(
                university_id=uni_a.id,
                name="Economics",
                degree_level="MSc",
                field_of_study="Economics",
                is_active=True,
            ))

            # NOT duplicates: same university + degree band, DIFFERENT field
            db.add(Programme(
                university_id=uni_a.id,
                name="Applied Analytics - Finance",
                degree_level="MSc",
                field_of_study="Finance",
                is_active=True,
            ))
            db.add(Programme(
                university_id=uni_a.id,
                name="Applied Analytics - Healthcare",
                degree_level="MSc",
                field_of_study="Healthcare",
                is_active=True,
            ))
            db.commit()

        resp = self.client.get("/api/catalog/duplicates")
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["total_groups"], 1)
        self.assertEqual(body["total_records_involved"], 2)
        self.assertEqual(body["potential_duplicate_groups"][0]["reason"], "exact_official_url_match")

        # Confirm zero records deleted
        with self.TestingSessionLocal() as db:
            self.assertEqual(db.query(Programme).count(), 7)

    def test_coverage_distinguishes_verified_programmes_from_institutions_and_scorecard(self):
        with self.TestingSessionLocal() as db:
            uni_with_prog = University(name="Uni With Prog", country="Germany", country_code="DE", is_active=True)
            uni_only = University(name="US Institution Only", country="United States", country_code="US", is_active=True)
            uni_hist = University(name="Inactive Historical", country="United States", country_code="US", is_active=False)
            db.add_all([uni_with_prog, uni_only, uni_hist])
            db.flush()

            db.add(Programme(
                university_id=uni_with_prog.id,
                name="Biology",
                degree_level="MSc",
                field_of_study="Biology",
                tuition_amount=4000,
                tuition_currency="EUR",
                academic_requirements="Bachelor's in Biology",
                application_deadline=date(2027, 4, 29),
                last_verified_at=date(2026, 12, 14),
                is_active=True,
            ))
            db.add(FieldOfStudy(
                university_id=uni_only.id,
                scorecard_institution_id=123456,
                cip_code="1107",
                cip_title="Computer Science",
                credential_level=5,
            ))
            db.commit()

        resp = self.client.get("/api/catalog/coverage")
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["named_programmes"]["active"], 1)
        self.assertEqual(body["named_programmes"]["verified_with_date"], 1)
        self.assertEqual(body["named_programmes"]["with_tuition_and_currency"], 1)
        self.assertEqual(body["institutions"]["active"], 2)
        self.assertEqual(body["institutions"]["inactive_historical"], 1)
        self.assertEqual(body["institutions"]["with_active_programmes"], 1)
        self.assertEqual(body["institutions"]["institution_only_active"], 1)
        self.assertEqual(body["historical_field_of_study_records"]["total"], 1)

    def test_search_filters_by_currency_tuition_range_and_verified_requirements(self):
        uni_de = self._create_university("TU Munich", "Germany", "DE", "Munich")
        uni_gb = self._create_university("UCL", "United Kingdom", "GB", "London")

        self.client.post("/api/catalog/programmes", json={
            "university_id": uni_de["id"],
            "name": "Biology",
            "degree_level": "MSc",
            "field_of_study": "Biology",
            "tuition_amount": 4000,
            "tuition_currency": "EUR",
            "academic_requirements": "Recognised BSc degree",
            "last_verified_at": "2026-12-14",
        })
        self.client.post("/api/catalog/programmes", json={
            "university_id": uni_gb["id"],
            "name": "Biodiversity",
            "degree_level": "MSc",
            "field_of_study": "Ecology",
            "tuition_amount": 40800,
            "tuition_currency": "GBP",
        })

        # Invalid tuition range & currency
        self.assertEqual(
            self.client.get("/api/catalog/programmes/search?min_tuition=5000&max_tuition=1000").status_code,
            422,
        )
        self.assertEqual(
            self.client.get("/api/catalog/programmes/search?tuition_currency=INVALID").status_code,
            422,
        )

        # Currency + range
        eur_resp = self.client.get(
            "/api/catalog/programmes/search?tuition_currency=EUR&min_tuition=1000&max_tuition=10000"
        )
        self.assertEqual(eur_resp.status_code, 200)
        eur_body = eur_resp.json()
        self.assertEqual(eur_body["total"], 1)
        self.assertEqual(eur_body["items"][0]["name"], "Biology")
        self.assertEqual(eur_body["filters"]["currencies"], ["EUR", "GBP"])

        # Verified requirements filter
        verified_resp = self.client.get(
            "/api/catalog/programmes/search?has_verified_requirements=true"
        )
        self.assertEqual(verified_resp.status_code, 200)
        self.assertEqual(verified_resp.json()["total"], 1)
        self.assertEqual(verified_resp.json()["items"][0]["name"], "Biology")

        unverified_resp = self.client.get(
            "/api/catalog/programmes/search?has_verified_requirements=false"
        )
        self.assertEqual(unverified_resp.status_code, 200)
        self.assertEqual(unverified_resp.json()["total"], 1)
        self.assertEqual(unverified_resp.json()["items"][0]["name"], "Biodiversity")

    def test_csv_import_reports_counts_provenance_and_rejects_negative_and_invalid_currency(self):
        csv_content = "\n".join([
            "university_name,country,country_code,city,website_url,university_source_url,university_last_verified_at,programme_name,degree_level,field_of_study,duration_months,tuition_amount,tuition_currency,tuition_period,living_cost_amount,living_cost_currency,living_cost_period,minimum_gpa,academic_requirements,language_test,language_minimum_score,intake,application_deadline,programme_url,programme_source_url,programme_last_verified_at",
            "Uni One,Germany,DE,Berlin,https://one.edu,,,Economics,MSc,Economics,24,2000,EUR,per semester,,,,,,,,,2027-04-01,https://one.edu/econ,https://one.edu/src,2026-12-01",
            "Uni One,Germany,DE,Berlin,https://one.edu,,,Economics,MSc,Economics,24,2000,EUR,per semester,,,,,,,,,2027-04-01,https://one.edu/econ,https://one.edu/src,2026-12-01",
            "Uni Two,Germany,DE,Munich,https://two.edu,,,Finance,MSc,Finance,24,-500,EUR,per semester,,,,,,,,,2027-04-01,https://two.edu/fin,https://two.edu/src,2026-12-01",
            "Uni Three,Netherlands,NL,Utrecht,https://three.edu,,,Law,LLM,Law,12,15000,EURO,per academic year,,,,,,,,,2027-05-01,https://three.edu/law,https://three.edu/src,2026-12-01",
        ])

        resp = self.client.post(
            "/api/catalog/import-csv",
            files={"file": ("quality_test.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["inserted_count"], 1)
        self.assertEqual(body["updated_count"], 0)
        self.assertEqual(body["skipped_count"], 1)
        self.assertEqual(body["failed_count"], 2)
        self.assertEqual(len(body["potential_duplicates"]), 1)
        self.assertEqual(body["source_provenance"]["filename"], "quality_test.csv")


if __name__ == "__main__":
    unittest.main()
