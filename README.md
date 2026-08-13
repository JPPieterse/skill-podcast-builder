# Podcast builder

**A written script becomes a two-voice narrated episode, published to a Spotify show you own.**

Turns any script into a narrated episode with two voices and publishes it to your own Spotify show. Topic-agnostic on purpose.

Can install a daily or weekly schedule so episodes build themselves.

## What you need

- **Studio by Spotify Labs**, the desktop app, signed in. The skill drives its bundled CLI. **This is the heaviest dependency here, and the main portability blocker:** the path to that CLI is hardcoded to the macOS app bundle.
- **ffmpeg** (`brew install ffmpeg`). Strongly recommended. Without it the builder cannot detect silent-gap defects, which are exactly the ones that ship broken audio.
- **Python 3**, and `launchd` if you want scheduling. No cron or Task Scheduler equivalent ships with this.

## Known traps

These are real things that cost time, written down so they cost you none.

- **Shows created this way are public and discoverable on Spotify.** That was verified by searching the catalogue for a freshly created show, not assumed. The skill repeats this at setup. Do not put anything confidential in one.
- Do not trust `sts episodes status`, it errors. Use `sts episodes list --show-id <uri>` instead.
- Speaker labels must exist in the `VOICES` map in `podcast_build.py`. The author counted 21 voices across en-US, en-GB, en-IE, French, German, Italian, Hungarian, Greek and Slovak. That count is their empirical note and has not been re-verified.

## Portability

macOS only for publishing, as written. Episode generation itself is portable. Replacing the hardcoded Studio CLI path is the work required to change that.

## Installing it

This is a folder of markdown instructions plus its helper scripts. Any AI that can
read instructions from a file can use it. Pick your tool:

**Claude Code**

```bash
cp -r podcast-builder ~/.claude/skills/
```

Or drop it in `<your-project>/.claude/skills/` to keep it project-local.

**Codex, Antigravity, Cursor, or anything else that reads local files**

Put the folder anywhere in your project and point your agent at it. In Codex, adding
a line to `AGENTS.md` is enough:

```
The podcast-builder skill lives in ./podcast-builder. Read podcast-builder/SKILL.md before using it.
```

**Claude.ai or another browser chat**

This one runs scripts on your machine, so a browser chat window cannot
do much with it. You need a tool with access to your files.

**Anything else**

`SKILL.md` is plain markdown with YAML frontmatter (`name`, `description`). If your
platform rejects unknown frontmatter keys, delete the `model:` line and it will load.

## Before you run it

Do not blindly trust skills you download from the internet, including mine. This one
ships scripts that run on your machine. Check it first, which your AI can do in about
a minute:

```
Read every file in this folder, including the scripts. Tell me plainly: does anything
here send my data anywhere, contact the internet, run something I would not expect, or
ask for credentials? Quote the exact lines that made you say so. If it is clean, say so.
```

If the answer worries you, do not run it.

## Where this came from

This is a real working skill, pulled out of a private knowledge vault and
anonymised for release. It is not a demo. The `Session History` section inside
`SKILL.md` keeps the bugs and dead ends found while building it, because those
are usually the most useful part.

## Licence

MIT. Do what you like with it.

Built by JP Pieterse.
