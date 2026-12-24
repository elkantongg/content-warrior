# Composer: sending the same words again after a lost answer (task #180)

Contract: `docs/CONVERSATION_COMPOSER_ACCEPTANCE.md` CC7/CC7a, CC9. Criteria written BEFORE any run. Synthetic data only.
No server, stored-data or approval change.

Defect: the message ids a send is judged against were those known when the page was drawn. After a lost answer and an
unlock, the second send of the same words met two new matching rows and was called "Outcome unknown".

Repair: unlocking first reads the conversation (read only) and judges the next send against that history.

## Criteria (`tests/test_composer_resend_browser.py`, real page)
- R1. A stored send whose answer is lost, unlock, the same words sent again: the page shows the second send as sent (words
  cleared, no "Outcome unknown"). Two user rows are stored, two POSTs made. Fails without the repair.
- R2. One lost answer alone shows "Outcome unknown", offers the read-only check, and nothing is sent again by itself.
- R3. When the second answer is lost too, the second send is "Outcome unknown".
- R4. If the read at unlock fails, the message stays locked, nothing is sent, and unlocking can be tried again.
- R6 (added after QA, before its run). Unticking the acknowledgement while the unlock read is in flight keeps the
  message locked; ticking it again allows unlocking.
- R5. `tests/test_conversation_composer_browser.py` passes unchanged.

## Limits
- Unlocking now needs a successful read. While the conversation cannot be read, the words stay locked (still visible);
  reloading the page reads it afresh.
- If the server stores the first message only after the read at unlock, the second send still finds two matching rows and
  says "Outcome unknown".
- Messages added by another tab after the read are not distinguished (existing CC7a limit).
