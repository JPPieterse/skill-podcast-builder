#!/usr/bin/env bash
# TEMPLATE. Copy to scripts/<slug>-agent.sh, replace every <PLACEHOLDER>, chmod +x.
#
# Daily podcast agent for <SHOW_NAME>. Invoked by launchd.
#
# Hard dependency: `spotify_cli tts synthesize` needs the "Studio by Spotify Labs"
# desktop client RUNNING. Only `tts stitch` works offline. So this launches Studio
# and waits for the service to answer before handing off to the agent. Skip that
# and every block fails and no episode ships.

set -uo pipefail

REPO="<ABSOLUTE PATH TO THE VAULT>"
SLUG="<show-slug>"
PROMPT_FILE="$REPO/.claude/references/${SLUG}-prompt.md"
LEDGER="$REPO/state/${SLUG}-ledger.json"
STATE_FILE="$REPO/state/${SLUG}-state.json"
LOG_FILE="$REPO/scripts/logs/${SLUG}.log"
CLI="/Applications/Studio by Spotify Labs.app/Contents/MacOS/spotify_cli"
SHOW="<spotify:show:...>"
TODAY=$(date +"%Y-%m-%d")

mkdir -p "$(dirname "$LOG_FILE")"
log() { echo "$(date +'%Y-%m-%d %H:%M:%S')  $*" >> "$LOG_FILE"; }
state() { echo "{\"last_run\": \"$TODAY\", \"result\": \"$1\", \"detail\": \"${2:-}\"}" > "$STATE_FILE"; }

cd "$REPO" || { log "ERROR: repo not found at $REPO"; exit 1; }
[[ -f "$PROMPT_FILE" ]] || { log "ERROR: prompt missing"; state error "no prompt"; exit 1; }
[[ -x "$CLI" ]] || { log "ERROR: Studio CLI missing"; state error "no studio"; exit 1; }

log "START $TODAY"
git pull origin main >/dev/null 2>&1

if [[ ! -f "$LEDGER" ]]; then
  mkdir -p "$(dirname "$LEDGER")"
  echo '{"episodes": [], "story_keys": []}' > "$LEDGER"
  log "seeded ledger"
fi

# --- wake the TTS backend, abort if it never comes up ----------------------
open -g -a "Studio by Spotify Labs" >/dev/null 2>&1
PROBE="$(mktemp -t ${SLUG}-probe).mp3"
READY=no
for i in $(seq 1 30); do
  if "$CLI" tts synthesize --text "readiness probe" --voice voice206 \
       --file "$PROBE" >/dev/null 2>&1; then
    READY=yes; log "Studio ready after $((i * 2))s"; break
  fi
  sleep 2
done
rm -f "$PROBE"
if [[ "$READY" != yes ]]; then
  log "ERROR: Studio TTS never came up after 60s. No episode today."
  state error "studio tts unavailable"; exit 1
fi

# --- episode count is how we detect whether anything actually published ----
BEFORE=$("$CLI" sts episodes list --show-id "$SHOW" 2>/dev/null | grep -c "spotify:episode:")
log "episodes before run: $BEFORE"

PROMPT=$(sed "s/{TODAY}/$TODAY/g" "$PROMPT_FILE")

if claude -p --dangerously-skip-permissions --max-turns 90 "$PROMPT" >/dev/null 2>&1; then
  AFTER=$("$CLI" sts episodes list --show-id "$SHOW" 2>/dev/null | grep -c "spotify:episode:")
  if (( AFTER > BEFORE )); then
    log "SUCCESS $TODAY: episodes $BEFORE -> $AFTER"
    state success "$AFTER episodes"
  else
    # The agent is told to publish nothing rather than something wrong, so this
    # is a legitimate outcome, not necessarily a crash. Check the log for why.
    log "NO-PUBLISH $TODAY: agent finished, episode count unchanged ($BEFORE)"
    state no_publish "count unchanged"
  fi
else
  log "ERROR $TODAY: claude invocation failed"
  state error "claude failed"; exit 1
fi
