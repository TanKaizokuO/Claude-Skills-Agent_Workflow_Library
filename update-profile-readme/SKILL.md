---
name: update-profile-readme
description: Update the TanKaizokuO GitHub profile repo (README featured projects, the stack badges, the live-demo and proof links) and suggest new updates from recent GitHub activity, stack drift, and stale or broken bits. Use for "update my profile README", "update TanKaizokuO", "what should I add to my GitHub profile", or /update-profile-readme.
---

Keep the GitHub profile repo `TanKaizokuO/TanKaizokuO` current. The skill suggests changes, you pick which ones to keep, and then it applies and pushes them. Typing `/update-profile-readme` authorizes the commit and push to `main` **only for the changes the user picks** in step 3.

Text after `/update-profile-readme`: `$ARGUMENTS`. A concrete request ("add daypane", "drop Go from languages") skips the menu: apply it in step 4, though the step 2 report is still shown for context.

## Repo facts

- Local clone: `~/Code/archive/TanKaizokuO`. If it's missing, `gh repo clone TanKaizokuO/TanKaizokuO` it there.
- The repo is **README.md plus its own SVG and PNG assets** — nothing else. There is no generator, no `profile.json`, no workflow. Do not add a generated profile card or a workflow that builds one.
- README structure, in order:
  - `<h1>` with a `<picture>` of `grand-line.svg` / `grand-line-light.svg`, then the `tagline.svg` pair, a one-line thesis, and three `img.shields.io` link badges.
  - One blockquote per role — `> **Title · Org**<br />` then `> <sub>one detail line</sub>`. Newest role first.
  - `### Engineering Log` — three projects, each `#### <kbd>Tag</kbd> &nbsp; [Name](repo-url)` (optionally `&nbsp; <kbd><a href="…">Live demo</a></kbd>`), a paragraph of mechanism, then a one-line proof wrapped in `<kbd>`, usually linking the file that backs the number.
  - A centered `<picture>` screenshot with a `<sub>` caption.
  - `### My Arsenal` — three `<p>` groups labelled `<sub><code>BUILD</code></sub>`, `AGENTS`, `RUN`, each a row of `img.shields.io` badges in `#15323f` with `logoColor=d9b779`.
  - `### More work` — three `**[name](url)**` entries with a `<kbd>` fact pill and two sentences, then an `Also:` line of plain links.
  - Every `###` section is followed by a `wave.svg` / `wave-light.svg` rule.
- Design tokens, taken from the repo's own SVGs: pill `#15323f`, gold `#d9b779` (light `#775821`), wave `#36646a` / `#a3bdb2`, mono `ui-monospace, Consolas, 'Liberation Mono', monospace`.
- GitHub strips `id` from a raw `<h3>`, so section headings must stay markdown `###` for the `#engineering-log` anchor to work. `<kbd><a href>` survives GitHub's sanitiser; `style=` and `<style>` do not.
- simple-icons has no `linkedin` or `amazonwebservices` icon any more (both 404 on cdn.simpleicons.org) — those badges are deliberately text-only.
- Never commit stray files such as `activity.txt` or `development.log`. Backdated contribution-filler commits are not wanted either: if any show up, stop and ask.

## 1. Sync

```bash
cd ~/Code/archive/TanKaizokuO && git fetch --prune && git status -sb
```

- If the clone is clean and only behind, run `git pull --rebase`.
- If it's ahead or dirty, show `git log --oneline origin/main..HEAD` and `git status --short`, then ask whether to keep or discard those changes. Never reset without asking. Before any reset, back up to `backup/<date>`.

## 2. Scan and report

```bash
python3 ~/.claude/skills/update-profile-readme/scan.py ~/Code/archive/TanKaizokuO --days 60
```

The script is read-only and prints JSON (`--no-links` skips the HTTP checks when you only want repo data). Turn it into a short numbered list of suggestions, grouped as follows. Only list items that are real findings.

**New or active repos**
- Each `candidates` entry is a possible addition. Before you suggest one, read its README (`gh api repos/<repo>/readme --jq .content | base64 -d | head -60`) and draft the copy in the existing style: name the concrete mechanism, use no hype, and give it a `<kbd>` proof line only if a real number or artefact backs it. Skip dotfiles, configs, forks, skill and agent-config repos (such as `claude-skills`), course homework, and repos with an empty README, unless the user asks for them.
- A `linked` entry with `days_since_push` > 120, `archived`, `exists: false` or a `renamed_to` should be suggested for swapping out or fixing its link. The `section` field says whether it sits in the Engineering Log (keep 3) or More work (keep 3 plus the `Also:` line), so pair each swap-out with a candidate for the same section.
- If a linked repo's `description` or `homepage` contradicts what the README says about it, offer to sync them in whichever direction is better.

**Tech stack drift**
- `stack.used_but_not_listed` are languages to consider adding to the badge rows. `stack.listed_but_unused_recently` are language badges to *consider* removing — say that "unused in the last 60 days" doesn't mean the user no longer knows the language, and don't push hard for removal. Tool and framework badges (Docker, AWS, RAG) never appear in GitHub's language stats and are not flagged.
- Check the BUILD / AGENTS / RUN rows against the candidates' READMEs, dependency files, and topics, for frameworks that show up repeatedly but aren't listed.

**Broken or stale**
- `links_not_ok` lists every README URL that didn't answer 200; diagnose each one. `assets.referenced_but_missing` means the README points at a file the repo lacks (the README will render a broken image); `assets.present_but_unreferenced` means a committed SVG or PNG nothing uses — offer to delete it.
- Check the roles blockquotes and the badge row: titles, organisations, the LinkedIn handle and the contact email still right?

End the report with "Nothing else found" if the list is short. Don't pad it.

## 3. Pick

Use `AskUserQuestion` with `multiSelect: true` and up to 4 options per question. Batch them by group, and show each proposed README line in the option description. The user can type edits through "Other". Apply nothing they didn't pick.

## 4. Apply

- Edit `README.md`. Touch an SVG only if the user asks; keep the design tokens above.
- Verify the result renders the way GitHub will render it, rather than trusting the markup:

```bash
jq -Rs '{text:.,mode:"gfm",context:"TanKaizokuO/TanKaizokuO"}' README.md > /tmp/md.json
gh api --method POST /markdown --input /tmp/md.json > /tmp/readme.html
```

  Then grep `/tmp/readme.html` for the element you added — that is how you catch a tag GitHub's sanitiser dropped. For a visual check, wrap the HTML in `github-markdown-css@5` and screenshot it headless at `#0d1117` (dark) and `#ffffff` (light).
- Show `git diff`.

## 5. Commit and push

```bash
git add README.md   # plus any asset the user asked to change
git commit -m "docs: <what changed>"   # e.g. "docs: feature daypane, drop MCP_2"
git push
```

Only use `git push`. Never force-push.

## Done when

The picked changes are on `origin/main`, the rendered HTML contains what you added, and the user has a 3–5 line summary: what changed and what was suggested but skipped.
