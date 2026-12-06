"""Tests for xAI Imagine storage helper behavior."""

from __future__ import annotations

import nastech_yaml as yaml


def _invalidate_config_cache():
    try:
        import nastech_cli.config as cfg_mod

        if hasattr(cfg_mod, "_invalidate_load_config_cache"):
            cfg_mod._invalidate_load_config_cache()
    except Exception:
        pass


def test_storage_defaults_to_permanent_public_urls(tmp_path, monkeypatch):
    monkeypatch.setenv("NASTECH_HOME", str(tmp_path))
    _invalidate_config_cache()

    from plugins.image_gen.xai.storage import build_xai_storage_options

    storage = build_xai_storage_options(
        "image_gen",
        filename_prefix="nastech-xai-image",
        extension="png",
    )

    assert storage is not None
    assert storage["public_url"] is True
    assert "expires_after" not in storage
    assert storage["filename"].startswith("nastech-xai-image-")
    assert storage["filename"].endswith(".png")


def test_invalid_storage_retention_falls_back_to_bounded_ttl(tmp_path, monkeypatch):
    monkeypatch.setenv("NASTECH_HOME", str(tmp_path))
    (tmp_path / "config.yaml").write_text(yaml.safe_dump({
        "video_gen": {
            "xai": {
                "storage": {
                    "expires_after": "definitely-not-a-duration",
                },
            },
        },
    }))
    _invalidate_config_cache()

    from plugins.image_gen.xai.storage import SAFE_XAI_STORAGE_EXPIRES_AFTER_SECONDS, build_xai_storage_options

    storage = build_xai_storage_options(
        "video_gen",
        filename_prefix="nastech-xai-video",
        extension="mp4",
    )

    assert storage is not None
    assert storage["expires_after"] == SAFE_XAI_STORAGE_EXPIRES_AFTER_SECONDS
