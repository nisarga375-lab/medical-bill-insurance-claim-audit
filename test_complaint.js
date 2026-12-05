// Offline tests for the complaint-letter builder.  Run:  node test_complaint.js
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const ctx = { localStorage: { getItem: () => null }, document: {}, module: { exports: {} }, console };
vm.createContext(ctx);
for (const f of ["static/i18n.js", "static/complaint.js"]) vm.runInContext(fs.readFileSync(__dirname + "/" + f, "utf8"), ctx, { filename: f });
const { buildComplaint, complaintDate, complaintPolicyExcerpt } = ctx.module.exports;
const I18N = vm.runInContext("I18N", ctx);

const audit = {
  calculated_total: 4100, stated_total: 4000,
  items: [],
  findings: [
    { code: "arithmetic", severity: "review", line: 4, item: "Medicine", params: { entered: 1500, expected: 1400 } },
    { code: "duplicate", severity: "review", line: 3, item: "Blood test", params: { first: 2, line: 3 } },
    { code: "total_mismatch", severity: "review", line: null, item: "", params: { calc: 4100, stated: 4000, diff: -100 } },
  ],
};
const base = {
  lang: "en", level: "insurer", name: "Asha Rao", policyNo: "POL-123", claimNo: "CLM-9", insurer: "Acme Health", hospital: "City Care",
  billNo: "B-1001", billDate: "2026-11-20", contact: "9800000000", address: "Bengaluru",
  prior: { date: "2026-11-25", ref: "GR-77", outcome: "noreply", noCourt: true },
  relief: ["review", "itemised", "reply"], audit, policyText: "Co-pay 10%. Room rent limit 5000/day.",
  policyPoints: ["Please confirm whether the 10% co-payment applies to line 4."], today: new Date(2026, 11, 5),
};
let n = 0; const ok = (name, fn) => { fn(); n++; console.log("PASS", name); };

ok("insurer letter in English has findings, policy, ask, no placeholders", () => {
  const r = buildComplaint(base);
  assert.strictEqual(r.missing, 0);
  assert.match(r.text, /^Date: 5 December 2026/);
  assert.match(r.text, /Grievance Redressal Officer\nAcme Health/);
  assert.match(r.text, /Policy No\. POL-123, Claim No\. CLM-9/);
  assert.match(r.text, /bill no\. B-1001 dated 20 November 2026 for ₹4,000\.00/);
  assert.match(r.text, /1\. Line 4 \('Medicine'\): the bill shows ₹1,500\.00, but quantity × unit price comes to ₹1,400\.00/);
  assert.match(r.text, /2\. Line 3 \('Blood test'\) appears to repeat line 2/);
  assert.match(r.text, /3\. The listed items add up to ₹4,100\.00.*₹4,000\.00.*difference ₹100\.00\)/);
  assert.match(r.text, /Co-pay 10%/);
  assert.match(r.text, /1\. Please confirm whether the 10% co-payment applies to line 4\./);
  assert.match(r.text, /within the time prescribed by IRDAI/);
  assert.doesNotMatch(r.text, /earlier|prior|made a written complaint to the insurer/i);   // no escalation paragraph for level 1
  assert.doesNotMatch(r.text, /\{|\}|undefined|NaN/);
  assert.doesNotMatch(r.text, /fraud/i);
});
ok("never alleges fraud in either language", () => {
  for (const lang of ["en", "kn"]) for (const level of ["insurer", "irdai", "ombudsman"])
    assert.doesNotMatch(buildComplaint({ ...base, lang, level }).text, /fraud|ವಂಚನೆ|ಮೋಸ/i);
});
ok("IRDAI letter: verified address + escalation paragraph, no ombudsman court line", () => {
  const r = buildComplaint({ ...base, level: "irdai" });
  assert.match(r.text, /Sy\.No\.115\/1, Financial District, Nanakramguda, Gachibowli\nHyderabad – 500032/);
  assert.match(r.text, /on 25 November 2026 \(reference: GR-77\)\. The insurer has not replied.*escalating the matter to the IRDAI/);
  assert.match(r.text, /Direct the insurer to reply to me in writing/);
  assert.doesNotMatch(r.text, /no proceeding on this matter is pending/);
  assert.match(r.text, /My earlier complaint and the insurer's reply/);
});
ok("Ombudsman letter: Bengaluru office; court declaration only when ticked", () => {
  const yes = buildComplaint({ ...base, level: "ombudsman" });
  assert.match(yes.text, /Bengaluru Office \(Karnataka\)\nJeevan Soudha Building/);
  assert.match(yes.text, /oio\.bengaluru@cioins\.co\.in/);
  assert.match(yes.text, /no proceeding on this matter is pending/);
  const no = buildComplaint({ ...base, level: "ombudsman", prior: { ...base.prior, noCourt: false } });
  assert.doesNotMatch(no.text, /no proceeding on this matter is pending/);
  for (const o of ["rejected", "unsatisfied"]) assert.match(buildComplaint({ ...base, level: "ombudsman", prior: { ...base.prior, outcome: o } }).text, o === "rejected" ? /rejected my complaint|has rejected/ : /does not resolve/);
});
ok("empty fields become visible [placeholders] and are counted once each", () => {
  const r = buildComplaint({ ...base, name: "", policyNo: "", claimNo: "", insurer: "", hospital: "", billNo: "", billDate: "", contact: "", address: "" });
  assert.strictEqual(r.missing, 8);                       // claim number is optional
  for (const p of ["[Your full name]", "[Policy number]", "[Insurer name]", "[Hospital name]", "[Bill number]", "[Bill date]", "[Phone / email]", "[Your address]"])
    assert.ok(r.text.includes(p), p);
  assert.doesNotMatch(r.text, /Claim No\./);
  const esc = buildComplaint({ ...base, level: "irdai", prior: { date: "", ref: "", outcome: "noreply", noCourt: false } });
  assert.strictEqual(esc.missing, 2);
  assert.ok(esc.text.includes("[Date of your complaint]") && esc.text.includes("[Insurer's reference no.]"));
});
ok("Kannada letter is fully translated (no stray English template text) and keeps numbers/names", () => {
  const r = buildComplaint({ ...base, lang: "kn", policyPoints: ["ಸಹ-ಪಾವತಿ ಅನ್ವಯವಾಗುತ್ತದೆಯೇ?"] });
  assert.match(r.text, /^ದಿನಾಂಕ: 5 ಡಿಸೆಂಬರ್ 2026\n/);
  assert.match(r.text, /ಕುಂದುಕೊರತೆ ನಿವಾರಣಾ ಅಧಿಕಾರಿಗಳು\nAcme Health/);
  assert.match(r.text, /ಸಾಲು 4 \('Medicine'\)/);
  assert.match(r.text, /₹1,500\.00/);
  assert.match(r.text, /ಸಹ-ಪಾವತಿ ಅನ್ವಯವಾಗುತ್ತದೆಯೇ\?/);
  assert.match(r.text, /ತಮ್ಮ ವಿಶ್ವಾಸಿ,/);
  assert.doesNotMatch(r.text, /Dear|Sir|Yours|Enclosures|Subject:|Review the flagged/);
  const ph = buildComplaint({ ...base, lang: "kn", name: "" });
  assert.ok(ph.text.includes("[ನಿಮ್ಮ ಪೂರ್ಣ ಹೆಸರು]"));
});
ok("no findings / no policy / no relief selected fall back gracefully", () => {
  const r = buildComplaint({ ...base, audit: { items: [], calculated_total: 100, stated_total: null, findings: [{ code: "none", severity: "info", line: null, item: "", params: {} }] }, policyText: "  ", policyPoints: [], relief: [] });
  assert.match(r.text, /did not find calculation or repeated-item errors/);
  assert.match(r.text, /assess the above in line with the terms and conditions of my policy/);
  assert.match(r.text, /for ₹100\.00/);                    // falls back to the computed total when no total is printed
  assert.match(r.text, /1\. Review the flagged charges/);   // default relief
  assert.doesNotMatch(r.text, /With reference to my policy/);
  const none = buildComplaint({ ...base, audit: null });
  assert.doesNotMatch(none.text, /undefined|NaN/);
});
ok("long policy text is trimmed on a word boundary", () => {
  const ex = complaintPolicyExcerpt("word ".repeat(400));
  assert.ok(ex.length <= 705 && ex.endsWith("…") && !/wor…$/.test(ex));
  assert.strictEqual(complaintPolicyExcerpt("a\n\n\n\nb   c"), "a\n\nb c");
});
ok("dates: valid ISO only", () => {
  assert.strictEqual(complaintDate("2026-02-30", "en"), "");
  assert.strictEqual(complaintDate("", "en"), "");
  assert.strictEqual(complaintDate("garbage", "kn"), "");
  assert.strictEqual(complaintDate("2026-01-05", "en"), "5 January 2026");
});
ok("every i18n key the builder can use exists in both languages", () => {
  const keys = ["L_date","L_to","L_addr_insurer","L_addr_irdai","L_addr_ombudsman","L_subject","L_claimPart","L_salute","L_p1","L_prior_noreply","L_prior_rejected","L_prior_unsatisfied","L_esc_irdai","L_esc_ombudsman","L_p2","L_f_arithmetic","L_f_duplicate","L_f_total_mismatch","L_f_none","L_policy_intro","L_policy_none","L_policy_q","L_req","L_l_review","L_l_itemised","L_l_reassess","L_l_refund","L_l_reply_insurer","L_l_reply_other","L_caveat","L_nocourt","L_encl","L_close","L_sig_name","L_sig_policy","L_sig_contact","L_sig_address","ph_name","ph_policy","ph_insurer","ph_hospital","ph_billNo","ph_billDate","ph_contact","ph_address","ph_priorDate","ph_priorRef","encl_bill","encl_policy","encl_claim","encl_discharge","encl_prior","encl_audit"];
  for (const k of keys) for (const l of ["en", "kn"]) assert.ok(I18N[l][k], l + ":" + k);
});
console.log(n + " tests passed");
