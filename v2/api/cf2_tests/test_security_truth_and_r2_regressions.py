"""P0/P1/P2 regression tests: auth takeover, R2 deletion/pagination/mirroring,
strict document truth (S08, S09, Opposing Answer, Completion), routing, and PENDING discipline.
"""
from __future__ import annotations

from datetime import date, timedelta
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'cf2.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from cf2.main import app

    with TestClient(app) as c:
        yield c


class FakeR2Client:
    """In-memory S3/R2 stub supporting paginated list_objects_v2, put_object, delete_objects, and fault injection."""

    def __init__(self, *, page_size: int = 2, fail_delete: bool = False, fail_put: bool = False):
        self.objects: dict[str, bytes] = {}
        self.page_size = page_size
        self.fail_delete = fail_delete
        self.fail_put = fail_put
        self.list_calls: list[dict] = []
        self.delete_calls: list[list[str]] = []

    def put_object(self, *, Bucket: str, Key: str, Body, ContentType: str = "application/octet-stream"):
        if self.fail_put:
            raise RuntimeError("Simulated R2 put_object outage")
        data = Body.read() if hasattr(Body, "read") else bytes(Body)
        self.objects[Key] = data
        return {"ETag": "fake"}

    def list_objects_v2(self, *, Bucket: str, Prefix: str, ContinuationToken: str | None = None):
        self.list_calls.append({"Bucket": Bucket, "Prefix": Prefix, "ContinuationToken": ContinuationToken})
        matching = sorted(k for k in self.objects if k.startswith(Prefix))
        if ContinuationToken is not None:
            matching = [k for k in matching if k > ContinuationToken]
        chunk = matching[: self.page_size]
        is_truncated = len(matching) > self.page_size
        resp: dict = {
            "Contents": [{"Key": k} for k in chunk],
            "IsTruncated": is_truncated,
        }
        if is_truncated and chunk:
            resp["NextContinuationToken"] = chunk[-1]
        return resp

    def delete_objects(self, *, Bucket: str, Delete: dict):
        if self.fail_delete:
            raise RuntimeError("Simulated R2 delete_objects outage")
        keys = [item["Key"] for item in Delete.get("Objects", [])]
        self.delete_calls.append(keys)
        for k in keys:
            self.objects.pop(k, None)
        return {"Deleted": [{"Key": k} for k in keys]}


def _vs():
    from cf2 import vault_storage as vs

    return vs


def _enable_fake_r2(monkeypatch, fake: FakeR2Client) -> None:
    monkeypatch.setenv("CF2_R2_BUCKET", "test-bucket")
    monkeypatch.setenv("CF2_R2_ENDPOINT", "https://fake.r2.cloudflarestorage.com")
    monkeypatch.setenv("CF2_R2_ACCESS_KEY_ID", "fake-key")
    monkeypatch.setenv("CF2_R2_SECRET_ACCESS_KEY", "fake-secret")
    monkeypatch.setattr(_vs(), "_client", lambda: fake)


def _new_civil_case(client: TestClient, *, unlock_through: str = "S10") -> str:
    from cf2.db import SessionLocal as SL
    from cf2.models import Case as CaseModel

    cid = client.post("/api/v2/cases", json={}).json()["id"]
    with SL() as db:
        c = db.get(CaseModel, cid)
        assert c is not None
        c.role = "plaintiff"
        c.court_tier = "county"
        c.posture = "pre_filing"
        all_stations = ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10", "S11", "S12", "S13", "S14", "S15"]
        idx = all_stations.index(unlock_through) + 1
        c.unlocked = all_stations[:idx]
        db.commit()
    return cid


# 1. Existing passwordless account registration must NOT allow password takeover
def test_passwordless_account_cannot_be_taken_over_via_register(client, monkeypatch):
    from cf2.db import SessionLocal as SL
    from cf2.models import User as UserModel

    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.delenv("CF2_BETA_INVITE_CODE", raising=False)
    monkeypatch.delenv("RESEND_API_KEY", raising=False)

    email = "passwordless_victim@example.com"
    with SL() as db:
        existing = db.query(UserModel).filter(UserModel.email == email).first()
        if existing:
            db.delete(existing)
            db.commit()
        u = UserModel(email=email, password_hash="", invite_code_used="")
        db.add(u)
        db.commit()

    r = client.post("/api/v2/auth/register", json={"email": email, "password": "AttackerPassword123!"})
    assert r.status_code == 409, r.text
    assert "cf2_session" not in r.cookies

    with SL() as db:
        u = db.query(UserModel).filter(UserModel.email == email).first()
        assert u is not None
        assert (u.password_hash or "") == ""

    # Legitimate magic-link claim still works
    req = client.post("/api/v2/auth/request-link", json={"email": email})
    assert req.status_code == 200, req.text
    code = req.json()["dev_code"]
    ver = client.post("/api/v2/auth/verify", json={"email": email, "code": code})
    assert ver.status_code == 200, ver.text
    assert ver.json()["authenticated"] is True


# 2 & 3. Account & case deletion with R2 enabled, pagination, and R2 error propagation
def test_account_and_case_deletion_with_r2_pagination_and_failure(client, monkeypatch):
    from cf2.db import SessionLocal as SL
    from cf2.models import Case as CaseModel, MagicToken as MagicTokenModel, User as UserModel

    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.delenv("CF2_BETA_INVITE_CODE", raising=False)
    monkeypatch.delenv("RESEND_API_KEY", raising=False)

    # 2a. Paginated R2 deletion on DELETE /api/v2/cases/{id}
    fake_r2 = FakeR2Client(page_size=2)
    _enable_fake_r2(monkeypatch, fake_r2)

    cid = _new_civil_case(client)
    for i in range(5):
        _vs().put_bytes(f"{cid}/doc_{i}.pdf", f"%PDF-1.4 doc {i}".encode("utf-8"), content_type="application/pdf")
    assert len([k for k in fake_r2.objects if k.startswith(f"{cid}/")]) == 5

    res = client.delete(f"/api/v2/cases/{cid}")
    assert res.status_code == 200, res.text
    assert res.json()["deleted"] is True
    assert not any(k.startswith(f"{cid}/") for k in fake_r2.objects)
    assert len(fake_r2.list_calls) >= 3  # 5 objects with page_size=2 requires 3 pages
    assert not (_vs().vault_root() / cid).exists()

    # 2b. R2 deletion failure must NOT report success or delete DB rows
    failing_r2 = FakeR2Client(fail_delete=True)
    _enable_fake_r2(monkeypatch, failing_r2)
    cid2 = _new_civil_case(client)
    _vs().put_bytes(f"{cid2}/keep.pdf", b"%PDF-1.4 keep", content_type="application/pdf")

    res_fail = client.delete(f"/api/v2/cases/{cid2}")
    assert res_fail.status_code == 502, res_fail.text
    with SL() as db:
        assert db.get(CaseModel, cid2) is not None

    # 2c. R2 upload failure propagates loudly
    fail_put_r2 = FakeR2Client(fail_put=True)
    _enable_fake_r2(monkeypatch, fail_put_r2)
    with pytest.raises(RuntimeError, match="Simulated R2 put_object outage"):
        _vs().put_bytes(f"{cid2}/boom.pdf", b"data")

    # 2d. Account deletion wipes User, MagicToken, Cases, local vault, AND R2 objects
    acct_r2 = FakeR2Client(page_size=2)
    _enable_fake_r2(monkeypatch, acct_r2)
    email = "r2_delete_acct@example.com"
    req = client.post("/api/v2/auth/request-link", json={"email": email})
    assert req.status_code == 200
    ver = client.post("/api/v2/auth/verify", json={"email": email, "code": req.json()["dev_code"]})
    assert ver.status_code == 200
    acct_case_id = ver.json()["active_case_id"]
    _vs().put_bytes(f"{acct_case_id}/a.pdf", b"%PDF-1.4 a")
    _vs().put_bytes(f"{acct_case_id}/b.pdf", b"%PDF-1.4 b")
    _vs().put_bytes(f"{acct_case_id}/c.pdf", b"%PDF-1.4 c")

    del_acct = client.delete("/api/v2/auth/account")
    assert del_acct.status_code == 200, del_acct.text
    assert del_acct.json()["deleted"] is True
    assert not any(k.startswith(f"{acct_case_id}/") for k in acct_r2.objects)
    assert not (_vs().vault_root() / acct_case_id).exists()
    with SL() as db:
        assert db.query(UserModel).filter(UserModel.email == email).first() is None
        assert db.query(MagicTokenModel).filter(MagicTokenModel.email == email).first() is None
        assert db.get(CaseModel, acct_case_id) is None


def _make_pdf_bytes(text: str) -> bytes:
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    raw = doc.tobytes()
    doc.close()
    return raw


# 4. S08 receipt requirement
def test_s08_confirm_filed_requires_real_receipt_and_outside_app_stays_needs_proof(client, monkeypatch):
    from cf2 import machine as mach
    from cf2.db import SessionLocal as SL
    from cf2.models import Case as CaseModel, Filing as FilingModel

    fake_r2 = FakeR2Client()
    _enable_fake_r2(monkeypatch, fake_r2)
    cid = _new_civil_case(client, unlock_through="S08")
    client.post(f"/api/v2/cases/{cid}/edu/S08")

    # Direct confirm without receipt -> 422
    r_no_proof = client.post(f"/api/v2/cases/{cid}/stations/S08/confirm-filed", json={"filed_outside_app": False})
    assert r_no_proof.status_code == 422, r_no_proof.text

    # Filed outside app without receipt -> status="needs_proof", NOT "filed", S08 gate still blocked
    r_outside = client.post(
        f"/api/v2/cases/{cid}/stations/S08/confirm-filed",
        json={"filed_outside_app": True, "cause_number": "DC-26-10001"},
    )
    assert r_outside.status_code == 200, r_outside.text
    with SL() as db:
        fl = db.query(FilingModel).filter(FilingModel.case_id == cid, FilingModel.station_id == "S06").first()
        assert fl is not None
        assert fl.status == "needs_proof"
        assert mach.evaluate_gate(db, db.get(CaseModel, cid), "S08") != []

    # Uploading real receipt + County CIS (TRCP 78a) mirrors to R2, marks filed, and clears S08 gate
    r_rcpt = client.post(
        f"/api/v2/cases/{cid}/stations/S08/receipt",
        files={"file": ("efile_receipt.pdf", _make_pdf_bytes("eFileTexas Receipt Cause No. DC-26-10001"), "application/pdf")},
    )
    assert r_rcpt.status_code == 200, r_rcpt.text
    assert any(k.startswith(f"{cid}/receipt_") for k in fake_r2.objects)
    r_cis = client.post(
        f"/api/v2/cases/{cid}/stations/S08/companion",
        data={"doc_kind": "civil_case_info_sheet"},
        files={"file": ("cis_78a.pdf", _make_pdf_bytes("Civil Case Information Sheet TRCP 78a"), "application/pdf")},
    )
    assert r_cis.status_code == 200, r_cis.text
    with SL() as db:
        fl = db.query(FilingModel).filter(FilingModel.case_id == cid, FilingModel.station_id == "S06").first()
        assert fl is not None and fl.status == "filed" and fl.receipt_key
        assert mach.evaluate_gate(db, db.get(CaseModel, cid), "S08") == []


# 5. S09 return-of-service requirement
def test_s09_requires_return_of_service_before_answer_clock_or_green_gate(client, monkeypatch):
    from cf2 import machine as mach
    from cf2.db import SessionLocal as SL
    from cf2.models import Case as CaseModel, Clock as ClockModel

    fake_r2 = FakeR2Client()
    _enable_fake_r2(monkeypatch, fake_r2)
    cid = _new_civil_case(client, unlock_through="S09")
    client.post(f"/api/v2/cases/{cid}/edu/S09")

    served = (date.today() - timedelta(days=3)).isoformat()
    r_put = client.put(
        f"/api/v2/cases/{cid}/stations/S09",
        json={"method": "process_server", "served_on": served},
    )
    assert r_put.status_code == 200, r_put.text
    assert r_put.json()["answer_clock"] is None
    with SL() as db:
        assert db.query(ClockModel).filter(ClockModel.case_id == cid, ClockModel.station_id == "S09").first() is None
        missing = mach.evaluate_gate(db, db.get(CaseModel, cid), "S09")
        assert any("Return of Service" in m for m in missing)

    # Uploading Return of Service mirrors to R2, creates Answer clock, and clears S09 gate
    r_ret = client.post(
        f"/api/v2/cases/{cid}/stations/S09/return",
        files={"file": ("return_of_service.pdf", _make_pdf_bytes("Signed Return of Service TRCP 107"), "application/pdf")},
    )
    assert r_ret.status_code == 200, r_ret.text
    assert r_ret.json()["answer_clock"] is not None
    assert any(k.startswith(f"{cid}/return_") for k in fake_r2.objects)
    with SL() as db:
        assert db.query(ClockModel).filter(ClockModel.case_id == cid, ClockModel.station_id == "S09").first() is not None
        assert mach.evaluate_gate(db, db.get(CaseModel, cid), "S09") == []


# 6. Opposing Answer upload requirement
def test_opposing_answer_json_route_requires_uploaded_document(client):
    from cf2.db import SessionLocal as SL
    from cf2.models import Filing as FilingModel

    cid = _new_civil_case(client, unlock_through="S10")
    stamp = (date.today() - timedelta(days=1)).isoformat()

    # Without document reference -> 422
    r_bad = client.post(
        f"/api/v2/cases/{cid}/filings/opposing-answer",
        json={"file_stamp_date": stamp, "summary": "General denial"},
    )
    assert r_bad.status_code == 422, r_bad.text

    # With nonexistent document reference -> 422
    r_missing = client.post(
        f"/api/v2/cases/{cid}/filings/opposing-answer",
        json={"file_stamp_date": stamp, "receipt_key": f"{cid}/does_not_exist.pdf", "summary": "General denial"},
    )
    assert r_missing.status_code == 422, r_missing.text

    # With actual vault document -> 201 and stored receipt_key
    doc_key = f"{cid}/opposing_answer_stamped.pdf"
    _vs().put_bytes(doc_key, b"%PDF-1.4 Defendant Original Answer", content_type="application/pdf")
    r_ok = client.post(
        f"/api/v2/cases/{cid}/filings/opposing-answer",
        json={"file_stamp_date": stamp, "receipt_key": doc_key, "summary": "General denial"},
    )
    assert r_ok.status_code == 201, r_ok.text
    with SL() as db:
        fl = db.get(FilingModel, r_ok.json()["filing_id"])
        assert fl is not None and fl.status == "filed" and fl.receipt_key == doc_key


# 7. Completion without a judgment must NOT turn courtroom stage green
def test_case_closed_station_without_judgment_filing_is_not_complete(client):
    from cf2 import pipeline as pipe_mod
    from cf2.db import SessionLocal as SL
    from cf2.models import Case as CaseModel, Filing as FilingModel

    cid = _new_civil_case(client, unlock_through="S15")
    with SL() as db:
        c = db.get(CaseModel, cid)
        assert c is not None
        c.current_station = "CLOSED"
        db.commit()
        pipe = pipe_mod.derive_case_pipeline(db, c)
        courtroom = next(s for s in pipe["stages"] if s["id"] == "courtroom")
        assert courtroom["status"] != "done"

        # Adding a filed settlement/judgment turns courtroom stage done
        db.add(FilingModel(case_id=cid, station_id="S15", doc_type="signed_final_judgment", status="filed"))
        db.commit()
        pipe2 = pipe_mod.derive_case_pipeline(db, c)
        courtroom2 = next(s for s in pipe2["stages"] if s["id"] == "courtroom")
        assert courtroom2["status"] == "done"


# 8. Landing-first on bare "/" for new visitors + app shell on ?track=, ?app=, ?mode=demo, ?magic_token=
def test_routing_app_first_demo_magic_token_and_welcome(client):
    for path in ("/", "/welcome"):
        r_land = client.get(path)
        assert r_land.status_code == 200, f"{path}: {r_land.status_code}"
        assert "CourtForge" in r_land.text
        assert 'id="root"' not in r_land.text, f"{path} should serve landing page first for new visitors"

    for path in ("/?track=municipal", "/?app=1", "/?mode=demo", "/?magic_token=test-token-123"):
        r = client.get(path)
        assert r.status_code == 200, f"{path}: {r.status_code}"
        assert 'id="root"' in r.text, f"{path} did not serve the React app shell"


# 9. Pending facts remain unconfirmed until user explicitly accepts
def test_intake_extracted_facts_remain_pending_unconfirmed(client):
    from cf2.db import SessionLocal as SL
    from cf2.models import Fact as FactModel

    cid = _new_civil_case(client, unlock_through="S02")
    r = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={"text": "On March 5, 2026 I paid $2,500 to Acme Builders LLC for roof repair and they never showed up."},
    )
    assert r.status_code == 200, r.text
    with SL() as db:
        facts = db.query(FactModel).filter(FactModel.case_id == cid).all()
        assert len(facts) >= 1
        assert all(f.confirmed is False for f in facts)
