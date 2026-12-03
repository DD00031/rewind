#!/bin/sh
# Rewind installer for macOS and Linux.
#
#   curl -LsSf https://raw.githubusercontent.com/DD00031/rewind/main/install.sh | sh
#
# Installs uv (the Python tool installer) if needed, then Rewind and the parts you pick:
# bundled ffmpeg + Node.js, better beat detection, a narration voice, local AI models, and Ollama.
# Nothing needs sudo except Ollama's own installer on Linux.
#
# Non-interactive:   ... | sh -s -- --yes        recommended parts, no questions
#                    ... | sh -s -- --all        everything, including local AI (several GB)
#                    ... | sh -s -- --minimal    just Rewind
# Or pick extras yourself: REWIND_EXTRAS=video,audio,tts,ai (and REWIND_OLLAMA=1).
set -eu

SOURCE="${REWIND_SOURCE:-git+https://github.com/DD00031/rewind}"
LLM_MODEL="qwen3:8b"
MODE="ask"
for arg in "$@"; do
  case "$arg" in
    -y|--yes) MODE="yes" ;;
    --all) MODE="all" ;;
    --minimal) MODE="minimal" ;;
    -h|--help) sed -n '2,14p' "$0" 2>/dev/null || true; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

bold() { printf '\033[1m%s\033[0m\n' "$*"; }
info() { printf '  %s\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }

# Questions read from the terminal even when this script comes in through a pipe.
TTY=""
if [ "$MODE" = "ask" ] && [ -z "${REWIND_EXTRAS+x}" ] && { : </dev/tty; } 2>/dev/null; then TTY=/dev/tty; fi

# ask "question" default(y|n) -> returns 0 for yes
ask() {
  case "$MODE" in all) return 0 ;; minimal) return 1 ;; esac
  if [ -z "$TTY" ]; then [ "$2" = y ]; return; fi
  if [ "$2" = y ]; then hint="[Y/n]"; else hint="[y/N]"; fi
  while :; do
    printf '%s %s ' "$1" "$hint" >/dev/tty
    read -r reply </dev/tty || reply=""
    case "$reply" in
      "") [ "$2" = y ]; return ;;
      y|Y|yes|YES|Yes) return 0 ;;
      n|N|no|NO|No) return 1 ;;
    esac
  done
}

bold "Rewind installer"
echo

# 1. uv ------------------------------------------------------------------------------------------
if ! have uv; then
  info "Installing uv (https://docs.astral.sh/uv/)…"
  curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null
  PATH="$HOME/.local/bin:$PATH"
  have uv || { echo "uv didn't install; see https://docs.astral.sh/uv/" >&2; exit 1; }
fi

# 2. what to install -----------------------------------------------------------------------------
node_ok=false
if have node && [ "$(node --version 2>/dev/null | sed 's/^v//; s/\..*//')" -ge 18 ] 2>/dev/null; then node_ok=true; fi

if [ -n "${REWIND_EXTRAS+x}" ]; then
  EXTRAS="$REWIND_EXTRAS"
  WANT_OLLAMA="${REWIND_OLLAMA:-0}"
else
  EXTRAS=""
  WANT_OLLAMA=0
  add() { EXTRAS="${EXTRAS:+$EXTRAS,}$1"; }
  [ -n "$TTY" ] && echo "Rewind works on its own. These optional parts add to it; press Enter for the default."
  echo
  if have ffmpeg && $node_ok; then
    info "ffmpeg and Node.js 18+ found on this system."
  elif ask "Audio clips and video rendering need ffmpeg and Node.js. Install private copies for Rewind (~250 MB)?" y; then
    add video
  fi
  if ask "Better beat detection for slide cuts (librosa, ~100 MB)?" y; then add audio; fi
  if ask "Narration: a voice that reads the captions (Kokoro, ~450 MB)?" n; then add tts; fi
  if ask "Local AI: mood analysis of your music and generated card art (PyTorch; 3-10 GB with models)?" n; then add ai; fi
  if have ollama; then
    info "Ollama found: captions will use it if the model $LLM_MODEL is pulled."
    if ask "Download the caption-writing model $LLM_MODEL now (~5 GB)?" n; then WANT_OLLAMA=1; fi
  elif ask "AI-written captions: install Ollama and the $LLM_MODEL model (~5 GB)?" n; then
    WANT_OLLAMA=1
  fi
fi

# 3. Rewind --------------------------------------------------------------------------------------
echo
if [ -n "$EXTRAS" ]; then SPEC="rewind[$EXTRAS] @ $SOURCE"; else SPEC="rewind @ $SOURCE"; fi
bold "Installing Rewind${EXTRAS:+ with $EXTRAS}…"
uv tool install --force --quiet "$SPEC"
BIN="$(uv tool dir --bin 2>/dev/null || echo "$HOME/.local/bin")"
REWIND="$BIN/rewind"
[ -x "$REWIND" ] || REWIND="rewind"

# 4. renderer packages and models ----------------------------------------------------------------
echo
bold "Getting everything ready…"
case ",$EXTRAS," in *,tts,*|*,ai,*) MODELS="--models" ;; *) MODELS="" ;; esac
"$REWIND" setup $MODELS || info "(setup reported a problem; run 'rewind setup' again later to see it)"

# 5. Ollama --------------------------------------------------------------------------------------
if [ "$WANT_OLLAMA" = 1 ]; then
  echo
  bold "Ollama"
  if ! have ollama; then
    case "$(uname -s)" in
      Linux) curl -fsSL https://ollama.com/install.sh | sh ;;
      Darwin)
        if have brew; then brew install ollama && brew services start ollama
        else info "Install the Ollama app from https://ollama.com/download, then run: ollama pull $LLM_MODEL"; fi ;;
    esac
  fi
  if have ollama; then
    if ! ollama list >/dev/null 2>&1; then (ollama serve >/dev/null 2>&1 &) ; sleep 3; fi
    ollama pull "$LLM_MODEL" || info "Couldn't pull $LLM_MODEL; try 'ollama pull $LLM_MODEL' later."
  fi
fi

# 6. done ----------------------------------------------------------------------------------------
echo
bold "Rewind is installed."
case ":$PATH:" in
  *":$BIN:"*) ;;
  *) uv tool update-shell >/dev/null 2>&1 || true
     info "Open a new terminal (or add $BIN to your PATH) so the 'rewind' command is found." ;;
esac
echo
info "Try it with made-up data:   rewind demo && rewind serve -c demo/config.yaml"
info "Set up your own:            rewind init   (then see the README)"
info "Add parts later:            run this installer again"
