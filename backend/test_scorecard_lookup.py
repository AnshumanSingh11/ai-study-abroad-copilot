
import requests
from dotenv import load_dotenv
import os

load_dotenv()

API_KEY = os.getenv("COLLEGE_SCORECARD_API_KEY")

if not API_KEY:
    raise RuntimeError("College Scorecard API key not found in backend/.env")

institution_ids = [
    131469,
    131496,
    131159,
    243221,
    240754,
]

url = "https://api.data.gov/ed/collegescorecard/v1/schools"

for institution_id in institution_ids:
    params = {
        "api_key": API_KEY,
        "id": institution_id,
        "fields": ",".join([
            "id",
            "school.name",
            "school.city",
            "school.state",
            "school.school_url",
            "school.ownership",
            "latest.school.degrees_awarded.highest",
        ]),
    }

    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()

    results = response.json().get("results", [])

    if results:
        print("\nFOUND:", institution_id)
        print(results[0])
    else:
        print("\nNOT FOUND:", institution_id)
