"""Hit /api/tailor and follow up with /api/applications. Manual smoke."""

from __future__ import annotations

import json
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8787"
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def main() -> None:
    latex = (FIXTURES / "sample_resume_generic.tex").read_text()
    jd = (FIXTURES / "sample_jd_business.txt").read_text()
    payload = {
        "latex": latex,
        "jobDescription": jd,
        "mode": "synthetic_ats_test",
        "transformationLevel": "full_domain_shift",
        "preserve": {
            "personalDetails": True,
            "education": True,
            "employerNames": True,
            "employmentDates": True,
            "latexStructure": True,
        },
    }
    with httpx.Client(timeout=60.0) as c:
        h = c.get(f"{BASE}/api/health").json()
        print("[health]", h)

        r = c.post(f"{BASE}/api/tailor", json=payload)
        r.raise_for_status()
        body = r.json()
        print("[tailor]")
        print("  jobId:", body["tailoringJobId"])
        print("  filename:", body["filename"])
        print("  company:", body["companyName"])
        print("  role:", body["roleName"])
        print("  candidate:", body.get("candidateName"))
        qr = body["qualityReport"]
        print("  finalScore:", qr["finalScore"])
        print("  latexValidity:", qr["latexValidity"])
        print("  lockedFieldIntegrity:", qr["lockedFieldIntegrity"])
        print("  compileStatus:", qr["compileStatus"])
        print("  included keywords[:6]:", qr["includedKeywords"][:6])

        # Save an application for it.
        app_resp = c.post(
            f"{BASE}/api/applications",
            json={"tailoringJobId": body["tailoringJobId"], "notes": "smoke"},
        )
        app_resp.raise_for_status()
        app_body = app_resp.json()
        print("[application] saved:", app_body["id"], "status:", app_body["status"])

        listed = c.get(f"{BASE}/api/applications").json()
        print("[application] list len:", len(listed))

        patched = c.patch(
            f"{BASE}/api/applications/{app_body['id']}",
            json={"status": "Interview", "notes": "smoke updated"},
        ).json()
        print("[application] patched status:", patched["status"])

        c.delete(f"{BASE}/api/applications/{app_body['id']}").raise_for_status()
        print("[application] deleted ok")

        tex_resp = c.get(f"{BASE}/api/tailor/{body['tailoringJobId']}/download/tex")
        tex_resp.raise_for_status()
        print("[download .tex] bytes:", len(tex_resp.content))

        pdf_resp = c.get(f"{BASE}/api/tailor/{body['tailoringJobId']}/download/pdf")
        if pdf_resp.status_code == 200:
            print("[download .pdf] bytes:", len(pdf_resp.content))
        else:
            err = pdf_resp.json()
            print("[download .pdf]", pdf_resp.status_code, err.get("code"), err.get("message"))


if __name__ == "__main__":
    main()
