# End-to-end suite for the n8n workflows

One command, nothing leaves the machine:

    tests/e2e/run.sh              # start the stack, run the tests, remove the stack
    tests/e2e/run.sh -k happy     # extra arguments go to pytest
    tests/e2e/run.sh smoke        # only the stack checks (imports, activation, fake server)
    tests/e2e/run.sh noagent      # only the tests that need FIELD_AGENT_PHONE empty (second stack)
    tests/e2e/run.sh up           # leave the stack running, then: python3 -m pytest tests/e2e
    tests/e2e/run.sh down         # remove it

Needs docker (compose plugin), python3 with `pytest`, and openssl. A plain run is two passes, one stack at a time: the whole suite, then a fresh stack with `FIELD_AGENT_PHONE`
empty for the tests marked `no_agent_env` (a missing staff number). Arguments such as `-k happy` run the first pass only.
A run takes several minutes.

## What is started (compose project `collections-e2e`)

| Container | Image | Network |
|---|---|---|
| postgres | postgres:16, `postgres/init` applied, data in tmpfs | internal |
| n8n | n8nio/n8n:2.20.6, workflows imported and published with the CLI | internal |
| fake | python:3.13-slim, `fake/server.py` | internal + edge |
| gate | python:3.13-slim, `fake/gate.py` | internal + edge |

The internal network has no route to the internet. `fake` carries the host names of the providers
(`api.twilio.com`, `api.razorpay.com`, `api.sarvam.ai`, `ai-gateway.e2e.test`, S3, Rekognition) as network
aliases and answers with a generated test certificate that n8n trusts (`NODE_EXTRA_CA_CERTS`). `gate`
relays one localhost port to n8n, the fake publishes its control port on localhost; both ports are random
and high. The database is reached with `docker exec ... psql`.

`prepare.py` writes `build/` (git-ignored): random secrets, the certificate, the copied workflows and the
credentials they reference. The n8n environment is the `n8n` environment of the real `docker-compose.yml`
filled with fake values, so a variable the workflows read but the compose file does not pass is missing in
the test too (reported by `test_00_stack.py`). The repository `.env` is never read.

## The fake provider server

Records every request (`GET /__control/requests?host=api.twilio.com`) and lets a test choose the answers
(`POST /__control/config`, see `DEFAULT_CONFIG` in `fake/server.py`): call outcome (`completed`,
`no-answer`, `busy`, `failed`), message failures, the transcript and the analysis results, AI failure,
Razorpay failure. `POST /__control/razorpay/set` marks a payment link paid or part paid. When n8n creates a
call the fake plays Twilio: it fetches the TwiML, answers `<Record>`/`<Gather>`, and sends the signed
recording and call-status callbacks to the URLs it was given (`GET /__control/callbacks` shows what n8n
answered). Like Razorpay it answers 400 to a payment link whose `reference_id` is over 40 characters or whose
`expire_by` is less than 15 minutes ahead.

## Tests

One module per item of "Done when" in `docs/superpowers/specs/2026-12-23-workflow-repair-design.md`:
`test_01_happy_path.py` ... `test_08_mandate_values.py`; `test_99_recipients.py` (item 9, sorts last on purpose: conftest waits
for n8n to go quiet after each test and collects every message, and this test matches each message to its recipient: the
approval request only to the supervisor, the tele-caller brief only to the tele-caller, dispatch details only to the field
agent, everything else only to the customer of the case under test); `test_00_stack.py` checks the stack and the fake.
Extra modules: `test_10_payment_replay.py`, `test_11_staff_numbers.py` (a missing agent number: the `no_agent_env` pass),
`test_12_long_loan_id.py` (64 character loan ids, link reference of at most 40 characters, 24 hour expiry),
`test_13_scripts.py` (the date text of the pre-due SMS and the setup scripts).

Waits are short through `PAYMENT_WAIT_SECONDS` (8) and `CALL_RETRY_MINUTES` (0.1); override with
`E2E_PAYMENT_WAIT_SECONDS` and `E2E_CALL_RETRY_MINUTES`.

Not covered: the scheduled workflows themselves (01, 02, 04, 10 daily runs: only the SQL of 01's due list and 04's exhausted-cases
list is run directly), an empty `INTERNAL_WEBHOOK_KEY` (needs a restart of n8n with another environment), a missing supervisor or
tele-caller number (only the agent number is covered), the real Lambda, Sarvam, Razorpay and Twilio.
