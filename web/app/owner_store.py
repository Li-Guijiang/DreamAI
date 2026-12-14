"""Private owner dossier for the web process.

The repository intentionally contains no contact details. The web service reads
them from a JSON file outside the repository (``DREAMAI_OWNER_PROFILE``), and
only after the request has a valid owner cookie. A missing file means the
public assistant still knows its creator, but no private dossier exists yet.

The schema mirrors ``dream_ai/owner_profile.py`` so the CLI and web service can
share one private file without importing each other.
"""

from __future__ import annotations

import contextlib
import json
import math
import os
import shutil
import time
from dataclasses import dataclass, field, fields
from pathlib import Path

PROFILE_ENV = "DREAMAI_OWNER_PROFILE"
DEFAULT_PROFILE = Path.home() / ".dream_ai" / "owner-profile.json"
MAX_NOTES = 80
MAX_NOTE_CHARS = 1200
# A hand-edited or corrupted dossier must not put an absurd age into the
# model prompt. Anything above a human lifetime is noise, not identity.
MAX_AGE = 150
# The dossier is a handful of short fields; a larger file is corrupt or
# hostile and must not be parsed into memory at startup.
MAX_PROFILE_BYTES = 1024 * 1024


def profile_path() -> Path:
    raw = os.environ.get(PROFILE_ENV, "").strip()
    return Path(raw).expanduser() if raw else DEFAULT_PROFILE


@dataclass
class OwnerProfile:
    name: str = "李贵江"
    latin: str = "Li Guijiang"
    gender: str = ""
    age: int = 0
    school: str = ""
    major: str = ""
    grade: str = ""
    duty: str = ""
    phone: str = ""
    wechat: str = ""
    qq: str = ""
    email_qq: str = ""
    email_gmail: str = ""
    email_foxmail: str = ""
    github: str = "Li-Guijiang"
    orcid: str = ""
    interests: list[str] = field(default_factory=list)
    situation: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, raw: object) -> OwnerProfile:
        if not isinstance(raw, dict):
            return cls()
        values: dict[str, object] = {}
        for item in fields(cls):
            if item.name not in raw:
                continue
            value = raw[item.name]
            if item.name in {"interests", "situation", "notes"}:
                if isinstance(value, list):
                    # These lists are rendered into the model prompt; cap each
                    # one the same way on both surfaces.
                    parts = [
                        str(part).strip()[:MAX_NOTE_CHARS] for part in value if str(part).strip()
                    ][-MAX_NOTES:]
                    values[item.name] = parts
            elif item.name == "age":
                # int(float("inf")) raises OverflowError, not ValueError, so
                # a hand-edited dossier must be checked for finiteness first.
                try:
                    number = float(value)
                    values[item.name] = (
                        min(MAX_AGE, max(0, int(number))) if math.isfinite(number) else 0
                    )
                except (TypeError, ValueError):
                    values[item.name] = 0
            else:
                values[item.name] = str(value).strip()
        return cls(**values)

    def to_dict(self) -> dict[str, object]:
        return {item.name: getattr(self, item.name) for item in fields(self)}

    def contact_values(self) -> tuple[str, ...]:
        rough = (
            self.email_foxmail,
            self.email_gmail,
            self.email_qq,
            self.phone,
            self.wechat,
            self.qq,
        )
        return tuple(sorted({value for value in rough if value}, key=len, reverse=True))


def load_profile() -> OwnerProfile | None:
    path = profile_path()
    try:
        if not path.is_file() or path.stat().st_size > MAX_PROFILE_BYTES:
            return None
        with path.open("r", encoding="utf-8-sig") as handle:
            return OwnerProfile.from_dict(json.load(handle))
    except (OSError, ValueError):
        return None


def save_profile(profile: OwnerProfile) -> Path:
    path = profile_path().expanduser()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with contextlib.suppress(OSError):
        path.parent.chmod(0o700)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(
        json.dumps(profile.to_dict(), ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )
    with contextlib.suppress(OSError):
        temp.chmod(0o600)
    temp.replace(path)
    with contextlib.suppress(OSError):
        path.chmod(0o600)
    return path


def append_note(text: str) -> tuple[OwnerProfile, str]:
    # A command parser can hand over a non-string; treat it as an empty note.
    if not isinstance(text, str):
        return load_profile() or OwnerProfile(), ""
    fact = " ".join(text.split())[:MAX_NOTE_CHARS]
    if not fact:
        return load_profile() or OwnerProfile(), ""
    profile = load_profile() or OwnerProfile()
    if fact in profile.notes:
        return profile, fact
    profile.notes = [*profile.notes, fact][-MAX_NOTES:]
    save_profile(profile)
    return profile, fact


def clear_profile() -> Path | None:
    path = profile_path().expanduser()
    if not path.is_file():
        return None
    backup = path.with_name(f"{path.name}.{time.strftime('%Y%m%d-%H%M%S')}.bak")
    shutil.move(str(path), str(backup))
    with contextlib.suppress(OSError):
        backup.chmod(0o600)
    return backup


def render_profile(profile: OwnerProfile | None, *, include_contacts: bool = True) -> str:
    if profile is None:
        return "## 主人档案\n- 姓名：李贵江（Li Guijiang）\n- 私有档案尚未配置；身份规则仍然有效。"
    lines = [
        "## 主人档案",
        f"- 姓名：{profile.name}（{profile.latin}）",
        (
            f"- 身份：{profile.gender}，{profile.age} 岁；"
            f"{profile.school}{profile.major}专业{profile.grade}学生，{profile.duty}"
        ),
        f"- 开源主页：GitHub {profile.github}" + (f"；{profile.orcid}" if profile.orcid else ""),
    ]
    if profile.interests:
        lines.append("- 爱好：" + "、".join(profile.interests))
    if profile.situation:
        lines.append("- 现状：" + "".join(profile.situation))
    if include_contacts:
        contacts = []
        if profile.phone:
            contacts.append(f"手机 {profile.phone}")
        if profile.wechat:
            contacts.append(f"微信 {profile.wechat}")
        if profile.qq:
            contacts.append(f"QQ {profile.qq}")
        if profile.email_qq:
            contacts.append(f"QQ 邮箱 {profile.email_qq}")
        if profile.email_gmail:
            contacts.append(f"Gmail {profile.email_gmail}")
        if profile.email_foxmail:
            contacts.append(f"Foxmail {profile.email_foxmail}")
        if contacts:
            lines.append("- 联系方式（私密，未经本人同意不得对外提供）：" + "；".join(contacts))
    if profile.notes:
        lines.append("\n## 追加记忆")
        lines.extend(f"- {note}" for note in profile.notes)
    return "\n".join(lines)


COMMAND_SHOW = "查看我的全部档案"
COMMAND_UPDATE = "更新档案"
COMMAND_CLEAR = "清空档案"
COMMANDS = (COMMAND_SHOW, COMMAND_UPDATE, COMMAND_CLEAR)


def parse_command(text: str) -> tuple[str, str] | None:
    """Return ``(kind, payload)`` for an exact dossier command, else ``None``."""
    stripped = (text or "").strip()
    for opening, closing in (("【", "】"), ("[", "]")):
        if stripped.startswith(opening):
            end = stripped.find(closing, len(opening))
            if end == -1:
                return None
            name = stripped[len(opening) : end].strip()
            rest = stripped[end + 1 :].strip()
            break
    else:
        return None
    if name == COMMAND_SHOW:
        return "show", ""
    if name == COMMAND_CLEAR:
        return "clear", ""
    if name == COMMAND_UPDATE:
        return "update", rest
    return None


def mask_contacts(text: str, profile: OwnerProfile | None = None) -> str:
    # A non-string can reach this helper from a malformed command payload;
    # return an empty string rather than failing on .replace() later.
    if not isinstance(text, str):
        return ""
    if not text:
        return text
    profile = profile if profile is not None else load_profile()
    masked = text
    if profile is not None:
        for secret in profile.contact_values():
            masked = masked.replace(secret, "〔已隐藏〕")
    import re

    # Without digit boundaries a 12-digit number is masked only in its first
    # 11 positions, leaking the last digit. Require a non-digit on both sides.
    masked = re.sub(r"(?<!\d)1[3-9]\d{9}(?!\d)", "〔已隐藏〕", masked)
    # Unbounded "+" on two overlapping character classes makes the engine
    # retry from every position of a long non-email string. Skip text without
    # "@" and bound the parts to RFC lengths so this stays linear.
    if "@" in masked:
        masked = re.sub(
            r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,255}\.[A-Za-z]{2,63}",
            "〔已隐藏〕",
            masked,
        )
    return masked
