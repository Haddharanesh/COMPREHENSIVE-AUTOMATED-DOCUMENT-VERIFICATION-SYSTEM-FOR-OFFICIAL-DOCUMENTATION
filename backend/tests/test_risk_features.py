from app.ml.risk_classifier import RiskClassifier


def test_feature_vector_keys():
    analysis = {
        "features": {
            "font_analysis": {"score": 0.2},
            "layout_analysis": {"score": 0.1},
            "colour_analysis": {"score": 0.3},
            "texture_analysis": {"score": 0.25},
        },
        "ela": {"anomaly_score": 0.4},
        "cnn": {"available": False},
        "validation": {"anomaly_score": 0.1, "checks": []},
        "fields": {"name": {"value": "A", "status": "ok"}, "dob": {"value": None, "status": "missing"}},
    }
    vec = RiskClassifier.build_feature_vector(analysis)
    assert "font_score" in vec
    assert 0 <= vec["missing_field_ratio"] <= 1
