import { usePolling } from './usePolling'
import { apiFetch } from '../lib/api'
import type { Execution } from '../types'

export function useExecution(loanId: string) {
  return usePolling<Execution>(() => apiFetch(`/api/cases/${loanId}/execution`), 10000)
}
