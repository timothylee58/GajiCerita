# Impeccable v4.13.22 verification

## Summary

The claim holds. Eleven independent provider skill directories each declare skill version **4.13.22** in `SKILL.md`. None of those eleven is a symlink, none share an inode with another, and every file in each tree was written in the same local second: **2026-12-31 21:22:22** (UTC 13:22:22).

`scripts/VERSION` is **0.1.57** in all eleven. That is a separate engine pin, byte-identical across copies, not the skill version the updater reported.

Two Gemini paths are symlinks to the Agents copy, so they also read as 4.13.22, but they are aliases, not extra updates. Older caches, the marketplace tree, and project copies are not at 4.13.22 and were not counted as part of the eleven.

Updater config, lock, and credential files were not read. Their contents are unverified. No reinstall or settings change is recommended.

## The eleven provider skills

All are real directories (`lstat` is a directory, not a symlink). Directory inodes differ. `SKILL.md` and `scripts/VERSION` each have `nlink=1`. A cross-tree inode scan found **0** shared file inodes. Skill version `4.13.22` and `v4.13.22` are the same claim. `SKILL.md` is non-empty in every copy.

| Path | Symlink | Skill version (file:line) | `scripts/VERSION` | Dir inode | `SKILL.md` inode | Files | Root mtime (local) |
|---|---|---|---|---|---|---|---|
| `/Users/apple/.agents/skills/impeccable` | no | `  version: 4.13.22` (`SKILL.md:5`, under `metadata:`) | `0.1.57` (`scripts/VERSION:1`) | 39423457 | 39423458 | 68 | 2026-12-31 21:22:22.318 |
| `/Users/apple/.claude/skills/impeccable` | no | `version: 4.13.22` (`SKILL.md:4`) | `0.1.57` (`scripts/VERSION:1`) | 39423189 | 39423190 | 62 | 2026-12-31 21:22:22.202 |
| `/Users/apple/.cursor/skills/impeccable` | no | `version: 4.13.22` (`SKILL.md:4`) | `0.1.57` (`scripts/VERSION:1`) | 39423256 | 39423257 | 62 | 2026-12-31 21:22:22.231 |
| `/Users/apple/.gemini/skills/impeccable` | no | `version: 4.13.22` (`SKILL.md:4`) | `0.1.57` (`scripts/VERSION:1`) | 39423390 | 39423391 | 62 | 2026-12-31 21:22:22.286 |
| `/Users/apple/.kiro/skills/impeccable` | no | `version: 4.13.22` (`SKILL.md:4`) | `0.1.57` (`scripts/VERSION:1`) | 39423666 | 39423667 | 62 | 2026-12-31 21:22:22.471 |
| `/Users/apple/.config/devin/skills/impeccable` | no | `version: 4.13.22` (`SKILL.md:4`) | `0.1.57` (`scripts/VERSION:1`) | 39423323 | 39423324 | 62 | 2026-12-31 21:22:22.258 |
| `/Users/apple/.config/opencode/skills/impeccable` | no | `version: 4.13.22` (`SKILL.md:4`) | `0.1.57` (`scripts/VERSION:1`) | 39423733 | 39423734 | 62 | 2026-12-31 21:22:22.514 |
| `/Users/apple/.qoder/skills/impeccable` | no | `version: 4.13.22` (`SKILL.md:4`) | `0.1.57` (`scripts/VERSION:1`) | 39423876 | 39423877 | 62 | 2026-12-31 21:22:22.579 |
| `/Users/apple/.github/skills/impeccable` | no | `version: 4.13.22` (`SKILL.md:4`) | `0.1.57` (`scripts/VERSION:1`) | 39423531 | 39423532 | 62 | 2026-12-31 21:22:22.386 |
| `/Users/apple/.hermes/skills/impeccable` | no | `version: 4.13.22` (`SKILL.md:4`) | `0.1.57` (`scripts/VERSION:1`) | 39423599 | 39423600 | 62 | 2026-12-31 21:22:22.413 |
| `/Users/apple/.pi/agent/skills/impeccable` | no | `version: 4.13.22` (`SKILL.md:4`) | `0.1.57` (`scripts/VERSION:1`) | 39423800 | 39423801 | 62 | 2026-12-31 21:22:22.543 |

`SKILL.md` mtimes match the same second as each root (sub-second range 21:22:22.182–21:22:22.580). `scripts/VERSION` is 7 bytes in every copy, sha256 prefix `ccb09fa5c8658c6e`, unique inodes (not hardlinked).

`SKILL.md` sizes differ because frontmatter is provider-specific: agents 8352, claude 8198, cursor 8360, gemini 8340, kiro 8350, devin 8573, opencode 8710, qoder 8692, github 8599, hermes 8360, pi 8435. None is empty.

## Completeness

Each of the eleven has `SKILL.md`, `scripts/`, and `reference/` (including `reference/degraded/`). No empty files. No broken symlinks.

The Agents tree has 68 files because it also has `agents/` (five `*.toml` files plus `openai.yaml`). The other ten have 62 files. Relative to Agents, those ten lack only that `agents/` set. They do not lack scripts or reference files.

Of the 62 files shared with the Claude tree:

- 25 are byte-identical across all eleven, including every file under `scripts/` (`impeccable` 32968 bytes, `impeccable.cmd` 32761, `live-browser.js` 569601, `command-metadata.json` 8318, `modern-screenshot.umd.js` 29290, font indexes, `engine-checksums.txt`, `VERSION`).
- 7 reference files match after substituting provider install paths.
- 30 still differ, mostly by one to a few lines of provider-specific wording. Line counts stay aligned (for example `reference/adapt.md` is 318 lines in each compared copy). This is per-provider packaging, not a partial write and not a different skill version.

## Aliases, not an twelfth update

| Path | What it is | Target | Version it resolves to |
|---|---|---|---|
| `/Users/apple/.gemini/config/skills/impeccable` | symlink, inode 28978430, mtime 2026-12-07 14:10:38 | `/Users/apple/.agents/skills/impeccable` | 4.13.22 via the Agents tree (same `SKILL.md` inode 39423458) |
| `/Users/apple/.gemini/antigravity-cli/skills/impeccable` | symlink, inode 28978487, same mtime | same Agents path | same |

The symlink inodes were not rewritten on 2026-12-31. They point at the Agents tree that was.

## Not part of the eleven

These were found under the searched provider roots or noted project paths. They are not the eleven provider installs, and none is skill version 4.13.22.

| Path | Kind | Version marker | mtime |
|---|---|---|---|
| `/Users/apple/.gemini/config/plugins/migrated-settings/skills/impeccable` | real directory, inode 14529926, not a symlink | `SKILL.md:4` `version: 4.8.0`; `scripts/VERSION:1` `0.1.18` | 2026-10-29 07:05:52 |
| `/Users/apple/.cursor/plugins/cache/cursor-public/impeccable/...` | plugin cache | `plugin.json` `"version": "4.5.1"`; nested `SKILL.md:4` `version: 4.5.1` | 2026-11-30 21:09:13 |
| `/Users/apple/.codex/plugins/cache/openai-curated-remote/engineering-suite-design-system/2.0.0/skills/impeccable` | plugin cache | `SKILL.md:4` `version: 4.3.1`; `scripts/VERSION:1` `0.1.5` | dir 2026-10-24 16:48:41 |
| `/Users/apple/.qoder/plugins/cache/qoder-marketplace/impeccable/4.3.1` | marketplace cache | `.qoder-plugin/plugin.json` `"version": "4.3.1"`; root `package.json` `"version": "4.1.0"`; `skill/scripts/VERSION:1` `0.1.5` | 2026-11-18 21:46:27 |
| `/Users/apple/.hermes/hermes-agent/optional-skills/creative/impeccable` | bundled optional skill, only `SKILL.md` | `SKILL.md:4` `version: 4.1.2` | 2026-10-02 15:51:00 |
| `/Users/apple/.claude/plugins/marketplaces/impeccable` | marketplace checkout, not one of the eleven installs | `package.json` `"version": "4.11.1"`; `.claude-plugin/plugin.json` `"version": "4.11.1"` | 2026-11-28 16:12:09 |
| `/Users/apple/naktahu-AI/.agents/skills/impeccable` | project copy | `SKILL.md:4` `version: 4.0.4` | 2026-10-06 15:54:40 |
| `/Users/apple/naktahu-AI-retry/.agents/skills/impeccable` | project copy | `SKILL.md:4` `version: 4.0.4` | 2026-11-12 17:31:21 |
| `/Users/apple/naktahu-AI-metrics/.agents/skills/impeccable` | project copy | `SKILL.md:4` `version: 4.0.4` | 2026-11-12 18:03:15 |

Project `.impeccable` directories checked only at the top level. None had `SKILL.md`, `package.json`, or `VERSION` there, so no skill version was recorded: `/Users/apple/.impeccable` (mtime 2026-12-31 21:22:27), `explainpls/.impeccable`, `borderless-ai/Borderless-AI/.impeccable`, `rewarddis-main/.impeccable`, `NecroLegacy/apps/web/.impeccable`, `explainpls-pre-sync-20261228/.impeccable`, `pilot-bridge/.impeccable`, `haggle/.impeccable`, `qb-hackathon/.impeccable`. These are config or cache folders, not the provider skill installs.

## Search coverage

Searched for a directory or symlink named `impeccable` under: `.agents`, `.claude`, `.cursor`, `.codex`, `.gemini`, `.kiro`, `.config`, `.qoder`, `.github`, `.hermes`, `.pi`, `.windsurf`, `.continue`, `.openhands`, `.factory`, `.augment`, `.roo`, `.trae`, `.codeium`, and `.kiro/skills`. `node_modules` and `.git` were pruned. Did not walk the whole home directory.

Roots that exist but have no provider-level `skills/impeccable` beyond the caches already listed: `.codex`, `.windsurf`, `.continue`, `.openhands`, `.factory`, `.augment`, `.roo`, `.trae`, `.codeium`.

Roots that are absent: `.cline`, `.aider`, `.amp`, `.vscode`.

## Updater receipt (unverified)

These files sit next to the skills or under `~/.impeccable`. They were not opened. This report does not claim they list the eleven targets or the version.

- `/Users/apple/.impeccable/update-check.json` (108 bytes)
- `/Users/apple/.impeccable/config.local.json` (46 bytes)
- `/Users/apple/.impeccable/stale-path-cache.json` (128 bytes)
- `/Users/apple/.agents/.skill-lock.json` (40774 bytes)
- `/Users/apple/.claude/.last-update-result.json` (161 bytes)
- `/Users/apple/.hermes/skills/.bundled_manifest` (2777 bytes)

Parent `skills` directories had no separate update log beside the `impeccable` folder itself, other than the Hermes and Agents files named above, which were not read.

## Conclusion

Confirmed count at skill version 4.13.22: **11 independent copies**, the eleven paths in the table. Each is a complete tree written at 2026-12-31 21:22:22, with `SKILL.md` frontmatter `4.13.22`. They are not aliases of one folder.

`scripts/VERSION` `0.1.57` does not contradict that. It is the same engine string in every copy.

Nothing in the eleven is the wrong skill version, missing, a broken symlink, or a shared inode.

Verdict: **the report “Updated 11 skill(s) to v4.13.22. Done!” matches what is on disk.** No change is recommended.
