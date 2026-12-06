What did you change?
This response is sent separately from your original submission notes, so the steward can see exactly how you addressed the request.

Fixed two escrow issues in contracts/freelance_escrow.py. Criteria are no longer truncated: _criteria_items returns every stored line, add_milestone rejects a 13th criterion, and judge_milestone refuses a stored milestone whose criteria do not fit in one pass, so no stored criterion is skipped at payment. The client can no longer postpone recovery for delivered work: recovery_deadline (delivery_deadline + 14 days) is stored at creation, extend_deadline cannot pass it and is rejected after submission, and only request_extension plus approve_extension (freelancer) move the deadline and window together. Tests: 13 criteria are rejected, and an unreadable page still reaches its recovery window despite a 400-day client extension (split 50/50). Verified in direct mode (35 tests) and on studionet; the deployment record is updated.

0/1000
