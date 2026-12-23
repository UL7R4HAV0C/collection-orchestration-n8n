import { queryOptions, useMutation, useQueryClient } from '@tanstack/react-query'
import type { ActivityEvent, CaseFull, CaseSummary, Run, RunSummary } from '../domain/case'
import { ApiError, post, request } from './client'

const POLL_MS = 5000

const retry = (count: number, error: Error) => !(error instanceof ApiError && error.status === 404) && count < 1

export const casesQuery = queryOptions({
  queryKey: ['cases'],
  queryFn: () => request<CaseSummary[]>('/api/cases'),
  refetchInterval: POLL_MS,
  retry,
})

export const caseQuery = (loanId: string) =>
  queryOptions({
    queryKey: ['case', loanId],
    queryFn: () => request<CaseFull>(`/api/cases/${encodeURIComponent(loanId)}`),
    refetchInterval: POLL_MS,
    retry,
  })

export const activityQuery = queryOptions({
  queryKey: ['activity'],
  queryFn: () => request<ActivityEvent[]>('/api/activity'),
  refetchInterval: POLL_MS * 2,
  retry,
})

export const runsQuery = queryOptions({
  queryKey: ['runs'],
  queryFn: () => request<RunSummary[]>('/api/executions'),
  refetchInterval: POLL_MS * 2,
  retry,
})

export const runQuery = (id: string) =>
  queryOptions({ queryKey: ['run', id], queryFn: () => request<Run>(`/api/executions/${id}`), retry })

export const caseRunQuery = (loanId: string) =>
  queryOptions({
    queryKey: ['case-run', loanId],
    queryFn: () => request<Run>(`/api/cases/${encodeURIComponent(loanId)}/execution`),
    retry,
  })

export type CaseAction =
  | 'trigger-bounce'
  | 'approve-field'
  | 'record-collection'
  | 'call-customer'
  | 'submit-emandate'
  | 'trigger-next-cycle'
  | 'record-debit'

export function useCaseAction(loanId: string, action: CaseAction) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body?: Record<string, string>) =>
      post<unknown>(`/api/cases/${encodeURIComponent(loanId)}/${action}`, body),
    // A failed workflow may still have changed the case, so refresh either way.
    onSettled: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: ['cases'] }),
        client.invalidateQueries({ queryKey: ['case', loanId] }),
      ]),
  })
}
