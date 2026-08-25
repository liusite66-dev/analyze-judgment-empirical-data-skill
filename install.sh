#!/bin/sh
set -eu
NAME="analyze-judgment-empirical-data-skill"; ROOT="$(cd "$(dirname "$0")" && pwd)"; PLATFORM=codex
while [ "$#" -gt 0 ]; do case "$1" in --platform) PLATFORM="$2"; shift 2;; --path) TARGET_ROOT="$2"; shift 2;; --dry-run) DRY=true; shift;; *) echo "Usage: ./install.sh [--platform codex|claude-code|copilot|universal] [--path DIR]" >&2; exit 1;; esac; done
if [ -z "${TARGET_ROOT:-}" ]; then case "$PLATFORM" in codex) TARGET_ROOT="${CODEX_HOME:-$HOME/.codex}/skills";; claude-code) TARGET_ROOT="$HOME/.claude/skills";; copilot) TARGET_ROOT="$HOME/.copilot/skills";; universal) TARGET_ROOT="$HOME/.agents/skills";; *) exit 1;; esac; fi
DEST="$TARGET_ROOT/$NAME"; [ ! -e "$DEST" ] || { echo "拒绝覆盖已有安装：$DEST" >&2; exit 1; }
if [ "${DRY:-false}" = true ]; then echo "Would install to $DEST"; exit 0; fi
mkdir -p "$TARGET_ROOT"; cp -R "$ROOT" "$DEST"; echo "Installed $NAME to $DEST"
