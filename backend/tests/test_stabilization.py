import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.testclient import TestClient

# Ensure backend/ is importable regardless of working directory.
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Use an isolated temporary database for module import so study_abroad.db is never touched.
_TEMP_DIR = tempfile.TemporaryDirectory()
_IMPORT_DB_PATH = Path(_TEMP_DIR.name) / "bootstrap.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_IMPORT_DB_PATH.as_posix()}"

from app.database import Base, engine as bootstrap_engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.catalog import Programme, University  # noqa: E402


def tearDownModule():
    bootstrap_engine.dispose()
    _TEMP_DIR.cleanup()


class StabilizationApiTests(unittest.TestCase):
    def setUp(self):
        self.db_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.db_dir.name) / "test.db"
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

    def _create_university(
        self,
        name="Technical University of Munich",
        country="Germany",
        country_code="DE",
        city="Munich",
    ):
        resp = self.client.post(
            "/api/catalog/universities",
            json={
                "name": name,
                "country": country,
                "country_code": country_code,
                "city": city,
                "website_url": "https://www.tum.de/",
            },
        )
        self.assertEqual(resp.status_code, 201, resp.text)
        return resp.json()

    def test_health_check(self):
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "healthy")

    def test_profile_crud_and_conflicts(self):
        payload = {
            "full_name": "Asha Rao",
            "email": "asha@example.com",
            "current_degree": "Bachelors",
            "field_of_study": "Biology",
            "university": "Example Institute",
            "graduation_year": 2026,
            "cgpa": 8.6,
            "target_degree": "Master's",
            "target_country": "Germany",
            "budget": 3000000,
            "english_test": "IELTS",
            "english_score": "7.5",
            "funding_type": "Education Loan",
        }

        created = self.client.post("/api/profiles/", json=payload)
        self.assertEqual(created.status_code, 200, created.text)
        profile_id = created.json()["id"]

        # Duplicate email rejected
        dup = self.client.post("/api/profiles/", json=payload)
        self.assertEqual(dup.status_code, 409)

        # List & get
        listing = self.client.get("/api/profiles/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.json()), 1)

        fetched = self.client.get(f"/api/profiles/{profile_id}")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["email"], "asha@example.com")

        # Update
        updated_payload = {**payload, "target_country": "Netherlands", "english_score": "8.0"}
        updated = self.client.put(f"/api/profiles/{profile_id}", json=updated_payload)
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["target_country"], "Netherlands")
        self.assertEqual(updated.json()["english_score"], "8.0")

        # Second profile duplicate email check on update
        second = self.client.post(
            "/api/profiles/",
            json={**payload, "email": "other@example.com", "full_name": "Other User"},
        )
        self.assertEqual(second.status_code, 200)
        conflict = self.client.put(
            f"/api/profiles/{second.json()['id']}",
            json={**payload, "email": "asha@example.com"},
        )
        self.assertEqual(conflict.status_code, 409)

        # Not found
        self.assertEqual(self.client.get("/api/profiles/9999").status_code, 404)

    def test_catalogue_pagination_and_search(self):
        uni_de = self._create_university("TU Munich", "Germany", "DE", "Munich")
        uni_nl = self._create_university("University of Groningen", "Netherlands", "NL", "Groningen")

        for idx in range(5):
            uni = uni_de if idx < 3 else uni_nl
            resp = self.client.post(
                "/api/catalog/programmes",
                json={
                    "university_id": uni["id"],
                    "name": f"Programme {idx}",
                    "degree_level": "MSc" if idx % 2 == 0 else "MA",
                    "field_of_study": "Biology" if idx < 3 else "Economics",
                    "official_program_url": f"https://example.edu/prog-{idx}",
                },
            )
            self.assertEqual(resp.status_code, 201, resp.text)

        # Backend rejects limit > 100
        self.assertEqual(self.client.get("/api/catalog/programmes?limit=500").status_code, 422)
        self.assertEqual(self.client.get("/api/catalog/universities?limit=500").status_code, 422)

        # Pagination + X-Total-Count on list endpoint
        page1 = self.client.get("/api/catalog/programmes?skip=0&limit=2")
        self.assertEqual(page1.status_code, 200)
        self.assertEqual(len(page1.json()), 2)
        self.assertEqual(page1.headers.get("X-Total-Count"), "5")

        page3 = self.client.get("/api/catalog/programmes?skip=4&limit=2")
        self.assertEqual(page3.status_code, 200)
        self.assertEqual(len(page3.json()), 1)

        # Server-side search endpoint
        search_resp = self.client.get("/api/catalog/programmes/search?country=Germany&limit=2&skip=0")
        self.assertEqual(search_resp.status_code, 200, search_resp.text)
        body = search_resp.json()
        self.assertEqual(body["total"], 3)
        self.assertEqual(body["total_programmes"], 5)
        self.assertEqual(body["total_universities"], 2)
        self.assertEqual(len(body["items"]), 2)
        self.assertEqual(body["filters"]["countries"], ["Germany", "Netherlands"])
        self.assertEqual(body["filters"]["degree_levels"], ["MA", "MSc"])
        self.assertEqual(body["items"][0]["university"]["name"], "TU Munich")

    def test_programme_creation_validation_and_duplicate_handling(self):
        uni = self._create_university()

        # Missing university -> 404
        missing_uni = self.client.post(
            "/api/catalog/programmes",
            json={"university_id": 9999, "name": "Biology", "degree_level": "MSc"},
        )
        self.assertEqual(missing_uni.status_code, 404)

        # Invalid URL -> 422
        bad_url = self.client.post(
            "/api/catalog/programmes",
            json={
                "university_id": uni["id"],
                "name": "Biology",
                "degree_level": "MSc",
                "official_program_url": "not-a-valid-url",
            },
        )
        self.assertEqual(bad_url.status_code, 422)

        # Valid create -> 201
        created = self.client.post(
            "/api/catalog/programmes",
            json={
                "university_id": uni["id"],
                "name": "Biology",
                "degree_level": "MSc",
                "official_program_url": "https://www.tum.de/biology",
                "language_minimum_score": "6.5 overall",
            },
        )
        self.assertEqual(created.status_code, 201, created.text)

        # Duplicate name + degree -> 409 (not 500)
        dup_name = self.client.post(
            "/api/catalog/programmes",
            json={
                "university_id": uni["id"],
                "name": "biology",
                "degree_level": "msc",
            },
        )
        self.assertEqual(dup_name.status_code, 409)

        # Duplicate normalised URL -> 409
        dup_url = self.client.post(
            "/api/catalog/programmes",
            json={
                "university_id": uni["id"],
                "name": "MSc in Biology",
                "degree_level": "Master's",
                "official_program_url": "https://tum.de/biology/?utm_source=test",
            },
        )
        self.assertEqual(dup_url.status_code, 409)

    def test_recommendation_deduplicates_existing_db_records_without_deleting(self):
        # Directly insert a legacy duplicate pair sharing the same official_program_url.
        with self.TestingSessionLocal() as db:
            uni = University(
                name="University of South Florida",
                country="United States",
                country_code="US",
                city="Tampa",
                is_active=True,
            )
            db.add(uni)
            db.flush()

            db.add(
                Programme(
                    university_id=uni.id,
                    name="MS in Computer Science",
                    degree_level="Master's",
                    field_of_study="Computer Science",
                    official_program_url="https://www.usf.edu/mscs",
                    is_active=True,
                )
            )
            db.add(
                Programme(
                    university_id=uni.id,
                    name="Master of Science in Computer Science",
                    degree_level="Master's",
                    field_of_study="Computer Science",
                    official_program_url="https://usf.edu/mscs/?ref=abc",
                    duration_months=24,
                    academic_requirements="Bachelor's degree in a related field.",
                    source_url="https://www.usf.edu/grad",
                    is_active=True,
                )
            )
            db.commit()

        profile = self.client.post(
            "/api/profiles/",
            json={
                "full_name": "Student One",
                "email": "student1@example.com",
                "field_of_study": "Computer Science",
                "target_degree": "Master's",
                "target_country": "USA",
            },
        )
        self.assertEqual(profile.status_code, 200)

        recs = self.client.get(f"/api/recommendations/{profile.json()['id']}")
        self.assertEqual(recs.status_code, 200, recs.text)
        data = recs.json()
        self.assertEqual(data["recommendation_count"], 1)
        self.assertEqual(data["recommendations"][0]["programme"], "Master of Science in Computer Science")

        # Confirm neither DB record was deleted
        with self.TestingSessionLocal() as db:
            self.assertEqual(db.query(Programme).count(), 2)

    def test_catalog_csv_import_isolates_failed_rows(self):
        csv_content = "\n".join([
            "university_name,country,country_code,city,website_url,university_source_url,university_last_verified_at,programme_name,degree_level,field_of_study,duration_months,tuition_amount,tuition_currency,tuition_period,living_cost_amount,living_cost_currency,living_cost_period,minimum_gpa,academic_requirements,language_test,language_minimum_score,intake,application_deadline,programme_url,programme_source_url,programme_last_verified_at",
            "Uni A,Germany,DE,Berlin,https://uni-a.example,,,Biology,MSc,Biology,24,4000,EUR,per semester,,,,,,,,,2027-04-01,https://uni-a.example/bio,https://uni-a.example/source,2026-12-01",
            "Uni B,Germany,DE,Munich,https://uni-b.example,,,Chemistry,MSc,Chemistry,24,5000,,per semester,,,,,,,,,2027-04-01,https://uni-b.example/chem,https://uni-b.example/source,2026-12-01",
            "Uni C,Germany,DE,Hamburg,https://uni-c.example,,,Physics,MSc,Physics,24,3000,EUR,per semester,,,,,,,,,2027-04-01,https://uni-c.example/phys,not-a-url,2026-12-01",
            "Uni D,Netherlands,NL,Groningen,https://uni-d.example,,,Psychology,MSc,Psychology,24,18000,EUR,per academic year,,,,,,,,,2027-05-01,https://uni-d.example/psych,https://uni-d.example/source,2026-12-01",
        ])

        resp = self.client.post(
            "/api/catalog/import-csv",
            files={"file": ("catalogue.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        result = resp.json()

        self.assertEqual(result["programmes_imported"], 2)
        self.assertEqual(result["duplicates_skipped"], 0)
        self.assertEqual(result["errors_count"], 2)

        with self.TestingSessionLocal() as db:
            names = sorted(p.name for p in db.query(Programme).all())
            self.assertEqual(names, ["Biology", "Psychology"])

    def test_programme_csv_import_preserves_existing_values_and_validates_urls(self):
        self._create_university("University of Groningen", "Netherlands", "NL", "Groningen")

        initial_csv = "\n".join([
            "university_name,country_code,programme_name,degree_level,field_of_study,duration_months,tuition_amount,tuition_currency,tuition_period,intake,application_deadline,official_program_url,source_url,last_verified_at",
            "University of Groningen,NL,Biology,MSc,Biology,24,24900,EUR,per academic year,September,2027-05-01,https://www.rug.nl/masters/biology/,https://www.rug.nl/source,2026-12-01",
        ])
        first = self.client.post(
            "/api/catalog/import-programmes-csv",
            files={"file": ("initial.csv", io.BytesIO(initial_csv.encode("utf-8")), "text/csv")},
        )
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(first.json()["programmes_imported"], 1)

        # Update with blank tuition/intake/deadline/source_url + one invalid row + matching URL variant
        update_csv = "\n".join([
            "university_name,country_code,programme_name,degree_level,field_of_study,duration_months,tuition_amount,tuition_currency,tuition_period,intake,application_deadline,language_test,language_minimum_score,official_program_url,source_url,last_verified_at",
            "University of Groningen,NL,MSc Biology,MSc,Biology,,,,,,,,IELTS 6.5,https://rug.nl/masters/biology?utm_campaign=test,,",
            "University of Groningen,NL,Broken Programme,MSc,Biology,,,,,,,,,invalid-url,,",
        ])
        second = self.client.post(
            "/api/catalog/import-programmes-csv",
            files={"file": ("update.csv", io.BytesIO(update_csv.encode("utf-8")), "text/csv")},
        )
        self.assertEqual(second.status_code, 200, second.text)
        result = second.json()
        self.assertEqual(result["programmes_imported"], 0)
        self.assertEqual(result["programmes_updated"], 1)
        self.assertEqual(result["rows_skipped"], 1)
        self.assertEqual(len(result["errors"]), 1)

        with self.TestingSessionLocal() as db:
            programmes = db.query(Programme).all()
            self.assertEqual(len(programmes), 1)
            prog = programmes[0]
            # Existing values preserved despite blank CSV cells
            self.assertEqual(float(prog.tuition_amount), 24900.0)
            self.assertEqual(prog.tuition_currency, "EUR")
            self.assertEqual(prog.intake, "September")
            self.assertEqual(prog.source_url, "https://www.rug.nl/source")
            self.assertEqual(prog.duration_months, 24)
            # Newly supplied value saved
            self.assertEqual(prog.language_minimum_score, "IELTS 6.5")


if __name__ == "__main__":
    unittest.main()
