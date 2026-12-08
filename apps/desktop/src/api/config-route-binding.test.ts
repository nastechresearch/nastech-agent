// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  getNastechConfigRecord,
  peekConfigReadOrigin,
  retainConfigReadOrigin,
  saveNastechConfig,
  setApiRequestConnection,
  setApiRequestProfile
} from '@/nastech'
import type { NastechConfigRecord } from '@/types/nastech'

describe('config read/write route binding', () => {
  let api: ReturnType<typeof vi.fn>

  beforeEach(() => {
    api = vi.fn(async (request: { method?: string }) =>
      request.method === 'PUT' ? { ok: true } : { model: 'from-read' }
    )
    Object.defineProperty(window, 'nastechDesktop', {
      configurable: true,
      value: { api }
    })
    setApiRequestConnection(null)
    setApiRequestProfile(null)
  })

  afterEach(() => {
    setApiRequestConnection(null)
    setApiRequestProfile(null)
    vi.restoreAllMocks()
    Reflect.deleteProperty(window, 'nastechDesktop')
  })

  it('config record read from A cannot be written to B after primary changes', async () => {
    setApiRequestConnection('connection-a')
    setApiRequestProfile('default')

    const record = await getNastechConfigRecord()

    expect(peekConfigReadOrigin(record)).toEqual({ connectionId: 'connection-a', profile: 'default' })
    expect(api).toHaveBeenCalledWith(
      expect.objectContaining({ connectionId: 'connection-a', path: '/api/config', profile: 'default' })
    )

    setApiRequestConnection('connection-b')
    await saveNastechConfig(record)

    const puts = api.mock.calls.filter(call => call[0].method === 'PUT')

    expect(puts).toHaveLength(1)
    expect(puts[0][0]).toEqual(
      expect.objectContaining({
        connectionId: 'connection-a',
        method: 'PUT',
        path: '/api/config',
        profile: 'default'
      })
    )
    expect(puts.filter(call => call[0].connectionId === 'connection-b')).toHaveLength(0)
  })

  it('keeps delayed reads and derived writes isolated for the same profile on two gateways', async () => {
    const readA = Promise.withResolvers<NastechConfigRecord>()
    const readB = Promise.withResolvers<NastechConfigRecord>()
    api.mockReturnValueOnce(readA.promise)
    api.mockReturnValueOnce(readB.promise)

    const ownerA = Object.freeze({ connectionId: 'connection-a', profile: 'worker' })
    const ownerB = Object.freeze({ connectionId: 'connection-b', profile: 'worker' })
    const pendingA = getNastechConfigRecord(ownerA)
    const pendingB = getNastechConfigRecord(ownerB)
    setApiRequestConnection('unrelated-gateway')
    setApiRequestProfile('unrelated-profile')

    readB.resolve({ model: 'model-b' })
    const recordB = await pendingB
    await saveNastechConfig(retainConfigReadOrigin({ ...recordB, model: 'updated-b' }, recordB))
    readA.resolve({ model: 'model-a' })
    const recordA = await pendingA
    await saveNastechConfig(retainConfigReadOrigin({ ...recordA, model: 'updated-a' }, recordA))

    expect(api.mock.calls.map(([request]) => request)).toEqual([
      { ...ownerA, priority: 'foreground', path: '/api/config' },
      { ...ownerB, priority: 'foreground', path: '/api/config' },
      {
        ...ownerB,
        priority: 'foreground',
        path: '/api/config',
        method: 'PUT',
        body: { config: { model: 'updated-b' } }
      },
      {
        ...ownerA,
        priority: 'foreground',
        path: '/api/config',
        method: 'PUT',
        body: { config: { model: 'updated-a' } }
      }
    ])
  })
})
