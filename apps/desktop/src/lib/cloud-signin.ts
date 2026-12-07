import { cloudMachinesCopy } from '@/app/settings/cloud-machines-copy'
import { getRuntimeI18nLocale } from '@/i18n/runtime'
import type { CloudSignInRequiredError } from '@/lib/browser-transport'
import { cloudSignInNoticeId, onCloudSignInRefused } from '@/lib/cloud-signin-refusal'
import { dismissNotification, notify } from '@/store/notifications'
import { startCloudNastechSignIn } from '@/store/onboarding'
import { isAuxiliaryWindow } from '@/store/windows'

/**
 * The one Nastech Cloud sign-in prompt, for Desktop and the Webapp alike: a Cloud machine whose pass
 * the Nastech that owns Cloud machines (this computer's gateway on Desktop, the serving one in the
 * Webapp) cannot mint for its Nastech login. Both shells deliver that refusal as the one typed error
 * (`CloudSignInRequiredError`, read by `cloudSignInRefusalOf`); a request the user made announces
 * it (`announceCloudSignIn`) and this prompt answers, worded for the portal's reason, with one
 * action: the Nastech sign-in on that same gateway (`startCloudNastechSignIn`).
 */

const copy = () => cloudMachinesCopy(getRuntimeI18nLocale())

/** The sign-in prompt for a refused Nastech login (one per machine; a repeat replaces it). Its button
 *  starts the sign-in and retires the prompt; the machine's next good answer retires it too. */
export function offerNastechSignIn(refusal: CloudSignInRequiredError) {
  const id = cloudSignInNoticeId(refusal.connectionId)

  notify({
    action: {
      label: copy().signInNastech,
      onClick: () => {
        dismissNotification(id)
        runCloudNastechSignIn()
      }
    },
    id,
    kind: 'warning',
    message: refusal.message,
    title: copy().signInAgain
  })
}

/** A machine answered: its sign-in prompt, if any, no longer applies. */
export function cloudSignInAnswered(connectionId: string) {
  dismissNotification(cloudSignInNoticeId(connectionId))
}

/** The Nastech sign-in, where it can run: only the main window mounts onboarding, so a pop-out's
 *  button asks the main window for it (electron/cloud-signin-window.ts). */
export function runCloudNastechSignIn() {
  const request = window.nastechDesktop?.requestCloudSignIn

  if (isAuxiliaryWindow() && request) {
    request()
  } else {
    startCloudNastechSignIn()
  }
}

/** Offer the prompt for every refusal a user's request meets (both shells, once, at boot); the main
 *  window also runs a pop-out's sign-in request. */
export function listenForCloudSignIn(): () => void {
  const offRefused = onCloudSignInRefused(offerNastechSignIn)
  const offRequested = isAuxiliaryWindow() ? undefined : window.nastechDesktop?.onCloudSignInRequested?.(startCloudNastechSignIn)

  return () => {
    offRefused()
    offRequested?.()
  }
}
