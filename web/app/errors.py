"""One place that decides what an upstream status means.

The retry policy and the message a visitor reads were both derived from raw status
codes in two different files, which is how a 402 ends up retried three times and a
429 tells the user their key is invalid.

`is_retryable` answers the first question; `user_message` answers the second, in the
words the visitor needs rather than the words the provider used.

`final_message` is the one the chat pipeline calls. It has to choose between our
sentence and the provider's: ours is better for everything the visitor can fix
(the key, the quota, the address), the provider's is better for a parameter that
only it knows about - and never better when it is a wall of JSON or an HTML page.
"""

from __future__ import annotations

RETRYABLE_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})

BYOK_STATUS = frozenset({401, 402, 403})

# The request itself is the problem: no retry will fix it, and the visitor can.
PAYLOAD_STATUS = frozenset({400, 413, 422})


GENERIC = "请求没有成功，请稍后重试。"

# Statuses where our sentence beats anything the provider could say. 400 and 422
# are deliberately absent: there the provider knows which parameter it rejected,
# and that detail is the whole answer.
CURATED_STATUS = BYOK_STATUS | {404, 408, 410, 413, 425, 429}


def is_retryable(status: int | None) -> bool:
    """Transient failures worth one more attempt before giving up.

    ``None`` means the failure never reached an HTTP response (DNS, connect,
    read timeout before any status line). Those are deliberately *not* retried
    here: the transport layer now gives them a status, and anything else that is
    still unknown should fail fast rather than silently doubling a request.
    """
    return isinstance(status, int) and not isinstance(status, bool) and status in RETRYABLE_STATUS


def error_code(status: int | None) -> str:
    """A stable category for an SSE error event, independent of wording.

    The chat bubble needs a sentence in the visitor's language; a client needs a
    value it can switch on. Deriving the category from the Chinese sentence would
    break every time an editor improves the wording.
    """
    if status is None:
        return "internal"
    # An exception may carry a non-int status (a string from a proxy, or even
    # a list from a malformed payload). Set membership needs a hashable value.
    if not isinstance(status, int) or isinstance(status, bool):
        return "upstream"
    if status in BYOK_STATUS:
        return "auth"
    if status in PAYLOAD_STATUS:
        return "payload"
    if status == 429:
        return "rate_limit"
    if status in (404, 410):
        return "address"
    return "upstream"


def error_payload(
    message: str,
    *,
    status: int | None = None,
    code: str | None = None,
    retryable: bool | None = None,
) -> dict:
    """The body of an ``event: error`` frame.

    ``message`` stays exactly as before, so existing clients are unaffected; the
    three new fields let a client distinguish "wait and retry" from "fix your
    key" without parsing prose. ``code`` and ``retryable`` can be overridden for
    failures that have no upstream status, such as an open breaker.
    """
    return {
        # An empty sentence renders as a blank bubble. Keep the fallback in the
        # payload builder rather than trusting every caller to remember it.
        "message": (message or "").strip() or GENERIC,
        "code": code or error_code(status),
        "status": status,
        "retryable": is_retryable(status) if retryable is None else retryable,
    }


def user_message(status: int, label: str = "") -> str:
    """A message that says what to do next, not what the provider returned."""
    # A caller can pass None or a string where a status belongs (an exception
    # without response metadata, a hand-edited fixture). Comparing it to 429
    # raised TypeError while composing the very error message.
    if isinstance(status, bool) or not isinstance(status, int):
        status = 0
    who = f"{label} " if label else ""
    if status in BYOK_STATUS:
        return f"{who}拒绝了这次请求：Key 无效、无权限或余额不足，请在设置中更新后重试。"
    if status == 429:
        return "请求太频繁了，等十几秒再试，或换一个模型。"
    if status >= 500:
        return "上游服务暂时不可用，稍后重试；已经生成的回答不会重复计费。"
    if status == 408:
        return "等上游响应超时了，请重试或把问题缩短一些。"
    if status == 425:
        # Too Early: the endpoint is up but not ready for this request yet - a
        # replay guard, or a model still warming. It is retryable, and calling it
        # a generic failure would hide that a second attempt usually works.
        return "上游还没准备好接收这个请求（HTTP 425），通常重试一次就能通过。"
    if status == 413:
        return "这次请求的内容太长了，上游拒绝接收：请缩短问题，或开启一个新对话。"
    if status in PAYLOAD_STATUS:
        return (
            "上游认为请求的格式不对：多半是这个模型不支持某个参数，或 max_tokens 超过了它的上限。"
        )
    if status == 410:
        # A retired model is permanent. Retrying it is pure waste, and the
        # visitor can do nothing; whoever configured the site must pick a new id.
        return f"{who}的这个模型已经下线：请在设置中换一个模型，或更新服务端的模型清单。"
    if status == 404:
        # A 404 from an OpenAI-compatible endpoint is almost never a missing
        # page: it is a wrong path (a base_url without /v1) or a wrong model.
        return f"{who}没有找到这个接口或模型：请检查 base_url 是否需要以 /v1 结尾，以及模型名是否拼写正确。"
    return "请求没有成功，请稍后重试。"


#: Pydantic's own messages are English and name its internal types ("Input
#: should be..."). The visitor gets a short Chinese phrase plus the field path
#: instead; a custom validator's own sentence is kept as written.
VALIDATION_HINTS = {
    "greater_than_equal": "数值低于允许的下限",
    "less_than_equal": "数值超过允许的上限",
    "string_too_long": "内容太长",
    "string_too_short": "内容太短",
    "too_long": "条目太多",
    "too_short": "条目太少",
    "literal_error": "取值不在允许范围内",
    "missing": "缺少必填字段",
    "float_parsing": "需要填写数字",
    "int_parsing": "需要填写整数",
    "bool_parsing": "需要填写 true 或 false",
    "string_type": "需要填写文本",
    "list_type": "需要填写列表",
    "dict_type": "需要填写对象",
    "model_type": "字段格式不正确",
    "enum": "取值不在允许范围内",
    "json_invalid": "JSON 格式不正确",
}


def validation_reason(error: dict) -> str:
    """One readable Chinese phrase for the first validation error.

    Pydantic's own ``msg`` is English and varies between versions. Only reuse
    it when it is already Chinese; otherwise fall back to a stable phrase so a
    visitor never sees a raw parser message in a Chinese interface.
    """
    if not isinstance(error, dict):
        return "字段不合法"
    kind = error.get("type", "")
    hint = VALIDATION_HINTS.get(kind) if isinstance(kind, str) else None
    if hint:
        return hint
    message = error.get("msg")
    if not isinstance(message, str):
        return "字段不合法"
    raw = message.strip().removeprefix("Value error, ")
    if raw and any("\u4e00" <= char <= "\u9fff" for char in raw):
        return raw
    return "字段不合法"


def usable_detail(raw: str, limit: int = 160) -> bool:
    """Whether the provider's own words are worth repeating to a visitor."""
    # ``raw or ""`` keeps a falsy non-string such as 0 or False, and .strip()
    # then raised AttributeError while deciding what to show the visitor.
    if not isinstance(raw, str):
        return False
    body = raw.strip()
    if not body or len(body) > limit:
        return False
    if body[:1] in "{<[":
        # JSON errors and HTML error pages are for the log, not the chat bubble.
        return False
    return "Traceback" not in body


def final_message(status: int | None, label: str = "", raw: str = "") -> str:
    """The sentence a visitor sees, given what the upstream returned."""
    if status is None:
        # No status at all: the request never reached a server (DNS, TCP, TLS).
        # llm.py already wrote a sentence worth showing for those cases.
        return raw.strip() if usable_detail(raw) else GENERIC
    if isinstance(status, bool) or not isinstance(status, int):
        # Same guard as user_message: an exception without response metadata can
        # carry a string here, and comparing it to 500 raised while composing
        # the sentence shown to the visitor.
        status = 0
    if status >= 500 or status in CURATED_STATUS:
        return user_message(status, label)
    if usable_detail(raw):
        return raw.strip()
    return user_message(status, label)
