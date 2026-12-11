import { contextBridge, ipcRenderer, webFrame, webUtils } from 'electron'

import { unwrapCloudSignInIpc } from '../../shared/src/cloud-signin-ipc'

import type { DesktopDefaultProfileChange, DesktopProfileRoute } from './desktop-profile'
import type { GatewayServiceBridge, GatewayServiceStatus } from './gateway-service-types'
import type { HudModifierApi, HudModifierStatus } from './hud-modifier-types'
import { customWindowControlsEnabled } from './window-controls'

// Which translucency the OS can back. Asked synchronously because the renderer
// needs it before its first paint, and answered by main because deciding it
// needs `os.release()` — a sandboxed preload may only require electron, events,
// timers and url, so importing node:os here throws before contextBridge runs
// and takes the ENTIRE bridge down with it (window.nastechDesktop undefined =>
// "Desktop IPC bridge is unavailable"). No reply means no glass, which degrades
// to an ordinary opaque window rather than a page thinned over nothing.
const translucencySupport = ipcRenderer.sendSync('nastech:translucency:support')
const hudWindowing = ipcRenderer.sendSync('nastech:hud:windowing')
const hudNativeDrag = hudWindowing?.nativeDrag === true

const launchFlags: { localModels?: boolean; assumeFreshInstall?: boolean; launchId?: string } | undefined =
  ipcRenderer.sendSync('nastech:feature-flags')

// Local, sanitized skin payload for the first renderer theme paint. This does
// not wait on `gateway.ready`, so an unreachable remote primary cannot force
// the built-in palette over the skin configured on this machine.
const localSkin = ipcRenderer.sendSync('nastech:skin:local')

// This machine's UI preferences store (#145213), read before the first paint so
// a preference set in another window or in this machine's Webapp paints at once.
const uiPreferencesSnapshot = ipcRenderer.sendSync('nastech:ui-preferences:snapshot')

contextBridge.exposeInMainWorld('nastechDesktop', {
  glassSupported: translucencySupport?.glass === true,
  translucencySupported: translucencySupport?.translucency === true,
  // Launch-flag fact: the app was started with --local, so the renderer may
  // show the local-models surfaces. Static for the window's lifetime.
  localModelsEnabled: launchFlags?.localModels === true,
  // Dev-only launch fact: an unpackaged app started with --fresh-install, so
  // onboarding treats this launch as a fresh install. Always false when packaged.
  assumeFreshInstall: launchFlags?.assumeFreshInstall === true,
  // This app launch's id: the same in every window until the app quits.
  launchId: typeof launchFlags?.launchId === 'string' ? launchFlags.launchId : undefined,
  localSkin: localSkin && typeof localSkin === 'object' ? localSkin : null,
  uiPreferences: {
    snapshot: uiPreferencesSnapshot && typeof uiPreferencesSnapshot === 'object' ? uiPreferencesSnapshot : null,
    read: () => ipcRenderer.invoke('nastech:ui-preferences:read'),
    write: payload => ipcRenderer.invoke('nastech:ui-preferences:write', payload),
    onChanged: callback => {
      const listener = (_event, snapshot) => callback(snapshot)
      ipcRenderer.on('nastech:ui-preferences:changed', listener)

      return () => ipcRenderer.removeListener('nastech:ui-preferences:changed', listener)
    }
  },
  getConnection: (profile, opts) => ipcRenderer.invoke('nastech:connection', profile, opts).then(unwrapCloudSignInIpc),
  // Loopback origin that hosts YouTube's player for the file:// renderer.
  getEmbedHostOrigin: () => ipcRenderer.invoke('nastech:embed-host:origin'),
  // Registry-scoped backend resolution: { connectionId, profile } → descriptor.
  getConnectionFor: payload => ipcRenderer.invoke('nastech:connection:for', payload).then(unwrapCloudSignInIpc),
  getProfileRoutes: profiles => ipcRenderer.invoke('nastech:plugin-profile-routes', profiles),
  revalidateConnection: (opts?: { connectionId?: null | string; force?: boolean; primary?: boolean }) =>
    ipcRenderer.invoke('nastech:connection:revalidate', opts),
  getGatewayWsUrl: (profile, options) =>
    ipcRenderer
      .invoke('nastech:gateway:ws-url', profile, options?.wake ? { wake: true } : undefined)
      .then(unwrapCloudSignInIpc),
  // Registry-scoped fresh WS URL: { connectionId, profile } → result shape of
  // getGatewayWsUrl, minted against that connection's backend.
  getGatewayWsUrlFor: payload => ipcRenderer.invoke('nastech:gateway:ws-url-for', payload).then(unwrapCloudSignInIpc),
  // { connectionId, profile, pluginId, path } → one-use local plugin socket URL, null, or { refused: 'permission' }.
  getPluginWsUrl: payload => ipcRenderer.invoke('nastech:plugin:ws-url', payload),
  // Union agent roster across every registered connection.
  getAgentRoster: () => ipcRenderer.invoke('nastech:agents:roster'),
  openSessionWindow: (sessionId, opts) => ipcRenderer.invoke('nastech:window:openSession', sessionId, opts),
  openSessionInTerminal: (sessionId, opts) => ipcRenderer.invoke('nastech:window:openInTerminal', sessionId, opts),
  openWindow: (options?: DesktopProfileRoute) => ipcRenderer.invoke('nastech:window:openInstance', options),
  openBrowserWindow: tabId => ipcRenderer.invoke('nastech:window:openBrowser', tabId),
  windowRelay: {
    send: payload => ipcRenderer.send('nastech:window:relay', payload),
    onMessage: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nastech:window:relay', listener)

      return () => ipcRenderer.removeListener('nastech:window:relay', listener)
    }
  },
  onBrowserPopoutClosed: callback => {
    const listener = (_event, tabId) => callback(tabId)
    ipcRenderer.on('nastech:browser-popout:closed', listener)

    return () => ipcRenderer.removeListener('nastech:browser-popout:closed', listener)
  },
  claimAmbientCue: key => ipcRenderer.invoke('nastech:ambient:claim', key),
  windowControls: {
    custom: customWindowControlsEnabled(),
    minimize: () => ipcRenderer.send('nastech:window-control', 'minimize'),
    toggleMaximize: () => ipcRenderer.send('nastech:window-control', 'toggle-maximize'),
    close: () => ipcRenderer.send('nastech:window-control', 'close')
  },
  wakeIndicator: {
    getState: () => ipcRenderer.invoke('nastech:wake-indicator:get'),
    setState: state => ipcRenderer.send('nastech:wake-indicator:set', state),
    onState: callback => {
      const listener = (_event, state) => callback(state)
      ipcRenderer.on('nastech:wake-indicator:state', listener)

      return () => ipcRenderer.removeListener('nastech:wake-indicator:state', listener)
    }
  },
  chatOnboarding: {
    size: mode => ipcRenderer.send('nastech:window:size', mode)
  },
  petOverlay: {
    // Main renderer → main process: window lifecycle + drag. `request` is
    // `{ bounds, screen }`; resolves with the screen bounds it actually used.
    open: request => ipcRenderer.invoke('nastech:pet-overlay:open', request),
    close: () => ipcRenderer.invoke('nastech:pet-overlay:close'),
    setBounds: bounds => ipcRenderer.send('nastech:pet-overlay:set-bounds', bounds),
    setIgnoreMouse: ignore => ipcRenderer.send('nastech:pet-overlay:ignore-mouse', ignore),
    // Flip the overlay focusable (and focus it) while the composer needs keys.
    setFocusable: focusable => ipcRenderer.send('nastech:pet-overlay:set-focusable', focusable),
    // Main renderer → overlay (forwarded by main): push the latest pet state.
    pushState: payload => ipcRenderer.send('nastech:pet-overlay:state', payload),
    // Overlay → main renderer (forwarded by main): pop back in / composer submit.
    control: payload => ipcRenderer.send('nastech:pet-overlay:control', payload),
    // Overlay subscribes to state pushes.
    onState: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nastech:pet-overlay:state', listener)

      return () => ipcRenderer.removeListener('nastech:pet-overlay:state', listener)
    },
    // Main renderer subscribes to overlay control messages.
    onControl: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nastech:pet-overlay:control', listener)

      return () => ipcRenderer.removeListener('nastech:pet-overlay:control', listener)
    }
  },
  // HUD mode: the chrome-free floating chat. A full app renderer (own gateway)
  // sized as a floating bar, so it mounts the real composer. Main owns the
  // window; `onChanged` keeps every window's toggle truthful.
  hud: {
    nativeDrag: hudNativeDrag,
    windowing: {
      clientPlacement: hudWindowing?.clientPlacement !== false,
      controlDrag: hudWindowing?.controlDrag === true,
      nativeDrag: hudNativeDrag,
      solid: hudWindowing?.solid === true,
      workspaceTransfer: hudWindowing?.workspaceTransfer === true
    },
    open: request => ipcRenderer.invoke('nastech:hud:open', request),
    close: () => ipcRenderer.invoke('nastech:hud:close'),
    setIgnoreMouse: ignore => ipcRenderer.send('nastech:hud:ignore-mouse', ignore),
    beginMove: () => ipcRenderer.send('nastech:hud:begin-move'),
    endMove: () => ipcRenderer.send('nastech:hud:end-move'),
    moveBy: delta => ipcRenderer.send('nastech:hud:move-by', delta),
    setWorkspaceTransfer: transferring => ipcRenderer.send('nastech:hud:workspace-transfer', transferring),
    setBounds: bounds => ipcRenderer.send('nastech:hud:set-bounds', bounds),
    resetLayout: () => ipcRenderer.invoke('nastech:hud:reset-layout'),
    // Whether the band covers the window below the bar. Main pairs it with the
    // user's translucency setting to decide the native frost (macOS vibrancy /
    // Windows 11 DWM backdrop) — see hudFrostFor.
    setFrost: showing => ipcRenderer.invoke('nastech:hud:frost', showing),
    // The HUD tells main which session it is on; main hands that back to the
    // app window when the HUD closes, so the app can re-home onto it.
    setSession: sessionId => ipcRenderer.send('nastech:hud:session', sessionId),
    onGoto: callback => {
      const listener = (_event, sessionId) => callback(sessionId)
      ipcRenderer.on('nastech:hud:goto', listener)

      return () => ipcRenderer.removeListener('nastech:hud:goto', listener)
    },
    onChanged: callback => {
      const listener = (_event, state) => callback(state)
      ipcRenderer.on('nastech:hud:changed', listener)

      return () => ipcRenderer.removeListener('nastech:hud:changed', listener)
    },
    // Linux only, and silent elsewhere: where the cursor is, in page
    // coordinates, or null when it has left the window. Stands in for the
    // mousemove that `setIgnoreMouseEvents(true, { forward: true })` delivers on
    // macOS and Windows but not here.
    onCursor: callback => {
      const listener = (_event, point) => callback(point)
      ipcRenderer.on('nastech:hud:cursor', listener)

      return () => ipcRenderer.removeListener('nastech:hud:cursor', listener)
    },
    // Main's game-overlay watch: whether a fullscreen app (a game) is under
    // the HUD, so the renderer can step back to the low-opacity overlay
    // treatment while one owns the screen.
    onGameOverlay: callback => {
      const listener = (_event, state) => callback(state)
      ipcRenderer.on('nastech:hud:game-overlay', listener)

      return () => ipcRenderer.removeListener('nastech:hud:game-overlay', listener)
    }
  },
  hudModifier: {
    getSettings: () => ipcRenderer.invoke('nastech:hud-modifier:settings:get'),
    setEnabled: enabled => ipcRenderer.invoke('nastech:hud-modifier:settings:set', enabled),
    openPermissionSettings: () => ipcRenderer.invoke('nastech:hud-modifier:permission'),
    onStatus: callback => {
      const listener = (_event: Electron.IpcRendererEvent, status: HudModifierStatus) => callback(status)
      ipcRenderer.on('nastech:hud-modifier:status', listener)

      return () => ipcRenderer.removeListener('nastech:hud-modifier:status', listener)
    }
  } satisfies HudModifierApi,
  // macOS native screenshot gesture; captures require a main-issued request.
  screenshot:
    process.platform === 'darwin'
      ? {
          getSettings: () => ipcRenderer.invoke('nastech:screenshot:settings:get'),
          setEnabled: enabled => ipcRenderer.invoke('nastech:screenshot:settings:set', enabled),
          openPermissionSettings: kind => ipcRenderer.invoke('nastech:screenshot:permission', kind),
          capture: requestId => ipcRenderer.invoke('nastech:screenshot:capture', requestId),
          onStatus: callback => {
            const listener = (_event, status) => callback(status)
            ipcRenderer.on('nastech:screenshot:status', listener)

            return () => ipcRenderer.removeListener('nastech:screenshot:status', listener)
          },
          onRequest: callback => {
            const channel = 'nastech:screenshot:request'
            const listener = (_event, requestId) => callback(requestId)

            if (ipcRenderer.listenerCount(channel) === 0) {
              ipcRenderer.send('nastech:screenshot:subscribe', true)
            }

            ipcRenderer.on(channel, listener)

            return () => {
              ipcRenderer.removeListener(channel, listener)

              if (ipcRenderer.listenerCount(channel) === 0) {
                ipcRenderer.send('nastech:screenshot:subscribe', false)
              }
            }
          }
        }
      : undefined,
  // Quick Entry: the global-hotkey mini composer window. Main owns the OS
  // shortcut + the persisted preference; the quick window only captures text
  // and hands it back, and the primary renderer submits it through the normal
  // prompt path.
  quickEntry: {
    getSettings: () => ipcRenderer.invoke('nastech:quick-entry:settings:get'),
    setSettings: patch => ipcRenderer.invoke('nastech:quick-entry:settings:set', patch),
    // Invoke returns the delivery result so the draft is not lost (#85590).
    submit: payload => ipcRenderer.invoke('nastech:quick-entry:submit', payload),
    // Main cannot invoke the primary renderer, so it receives this ack (#85590).
    ackSubmit: (correlationId, result) => ipcRenderer.send('nastech:quick-entry:ack', { correlationId, result }),
    dismiss: () => ipcRenderer.send('nastech:quick-entry:dismiss'),
    // Primary renderer → main → quick window: gateway connection state + the
    // recent-session options the target picker offers. Main caches the latest
    // payload so a freshly spawned quick window starts from truth.
    pushState: payload => ipcRenderer.send('nastech:quick-entry:state', payload),
    // Quick window subscribes to those pushes.
    onState: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nastech:quick-entry:state', listener)

      return () => ipcRenderer.removeListener('nastech:quick-entry:state', listener)
    },
    // Main → primary renderer: a submit captured by the quick window.
    onSubmit: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nastech:quick-entry:submit', listener)

      return () => ipcRenderer.removeListener('nastech:quick-entry:submit', listener)
    },
    // Main → quick window: you were just summoned (reset draft + refocus).
    onShown: callback => {
      const listener = () => callback()
      ipcRenderer.on('nastech:quick-entry:shown', listener)

      return () => ipcRenderer.removeListener('nastech:quick-entry:shown', listener)
    },
    // Main → quick window: the outcome of a submit whose relay already timed
    // out. Delivery is now KNOWN — reconcile the unknown state instead of
    // leaving the user to resend a prompt that may already be delivered.
    onLateResult: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nastech:quick-entry:late-result', listener)

      return () => ipcRenderer.removeListener('nastech:quick-entry:late-result', listener)
    }
  },
  getBootProgress: () => ipcRenderer.invoke('nastech:boot-progress:get'),
  getConnectionConfig: profile => ipcRenderer.invoke('nastech:connection-config:get', profile),
  saveConnectionConfig: payload => ipcRenderer.invoke('nastech:connection-config:save', payload),
  applyConnectionConfig: payload => ipcRenderer.invoke('nastech:connection-config:apply', payload),
  testConnectionConfig: payload => ipcRenderer.invoke('nastech:connection-config:test', payload),
  // Plugin SDK host.setProfileBackend / clearProfileBackend: main confirms
  // natively before a plugin's backend serves, or stops serving, a profile.
  setProfileBackend: payload => ipcRenderer.invoke('nastech:profile-backend:set', payload),
  confirmSetProfileBackend: payload => ipcRenderer.invoke('nastech:profile-backend:confirm-set', payload),
  clearProfileBackend: payload => ipcRenderer.invoke('nastech:profile-backend:clear', payload),
  confirmClearProfileBackend: payload => ipcRenderer.invoke('nastech:profile-backend:confirm-clear', payload),
  // Opt-in OS-keychain encryption for stored gateway secrets (default off —
  // see secret-storage-policy.ts). get never touches the OS keychain.
  getSecretStorageEncryption: () => ipcRenderer.invoke('nastech:secret-storage:get'),
  setSecretStorageEncryption: (on: boolean) => ipcRenderer.invoke('nastech:secret-storage:set', on),
  // v2 multi-connection registry: named agent sources (local / remote / cloud / ssh).
  connections: {
    list: () => ipcRenderer.invoke('nastech:connections:list'),
    save: payload => ipcRenderer.invoke('nastech:connections:save', payload),
    remove: id => ipcRenderer.invoke('nastech:connections:remove', id),
    setPrimary: id => ipcRenderer.invoke('nastech:connections:set-primary', id),
    setLaunchMode: mode => ipcRenderer.invoke('nastech:connections:set-launch-mode', mode),
    setLastUsed: id => ipcRenderer.invoke('nastech:connections:set-last-used', id),
    test: id => ipcRenderer.invoke('nastech:connections:test', id),
    updateManaged: id => ipcRenderer.invoke('nastech:connections:update-managed', id),
    // Fan out `nastech update` to every eligible registered connection.
    // Optional excludeIds skips rows the caller updates through another path.
    updateAll: options => ipcRenderer.invoke('nastech:connections:update-all', options),
    // Registry lifecycle push (main → renderer): a connection was removed or
    // materially edited, so secondaries scoped to it must be disposed (and,
    // for edits, re-dialed at the new target).
    onChanged: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nastech:connections:changed', listener)

      return () => ipcRenderer.removeListener('nastech:connections:changed', listener)
    }
  },
  sshConfigHosts: () => ipcRenderer.invoke('nastech:ssh-config:hosts'),
  sshResolveHost: host => ipcRenderer.invoke('nastech:ssh-config:resolve', host),
  probeConnectionConfig: remoteUrl => ipcRenderer.invoke('nastech:connection-config:probe', remoteUrl),
  // `options` lets a registry-editor draft sign in BEFORE it is saved: the
  // main process settles the draft's connection id up front so the login
  // window writes into the per-connection cookie jar the saved entry will
  // read (not the legacy shared jar an unsaved URL would fall back to).
  oauthLoginConnectionConfig: (remoteUrl, options) =>
    ipcRenderer.invoke('nastech:connection-config:oauth-login', remoteUrl, options),
  oauthLogoutConnectionConfig: remoteUrl => ipcRenderer.invoke('nastech:connection-config:oauth-logout', remoteUrl),
  // Nastech Cloud: one system-browser sign-in powers discovery + silent
  // per-agent sign-in (portal token exchange).
  cloud: {
    status: () => ipcRenderer.invoke('nastech:cloud:status'),
    login: () => ipcRenderer.invoke('nastech:cloud:login'),
    cancelLogin: () => ipcRenderer.invoke('nastech:cloud:login-cancel'),
    loginUrl: () => ipcRenderer.invoke('nastech:cloud:login-url'),
    logout: () => ipcRenderer.invoke('nastech:cloud:logout'),
    discover: () => ipcRenderer.invoke('nastech:cloud:discover'),
    agentSignIn: (dashboardUrl, agentId) => ipcRenderer.invoke('nastech:cloud:agent-sign-in', dashboardUrl, agentId)
  },
  profile: {
    getDefault: () => ipcRenderer.invoke('nastech:profile:default:get'),
    setDefault: (route: DesktopProfileRoute) => ipcRenderer.invoke('nastech:profile:default:set', route),
    onDefaultChanged: (callback: (route: DesktopProfileRoute | null, change?: DesktopDefaultProfileChange) => void) => {
      const listener = (
        _event: Electron.IpcRendererEvent,
        route: DesktopProfileRoute | null,
        change?: DesktopDefaultProfileChange
      ) => callback(route, change)
      ipcRenderer.on('nastech:profile:default:changed', listener)

      return () => ipcRenderer.removeListener('nastech:profile:default:changed', listener)
    },
    get: () => ipcRenderer.invoke('nastech:profile:get'),
    remember: name => ipcRenderer.invoke('nastech:profile:remember', name),
    importConnections: (record: Record<string, string>) =>
      ipcRenderer.invoke('nastech:profile:connections:import', record),
    rememberConnection: (connectionId: string, profile: string) =>
      ipcRenderer.invoke('nastech:profile:connections:remember', connectionId, profile),
    set: name => ipcRenderer.invoke('nastech:profile:set', name)
  },
  // Main answers with its envelope (apps/shared/src/cloud-signin-ipc.ts): the
  // remote body, a refused Cloud sign-in, or an expected 404 (which Electron
  // would otherwise log with a stack), each its own variant, never by shape.
  api: request => ipcRenderer.invoke('nastech:api', request).then(unwrapCloudSignInIpc),
  notify: payload => ipcRenderer.invoke('nastech:notify', payload),
  notifySupported: () => ipcRenderer.invoke('nastech:notify:supported'),
  claimStartupLatency: () => ipcRenderer.invoke('nastech:startup-latency:claim'),
  requestMicrophoneAccess: () => ipcRenderer.invoke('nastech:requestMicrophoneAccess'),
  readWindowBelow: () => ipcRenderer.invoke('nastech:window:readBelow'),
  readFileDataUrl: filePath => ipcRenderer.invoke('nastech:readFileDataUrl', filePath),
  readFileDataUrlForAttach: filePath => ipcRenderer.invoke('nastech:readFileDataUrlForAttach', filePath),
  dataUrlReadMax: {
    get: () => ipcRenderer.invoke('nastech:data-url-read-max:get'),
    set: maxMb => ipcRenderer.invoke('nastech:data-url-read-max:set', maxMb)
  },
  readFileText: filePath => ipcRenderer.invoke('nastech:readFileText', filePath),
  readPluginSource: (filePath: string) => ipcRenderer.invoke('nastech:readPluginSource', filePath),
  selectPaths: options => ipcRenderer.invoke('nastech:selectPaths', options),
  selectSavePath: options => ipcRenderer.invoke('nastech:selectSavePath', options),
  saveTextFileAs: request => ipcRenderer.invoke('nastech:saveTextFileAs', request),
  writeClipboard: text => ipcRenderer.invoke('nastech:writeClipboard', text),
  readClipboard: () => ipcRenderer.invoke('nastech:readClipboard'),
  saveGatewayFile: payload => ipcRenderer.invoke('nastech:saveGatewayFile', payload),
  saveImageFromUrl: url => ipcRenderer.invoke('nastech:saveImageFromUrl', url),
  contextMenuEdit: command => ipcRenderer.invoke('nastech:context-menu:edit', command),
  contextMenuCopyImage: () => ipcRenderer.invoke('nastech:context-menu:copy-image'),
  contextMenuSpellcheck: action => ipcRenderer.invoke('nastech:context-menu:spellcheck', action),
  contextMenuGuestAddWord: payload => ipcRenderer.invoke('nastech:context-menu:guest-add-word', payload),
  spellcheckDictionary: (op, word) => ipcRenderer.invoke('nastech:spellcheck:dictionary', { op, word }),
  onContextMenuSpellcheck: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nastech:context-menu-spellcheck', listener)

    return () => ipcRenderer.removeListener('nastech:context-menu-spellcheck', listener)
  },
  saveImageBuffer: (data, ext, name) => ipcRenderer.invoke('nastech:saveImageBuffer', { data, ext, name }),
  capturePreview: payload => ipcRenderer.invoke('nastech:capturePreview', payload),
  savePastedText: text => ipcRenderer.invoke('nastech:savePastedText', { text }),
  saveClipboardImage: () => ipcRenderer.invoke('nastech:saveClipboardImage'),
  getPathForFile: file => {
    try {
      return webUtils.getPathForFile(file) || ''
    } catch {
      return ''
    }
  },
  normalizePreviewTarget: (target, baseDir) => ipcRenderer.invoke('nastech:normalizePreviewTarget', target, baseDir),
  watchPreviewFile: url => ipcRenderer.invoke('nastech:watchPreviewFile', url),
  watchDirectory: dir => ipcRenderer.invoke('nastech:watchDirectory', dir),
  stopPreviewFileWatch: id => ipcRenderer.invoke('nastech:stopPreviewFileWatch', id),
  setActiveWork: payload => ipcRenderer.send('nastech:active-work', payload),
  scheduleStreamWorkWake: (token, delayMs) => ipcRenderer.send('nastech:stream-work-wake', { token, delayMs }),
  onStreamWorkWake: callback => {
    const listener = (_event, token) => callback(token)
    ipcRenderer.on('nastech:stream-work-ready', listener)

    return () => ipcRenderer.removeListener('nastech:stream-work-ready', listener)
  },
  setTitleBarTheme: payload => ipcRenderer.send('nastech:titlebar-theme', payload),
  setNativeTheme: mode => ipcRenderer.send('nastech:native-theme', mode),
  setTranslucency: payload => ipcRenderer.send('nastech:translucency', payload),
  setKeepAwake: mode => ipcRenderer.send('nastech:keep-awake', mode),
  // Once per computer, after a timed sleep interrupted a turn with keep-awake off.
  onKeepAwakeOffer: callback => {
    const listener = () => callback()
    ipcRenderer.on('nastech:keep-awake-offer', listener)

    return () => ipcRenderer.removeListener('nastech:keep-awake-offer', listener)
  },
  minimizeToTray: {
    get: () => ipcRenderer.invoke('nastech:minimize-to-tray:get'),
    set: on => ipcRenderer.invoke('nastech:minimize-to-tray:set', on),
    onChanged: callback => {
      const listener = (_event, status) => callback(status)
      ipcRenderer.on('nastech:minimize-to-tray:changed', listener)

      return () => ipcRenderer.removeListener('nastech:minimize-to-tray:changed', listener)
    }
  },
  gatewayService: {
    get: () => ipcRenderer.invoke('nastech:gateway-service:get'),
    set: enabled => ipcRenderer.invoke('nastech:gateway-service:set', enabled),
    onChanged: callback => {
      const listener = (_event: unknown, status: GatewayServiceStatus) => callback(status)
      ipcRenderer.on('nastech:gateway-service:changed', listener)

      return () => ipcRenderer.removeListener('nastech:gateway-service:changed', listener)
    }
  } satisfies GatewayServiceBridge,
  setDisableF12: blocked => ipcRenderer.send('nastech:devtools:disable-f12', blocked),
  setF12ShortcutActive: active => ipcRenderer.send('nastech:f12ShortcutActive', Boolean(active)),
  onF12Shortcut: callback => {
    const listener = (_event, input) => callback(input)
    ipcRenderer.on('nastech:f12-shortcut', listener)

    return () => ipcRenderer.removeListener('nastech:f12-shortcut', listener)
  },
  setPreviewShortcutActive: active => ipcRenderer.send('nastech:previewShortcutActive', Boolean(active)),
  setPreviewGuestHidden: (webContentsId, hidden) =>
    ipcRenderer.send('nastech:preview-guest-hidden', { webContentsId, hidden: Boolean(hidden) }),
  beginPreviewGuestActivity: webContentsId => ipcRenderer.invoke('nastech:preview-guest-activity:begin', webContentsId),
  endPreviewGuestActivity: token => ipcRenderer.invoke('nastech:preview-guest-activity:end', token),
  executePreviewGuestScript: (token, code) => ipcRenderer.invoke('nastech:preview-guest-activity:script', token, code),
  syncPreviewSignins: request => ipcRenderer.invoke('nastech:preview-signins:sync', request),
  migratePreviewSigninsForProfile: (request: { oldProfile: string; newProfile: string }) =>
    ipcRenderer.invoke('nastech:preview-signins:profile-renamed', request),
  dropPreviewSigninsForProfile: (request: { profile: string }) =>
    ipcRenderer.invoke('nastech:preview-signins:profile-deleted', request),
  openExternal: url => ipcRenderer.invoke('nastech:openExternal', url),
  freeTierChallenge: {
    // Load the account service's challenge page in a hidden window (revealed
    // only if the page asks for the human). Resolves with how it ended.
    run: request => ipcRenderer.invoke('nastech:freeTierChallenge:run', request)
  },
  mcpOauth: {
    // One-shot loopback listener for MCP OAuth against remote backends: bind
    // on this machine, hand redirectUri to mcp.servers.oauth.start, then wait
    // for the provider redirect and relay code/state via oauth.callback.
    listen: () => ipcRenderer.invoke('nastech:mcp-oauth:listen'),
    wait: (id, timeoutMs) => ipcRenderer.invoke('nastech:mcp-oauth:wait', id, timeoutMs),
    cancel: id => ipcRenderer.invoke('nastech:mcp-oauth:cancel', id)
  },
  openPreviewInBrowser: url => ipcRenderer.invoke('nastech:openPreviewInBrowser', url),
  reachPreviewUrl: url => ipcRenderer.invoke('nastech:preview:reach', url),
  setActiveConnectionRoute: route => ipcRenderer.send('nastech:connection:active-route', route),
  fetchLinkTitle: url => ipcRenderer.invoke('nastech:fetchLinkTitle', url),
  resolveFavicon: url => ipcRenderer.invoke('nastech:resolveFavicon', url),
  sanitizeWorkspaceCwd: cwd => ipcRenderer.invoke('nastech:workspace:sanitize', cwd),
  settings: {
    getDefaultProjectDir: () => ipcRenderer.invoke('nastech:setting:defaultProjectDir:get'),
    setDefaultProjectDir: dir => ipcRenderer.invoke('nastech:setting:defaultProjectDir:set', dir),
    pickDefaultProjectDir: () => ipcRenderer.invoke('nastech:setting:defaultProjectDir:pick')
  },
  preparedSubmissions: {
    read: () => ipcRenderer.invoke('nastech:prepared-submissions:read'),
    update: (key, entry) => ipcRenderer.invoke('nastech:prepared-submissions:update', key, entry),
    compareAndSet: (key, expected, entry) =>
      ipcRenderer.invoke('nastech:prepared-submissions:compare-and-set', key, expected, entry)
  },
  zoom: {
    // Current zoom of this window, as { level, percent }.
    get: () => ipcRenderer.invoke('nastech:zoom:get'),
    // Synchronous zoom factor (1 = 100%). Coordinate math needs it in the
    // same tick as the event it converts, so no IPC round-trip here.
    factor: () => webFrame.getZoomFactor(),
    setPercent: percent => ipcRenderer.send('nastech:zoom:set-percent', percent),
    // Fires on every zoom change, including the Ctrl/Cmd +/-/0 shortcuts,
    // so the settings UI can stay in sync with the keyboard.
    onChanged: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nastech:zoom:changed', listener)

      return () => ipcRenderer.removeListener('nastech:zoom:changed', listener)
    }
  },
  revealLogs: () => ipcRenderer.invoke('nastech:logs:reveal'),
  getRecentLogs: () => ipcRenderer.invoke('nastech:logs:recent'),
  // Fire-and-forget: persists a renderer error-boundary catch (with component
  // stack) to desktop.log so crashes survive the window (#79428).
  reportRendererError: report => ipcRenderer.send('nastech:logs:renderer-error', report),
  logLine: (line: string): void => ipcRenderer.send('nastech:logs:renderer-line', line),
  readDir: dirPath => ipcRenderer.invoke('nastech:fs:readDir', dirPath),
  gitRoot: startPath => ipcRenderer.invoke('nastech:fs:gitRoot', startPath),
  revealPath: targetPath => ipcRenderer.invoke('nastech:fs:reveal', targetPath),
  openDir: dirPath => ipcRenderer.invoke('nastech:fs:openDir', dirPath),
  desktopPluginsRoot: () => ipcRenderer.invoke('nastech:fs:desktopPluginsRoot'),
  reconcileDesktopPlugins: async () => (await ipcRenderer.invoke('nastech:fs:reconcileDesktopPlugins')).published,
  reconcileDesktopPluginsReport: () => ipcRenderer.invoke('nastech:fs:reconcileDesktopPlugins'),
  logsRoot: (profile?: string) => ipcRenderer.invoke('nastech:fs:logsRoot', profile),
  renamePath: (targetPath, newName) => ipcRenderer.invoke('nastech:fs:rename', targetPath, newName),
  writeTextFile: (filePath, content) => ipcRenderer.invoke('nastech:fs:writeText', filePath, content),
  trashPath: targetPath => ipcRenderer.invoke('nastech:fs:trash', targetPath),
  pluginFiles: {
    request: (pluginId, labels) => ipcRenderer.invoke('nastech:pluginFiles:request', pluginId, labels),
    grants: pluginId => ipcRenderer.invoke('nastech:pluginFiles:grants', pluginId),
    revoke: (pluginId, folderId) => ipcRenderer.invoke('nastech:pluginFiles:revoke', pluginId, folderId),
    op: (pluginId, request) => ipcRenderer.invoke('nastech:pluginFiles:op', pluginId, request),
    onChanged: callback => {
      const listener = (_event, change) => callback(change)
      ipcRenderer.on('nastech:pluginFiles:changed', listener)

      return () => ipcRenderer.removeListener('nastech:pluginFiles:changed', listener)
    }
  },
  git: {
    worktreeList: repoPath => ipcRenderer.invoke('nastech:git:worktreeList', repoPath),
    worktreeAdd: (repoPath, options) => ipcRenderer.invoke('nastech:git:worktreeAdd', repoPath, options),
    worktreeRemove: (repoPath, worktreePath, options) =>
      ipcRenderer.invoke('nastech:git:worktreeRemove', repoPath, worktreePath, options),
    branchSwitch: (repoPath, branch) => ipcRenderer.invoke('nastech:git:branchSwitch', repoPath, branch),
    branchList: repoPath => ipcRenderer.invoke('nastech:git:branchList', repoPath),
    baseBranchList: repoPath => ipcRenderer.invoke('nastech:git:baseBranchList', repoPath),
    repoStatus: repoPath => ipcRenderer.invoke('nastech:git:repoStatus', repoPath),
    fileDiff: (repoPath, filePath) => ipcRenderer.invoke('nastech:git:fileDiff', repoPath, filePath),
    scanRepos: (roots, options) => ipcRenderer.invoke('nastech:git:scanRepos', roots, options),
    review: {
      list: (repoPath, scope, baseRef) => ipcRenderer.invoke('nastech:git:review:list', repoPath, scope, baseRef),
      diff: (repoPath, filePath, scope, baseRef, staged) =>
        ipcRenderer.invoke('nastech:git:review:diff', repoPath, filePath, scope, baseRef, staged),
      stage: (repoPath, filePath) => ipcRenderer.invoke('nastech:git:review:stage', repoPath, filePath),
      unstage: (repoPath, filePath) => ipcRenderer.invoke('nastech:git:review:unstage', repoPath, filePath),
      revert: (repoPath, filePath) => ipcRenderer.invoke('nastech:git:review:revert', repoPath, filePath),
      revParse: (repoPath, ref) => ipcRenderer.invoke('nastech:git:review:revParse', repoPath, ref),
      commit: (repoPath, message, push) => ipcRenderer.invoke('nastech:git:review:commit', repoPath, message, push),
      commitContext: repoPath => ipcRenderer.invoke('nastech:git:review:commitContext', repoPath),
      push: repoPath => ipcRenderer.invoke('nastech:git:review:push', repoPath),
      shipInfo: repoPath => ipcRenderer.invoke('nastech:git:review:shipInfo', repoPath),
      prList: (repoPath, branches, numbers) =>
        ipcRenderer.invoke('nastech:git:review:prList', repoPath, branches, numbers),
      createPr: repoPath => ipcRenderer.invoke('nastech:git:review:createPr', repoPath)
    }
  },
  terminal: {
    attach: id => ipcRenderer.invoke('nastech:terminal:attach', id),
    cwd: id => ipcRenderer.invoke('nastech:terminal:cwd', id),
    dispose: id => ipcRenderer.invoke('nastech:terminal:dispose', id),
    resize: (id, size) => ipcRenderer.invoke('nastech:terminal:resize', id, size),
    start: options => ipcRenderer.invoke('nastech:terminal:start', options),
    write: (id, data) => ipcRenderer.invoke('nastech:terminal:write', id, data),
    onData: (id, callback) => {
      const channel = `nastech:terminal:${id}:data`
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on(channel, listener)

      return () => ipcRenderer.removeListener(channel, listener)
    },
    onExit: (id, callback) => {
      const channel = `nastech:terminal:${id}:exit`
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on(channel, listener)

      return () => ipcRenderer.removeListener(channel, listener)
    }
  },
  userDevice: {
    state: () => ipcRenderer.invoke('nastech:user-device:state'),
    setMode: (agent, mode) => ipcRenderer.invoke('nastech:user-device:set-mode', agent, mode),
    forgetAgent: (agent, renamedTo) => ipcRenderer.invoke('nastech:user-device:forget-agent', agent, renamedTo),
    authorize: (params, agent) => ipcRenderer.invoke('nastech:user-device:authorize', params, agent),
    grant: (agent, sessionId, scope) => ipcRenderer.invoke('nastech:user-device:grant', agent, sessionId, scope),
    exec: (params, agent) => ipcRenderer.invoke('nastech:user-device:exec', params, agent),
    cancel: (params, agent) => ipcRenderer.invoke('nastech:user-device:cancel', params, agent),
    release: (params, agent) => ipcRenderer.invoke('nastech:user-device:release', params, agent),
    onChanged: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nastech:user-device:changed', listener)

      return () => ipcRenderer.removeListener('nastech:user-device:changed', listener)
    }
  },
  onClosePreviewRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('nastech:close-preview-requested', listener)

    return () => ipcRenderer.removeListener('nastech:close-preview-requested', listener)
  },
  onPreviewNav: callback => {
    const listener = (_event, command) => callback(command)
    ipcRenderer.on('nastech:preview-nav', listener)

    return () => ipcRenderer.removeListener('nastech:preview-nav', listener)
  },
  onOpenFolderRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('nastech:open-folder-requested', listener)

    return () => ipcRenderer.removeListener('nastech:open-folder-requested', listener)
  },
  onOpenUpdatesRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('nastech:open-updates', listener)

    return () => ipcRenderer.removeListener('nastech:open-updates', listener)
  },
  onDeepLink: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nastech:deep-link', listener)

    return () => ipcRenderer.removeListener('nastech:deep-link', listener)
  },
  signalDeepLinkReady: () => ipcRenderer.invoke('nastech:deep-link-ready'),
  // A pop-out's Sign in to Nastech: the main window runs it (electron/cloud-signin-window.ts).
  requestCloudSignIn: () => ipcRenderer.send('nastech:cloud-signin:request'),
  takeCloudSignInRequest: () => ipcRenderer.invoke('nastech:cloud-signin:take'),
  onCloudSignInRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('nastech:cloud-signin:start', listener)

    return () => ipcRenderer.removeListener('nastech:cloud-signin:start', listener)
  },
  // The main window's sign-in succeeded: every window hears it (a parked Cloud machine redials).
  cloudSignInDone: () => ipcRenderer.send('nastech:cloud-signin:done'),
  onCloudSignedIn: callback => {
    const listener = () => callback()
    ipcRenderer.on('nastech:cloud-signin:signed-in', listener)

    return () => ipcRenderer.removeListener('nastech:cloud-signin:signed-in', listener)
  },
  probePluginRepo: payload => ipcRenderer.invoke('nastech:plugin:probe', payload),
  installDesktopPlugin: payload => ipcRenderer.invoke('nastech:plugin:installDesktop', payload),
  removeDesktopPlugin: payload => ipcRenderer.invoke('nastech:plugin:removeDesktop', payload),
  onWindowStateChanged: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nastech:window-state-changed', listener)

    return () => ipcRenderer.removeListener('nastech:window-state-changed', listener)
  },
  onFocusSession: callback => {
    const listener = (_event, sessionId) => callback(sessionId)
    ipcRenderer.on('nastech:focus-session', listener)

    return () => ipcRenderer.removeListener('nastech:focus-session', listener)
  },
  onNotificationAction: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nastech:notification-action', listener)

    return () => ipcRenderer.removeListener('nastech:notification-action', listener)
  },
  onNotificationActivate: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nastech:notification-activate', listener)

    return () => ipcRenderer.removeListener('nastech:notification-activate', listener)
  },
  onExternalOpenFailed: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nastech:external-open-failed', listener)

    return () => ipcRenderer.removeListener('nastech:external-open-failed', listener)
  },
  onPreviewFileChanged: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nastech:preview-file-changed', listener)

    return () => ipcRenderer.removeListener('nastech:preview-file-changed', listener)
  },
  onBackendExit: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nastech:backend-exit', listener)

    return () => ipcRenderer.removeListener('nastech:backend-exit', listener)
  },
  // Soft gateway-mode apply finished tearing down the primary backend. Renderer
  // should wipe session lists + re-dial without a window reload. `detail.profile`
  // names the one profile whose route moved (a plugin's setProfileBackend).
  onConnectionApplied: callback => {
    const listener = (_event, detail) => callback(detail && typeof detail === 'object' ? detail : {})
    ipcRenderer.on('nastech:connection:applied', listener)

    return () => ipcRenderer.removeListener('nastech:connection:applied', listener)
  },
  onPowerResume: callback => {
    const listener = () => callback()
    ipcRenderer.on('nastech:power-resume', listener)

    return () => ipcRenderer.removeListener('nastech:power-resume', listener)
  },
  // AC ↔ battery transitions; renderers slow their backstop polls on battery.
  getOnBattery: () => ipcRenderer.invoke('nastech:power-battery:get'),
  onBatteryChanged: callback => {
    const listener = (_event, onBattery) => callback(Boolean(onBattery))
    ipcRenderer.on('nastech:power-battery', listener)

    return () => ipcRenderer.removeListener('nastech:power-battery', listener)
  },
  // Whether the user is at this computer, by the OS idle clock where one is trustworthy.
  presence: {
    get: () => ipcRenderer.invoke('nastech:presence:get'),
    onChange: callback => {
      const listener = (_event, snapshot) => callback(snapshot)
      ipcRenderer.on('nastech:presence', listener)

      return () => ipcRenderer.removeListener('nastech:presence', listener)
    }
  },
  onBootProgress: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nastech:boot-progress', listener)

    return () => ipcRenderer.removeListener('nastech:boot-progress', listener)
  },
  // First-launch bootstrap progress -- emitted by the install.ps1 stage
  // runner in main.ts (apps/desktop/electron/bootstrap-runner.ts).
  // Renderer's install overlay subscribes to live events and queries the
  // current snapshot via getBootstrapState() to recover after a devtools
  // reload mid-bootstrap.
  getBootstrapState: () => ipcRenderer.invoke('nastech:bootstrap:get'),
  probeLocalBackend: () => ipcRenderer.invoke('nastech:local-backend:probe'),
  continueBootstrapLocal: () => ipcRenderer.invoke('nastech:bootstrap:continue-local'),
  recycleBackend: profile => ipcRenderer.invoke('nastech:backend:recycle', profile),
  resetBootstrap: () => ipcRenderer.invoke('nastech:bootstrap:reset'),
  updateHold: {
    recheck: () => ipcRenderer.invoke('nastech:update-hold:recheck'),
    quit: () => ipcRenderer.invoke('nastech:update-hold:quit'),
    startAnyway: (request: { holdId: string; confirmed: true }) =>
      ipcRenderer.invoke('nastech:update-hold:start-anyway', request)
  },
  repairBootstrap: () => ipcRenderer.invoke('nastech:bootstrap:repair'),
  cancelBootstrap: () => ipcRenderer.invoke('nastech:bootstrap:cancel'),
  onBootstrapEvent: callback => {
    const listener = (_event, payload) => callback(payload)
    ipcRenderer.on('nastech:bootstrap:event', listener)

    return () => ipcRenderer.removeListener('nastech:bootstrap:event', listener)
  },
  getVersion: (scope?: { connectionId?: string; profile?: string }) => ipcRenderer.invoke('nastech:version', scope),
  relaunchApp: () => ipcRenderer.invoke('nastech:app:relaunch'),
  getMachineProfile: () => ipcRenderer.invoke('nastech:machine:profile'),
  getRemoteDisplayReason: () => ipcRenderer.invoke('nastech:get-remote-display-reason'),
  uninstall: {
    summary: () => ipcRenderer.invoke('nastech:uninstall:summary'),
    run: mode => ipcRenderer.invoke('nastech:uninstall:run', { mode }),
    openAppsSettings: () => ipcRenderer.invoke('nastech:uninstall:openAppsSettings')
  },
  updates: {
    check: opts => ipcRenderer.invoke('nastech:updates:check', opts),
    apply: opts => ipcRenderer.invoke('nastech:updates:apply', opts),
    setChannel: name => ipcRenderer.invoke('nastech:updates:channel:set', name),
    getPrestage: () => ipcRenderer.invoke('nastech:updates:prestage:get'),
    setPrestage: enabled => ipcRenderer.invoke('nastech:updates:prestage:set', enabled),
    onStatus: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nastech:updates:status', listener)

      return () => ipcRenderer.removeListener('nastech:updates:status', listener)
    },
    onProgress: callback => {
      const listener = (_event, payload) => callback(payload)
      ipcRenderer.on('nastech:updates:progress', listener)

      return () => ipcRenderer.removeListener('nastech:updates:progress', listener)
    },
    takePendingRun: () => ipcRenderer.invoke('nastech:updates:metric:take'),
    ackPendingRun: sent => ipcRenderer.invoke('nastech:updates:metric:ack', sent),
    onPendingRun: callback => {
      const listener = () => callback()
      ipcRenderer.on('nastech:updates:metric:pending', listener)

      return () => ipcRenderer.removeListener('nastech:updates:metric:pending', listener)
    }
  },
  desktopMetrics: {
    setEnabled: (on, profile) => ipcRenderer.invoke('nastech:desktop-metrics:set-enabled', on, profile),
    takeRendererCrashes: () => ipcRenderer.invoke('nastech:desktop-metrics:crash:take'),
    ackRendererCrashes: sent => ipcRenderer.invoke('nastech:desktop-metrics:crash:ack', sent)
  },
  themes: {
    fetchMarketplace: id => ipcRenderer.invoke('nastech:vscode-theme:fetch', id),
    searchMarketplace: query => ipcRenderer.invoke('nastech:vscode-theme:search', query)
  },
  // Find-in-page (Ctrl/Cmd+F): delegates to Electron's
  // webContents.findInPage on the IPC sender's window so a Cmd+F pressed
  // in a secondary session window searches THAT window, not the primary.
  // `onFoundInPage` returns the unsubscribe fn; the renderer wires it via
  // `initFindInPageListener` in store/find-in-page.ts and tears it down
  // when the FindBar unmounts.
  findInPage: (query, options) => ipcRenderer.invoke('nastech:find-in-page', query, options),
  stopFindInPage: () => ipcRenderer.invoke('nastech:stop-find-in-page'),
  onFoundInPage: callback => {
    const listener = (_event, result) => callback(result)
    ipcRenderer.on('nastech:found-in-page', listener)

    return () => ipcRenderer.removeListener('nastech:found-in-page', listener)
  },
  // Main-process `before-input-event` forwards Ctrl/Cmd+F here so renderer
  // can open the FindBar even when the GTK compositor has already grabbed
  // the chord at the windowing layer (#81727).
  onOpenFindBarRequested: callback => {
    const listener = () => callback()
    ipcRenderer.on('nastech:open-find-bar', listener)

    return () => ipcRenderer.removeListener('nastech:open-find-bar', listener)
  }
})
