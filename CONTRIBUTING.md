# Contributing

```bash
python3 -m unittest discover -s tests
```

The tests need no internet and no packages. CI runs them on Linux, Mac and Windows.

- **The script uses only Python's standard library.** yt-dlp and uv are called as programs.
- **Code checks facts, the assistant makes judgements.** If a rule can be checked (a quote, a time, a limit), put it in `brief.py`, not in `SKILL.md`.
- **When you change `SKILL.md`,** run the three-profile test in [evals](evals/README.md) before and after, and include both results in the pull request.
- **When a site breaks,** add the case that failed to the tests with a small made-up sample. Don't commit real transcripts.
- Keep the version the same in `worth_it_lib/__init__.py`, `SKILL.md` and both files in `.claude-plugin`.
