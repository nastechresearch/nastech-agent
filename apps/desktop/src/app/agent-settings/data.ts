import { capabilityScoped, nastechApi } from '@/api/client'
import type {
  CronJob,
  CronJobCreatePayload,
  CronJobUpdates,
  MessagingPlatformsResponse
} from '@/nastech'

export interface AgentSettingsOwner {
  connectionId?: string
  profile: string
}

/** An agent page's owner, its machine resolved ('local' for this one). */
export type AgentRouteOwner = Required<AgentSettingsOwner>

export const agentSettingsKey = (owner: AgentSettingsOwner) =>
  ['agent-settings', owner.connectionId ?? '', owner.profile] as const

export function getAgentRoutines(owner: AgentSettingsOwner): Promise<CronJob[]> {
  return nastechApi({ ...capabilityScoped(owner), path: `/api/cron/jobs?profile=${encodeURIComponent(owner.profile)}` })
}

export function getAgentMessaging(owner: AgentSettingsOwner): Promise<MessagingPlatformsResponse> {
  return nastechApi({
    ...capabilityScoped(owner),
    path: `/api/messaging/platforms?profile=${encodeURIComponent(owner.profile)}`
  })
}

export function saveAgentRoutine(
  owner: AgentSettingsOwner,
  values: CronJobCreatePayload | CronJobUpdates,
  id?: string
): Promise<CronJob> {
  const path = id ? `/api/cron/jobs/${encodeURIComponent(id)}` : '/api/cron/jobs'

  return nastechApi({
    ...capabilityScoped(owner),
    path: `${path}?profile=${encodeURIComponent(owner.profile)}`,
    method: id ? 'PUT' : 'POST',
    body: id ? { updates: values } : values
  })
}
