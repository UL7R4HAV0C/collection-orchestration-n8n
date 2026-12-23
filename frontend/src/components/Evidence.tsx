import type { CaseFull } from '../domain/case'
import { confidence, day, dayTime, hasDevanagari, money, readable } from '../domain/format'
import { Facts } from './Facts'

/** The workflow stores progress notes in the same column until the customer has answered. */
export function callWords(c: CaseFull): string | null {
  return c.voice_call_summary && !/call initiated$/i.test(c.voice_call_summary) ? c.voice_call_summary : null
}

export function WhyItFailed({ c }: { c: CaseFull }) {
  const words = callWords(c)
  // The voice workflow stores the transcript together with its explanation. Without one, the text is a summary.
  const isTranscript = !!c.voice_reason_explanation
  return (
    <section>
      <h2>Why the payment failed</h2>
      {!c.bounce_date && <p>No bounce is recorded. EMI due date: {day(c.emi_due_date)}.</p>}
      {words && isTranscript && (
        <figure>
          <figcaption>Customer, on the call</figcaption>
          <blockquote className="quote" lang={hasDevanagari(words) ? 'hi' : undefined}>
            {words}
          </blockquote>
        </figure>
      )}
      {words && !isTranscript && (
        <p>
          <b>Call summary:</b> {words}
        </p>
      )}
      {c.voice_reason_explanation && <p>{c.voice_reason_explanation}</p>}
      {c.bounce_date && !c.reason_code && (
        <p>The bank returned the debit. The customer has not told us why yet.</p>
      )}
      <Facts
        items={[
          ['Reason from the call', c.reason_code && readable(c.reason_code)],
          ['Confidence', c.reason_code && confidence(c.voice_reason_confidence)],
          ['Bank return code', c.nach_return_code && readable(c.nach_return_code)],
          ['Bounced', c.bounce_date && dayTime(c.bounce_date)],
          ['Calls not answered', c.voice_call_attempts || null],
        ]}
      />
    </section>
  )
}

export function BankMessage({ c }: { c: CaseFull }) {
  if (c.ocr_confidence == null) return null
  return (
    <section>
      <h2>What the bank told the customer</h2>
      <Facts
        items={[
          ['Reads as', c.ocr_classification && readable(c.ocr_classification)],
          ['Bank', c.ocr_bank_detected],
          ['Confidence', confidence(c.ocr_confidence)],
        ]}
      />
      {c.ocr_extracted_text && <p className="bank-text">{c.ocr_extracted_text}</p>}
    </section>
  )
}

export function FieldVisit({ c }: { c: CaseFull }) {
  if (!c.field_agent_name && !c.field_receipt_number) return null
  return (
    <section>
      <h2>{c.field_collected_at ? 'Payment received' : 'Field visit'}</h2>
      <Facts
        items={[
          ['Amount', c.field_collected_at && money(c.emi_amount)],
          ['Received', c.field_collected_at && dayTime(c.field_collected_at)],
          ['Receipt', c.field_receipt_number],
          ['Agent', c.field_agent_name],
          ['Distance', c.field_agent_distance_km != null && `${c.field_agent_distance_km} km`],
          ['Planned for', c.field_slot_time && dayTime(c.field_slot_time)],
          ['Approved by', c.supervisor_approved_by],
        ]}
      />
    </section>
  )
}

export function MandateRepair({ c }: { c: CaseFull }) {
  if (!c.ai_case_summary && !c.new_nach_bank) return null
  return (
    <section>
      <h2>Mandate repair</h2>
      {c.ai_case_summary && <p>{c.ai_case_summary}</p>}
      <Facts
        items={[
          ['Suggested route', c.ai_resolution_path && readable(c.ai_resolution_path)],
          ['New bank', c.new_nach_bank],
          ['Account ending', c.new_nach_account_last4],
          ['Mandate type', c.new_nach_mandate_type],
          ['Set up by', c.tele_caller_name],
          ['Next debit', c.next_cycle_due_date && day(c.next_cycle_due_date)],
          [
            'Debit result',
            c.next_cycle_nach_result &&
              c.next_cycle_nach_result !== 'PENDING' &&
              readable(c.next_cycle_nach_result),
          ],
        ]}
      />
    </section>
  )
}
