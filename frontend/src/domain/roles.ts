import type { CaseAction } from '../api/queries'

export type Role = 'admin' | 'supervisor' | 'tele_caller' | 'viewer'

export interface User {
  id: number
  username: string
  name: string
  role: Role
}

export const ROLE_LABEL: Record<Role, string> = {
  admin: 'Admin',
  supervisor: 'Supervisor',
  tele_caller: 'Tele-caller',
  viewer: 'Viewer',
}

/** Admins may do everything. The server checks the same rules again. */
const ALLOWED: Record<CaseAction, Role[]> = {
  'trigger-bounce': ['supervisor'],
  'approve-field': ['supervisor'],
  'hold-field': ['supervisor'],
  'record-collection': ['supervisor'],
  'call-customer': ['tele_caller'],
  'submit-emandate': ['tele_caller'],
  'trigger-next-cycle': ['supervisor', 'tele_caller'],
  'record-debit': ['supervisor', 'tele_caller'],
}

export const can = (user: User | null | undefined, action: CaseAction) =>
  !!user && (user.role === 'admin' || ALLOWED[action].includes(user.role))

/** "a supervisor", "a supervisor or tele-caller" */
export const whoCan = (action: CaseAction) =>
  `a ${ALLOWED[action].map((role) => ROLE_LABEL[role].toLowerCase()).join(' or ')}`
