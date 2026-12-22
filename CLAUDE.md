# Worth It

Open-source Agent Skill: paste a video or podcast link, get what it changes for one person. Read `docs/design.md` for why it is built this way.

- `skills/worth-it/SKILL.md`: the instructions assistants follow. `references/`: loaded only when needed.
- `skills/worth-it/scripts/worth_it_lib/`: `sources.py` (any link to a transcript), `podcasts.py` (Apple, Spotify, RSS), `ytdlp.py`, `captions.py` (formats), `transcribe.py`, `brief.py` (checks), `render.py`, `library.py` (memory, feedback), `follow.py`, `cli.py`.
- Tests: `python3 -m unittest discover -s tests` (offline). Behaviour tests: `evals/README.md`.
- Standard library only, Python 3.9+. Set `WORTH_IT_HOME` to a temp folder when trying things, so the real library stays clean.
