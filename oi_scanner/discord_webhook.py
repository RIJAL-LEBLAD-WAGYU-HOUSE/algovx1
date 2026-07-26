from __future__ import annotations

import json
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen


DISCORD_WEBHOOK_URL = (
    "https://discord.com/api/webhooks/"
    "1530884261895475210/"
    "B4141yNU6W84NCmCuxM9CtxR2p_mLONSiYTD6HQMHqBy2Kl0NX_NBkWt39Fpu7LqB-OV"
)


def send_quality_webhook(event: str, payload: dict[str, Any]) -> dict[str, Any]:
    message = _quality_message(event, payload)
    body = json.dumps({"content": message}, ensure_ascii=False).encode("utf-8")
    request = Request(
        DISCORD_WEBHOOK_URL,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "Arthur-Conan-Doge/1.0"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=8) as response:
            return {"ok": 200 <= response.status < 300, "status": response.status}
    except URLError as exc:
        return {"ok": False, "error": str(exc)}


def _quality_message(event: str, payload: dict[str, Any]) -> str:
    filters = payload.get("filters") or {}
    if event == "start":
        return (
            "**Quality Scanner starting**\n"
            f"Market type: `{filters.get('market_type', 'any')}`\n"
            f"Timeframe: `{filters.get('timeframe', '--')}` | Accuracy: `{filters.get('accuracy', '--')}` | Frequency: `{filters.get('frequency', '--')}`\n"
            f"Universe: `{filters.get('universe', '--')}` | Top candidates: `{filters.get('top_candidates', '--')}`\n"
            f"Min quality: `{filters.get('min_quality', '--')}` | Min RR: `{filters.get('min_rr', '--')}`"
        )
    if event == "end":
        return (
            "**Quality Scanner stopped**\n"
            f"Market type: `{filters.get('market_type', 'any')}` | Timeframe: `{filters.get('timeframe', '--')}` | Accuracy: `{filters.get('accuracy', '--')}`"
        )
    if event == "result":
        rows = [
            row for row in (payload.get("rows") or [])
            if row.get("execution_action") in {"enter", "invalidate"}
        ]
        header = (
            "**Quality Scanner processed trade update**\n"
            f"Matches: `{payload.get('matches', 0)}` | Tested: `{payload.get('tested', 0)}` | Forwarded: `{payload.get('f1_forwarded', 0)}` | Scanned: `{payload.get('scanned', 0)}`\n"
            f"Market type: `{payload.get('market_type', filters.get('market_type', 'any'))}` | Timeframe: `{payload.get('timeframe', filters.get('timeframe', '--'))}` | Accuracy: `{payload.get('accuracy', filters.get('accuracy', '--'))}`"
        )
        if not rows:
            return header + "\nNo processed trade or invalidation."
        lines = [header, "", "**Processed updates**"]
        for row in rows[:5]:
            base = (
                f"`#{row.get('rank', '-')}` **{row.get('symbol', '--')}** {row.get('setup_model', '--')} "
                f"| quality `{int(float(row.get('quality_score') or 0) * 100)}%` | action `{row.get('execution_action', 'watch')}`\n"
                f"Level to hit `{row.get('level_to_hit', '--')}` | Entry `{_zone(row.get('entry_zone'))}` | Awaiting `{row.get('activation_status', row.get('status', '--'))}`"
            )
            if row.get("show_trade_plan"):
                tp = row.get("tp_ladder") or []
                tp_text = " / ".join(f"{item.get('label')} {item.get('price')}" for item in tp[:3]) or "--"
                base += f"\nSoft SL `{row.get('soft_stop', '--')}` | Hard SL `{row.get('hard_stop', '--')}` | TP `{tp_text}` | RR `{row.get('rr', '--')}`"
            lines.append(base)
        return "\n".join(lines)
    return f"**Quality Scanner event:** `{event}`"


def _zone(value: Any) -> str:
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        return f"{value[0]} - {value[1]}"
    return "--"
