// Every call to the backend goes in this file, so the pages never need to know its address.

// On Vercel, VITE_API_URL is the Render link. On your own PC it is not set, so we use port 8000.
const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '')

// Only the parts we show so far. The full list is in DATA_FORMAT.md.
export type Revision = {
  id: string
  title: string
}

export async function getRevision(id: string): Promise<Revision> {
  let response: Response
  try {
    response = await fetch(`${API_URL}/api/revisions/${encodeURIComponent(id)}`)
  } catch {
    // fetch only fails like this when no answer came back at all.
    throw new Error('We could not reach the backend.')
  }

  if (!response.ok) {
    // The backend explains its errors like this: {"detail": "Please answer the question first."}
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'Something went wrong.')
  }
  return response.json()
}
