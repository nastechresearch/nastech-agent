// IPC surface for git-driven features: worktree management ("Start work"),
// the composer coding rail's repo status, the Codex-style review pane, and
// repo-first project discovery. Extracted from main.ts; the git/gh binary
// resolvers stay injected because main.ts also uses them for self-update and
// plugin installs.
import { ipcMain } from 'electron'

import type * as GitRepoScan from './git-repo-scan'
import type * as GitReviewOps from './git-review-ops'
import type * as GitWorktreeOps from './git-worktree-ops'

let gitReviewOpsPromise: Promise<typeof GitReviewOps> | undefined
let gitWorktreeOpsPromise: Promise<typeof GitWorktreeOps> | undefined
let gitRepoScanPromise: Promise<typeof GitRepoScan> | undefined

const loadReviewOps = () =>
  (gitReviewOpsPromise ??= import('./git-review-ops').catch(err => {
    gitReviewOpsPromise = undefined
    throw err
  }))
const loadWorktreeOps = () =>
  (gitWorktreeOpsPromise ??= import('./git-worktree-ops').catch(err => {
    gitWorktreeOpsPromise = undefined
    throw err
  }))
const loadRepoScan = () =>
  (gitRepoScanPromise ??= import('./git-repo-scan').catch(err => {
    gitRepoScanPromise = undefined
    throw err
  }))

export interface GitIpcDeps {
  resolveGitBinary: () => string | null
  resolveGhBinary: () => string | null
}

export function registerGitIpc({ resolveGitBinary, resolveGhBinary }: GitIpcDeps) {
  // Git-driven worktree management ("Start work" flow). Errors surface to the
  // renderer as rejected promises so it can toast a friendly message.
  ipcMain.handle('nastech:git:worktreeList', async (_event, repoPath) =>
    (await loadWorktreeOps()).listWorktrees(repoPath, resolveGitBinary())
  )

  ipcMain.handle('nastech:git:worktreeAdd', async (_event, repoPath, options) =>
    (await loadWorktreeOps()).addWorktree(repoPath, options || {}, resolveGitBinary())
  )

  ipcMain.handle('nastech:git:worktreeRemove', async (_event, repoPath, worktreePath, options) =>
    (await loadWorktreeOps()).removeWorktree(repoPath, worktreePath, options || {}, resolveGitBinary())
  )

  ipcMain.handle('nastech:git:branchSwitch', async (_event, repoPath, branch) =>
    (await loadWorktreeOps()).switchBranch(repoPath, branch, resolveGitBinary())
  )

  ipcMain.handle('nastech:git:branchList', async (_event, repoPath) =>
    (await loadWorktreeOps()).listBranches(repoPath, resolveGitBinary())
  )

  ipcMain.handle('nastech:git:baseBranchList', async (_event, repoPath) =>
    (await loadWorktreeOps()).listBaseBranches(repoPath, resolveGitBinary())
  )

  // Compact repo status (branch, ahead/behind, change counts + files) for the
  // composer coding rail. Returns null on a non-repo / remote backend so the rail
  // hides cleanly rather than erroring.
  ipcMain.handle('nastech:git:repoStatus', async (_event, repoPath) =>
    (await loadReviewOps()).repoStatus(repoPath, resolveGitBinary())
  )

  // Codex-style review pane: list changed files for a scope, fetch one file's
  // unified diff, and stage / unstage / revert. Reads return empty on failure;
  // mutations reject so the renderer can toast.
  ipcMain.handle('nastech:git:review:list', async (_event, repoPath, scope, baseRef) =>
    (await loadReviewOps()).reviewList(repoPath, scope, baseRef, resolveGitBinary())
  )
  ipcMain.handle('nastech:git:review:diff', async (_event, repoPath, filePath, scope, baseRef, staged) =>
    (await loadReviewOps()).reviewDiff(repoPath, filePath, scope, baseRef, staged, resolveGitBinary())
  )
  // Working-tree-vs-HEAD diff for one file (the preview's "show the diff" view).
  ipcMain.handle('nastech:git:fileDiff', async (_event, repoPath, filePath) =>
    (await loadReviewOps()).fileDiffVsHead(repoPath, filePath, resolveGitBinary())
  )
  ipcMain.handle('nastech:git:review:stage', async (_event, repoPath, filePath) =>
    (await loadReviewOps()).reviewStage(repoPath, filePath ?? null, resolveGitBinary())
  )
  ipcMain.handle('nastech:git:review:unstage', async (_event, repoPath, filePath) =>
    (await loadReviewOps()).reviewUnstage(repoPath, filePath ?? null, resolveGitBinary())
  )
  ipcMain.handle('nastech:git:review:revert', async (_event, repoPath, filePath) =>
    (await loadReviewOps()).reviewRevert(repoPath, filePath ?? null, resolveGitBinary())
  )
  ipcMain.handle('nastech:git:review:revParse', async (_event, repoPath, ref) =>
    (await loadReviewOps()).reviewRevParse(repoPath, ref, resolveGitBinary())
  )
  ipcMain.handle('nastech:git:review:commit', async (_event, repoPath, message, push) =>
    (await loadReviewOps()).reviewCommit(repoPath, message, Boolean(push), resolveGitBinary())
  )
  ipcMain.handle('nastech:git:review:commitContext', async (_event, repoPath) =>
    (await loadReviewOps()).reviewCommitContext(repoPath, resolveGitBinary())
  )
  ipcMain.handle('nastech:git:review:push', async (_event, repoPath) =>
    (await loadReviewOps()).reviewPush(repoPath, resolveGitBinary())
  )
  ipcMain.handle('nastech:git:review:shipInfo', async (_event, repoPath) =>
    (await loadReviewOps()).reviewShipInfo(repoPath, resolveGhBinary(), resolveGitBinary())
  )
  ipcMain.handle('nastech:git:review:prList', async (_event, repoPath, branches, numbers) =>
    (await loadReviewOps()).reviewPrList(repoPath, resolveGhBinary(), branches, numbers, resolveGitBinary())
  )
  ipcMain.handle('nastech:git:review:createPr', async (_event, repoPath) =>
    (await loadReviewOps()).reviewCreatePr(repoPath, resolveGitBinary(), resolveGhBinary())
  )

  // Repo-first project discovery: scan bounded roots for git repos (pure fs walk,
  // no native addon). Never throws to the renderer — failures yield an empty list.
  ipcMain.handle('nastech:git:scanRepos', async (_event, roots, options) => {
    try {
      return await (await loadRepoScan()).scanGitRepos(roots || [], options || {})
    } catch {
      return []
    }
  })
}
