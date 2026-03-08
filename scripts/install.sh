#!/usr/bin/env bash
# LIMBS Install Script
# Installs Docker, sets up the environment, and optionally pre-builds images.
# Safe to re-run — all steps are idempotent.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# ── Colours ────────────────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
RESET='\033[0m'

info()    { echo -e "${CYAN}[limbs]${RESET} $*"; }
success() { echo -e "${GREEN}[limbs]${RESET} $*"; }
warn()    { echo -e "${YELLOW}[limbs]${RESET} $*"; }
error()   { echo -e "${RED}[limbs] ERROR:${RESET} $*" >&2; }
die()     { error "$*"; exit 1; }

# ── Banner ─────────────────────────────────────────────────────────────────────
echo
echo -e "${BOLD}╔══════════════════════════════════════════╗${RESET}"
echo -e "${BOLD}║        LIMBS — Installation Script       ║${RESET}"
echo -e "${BOLD}╚══════════════════════════════════════════╝${RESET}"
echo
echo "This script will:"
echo "  1. Detect your OS"
echo "  2. Install Docker Engine (if missing)"
echo "  3. Install the Docker Compose plugin (if missing)"
echo "  4. Add you to the docker group (if needed)"
echo "  5. Create .env from .env.example (if missing)"
echo "  6. Optionally pre-build the LIMBS Docker images"
echo

# ── OS Detection ───────────────────────────────────────────────────────────────
detect_os() {
    if command -v pacman &>/dev/null; then
        echo "arch"
        return
    fi

    if [ -f /etc/os-release ]; then
        # shellcheck source=/dev/null
        source /etc/os-release
        case "${ID:-}" in
            ubuntu|debian) echo "debian"; return ;;
            arch|manjaro)  echo "arch";   return ;;
        esac
        case "${ID_LIKE:-}" in
            *debian*|*ubuntu*) echo "debian"; return ;;
            *arch*)            echo "arch";   return ;;
        esac
    fi

    echo "unknown"
}

OS=$(detect_os)
info "Detected OS family: ${BOLD}${OS}${RESET}"

if [ "$OS" = "unknown" ]; then
    die "Unsupported OS. LIMBS install supports Ubuntu/Debian and Arch Linux.\n       Install Docker manually (https://docs.docker.com/engine/install/) then re-run."
fi

# ── Helpers ────────────────────────────────────────────────────────────────────
need_sudo() {
    if [ "$EUID" -eq 0 ]; then
        # Already root — just run the command directly
        "$@"
    else
        sudo "$@"
    fi
}

# ── Step 1: Docker Engine ──────────────────────────────────────────────────────
echo
echo -e "${BOLD}Step 1/5 — Docker Engine${RESET}"

if command -v docker &>/dev/null && docker info &>/dev/null 2>&1; then
    success "Docker is already installed and running — skipping."
else
    info "Installing Docker Engine..."

    if [ "$OS" = "debian" ]; then
        # Official Docker convenience script (installs engine + CLI + containerd)
        need_sudo apt-get update -qq
        need_sudo apt-get install -y -qq curl ca-certificates
        curl -fsSL https://get.docker.com | need_sudo sh
    elif [ "$OS" = "arch" ]; then
        need_sudo pacman -Sy --noconfirm docker
    fi

    success "Docker Engine installed."
fi

# ── Step 2: Docker Compose Plugin ─────────────────────────────────────────────
echo
echo -e "${BOLD}Step 2/5 — Docker Compose Plugin${RESET}"

if docker compose version &>/dev/null 2>&1; then
    success "Docker Compose plugin already present — skipping."
else
    info "Installing Docker Compose plugin..."

    if [ "$OS" = "debian" ]; then
        # The official get.docker.com script usually installs compose-plugin too,
        # but we ensure it explicitly here.
        need_sudo apt-get install -y -qq docker-compose-plugin
    elif [ "$OS" = "arch" ]; then
        need_sudo pacman -Sy --noconfirm docker-compose
    fi

    success "Docker Compose plugin installed."
fi

# ── Step 3: Docker Service ─────────────────────────────────────────────────────
echo
echo -e "${BOLD}Step 3/5 — Docker Service${RESET}"

if systemctl is-active --quiet docker 2>/dev/null; then
    success "Docker service already running — skipping."
else
    info "Enabling and starting Docker service..."
    need_sudo systemctl enable docker
    need_sudo systemctl start docker
    success "Docker service started."
fi

# ── Step 4: docker Group Membership ───────────────────────────────────────────
echo
echo -e "${BOLD}Step 4/5 — docker Group Membership${RESET}"

if groups "${USER}" | grep -qw docker 2>/dev/null; then
    success "User '${USER}' is already in the docker group — skipping."
else
    info "Adding '${USER}' to the docker group..."
    need_sudo usermod -aG docker "${USER}"
    success "Added '${USER}' to the docker group."
    warn "You will need to log out and back in (or run 'newgrp docker') before"
    warn "running Docker commands without sudo."
fi

# ── Step 5: .env File ──────────────────────────────────────────────────────────
echo
echo -e "${BOLD}Step 5/5 — Environment File${RESET}"

ENV_FILE="${REPO_ROOT}/.env"
ENV_EXAMPLE="${REPO_ROOT}/.env.example"

if [ -f "$ENV_FILE" ]; then
    success ".env already exists — skipping creation."
else
    if [ ! -f "$ENV_EXAMPLE" ]; then
        die ".env.example not found at ${ENV_EXAMPLE}. Is this the LIMBS repo root?"
    fi
    cp "$ENV_EXAMPLE" "$ENV_FILE"
    success ".env created from .env.example."
    echo
    warn "ANTHROPIC_API_KEY is optional but recommended — it enables Tier 4 Vision"
    warn "fallback (Claude Vision API). Edit ${ENV_FILE} to add it:"
    echo
    echo "    ANTHROPIC_API_KEY=sk-ant-..."
    echo
fi

# ── Optional: Pre-build Docker Images ─────────────────────────────────────────
echo
echo -e "${BOLD}Optional — Pre-build Docker Images${RESET}"
echo "Pre-building now saves time the first time you use LIMBS."
echo "Skip this if you prefer to build on first use."
echo

read -r -p "$(echo -e "${CYAN}[limbs]${RESET} Pre-build LIMBS Docker images now? [y/N] ")" BUILD_NOW
BUILD_NOW="${BUILD_NOW:-n}"

if [[ "$BUILD_NOW" =~ ^[Yy]$ ]]; then
    info "Building images (this may take a few minutes)..."

    cd "$REPO_ROOT"

    # Run inside a subshell so we can activate the docker group without re-login
    if ! groups "${USER}" | grep -qw docker 2>/dev/null; then
        # Group was just added — use sg to pick it up for this command
        sg docker -c "python3 -c 'from src.skill.skill_tools import container_build; container_build()'"
    else
        python3 -c "from src.skill.skill_tools import container_build; container_build()"
    fi

    success "Docker images built successfully."
else
    info "Skipping pre-build. Images will be built automatically on first use."
fi

# ── Done ───────────────────────────────────────────────────────────────────────
echo
echo -e "${BOLD}${GREEN}╔══════════════════════════════════════════╗${RESET}"
echo -e "${BOLD}${GREEN}║           Installation Complete!         ║${RESET}"
echo -e "${BOLD}${GREEN}╚══════════════════════════════════════════╝${RESET}"
echo
echo "Next steps:"
echo
echo "  1. If you were just added to the docker group, log out and back in"
echo "     (or run: newgrp docker)"
echo
echo "  2. Open Claude Code in this repo:"
echo "       claude"
echo
echo "  3. Start a session:"
echo "       from src.skill.skill_tools import *"
echo "       container_ensure_running()   # builds images if needed, starts container"
echo "       screenshot()                 # see the virtual display"
echo
echo "  VNC live view: localhost:5900 (no password)"
echo
