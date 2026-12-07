// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'

// Only the main window mounts onboarding: a pop-out's "Sign in to Nastech" asks the main window to run
// the Nastech sign-in (electron/cloud-signin-window.ts) instead of starting a flow nothing renders.

const aux = vi.hoisted(() => ({ value: true }))
const startCloudNastechSignIn = vi.hoisted(() => vi.fn())

vi.mock(import('@/store/windows'), async importOriginal => ({
  ...(await importOriginal()),
  isAuxiliaryWindow: () => aux.value
}))
vi.mock(import('@/store/onboarding'), async importOriginal => ({
  ...(await importOriginal()),
  startCloudNastechSignIn
}))

const { CloudSignInRequiredError } = await import('@/lib/browser-transport')
const { listenForCloudSignIn, offerNastechSignIn } = await import('@/lib/cloud-signin')
const { $notifications, clearNotifications } = await import('@/store/notifications')

afterEach(() => {
  clearNotifications()
  vi.clearAllMocks()
  delete (window as { nastechDesktop?: unknown }).nastechDesktop
})

it("a pop-out's Sign in to Nastech runs in the main window, which starts the Nastech sign-in", () => {
  const requestCloudSignIn = vi.fn()
  let mainRuns: (() => void) | null = null
  ;(window as { nastechDesktop?: unknown }).nastechDesktop = {
    onCloudSignInRequested: (callback: () => void) => ((mainRuns = callback), () => undefined),
    requestCloudSignIn
  }

  aux.value = true
  offerNastechSignIn(new CloudSignInRequiredError('owl', 'insufficient_scope'))
  $notifications.get()[0].action!.onClick()
  expect(requestCloudSignIn).toHaveBeenCalledOnce()
  expect(startCloudNastechSignIn).not.toHaveBeenCalled()

  aux.value = false
  const stop = listenForCloudSignIn()
  mainRuns!()
  expect(startCloudNastechSignIn).toHaveBeenCalledOnce()
  stop()
})
