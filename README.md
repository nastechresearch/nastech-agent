<p align="center">
  <img src="assets/banner.png" alt="Nastech Agent" width="100%">
</p>

# Nastech Agent 𓄃
<p align="center">
  <a href="https://nastechresearch.github.io/nastech-agent/">Nastech Agent</a> | <a href="https://nastechresearch.github.io/nastech-agent/">Nastech Desktop</a>
</p>
<p align="center">
  <a href="https://nastechresearch.github.io/nastech-agent/docs/"><img src="https://img.shields.io/badge/Docs-nastech--agent.nastechresearch.github.io-FFD700?style=for-the-badge" alt="Documentation"></a>
  <a href="https://discord.gg/NastechResearch"><img src="https://img.shields.io/badge/Discord-5865F2?style=for-the-badge&logo=discord&logoColor=white" alt="Discord"></a>
  <a href="https://github.com/NastechResearch/nastech-agent/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="License: MIT"></a>
  <a href="https://nastechresearch.github.io/nastech-agent"><img src="https://img.shields.io/badge/Built%20by-Nastech%20Research-blueviolet?style=for-the-badge" alt="Built by Nastech Research"></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/Lang-中文-red?style=for-the-badge" alt="中文"></a>
  <a href="README.ur-pk.md"><img src="https://img.shields.io/badge/Lang-اردو-green?style=for-the-badge" alt="اردو"></a>
  <a href="README.es.md"><img src="https://img.shields.io/badge/Lang-Español-orange?style=for-the-badge" alt="Español"></a>
</p>

**The self-improving AI agent built by [Nastech Research](https://nastechresearch.github.io/nastech-agent).** It's the only agent with a built-in learning loop — it creates skills from experience, improves them during use, nudges itself to persist knowledge, searches its own past conversations, and builds a deepening model of who you are across sessions. Run it on a $5 VPS, a GPU cluster, or serverless infrastructure that costs nearly nothing when idle. It's not tied to your laptop — talk to it from Telegram while it works on a cloud VM.

Use any model you want — [Nastech Portal](https://portal.nastechresearch.github.io), OpenRouter, OpenAI, your own endpoint, and [many others](https://nastechresearch.github.io/nastech-agent/docs/integrations/providers). Switch with `nastech model` — no code changes, no lock-in.

<table>
<tr><td><b>A real terminal interface</b></td><td>Full TUI with multiline editing, slash-command autocomplete, conversation history, interrupt-and-redirect, and streaming tool output.</td></tr>
<tr><td><b>Lives where you do</b></td><td>Telegram, Discord, Slack, WhatsApp, Signal, and CLI — all from a single gateway process. Voice memo transcription, cross-platform conversation continuity.</td></tr>
<tr><td><b>A closed learning loop</b></td><td>Agent-curated memory with periodic nudges. Autonomous skill creation after complex tasks. Skills self-improve during use. FTS5 session search with LLM summarization for cross-session recall. <a href="https://github.com/plastic-labs/honcho">Honcho</a> dialectic user modeling. Compatible with the <a href="https://agentskills.io">agentskills.io</a> open standard.</td></tr>
<tr><td><b>Scheduled automations</b></td><td>Built-in cron scheduler with delivery to any platform. Daily reports, nightly backups, weekly audits — all in natural language, running unattended.</td></tr>
<tr><td><b>Delegates and parallelizes</b></td><td>Spawn isolated subagents for parallel workstreams. In Desktop, choose their provider, model, and limits under Settings → Model → Subagents, then Apply the complete route. Write Python scripts that call tools via RPC, collapsing multi-step pipelines into zero-context-cost turns.</td></tr>
<tr><td><b>Runs anywhere, not just your laptop</b></td><td>Six built-in terminal backends — local, Docker, SSH, Modal, Daytona, and Vercel Sandbox — plus plugin backends such as Singularity/Apptainer. Daytona and Modal offer serverless persistence — your agent's environment hibernates when idle and wakes on demand, costing nearly nothing between sessions. Run it on a $5 VPS or a GPU cluster.</td></tr>
<tr><td><b>Research-ready</b></td><td>Batch trajectory generation, trajectory compression for training the next generation of tool-calling models.</td></tr>
</table>

---

## Quick Install

### Linux, macOS, WSL2

```bash
curl -fsSL https://nastechresearch.github.io/nastech-agent/install.sh | bash
```

### Windows (native, PowerShell)

> **Heads up:** Native Windows runs Nastech without WSL — CLI, gateway, TUI, and tools all work natively. If you'd rather use WSL2, the Linux/macOS one-liner above works there too. Found a bug? Please [file issues](https://github.com/NastechResearch/nastech-agent/issues).

Run this in PowerShell:

```powershell
iex (irm https://nastechresearch.github.io/nastech-agent/install.ps1)
```

The source installer delegates Python 3.14, Node.js, npm, pnpm, ripgrep, FFmpeg,
and Python dependencies to PM. If Git is absent, it stages the verified Git
for Windows archive in Nastech' tool store. It does not replace your system Git.
See [installation methods](https://nastechresearch.github.io/nastech-agent/docs/getting-started/installation)
for the separate MSIX/App Installer package and its update ownership.

> **Android / Termux:** A signed APT repository is available for aarch64 devices, with a `stable` channel (tagged releases) and a prerelease `canary` channel. The package includes Python, Node.js, and the TUI. Use the [Termux guide](https://nastechresearch.github.io/nastech-agent/docs/getting-started/termux), not the desktop/server installer script.
>
> **Windows:** Native Windows is fully supported — the PowerShell one-liner above installs everything. If you'd rather use WSL2, the Linux command works there too. Native Windows install lives under `%LOCALAPPDATA%\nastech`; WSL2 installs under `~/.nastech` as on Linux.

After installation:

```bash
source ~/.bashrc    # reload shell (or: source ~/.zshrc)
nastech              # start chatting!
```

### Troubleshooting

#### Windows Defender or antivirus flags `uv.exe` as malware

If your antivirus (Bitdefender, Windows Defender, etc.) quarantines `uv.exe` from the Nastech `bin` folder (`%LOCALAPPDATA%\nastech\bin\uv.exe`), this is a **false positive**. The file is Astral's `uv` — the Rust Python package manager Nastech bundles to manage its Python environment. ML-based antivirus engines commonly flag unsigned Rust binaries that download and install packages.

**To verify your copy is authentic:**

```powershell
# Install GitHub CLI if needed
winget install --id GitHub.cli

# Login to GitHub
gh auth login

# Run verification
$uv = "$env:LOCALAPPDATA\nastech\bin\uv.exe"
$ver = (& $uv --version).Split(' ')[1]
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$zip = "$env:TEMP\uv.zip"
Invoke-WebRequest "https://github.com/astral-sh/uv/releases/download/$ver/uv-x86_64-pc-windows-msvc.zip" -OutFile $zip -UseBasicParsing
gh attestation verify $zip --repo astral-sh/uv
Expand-Archive $zip "$env:TEMP\uv_x" -Force
(Get-FileHash "$env:TEMP\uv_x\uv.exe").Hash -eq (Get-FileHash $uv).Hash
```

If attestation says "Verification succeeded" and the last line prints `True`, you're good.

**To whitelist Nastech:**
- **Windows Defender:** Run PowerShell as Admin → `Add-MpPreference -ExclusionPath "$env:LOCALAPPDATA\nastech\bin"`
- **Bitdefender:** Add an exception in the Bitdefender console (Protection > Antivirus > Settings > Manage Exceptions)
- Whitelist the **folder**, not the file hash — Nastech updates `uv` and the hash changes every version

For more context, see the upstream Astral reports: [astral-sh/uv#13553](https://github.com/astral-sh/uv/issues/13553), [astral-sh/uv#15011](https://github.com/astral-sh/uv/issues/15011), [astral-sh/uv#10079](https://github.com/astral-sh/uv/issues/10079).

---

## Getting Started

```bash
nastech              # Interactive CLI — start a conversation
nastech model        # Choose your LLM provider and model
nastech tools        # Configure which tools are enabled
nastech config set   # Set individual config values
nastech config get   # Print individual config values
nastech gateway      # Start the messaging gateway (Telegram, Discord, etc.)
nastech setup        # Run the full setup wizard (configures everything at once)
nastech update       # Update to the latest version
nastech doctor       # Diagnose any issues
```

📖 **[Full documentation →](https://nastechresearch.github.io/nastech-agent/docs/)**

---

## Skip the API-key collection — Nastech Portal

Nastech works with whatever provider you want — that's not changing. But if you'd rather not collect five separate API keys for the model, web search, image generation, TTS, and a cloud browser, **[Nastech Portal](https://portal.nastechresearch.github.io)** covers all of them under one subscription:

- **300+ models** — pick any of them with `/model <name>`
- **Tool Gateway** — web search, image generation (FAL), text-to-speech (OpenAI), cloud browser (Browser Use), all routed through your sub. No extra accounts.

One command from a fresh install:

```bash
nastech setup --portal
```

That logs you in via OAuth, sets Nastech as your provider, and turns on the Tool Gateway. Check what's wired up any time with `nastech portal info`. Full details on the [Tool Gateway docs page](https://nastechresearch.github.io/nastech-agent/docs/user-guide/features/tool-gateway).

You can still bring your own keys per-tool whenever you want — the gateway is per-backend, not all-or-nothing.

---

## CLI vs Messaging Quick Reference

Nastech has two entry points: start the terminal UI with `nastech`, or run the gateway and talk to it from Telegram, Discord, Slack, WhatsApp, Signal, or Email. Once you're in a conversation, many slash commands are shared across both interfaces.

| Action                         | CLI                                           | Messaging platforms                                                              |
| ------------------------------ | --------------------------------------------- | -------------------------------------------------------------------------------- |
| Start chatting                 | `nastech`                                      | Run `nastech gateway setup` + `nastech gateway start`, then send the bot a message |
| Start fresh conversation       | `/new` or `/reset`                            | `/new` or `/reset`                                                               |
| Change model                   | `/model [provider:model]`                     | `/model [provider:model]`                                                        |
| Set a personality              | `/personality [name]`                         | `/personality [name]`                                                            |
| Retry or undo the last turn    | `/retry`, `/undo`                             | `/retry`, `/undo`                                                                |
| Compress context / check usage | `/compress`, `/usage`, `/insights [--days N]` | `/compress`, `/usage`, `/insights [days]`                                        |
| Browse skills                  | `/skills` or `/<skill-name>`                  | `/<skill-name>`                                                                  |
| Interrupt current work         | `Ctrl+C` or send a new message                | `/stop` or send a new message                                                    |
| Platform-specific status       | `/platforms`                                  | `/status`, `/sethome`                                                            |

For the full command lists, see the [CLI guide](https://nastechresearch.github.io/nastech-agent/docs/user-guide/cli) and the [Messaging Gateway guide](https://nastechresearch.github.io/nastech-agent/docs/user-guide/messaging).

---

## Documentation

All documentation lives at **[nastechresearch.github.io/nastech-agent/docs](https://nastechresearch.github.io/nastech-agent/docs/)**:

| Section                                                                                             | What's Covered                                             |
| --------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| [Quickstart](https://nastechresearch.github.io/nastech-agent/docs/getting-started/quickstart)                 | Install → setup → first conversation in 2 minutes          |
| [CLI Usage](https://nastechresearch.github.io/nastech-agent/docs/user-guide/cli)                              | Commands, keybindings, personalities, sessions             |
| [Configuration](https://nastechresearch.github.io/nastech-agent/docs/user-guide/configuration)                | Config file, providers, models, all options                |
| [Messaging Gateway](https://nastechresearch.github.io/nastech-agent/docs/user-guide/messaging)                | Telegram, Discord, Slack, WhatsApp, Signal, Home Assistant |
| [Security](https://nastechresearch.github.io/nastech-agent/docs/user-guide/security)                          | Command approval, DM pairing, container isolation          |
| [Tools & Toolsets](https://nastechresearch.github.io/nastech-agent/docs/user-guide/features/tools)            | 40+ tools, toolset system, terminal backends               |
| [Skills System](https://nastechresearch.github.io/nastech-agent/docs/user-guide/features/skills)              | Procedural memory, Skills Hub, creating skills             |
| [Memory](https://nastechresearch.github.io/nastech-agent/docs/user-guide/features/memory)                     | Persistent memory, user profiles, best practices           |
| [MCP Integration](https://nastechresearch.github.io/nastech-agent/docs/user-guide/features/mcp)               | Connect any MCP server for extended capabilities           |
| [Cron Scheduling](https://nastechresearch.github.io/nastech-agent/docs/user-guide/features/cron)              | Scheduled tasks with platform delivery                     |
| [Context Files](https://nastechresearch.github.io/nastech-agent/docs/user-guide/features/context-files)       | Project context that shapes every conversation             |
| [Architecture](https://nastechresearch.github.io/nastech-agent/docs/developer-guide/architecture)             | Project structure, agent loop, key classes                 |
| [Contributing](https://nastechresearch.github.io/nastech-agent/docs/developer-guide/contributing)             | Development setup, PR process, code style                  |
| [CLI Reference](https://nastechresearch.github.io/nastech-agent/docs/reference/cli-commands)                  | All commands and flags                                     |
| [Environment Variables](https://nastechresearch.github.io/nastech-agent/docs/reference/environment-variables) | Complete env var reference                                 |

---

## Migrating from OpenClaw or another agent

If you're coming from OpenClaw, Claude Code, Codex CLI or Cursor, Nastech can import your settings, memories and skills (and, for OpenClaw, API keys when you ask for them).

**During setup:** `nastech setup` asks whether to import from another agent, pre-selects the ones it finds (`~/.openclaw`, `~/.claude`, `~/.codex`, `~/.cursor`), installs the official `agent-importers` plugin and runs the import with a preview first.

**Anytime after install:**

```bash
nastech plugins install agent-importers          # once per profile
nastech import-agent openclaw                    # interactive migration (full preset)
nastech import-agent openclaw --dry-run          # preview what would be migrated
nastech import-agent openclaw --migrate-secrets  # also bring allowlisted API keys
nastech import-agent claude-code                 # or codex / cursor
```

What gets imported from OpenClaw:

- **SOUL.md** — persona file
- **Memories** — MEMORY.md and USER.md entries
- **Skills** — user-created skills → `~/.nastech/skills/openclaw-imports/`
- **Command allowlist** — approval patterns
- **Messaging settings** — platform configs, allowed users, working directory
- **API keys** — allowlisted secrets (Telegram, OpenRouter, OpenAI, Anthropic, ElevenLabs), only with `--migrate-secrets`
- **TTS assets** — workspace audio files
- **Workspace instructions** — AGENTS.md (with `--workspace-target`)

`nastech claw migrate` still works as the older spelling. See the [OpenClaw migration guide](https://nastechresearch.github.io/nastech-agent/docs/guides/migrate-from-openclaw) and [Import from Other Agents](https://nastechresearch.github.io/nastech-agent/docs/user-guide/import-from-other-agents).

---

## Contributing

We welcome contributions! See the [Contributing Guide](https://nastechresearch.github.io/nastech-agent/docs/developer-guide/contributing) for development setup, code style, and PR process.

Start with the [PM developer workflow](apps/docs/content/en/reference/package-management.md#developer-workflow)
for activation, daily use, dependency changes, and leaving the environment.
[Development Setup](CONTRIBUTING.md#development-setup) covers the separate test environment and verification commands.

---

## Community

- 💬 [Discord](https://discord.gg/NastechResearch)
- 📚 [Skills Hub](https://agentskills.io)
- 🐛 [Issues](https://github.com/NastechResearch/nastech-agent/issues)
- 🔌 [computer-use-linux](https://github.com/avifenesh/computer-use-linux) — Linux desktop-control MCP server for Nastech and other MCP hosts, with AT-SPI accessibility trees, Wayland/X11 input, screenshots, and compositor window targeting.
- 🔌 [NastechClaw](https://github.com/AaronWong1999/hermesclaw) — Community WeChat bridge: Run Nastech Agent and OpenClaw on the same WeChat account.

---

## License

MIT — see [LICENSE](LICENSE).

**Forks & third-party credentials:** Open-source forks and redistributions of Nastech Agent need their own Google Cloud OAuth client and must not reuse Nastech Research's Client ID. A fork's own client will not get Connect with Gemini access unless Google approves it.

Built by [Nastech Research](https://nastechresearch.github.io/nastech-agent).
