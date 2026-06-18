# NIDS On-Site — Stakeholder Question List

Fill answers during the session. Copy to `QUESTIONS_ANSWERED.md` when done.

## A. Data scope and splits

- [ ] How many workbook files constitute the full extract? Naming convention for master vs supply vs 10-day slice?
  - **Answer:**
- [ ] Exact reporting period (start/end) for each file?
  - **Answer:**
- [ ] Is **10-day** granularity in `공급내역기준연월`, `공급일자`, or another field?
  - **Answer:**
- [ ] Refresh cadence (daily, monthly, ad hoc)?
  - **Answer:**
- [ ] Are top7-like subsets representative of national schema?
  - **Answer:**

## B. Schema and dictionary

- [ ] Canonical supply tab name: `공급내역 실제자료` or `공급내역 보고자료` (or other)?
  - **Answer:**
- [ ] Columns added or deprecated since official dictionaries?
  - **Answer:**
- [ ] Why is master `제조원국가` empty — production rule or extract limitation?
  - **Answer:**
- [ ] Will `유효기간` / license expiry be populated in production master?
  - **Answer:**

## C. Join and identity

- [ ] Confirm 3-key composite: `(의료기기품목일련번호, 모델일련번호, UDI-DI 일련번호)`?
  - **Answer:**
- [ ] Float-formatted IDs (e.g. `1212681.0`) — export artifact?
  - **Answer:**
- [ ] Can one UDI-DI map to multiple licenses (join inflation)?
  - **Answer:**

## D. Modeling semantics

- [ ] `공급형태` / `공급구분`: rules for null/zero pricing on B2B vs hospital rows?
  - **Answer:**
- [ ] `공급단가` outliers (barcode in price field) — upstream validation?
  - **Answer:**
- [ ] `폐기` rows: receivers should always be null?
  - **Answer:**
- [ ] `사용기한` vs `제조연월`: authoritative field for shelf-life?
  - **Answer:**

## E. External data

- [ ] Timeline for **급여청구**, **조달납품**, **업체정보** extracts?
  - **Answer:**
- [ ] Join keys to reimbursement (`요양급여코드`, institution codes)?
  - **Answer:**
- [ ] PII redaction rules before external feeds?
  - **Answer:**

## F. Operations and handoff

- [ ] Approved way to remove analysis results (USB, print, verbal, minutes)?
  - **Answer:**
- [ ] RAM/disk limits on analysis PC?
  - **Answer:**
- [ ] Can NIDS IT dry-run `run.bat --smoke` before visit?
  - **Answer:**

