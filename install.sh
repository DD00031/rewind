#!/bin/sh
# One-line install for macOS and Linux:
#   curl -LsSf https://raw.githubusercontent.com/DD00031/rewind/main/install.sh | sh
# Installs uv (https://docs.astral.sh/uv/) if it's missing, then the `rewind` command.
set -eu
if ! command -v uv >/dev/null 2>&1; then
  echo "Installing uv…"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  PATH="$HOME/.local/bin:$PATH"
fi
uv tool install --force git+https://github.com/DD00031/rewind
echo
echo "Done. Try:  rewind demo   then   rewind serve --config demo/config.yaml"
echo "Video rendering (rewind render) also needs Node.js 18+: https://nodejs.org"
