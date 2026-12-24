# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

React and TypeScript, required by the owner. The rest is delegated: Vite, TanStack Router, TanStack Query, Radix primitives and hand-written CSS on design tokens. HeroUI and Tailwind are retired.

## Users

Inferred from the workflows and pages; the owner delegated this decision.

- Collections supervisors: decide which cases need a person now, and approve or refuse sending a field agent.
- Tele-callers: call a customer whose bank mandate failed and record the new mandate.
- Operations staff: check that the n8n automations ran.
- Secondary: clients and investors watching one case move through the whole process.

## Product Purpose

When a loan instalment (EMI) bounces, automated steps contact the customer, find out why, verify the evidence, arrange cash collection and set up a new bank mandate so the next instalment clears. The dashboard shows where every case stands and stops at the points where a person must decide. Success means the overdue EMI is collected and the next debit goes through.

## Positioning

It finds out why the payment failed, in the customer's own words and from their bank's message, and repairs the mandate instead of only chasing the missed amount.

## Operating Context

- Indian lending: amounts in rupees with lakh grouping, NACH bank mandates, times in IST.
- Staff work at desktop screens during office hours. Supervisors may open an approval link on a phone.
- Customers speak Hindi and English; call transcripts contain Devanagari text.
- n8n runs the automations; Postgres holds one row per case.

## Capabilities and Constraints

- Five phases: Pre-due, Bounce response, Field resolution, Mandate repair, Next cycle.
- Eleven statuses: PRE_DUE, BOUNCED, REASON_DISCOVERED, OCR_CONFIRMED, FIELD_PENDING, FIELD_DISPATCHED, COLLECTED, REHAB_ALLOCATED, NACH_REREGISTERED, NEXT_CYCLE, CLOSED.
- Actions: simulate a bounce, approve field dispatch, call the customer, submit a mandate, check the next-cycle debit.
- Calls and messages reach real phones through Twilio, so those actions need a clear confirmation.
- There is no login. Names typed by staff are not verified identities.
- The database does not record individual reminder deliveries, so the interface must not claim they were sent.
- Undecided: what refusing a field dispatch should do in the workflow.

## Brand Commitments

The product has no company name: it is a demo. No logo file or brand guide exists in the repository.

## Evidence on Hand

Eleven demo cases in the local database. No customer testimonials, recovery rates or benchmarks exist; do not invent any.

## Product Principles

- Show what needs a person before showing what the automation did.
- Never report something as done unless the data proves it.
- Keep the reason a payment failed next to the decision it affects.
- State who an action will contact before it is taken.

## Accessibility & Inclusion

WCAG 2.2 AA contrast, full keyboard use and reduced-motion support (chosen by default, not set by the owner).
