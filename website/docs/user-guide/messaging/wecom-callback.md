---
sidebar_position: 15
title: "WeCom Callback (Self-Built App)"
description: "WeCom callback mode moved out of Nastech core into the wecom Nastech Labs plugin"
---

# WeCom Callback (Self-Built App)

:::warning Nastech Labs plugin
WeCom is now a Nastech Labs plugin: built by Nastech Research, not supported, and likely not maintained going forward. Fixes from the community are welcome.
:::

The WeCom (Enterprise WeChat) self-built app callback platform (`wecom_callback`) is no longer part of Nastech core. It ships in the `wecom` Nastech Labs plugin in [NastechResearch/nastech-labs-plugins](https://github.com/NastechResearch/nastech-labs-plugins/tree/main/wecom), together with the [WeCom AI Bot](wecom.md) mode; the plugin carries the full setup guide.

## Install

```bash
nastech plugins install wecom
```

Answer yes when it asks to enable the plugin (or add `--enable`). Plugins are installed per profile; use `nastech -p <profile> plugins install wecom` for another profile. Restart the gateway afterwards so it serves the platform.

Every name stays the same: the `WECOM_CALLBACK_*` environment variables (`WECOM_CALLBACK_CORP_ID`, `WECOM_CALLBACK_CORP_SECRET`, `WECOM_CALLBACK_AGENT_ID`, `WECOM_CALLBACK_TOKEN`, `WECOM_CALLBACK_ENCODING_AES_KEY`, `WECOM_CALLBACK_HOST`, `WECOM_CALLBACK_PORT`, `WECOM_CALLBACK_ALLOWED_USERS`, ...), the `platforms.wecom_callback` block in `config.yaml` (`extra.corp_id`, `extra.apps` for multi-corp routing, `extra.port`, ...) and the `nastech-wecom-callback` toolset name. The callback listener still defaults to port 8645.

:::info Upgrading from a release that bundled WeCom
Nothing to do for a profile whose `config.yaml` is from before the move. Every such profile that was already using WeCom callback mode (`WECOM_CALLBACK_CORP_ID` plus `WECOM_CALLBACK_CORP_SECRET` in its `.env`, or `platforms.wecom_callback.extra.corp_id` / `extra.apps` in `config.yaml`) gets the plugin installed automatically from the catalog by `nastech update`, or the first time the profile starts (agent or gateway start; this honours `security.allow_lazy_installs`). A profile using both modes gets the one plugin once. A failed attempt is retried with a backoff; `nastech update` always retries. If you later remove the plugin (`nastech plugins remove wecom`), it stays removed.

A profile that sets WeCom up after upgrading (credentials, or only `enabled: true`) gets nothing installed: Nastech Labs code is installed only when you ask, so the agent and gateway print one line naming `nastech plugins install wecom`. Run it, and answer yes when it asks to enable the plugin (the default is no; `nastech plugins enable wecom` turns it on later). The dashboard and Desktop Channels pages do not offer Nastech Labs platforms in their list of platforms to add, but once the plugin is enabled and loaded WeCom appears there and is configured like any other channel.

"From before the move" means the profile's `config.yaml` carries a schema stamp below 55 (`_config_version`), or recorded WeCom use when it reached 55. A profile with WeCom settings only in `.env` and no stamped `config.yaml` looks exactly like a new setup, so it is told the command instead: if you ran WeCom that way before upgrading, run `nastech plugins install wecom` once.
:::
