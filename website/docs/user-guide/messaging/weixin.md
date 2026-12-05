---
sidebar_position: 15
title: "Weixin (WeChat)"
description: "Weixin (personal WeChat) moved out of Nastech core into the official weixin plugin, installed by default"
---

# Weixin (WeChat)

Nastech connects to [WeChat](https://weixin.qq.com/) (微信) personal accounts through Tencent's **iLink Bot API**. This is not WeCom (Enterprise WeChat); for that, see the [WeCom adapter](./wecom.md).

The Weixin gateway platform is no longer part of Nastech core. It ships as the official `weixin` plugin in [NastechResearch/nastech-official-plugins](https://github.com/NastechResearch/nastech-official-plugins/tree/main/weixin), maintained by Nastech Research. The plugin repository has the full guide: access policies, media, context tokens and troubleshooting.

## Install

Nothing to do: the `weixin` plugin is installed automatically on every Nastech home. To reinstall it (for example after `nastech plugins remove weixin`):

```bash
nastech plugins install weixin
```

Plugins are installed per profile; use `nastech -p <profile> plugins install weixin` for another profile. Restart the gateway afterwards so it serves the platform.

## Setup

Setup is unchanged. Run `nastech gateway setup`, pick **Weixin**, and scan the QR code with WeChat to log in. The wizard saves the iLink credentials to your `.env`.

Every name stays the same: the `WEIXIN_*` environment variables (`WEIXIN_ACCOUNT_ID`, `WEIXIN_TOKEN`, `WEIXIN_BASE_URL`, `WEIXIN_DM_POLICY`, `WEIXIN_HOME_CHANNEL`, ...), the `platforms.weixin` block in `config.yaml`, the saved accounts under `weixin/accounts/` in your Nastech home, and the `nastech-weixin` toolset.

:::info Upgrading from a release that bundled Weixin
Nothing to do. `nastech update`, or the first start of each profile, installs the plugin from the catalog. Existing credentials, access policies and home channels keep working.
:::
