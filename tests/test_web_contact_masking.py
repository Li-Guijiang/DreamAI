"""The web surface masks recognizable contacts without leaking a tail digit."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

from app.owner_store import OwnerProfile, mask_contacts  # noqa: E402


def test_a_real_phone_is_fully_masked():
    text = mask_contacts("电话：13800138000。")
    assert "13800138000" not in text
    assert "〔已隐藏〕" in text


def test_a_longer_number_is_not_partly_masked():
    text = "订单号 13800138000123"
    assert mask_contacts(text) == text


def test_profile_contacts_are_masked_before_generic_patterns():
    profile = OwnerProfile(phone="13900139000", email_qq="owner@example.com")

    text = mask_contacts("手机 13900139000，邮箱 owner@example.com", profile)

    assert "13900139000" not in text
    assert "owner@example.com" not in text
    assert text.count("〔已隐藏〕") == 2
