#!/bin/bash
set -e

DISPLAY_NUM="${DISPLAY_NUM:-99}"
DISPLAY=":${DISPLAY_NUM}"
SCREEN="${SCREEN_RES:-1920x1080x24}"
VNC_PORT="${VNC_PORT:-5900}"

# Start Xvfb
echo "[limbs] Starting Xvfb on ${DISPLAY} (${SCREEN})"
Xvfb "${DISPLAY}" -screen 0 "${SCREEN}" -ac +extension GLX +render -noreset &
XVFB_PID=$!

# Wait for Xvfb to be ready
for i in $(seq 1 20); do
    if xdpyinfo -display "${DISPLAY}" >/dev/null 2>&1; then
        echo "[limbs] Xvfb ready"
        break
    fi
    if [ $i -eq 20 ]; then
        echo "[limbs] ERROR: Xvfb failed to start after 10s"
        exit 1
    fi
    sleep 0.5
done

export DISPLAY="${DISPLAY}"

# Start i3 window manager
echo "[limbs] Starting i3"
i3 &
sleep 1

# Optional VNC
if [ "${ENABLE_VNC:-false}" = "true" ]; then
    echo "[limbs] Starting x11vnc on port ${VNC_PORT}"
    x11vnc -display "${DISPLAY}" \
           -nopw \
           -forever \
           -rfbport "${VNC_PORT}" \
           -quiet \
           -bg
fi

# Execute the user command
echo "[limbs] Container ready — executing: $*"
exec "$@"
