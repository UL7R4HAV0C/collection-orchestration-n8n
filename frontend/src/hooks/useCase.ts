import { usePolling } from './usePolling'
import { apiFetch } from '../lib/api'
import type { CaseFull } from '../types'

export function useCase(loanId: string) {
  return usePolling<CaseFull>(() => apiFetch(`/api/cases/${loanId}`), 5000)
}
