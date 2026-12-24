import { queryOptions, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { User } from '../domain/roles'
import { ApiError, post, request } from './client'

/** null means nobody is signed in. */
export const meQuery = queryOptions({
  queryKey: ['me'],
  queryFn: async (): Promise<User | null> => {
    try {
      return await request<User>('/api/me')
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return null
      throw error
    }
  },
  staleTime: Number.POSITIVE_INFINITY,
  retry: 1,
})

export const useUser = () => useQuery(meQuery).data ?? null

export function useSignIn() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { username: string; password: string }) => post<User>('/api/login', body),
    onSuccess: (user) => client.setQueryData(meQuery.queryKey, user),
  })
}

export function useSignOut() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => post<unknown>('/api/logout'),
    // Customer details must not stay in memory for the next person at this computer.
    onSuccess: () => {
      client.setQueryData(meQuery.queryKey, null)
      client.removeQueries({ predicate: (query) => query.queryKey[0] !== 'me' })
      client.getMutationCache().clear()
    },
  })
}
