/**
 * Desktop's refused Nastech Cloud sign-in, carried across Electron's IPC as a value, never as text.
 *
 * A main handler that can refuse (`withCloudSignInSentinel` in electron/cloud-auth-errors.ts)
 * RESOLVES with a main-owned envelope EVERY time: `ipcOk(value)` for its answer (remote JSON
 * included, untouched inside `value`), `cloudSignInIpcSentinel(...)` for a refusal, or
 * `ipcNotFound(...)` for an expected 404 (a rejected invoke keeps only its message and logs a
 * stack). Preload's `unwrapCloudSignInIpc` reads only the envelope's variant, never the shape of
 * the data inside it, so a remote body, whatever keys it carries, stays data. A refusal becomes a
 * rejection whose value is the structured `CloudSignInIpcRejection` (a plain object survives
 * contextBridge; an Error's own fields do not), and the renderer types it (`cloudSignInRefusalOf`
 * in src/lib/browser-transport.ts).
 */

export const CLOUD_SIGNIN_IPC_KEY = '__nastechCloudSignIn__'

/** What a refused Nastech login says: the machine's row and the portal's reason. */
export interface CloudSignInIpcFacts {
  connectionId: string
  detail: string
  reason: string
}

/** Main's answer to a refusable invoke: always one of these, never a bare value. */
export type NastechIpcResult<T> =
  | { facts: CloudSignInIpcFacts; nastechIpc: 'cloud-signin' }
  | { nastechIpc: 'not-found'; message: string }
  | { nastechIpc: 'ok'; value: T }

export type CloudSignInIpcSentinel = { facts: CloudSignInIpcFacts; nastechIpc: 'cloud-signin' }

/** The rejection preload hands the renderer: the facts, plus a message for generic readers. */
export interface CloudSignInIpcRejection {
  [CLOUD_SIGNIN_IPC_KEY]: CloudSignInIpcFacts
  message: string
  name: 'CloudSignInRequired'
}

export function ipcOk<T>(value: T): NastechIpcResult<T> {
  return { nastechIpc: 'ok', value }
}

export function ipcNotFound(message: string): NastechIpcResult<never> {
  return { nastechIpc: 'not-found', message }
}

export function cloudSignInIpcSentinel(facts: CloudSignInIpcFacts): CloudSignInIpcSentinel {
  return {
    facts: { connectionId: facts.connectionId, detail: facts.detail, reason: facts.reason },
    nastechIpc: 'cloud-signin'
  }
}

/** The facts on a rejection preload threw (`unwrapCloudSignInIpc`); null for any other value. */
export function cloudSignInIpcFacts(value: unknown): CloudSignInIpcFacts | null {
  if (!value || typeof value !== 'object' || (value as { name?: unknown }).name !== 'CloudSignInRequired') {
    return null
  }

  const facts = (value as Partial<CloudSignInIpcRejection>)[CLOUD_SIGNIN_IPC_KEY]

  if (
    !facts ||
    typeof facts.connectionId !== 'string' ||
    typeof facts.reason !== 'string' ||
    typeof facts.detail !== 'string'
  ) {
    return null
  }

  return { connectionId: facts.connectionId, detail: facts.detail, reason: facts.reason }
}

/** Preload's half: the envelope's answer, or its refusal / expected 404 as the rejection. */
export function unwrapCloudSignInIpc<T>(result: NastechIpcResult<T>): T {
  if (result.nastechIpc === 'ok') {
    return result.value
  }

  if (result.nastechIpc === 'not-found') {
    throw new Error(result.message)
  }

  const rejection: CloudSignInIpcRejection = {
    [CLOUD_SIGNIN_IPC_KEY]: result.facts,
    message: result.facts.detail,
    name: 'CloudSignInRequired'
  }

  throw rejection
}
