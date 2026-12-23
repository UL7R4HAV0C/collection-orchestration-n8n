import { Check, Circle } from '@phosphor-icons/react'
import type { CaseFull } from '../domain/case'
import { money } from '../domain/format'
import { needsPerson, STOPS, type StopId, type StopSummary, stepsFor, stopIndex } from '../domain/journey'

const MAX_COACHES = 8

/** All cases, grouped at the stop they have reached. Choosing a stop filters the list below. */
export function NetworkLine({
  stops,
  selected,
  onSelect,
}: {
  stops: StopSummary[]
  selected?: StopId
  onSelect: (stop: StopId | undefined) => void
}) {
  return (
    <ol className="line">
      {stops.map((stop) => (
        <li key={stop.id}>
          <button
            type="button"
            className="stop"
            aria-pressed={selected === stop.id}
            onClick={() => onSelect(selected === stop.id ? undefined : stop.id)}
          >
            <span className={`dot ${stop.waiting ? 'calls' : ''}`} />
            <span className="stop-name">{stop.name}</span>
            <span className="stop-figure">
              <b>
                {stop.count} {stop.count === 1 ? 'case' : 'cases'}
              </b>
              {stop.amount > 0 && <span className="stop-amount">, {money(stop.amount)}</span>}
            </span>
            {stop.waiting > 0 && (
              <span className="stop-waiting">
                {stop.waiting} {stop.waiting === 1 ? 'needs' : 'need'} a person
              </span>
            )}
            <span className="coaches" aria-hidden="true">
              {Array.from({ length: Math.min(stop.count, MAX_COACHES) }, (_, index) => (
                <i key={index} className={index < stop.waiting ? 'waiting' : ''} />
              ))}
            </span>
          </button>
        </li>
      ))}
    </ol>
  )
}

/** One case: where it is, and which steps the record proves. */
export function CaseLine({ value }: { value: CaseFull }) {
  const at = stopIndex(value.case_status)
  const closed = value.case_status === 'CLOSED'
  return (
    <ol className="line">
      {STOPS.map((stop, index) => {
        const passed = index < at || closed
        const current = index === at && !closed
        const steps = stepsFor(stop.id, value)
        return (
          <li key={stop.id} aria-current={current ? 'step' : undefined}>
            <div className={`stop ${passed ? '' : current ? 'current' : 'ahead'}`}>
              <span
                className={`dot ${passed ? 'passed' : current && needsPerson(value.case_status) ? 'calls' : ''}`}
              >
                {passed && <Check size={18} weight="bold" aria-hidden />}
              </span>
              <span className="stop-name">
                {stop.name}
                {current && <span className="sr-only"> (the case is here)</span>}
              </span>
              {index <= at && (
                <ul className="steps">
                  {steps.map((step) => (
                    <li key={step.label} className={step.done ? 'done' : ''}>
                      {step.done ? (
                        <Check size={16} weight="bold" aria-hidden />
                      ) : (
                        <Circle size={16} aria-hidden />
                      )}
                      {step.label}
                      <span className="sr-only">{step.done ? ', done' : ', not done'}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </li>
        )
      })}
    </ol>
  )
}
