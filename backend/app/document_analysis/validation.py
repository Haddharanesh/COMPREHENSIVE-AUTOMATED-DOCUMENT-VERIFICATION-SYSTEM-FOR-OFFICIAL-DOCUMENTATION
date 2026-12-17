"""Text consistency and format validation for extracted fields."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


class FieldValidator:
    """Validate extracted OCR fields. Does not query government databases."""

    PAN_RE = re.compile(r"^[A-Z]{5}\d{4}[A-Z]$")
    AADHAAR_RE = re.compile(r"^\d{12}$")
    # Configurable regional DL patterns (illustrative, not exhaustive)
    DL_PATTERNS = [
        re.compile(r"^[A-Z]{2}\d{2}\d{4}\d{7}$"),
        re.compile(r"^[A-Z]{2}\d{13}$"),
        re.compile(r"^\d{2}/\d{4}/\d{5,10}$"),
        re.compile(r"^[A-Z]{2}-\d{2}-\d{4}-\d{7}$"),
    ]

    def validate(self, document_type: str, fields: Dict[str, Any]) -> Dict[str, Any]:
        checks: List[Dict[str, Any]] = []
        warnings: List[str] = []
        score_penalty = 0.0

        def value_of(key: str) -> Optional[str]:
            meta = fields.get(key)
            if isinstance(meta, dict):
                val = meta.get("value")
            else:
                val = meta
            if val is None:
                return None
            text = str(val).strip()
            return text or None

        required_map = {
            "aadhaar": ["name", "dob_or_yob", "gender"],
            "pan": ["name", "dob", "pan_number"],
            "driving_license": ["name", "dob", "license_number"],
        }
        required = required_map.get(document_type, [])

        for key in required:
            val = value_of(key)
            ok = val is not None
            checks.append(
                {
                    "check": f"required:{key}",
                    "passed": ok,
                    "message": "Present" if ok else f"Required field '{key}' is missing or unreadable",
                }
            )
            if not ok:
                score_penalty += 0.12
                warnings.append(f"Missing required field: {key}")

        if document_type == "pan":
            pan = value_of("pan_number")
            if pan:
                normalized = pan.upper().replace(" ", "")
                ok = bool(self.PAN_RE.match(normalized))
                checks.append(
                    {
                        "check": "format:pan",
                        "passed": ok,
                        "message": "PAN format valid" if ok else "PAN format does not match ABCDE1234F pattern",
                    }
                )
                if not ok:
                    score_penalty += 0.2
                    warnings.append("Invalid PAN format")
                # 4th character often P for individual — soft check
                if ok and len(normalized) >= 4 and normalized[3] not in {"P", "C", "H", "F", "A", "T", "B", "L", "J", "G"}:
                    warnings.append("Unusual PAN 4th-character entity code")
                    score_penalty += 0.05

        if document_type == "aadhaar":
            aadhaar = value_of("aadhaar_number")
            if aadhaar:
                digits = re.sub(r"\D", "", aadhaar)
                structure_ok = bool(self.AADHAAR_RE.match(digits))
                checksum_ok = self._verhoeff_validate(digits) if structure_ok else False
                checks.append(
                    {
                        "check": "format:aadhaar_structure",
                        "passed": structure_ok,
                        "message": "12-digit structure OK" if structure_ok else "Aadhaar number structure invalid",
                    }
                )
                checks.append(
                    {
                        "check": "format:aadhaar_checksum",
                        "passed": checksum_ok,
                        "message": (
                            "Verhoeff checksum OK"
                            if checksum_ok
                            else "Verhoeff checksum failed (may indicate OCR error or invalid number)"
                        ),
                    }
                )
                if not structure_ok:
                    score_penalty += 0.2
                    warnings.append("Invalid Aadhaar structure")
                elif not checksum_ok:
                    score_penalty += 0.15
                    warnings.append("Aadhaar checksum mismatch")

        if document_type == "driving_license":
            lic = value_of("license_number")
            if lic:
                normalized = lic.upper().replace(" ", "")
                ok = any(p.match(normalized) for p in self.DL_PATTERNS)
                checks.append(
                    {
                        "check": "format:driving_license",
                        "passed": ok,
                        "message": (
                            "License number matches a configured regional pattern"
                            if ok
                            else "License number does not match configured regional patterns (formats vary by state)"
                        ),
                    }
                )
                if not ok:
                    score_penalty += 0.1
                    warnings.append("DL number pattern not recognized (formats vary by authority)")

        # Date validation
        date_keys = {
            "aadhaar": ["dob_or_yob"],
            "pan": ["dob"],
            "driving_license": ["dob", "issue_date", "validity_date"],
        }
        parsed_dates: Dict[str, Optional[datetime]] = {}
        for key in date_keys.get(document_type, []):
            raw = value_of(key)
            parsed, err = self._parse_date(raw)
            parsed_dates[key] = parsed
            if raw:
                checks.append(
                    {
                        "check": f"date:{key}",
                        "passed": err is None,
                        "message": "Date OK" if err is None else err,
                    }
                )
                if err:
                    score_penalty += 0.1
                    warnings.append(err)

        # Logical consistency for DL dates
        if document_type == "driving_license":
            dob = parsed_dates.get("dob")
            issue = parsed_dates.get("issue_date")
            valid = parsed_dates.get("validity_date")
            if dob and issue and issue <= dob:
                warnings.append("Issue date is not after date of birth")
                score_penalty += 0.15
                checks.append({"check": "logic:issue_after_dob", "passed": False, "message": "Issue date <= DOB"})
            elif dob and issue:
                checks.append({"check": "logic:issue_after_dob", "passed": True, "message": "Issue date after DOB"})
            if issue and valid and valid < issue:
                warnings.append("Validity date is before issue date")
                score_penalty += 0.15
                checks.append({"check": "logic:validity_after_issue", "passed": False, "message": "Validity < issue"})
            elif issue and valid:
                checks.append({"check": "logic:validity_after_issue", "passed": True, "message": "Validity after issue"})

        anomaly_score = min(1.0, score_penalty)
        return {
            "checks": checks,
            "warnings": warnings,
            "anomaly_score": round(anomaly_score, 4),
            "passed_count": sum(1 for c in checks if c["passed"]),
            "failed_count": sum(1 for c in checks if not c["passed"]),
            "note": (
                "Validation is format/logic based only. Formats may vary by document "
                "version or issuing authority. No government database verification is performed."
            ),
        }

    def _parse_date(self, value: Optional[str]) -> Tuple[Optional[datetime], Optional[str]]:
        if not value:
            return None, None
        value = value.strip()
        # Year only
        if re.fullmatch(r"\d{4}", value):
            year = int(value)
            if year < 1900 or year > datetime.now().year:
                return None, f"Impossible year: {value}"
            return datetime(year, 1, 1), None

        for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y"):
            try:
                dt = datetime.strptime(value, fmt)
                if dt.year < 1900 or dt > datetime.now():
                    # validity dates can be in future — allow up to +40 years for validity-like values
                    if dt.year > datetime.now().year + 40:
                        return None, f"Impossible date: {value}"
                return dt, None
            except ValueError:
                continue
        return None, f"Unrecognized or invalid date format: {value}"

    @staticmethod
    def _verhoeff_validate(number: str) -> bool:
        """Verhoeff checksum used by Aadhaar."""
        d = [
            [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
            [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
            [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
            [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
            [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
            [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
            [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
            [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
            [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
            [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
        ]
        p = [
            [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
            [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
            [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
            [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
            [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
            [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
            [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
            [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
        ]
        c = 0
        for i, digit in enumerate(reversed(number)):
            c = d[c][p[i % 8][int(digit)]]
        return c == 0
