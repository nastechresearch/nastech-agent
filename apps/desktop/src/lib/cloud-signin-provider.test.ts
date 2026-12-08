// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'

import { listenForCloudSignIn } from '@/lib/cloud-signin'
import { $desktopOnboarding, startCloudNastechSignIn } from '@/store/onboarding'

// Only a Nastech sign-in is the Nastech Cloud sign-in signal. A Cloud sign-in the user abandoned before
// its provider launched leaves nothing behind, so a later sign-in to another provider never tells
// the windows a Nastech sign-in succeeded.

afterEach(() => {
  delete (window as { nastechDesktop?: unknown }).nastechDesktop
})

const settle = (id: string) => {
  const before = $desktopOnboarding.get()
  $desktopOnboarding.set({ ...before, flow: { provider: { id, name: id }, status: 'success' } as never })
  $desktopOnboarding.set(before)
}

it("an abandoned Cloud sign-in, then another provider's success, announces nothing", () => {
  const cloudSignInDone = vi.fn()
  ;(window as { nastechDesktop?: unknown }).nastechDesktop = {
    cloudSignInDone,
    onCloudSignedIn: () => () => undefined,
    onCloudSignInRequested: () => () => undefined,
    takeCloudSignInRequest: async () => false
  }
  const stop = listenForCloudSignIn(() => undefined)

  ;(startCloudNastechSignIn as (onSignedIn?: () => void) => void)(cloudSignInDone)
  // The user closed the overlay before the provider launched; later they sign in to another one.
  $desktopOnboarding.set({ ...$desktopOnboarding.get(), requested: false } as never)
  settle('openai-codex')
  expect(cloudSignInDone).not.toHaveBeenCalled()

  settle('nastech')
  expect(cloudSignInDone).toHaveBeenCalledOnce()
  stop()
})
