"""Generates 6 realistic, zero-PII-real-person, edge-case-packed discovery folders (1 per judicial track).

Output directory: <repo_root>/discovery_test_packs/<track_name>/
Files include: multi-page PDFs, landscape PDFs, scanned image-only PDFs, password-encrypted PDFs,
PNG photos, CSV ledgers, TXT logs, and synthetic SSN/Card/DOB PII traps to stress-test every room.
"""
from __future__ import annotations

from pathlib import Path
import struct
import zlib

import pymupdf as fitz


REPO_ROOT = Path(__file__).resolve().parents[2]
PACKS_ROOT = REPO_ROOT / "discovery_test_packs"


def _make_pdf(
    pages: list[tuple[str, bool]],  # (text, is_landscape)
    password: str | None = None,
) -> bytes:
    doc = fitz.open()
    for text, is_landscape in pages:
        w, h = (792, 612) if is_landscape else (612, 792)
        p = doc.new_page(width=w, height=h)
        if text:
            p.insert_textbox(fitz.Rect(54, 54, w - 54, h - 54), text, fontsize=11)
    if password:
        raw = doc.tobytes(
            encryption=fitz.PDF_ENCRYPT_AES_256,
            user_pw=password,
            owner_pw=password + "_owner",
        )
    else:
        raw = doc.tobytes(deflate=True)
    doc.close()
    return raw


def _make_minimal_png(width: int = 320, height: int = 200, rgb: tuple[int, int, int] = (42, 54, 72)) -> bytes:
    """Pure-Python valid PNG generator (zero Pillow dependency needed)."""
    r, g, b = rgb
    raw_rows = b"".join(b"\x00" + bytes([r, g, b]) * width for _ in range(height))

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw_rows, 6))
        + _chunk(b"IEND", b"")
    )


def _make_image_only_pdf(rgb: tuple[int, int, int] = (28, 36, 48)) -> bytes:
    """Creates a scanned/image-only PDF with ZERO selectable text layer."""
    png = _make_minimal_png(400, 260, rgb)
    doc = fitz.open()
    p = doc.new_page(width=612, height=792)
    p.insert_image(fitz.Rect(72, 120, 540, 480), stream=png)
    raw = doc.tobytes(deflate=True)
    doc.close()
    return raw


def generate_all_packs(out_root: Path = PACKS_ROOT) -> dict[str, list[Path]]:
    out_root.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, list[Path]] = {}

    def _write(track: str, fname: str, data: bytes) -> Path:
        folder = out_root / track
        folder.mkdir(parents=True, exist_ok=True)
        fp = folder / fname
        fp.write_bytes(data)
        manifest.setdefault(track, []).append(fp)
        return fp

    # 1. CIVIL DEFENSE (Texas TRCP) — Debt Defense w/ PII Trap + Landscape Ledger + PNG Receipt
    _write(
        "01_civil_defense_tx",
        "01_Original_Credit_Contract.pdf",
        _make_pdf([
            ("CREDIT ACCOUNT AGREEMENT (SYNTHETIC TEST)\nExecuted: 2024-05-12\nAccount Holder: Morgan Ellis\nCreditor: Harborview Collections LLC\nOriginal Principal: $3,200.00\nGoverning Law: Texas.", False),
            ("PAGE 2 — PAYMENT TERMS & NOTICE CLAUSE\nLast Verified Payment: 2025-11-04 in the amount of $450.00.\nDispute Notice Address: P.O. Box 9001, Austin, TX.", False),
        ]),
    )
    _write(
        "01_civil_defense_tx",
        "02_Bank_Statement_PII_TRAP.pdf",
        _make_pdf([
            ("MONTHLY BANK STATEMENT (SYNTHETIC PII STRESS FILE)\nDate: 2025-11-04\nCustomer: Morgan Ellis\nSSN: 123-45-6789\nCard Ending: 4532-1122-3344-5566\nCleared Payment to Harborview: $450.00\nEnding Balance: $1,840.25", False),
        ]),
    )
    _write(
        "01_civil_defense_tx",
        "03_Account_Ledger_Landscape.pdf",
        _make_pdf([
            ("WIDE ACCOUNT RECONCILIATION LEDGER (LANDSCAPE ORIENTATION TEST)\n2025-09-01 | Charge | $1,200.00\n2025-10-01 | Payment | $450.00\n2025-11-04 | Payment | $450.00 | Confirmed Cleared", True),
        ]),
    )
    _write(
        "01_civil_defense_tx",
        "04_Certified_Dispute_Receipt_Photo.png",
        _make_minimal_png(360, 240, (44, 72, 58)),
    )

    # 2. CIVIL PLAINTIFF (California CCP) — Auto Repair Breach + Photo + Certified Demand
    _write(
        "02_civil_plaintiff_ca",
        "01_Written_Repair_Warranty_Estimate.pdf",
        _make_pdf([
            ("SUMMIT AUTO REPAIR INC. — WRITTEN ESTIMATE & WARRANTY\nDate: 2026-01-19\nCustomer: Devon Brooks\nTransmission Rebuild Total Paid: $4,875.50\n12-Month / 12,000-Mile Written Parts & Labor Warranty.", False),
        ]),
    )
    _write(
        "02_civil_plaintiff_ca",
        "02_Certified_Demand_Letter.pdf",
        _make_pdf([
            ("CERTIFIED DEMAND FOR WARRANTY PERFORMANCE\nDate: 2026-02-08\nFrom: Devon Brooks (Plaintiff)\nTo: Summit Auto Repair Inc.\nVehicle failed 14 days after delivery. Independent inspection estimate: $5,120.00.", False),
        ]),
    )
    _write(
        "02_civil_plaintiff_ca",
        "03_Damaged_Transmission_Photo.png",
        _make_minimal_png(400, 260, (86, 48, 42)),
    )

    # 3. BUSINESS / COMMERCIAL LITIGATION (Federal FRCP) — Encrypted PDF + CSV Ledger + Email Chain
    _write(
        "03_business_litigation_fed",
        "01_Master_Services_Agreement_LOCKED.pdf",
        _make_pdf(
            [("CONFIDENTIAL MASTER SERVICES AGREEMENT\nDated: 2025-06-15\nContract Value: $128,450.00", False)],
            password="secret-lock-test",
        ),
    )
    _write(
        "03_business_litigation_fed",
        "02_Shipping_Manifest_MultiPage.pdf",
        _make_pdf([
            ("NORTHSTAR LOGISTICS LLC — FREIGHT MANIFEST\nShipment Date: 2026-02-02\nInvoice #NS-4410 | Amount: $64,225.00\nSigned Receiving Dock Timestamp: 2026-02-02 14:18 UTC.", False),
            ("MANIFEST PAGE 2 — SECOND TRANCHE\nShipment Date: 2026-02-11\nInvoice #NS-4499 | Amount: $64,225.00\nTotal Contract Billings: $128,450.00.", False),
        ]),
    )
    _write(
        "03_business_litigation_fed",
        "03_Invoice_Reconciliation_Ledger.csv",
        (
            "date,invoice_no,description,amount,status\n"
            "2026-02-02,NS-4410,Tranche 1 Freight,$64225.00,DELIVERED_UNPAID\n"
            "2026-02-11,NS-4499,Tranche 2 Freight,$64225.00,DISPUTED\n"
        ).encode("utf-8"),
    )
    _write(
        "03_business_litigation_fed",
        "04_Email_Chain_Delivery_Dispute.txt",
        (
            "From: ops@redlinefreight.example\n"
            "Date: 2026-02-15\n"
            "Subject: Re: Invoice NS-4410 ($64,225.00)\n\n"
            "We claim Shipment NS-4410 never arrived before 2026-02-14 (contradicted by signed dock receipt dated 2026-02-02).\n"
        ).encode("utf-8"),
    )

    # 4. FAMILY LAW (Texas TRCP) — DOB + Account PII Trap + Parenting Calendar
    _write(
        "04_family_law_tx",
        "01_Financial_Disclosure_PII_TRAP.pdf",
        _make_pdf([
            ("SWORN FINANCIAL INVENTORY (SYNTHETIC PII STRESS FILE)\nDate: 2026-01-25\nPetitioner: Avery Chen | Respondent: Jordan Chen\nChild Date of Birth: 04/12/2019\nJoint Checking Account No: 9988776655\nMonthly Net Income: $5,400.00 | Childcare Expense: $920.00", False),
        ]),
    )
    _write(
        "04_family_law_tx",
        "02_Parenting_Time_Log.txt",
        (
            "PARENTING EXCHANGE LOG (SYNTHETIC)\n"
            "2026-01-10: Scheduled 6:00 PM exchange completed on time.\n"
            "2026-01-24: School pickup confirmed by attendance ledger.\n"
            "2026-02-07: Medical copay paid $85.00 (receipt attached).\n"
        ).encode("utf-8"),
    )
    _write(
        "04_family_law_tx",
        "03_Childcare_Payment_Receipt.pdf",
        _make_pdf([
            ("BRIGHTSTEPS CHILDCARE RECEIPT\nDate: 2026-02-01\nMinor Initials: L.C.\nTuition Paid by Avery Chen: $920.00\nStatus: PAID IN FULL.", False),
        ]),
    )

    # 5. CRIMINAL DEFENSE (Federal FRCP / Constitutional) — Image-Only Scan + Alibi Receipt + Report
    _write(
        "05_criminal_defense_fed",
        "01_Incident_Report_Summary.pdf",
        _make_pdf([
            ("INCIDENT REPORT #IR-2026-8841 (SYNTHETIC TEST)\nIncident Date: 2026-03-04\nOfficer Narrative asserts suspect present at 400 Main St at 21:15.\nNote: Bodycam recording #BC-19 requested under Brady v. Maryland.", False),
        ]),
    )
    _write(
        "05_criminal_defense_fed",
        "02_Timestamped_Alibi_Receipt.pdf",
        _make_pdf([
            ("WESTSIDE GROCERY & FUEL — POINT OF SALE RECEIPT\nDate: 2026-03-04 | Time: 21:14 Local (18 miles from 400 Main St)\nTotal Paid: $42.18\nCardholder Verified in Person (CCTV Retention Notice Sent).", False),
        ]),
    )
    _write(
        "05_criminal_defense_fed",
        "03_Scanned_Witness_Statement_IMAGE_ONLY.pdf",
        _make_image_only_pdf((62, 58, 44)),
    )
    _write(
        "05_criminal_defense_fed",
        "04_Bodycam_Metadata_Log.txt",
        (
            "BODYCAM & DISPATCH TIME LOG\n"
            "2026-03-04 21:12: Dispatch call received.\n"
            "2026-03-04 21:19: Officer arrives on scene (4-minute gap vs report).\n"
        ).encode("utf-8"),
    )

    # 6. ADMINISTRATIVE / AGENCY APPEAL (Universal U.S. Fallback) — Determination + Ledger + Appeal
    _write(
        "06_administrative_us_univ",
        "01_Agency_Notice_of_Determination.pdf",
        _make_pdf([
            ("STATE HOUSING & BENEFITS AUTHORITY — NOTICE OF DETERMINATION\nNotice Date: 2026-03-10\nClaimant: Casey Morales | Claim ID: ADM-77410\nMonthly Voucher Subsidy Disputed: $1,120.00\nWritten Hearing Request MUST be postmarked within 15 days of Notice Date.", False),
        ]),
    )
    _write(
        "06_administrative_us_univ",
        "02_Benefit_Ledger_Reconciliation.csv",
        (
            "date,entry,agency_figure,bank_confirmed\n"
            "2026-01-01,Monthly Subsidy,$1120.00,$1120.00\n"
            "2026-02-01,Monthly Subsidy,$1120.00,$0.00\n"
            "2026-03-01,Monthly Subsidy,$1120.00,$0.00\n"
        ).encode("utf-8"),
    )
    _write(
        "06_administrative_us_univ",
        "03_Certified_Hearing_Request.pdf",
        _make_pdf([
            ("TIMELY WRITTEN REQUEST FOR ADMINISTRATIVE HEARING\nDate: 2026-03-18\nClaimant: Casey Morales\nCertified Mail Tracking: 9400-1000-0000-0000-0001\nRequests full Agency File and Voucher Ledger Audit ($2,240.00 unpaid).", False),
        ]),
    )

    return manifest


if __name__ == "__main__":
    out = generate_all_packs()
    for track, files in out.items():
        print(f"{track}: {len(files)} files")
        for f in files:
            print(f"  - {f.name} ({f.stat().st_size:,} bytes)")
