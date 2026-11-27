#!/usr/bin/env bash
#
# Build the frontend locally and deploy it to the Raspberry Pi.
#
# The Pi 3 has too little memory to run `next build`, so the build happens
# here and only the result is transferred.
#
# Usage:  ./deploy.sh
#
# Nothing is transferred unless the build succeeds - see `set -e` below.

set -euo pipefail

# -e   abort on the first command that fails, so a failed build stops the
#      script before anything reaches the Pi
# -u   abort on undefined variables, which catches typos in names
# -o pipefail  a failure anywhere in a pipeline fails the whole pipeline,
#      not just the last command

# --- Configuration -----------------------------------------------------

PI_HOST="pi@wii-tracker.local"
PI_DIR="/home/pi/golf-web"
SERVICE="golf-web"

# Where the deployable tree is assembled before transfer
STAGING=".deploy"

# --- Helpers -----------------------------------------------------------

step() { printf "\n\033[1;34m==>\033[0m %s\n" "$1"; }
fail() { printf "\n\033[1;31mFailed:\033[0m %s\n" "$1" >&2; exit 1; }

# --- 1. Build ----------------------------------------------------------

step "Building"

# `next build` runs type checking, which `next dev` does not - so this is
# where type errors surface. A non-zero exit stops the script here.
npm run build

[ -d ".next/standalone" ] || fail "No .next/standalone - is output: 'standalone' set in next.config.ts?"

# --- 2. Assemble ---------------------------------------------------------

step "Assembling deploy tree"

# Standalone output deliberately leaves out public/ and .next/static,
# since those are meant to be served by a CDN. Copying them in is the
# documented way to make server.js serve them itself.
# https://nextjs.org/docs/app/api-reference/config/next-config-js/output

rm -rf "$STAGING"
cp -r .next/standalone "$STAGING"
cp -r .next/static "$STAGING/.next/"

if [ -d "public" ]; then
  cp -r public "$STAGING/"
fi

# --- 3. Transfer ---------------------------------------------------------

step "Transferring to $PI_HOST"

ssh "$PI_HOST" "mkdir -p $PI_DIR"

if command -v rsync > /dev/null && ssh "$PI_HOST" "command -v rsync" > /dev/null 2>&1; then
  # rsync only sends changed files, which matters because public/ holds
  # the Mii videos - several megabytes that rarely change.
  #
  # --delete removes files on the Pi that no longer exist locally, so old
  # builds don't linger. .env is excluded from both, since it belongs to
  # the Pi and would otherwise be deleted.
  rsync -az --delete --exclude ".env" "$STAGING/" "$PI_HOST:$PI_DIR/"
else
  echo "rsync not available on both ends - falling back to scp"
  echo "(install it with: sudo apt install rsync)"

  # scp cannot merge, so the directory is replaced. .env is saved first
  # and restored afterwards.
  ssh "$PI_HOST" "cp $PI_DIR/.env /tmp/golf-web.env 2>/dev/null || true"
  ssh "$PI_HOST" "rm -rf $PI_DIR"
  scp -rq "$STAGING" "$PI_HOST:$PI_DIR"
  ssh "$PI_HOST" "cp /tmp/golf-web.env $PI_DIR/.env 2>/dev/null || true"
fi

# --- 4. Restart ----------------------------------------------------------

step "Restarting $SERVICE"

# Without a restart the service keeps running the previous build
ssh "$PI_HOST" "sudo systemctl restart $SERVICE"

sleep 2
ssh "$PI_HOST" "systemctl is-active $SERVICE" || fail "Service did not come up - check: ssh $PI_HOST 'tail -30 $PI_DIR/web.log'"

step "Done"
echo "http://wii-tracker.local:3000"
