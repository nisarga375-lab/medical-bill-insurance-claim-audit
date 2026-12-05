"""Offline tests (no Gemini key or internet needed). Run:  py test_app_logic.py"""
import io
import app as m

def test_gstin():
    assert m.gstin_valid("27AAPFU0939F1ZV")          # known valid sample
    assert not m.gstin_valid("27AAPFU0939F1ZX")      # wrong checksum
    assert not m.gstin_valid("99ZZZZZ")              # wrong format
    assert not m.gstin_valid("")

def test_audit_green_red():
    a = m.audit_bill({"stated_total": 4000, "items": [
        {"name": "Consultation", "quantity": 1, "unit_price": 1000, "amount": 1000},
        {"name": "Blood test", "quantity": 1, "unit_price": 800, "amount": 800},
        {"name": "blood  TEST", "quantity": 1, "unit_price": 800, "amount": 800},
        {"name": "Medicine", "quantity": 2, "unit_price": 700, "amount": 1500}]})
    st = [r["status"] for r in a["items"]]
    assert st == ["ok", "flag", "flag", "flag"], st
    assert a["total_status"] == "flag" and a["flag_count"] == 3

def test_audit_all_green():
    a = m.audit_bill({"stated_total": 1800, "items": [
        {"name": "A", "quantity": 1, "unit_price": 1000, "amount": 1000},
        {"name": "B", "quantity": 2, "unit_price": 400, "amount": 800}]})
    assert all(r["status"] == "ok" for r in a["items"]) and a["total_status"] == "ok" and a["flag_count"] == 0
    assert a["findings"][0]["code"] == "none"

def good_extraction(**kw):
    ex = {"looks_like_medical_bill": True, "legible": True, "hospital_name": "City Care Hospital", "address_present": True,
          "phone": "080 2345 6789", "bill_number": "B-1001", "bill_date": "2025-01-10", "gstin": "27AAPFU0939F1ZV",
          "registration_number": "KPME/123", "stamp_or_signature_visible": True, "stated_total": 1800,
          "items": [{"name": "A", "quantity": 1, "unit_price": 1000, "amount": 1000}, {"name": "B", "quantity": 2, "unit_price": 400, "amount": 800}],
          "visual_flags": []}
    ex.update(kw)
    return m.normalise_bill(ex)

def verdict(ex):
    audit = m.audit_bill({"items": ex["items"], "stated_total": ex["stated_total"]})
    return m.build_authenticity(ex, [{"software": None, "has_meta": False, "width": 1600, "mime": "image/jpeg"}], audit)

def test_authenticity_verdicts():
    assert verdict(good_extraction())["verdict"] == "consistent"
    assert verdict(good_extraction(gstin="27AAPFU0939F1ZX"))["verdict"] == "suspicious"
    assert verdict(good_extraction(bill_date="2099-01-01"))["verdict"] == "suspicious"
    assert verdict(good_extraction(looks_like_medical_bill=False))["verdict"] == "suspicious"
    assert verdict(good_extraction(stated_total=9999))["verdict"] == "verify"
    assert verdict(good_extraction(visual_flags=[{"en": "x", "kn": "y"}]))["verdict"] == "verify"
    assert verdict(good_extraction(bill_number=None))["verdict"] == "verify"

def test_file_sniffing_and_metadata():
    from PIL import Image
    assert m.sniff_mime(b"\xff\xd8\xff\xe0abc") == "image/jpeg" and m.sniff_mime(b"MZ\x90\x00") is None
    buf = io.BytesIO(); img = Image.new("RGB", (800, 600), "white"); ex = img.getexif(); ex[305] = "Adobe Photoshop 25"
    img.save(buf, "JPEG", exif=ex)
    info = m.inspect_file(buf.getvalue(), "image/jpeg")
    assert info["software"] and info["width"] == 800
    pdf = b"%PDF-1.4 /Producer (Sejda 5.1) /Creator (x)"
    assert m.inspect_file(pdf, "application/pdf")["software"].lower() == "sejda"

def test_routes_with_mocked_gemini():
    from PIL import Image
    c = m.app.test_client()
    buf = io.BytesIO(); Image.new("RGB", (900, 700), "white").save(buf, "JPEG")
    img = buf.getvalue()
    # no API key -> clear error code
    m.os.environ.pop("GEMINI_API_KEY", None)
    r = c.post("/api/extract", data={"kind": "bill", "files": (io.BytesIO(img), "b.jpg")}, content_type="multipart/form-data")
    assert r.status_code == 503 and r.json["error_code"] == "ai_off"
    # bad file type is rejected even if named .jpg
    m.os.environ["GEMINI_API_KEY"] = "test"
    r = c.post("/api/extract", data={"kind": "bill", "files": (io.BytesIO(b"not an image"), "b.jpg")}, content_type="multipart/form-data")
    assert r.status_code == 400 and r.json["error_code"] == "bad_file"
    # mocked Gemini
    m.call_gemini_json = lambda contents: {**good_extraction(), "visual_flags": [{"en": "Mismatched font in total", "kn": "ಒಟ್ಟು ಮೊತ್ತದಲ್ಲಿ ಹೊಂದದ ಅಕ್ಷರಶೈಲಿ"}]}
    r = c.post("/api/extract", data={"kind": "bill", "files": (io.BytesIO(img), "b.jpg")}, content_type="multipart/form-data")
    assert r.status_code == 200 and r.json["authenticity"]["verdict"] == "verify", r.json
    r = c.post("/api/extract", data={"kind": "insurance", "files": (io.BytesIO(img), "i.jpg")}, content_type="multipart/form-data")
    m.call_gemini_json = lambda contents: {"is_insurance_document": True, "legible": True, "insurer_name": "Acme", "policy_text": "Co-pay 10%"}
    r = c.post("/api/extract", data={"kind": "insurance", "files": (io.BytesIO(img), "i.jpg")}, content_type="multipart/form-data")
    assert r.json["policy_text"].startswith("Insurer: Acme")
    # audit returns both languages
    m.call_gemini_json = lambda contents: {"findings_en": ["a"], "draft_en": "d", "findings_kn": ["ಅ"], "draft_kn": "ಡ"}
    r = c.post("/api/audit", json={"items": [{"name": "X", "quantity": 1, "unit_price": 5, "amount": 5}], "stated_total": 5})
    assert r.json["ai"]["explanation"]["kn"].startswith("• ಅ") and r.json["ai"]["status"] == "ok"
    assert r.json["ai"]["policy_points"] == {"en": [], "kn": []}          # older-style AI reply still works
    # policy points feed the complaint letter; junk is dropped and the list is capped at 3
    m.call_gemini_json = lambda contents: {"findings_en": ["a"], "draft_en": "d", "findings_kn": ["ಅ"], "draft_kn": "ಡ",
                                           "policy_points_en": ["Does the 10% co-pay apply to line 2?", "", {"x": 1}, "b", "c", "d"],
                                           "policy_points_kn": "not a list"}
    r = c.post("/api/audit", json={"items": [{"name": "X", "quantity": 1, "unit_price": 5, "amount": 5}], "policy_text": "Co-pay 10%"})
    assert r.json["ai"]["policy_points"]["en"] == ["Does the 10% co-pay apply to line 2?", "b", "c"]
    assert r.json["ai"]["policy_points"]["kn"] == []
    m.os.environ.pop("GEMINI_API_KEY", None)
    r = c.post("/api/audit", json={"items": [{"name": "X", "quantity": 1, "unit_price": 5, "amount": 5}]})
    assert r.json["ai"]["status"] == "not_configured" and r.json["ai"]["appeal"]["kn"]
    assert r.json["ai"]["policy_points"] == {"en": [], "kn": []}


def test_irdai_links_are_official_https():
    from urllib.parse import urlparse
    assert m.IRDAI_LINKS, "IRDAI link list must not be empty"
    ids = [l["id"] for l in m.IRDAI_LINKS]
    assert len(ids) == len(set(ids)) and "bima" in ids
    for l in m.IRDAI_LINKS:
        u = urlparse(l["url"])
        host = (u.hostname or "").lower()
        assert u.scheme == "https", l
        assert host == m.OFFICIAL_HOSTS[0] or any(host == h or host.endswith("." + h) for h in m.OFFICIAL_HOSTS), l

def test_irdai_section_is_rendered():
    html = m.app.test_client().get("/").get_data(as_text=True)
    assert 'id="irdai"' in html and 'id="complaintPanel"' in html
    for l in m.IRDAI_LINKS:
        assert f'href="{l["url"]}"' in html, l
        assert 'target="_blank" rel="noopener noreferrer"' in html
    assert "bimabharosa.irdai.gov.in" in html and "155255" in html and "complaints@irdai.gov.in" in html
    assert "complaint.js" in html

def test_irdai_text_exists_in_both_languages():
    import re
    src = open(m.os.path.join(m.os.path.dirname(__file__), "static", "i18n.js"), encoding="utf-8").read()
    en_blk, kn_blk = src.split("\nkn: {", 1)
    key = lambda blk: set(re.findall(r"^\s{2}([A-Za-z_0-9]+):", blk, re.M)) | set(re.findall(r",\s([A-Za-z_0-9]+):\"", blk))
    assert key(en_blk) == key(kn_blk), key(en_blk) ^ key(kn_blk)
    html = open(m.os.path.join(m.os.path.dirname(__file__), "templates", "index.html"), encoding="utf-8").read()
    used = set(re.findall(r'data-i18n(?:-ph|-label)?="([A-Za-z_0-9]+)"', html))
    used |= {f"irdai_link_{l['id']}_{x}" for l in m.IRDAI_LINKS for x in "td"}
    assert used - key(en_blk) == set(), used - key(en_blk)

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("PASS", n)
