# The Discord bot with the Chrome it uses to draw its pictures.
FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    PUT_DATA=/data \
    DASHBOARD_HOST=0.0.0.0

WORKDIR /app

# Dependencies first, so code changes don't reinstall Chromium
COPY requirements.txt .
# libatomic1: Playwright's own Node needs it before it can install Chromium's libraries
RUN apt-get update \
 && apt-get install -y --no-install-recommends libatomic1 fonts-noto-color-emoji \
 && pip install -r requirements.txt \
 && playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/* \
 && chmod -R a+rX /ms-playwright

# Not root: the bot only needs to write to /data
RUN useradd --create-home --uid 10001 bot \
 && mkdir /data && chown bot:bot /data
USER bot

COPY --chown=bot:bot *.py ./

VOLUME /data
EXPOSE 8787

# Healthy once the bot is connected to Discord (see /healthz in dashboard.py)
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8787/healthz', timeout=4).status == 200 else 1)"

CMD ["python", "bot.py"]
