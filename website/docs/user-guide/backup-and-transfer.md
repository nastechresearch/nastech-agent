---
sidebar_position: 8
title: "Backup & Transfer"
description: "Back up your whole agent, or replace a Nastech Cloud agent with it, from Settings"
---

# Backup & Transfer

**Settings ▸ Backup & Transfer** in Nastech Desktop (and the Webapp) does two things:

- **Back up** saves your whole agent to one file.
- **Transfer to Nastech Cloud** replaces one of your Nastech Cloud agents with this agent. You can undo it.

On a Webapp that Nastech Cloud itself serves, the section is called **Backup** and has only the backup. That tab already is a cloud agent.

## Back up

**Back up** runs [`nastech backup`](../reference/cli-commands.md#nastech-backup) on the agent Settings is showing, then asks where to save the zip. The zip holds the whole Nastech home: every agent, memory, persona, skills, conversations, scheduled jobs, settings, and your keys and logins (`.env`, `auth.json`). Keep it private. To restore it, run `nastech import <zip>`.

## Transfer to Nastech Cloud

1. Sign in to Nastech Portal if the section asks you to. It then lists your Nastech Cloud agents.
2. Pick the agent to replace.
3. Read what gets replaced and what the agent keeps, tick **I understand this replaces &lt;agent&gt;**, and click **Replace &lt;agent&gt;**.

Nastech checks that the cloud agent can receive a transfer (one older than this feature says it needs a Nastech update), backs up this agent, copies the backup to the cloud agent a few megabytes at a time, and the cloud agent restores it with `nastech import --keep-host --messaging-off --routines-paused`. Once its gateway has finished what it was doing, and before it changes anything, the cloud agent backs itself up. That backup is the undo point. **Cancel** is there while backing up and copying; once the restore has started it cannot be stopped, so the button goes away.

**What comes over:** memory, persona (SOUL.md), skills, conversations, scheduled jobs, every agent, settings, and your API keys and logins (other than Nastech Portal). It replaces the agent: what the backup does not have is removed. An agent that only exists on the cloud side stays as it is. Never removed: the cloud agent's workspace and its own dotfiles (`.ssh`, `.gitconfig`, `.config`).

**What the cloud agent keeps:** its Nastech Portal sign-in, its model and provider, its Nastech Cloud tools (web, images, voice), its dashboard sign-in, and its scheduler settings. Nastech Cloud set these up, and they already work there.

**Messaging bots** (Telegram, Discord, Slack…) come over with their tokens, allowlists and settings, but switched off on the cloud agent: a bot token can only be used by one running Nastech at a time, so this computer keeps answering. The done screen names the bots that came over switched off. When you're ready, switch each one over on the **Messaging** page: off on this computer, on for the cloud agent. Undo puts the cloud agent's own bots back as they were.

**Routines** (scheduled jobs) come over paused on the cloud agent, before it can run them, so each one keeps running on this computer only. The done screen says how many it paused, when there were any. When you're ready, move each one on the **Routines** page: pause it on this computer, resume it on the cloud agent. A routine the transfer paused starts at its next scheduled time when you resume it there; runs it missed while paused are not caught up. Jobs that were already paused stay paused and resume the way they always have.

**Undo** on the done screen restores the cloud agent from its undo point, and removes what the transfer added. If a transfer fails part-way, the error screen offers **Undo** as well as **Retry**; Undo always uses the first undo point, taken before anything changed. **Start again** goes back to the agent list.

**Signing in from the Webapp:** the Webapp uses this install's own Nastech Portal sign-in (Settings ▸ Providers). If the browser is on another computer, the sign-in to the cloud agent ends on an address that computer can't open; paste that address into the field the section shows to finish.

**New cloud agent** opens Nastech Portal, where you create one. Nastech Desktop cannot create agents yet; `nastech cloud transfer --new` can (below).

## From the command line

On a computer with no screen, such as a VPS, `nastech cloud` does the same transfer over SSH. It uses this install's Nastech Portal sign-in. If you signed in before this command existed, sign in once more with `nastech auth add nastech` and keep **Open, create and start your Nastech Cloud machines** ticked on the Connect screen.

```bash
nastech cloud list                          # your Nastech Cloud agents
nastech cloud transfer                      # pick one to replace, or create a new one
nastech cloud transfer --agent my-agent     # replace this cloud agent
nastech cloud transfer --new my-agent       # create a cloud agent and move into it
nastech cloud undo --agent my-agent --archive <undo point>
```

What comes over and what the cloud agent keeps are the same as above: bots arrive switched off, routines arrive paused, and the cloud agent backs itself up first. The command prints that undo point and the exact `nastech cloud undo` line when it finishes, or when a restore fails part-way. A stopped or sleeping cloud agent is started first. `--new` checks with Nastech Portal that your team can create an agent, says what it costs a day, and waits for the new agent to be running before it copies anything. `--yes` skips the confirmation, for scripts.

To do it by hand instead:
```bash
nastech backup -o my-agent.zip                 # on this computer
# copy my-agent.zip to the cloud agent, then on it:
nastech import my-agent.zip --keep-host        # prints the undo point
nastech import <undo point> --force --keep-host   # undo
```

[`nastech import --keep-host`](../reference/cli-commands.md#--keep-host-replace-an-agent-but-keep-its-hosts-setup) lists exactly what it keeps.
