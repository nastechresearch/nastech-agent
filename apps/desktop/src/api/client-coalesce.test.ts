// @vitest-environment jsdom
import { afterEach, describe, expect, it, type Mock, vi } from 'vitest'

import { nastechApi, setApiRequestConnection } from './client'

describe('nastechApi in-flight GET coalescing', () => {
  const originalDesktop = window.nastechDesktop

  afterEach(() => {
    setApiRequestConnection(null)
    Object.defineProperty(window, 'nastechDesktop', { configurable: true, value: originalDesktop, writable: true })
  })

  function installMockApi(api: Mock) {
    Object.defineProperty(window, 'nastechDesktop', {
      configurable: true,
      value: { api },
      writable: true
    })
  }

  it('coalesces concurrent identical GET requests and issues a fresh call after settlement', async () => {
    const first = Promise.withResolvers<{ ok: boolean }>()
    const second = Promise.withResolvers<{ ok: boolean }>()
    const api = vi.fn().mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise)
    installMockApi(api)

    const a = nastechApi<{ ok: boolean }>({ path: '/api/profiles' })
    const b = nastechApi<{ ok: boolean }>({ path: '/api/profiles' })

    expect(api).toHaveBeenCalledTimes(1)
    first.resolve({ ok: true })
    expect(await Promise.all([a, b])).toEqual([{ ok: true }, { ok: true }])

    const c = nastechApi<{ ok: boolean }>({ path: '/api/profiles' })
    expect(api).toHaveBeenCalledTimes(2)
    second.resolve({ ok: false })
    expect(await c).toEqual({ ok: false })
  })

  it('never coalesces mutations or distinct profile/connection scopes', async () => {
    const api = vi.fn(() => Promise.withResolvers<unknown>().promise)
    installMockApi(api)

    void nastechApi({ path: '/api/config', profile: 'default' })
    void nastechApi({ path: '/api/config', profile: 'ops' })
    void nastechApi({ connectionId: 'remote-1', path: '/api/config', profile: 'default' })
    void nastechApi({ body: { a: 1 }, method: 'POST', path: '/api/config' })
    void nastechApi({ body: { a: 1 }, method: 'POST', path: '/api/config' })

    expect(api).toHaveBeenCalledTimes(5)
  })
})
