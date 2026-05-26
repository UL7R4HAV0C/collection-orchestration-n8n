import { usePolling } from './usePolling'
import { apiFetch } from '../lib/api'
import type { CaseSummary } from '../types'

export function useCases() {
  return usePolling<CaseSummary[]>(() => apiFetch('/api/cases'), 5000)
}
