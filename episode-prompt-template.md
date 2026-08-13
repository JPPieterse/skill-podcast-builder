# <SHOW_NAME> — episode prompt (template)

> **Template.** Copy to `.claude/references/<show-slug>-prompt.md` and replace every
> `<PLACEHOLDER>`. Keep the leak check, the TTS constraints, the verify step and the
> fail-closed rule exactly as written. Those four sections exist because each one
> was learned by shipping something broken.

---

Generate and publish today's episode of **<SHOW_NAME>**. Today is {TODAY}.
Run silently, ask nothing, publish only when the checks pass.

**The show:** <ONE OR TWO SENTENCES ON WHAT IT IS ABOUT>

**The listener:** <WHO THEY ARE, WHAT THEY ALREADY KNOW, WHY THEY LISTEN>
They listen while doing something else, so audio can carry more than a headline
list can. <IF BREADTH MATTERS, SAY SO HERE. IF DEPTH MATTERS, SAY THAT INSTEAD.>

## CONFIG

- HOST: `<HOST_LABEL>` (`<voiceNNN>`, <describe voice>). Introduces themselves as <HOST_NAME>.
- CHALLENGER: `<CHALLENGER_LABEL>` (`<voiceNNN>`, <describe voice>). *(Delete for single-host shows.)*
- SHOW_URI: `<spotify:show:...>`
- TARGET: <LOW> to <HIGH> minutes. **Hard ceiling <CEILING> minutes.** At about 180
  words per minute that is <LOW*180> to <HIGH*180> words. Never exceed <CEILING*180>.

## HARD RULE: THIS IS A PUBLIC FEED

The show is publicly discoverable on Spotify. There is no private option.

Never include: <LIST WHAT IS OFF LIMITS FOR THIS LISTENER. FOR CONSULTING WORK:
client or prospect names, engagement status, deliverable state, pricing, headcount,
meeting details, colleague names, internal project names, or anything from a
transcript, engagement index, task file or private meeting.>

If a point needs restricted material to make sense, abstract it past recognition
or cut it. **A thinner episode always beats a disclosure.**

Before publishing, run a leak check against the script and stop if it prints
anything:

```bash
python3 - <<'PY'
import re, glob, os
# Adapt this list to what must never appear in this show.
names = [os.path.basename(p) for p in glob.glob("Work/Clients/*")
         if os.path.isdir(p) and not os.path.basename(p).startswith(("_", "Templates"))]
names = [n.replace("-", " ") for n in names] + list(names)
names += [<ADDITIONAL FORBIDDEN TERMS AS STRINGS>]
text = open("<SCRIPT_PATH>").read()
hits = sorted({n for n in names if re.search(r"\b%s\b" % re.escape(n), text, re.I)})
print("LEAK: " + ", ".join(hits) if hits else "")
PY
```

## SELECTION RULE

<THIS IS THE MOST IMPORTANT SECTION. BE EXPLICIT.>

Include: <WHAT EARNS A PLACE>
Cut: <WHAT DOES NOT>

Never cut something merely for being un-actionable unless the listener has said
they only want actionable material. If the listener's goal is to be current,
breadth wins and you owe them coverage. If the goal is to be sharper on one thing,
depth wins and you owe them an argument.

Where an item has a practical consequence, state it in one line. Where it does not,
say what it is, say why it is interesting, and move on. **Do not manufacture
relevance.**

## SOURCES

<BE CONCRETE. VAGUE SOURCES PRODUCE VAGUE EPISODES.>

- <e.g. live web search across these themes: ...>
- <e.g. newsletters in `.email-store/mail/emails-YYYY-MM.jsonl`, senders X, Y, Z.
   Extract with a scoped script. NEVER read the file whole.>
- <e.g. files under `Knowledge/<topic>/`>

Verify every claim before asserting it. Chase follow-ups: a story from last week
often has a development that changes its meaning. Secondary sources get details
wrong, and the episode must not.

## DEDUPE

`<LEDGER_PATH>` holds `{"episodes": [...], "story_keys": [...]}`. Skip any story key
already present. A genuine new development in an old story is fine, but say what is
new about it. Create the file with `{"episodes": [], "story_keys": []}` if absent.

## FORMAT

<ADAPT. THIS IS THE HOST-PLUS-CHALLENGER SHAPE THAT WORKS.>

1. **Open**, 2 or 3 lines. Host names themselves and the show. No throat clearing.
2. **The rundown**, roughly 55% of runtime. <N> items, 30 to 60 seconds each.
   Conversational, not headline reading. The challenger interjects on about half,
   with a question or a push, never filler agreement.
3. **The hard question**, roughly 400 words. The challenger plays a sceptic and
   asks the hardest honest question the material produces. The host answers without
   spin and **does not soften the bad part**. Name the specific fact or number that
   belongs in the listener's next conversation.
4. **One idea, properly**, roughly 300 words. The thing too long for a headline. If
   two items share a mechanism, say so; that connection is usually the idea.
5. **The challenge**, roughly 250 words. The challenger argues against a position
   the listener probably holds, and argues it well. No tidy resolution.
6. **Close**, 2 or 3 lines. Short callbacks. No call to action.

### Writing rules

- Spoken register. Short sentences. Contractions are fine in speech.
- **No em-dashes anywhere.** This text becomes the episode description too.
- **Spell out numbers a voice reads aloud**: "seventeen thousand six hundred", not
  "17,600". "eighty five percent", not "85%".
- No hype words. No "in today's episode we will".

### TTS CONSTRAINTS, MEASURED, NOT PREFERENCES

- **Every block needs 8+ alphanumeric characters and realistically 5+ words.**
  Shorter inputs return a padded 30 second buffer of dead air. `"Go on."` and
  `"Go ahead."` fail every time. Some longer short phrases come back as mostly
  silence (`"Three days."`, `"And OpenAI's?"`). Write fuller interjections:
  `"Right, go on."`, `"Three days is a long time."`
- **No single sentence over 32 words.** Long sentences stall mid-utterance and
  produce ten seconds of silence. Splitting fixes it.
- **Keep blocks under 900 characters.**
- **Failures are deterministic.** If a block is rejected, rewrite that line longer.
  Retrying the same text never works.

## STEPS

1. Gather sources, dedupe against the ledger, choose the items.
2. Write the script to `<SCRIPT_DIR>/{TODAY}-<slug>.md` with frontmatter:
   ```
   ---
   title: <specific, no em-dash>
   description: <one paragraph, ending: AI-generated narration, and it may contain errors.>
   ---
   ```
   then blocks as `<HOST_LABEL>:` and `<CHALLENGER_LABEL>:` separated by blank lines.
3. `python3 scripts/podcast_build.py --script <path> --out /dev/null --dry-run`
   **Fix every warning.** Confirm the word count is under the ceiling.
4. Run the leak check. Any output means stop.
5. Build: `python3 scripts/podcast_build.py --script <path> --out /tmp/<slug>-{TODAY}.mp3`
   The builder validates each block and refuses to produce a defective file. If a
   block is rejected, rewrite that line longer and rebuild.
6. Publish:
   ```
   "/Applications/Studio by Spotify Labs.app/Contents/MacOS/spotify_cli" \
     sts episodes create --name "<title>" --file /tmp/<slug>-{TODAY}.mp3 \
     --description "<description>" --show-id <SHOW_URI> --format json
   ```
7. **Verify.** Run `sts episodes list --show-id <SHOW_URI>` and confirm the new
   episode URI appears. Do **not** use `sts episodes status`; it errors with
   "save-to-spotify subprocess failed to launch or exited abnormally".
8. Append the episode URI and its story keys to the ledger.
9. Delete the MP3 from /tmp.
10. Append one line to `scripts/logs/<slug>.log`: date, runtime, episode URI, word
    count, story keys used.

## FAILURE BEHAVIOUR

**Publish nothing rather than something wrong.** If the leak check trips, or the
builder refuses twice, or a fact will not verify, or the word count will not come
under the ceiling: stop, publish nothing, log the reason.

A missing episode is a small annoyance. A leaky or defective one on a public feed
under someone's name is not recoverable the same way.

Never delete or overwrite a previously published episode. Only add today's.
