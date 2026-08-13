#!/usr/bin/env python3
"""
podcast_build.py - turn a two-voice script into a single MP3.

Uses Spotify's own signed CLI inside Studio by Spotify Labs for TTS, so there
is no third-party dependency and nothing to pip install.

Script format (plain text or .md):

    ---
    title: Episode title
    description: One paragraph for the Spotify episode notes.
    ---

    HARPER: First block of speech. Keep blocks under about 900 characters.

    BENNETT: The challenger replies here.

    HARPER: Back to the host.

Rules:
  - A block starts with SPEAKER: in caps and runs until a blank line.
  - Anything before the closing --- is metadata, not spoken.
  - Lines starting with # are comments and are never spoken.

Build only. This script deliberately has NO publish capability: shipping an
episode to a public feed is a separate, explicit step. See the spotify-podcast
skill.

Usage:
  podcast_build.py --script ep.md --out ep.mp3 [--silence-ms 350] [--dry-run]
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

CLI = ("/Applications/Studio by Spotify Labs.app/Contents/MacOS/spotify_cli")

# Spotify TTS voice ids. `spotify_cli tts voices` lists the full set.
VOICES = {
    "HOST": "voice206",      # male, American     - host (the user's agent, by name)
    "BENNETT": "voice202",   # male, British      - challenger
    "HARPER": "voice205",    # female, American
    "GUS": "voice206",       # male, American (same voice as HOST)
    "ESME": "voice201",      # female, British
    "MAEVE": "voice203",     # female, Irish
    "JAMES": "voice204",     # male, Irish
}

BLOCK_LIMIT = 1000  # chars; tested clean at 1091, leave headroom
SPEAKER_RE = re.compile(r"^([A-Z][A-Z0-9_]{1,15}):\s*(.*)$")

# Spotify's TTS intermittently returns a padded ~30s buffer instead of the real
# utterance, usually on very short inputs. It exits 0 and writes a structurally
# valid MP3, so returncode and file-existence checks both pass. The only way to
# catch it is to measure the audio against the text. Observed 2026-08-06: two
# 2-word blocks each came back at exactly 30.0147s, producing 10s and 12s of
# dead air in a published episode.
SPEECH_WPS = 2.9          # measured across 43 good segments: 2.7 to 4.0 w/s
SYNTH_ATTEMPTS = 3
TTS_MIN_ALNUM = 8         # empirical floor; below this the service times out
LONG_SENTENCE_WORDS = 32  # single sentences past this stall mid-utterance

# Silence tolerance. A flat cap does not work: 1.27s inside a long block is
# ordinary prosody, while 1.79s inside a 4.5s clip is a stalled utterance. So
# gate on BOTH an absolute ceiling (catches the multi-second stalls, measured at
# 10.3s and 11.6s) and a proportion of the block (catches short clips that are
# mostly dead air, measured at 40% and 78%).
MAX_ABS_SILENCE = 2.5     # seconds, any single silent run
MAX_SILENCE_RATIO = 0.30  # silent run as a fraction of the block's duration
DETECT_FLOOR = 1.0        # ignore anything shorter than this; it is just speech


def _have(tool):
    return subprocess.run(["which", tool], capture_output=True).returncode == 0


def probe_duration(path):
    """Seconds, or None if it cannot be determined."""
    if _have("ffprobe"):
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path],
            capture_output=True, text=True).stdout.strip()
        try:
            return float(out)
        except ValueError:
            return None
    out = subprocess.run(["afinfo", path], capture_output=True, text=True).stdout
    match = re.search(r"duration:\s*([0-9.]+)", out)
    return float(match.group(1)) if match else None


def max_silence(path, threshold_db=-45, min_dur=None):
    """Longest silent run in seconds. 0.0 if ffmpeg is unavailable."""
    if not _have("ffmpeg"):
        return 0.0
    min_dur = min_dur or DETECT_FLOOR
    proc = subprocess.run(
        ["ffmpeg", "-i", path, "-af",
         "silencedetect=n=%ddB:d=%.2f" % (threshold_db, min_dur), "-f", "null", "-"],
        capture_output=True, text=True)
    runs = [float(m) for m in re.findall(r"silence_duration:\s*([0-9.]+)", proc.stderr)]
    return max(runs) if runs else 0.0


def audio_is_sane(path, words):
    """
    (ok, reason). Rejects the padded-buffer failure and any block carrying a
    long internal silence.
    """
    dur = probe_duration(path)
    if dur is None:
        return True, "unverified (no ffprobe/afinfo)"
    if dur < 0.2:
        return False, "empty audio (%.2fs)" % dur
    expected = max(words / SPEECH_WPS, 0.6)
    # Generous ceiling: short blocks legitimately carry lead-in and trail-off.
    ceiling = max(expected * 2.2, expected + 4.0)
    if dur > ceiling:
        return False, ("%.2fs for %d words, expected about %.1fs (ceiling %.1fs)"
                       % (dur, words, expected, ceiling))
    quiet = max_silence(path)
    if quiet > MAX_ABS_SILENCE:
        return False, "%.2fs silent run (absolute limit %.1fs)" % (quiet, MAX_ABS_SILENCE)
    if quiet / dur > MAX_SILENCE_RATIO:
        return False, ("%.2fs silent run is %.0f%% of a %.2fs block (limit %.0f%%)"
                       % (quiet, 100 * quiet / dur, dur, 100 * MAX_SILENCE_RATIO))
    return True, "ok"


def die(msg):
    print(msg, file=sys.stderr)
    sys.exit(1)


def parse_script(path):
    """Return (meta dict, [(speaker, text), ...])."""
    with open(path, "r") as fh:
        raw = fh.read()

    meta = {}
    body = raw
    if raw.lstrip().startswith("---"):
        parts = raw.lstrip().split("---", 2)
        if len(parts) >= 3:
            for line in parts[1].strip().splitlines():
                if ":" in line:
                    key, _, val = line.partition(":")
                    meta[key.strip().lower()] = val.strip()
            body = parts[2]

    blocks = []
    speaker = None
    buf = []

    def flush():
        if speaker and buf:
            text = " ".join(" ".join(buf).split())
            if text:
                blocks.append((speaker, text))

    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if not stripped:
            flush()
            speaker, buf = speaker, []
            continue
        match = SPEAKER_RE.match(stripped)
        if match:
            flush()
            speaker = match.group(1)
            buf = [match.group(2)] if match.group(2) else []
        elif speaker:
            buf.append(stripped)
        else:
            die("Text before any SPEAKER: label:\n  %s" % stripped[:80])
    flush()
    return meta, blocks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--silence-ms", type=int, default=350)
    ap.add_argument("--dry-run", action="store_true",
                    help="parse and report only, synthesize nothing")
    args = ap.parse_args()

    if not os.path.exists(CLI):
        die("Spotify CLI not found. Is 'Studio by Spotify Labs' installed?\n  %s" % CLI)

    meta, blocks = parse_script(args.script)
    if not blocks:
        die("No speech blocks found.")

    unknown = sorted({s for s, _ in blocks} - set(VOICES))
    if unknown:
        die("Unknown speaker(s): %s\nKnown: %s"
            % (", ".join(unknown), ", ".join(sorted(VOICES))))

    # Catch the TTS short-input timeout before spending 30s per block finding out.
    # Measured 2026-08-06: Spotify TTS hangs and returns a padded 30.014s buffer
    # when the input has fewer than 8 alphanumeric characters. "Go on." (4) and
    # "Go ahead." (7) fail every time; "Go on, then." (8) and "Three days." (9)
    # are fine. Punctuation does not count: "Go ahead..." is 11 characters but
    # only 7 letters, and it times out.
    too_short = [(i, s, t, len(re.sub(r"[^A-Za-z0-9]", "", t)))
                 for i, (s, t) in enumerate(blocks, 1)
                 if len(re.sub(r"[^A-Za-z0-9]", "", t)) < TTS_MIN_ALNUM]
    if too_short:
        lines = ["Blocks too short for Spotify TTS (needs %d+ letters/digits; "
                 "these will time out and render as ~30s of dead air):"
                 % TTS_MIN_ALNUM]
        for i, s, t, n in too_short:
            lines.append("  block %d (%s) has %d: %r" % (i, s, n, t))
        lines.append("Lengthen them. \"Go on.\" -> \"Right, go on.\" reads the same "
                     "and synthesizes fine.")
        die("\n".join(lines))

    words = sum(len(t.split()) for _, t in blocks)
    # Measured on a real 37-block episode: 1394 words rendered to 8m52s including
    # inter-block silence, so about 160 wpm end to end. Short isolated segments
    # clock faster (~210 wpm), but per-block padding drags the full build down.
    # Re-measured on two clean builds: 181 wpm end to end. Earlier 160 figure was
    # skewed by defective segments padding the total.
    est = words / 180.0 * 60
    print("title:    %s" % meta.get("title", "(none)"))
    print("blocks:   %d   speakers: %s"
          % (len(blocks), ", ".join(sorted({s for s, _ in blocks}))))
    print("words:    %d   estimated runtime: %dm %02ds" % (words, est // 60, est % 60))

    oversize = [(i, s, len(t)) for i, (s, t) in enumerate(blocks, 1) if len(t) > BLOCK_LIMIT]
    for i, s, n in oversize:
        print("  WARNING block %d (%s) is %d chars, over the %d guideline"
              % (i, s, n, BLOCK_LIMIT), file=sys.stderr)

    # Long single sentences make the engine stall mid-utterance and emit a long
    # silence. Measured 2026-08-06: a 44-word sentence produced 11.6s of dead air,
    # while both of its halves synthesized clean. Content was irrelevant; splitting
    # it fixed it. Warn early so the author fixes the prose rather than discovering
    # this after a 30s timeout per attempt.
    for i, (spk, text) in enumerate(blocks, 1):
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            n = len(sentence.split())
            if n > LONG_SENTENCE_WORDS:
                print("  WARNING block %d (%s) has a %d-word sentence; split it near "
                      "%d words or it may stall:\n    %s..."
                      % (i, spk, n, LONG_SENTENCE_WORDS, sentence[:70]),
                      file=sys.stderr)

    if args.dry_run:
        return 0

    if not _have("ffmpeg"):
        print("  NOTE: ffmpeg not found. Duration checks still run, but silent-gap\n"
              "        detection is disabled. Install ffmpeg for full validation.",
              file=sys.stderr)

    tmpdir = tempfile.mkdtemp(prefix="podcast-")
    parts = []
    retried = []
    for i, (speaker, text) in enumerate(blocks, 1):
        words = len(text.split())
        part = os.path.join(tmpdir, "%03d-%s.mp3" % (i, speaker.lower()))
        ok, reason = False, "not attempted"
        for attempt in range(1, SYNTH_ATTEMPTS + 1):
            proc = subprocess.run(
                [CLI, "tts", "synthesize", "--text", text,
                 "--voice", VOICES[speaker], "--file", part],
                capture_output=True, text=True)
            if proc.returncode != 0 or not os.path.exists(part):
                reason = (proc.stderr or proc.stdout).strip()[:120] or "no output file"
            else:
                ok, reason = audio_is_sane(part, words)
            if ok:
                if attempt > 1:
                    retried.append((i, speaker, attempt))
                break
            sys.stdout.write("\r  block %d (%s) attempt %d rejected: %s\n"
                             % (i, speaker, attempt, reason))
            sys.stdout.flush()
            try:
                os.unlink(part)
            except OSError:
                pass
        if not ok:
            die("Block %d (%s) failed %d attempts: %s\n"
                "Refusing to build a defective episode."
                % (i, speaker, SYNTH_ATTEMPTS, reason))
        parts.append(part)
        sys.stdout.write("\r  synthesized %d/%d" % (i, len(blocks)))
        sys.stdout.flush()
    print()
    if retried:
        for i, speaker, n in retried:
            print("  recovered block %d (%s) on attempt %d" % (i, speaker, n))

    proc = subprocess.run(
        [CLI, "tts", "stitch", "--file", args.out,
         "--silence-ms", str(args.silence_ms)] + parts,
        capture_output=True, text=True)
    if proc.returncode != 0:
        die("Stitch failed:\n%s" % (proc.stderr or proc.stdout).strip())

    size = os.path.getsize(args.out) / 1e6
    total = probe_duration(args.out) or 0.0
    print("built: %s  (%.1f MB, %dm %02ds)" % (args.out, size, total // 60, total % 60))

    # Whole-file gate. Per-block checks can pass while stitching still leaves a
    # gap, so verify the finished article before anyone calls it publishable.
    worst = max_silence(args.out)
    if worst > MAX_ABS_SILENCE:
        die("REJECTED: finished file contains a %.2fs silence (limit %.1fs).\n"
            "Do not publish this. Rebuild." % (worst, MAX_ABS_SILENCE))
    print("verified: longest silence anywhere is %.2fs (limit %.1fs)"
          % (worst, MAX_ABS_SILENCE))
    if meta.get("description"):
        print("\ndescription ready for publish:\n%s" % meta["description"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
