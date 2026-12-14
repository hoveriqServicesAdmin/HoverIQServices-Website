"""Claude path: stream a backlog as JSON Lines so epics and stories appear live.

Claude only does the language work (epics, stories, acceptance criteria, sizing, risks).
All prices are computed later by deterministic Python from the rate card.
"""
from __future__ import annotations

import json
import logging
from typing import Iterator

from flask import current_app

from ...db import db
from ...models import PromptTemplate

log = logging.getLogger("hoveriq.llm")


class ClaudeUnavailable(Exception):
    """Raised when the Claude path cannot be used; the runner falls back to rules."""


DEFAULT_PROMPT = """You are a senior agile delivery lead at HoverIQ, a software company in Pune, India.
Break the client's requirement into a delivery backlog.

Rules:
- Group work into epics (business capabilities). Use MoSCoW priority: Must, Should or Could.
- Write user stories as "As a <role>, I want <goal> so that <benefit>", each with 2-5 testable acceptance criteria.
- Size stories in story points using only 1, 2, 3, 5 or 8. A story larger than 8 points must be split.
- A HoverIQ 2-week sprint delivers at most 6 stories, so keep stories small and independent.
- Add tasks per story with discipline (ux, frontend, backend, mobile, qa, devops, data) and estimated hours.
- Do NOT include project set-up, CI/CD, UAT or go-live stories: HoverIQ adds those automatically.
- Do NOT estimate any money. Do NOT include infrastructure costs; list infrastructure the client must provide.
- List risks, assumptions and open questions for the client.

Output format: JSON Lines ONLY, one JSON object per line, no markdown, no commentary. Emit each epic line
before its stories. Allowed objects:
{"type":"epic","id":"E1","title":"...","goal":"...","priority":"Must"}
{"type":"story","epic":"E1","id":"S1","title":"...","story":"As a ..., I want ... so that ...","acceptance":["..."],"points":3,"priority":"Must","story_type":"feature","tasks":[{"title":"...","discipline":"backend","hours":8}]}
{"type":"risk","text":"..."}
{"type":"question","text":"..."}
{"type":"infra","text":"..."}
"""


def prompt_text() -> str:
    row = (db.query(PromptTemplate).filter_by(key="estimate_backlog", is_active=True)
           .order_by(PromptTemplate.version.desc()).first())
    return row.text if row else DEFAULT_PROMPT


def available() -> bool:
    cfg = current_app.config
    if not (cfg.get("FEATURE_AI_ESTIMATE") and cfg.get("ANTHROPIC_API_KEY")):
        return False
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return True


def _valid(obj: dict) -> bool:
    t = obj.get("type")
    if t == "epic":
        return bool(obj.get("id") and obj.get("title"))
    if t == "story":
        return bool(obj.get("epic") and obj.get("title"))
    return t in {"risk", "question", "infra"} and bool(obj.get("text"))


def stream_backlog(text: str, guided: dict) -> Iterator[dict]:
    """Yield backlog items as Claude writes them. Raises ClaudeUnavailable on any failure."""
    if not available():
        raise ClaudeUnavailable("Claude is not configured")
    import anthropic

    cfg = current_app.config
    max_chars = cfg["LLM_MAX_INPUT_CHARS"]
    context = "\n".join(f"- {k}: {v}" for k, v in guided.items() if v)
    user = (f"Client context:\n{context or '- (none given)'}\n\nRequirement:\n\"\"\"\n{text[:max_chars]}\n\"\"\"\n"
            "Return the backlog now as JSON Lines.")
    client = anthropic.Anthropic(api_key=cfg["ANTHROPIC_API_KEY"], timeout=cfg["LLM_TIMEOUT_S"], max_retries=1)
    buf, produced = "", 0
    try:
        with client.messages.stream(model=cfg["LLM_MODEL"], max_tokens=16000, temperature=0,
                                    system=prompt_text(), messages=[{"role": "user", "content": user}]) as stream:
            for chunk in stream.text_stream:
                buf += chunk
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    item = _parse_line(line)
                    if item:
                        produced += 1
                        yield item
        if item := _parse_line(buf):
            produced += 1
            yield item
    except ClaudeUnavailable:
        raise
    except Exception as exc:  # noqa: BLE001 - network, auth, rate limit, overload...
        log.warning("Claude streaming failed: %s", exc)
        raise ClaudeUnavailable(str(exc)) from exc
    if produced == 0:
        raise ClaudeUnavailable("Claude returned no usable output")


def _parse_line(line: str) -> dict | None:
    line = line.strip().strip(",")
    if not line.startswith("{"):
        return None
    try:
        obj = json.loads(line)
    except ValueError:
        return None
    if not isinstance(obj, dict) or not _valid(obj):
        return None
    if obj.get("type") == "story":
        try:
            obj["points"] = int(obj.get("points", 3))
        except (TypeError, ValueError):
            obj["points"] = 3
        obj.setdefault("acceptance", [])
        obj.setdefault("tasks", [])
        obj.setdefault("priority", "Must")
        obj.setdefault("story_type", "feature")
    return obj
