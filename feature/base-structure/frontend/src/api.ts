export type Health = {
  status: string
  service: string
  version: string
  environment: string
}

// Always a relative URL: the Vite proxy (local) or Nginx (deployed) routes it to the API.
export async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  const response = await fetch('/api/health', { signal })
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  return (await response.json()) as Health
}
