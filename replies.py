"""Remembers what the bot answered to each slash command (text, picture or nothing), so the dashboard's
command list can show it and answers that look like bugs stand out.

Every answer goes through one of three discord.py calls; they are wrapped once at start-up and
only note the text and the number of pictures, then do exactly what they did before."""
import time

from discord import interactions
from discord.webhook import async_ as _wh

_seen = {}  # interaction token -> {"t": time, "parts": [(text, pictures, only_they_see_it)]}
_installed = False
MAX_AGE_S = 15 * 60


def _note(token, text, pictures, private):
    now = time.time()
    for k in [k for k, v in _seen.items() if now - v["t"] > MAX_AGE_S]:
        _seen.pop(k, None)
    _seen.setdefault(token, {"t": now, "parts": []})["parts"].append((str(text) if text else "", pictures, bool(private)))


def _pictures(kw):
    n = len(kw.get("files") or [])
    if kw.get("file") is not None:
        n += 1
    n += len(kw.get("attachments") or [])
    return n


def take(token):
    """What the bot answered for this interaction, as one line; "" when it answered nothing."""
    rec = _seen.pop(token, None)
    if not rec:
        return ""
    texts = [t for t, _, _ in rec["parts"] if t]
    pics = sum(p for _, p, _ in rec["parts"])
    out = []
    if texts:
        out.append("💬 " + " · ".join(t.replace("\n", " ") for t in texts))
    if pics:
        out.append("🖼️ picture" + (f" ×{pics}" if pics > 1 else ""))
    line = " + ".join(out) if out else "(empty answer)"
    if any(p for _, _, p in rec["parts"]):
        line += " (private)"
    return line[:400]


def install():
    """Wrap the three ways a command can answer. Safe to call twice."""
    global _installed
    if _installed:
        return
    _installed = True
    sm, fs, eo = interactions.InteractionResponse.send_message, _wh.Webhook.send, interactions.Interaction.edit_original_response

    async def send_message(self, content=None, *a, **kw):
        out = await sm(self, content, *a, **kw)
        try:
            _note(self._parent.token, content, _pictures(kw) + (1 if kw.get("embed") or kw.get("embeds") else 0), kw.get("ephemeral"))
        except Exception:
            pass
        return out

    async def followup_send(self, content=None, *a, **kw):
        out = await fs(self, content, *a, **kw)
        try:
            if getattr(self, "token", None):
                _note(self.token, content, _pictures(kw) + (1 if kw.get("embed") or kw.get("embeds") else 0), kw.get("ephemeral"))
        except Exception:
            pass
        return out

    async def edit_original(self, *a, **kw):
        out = await eo(self, *a, **kw)
        try:
            _note(self.token, kw.get("content"), _pictures(kw), False)
        except Exception:
            pass
        return out

    interactions.InteractionResponse.send_message = send_message
    _wh.Webhook.send = followup_send
    interactions.Interaction.edit_original_response = edit_original
