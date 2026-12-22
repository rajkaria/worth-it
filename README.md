<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.svg">
    <img src="docs/images/banner-light.svg" alt="Worth It. Paste a video or podcast link and get what it changes for you. An 87-minute podcast is drawn as a bar with the 14 minutes worth playing filled in." width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/rajkaria/worth-it/actions/workflows/ci.yml"><img src="https://github.com/rajkaria/worth-it/actions/workflows/ci.yml/badge.svg" alt="Test status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-cf431b" alt="MIT license"></a>
  <a href="https://agentskills.io"><img src="https://img.shields.io/badge/works%20as-an%20Agent%20Skill-1d2521" alt="Works as an Agent Skill"></a>
</p>

<p align="center">
  <a href="#see-it-work">See it work</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#set-up-on-your-platform">Set up on your platform</a> ·
  <a href="#things-to-ask">Things to ask</a> ·
  <a href="#when-something-goes-wrong">Help</a>
</p>

A summary tells you what a video said. **Worth It tells you whether it matters to you.**

It's a free skill for the AI assistant you already use. It reads the whole transcript with your work in mind, then tells you which minutes to play, what to do differently, and when to skip it.

## See it work

You ask:

> https://youtu.be/yc1Uwhfxacs what's in this for me?

You get this. The person here is a made-up founder selling software to small clinics:

<p align="center"><img src="docs/images/brief.png" alt="A brief titled Watch only these parts. A bar shows three short sections of an 87-minute podcast. Below it, the first learning says the founder's lost customers may not be an onboarding problem, with a quote and a time." width="620"></p>

Every time is a link to that moment in the video. [Read the full brief](evals/results/worth-it-founder.md).

### Same video, three people

| Who asked | Verdict | What they were told |
|---|---|---|
| **A clinic-software founder** losing customers | Watch 14 of 87 minutes | "Your churn may be 'friend-zone', not onboarding", and [3 more](evals/results/worth-it-founder.md) |
| **A seed investor** who already knows the framework | Watch about 12 minutes | "Stalled usually needs a 200% pivot, not 10%", and [4 more](evals/results/worth-it-investor.md). The parts they knew were left out. |
| **An ICU nurse** studying for an exam | **Skip it** | "[Nothing in it touches](evals/results/worth-it-nurse.md) the CCRN exam or your sleep." |

These are real outputs for made-up people. [How we tested it, and what that doesn't prove](evals/README.md).

## Why trust it

- **Quotes are checked by code, not by the AI.** A script looks up every quote in the transcript before the brief is saved. If the words aren't there, it's sent back.
- **No forced lessons.** Every learning has to point at a line you wrote about yourself. If it can't, it's dropped.
- **It disagrees with you.** What goes against your current plan comes first.
- **It tells you who's selling.** Each learning is marked as data, experience, opinion or promotion.
- **It remembers.** "The guest you saved last week said the opposite."

## Quick start

**1. Install the skill.** This works for Claude Code, Codex, Cursor, Copilot, Gemini CLI, Windsurf, OpenCode and more. It needs [Node.js](https://nodejs.org).

```bash
npx skills add rajkaria/worth-it -g
```

**2. Install yt-dlp,** the free tool that reads video captions.

| Mac | Windows | Linux |
|---|---|---|
| `brew install yt-dlp` | `winget install yt-dlp.yt-dlp` | `pipx install yt-dlp` |

**3. Start a new chat, paste a link, and ask "is this worth it?"**

The first time, it asks what you're working on and drafts a short profile. You see it and approve it before it's saved.

You also need Python 3.9 or newer. Most Macs and Linux machines have it. On Windows, run `winget install Python.Python.3.13`. There are no API keys and no account.

## Set up on your platform

Open yours. For the apps that run on your computer, install yt-dlp from step 2 as well.

<details>
<summary><b>Claude Code</b></summary>

<br>

Type these in Claude Code, one at a time:

```
/plugin marketplace add rajkaria/worth-it
```

```
/plugin install worth-it@worth-it
```

Start a new session and paste a link.

**To update:** `/plugin marketplace update worth-it`
</details>

<details>
<summary><b>Claude on the web and desktop</b> (claude.ai)</summary>

<br>

1. Download [worth-it.zip](https://github.com/rajkaria/worth-it/releases/latest/download/worth-it.zip). Don't unzip it.
2. In Claude, open **Settings → Capabilities** and turn on code execution and file creation.
3. Open **Customize → Skills**, choose **+**, then **Create skill → Upload a skill**, and pick the zip. Some accounts show this under **Plugins → Add** instead.
4. Turn the skill on.

**Paste the transcript instead of the link.** Claude's web sandbox usually can't reach YouTube. On YouTube, open the video's description, choose **Show transcript**, then copy it all. Paste it with the link and ask "is this worth it for me?" The times will still open the video.

Files in the web sandbox don't last between chats, so save your profile text somewhere and paste it in too. For memory and weekly digests, use an app on your computer, such as Claude Code.

On Team and Enterprise plans, an owner may have to allow skills first.
</details>

<details>
<summary><b>Codex</b></summary>

<br>

```bash
npx skills add rajkaria/worth-it -g -a codex
```

It goes into `~/.agents/skills/worth-it`. Restart Codex if the skill doesn't show up. You can also tell Codex: "Use $skill-installer to install the skill at github.com/rajkaria/worth-it, in skills/worth-it."
</details>

<details>
<summary><b>Cursor</b></summary>

<br>

```bash
npx skills add rajkaria/worth-it -g -a cursor
```

Open a new Agent chat and paste a link.
</details>

<details>
<summary><b>GitHub Copilot</b> (VS Code and command line)</summary>

<br>

```bash
npx skills add rajkaria/worth-it -g -a github-copilot
```

In VS Code, use Copilot Chat in **Agent** mode, so it can run the script.
</details>

<details>
<summary><b>Gemini CLI</b></summary>

<br>

```bash
gemini skills install https://github.com/rajkaria/worth-it.git --path skills/worth-it
```

Or use the shared installer: `npx skills add rajkaria/worth-it -g -a gemini-cli`
</details>

<details>
<summary><b>Windsurf and OpenCode</b></summary>

<br>

```bash
npx skills add rajkaria/worth-it -g -a windsurf
```

```bash
npx skills add rajkaria/worth-it -g -a opencode
```
</details>

<details>
<summary><b>ChatGPT, or any chat app without skills</b></summary>

<br>

If your ChatGPT account has a **Skills** page that accepts uploads, upload [worth-it.zip](https://github.com/rajkaria/worth-it/releases/latest/download/worth-it.zip) there.

If not, you can still use the method. Copy the text of [SKILL.md](skills/worth-it/SKILL.md) into a chat, add a few lines about what you're working on, and paste the transcript. The script can't check quotes this way, so check any you plan to repeat.
</details>

<details>
<summary><b>By hand, for anything else</b></summary>

<br>

```bash
git clone https://github.com/rajkaria/worth-it.git
```

Copy the `skills/worth-it` folder into your assistant's skills folder. Many assistants read `~/.agents/skills/`. Claude Code reads `~/.claude/skills/`.
</details>

### Optional: podcasts with no transcript

Many podcasts publish a transcript, or are on YouTube with captions. For the rest, Worth It can turn the audio into text on your own computer. It asks first, because it downloads a speech model of 0.5 to 1.6 GB.

| Mac | Windows | Linux |
|---|---|---|
| `brew install uv ffmpeg` | `winget install astral-sh.uv` | [Install uv](https://docs.astral.sh/uv/getting-started/installation/) |

## Things to ask

| You want to | Say |
|---|---|
| Decide whether to watch | "Is this worth it? *link*" |
| Get the learnings | "What's in this for me? *link*" |
| Get through a playlist | "Which of these should I watch? *playlist link*" |
| Keep up with a show | "Follow this channel", then "make my weekly digest" |
| Look back | "What have I learned about pricing?" |
| Dig in | "What did she say about hiring?" |
| Correct it | "Number 2 I already knew" |
| Skip the personal part | "Just summarise this" |

### Your profile

It's a short text file. The more specific it is, the better the briefs:

```markdown
## Working on now
- 6 paying clinics, all found through friends. Two have stopped logging in.
- Deciding this month: hire a first salesperson, or keep selling ourselves.

## Already know
- The usual advice about talking to users.

## Current beliefs
- Our churn is an onboarding problem, not a wrong-customer problem.
```

"I run a startup" gets you generic briefs. The lines above got the founder theirs.

## What it can read

| Source | Where the words come from |
|---|---|
| **YouTube** videos, Shorts and past streams | Captions |
| **Apple Podcasts, Spotify, RSS** | The show's transcript, the same episode on YouTube, or the audio |
| **Vimeo, TED** and many other sites | Captions or audio |
| **Your files** (`.mp3`, `.mp4`, `.vtt`, `.srt`, `.txt` and more) | The file |
| **Pasted text** | As pasted, with or without times |

It works in any language with captions, including Hindi. Quotes stay in the language spoken.

**What it can't do:** see things only shown on screen, read Spotify exclusives, or open private and members-only videos. Automatic captions sometimes get names and numbers wrong.

## How it works

```mermaid
flowchart LR
    A[Your link] --> B[Script gets<br>the transcript]
    P[Your profile] --> C
    B --> C[Your assistant<br>reads all of it]
    C --> D{Script checks every<br>quote and time}
    D -- not found --> C
    D -- all found --> E[Your brief]
    E --> F[(Your library of<br>past learnings)]
    F -.-> C
```

The assistant makes the judgements. The script checks the facts. [More on the design](docs/design.md).

## Your data

Your profile, transcripts and briefs stay in `~/.worth-it` on your computer. Worth It has no server and no tracking.

Your assistant does read your profile and the transcript, under its own privacy terms. The script contacts only the site you link to, Apple's podcast directory, YouTube and, for transcribing audio, the places the speech model and its packages are downloaded from.

| Setting | What it does |
|---|---|
| `WORTH_IT_HOME` | Keeps your library in another folder |
| `WORTH_IT_NOTES` | Also saves each brief as Markdown in this folder, such as an Obsidian vault |

Transcripts are for your own use. Please respect the rights of the people who made the video, and the terms of the site.

## When something goes wrong

| What you see | What to do |
|---|---|
| The assistant just summarises, or ignores the skill | Start a new chat, or say "use the worth-it skill" |
| "yt-dlp is not installed" | Do step 2 of the [quick start](#quick-start), then open a new terminal |
| "YouTube is limiting requests" | Wait a few minutes, or paste the transcript |
| "could not read that link" for a video that plays fine | Update yt-dlp: `brew upgrade yt-dlp`, `winget upgrade yt-dlp.yt-dlp` or `pipx upgrade yt-dlp` |
| "no written transcript" | Say yes to transcribing it, after installing the [optional tools](#optional-podcasts-with-no-transcript) |
| The briefs feel generic | Make your profile more specific: "update my Worth It profile" |

Still stuck? [Open an issue](https://github.com/rajkaria/worth-it/issues) with the link and the message you saw.

## Contributing

Bug reports, broken links and new sources are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). [MIT licensed](LICENSE).
