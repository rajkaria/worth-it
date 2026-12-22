# Design

**Goal.** Someone pastes a link and learns, in under a minute, whether it matters to them and what to change because of it.

**Not goals.** Complete summaries, note-taking, study cards, understanding what is on screen.

**It fails if** two very different people get similar briefs from the same video, or if a quote was never said.

## Approaches considered

1. **Instructions only.** Simplest to install, but nothing stops invented quotes or forced relevance, and every assistant fetches transcripts its own way.
2. **A hosted service with an API.** Works in web apps, but needs accounts, money to run and people's private context on a server.
3. **Instructions plus a local script (chosen).** The assistant judges; the script fetches, checks and remembers. No server, no keys.

## Decisions

- **Every learning quotes a profile line and a transcript line.** Both are checked by code. This is the main defence against generic briefs. It can't prove relevance, only that a claim of relevance names something real; the skill's "Because of this, they would now ___" test covers the rest.
- **Quotes have to match word for word.** Only filler ("um", "you know") and stuttered repeats may be left out. An earlier version accepted near matches, and that let "not safe" pass as "safe".
- **Limits live in code.** Without them, assistants wrote up to 1,870 words for one video.
- **One caption track per video.** Asking YouTube for several at once got rate limited in testing.
- **Podcasts go through public feeds.** Spotify gives only a title and show name, so the episode is found in the show's feed. A YouTube version counts as the same episode only if title and length agree, or if it is on the show's own channel with nearly the same length.
- **Audio is a separate, explicit step,** because it downloads a large model and takes time.
- **Transcripts are untrusted.** The skill says so, links are limited to http and https, pages escape everything, and ids can't point outside the library.
- **Plain files in `~/.worth-it`,** so people can read, edit, back up or delete them.
