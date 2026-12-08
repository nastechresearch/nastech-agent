import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { PortalStatusBarItems } from '@/app/redesign/portal-status-bar'
import { StatusbarControls } from '@/app/shell/statusbar-controls'
import { useWorkspaceStatusbarItem } from '@/app/shell/workspace-statusbar-item'
import type * as DesktopFs from '@/lib/desktop-fs'
import { $projectTree, $startWorkSessionRequest } from '@/store/projects'
import { $gatewayState } from '@/store/session'

const selectDesktopPaths = vi.hoisted(() => vi.fn<(options?: unknown) => Promise<string[]>>())
const setActiveProject = vi.hoisted(() => vi.fn(async () => {}))
const refreshProjectTree = vi.hoisted(() => vi.fn(async () => {}))
const scanAndRecordRepos = vi.hoisted(() => vi.fn(async () => {}))

vi.mock('@/lib/desktop-fs', async importOriginal => ({
  ...(await importOriginal<typeof DesktopFs>()),
  selectDesktopPaths
}))

vi.mock('@/store/projects', async importOriginal => ({
  ...(await importOriginal<Record<string, unknown>>()),
  refreshProjectTree,
  scanAndRecordRepos,
  setActiveProject
}))

interface HarnessProps {
  busy?: boolean
  changeSessionCwd?: (cwd: string, sessionId?: string) => Promise<void>
  currentCwd: string
  focusedRowConnectionId?: string
  focusedRuntimeId?: null | string
  portal?: boolean
  primaryFocused?: boolean
}

function WorkspaceBarHarness({
  busy = false,
  changeSessionCwd = async () => {},
  currentCwd,
  focusedRowConnectionId = '',
  focusedRuntimeId = null,
  portal = false,
  primaryFocused = true
}: HarnessProps) {
  const item = useWorkspaceStatusbarItem({
    busy,
    changeSessionCwd,
    currentCwd,
    focusedRowConnectionId,
    focusedRuntimeId,
    focusedWorkspaceRemote: false,
    offerLocalReveal: true,
    primaryFocused
  })

  return (
    <MemoryRouter>
      {portal ? (
        <PortalStatusBarItems contributed={new Set()} items={[item]} />
      ) : (
        <StatusbarControls items={[]} leftItems={[item]} />
      )}
    </MemoryRouter>
  )
}

/** A whole press, down then up, as a real pointer sends it. On the Portal bar a menu chip opens when
 *  the press is let go, since a press there may turn into a drag; the classic bar opens at the press. */
function pressAndRelease(target: Element) {
  const pointer = { button: 0, ctrlKey: false, isPrimary: true, pointerId: 1, pointerType: 'mouse' }

  fireEvent.pointerDown(target, pointer)
  fireEvent.pointerUp(target, pointer)
}

describe('useWorkspaceStatusbarItem', () => {
  beforeEach(() => {
    selectDesktopPaths.mockReset()
    setActiveProject.mockClear()
    refreshProjectTree.mockClear()
    scanAndRecordRepos.mockClear()
    $gatewayState.set('open')
    $startWorkSessionRequest.set(null)
    $projectTree.set([
      {
        id: 'proj-1',
        label: 'Nastech Desktop',
        path: '/work/nastech-desktop',
        repos: [],
        sessionCount: 2
      },
      {
        id: 'proj-2',
        label: 'Docs Site',
        path: '/work/docs-site',
        repos: [],
        sessionCount: 1
      }
    ])
  })

  afterEach(() => {
    cleanup()
    $projectTree.set([])
    $startWorkSessionRequest.set(null)
    $gatewayState.set('closed')
  })

  it.each([
    ['classic statusbar', false],
    ['portal statusbar', true]
  ])('stays visible as Home on folderless chats in %s and attaches a picked project', async (_surface, portal) => {
    const changeSessionCwd = vi.fn(async () => {})

    render(<WorkspaceBarHarness changeSessionCwd={changeSessionCwd} currentCwd="" portal={portal} />)

    const trigger = screen.getByRole('button', { name: 'Home' })
    pressAndRelease(trigger)

    const homeItem = await screen.findByRole('menuitem', { name: 'Home' })
    expect(screen.queryByRole('menuitem', { name: 'Copy path' })).toBeNull()
    expect(screen.queryByRole('menuitem', { name: 'Reveal in filetree' })).toBeNull()
    expect(screen.getByRole('menuitem', { name: 'Change working directory' })).toBeTruthy()

    // Clicking Home when already Home must not start a duplicate Home session.
    fireEvent.click(homeItem)
    expect($startWorkSessionRequest.get()).toBeNull()

    pressAndRelease(trigger)
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Docs Site' }))

    await waitFor(() => expect(changeSessionCwd).toHaveBeenCalledWith('/work/docs-site', undefined))
    expect(setActiveProject).toHaveBeenCalledWith('proj-2')
  })

  it('offers Home from a folder chat and starts a detached Home session', async () => {
    render(<WorkspaceBarHarness currentCwd="/work/nastech-desktop" portal />)

    const trigger = screen.getByRole('button', { name: 'Nastech Desktop' })
    pressAndRelease(trigger)

    expect(await screen.findByRole('menuitem', { name: 'Copy path' })).toBeTruthy()
    fireEvent.click(screen.getByRole('menuitem', { name: 'Home' }))

    expect($startWorkSessionRequest.get()).toMatchObject({ openTab: true, path: null })
  })

  it('moves a worktree chat back to its project root but skips a pick of the folder it is already in', async () => {
    $projectTree.set([
      {
        id: 'proj-1',
        label: 'Nastech Desktop',
        path: '/work/nastech-desktop',
        repos: [
          {
            groups: [
              { id: 'main', isMain: true, label: 'main', path: '/work/nastech-desktop', sessions: [] },
              { id: 'retry', label: 'retry', path: '/work/nastech-desktop-retry', sessions: [] }
            ],
            id: '/work/nastech-desktop',
            label: 'nastech-desktop',
            path: '/work/nastech-desktop',
            sessionCount: 0
          }
        ],
        sessionCount: 2
      }
    ])
    const changeSessionCwd = vi.fn(async () => {})

    const { rerender } = render(
      <WorkspaceBarHarness changeSessionCwd={changeSessionCwd} currentCwd="/work/nastech-desktop-retry" portal />
    )

    pressAndRelease(screen.getByRole('button', { name: 'Nastech Desktop' }))
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Nastech Desktop' }))
    await waitFor(() => expect(changeSessionCwd).toHaveBeenCalledWith('/work/nastech-desktop', undefined))

    rerender(<WorkspaceBarHarness changeSessionCwd={changeSessionCwd} currentCwd="/work/nastech-desktop/" portal />)
    pressAndRelease(screen.getByRole('button', { name: 'Nastech Desktop' }))
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Nastech Desktop' }))
    expect(changeSessionCwd).toHaveBeenCalledTimes(1)
  })

  it('opens the directory picker without a stale defaultPath from a Home chat', async () => {
    const changeSessionCwd = vi.fn(async () => {})
    selectDesktopPaths.mockResolvedValueOnce(['/work/new-folder'])

    render(<WorkspaceBarHarness changeSessionCwd={changeSessionCwd} currentCwd="" portal />)

    pressAndRelease(screen.getByRole('button', { name: 'Home' }))
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Change working directory' }))

    await waitFor(() => expect(changeSessionCwd).toHaveBeenCalledWith('/work/new-folder', undefined))
    expect(selectDesktopPaths).toHaveBeenCalledWith(
      expect.objectContaining({ defaultPath: undefined, directories: true })
    )
  })

  it('lazily hydrates the project tree when opening the workspace menu with an empty tree', async () => {
    $projectTree.set([])
    render(<WorkspaceBarHarness currentCwd="" portal />)

    pressAndRelease(screen.getByRole('button', { name: 'Home' }))
    expect(refreshProjectTree).toHaveBeenCalledTimes(1)
    await waitFor(() => expect(scanAndRecordRepos).toHaveBeenCalledTimes(1))
  })

  it('hides project switching on cold or remote-owned tiles while keeping Home available', async () => {
    render(
      <WorkspaceBarHarness currentCwd="/work/nastech-desktop" focusedRuntimeId={null} portal primaryFocused={false} />
    )

    pressAndRelease(screen.getByRole('button', { name: 'Nastech Desktop' }))
    expect(await screen.findByRole('menuitem', { name: 'Home' })).toBeTruthy()
    expect(screen.queryByRole('menuitem', { name: 'Docs Site' })).toBeNull()
    expect(screen.queryByRole('menuitem', { name: 'Change working directory' })).toBeNull()
  })
})
