import {
  MutationCache,
  QueryCache,
  QueryClient,
  queryOptions,
  useMutation,
  useMutationState,
  useQueryClient,
} from '@tanstack/react-query'
import type { ActivityEvent, CaseFull, CaseSummary, Run, RunSummary } from '../domain/case'
import { ApiError, post, request } from './client'

const POLL_MS = 5000

/** 'always' keeps requests failing loudly when the network drops, instead of quietly waiting to send them later. */
export function createQueryClient() {
  // A session can end while the page is open. The next refused request brings back the sign-in page.
  const onError = (error: Error) => {
    if (error instanceof ApiError && error.status === 401 && client.getQueryData(['me']))
      client.setQueryData(['me'], null)
  }
  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: { queries: { networkMode: 'always' }, mutations: { networkMode: 'always' } },
  })
  return client
}

const retry = (count: number, error: Error) =>
  !(error instanceof ApiError && [401, 404].includes(error.status)) && count < 1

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

export const activityQuery = (loanId?: string) =>
  queryOptions({
    queryKey: ['activity', loanId ?? 'all'],
    queryFn: () =>
      request<ActivityEvent[]>(`/api/activity${loanId ? `?loan_id=${encodeURIComponent(loanId)}` : ''}`),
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
  queryOptions({
    queryKey: ['run', id],
    queryFn: () => request<Run>(`/api/executions/${encodeURIComponent(id)}`),
    refetchInterval: ({ state }) =>
      ['running', 'waiting', 'new'].includes(state.data?.status ?? '') ? POLL_MS : false,
    retry,
  })

export type CaseAction =
  | 'trigger-bounce'
  | 'approve-field'
  | 'hold-field'
  | 'record-collection'
  | 'call-customer'
  | 'submit-emandate'
  | 'trigger-next-cycle'
  | 'record-debit'

export function useCaseAction(loanId: string, action: CaseAction) {
  const client = useQueryClient()
  const refresh = () =>
    Promise.all([
      client.invalidateQueries({ queryKey: ['cases'] }),
      client.invalidateQueries({ queryKey: ['case', loanId] }),
      client.invalidateQueries({ queryKey: ['activity'] }),
    ])
  return useMutation({
    mutationKey: ['case-action', loanId],
    mutationFn: (body?: Record<string, string | boolean>) =>
      post<unknown>(`/api/cases/${encodeURIComponent(loanId)}/${action}`, body),
    onSuccess: refresh,
    // A failed workflow may still have changed the case. Do not wait, so the error shows at once.
    onError: () => void refresh(),
  })
}

/** The error of the latest action on a case. It outlives the dialog, which closes if the case moves on. */
export function useLastActionError(loanId: string): Error | null {
  const errors = useMutationState({
    filters: { mutationKey: ['case-action', loanId] },
    select: (mutation) => mutation.state.error,
  })
  return errors.at(-1) ?? null
}
