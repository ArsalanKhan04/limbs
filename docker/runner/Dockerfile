FROM limbs-base

# Runner image: no build tools, just runs pre-compiled binaries.
# App bundle is volume-mounted to /app at runtime.

ENV DISPLAY=:99

USER root

# Additional GTK/X11 runtime libs that desktop apps often need
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgdk-pixbuf-2.0-0 \
    libx11-6 \
    libxcomposite1 \
    libxcursor1 \
    libxdamage1 \
    libxext6 \
    libxfixes3 \
    libxi6 \
    libxrandr2 \
    libxrender1 \
    libxss1 \
    libxtst6 \
    libnss3 \
    libdrm2 \
    libgbm1 \
    gnupg \
    wget \
    && rm -rf /var/lib/apt/lists/*

# Google Chrome — chromium-browser on Ubuntu 22.04 is a snap stub (won't work in Docker)
# Make Chrome installation optional so build succeeds in restricted network environments
RUN wget -q -O /tmp/google-chrome.deb \
    https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb \
    && apt-get update \
    && apt-get install -y --no-install-recommends /tmp/google-chrome.deb \
    && rm /tmp/google-chrome.deb \
    && rm -rf /var/lib/apt/lists/* \
    || echo "Chrome not available in this environment — open_url() will not work"

USER limbs
WORKDIR /app
