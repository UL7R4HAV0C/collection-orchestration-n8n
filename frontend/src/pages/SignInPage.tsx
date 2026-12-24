import { CircleNotch } from '@phosphor-icons/react'
import { type FormEvent, useState } from 'react'
import { useSignIn } from '../api/session'
import { PageHead } from '../components/PageHead'
import { ErrorNote, Problem } from '../components/States'

/** Takes the place of any page while nobody is signed in, so an approval link opens its case afterwards. */
export function SignInPage() {
  const signIn = useSignIn()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [checked, setChecked] = useState(false)
  const problems = {
    username: username.trim() ? null : 'Enter your username.',
    password: password ? null : 'Enter your password.',
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    setChecked(true)
    const first = problems.username ? 'username' : problems.password ? 'password' : null
    if (first) document.getElementById(first)?.focus()
    else signIn.mutate({ username: username.trim(), password })
  }

  return (
    <>
      <PageHead title="Sign in" text="Customer details and actions are only for collections staff." />
      <form className="panel sign-in" onSubmit={submit} noValidate>
        <div className="field">
          <label htmlFor="username">Username</label>
          <input
            id="username"
            className="input"
            autoComplete="username"
            autoCapitalize="none"
            spellCheck={false}
            maxLength={40}
            value={username}
            aria-invalid={checked && !!problems.username}
            aria-describedby="username-problem"
            onChange={(event) => setUsername(event.target.value)}
          />
          <Problem id="username-problem">{checked && problems.username}</Problem>
        </div>
        <div className="field">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            className="input"
            autoComplete="current-password"
            maxLength={200}
            value={password}
            aria-invalid={checked && !!problems.password}
            aria-describedby="password-problem"
            onChange={(event) => setPassword(event.target.value)}
          />
          <Problem id="password-problem">{checked && problems.password}</Problem>
        </div>
        <ErrorNote error={signIn.error} />
        <button type="submit" className="button" disabled={signIn.isPending}>
          {signIn.isPending && <CircleNotch size={20} weight="bold" className="spin" aria-hidden />}
          {signIn.isPending ? 'Signing in' : 'Sign in'}
        </button>
        <p className="hint">Forgot your password? Ask the person who runs this dashboard to set a new one.</p>
      </form>
    </>
  )
}
