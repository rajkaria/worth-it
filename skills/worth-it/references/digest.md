# Channels, playlists and digests

## Several videos at once

1. `worth_it.py list "<playlist, channel or show link>" --limit 20` prints titles and links.
2. Pick from titles and descriptions which ones could touch a profile line. Tell the person which you'll read and which you're leaving. More than five at a time needs their yes, because each one is a full transcript to read.
3. Do the normal steps for each. If you can hand work to subagents, give each one video, this skill and the profile.
4. Finish with `worth_it.py digest --days 1`.

## Following

- `worth_it.py follow "<link>"` adds a channel, playlist, show or feed. `worth_it.py follow` lists them, `worth_it.py follow --remove "<name>"` drops one.
- Shorts are left out.

## Weekly digest

1. `worth_it.py new --days 7` lists episodes from followed feeds that have no brief yet.
2. Choose at most five that could touch a profile line, and brief each one. A link that needs audio transcribed goes on a "not read" list; don't start a transcription nobody asked for.
3. `worth_it.py digest --days 7` puts the week on one page: what to do, what goes against their plan, what to watch and what to skip.
4. Show it. Add one line naming the episodes you didn't read.

To run it every week, set up a scheduled task in whatever assistant they use, with the prompt "Use Worth It to make my weekly digest". Do that only when they ask.
