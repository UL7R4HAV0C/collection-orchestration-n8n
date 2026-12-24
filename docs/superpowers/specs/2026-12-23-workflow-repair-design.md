# Workflow repair: design and acceptance criteria

Goal: a bounced case can travel from PRE_DUE to CLOSED on a local machine without curl, every inbound
request is checked, and nothing is reported as done unless it happened.

## Rules for every workflow

1. **SQL uses parameters.** Postgres nodes use `$1, $2` with `options.queryReplacement` as one array
   expression. No `{{ }}` inside SQL text.
2. **One case row.** A loan can have several EMI cycles. Updates target the newest row:
   `WHERE id = (SELECT id FROM case_state WHERE loan_id = $1 ORDER BY emi_due_date DESC NULLS LAST, created_at DESC LIMIT 1)`.
   Later nodes read fields by explicit node reference or `RETURNING`, never from an UPDATE without it.
3. **A paid case stays paid.** Bounce, voice, OCR and field steps change a case only from the statuses that
   may precede them. COLLECTED, REHAB_ALLOCATED, NACH_REREGISTERED, NEXT_CYCLE and CLOSED count as paid.
4. **Twilio failures do not stop a case.** Twilio nodes continue on error and the outcome is logged.
5. **Events are logged** to a new table `case_events (id bigserial, loan_id, kind, detail, ok boolean,
   created_at)`: kinds `sms`, `whatsapp`, `call`, `payment_link`, `payment`, `field`, `analysis`, `mandate`,
   `debit`. `detail` is one plain sentence for staff, such as "Payment link sent by SMS". No phone numbers.
6. **No message goes to the wrong person.** Staff messages use `SUPERVISOR_PHONE`, `TELE_CALLER_PHONE` and
   `field_agents.phone` (or `FIELD_AGENT_PHONE`). If the number is missing, skip the message and log it with
   ok=false. Never fall back to the customer's number. WhatsApp uses `TWILIO_WHATSAPP_NUMBER`.

## Inbound requests

| Webhook | Method | Check |
|---|---|---|
| nach-bounce, nach-success, supervisor-approve, field-collected, emandate-submitted, trigger-next-cycle | POST JSON | header `x-internal-key` equals `INTERNAL_WEBHOOK_KEY`; reject if the variable is empty |
| twiml/*, whatsapp-inbound, recording and call-status callbacks | POST form | `X-Twilio-Signature` verified with `TWILIO_AUTH_TOKEN` against `WEBHOOK_URL` + path + query |
| razorpay-payment | POST JSON | do not trust the body: fetch the payment link from Razorpay with our keys; accept only `paid` and the full amount, and take the loan from the stored link or its notes |

Rejected requests answer 401 or 403 and change nothing. A media or recording URL is fetched only from
`https://api.twilio.com`. The orchestrator's public webhooks go away; other workflows call it directly.

## Behaviour

- **03 bounce:** answers as soon as the case is BOUNCED, creates the payment link, sends the SMS, saves the
  link, then starts the orchestrator itself. A case that is not PRE_DUE answers 409 and creates no link.
  The backend makes one call.
- **00 orchestrator:** waits the payment window (`PAYMENT_WAIT_SECONDS`, default 60), keeps `loan_id`, stops
  if paid, otherwise starts the voice call.
- **04 voice:** works when started by the orchestrator or the schedule. Twilio reports the final call status
  to a callback. No answer: retry after `CALL_RETRY_MINUTES` (default 120), at most 3 calls, then field
  recommendation. A seized account gets the alternate payment link.
- **05 screenshot:** matches the sender's open bounced case; if several match, uses the newest bounce.
- **06 field:** the supervisor SMS links to `DASHBOARD_URL/cases/{loan_id}/approve`, not to a webhook.
  Approval works only from FIELD_PENDING.
- **07 collection:** unique receipt number; works only from FIELD_DISPATCHED.
- **08 analysis:** if the AI service fails, the case still reaches REHAB_ALLOCATED with
  `ai_resolution_path = 'MANUAL_REVIEW'` and an honest summary.
- **09 mandate:** saves the bank, last four digits, mandate type and caller name that were sent, sets
  `next_cycle_due_date` to one month after the EMI date.
  After a failed debit it moves one month past the date that failed, and `next_cycle_nach_result` goes back
  to PENDING.
- **10 next debit:** `{loan_id}` sends that loan's reminder; the daily run uses `next_cycle_due_date`.
  `nach-success` with status SUCCESS closes the case. Any other status records FAILED and returns the case to
  REHAB_ALLOCATED.
- **02 / tele call:** the pre-due script plays once. A new `twiml/mandate-help` serves Call Customer: it dials
  `TELE_CALLER_PHONE` when set, otherwise plays a short message.

## Backend contract

`POST /webhook/<path>` with JSON and the `x-internal-key` header. Field names: `loan_id`, `supervisor`, `bank`,
`account_last4`, `mandate_type`, `tele_caller`, `return_code`, `amount`, `status`. Responses arrive within 10
seconds.

## Not in this repair

Different journeys per failure reason, a conversational voice bot, bank e-mandate submission, staff login,
Lambda redeployment and AWS key rotation.

## Done when

An isolated stack (own Postgres and n8n 2.20.6, no internet, fake Twilio/Razorpay/Sarvam/AI) passes:

1. Happy path: PRE_DUE to CLOSED using only the backend contract and signed Twilio callbacks.
2. Paying online during the wait: no voice call, case is not dragged back.
3. No answer three times: field recommendation.
4. Seized account: alternate link is sent.
5. AI failure: MANUAL_REVIEW.
6. Failed next debit: not closed.
7. Missing or wrong key, bad signature, forged payment, SQL text in every field: refused, database unchanged.
8. Mandate form values are stored as sent.
9. The fake Twilio saw no message to an unexpected number.
