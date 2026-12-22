# When fetching needs help

| Link | Where the words come from |
|---|---|
| YouTube, including Shorts and past streams | Captions: human-written if there are any, otherwise automatic |
| Apple Podcasts, Spotify, RSS | The show's own transcript, then the same episode on YouTube, then the audio |
| Vimeo and most other video sites | Captions if there are any, then the audio |
| A file | `.vtt`, `.srt`, `.txt`, `.md` or `.json` transcripts; audio and video with `--transcribe` |
| Pasted text | As pasted, with or without times |

`worth_it.py doctor` shows what works on this machine.

## Exit codes

- **3, needs audio.** There is no written transcript. Tell the person that `--transcribe` downloads the audio and, the first time, a speech model of 0.5 to 1.6 GB, and that it all runs on their machine. Run it once they agree. An hour of audio takes minutes on a recent Mac and can take much longer on an older computer, so run it in the background if you can.
- **4, missing tool.** Pass on the install line it printed. Pasting the transcript always works instead.
- **5, the site said no.** Private, members-only, removed, age-checked or rate-limited. For a rate limit, wait a few minutes; repeating at once makes it longer. `--cookies-from-browser chrome` uses the person's own sign-in, so use it only if they ask for it.

To copy a transcript by hand: on YouTube, open the description, choose "Show transcript", select it all and paste it. Pipe it to `fetch -` with `--url`, and the times still link to the video.

## Languages

- Captions come in the language spoken. Keep quotes in that language and write the brief in the person's.
- `--lang en` asks for another caption language. If it says "machine-translated captions", say so to the person.
- For speech in Hindi, Hinglish or another language the small model struggles with, use `--transcribe --model large-v3 --lang hi`.
- Automatic captions get names, product names and numbers wrong. Check a surprising number against its context, and put it in `cautions` if you can't tell.

## Spotify

Spotify locks its audio, so Worth It finds the same episode in the show's public feed. A Spotify exclusive has none, and only a pasted transcript will work.
