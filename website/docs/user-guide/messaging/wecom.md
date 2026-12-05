---
sidebar_position: 14
title: "WeCom (Enterprise WeChat)"
description: "WeCom moved out of Nastech core into the wecom Nastech Labs plugin"
---

# WeCom (Enterprise WeChat)

:::warning Nastech Labs plugin
WeCom is now a Nastech Labs plugin: built by Nastech Research, not supported, and likely not maintained going forward. Fixes from the community are welcome.
:::

The [WeCom](https://work.weixin.qq.com/) (Enterprise WeChat) gateway platform is no longer part of Nastech core. It ships as the `wecom` Nastech Labs plugin in [NastechResearch/nastech-labs-plugins](https://github.com/NastechResearch/nastech-labs-plugins/tree/main/wecom), which carries the full setup guide. The same plugin serves both WeCom modes: the AI Bot WebSocket gateway (this page) and the [self-built app callback](wecom-callback.md).

## Install

```bash
nastech plugins install wecom
```

Answer yes when it asks to enable the plugin (or add `--enable`). Plugins are installed per profile; use `nastech -p <profile> plugins install wecom` for another profile. Restart the gateway afterwards so it serves the platform.

Every name stays the same: the `WECOM_*` environment variables (`WECOM_BOT_ID`, `WECOM_SECRET`, `WECOM_WEBSOCKET_URL`, `WECOM_ALLOWED_USERS`, `WECOM_HOME_CHANNEL`, `WECOM_DM_POLICY`, `WECOM_GROUP_POLICY`, ...), the `platforms.wecom` block in `config.yaml` (`extra.bot_id`, `extra.secret`, `dm_policy`, `group_policy`, `allow_from`, `groups`, ...) and the `nastech-wecom` toolset name.

:::info Upgrading from a release that bundled WeCom
Nothing to do for a profile whose `config.yaml` is from before the move. Every such profile that was already using WeCom (`WECOM_BOT_ID` plus `WECOM_SECRET` in its `.env`, or `platforms.wecom.extra.bot_id` in `config.yaml`) gets the plugin installed automatically from the catalog by `nastech update`, or the first time the profile starts (agent or gateway start; this honours `security.allow_lazy_installs`). A failed attempt is retried with a backoff; `nastech update` always retries. This happens once per profile: if you later remove the plugin (`nastech plugins remove wecom`), it stays removed.

A profile that sets WeCom up after upgrading (credentials, or only `enabled: true`) gets nothing installed: Nastech Labs code is installed only when you ask, so the agent and gateway print one line naming `nastech plugins install wecom`. Run it, and answer yes when it asks to enable the plugin (the default is no; `nastech plugins enable wecom` turns it on later). The dashboard and Desktop Channels pages do not offer Nastech Labs platforms in their list of platforms to add, but once the plugin is enabled and loaded WeCom appears there and is configured like any other channel.

"From before the move" means the profile's `config.yaml` carries a schema stamp below 55 (`_config_version`), or recorded WeCom use when it reached 55. A profile with WeCom settings only in `.env` and no stamped `config.yaml` looks exactly like a new setup, so it is told the command instead: if you ran WeCom that way before upgrading, run `nastech plugins install wecom` once.
:::
