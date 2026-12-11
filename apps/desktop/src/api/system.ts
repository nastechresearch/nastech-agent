import type {
  ActionResponse,
  ActionStatusResponse,
  AudioSpeakResponse,
  AudioSttLeaseResponse,
  AudioTranscriptionResponse,
  AudioTtsLeaseResponse,
  BackendUpdateCheckResponse,
  CancelUpdateResponse,
  CuratorStatusResponse,
  DebugShareResponse,
  ElevenLabsVoicesResponse,
  MemoryProviderConfig,
  MemoryProviderOAuthStatus,
  MemoryStatusResponse,
  UpdateActiveWorkResponse
} from '@/types/nastech'

import {
  capabilityScoped,
  nastechApi,
  nastechApiAs,
  type OwnerScope,
  ownerScoped,
  type ProfileScope,
  profileScoped,
  type ResolvedOwner
} from './client'

export const AUDIO_SPEAK_MIN_REQUEST_TIMEOUT_MS = 180_000
export const AUDIO_SPEAK_MAX_REQUEST_TIMEOUT_MS = 600_000
const AUDIO_SPEAK_TIMEOUT_MS_PER_CHAR = 35

export function audioSpeakRequestTimeoutMs(text: string): number {
  const estimated = Math.max(
    AUDIO_SPEAK_MIN_REQUEST_TIMEOUT_MS,
    Math.ceil(String(text || '').length * AUDIO_SPEAK_TIMEOUT_MS_PER_CHAR)
  )

  return Math.min(AUDIO_SPEAK_MAX_REQUEST_TIMEOUT_MS, estimated)
}

export const AUDIO_TRANSCRIBE_MIN_REQUEST_TIMEOUT_MS = 180_000
export const AUDIO_TRANSCRIBE_MAX_REQUEST_TIMEOUT_MS = 600_000
// The transcribe payload is the base64 audio data URL itself, so its string
// length tracks clip size. ~0.1ms/char keeps short clips at the floor while
// letting multi-minute recordings scale toward the cap (a base64 char is
// ~0.75 bytes, so at 128kbps ≈ 21k chars/s of audio this budgets ~2s of
// timeout per 1s of audio before the cap clamps it).
const AUDIO_TRANSCRIBE_TIMEOUT_MS_PER_CHAR = 0.1

export function audioTranscribeRequestTimeoutMs(dataUrl: string): number {
  const estimated = Math.max(
    AUDIO_TRANSCRIBE_MIN_REQUEST_TIMEOUT_MS,
    Math.ceil(String(dataUrl || '').length * AUDIO_TRANSCRIBE_TIMEOUT_MS_PER_CHAR)
  )

  return Math.min(AUDIO_TRANSCRIBE_MAX_REQUEST_TIMEOUT_MS, estimated)
}

// surface=declared serves the curated desktop schema; the dashboard consumes the raw plugin schema.
export function getMemoryProviderConfig(provider: string, profile?: ProfileScope): Promise<MemoryProviderConfig> {
  return nastechApi<MemoryProviderConfig>({
    ...capabilityScoped(profile),
    path: `/api/memory/providers/${encodeURIComponent(provider)}/config?surface=declared`
  })
}

export function saveMemoryProviderConfig(
  provider: string,
  values: Record<string, string>,
  profile?: ProfileScope
): Promise<{ ok: boolean }> {
  return nastechApi<{ ok: boolean }>({
    ...capabilityScoped(profile),
    path: `/api/memory/providers/${encodeURIComponent(provider)}/config?surface=declared`,
    method: 'PUT',
    body: { values }
  })
}

// Memory-provider OAuth connect (provider-keyed; 404s for providers without an
// OAuth flow). Profile-scoped: the grant lands in the active profile's config.
export function startMemoryProviderOAuth(provider: string, profile?: ProfileScope): Promise<MemoryProviderOAuthStatus> {
  return nastechApi<MemoryProviderOAuthStatus>({
    ...capabilityScoped(profile),
    path: `/api/memory/providers/${encodeURIComponent(provider)}/oauth/start`,
    method: 'POST'
  })
}

export function getMemoryProviderOAuthStatus(
  provider: string,
  profile?: ProfileScope
): Promise<MemoryProviderOAuthStatus> {
  return nastechApi<MemoryProviderOAuthStatus>({
    ...capabilityScoped(profile),
    path: `/api/memory/providers/${encodeURIComponent(provider)}/oauth/status`
  })
}

// ---------------------------------------------------------------------------
// Memory data + curator (parity with `nastech memory` / `nastech curator`).
// ---------------------------------------------------------------------------

export function getMemoryStatus(profile?: ProfileScope): Promise<MemoryStatusResponse> {
  return nastechApi<MemoryStatusResponse>({
    ...capabilityScoped(profile),
    path: '/api/memory'
  })
}

export function resetMemory(target: 'all' | 'memory' | 'user'): Promise<{ ok: boolean; deleted: string[] }> {
  return nastechApi<{ ok: boolean; deleted: string[] }>({
    ...profileScoped(),
    path: '/api/memory/reset',
    method: 'POST',
    body: { target }
  })
}

export function getCuratorStatus(): Promise<CuratorStatusResponse> {
  return nastechApi<CuratorStatusResponse>({
    ...profileScoped(),
    path: '/api/curator'
  })
}

export function setCuratorPaused(paused: boolean): Promise<{ ok: boolean; paused: boolean }> {
  return nastechApi<{ ok: boolean; paused: boolean }>({
    ...profileScoped(),
    path: '/api/curator/paused',
    method: 'PUT',
    body: { paused }
  })
}

export function runCurator(): Promise<ActionResponse> {
  return nastechApi<ActionResponse>({
    ...profileScoped(),
    path: '/api/curator/run',
    method: 'POST',
    body: {}
  })
}

export function restartGateway(profile?: ProfileScope): Promise<ActionResponse> {
  return nastechApi<ActionResponse>({
    ...capabilityScoped(profile),
    path: '/api/gateway/restart',
    method: 'POST'
  })
}

export function updateNastech(options?: {
  force?: boolean
  escalate?: boolean
  actionId?: string
  owner?: ResolvedOwner
}): Promise<ActionResponse> {
  const body: Record<string, unknown> = {}

  if (options?.force) {
    body.force = true
  }

  if (options?.escalate) {
    body.escalate = true
  }

  if (options?.actionId) {
    body.action_id = options.actionId
  }

  const request = {
    path: '/api/nastech/update',
    method: 'POST' as const,
    ...(Object.keys(body).length > 0 ? { body } : {})
  }

  return options?.owner
    ? nastechApiAs<ActionResponse>(options.owner, request)
    : nastechApi<ActionResponse>({ ...profileScoped(), ...request })
}

export function getUpdateActiveWork(owner?: ResolvedOwner): Promise<UpdateActiveWorkResponse> {
  const request = { path: '/api/nastech/update/active-work' }

  return owner
    ? nastechApiAs<UpdateActiveWorkResponse>(owner, request)
    : nastechApi<UpdateActiveWorkResponse>({ ...profileScoped(), ...request })
}

export function cancelNastechUpdate(
  options?: { owner?: ResolvedOwner; actionId?: string }
): Promise<CancelUpdateResponse> {
  const owner = options?.owner
  const actionId = options?.actionId
  const request = {
    path: '/api/nastech/update/cancel',
    method: 'POST' as const,
    ...(actionId ? { body: { action_id: actionId } } : {})
  }

  return owner
    ? nastechApiAs<CancelUpdateResponse>(owner, request)
    : nastechApi<CancelUpdateResponse>({ ...profileScoped(), ...request })
}

/** Query the connected backend's own update state. In remote mode this is the
 *  authoritative source for the backend's behind-count + "what's changed",
 *  distinct from the Electron client clone's git state. */
export function checkNastechUpdate(force = false, owner?: ResolvedOwner): Promise<BackendUpdateCheckResponse> {
  const request = { path: `/api/nastech/update/check${force ? '?force=true' : ''}` }

  return owner
    ? nastechApiAs<BackendUpdateCheckResponse>(owner, request)
    : nastechApi<BackendUpdateCheckResponse>({ ...profileScoped(), ...request })
}

/** Persist the connected source backend's update channel (`stable` | `canary` | `main`)
 *  in its root config.yaml and return a fresh forced update check against that channel. */
export function setNastechUpdateChannel(
  channel: 'stable' | 'canary' | 'main',
  owner?: ResolvedOwner
): Promise<BackendUpdateCheckResponse> {
  const request = { path: '/api/nastech/update/channel', method: 'POST', body: { channel } }

  return owner
    ? nastechApiAs<BackendUpdateCheckResponse>(owner, request)
    : nastechApi<BackendUpdateCheckResponse>({ ...profileScoped(), ...request })
}

export function getActionStatus(
  name: string,
  lines = 200,
  profile?: ProfileScope,
  owner?: ResolvedOwner,
  actionId?: string
): Promise<ActionStatusResponse> {
  const actionQuery = actionId ? `&action_id=${encodeURIComponent(actionId)}` : ''
  const path = `/api/actions/${encodeURIComponent(name)}/status?lines=${Math.max(1, lines)}${actionQuery}`

  if (owner) {
    return nastechApiAs<ActionStatusResponse>(owner, { path })
  }

  return window.nastechDesktop.api<ActionStatusResponse>({
    ...capabilityScoped(profile),
    path
  })
}

/** `owner` = the recording's owner, resolved when the mic opened: the audio is
 *  decoded on the backend its STT warm-up targeted. Omitted → the active scope. */
export function transcribeAudio(
  dataUrl: string,
  mimeType?: string,
  owner?: ResolvedOwner
): Promise<AudioTranscriptionResponse> {
  const request = {
    path: '/api/audio/transcribe',
    method: 'POST',
    body: {
      data_url: dataUrl,
      mime_type: mimeType
    },
    // Transcription blocks until provider STT, file handling, and response
    // encoding finish. Remote providers and long clips regularly exceed the
    // default 15s Electron backend timeout.
    timeoutMs: audioTranscribeRequestTimeoutMs(dataUrl)
  }

  return owner
    ? nastechApiAs<AudioTranscriptionResponse>(owner, request)
    : nastechApi<AudioTranscriptionResponse>({ ...profileScoped(), ...request })
}

// `owner` = the speaking session's (connection, profile) — a Bot's own TTS
// voice on its own gateway; omitted halves → the active scope.
export function speakText(text: string, owner?: OwnerScope): Promise<AudioSpeakResponse> {
  return nastechApi<AudioSpeakResponse>({
    ...ownerScoped(owner),
    path: '/api/audio/speak',
    method: 'POST',
    body: { text },
    // TTS blocks until provider synthesis, file read, and base64 encoding
    // finish. Remote providers and large messages regularly exceed the
    // default 15s Electron backend timeout.
    timeoutMs: audioSpeakRequestTimeoutMs(text)
  })
}

// Acquiring a lease pre-loads the configured TTS engine. For local engines
// that is a model load and, on a fresh install, a voice download — well past
// the default 15s Electron backend timeout.
export const AUDIO_TTS_LEASE_REQUEST_TIMEOUT_MS = 180_000

/**
 * Tell the backend a speech-output toggle flipped so it can warm the TTS engine
 * (`active: true`) or release it once no surface needs it (`active: false`).
 * `lease` names the toggle — `desktop:read-aloud`, `desktop:conversation`.
 */
export function setTtsLease(lease: string, active: boolean): Promise<AudioTtsLeaseResponse> {
  return nastechApi<AudioTtsLeaseResponse>({
    ...profileScoped(),
    path: '/api/audio/tts-lease',
    method: 'POST',
    body: { active, lease },
    timeoutMs: AUDIO_TTS_LEASE_REQUEST_TIMEOUT_MS
  })
}

// Same cold-start class as TTS: acquiring a lease pre-loads the local STT
// model (first-use download + load), which on CPU-bound hosts can exceed the
// transcription floor on its own (issue #105955). The desktop acquires when
// the mic opens so the load happens while the user is still speaking.
export const AUDIO_STT_LEASE_REQUEST_TIMEOUT_MS = 180_000

/**
 * Tell the backend a voice-input session started (`active: true`) so it can
 * warm the STT engine, or ended (`active: false`), which the backend only
 * acknowledges: the model stays loaded.
 * `lease` names the session — `desktop:voice-input:<renderer>`. `owner` is
 * the voice operation's owner, resolved once when it started, so a queued call
 * is never re-routed by a later gateway/profile switch.
 */
export function setSttLease(lease: string, active: boolean, owner: ResolvedOwner): Promise<AudioSttLeaseResponse> {
  return nastechApiAs<AudioSttLeaseResponse>(owner, {
    path: '/api/audio/stt-lease',
    method: 'POST',
    body: { active, lease },
    timeoutMs: AUDIO_STT_LEASE_REQUEST_TIMEOUT_MS
  })
}

export function getElevenLabsVoices(profile?: ProfileScope): Promise<ElevenLabsVoicesResponse> {
  return nastechApi<ElevenLabsVoicesResponse>({
    path: '/api/audio/elevenlabs/voices',
    ...capabilityScoped(profile)
  })
}

// ---------------------------------------------------------------------------
// Maintenance operations (parity with `nastech doctor` / `nastech security
// audit` / `nastech backup` / `nastech debug share` and the dashboard System
// page). All except debug share are spawn-based background actions tailed via
// getActionStatus().
//
// Every one carries the ambient profile: Electron pins the whole /api/ops
// family to the shared primary backend (connection-config's
// LOCAL_PRIMARY_SCOPED_ROUTES), so an unprofiled call acts on that backend's
// LAUNCH profile — and debug share uploads a home's logs and config.
// ---------------------------------------------------------------------------

export function runDoctor(): Promise<ActionResponse> {
  return nastechApi<ActionResponse>({ ...profileScoped(), path: '/api/ops/doctor', method: 'POST', body: {} })
}

export function runSecurityAudit(): Promise<ActionResponse> {
  return nastechApi<ActionResponse>({
    ...profileScoped(),
    path: '/api/ops/security-audit',
    method: 'POST',
    body: {}
  })
}

export function runBackup(): Promise<ActionResponse & { archive?: string }> {
  return nastechApi<ActionResponse & { archive?: string }>({
    ...profileScoped(),
    path: '/api/ops/backup',
    method: 'POST',
    body: {}
  })
}

// `owner` is resolved before the consent dialog opens: profile shortcuts stay
// live behind it, so the ambient scope at upload time may be another profile.
export function runDebugShare(owner: ResolvedOwner): Promise<DebugShareResponse> {
  return nastechApiAs<DebugShareResponse>(owner, {
    path: '/api/ops/debug-share',
    method: 'POST',
    // Only called after the user confirmed the upload; the backend refuses a missing consent.
    body: { consent: true },
    // Synchronous upload of the allowlisted summary to the public paste service.
    timeoutMs: 120_000
  })
}
