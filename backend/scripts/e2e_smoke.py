"""End-to-end smoke test against a running API."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "storage" / "sample_pan.png"


def main() -> None:
    img = Image.new("RGB", (800, 500), (240, 230, 200))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 780, 480], outline=(120, 80, 40), width=3)
    draw.text((40, 40), "INCOME TAX DEPARTMENT", fill=(20, 20, 20))
    draw.text((40, 80), "GOVT OF INDIA", fill=(20, 20, 20))
    draw.text((40, 160), "RAHUL SHARMA", fill=(10, 10, 10))
    draw.text((40, 210), "FATHER: SURESH SHARMA", fill=(10, 10, 10))
    draw.text((40, 260), "DOB: 15/08/1992", fill=(10, 10, 10))
    draw.text((40, 320), "ABCDE1234F", fill=(10, 10, 180))
    SAMPLE.parent.mkdir(parents=True, exist_ok=True)
    img.save(SAMPLE)
    print("sample", SAMPLE)

    client = httpx.Client(base_url="http://127.0.0.1:8000", timeout=300.0)
    email = "analyst@example.com"
    password = "testpass123"

    r = client.post(
        "/api/auth/register",
        json={"name": "Analyst", "email": email, "password": password},
    )
    print("register", r.status_code, r.text[:300])

    r = client.post("/api/auth/login", json={"email": email, "password": password})
    print("login", r.status_code, r.text[:300])
    r.raise_for_status()
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    print("health", client.get("/api/health").json())
    print(
        "dashboard_total",
        client.get("/api/dashboard/statistics", headers=headers).json()["total_documents"],
    )

    files = {"file": ("sample_pan.png", SAMPLE.read_bytes(), "image/png")}
    r = client.post(
        "/api/documents/upload",
        headers=headers,
        files=files,
        data={"document_type": "pan"},
    )
    r.raise_for_status()
    doc_id = r.json()["id"]
    print("upload", doc_id)

    r = client.post(
        "/api/documents/analyze?sync=true",
        headers=headers,
        json={"document_id": doc_id},
    )
    print("analyze", r.status_code)
    if r.status_code >= 400:
        print(r.text)
        r.raise_for_status()
    detail = r.json()
    print("status", detail.get("processing_status"))
    print("risk", (detail.get("risk_assessment") or {}).get("risk_category"))
    print("model_available", (detail.get("risk_assessment") or {}).get("model_available"))
    print("cnn", ((detail.get("image_analysis") or {}).get("cnn_results") or {}).get("status"))
    print(
        "fields",
        json.dumps((detail.get("ocr") or {}).get("extracted_fields"), indent=2)[:800],
    )
    print("report", client.get(f"/api/documents/{doc_id}/report", headers=headers).status_code)
    print("pdf", client.get(f"/api/documents/{doc_id}/report/pdf", headers=headers).status_code)
    print("image", client.get(f"/api/documents/{doc_id}/image/ela", headers=headers).status_code)


if __name__ == "__main__":
    main()
