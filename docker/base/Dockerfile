FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:99
ENV PYTHONUNBUFFERED=1

# System dependencies: display, window manager, automation tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Virtual display + VNC
    xvfb \
    x11vnc \
    # Window manager
    i3 \
    # Automation tools
    xdotool \
    wmctrl \
    scrot \
    # GTK runtime (for Flutter Linux apps)
    libgtk-3-0 \
    libglib2.0-0 \
    libpango-1.0-0 \
    libcairo2 \
    at-spi2-core \
    libatk1.0-0 \
    # OCR
    tesseract-ocr \
    # Accessibility
    libatspi2.0-0 \
    gir1.2-atspi-2.0 \
    python3-gi \
    # Python
    python3 \
    python3-pip \
    python3-dev \
    # Misc runtime
    xauth \
    x11-utils \
    procps \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies (inside-container)
COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir --trusted-host pypi.org --trusted-host files.pythonhosted.org -r /tmp/requirements.txt

# Non-root user
RUN useradd -m -s /bin/bash limbs && \
    mkdir -p /app /screenshots /workspace && \
    chown -R limbs:limbs /app /screenshots /workspace

# Copy core Python modules
COPY src/core/ /opt/limbs/core/
RUN chmod +x /opt/limbs/core/limbs_find.py && \
    ln -s /opt/limbs/core/limbs_find.py /usr/local/bin/limbs-find

# Bake in i3 config to suppress the first-run wizard
RUN mkdir -p /home/limbs/.config/i3
COPY docker/base/i3.config /home/limbs/.config/i3/config
RUN chown -R limbs:limbs /home/limbs/.config

# Copy entrypoint
COPY docker/base/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

USER limbs
WORKDIR /app

ENTRYPOINT ["/entrypoint.sh"]
CMD ["bash"]
