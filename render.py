"""One shared Chrome for every picture. Pages are drawn on the petsuniverse.org origin so the
site's protected pet pictures (/img.php) load the same way they do on the site."""
import asyncio
import logging

from pu import BASE, UA

log = logging.getLogger("render")
_pw = None
_browser = None
_lock = asyncio.Lock()
_count = [0]


async def _start():
    global _pw, _browser
    from playwright.async_api import async_playwright
    if _pw is None:
        _pw = await async_playwright().start()
    try:  # the Chrome already on this PC; else Playwright's own Chromium
        _browser = await _pw.chromium.launch(channel="chrome")
    except Exception:
        _browser = await _pw.chromium.launch()
    log.info("browser started")


async def render(html, width=640, card_width=600):
    """HTML with a .card element -> PNG bytes of that element, or None if it failed."""
    async with _lock:
        for attempt in range(2):
            try:
                if _browser is None or not _browser.is_connected():
                    await _start()
                ctx = await _browser.new_context(viewport={"width": width, "height": 1200}, device_scale_factor=2,
                                                 user_agent=UA, bypass_csp=True)
                try:
                    pg = await ctx.new_page()
                    try:
                        await pg.goto(f"{BASE}/api/public.php?r=meta", wait_until="domcontentloaded", timeout=30000)
                    except Exception as e:
                        log.warning("site origin failed (pictures may be missing): %s", str(e)[:100])
                    await pg.set_content(html, wait_until="networkidle", timeout=25000)
                    try:
                        await pg.wait_for_function("document.fonts.status === 'loaded'", timeout=10000)
                    except Exception:
                        log.info("fonts slow, drawing with fallback fonts")
                    ok = await pg.evaluate(
                        "w => { const c = document.querySelector('.card');"
                        " return !!c && Math.round(c.getBoundingClientRect().width) === w }", card_width)
                    if not ok:
                        raise RuntimeError("card styles did not apply")
                    png = await pg.locator(".card").screenshot(omit_background=True, timeout=15000)
                    _count[0] += 1
                    return png
                finally:
                    await ctx.close()
            except Exception as e:
                log.warning("render failed (try %d): %s", attempt + 1, str(e)[:150])
                if _browser is not None:
                    try:
                        await _browser.close()
                    except Exception:
                        pass
                globals()["_browser"] = None
        return None


async def close():
    global _browser, _pw
    try:
        if _browser:
            await _browser.close()
        if _pw:
            await _pw.stop()
    except Exception:
        pass
