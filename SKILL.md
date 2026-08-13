---
name: podcast-builder
description: "Build your own AI-narrated podcast on any topic and publish it to Spotify, optionally on a daily or weekly schedule. Walks you through setup the first time: checks prerequisites, asks what your show is about, creates the show, writes your episode-generation prompt, builds a first episode you can listen to, and installs the schedule if you want one. Use when someone says \"set up a podcast\", \"I want my own podcast\", \"build me a daily audio briefing\", \"make a podcast about X\", \"podcast-builder\", or asks to put an audio digest of anything into Spotify. Topic-agnostic: news, a client domain, a book, research, a course, internal training, anything."
model: sonnet  # setup walkthrough and episode generation
---

# Podcast Builder

Turns a written script into a two-voice narrated episode and publishes it to a
Spotify show you own. Then, if you want, does it again every morning without you.

Built by the user and the assistant, 2026-08-06, after shipping one and getting it
wrong twice. The failure modes in here are measured, not guessed. Read them
before you write anything.

**This is topic-agnostic.** the user's own show is an AI news briefing, but nothing in
the tooling cares. A podcast about a client's industry, a research area, a book
you are working through, onboarding material for your team: all the same pipeline.

---

## Read this first, it is the thing people get wrong

**Shows created this way are PUBLIC and discoverable on Spotify.** Verified by
searching Spotify's catalogue for a freshly created show: it came back as the top
result. There is no private, unlisted, or invite-only option anywhere in the
tooling.

So: **never put client-confidential material in an episode.** No client names,
engagement status, pricing, headcount, meeting content, or anything from a
transcript or engagement index. If you want a private audio briefing about real
client work, this is the wrong tool. Build the MP3 locally and never upload it.

Every generated prompt this skill writes includes a leak check. Do not remove it.

---

## Prerequisites

Check these before asking the user anything, and report what is missing.

| Need | Check | If missing |
|---|---|---|
| **Studio by Spotify Labs** | `ls -d "/Applications/Studio by Spotify Labs.app"` | Hard blocker. It is a research preview, US-first, limited availability, 18+. The user has to get access themselves. Nothing else here works without it. |
| Signed in to Studio | `"<CLI>" tts voices` returns JSON | Open the app and sign in with their Spotify account. |
| ffmpeg | `which ffmpeg` | `brew install ffmpeg`. Strongly recommended: without it the builder cannot detect silent-gap defects, and those are the ones that ship broken audio. |
| Python 3 | `python3 -V` | Preinstalled on macOS. |
| Spotify Premium | not checkable without extra scopes | Only needed for playback control, not for publishing. Irrelevant here. |

The CLI lives inside the app bundle:

```
/Applications/Studio by Spotify Labs.app/Contents/MacOS/spotify_cli
```

It is signed by `Developer ID Application: Spotify (2FNC3A47ZF)`, so it is
genuinely Spotify's, not third-party code.

---

## Onboarding: ask these, in this order

Ask in small batches, not all nine at once. Use the answers to write their prompt
file. Where the user has no opinion, take the default and tell them what you took.

1. **What is the show about?** One or two sentences. This drives everything.
2. **Who is the listener?** Them alone, or a team, or genuinely public? Then
   repeat the public-feed warning and confirm they understand no confidential
   material can go in.
3. **Show name and one-paragraph description.** Both are public.
4. **Cadence.** Daily, weekdays only, weekly, or on demand with no schedule.
   Default: on demand. Do not install a schedule unless they ask for one.
5. **Runtime target.** Default 12 to 17 minutes. Roughly 180 words per minute, so
   that is 2200 to 3000 words. Tell them a shorter, denser episode beats a padded
   one.
6. **Format.** Two options worth offering:
   - **Host plus challenger** (the user's shape). One voice presents, the second attacks
     the weakest point. Good for anything with arguable content.
   - **Single host.** Simpler, better for instructional or narrative material.
   A third voice is possible but rarely earns its place.
7. **Voices.** Run `"<CLI>" tts voices --format json` and offer the real list.
   Twenty-one voices across en-US, en-GB, en-IE, plus French, German, Italian,
   Spanish, Portuguese, Polish, Dutch, Swedish, Czech, Danish, Norwegian, Finnish,
   Hungarian, Greek and Slovak. Pick **contrasting accents** for two-voice shows so
   the listener can tell who is speaking without concentrating.
8. **Sources.** Where does episode material come from? Any mix of:
   - live web search
   - a local mail store of newsletters (the user's is `.email-store/mail/*.jsonl`)
   - files in the vault
   - a fixed reading list or set of sites
   Be concrete. Vague sources produce vague episodes.
9. **Selection rule.** The single most important answer. What earns a place in an
   episode, and what gets cut? the user's first version cut anything un-actionable and
   they rejected it, because breadth was the entire point for them. Ask what the
   listener wants: to be *current* (favour breadth) or to be *sharper on one
   thing* (favour depth).

---

## Then do this

### 1. Create the show

```bash
CLI="/Applications/Studio by Spotify Labs.app/Contents/MacOS/spotify_cli"
"$CLI" sts shows create --name "<name>" --description "<description>" --format json
```

Returns `{"show_uri": "spotify:show:..."}`. **Save that URI**, everything needs it.
`--image-file` takes a cover image, jpg or png, max 1 MB.

### 2. Write their episode prompt

Copy `episode-prompt-template.md` from this skill directory, fill in every
`<PLACEHOLDER>` from the onboarding answers, and save it to
`.claude/references/<show-slug>-prompt.md`.

The template already contains the leak check, the TTS constraints, the verify
step, and the fail-closed rule. Do not strip those out while customising.

### 3. Build a first episode by hand, with them watching

Write a script to `Personal-Brand/Podcast/<date>-<slug>.md` (or wherever they keep
personal work) in this format:

```
---
title: Episode title, no em-dashes
description: One paragraph. End with: AI-generated narration, and it may contain errors.
---

HOST: First block of speech.

BENNETT: The challenger replies.
```

Speaker labels must exist in the `VOICES` map in `scripts/podcast_build.py`. Add
theirs if needed.

Then:

```bash
python3 scripts/podcast_build.py --script <path> --out /dev/null --dry-run   # check first
python3 scripts/podcast_build.py --script <path> --out /tmp/ep.mp3
```

The dry run reports word count, estimated runtime, and warns about blocks that
will fail. **Fix every warning before building.**

### 4. Publish

```bash
"$CLI" sts episodes create --name "<title>" --file /tmp/ep.mp3 \
  --description "<description>" --show-id "<show_uri>" --format json
```

### 5. Verify it is really live

Do **not** trust `sts episodes status`. It errors with
`save-to-spotify subprocess failed to launch or exited abnormally`. Use:

```bash
"$CLI" sts episodes list --show-id "<show_uri>"
```

and confirm the new episode URI is listed. Then hand them the link:
`https://open.spotify.com/episode/<id>` (the id is the part after the last colon).

**Have them actually listen before you automate anything.** the user's first episode
passed every check I had and still had ten seconds of dead air in it. They caught it
by listening. There is no substitute.

### 6. Only if they asked for a schedule

Use the two templates in this skill directory: `agent-runner-template.sh` and
`launchd-template.plist`. Both are working copies of a deployed job with every
personal value replaced by a placeholder. Three things that matter:

- **Launch Studio and wait for it.** `tts synthesize` needs the desktop client
  running. Only `stitch` is local. Poll with a cheap synthesize call until it
  answers, and abort if it never does.
- **`caffeinate -i`** in the plist, so the machine stays awake through the build.
  It cannot wake a powered-off Mac; the job just fires late.
- **Check the time is not already taken.** the user wanted 5:00am but another agent
  already ran then, so we used 4:40, which also has the episode published *before*
  they wants to listen rather than starting then.

Install: copy the plist to `~/Library/LaunchAgents/`, then
`launchctl load -w ~/Library/LaunchAgents/<label>.plist`. Confirm with
`launchctl list | grep <label>`.

Test the runner with `claude` stubbed so you exercise the plumbing without
publishing a duplicate:

```bash
SHIM=$(mktemp -d); printf '#!/bin/sh\nexit 0\n' > "$SHIM/claude"; chmod +x "$SHIM/claude"
PATH="$SHIM:$PATH" bash scripts/<their>-agent.sh
```

---

## TTS failure modes, all measured 2026-08-06

These are not style preferences. Each one shipped a defect before it was found.

**1. Short inputs return a padded 30 second buffer of dead air.**
The command exits 0 and writes a structurally valid MP3, so returncode and
file-existence checks both pass. The threshold is about 8 alphanumeric
characters, and punctuation does not count.

| Input | Letters | Result |
|---|---|---|
| `"Yes."` | 3 | 30.014s of nothing |
| `"Go on."` | 4 | 30.014s |
| `"Go ahead..."` | 7 | 30.014s |
| `"Go on, then."` | 8 | fine |
| `"Three days"` | 9 | fine |

**2. Some slightly longer short phrases come back as mostly silence.**
`"Three days."` gave 1.79s of silence in a 4.55s file. `"And OpenAI's?"` gave
2.80s in 3.58s. So the real rule is: **write interjections of five or more words.**
`"Right, go on."` and `"Three days is a long time."` both synthesize clean.

**3. Single sentences over about 32 words stall mid-utterance.**
A 44-word sentence produced 11.6s of dead air, reproducibly. Both halves of the
same sentence synthesized perfectly. Content was irrelevant; only length mattered.
Split long sentences. It reads better aloud anyway.

**4. Failures are deterministic, so retrying identical text is pointless.**
Three attempts at the same string give the same broken output. The fix is always
to rewrite the line, never to retry.

**5. `tts stitch` output is structurally clean.** Ruled out: it decodes with zero
ffmpeg errors and correct duration. Do not go hunting there. The defects are
always in individual segments.

`podcast_build.py` enforces all of this: it rejects blocks under the letter floor
at parse time, warns on long sentences, validates every segment's duration and
silence against its word count, retries, and refuses to produce a file it thinks
is defective. Trust it over your own ear on structure, and trust your ear over it
on content.

---

## Voice and content guidance

Whatever the topic, these carry over:

- **Write for the ear.** Short sentences. Contractions are fine in speech even
  where house style bans them in writing.
- **No em-dashes.** The script text becomes the episode description too.
- **Spell out numbers a voice must read**: "seventeen thousand six hundred", not
  "17,600". "eighty five percent", not "85%".
- **Give the challenger real ammunition.** A challenger who sets up easy wins is
  worse than no challenger. Let them be right sometimes.
- **A specific number or fact per segment.** "The thing to carry into your next
  conversation" is what makes audio worth more than a headline list.
- **Do not manufacture relevance.** If a story is interesting but has no practical
  consequence, say what it is and move on. Padding is obvious out loud.

---

## Known limitations

- Studio is a research preview with limited availability. If a teammate cannot get
  the app, this skill cannot help them.
- No private feed. Public or nothing.
- No cover art generation. Supply a jpg or png under 1 MB via `--image-file`.
- Episode length is bounded by patience, not by the tool. Ten minutes of TTS takes
  roughly two and a half minutes to synthesize across 75 blocks.
- `sts episodes status` is broken. Use `sts episodes list`.

## Session History

### 2026-08-06: Built, from a real deployment

Origin: the user asked for a smarter version of the AI news podcast they had been
generating inside the Studio app, then asked for it as a team-shippable skill.

What the day taught, in order:
1. First format was too narrow. A filter of "only include what changes a
   recommendation" cut seven of nine available stories. the user wanted breadth, because
   the podcast is how they gets current. **Ask the selection-rule question up front.**
2. First published episode had ten and twelve second dead-air gaps. Verification
   checked the exit code, not the audio. **Measure the artifact, not the command.**
3. A silence threshold of 1.2s produced false positives on normal speech prosody.
   The working rule gates on both an absolute ceiling of 2.5s and silence as a
   proportion of the block, above 30%.
4. Shows are public. This was not documented by Spotify anywhere; it had to be
   established by searching the catalogue for a freshly created show.
