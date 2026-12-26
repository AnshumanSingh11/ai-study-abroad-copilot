"""
Shared validation, normalization, and read-only duplicate detection utilities
for the university and programme catalogue.
"""

from datetime import date
from decimal import Decimal, InvalidOperation
import re
from typing import Iterable, Optional
from urllib.parse import urlsplit, urlunsplit

ISO_CURRENCY_RE = re.compile(r"^[A-Z]{3}$")

# Common postgraduate Master's labels treated as the same degree band
# only when comparing candidate duplicates within the same university + field.
MASTERS_DEGREE_TOKENS = {
    "master",
    "masters",
    "master's",
    "msc",
    "m.sc",
    "ms",
    "m.s",
    "ma",
    "m.a",
    "mba",
    "meng",
    "m.eng",
    "mtech",
    "m.tech",
}


def normalize_currency(value: Optional[str], field_name: str = "currency") -> Optional[str]:
    if value is None:
        return None
    cleaned = str(value).strip().upper()
    if not cleaned:
        return None
    if not ISO_CURRENCY_RE.match(cleaned):
        raise ValueError(
            f"Invalid {field_name}: '{value}'. Use a 3-letter ISO currency code (e.g. USD, EUR, GBP, SEK)."
        )
    return cleaned


def validate_non_negative_decimal(
    value: Optional[Decimal | float | int | str],
    field_name: str = "amount",
) -> Optional[Decimal]:
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        try:
            amount = Decimal(cleaned)
        except InvalidOperation:
            raise ValueError(f"Invalid numeric value for {field_name}: '{value}'.")
    else:
        try:
            amount = Decimal(str(value))
        except InvalidOperation:
            raise ValueError(f"Invalid numeric value for {field_name}: '{value}'.")

    if amount < 0:
        raise ValueError(f"{field_name} cannot be negative (got {amount}).")
    return amount


def validate_positive_int(
    value: Optional[int | str],
    field_name: str = "value",
) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        try:
            parsed = int(cleaned)
        except ValueError:
            raise ValueError(f"Invalid integer value for {field_name}: '{value}'.")
    else:
        parsed = int(value)

    if parsed <= 0:
        raise ValueError(f"{field_name} must be a positive integer (got {parsed}).")
    return parsed


def validate_iso_date(value: Optional[date | str], field_name: str = "date") -> Optional[date]:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    cleaned = str(value).strip()
    if not cleaned:
        return None
    try:
        return date.fromisoformat(cleaned)
    except ValueError:
        raise ValueError(f"Invalid date for {field_name}: '{value}'. Use YYYY-MM-DD.")


def validate_http_url(
    value: Optional[str],
    field_name: str = "url",
    required: bool = False,
) -> Optional[str]:
    cleaned = (value or "").strip() if value is not None else ""
    if not cleaned:
        if required:
            raise ValueError(f"Missing required URL field: {field_name}.")
        return None

    parsed = urlsplit(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(
            f"Invalid {field_name}: '{cleaned}'. Must start with http:// or https:// and include a valid domain."
        )
    return cleaned


def validate_amount_currency_pair(
    amount: Optional[Decimal],
    currency: Optional[str],
    label: str,
) -> None:
    if amount is not None and not currency:
        raise ValueError(f"{label} amount requires a valid 3-letter currency code.")


def normalize_programme_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    try:
        parsed = urlsplit(url.strip())
        if not parsed.netloc:
            return url.strip().rstrip("/").lower()
        hostname = parsed.netloc.lower()
        if hostname.startswith("www."):
            hostname = hostname[4:]
        path = parsed.path.rstrip("/").lower()
        return urlunsplit((parsed.scheme.lower() or "https", hostname, path, "", ""))
    except Exception:
        return url.strip().rstrip("/").lower()


def normalize_text(value: Optional[str]) -> str:
    if not value:
        return ""
    return " ".join(re.sub(r"[^a-z0-9\s]", " ", value.lower()).split())


def degree_band(degree_level: Optional[str]) -> str:
    norm = normalize_text(degree_level)
    if not norm:
        return ""
    tokens = set(norm.split())
    if tokens.intersection(MASTERS_DEGREE_TOKENS) or "master" in norm:
        return "masters"
    if "phd" in tokens or "doctor" in norm or "doctoral" in norm:
        return "doctoral"
    if "bachelor" in norm or "bsc" in tokens or "ba" in tokens:
        return "bachelors"
    return norm


def _record_summary(programme) -> dict:
    return {
        "id": programme.id,
        "university_id": programme.university_id,
        "university_name": programme.university.name if programme.university else None,
        "name": programme.name,
        "degree_level": programme.degree_level,
        "field_of_study": programme.field_of_study,
        "official_program_url": programme.official_program_url,
        "source_url": programme.source_url,
        "last_verified_at": (
            programme.last_verified_at.isoformat()
            if programme.last_verified_at
            else None
        ),
        "is_active": programme.is_active,
    }


def detect_potential_duplicates(programmes: Iterable) -> list[dict]:
    """
    Safely identifies potential duplicate programme records without deleting
    or modifying any database rows.

    A pair is only flagged when scoped to the same university_id and EITHER:
    - Both records share the same normalised official_program_url, OR
    - Both share the same degree band, compatible (non-conflicting) field_of_study,
      and identical normalised programme name.
    """
    by_url: dict[tuple[int, str], list] = {}
    by_identity: dict[tuple[int, str, str, str], list] = {}

    for prog in programmes:
        norm_url = normalize_programme_url(prog.official_program_url)
        if norm_url:
            by_url.setdefault((prog.university_id, norm_url), []).append(prog)

        norm_name = normalize_text(prog.name)
        band = degree_band(prog.degree_level)
        norm_field = normalize_text(prog.field_of_study)
        if norm_name and band and norm_field:
            by_identity.setdefault(
                (prog.university_id, band, norm_field, norm_name),
                [],
            ).append(prog)

    groups: list[dict] = []
    seen_id_sets: set[frozenset[int]] = set()

    for (university_id, norm_url), matches in by_url.items():
        if len(matches) < 2:
            continue
        id_set = frozenset(p.id for p in matches)
        seen_id_sets.add(id_set)
        groups.append({
            "reason": "exact_official_url_match",
            "university_id": university_id,
            "match_key": norm_url,
            "count": len(matches),
            "records": [_record_summary(p) for p in sorted(matches, key=lambda p: p.id)],
        })

    for (university_id, band, norm_field, norm_name), matches in by_identity.items():
        if len(matches) < 2:
            continue
        id_set = frozenset(p.id for p in matches)
        if id_set in seen_id_sets:
            continue
        seen_id_sets.add(id_set)
        groups.append({
            "reason": "matching_university_degree_field_and_name",
            "university_id": university_id,
            "match_key": f"{band}|{norm_field}|{norm_name}",
            "count": len(matches),
            "records": [_record_summary(p) for p in sorted(matches, key=lambda p: p.id)],
        })

    return groups
