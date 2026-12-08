import { LOCAL_CONNECTION_ID } from './connection-registry'

/** Whether an API request asks for the Nastech auth host (the Nastech Cloud sign-in's provider reads,
 *  start and polls): `authHost` on `local`/`default`, honoured as resolveRegistryLocalRoute's
 *  `authHost` so the sign-in lands on the login the pass mint reads, never a remote override's. */
export function nastechAuthHostRequest(request: unknown, connectionId: null | string | undefined): boolean {
  const fields = request && typeof request === 'object' ? (request as { authHost?: unknown; profile?: unknown }) : {}

  return (
    fields.authHost === true &&
    connectionId === LOCAL_CONNECTION_ID &&
    (String(fields.profile ?? '').trim() || 'default') === 'default'
  )
}
