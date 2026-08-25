# Analysis JSON

顶层字段：`documents`、`parties`、`claims`、`issues`、`case_links`、`thematic_codes`、`review_items`、`excluded`、`findings`。除`findings`外均为对象数组。

`documents`至少包含：`document_id, case_group_id, case_name, case_number, document_type, judgment_date, court, court_level, province, city, cause, trial_level, procedure, requested_amount, recognized_amount, awarded_amount, currency, outcome, facts_summary, evidence_summary, reasoning_summary, legal_basis, source_file, source_locator, confidence, review_status`。

`claims`每项请求一行：`claim_id, document_id, claimant, claim_type, requested_amount, awarded_amount, currency, result, support_rate, reason, source_locator`。

`thematic_codes`：`document_id, variable, value, reason, excerpt, source_locator, confidence, user_confirmed, review_status`。低于0.90且未确认必须为`待复核`。

`case_links`：`document_id, case_group_id, linked_document_ids, basis, confidence, review_status`。只有高置信唯一关联可标`已确认`。

`findings`为对象，包含`summary`和可选`limitations`。金额用十进制数字或null；日期用`YYYY-MM-DD`或空字符串。
