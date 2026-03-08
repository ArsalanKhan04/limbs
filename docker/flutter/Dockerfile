FROM limbs-base

# Flutter image: full SDK inside the container for teams that want
# a fully-Docker workflow (no Flutter SDK needed on host).
# For the hybrid workflow (build on host), use limbs-runner instead.

ARG FLUTTER_VERSION=3.24.5
ENV FLUTTER_HOME=/opt/flutter
ENV PATH="${FLUTTER_HOME}/bin:${PATH}"

USER root

# Build tools required for Flutter Linux desktop
RUN apt-get update && apt-get install -y --no-install-recommends \
    clang \
    cmake \
    ninja-build \
    pkg-config \
    libgtk-3-dev \
    liblzma-dev \
    git \
    unzip \
    xz-utils \
    && rm -rf /var/lib/apt/lists/*

# Install Flutter SDK
RUN git clone --depth 1 --branch "${FLUTTER_VERSION}" \
    https://github.com/flutter/flutter.git "${FLUTTER_HOME}" && \
    chown -R limbs:limbs "${FLUTTER_HOME}"

USER limbs

# Precache Linux desktop artifacts so first build is fast
RUN flutter precache --linux && \
    flutter config --no-analytics && \
    flutter doctor

WORKDIR /app
