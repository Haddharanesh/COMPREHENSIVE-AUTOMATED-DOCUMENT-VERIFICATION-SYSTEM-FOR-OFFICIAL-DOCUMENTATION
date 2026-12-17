from app.document_analysis.validation import FieldValidator


def test_pan_format_valid():
    v = FieldValidator()
    result = v.validate(
        "pan",
        {
            "name": {"value": "Test User", "status": "ok"},
            "dob": {"value": "01/01/1990", "status": "ok"},
            "pan_number": {"value": "ABCDE1234F", "status": "ok"},
            "father_name": {"value": "Father", "status": "ok"},
        },
    )
    assert result["failed_count"] == 0


def test_pan_format_invalid():
    v = FieldValidator()
    result = v.validate(
        "pan",
        {
            "name": {"value": "Test User", "status": "ok"},
            "dob": {"value": "01/01/1990", "status": "ok"},
            "pan_number": {"value": "BADPAN", "status": "ok"},
        },
    )
    assert any(not c["passed"] and c["check"] == "format:pan" for c in result["checks"])


def test_missing_required_fields():
    v = FieldValidator()
    result = v.validate("aadhaar", {})
    assert result["failed_count"] >= 3
