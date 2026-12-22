# Setting up the profile

The profile is one short page saying who the briefs are for. Every learning has to point at one of its lines, so vague lines give vague briefs.

1. Run `worth_it.py profile --sources`. It lists files that already describe this person, such as `CLAUDE.md` or `AGENTS.md`. It does not read them.
2. If it found any, ask whether you may draft from them. Read only the ones they agree to. Use what you already know from this conversation too.
3. If there is too little to go on, ask these in one message:
   - What do you do?
   - What are you working on now, and where is it stuck?
   - What do you have to decide soon?
   - Which topics do you know well enough to skip?
   - What do you believe about your work that a good argument could change?
4. Draft it in this shape (`worth_it.py profile --template` prints it). Aim for 10 to 20 lines:

```markdown
# About me
Two-person startup selling compliance software to small clinics.

## Working on now
- 6 paying clinics, all through friends. Two have stopped logging in.
- Deciding this month: hire a first salesperson, or keep selling ourselves.

## Already know
- The usual startup advice about talking to users.

## Current beliefs
- Our churn is an onboarding problem, not a wrong-customer problem.

## Not interested in
- Fundraising tactics.
```

5. **Show the draft and wait for a yes.** Then save it: pipe it to `worth_it.py profile --set -`.

Leave out passwords, keys, health details, money details and other people's private information, even when a source file has them. The profile is stored only on this machine, but whichever assistant writes the brief reads it.

## Keeping it current

- When a decision in the profile has been made, or a project has ended, offer to update that line. Show the change before saving. The last version is kept as `profile.previous.md`.
- A `.worth-it.md` file in the current folder is used instead of the main profile, for a project with its own goals.
- `--profile <file>` on `save` uses another profile once, for example to brief a teammate.
