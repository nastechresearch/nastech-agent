import type { BrowserWindow, IpcMain } from 'electron'

/**
 * The Nastech Cloud "Sign in to Nastech" button runs the Nastech sign-in where it can run: the main window
 * (only it mounts onboarding). A pop-out's prompt asks main for it; main shows the main window and
 * hands it the request, so the button works from every window.
 */
export const CLOUD_SIGNIN_REQUEST = 'nastech:cloud-signin:request'
export const CLOUD_SIGNIN_START = 'nastech:cloud-signin:start'

export function routeCloudSignInToMainWindow(
  ipc: Pick<IpcMain, 'on'>,
  deps: { activate: (window: BrowserWindow) => void; mainWindow: () => BrowserWindow | null }
): void {
  ipc.on(CLOUD_SIGNIN_REQUEST, () => {
    const window = deps.mainWindow()

    if (!window || window.isDestroyed()) {
      return
    }

    deps.activate(window)
    window.webContents.send(CLOUD_SIGNIN_START)
  })
}
