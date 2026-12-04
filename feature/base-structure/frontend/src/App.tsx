import { useEffect, useState } from 'react'
import { fetchHealth, type Health } from './api'

type State =
  | { kind: 'loading' }
  | { kind: 'ok'; health: Health }
  | { kind: 'error'; message: string }

function App() {
  const [state, setState] = useState<State>({ kind: 'loading' })

  const check = (signal?: AbortSignal) => {
    fetchHealth(signal)
      .then((health) => setState({ kind: 'ok', health }))
      .catch((err: unknown) => {
        if (signal?.aborted) return
        setState({ kind: 'error', message: err instanceof Error ? err.message : String(err) })
      })
  }

  useEffect(() => {
    const controller = new AbortController()
    check(controller.signal)
    return () => controller.abort()
  }, [])

  return (
    <main className="card">
      <h1>MARS</h1>

      {state.kind === 'loading' && <p className="status">Connexion au backend…</p>}

      {state.kind === 'ok' && (
        <>
          <p className="status ok">Connecté avec le backend</p>
          <pre>{JSON.stringify(state.health, null, 2)}</pre>
        </>
      )}

      {state.kind === 'error' && (
        <p className="status error">Backend injoignable ({state.message})</p>
      )}

      <button
        type="button"
        onClick={() => {
          setState({ kind: 'loading' })
          check()
        }}
      >
        Relancer /health
      </button>
    </main>
  )
}

export default App
