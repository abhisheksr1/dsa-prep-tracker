#!/usr/bin/env bash
# Upload this project to the linked Railway service and wait for the build.
# Login and the project link stay in ~/.railway on this machine. This file
# has no tokens, so it is safe to commit.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ -f "$HOME/.railway/env" ]]; then
  # shellcheck disable=SC1091
  source "$HOME/.railway/env"
fi

if [[ -x "$HOME/.railway/bin/railway" ]]; then
  export PATH="$HOME/.railway/bin:$PATH"
fi

if ! command -v railway >/dev/null 2>&1; then
  echo "Railway CLI is not installed. Install it, then run: railway login" >&2
  exit 1
fi

if ! railway whoami >/dev/null 2>&1; then
  echo "Not logged in to Railway. Run: railway login" >&2
  exit 1
fi

if ! railway status --json >/dev/null 2>&1; then
  echo "This folder is not linked to a Railway project. From the repo root, run: railway link" >&2
  exit 1
fi

MESSAGE="${1:-}"
if [[ -z "$MESSAGE" ]]; then
  MESSAGE="$(git log -1 --pretty=%s)"
fi

echo "Deploying $(git rev-parse --short HEAD) to the linked Railway service"
echo "$MESSAGE"
railway up -y -c -m "$MESSAGE"
