const TIME_ZONE = 'Asia/Kolkata'

const rupees = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 0,
  maximumFractionDigits: 0,
})
const rupeesAndPaise = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })
const dayFormat = new Intl.DateTimeFormat('en-IN', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: TIME_ZONE,
})
const timeFormat = new Intl.DateTimeFormat('en-IN', {
  hour: 'numeric',
  minute: '2-digit',
  timeZone: TIME_ZONE,
})

export function money(amount: number | null | undefined): string {
  if (amount == null) return 'Not recorded'
  const value = Number(amount)
  return (Number.isInteger(value) ? rupees : rupeesAndPaise).format(value)
}

/** Postgres timestamps can arrive as "2026-05-27 08:53:09+00:00", which not every browser parses. */
export function parseDate(value: string | null | undefined): Date | null {
  if (!value) return null
  const date = new Date(value.replace(' ', 'T'))
  return Number.isNaN(date.getTime()) ? null : date
}

export function day(value: string | null | undefined): string {
  const date = parseDate(value)
  return date ? dayFormat.format(date) : 'Not recorded'
}

export function time(value: string | null | undefined): string {
  const date = parseDate(value)
  return date ? timeFormat.format(date) : ''
}

export function dayTime(value: string | null | undefined): string {
  return parseDate(value) ? `${day(value)}, ${time(value)}` : 'Not recorded'
}

export function days(count: number | null | undefined): string {
  if (count == null) return ''
  if (count <= 0) return 'today'
  return count === 1 ? '1 day' : `${count} days`
}

export function duration(ms: number | null, status: string): string {
  if (ms == null)
    return ['running', 'waiting', 'new'].includes(status) ? 'not finished yet' : 'length not recorded'
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`
}

/** CUSTOMER_STATED_ACCT_SEIZED -> Customer stated account seized. Real sentences pass through. */
export function readable(code: string | null | undefined): string {
  if (!code) return 'Not recorded'
  if (!/^[A-Z0-9_]+$/.test(code)) return code
  const words = code
    .toLowerCase()
    .split('_')
    .map((word) => (word === 'acct' ? 'account' : word))
  const text = words.join(' ').replace(/\bnach\b/g, 'NACH')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export function hasDevanagari(text: string): boolean {
  return /[\u0900-\u097F]/.test(text)
}

/** The column holds "HIGH" from the live workflow and "0.96" from seeded cases. */
export function confidence(value: string | number | null | undefined): string | null {
  if (value == null || value === '') return null
  const number = Number(value)
  return Number.isNaN(number) ? readable(String(value)) : `${Math.round(number * 100)}%`
}

/** +91 90000 00000 -> +91 90000 00000 */
export function phone(value: string | null | undefined): string {
  if (!value) return 'No number on record'
  const match = /^(\+91)(\d{5})(\d{5})$/.exec(value)
  return match ? `${match[1]} ${match[2]} ${match[3]}` : value
}

/** Why the payment failed: the customer's reason if known, otherwise the bank's code. */
export function failure(c: { reason_code: string | null; nach_return_code: string | null }): string {
  if (c.reason_code) return readable(c.reason_code)
  const code = c.nach_return_code
  if (!code) return 'Reason not known yet'
  // Codes such as RTRN-005 mean nothing to most readers, so say what they are.
  return /\d/.test(code) ? `Reason not known yet (bank code ${code})` : readable(code)
}
