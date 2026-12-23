import { useState } from 'react'

const KEY = 'collections.staff-name'

/** Remembers the last name typed on this computer. It is a convenience, not a sign-in. */
export function useStaffName() {
  const [name, setName] = useState(() => localStorage.getItem(KEY) ?? '')
  return [
    name,
    (value: string) => {
      setName(value)
      localStorage.setItem(KEY, value)
    },
  ] as const
}

export function nameProblem(name: string): string | null {
  if (!name.trim()) return 'Enter your name so the record shows who did this.'
  if (!/^[\p{L}\p{M}\p{N}_ .-]{1,60}$/u.test(name.trim()))
    return 'Use only letters, numbers, spaces, dots and hyphens.'
  return null
}
