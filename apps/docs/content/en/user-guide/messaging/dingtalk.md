---
sidebar_position: 10
title: "DingTalk"
description: "DingTalk moved out of Nastech core into the dingtalk Nastech Labs plugin"
---

# DingTalk

:::warning[Nastech Labs plugin]
DingTalk is now a Nastech Labs plugin: built by Nastech Research, not supported, and likely not maintained going forward. Fixes from the community are welcome.
:::

The [DingTalk](https://www.dingtalk.com/) gateway platform (Stream Mode bot, AI Cards, QR-code setup) is no longer part of Nastech core. It ships as the `dingtalk` plugin in [NastechResearch/nastech-labs-plugins](https://github.com/NastechResearch/nastech-labs-plugins/tree/main/dingtalk), which carries the full setup guide.

## Install

```bash
nastech plugins install dingtalk
```

Answer yes when it asks to enable the plugin (or add `--enable`). Plugins are installed per agent; use `nastech -p <profile> plugins install dingtalk` for another agent. Restart the gateway afterwards so it serves the platform.

Every name stays the same: the `DINGTALK_*` environment variables (`DINGTALK_CLIENT_ID`, `DINGTALK_CLIENT_SECRET`, `DINGTALK_ALLOWED_USERS`, `DINGTALK_HOME_CHANNEL`, ...), the `platforms.dingtalk` block in `config.yaml`, the `dingtalk` platform name for cron and webhook delivery, and the `nastech-dingtalk` toolset.

:::info[Upgrading from a release that bundled DingTalk]
Nothing to do for an agent whose `config.yaml` is from before the move. Every such agent that was already using DingTalk (`DINGTALK_CLIENT_ID` plus `DINGTALK_CLIENT_SECRET` in its `.env`, or `platforms.dingtalk` enabled in `config.yaml`) gets the plugin installed automatically from the catalog by `nastech update`, or the first time the agent runs (CLI or gateway start; this honours `security.allow_lazy_installs`). A failed attempt is retried with a backoff; `nastech update` always retries. This happens once per agent: if you later remove the plugin (`nastech plugins remove dingtalk`), it stays removed. A webhook-only agent (`DINGTALK_WEBHOOK_URL` for cron delivery) counts as using DingTalk too.

An agent that sets DingTalk up after upgrading gets nothing installed: Nastech Labs code is installed only when you ask, so the agent and gateway print one line naming `nastech plugins install dingtalk`. Run it, and answer yes when it asks to enable the plugin (the default is no; `nastech plugins enable dingtalk` turns it on later). The dashboard and Desktop Channels pages do not offer Nastech Labs platforms in their list of platforms to add, but once the plugin is enabled and loaded DingTalk appears there and is configured like any other channel.

"From before the move" means the agent's `config.yaml` carries a schema stamp below 55 (`_config_version`), or recorded DingTalk use when it reached 55. An agent with DingTalk settings only in `.env` and no stamped `config.yaml` looks exactly like a new setup, so it is told the command instead: if you ran DingTalk that way before upgrading, run `nastech plugins install dingtalk` once.
:::
