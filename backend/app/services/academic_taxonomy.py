
"""
Academic taxonomy utilities based on the College Scorecard CIP fields.

CIP codes are preserved as strings because leading zeros are meaningful.
This module does not claim that historical completions represent current
programme availability.
"""

from typing import Optional


# Broad subject groups based on the first two digits of CIP codes.
# These are navigation categories, not admission-eligibility rules.
CIP_DISCIPLINES = {
    "01": "Agriculture and Related Sciences",
    "03": "Natural Resources and Conservation",
    "04": "Architecture and Related Services",
    "05": "Area, Ethnic, Cultural, Gender, and Group Studies",
    "09": "Communication and Journalism",
    "10": "Communications Technologies",
    "11": "Computer and Information Sciences",
    "12": "Personal and Culinary Services",
    "13": "Education",
    "14": "Engineering",
    "15": "Engineering Technologies",
    "16": "Foreign Languages and Linguistics",
    "19": "Family and Consumer Sciences",
    "22": "Legal Professions and Studies",
    "23": "English Language and Literature",
    "24": "Liberal Arts and Sciences",
    "25": "Library Science",
    "26": "Biological and Biomedical Sciences",
    "27": "Mathematics and Statistics",
    "29": "Military Technologies",
    "30": "Multi/Interdisciplinary Studies",
    "31": "Parks, Recreation, Leisure, and Fitness",
    "38": "Philosophy and Religious Studies",
    "39": "Theology and Religious Vocations",
    "40": "Physical Sciences",
    "41": "Science Technologies",
    "42": "Psychology",
    "43": "Homeland Security and Law Enforcement",
    "44": "Public Administration and Social Services",
    "45": "Social Sciences",
    "46": "Construction Trades",
    "47": "Mechanic and Repair Technologies",
    "48": "Precision Production",
    "49": "Transportation and Materials Moving",
    "50": "Visual and Performing Arts",
    "51": "Health Professions",
    "52": "Business, Management, and Marketing",
    "54": "History",
}


def get_cip_discipline(cip_code: Optional[str]) -> str:
    """Return the broad CIP discipline for a four- or six-digit CIP code."""

    if not cip_code:
        return "Other / Unclassified"

    normalized = str(cip_code).strip()

    if len(normalized) < 2:
        return "Other / Unclassified"

    return CIP_DISCIPLINES.get(
        normalized[:2],
        "Other / Unclassified",
    )
