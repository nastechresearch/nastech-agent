import { beforeEach, describe, expect, it, vi } from 'vitest'

import type * as NastechApi from '@/nastech'
import { saveNastechConfig } from '@/nastech'

import { type ConfigSettingsDraft, saveDraftSnapshot } from './config-draft'

vi.mock('@/nastech', async importOriginal => ({
  ...(await importOriginal<typeof NastechApi>()),
  saveNastechConfig: vi.fn()
}))

const draft = (baseline: Record<string, unknown>, removals: ConfigSettingsDraft['removals']): ConfigSettingsDraft => ({
  config: baseline,
  baseline,
  writeScope: 'research',
  version: 2,
  savedVersion: 0,
  removals,
  queue: Promise.resolve()
})

beforeEach(() => vi.mocked(saveNastechConfig).mockReset().mockResolvedValue({ ok: true }))

describe('saveDraftSnapshot', () => {
  it('sends a Delete even when the baseline never held the entry', async () => {
    // After an import that left `personalities` out, the file keeps entries the baseline lacks;
    // a later create + delete of one of those names must still remove it from disk.
    const pending = draft({ display: { personality: '' } }, [{ path: ['personalities', 'poet'], version: 2 }])

    await saveDraftSnapshot(pending, 2, { display: { personality: '' } }, 'failed')

    expect(saveNastechConfig).toHaveBeenCalledWith({}, 'research', { unset: [['personalities', 'poet']] })
    expect(pending.removals).toEqual([])
  })

  it('replaces an entry deleted and re-created under the same name, keeping a later removal', async () => {
    // Merged over the old entry, the new personality kept the deleted one's tone in its prompt.
    const pending = draft({ personalities: { poet: { description: 'Verse', system_prompt: 'old', tone: 'Stern' } } }, [
      { path: ['personalities', 'poet'], version: 1 },
      { path: ['personalities', 'poet'], version: 3 }
    ])

    const recreated = { personalities: { poet: { description: 'Verse', system_prompt: 'new' } } }
    await saveDraftSnapshot(pending, 2, recreated, 'failed')

    expect(saveNastechConfig).toHaveBeenCalledWith(recreated, 'research', { unset: [['personalities', 'poet']] })
    expect(pending.removals).toEqual([{ path: ['personalities', 'poet'], version: 3 }])
  })
})
