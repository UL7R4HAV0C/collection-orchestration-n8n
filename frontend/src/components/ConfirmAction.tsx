import { CircleNotch } from '@phosphor-icons/react'
import { AlertDialog } from 'radix-ui'
import { type ReactNode, useState } from 'react'
import { type CaseAction, useCaseAction } from '../api/queries'
import { useUser } from '../api/session'
import { can } from '../domain/roles'
import { ErrorNote } from './States'

interface Props {
  loanId: string
  action: CaseAction
  body?: Record<string, string | boolean>
  trigger: ReactNode
  title: string
  /** Say what happens and who will be contacted. */
  children: ReactNode
  confirm: string
  quiet?: boolean
  disabled?: boolean
  onDone?: () => void
  /** Return false to keep the dialog closed, for example when a form is incomplete. */
  onOpen?: () => boolean
  /** Return false to stop the action, for example when a field inside the dialog is incomplete. */
  canConfirm?: () => boolean
}

export function ConfirmAction({
  loanId,
  action,
  body,
  trigger,
  title,
  children,
  confirm,
  quiet,
  disabled,
  onDone,
  onOpen,
  canConfirm,
}: Props) {
  const [open, setOpen] = useState(false)
  const mutation = useCaseAction(loanId, action)
  const user = useUser()

  function change(next: boolean) {
    if (mutation.isPending || (next && onOpen && !onOpen())) return
    if (next) mutation.reset()
    setOpen(next)
  }

  function run() {
    if (canConfirm && !canConfirm()) return
    mutation.mutate(body, {
      onSuccess: () => {
        setOpen(false)
        onDone?.()
      },
    })
  }

  if (!can(user, action)) return null

  return (
    <AlertDialog.Root open={open} onOpenChange={change}>
      <AlertDialog.Trigger className={`button ${quiet ? 'quiet' : ''}`} disabled={disabled}>
        {trigger}
      </AlertDialog.Trigger>
      <AlertDialog.Portal>
        <AlertDialog.Overlay className="overlay" />
        <AlertDialog.Content className="dialog">
          <AlertDialog.Title>{title}</AlertDialog.Title>
          <AlertDialog.Description asChild>
            <div className="stack">{children}</div>
          </AlertDialog.Description>
          {mutation.error && (
            <div className="stack">
              <ErrorNote error={mutation.error} />
            </div>
          )}
          <div className="actions">
            <AlertDialog.Cancel className="button quiet" disabled={mutation.isPending}>
              Cancel
            </AlertDialog.Cancel>
            <button type="button" className="button" onClick={run} disabled={mutation.isPending}>
              {mutation.isPending && <CircleNotch size={20} weight="bold" className="spin" aria-hidden />}
              {mutation.isPending ? 'Working' : confirm}
            </button>
          </div>
        </AlertDialog.Content>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  )
}
