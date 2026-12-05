# MediCheck AI — Medical Bill & Insurance Claim Audit Engine (v3)

Scan or upload a hospital bill and an insurance copy, screen the bill for signs it may not be genuine,
and get an audit report where **every bill line is green (no problem found) or red (please check)** —
in **English or Kannada (ಕನ್ನಡ)**.

## What's new in v3
- **IRDAI support section** (header link "IRDAI help", bottom of the page, English + Kannada). A three-step escalation ladder:
  1. the insurer's Grievance Redressal Officer, then 2. the **IRDAI Grievance Redressal Cell** (Bima Bharosa portal, toll-free 155255 / 1800 4254 732,
  complaints@irdai.gov.in, postal address), then 3. the **Insurance Ombudsman** (eligibility: 1-month wait, 1-year limit, ₹50 lakh cap, no parallel court case;
  Bengaluru office details). Also: six official links (all `https`, only `irdai.gov.in` / `policyholder.gov.in` / `cioins.co.in`), a "keep these ready" checklist and a scam caution.
  The links live in `IRDAI_LINKS` in `app.py`; their labels are in `static/i18n.js` (`irdai_link_<id>_t` / `_d`). A test enforces that only official domains are listed.
- **Complaint letter builder** (inside the report, after the audit). Pick who you are writing to (insurer / IRDAI / Ombudsman), fill in your details, and get a formal letter
  in English or Kannada that contains: your **audit findings** (arithmetic errors, repeated items, total mismatch, quoted with amounts), your **policy information**
  (the policy summary text, plus up to 3 AI-suggested questions that tie flagged items to terms such as co-pay or room-rent limits), the relief you ask for, a list of
  documents to attach, and — for IRDAI / Ombudsman — a paragraph about your earlier complaint to the insurer.
  Missing details show as `[square brackets]`. The letter is editable, and can be copied, downloaded as `.txt` or printed on its own.
  - **Privacy:** the letter is built entirely in your browser (`static/complaint.js`). Your name, policy number, contact details and address are never sent to the server or to Gemini.
  - The wording asks the recipient to *review and clarify*; it never alleges fraud. Hospital-authenticity warnings are not included in the letter.
  - The existing AI call (`/api/audit`) now also returns `ai.policy_points` (`{en: [...], kn: [...]}`); without an API key the letter still works and quotes your policy text.
- New tests: `test_complaint.js` (letter builder, run with `node test_complaint.js`) and three new checks in `test_app_logic.py` (official links, rendered section, English/Kannada string parity).

> Complaint-process facts (timelines, limits, addresses, phone numbers) were checked against IRDAI / policyholder.gov.in / cioins.co.in in December 2026.
> They can change — re-check the official sites before relying on them, and update `static/i18n.js` if they do.

## What's new in v2
- **Camera access** for both the hospital bill and the insurance copy (live camera dialog, multi-page, retake),
  plus file upload (JPG / PNG / WebP / PDF, up to 4 files, 5 MB each).
  On a phone over plain HTTP the app falls back to the phone's own camera app automatically.
- **Bill authenticity screening** ("Is this bill genuine?"). After scanning, Gemini reads the bill and the app runs checks:
  GSTIN format + official mod-36 checksum, bill date not in the future, bill number / hospital name / contact present,
  line items vs. printed total, editing-software traces in file metadata (EXIF / PDF producer), low resolution,
  and AI-spotted visual inconsistencies (mismatched fonts, pasted-over digits). Result: *No red flags* / *Needs verification* / *Suspicious signs*,
  with a "How to verify" checklist.
- **Green / red audit table.** Each line is green ✓ or red ✗ with the reason; the bill total row and findings are coloured too.
  (Icons and text accompany the colours, so it works for colour-blind users and in print.)
- **English / Kannada.** Switch language in the header or beside the Audit button. The whole interface and the report change instantly;
  the AI explanation and the appeal draft are generated in both languages in one call.
- The bill table now has an editable **printed amount** column so arithmetic mismatches (qty × unit price ≠ printed amount) are really detected.

## Setup (Windows PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
$env:GEMINI_API_KEY="YOUR_NEW_GEMINI_API_KEY"
py app.py
```
Open `http://127.0.0.1:5000`. Click **Load demo bill** → **Audit my bill** to see green and red rows without any API key
(AI reading/explanations need the key; the rule-based audit works without it).

Run the offline tests: `py test_app_logic.py` and `node test_complaint.js`

## Camera notes
- Browsers allow the live camera only on `localhost`/`127.0.0.1` or HTTPS. Allow the permission prompt.
- To test from your phone on the same Wi-Fi, run with `$env:HOST="0.0.0.0"` and open `http://<your-PC-IP>:5000`.
  Because that is plain HTTP, the **Use camera** button opens the phone's native camera instead (still works). Use HTTPS for the in-page camera.

## Important limitations (please read)
- **The authenticity check is a screening aid, not proof.** It cannot tell for certain that a bill is real or fake, and the app never says "fraud".
  Always confirm with the hospital using the phone number on its *official website* (not the one printed on the bill).
- Many Indian hospital services are GST-exempt, so a missing GSTIN is shown as "can't verify", not as a problem.
- OCR/AI reading can misread numbers — check the items filled into the table before auditing.
- Uploaded files are sent to the Gemini API to be read; this app does not store them (processed in memory). Cover names, phone numbers and policy numbers where possible.
  Do not deploy publicly without authentication, HTTPS, rate limiting, logging/privacy review.
- Matching item names are only *possible* duplicates; a service may genuinely have been repeated.
- Policy review is an AI explanation of the text supplied/read, not a coverage decision. AI output can be wrong — verify with the hospital/insurer.
- `app.py` defaults to `debug=False`; set `FLASK_DEBUG=1` for auto-reload while developing.

## Troubleshooting
- **"AI reading is not configured":** set `GEMINI_API_KEY` in the same PowerShell window that runs `py app.py`.
- **Model not found:** the default is `gemini-3.5-flash-lite`. Override with `$env:GEMINI_MODEL="<a model from Google AI Studio>"`.
- **Camera blocked:** click the lock icon in the address bar → allow Camera, or use **Upload file**.
- **Kannada looks broken:** make sure you are online (Noto Sans Kannada loads from Google Fonts) or that your OS has a Kannada font (Nirmala UI on Windows).
