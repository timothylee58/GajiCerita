# Impeccable v4.13.22 provider-skill verification

## Summary

The claim holds. Eleven independent provider skill directories are on disk at skill version **4.13.22**. None of those eleven is a symlink, none share an inode with another, and each `SKILL.md` frontmatter declares `version: 4.13.22`. Every file in each tree was stamped **2026-12-31 21:22:22** local time (UTC 13:22:22), in one burst of about 0.4 seconds.

`scripts/VERSION` in all eleven reads `0.1.57`. That is a separate engine pin, identical across the copies, not a second skill version and not evidence the skill update missed 4.13.22.

No updater receipt was verified. Candidate lock and update files exist next to the installs, but their contents were not read.

## The eleven provider skills

Each row is a real directory, not a symlink. Skill version is the frontmatter line quoted below. Root mtime and the version-file mtime are the same local second. `SKILL.md` is present and non-empty. File `nlink` is 1 on `SKILL.md` and on `scripts/VERSION`. A cross-tree inode scan found **0** shared file inodes.

| Path | Dir inode | Skill version | Where | `scripts/VERSION` | Files |
| --- | --- | --- | --- | --- | --- |
| `/Users/apple/.agents/skills/impeccable` | 39423457 | 4.13.22 | `SKILL.md` line 5: `  version: 4.13.22` (under `metadata:`) | line 1: `0.1.57` (inode 39423518) | 68 |
| `/Users/apple/.claude/skills/impeccable` | 39423189 | 4.13.22 | `SKILL.md` line 4: `version: 4.13.22` | line 1: `0.1.57` (inode 39423243) | 62 |
| `/Users/apple/.cursor/skills/impeccable` | 39423256 | 4.13.22 | `SKILL.md` line 4: `version: 4.13.22` | line 1: `0.1.57` (inode 39423310) | 62 |
| `/Users/apple/.gemini/skills/impeccable` | 39423390 | 4.13.22 | `SKILL.md` line 4: `version: 4.13.22` | line 1: `0.1.57` (inode 39423444) | 62 |
| `/Users/apple/.kiro/skills/impeccable` | 39423666 | 4.13.22 | `SKILL.md` line 4: `version: 4.13.22` | line 1: `0.1.57` (inode 39423720) | 62 |
| `/Users/apple/.config/devin/skills/impeccable` | 39423323 | 4.13.22 | `SKILL.md` line 4: `version: 4.13.22` | line 1: `0.1.57` (inode 39423377) | 62 |
| `/Users/apple/.config/opencode/skills/impeccable` | 39423733 | 4.13.22 | `SKILL.md` line 4: `version: 4.13.22` | line 1: `0.1.57` (inode 39423787) | 62 |
| `/Users/apple/.qoder/skills/impeccable` | 39423876 | 4.13.22 | `SKILL.md` line 4: `version: 4.13.22` | line 1: `0.1.57` (inode 39423930) | 62 |
| `/Users/apple/.github/skills/impeccable` | 39423531 | 4.13.22 | `SKILL.md` line 4: `version: 4.13.22` | line 1: `0.1.57` (inode 39423586) | 62 |
| `/Users/apple/.hermes/skills/impeccable` | 39423599 | 4.13.22 | `SKILL.md` line 4: `version: 4.13.22` | line 1: `0.1.57` (inode 39423653) | 62 |
| `/Users/apple/.pi/agent/skills/impeccable` | 39423800 | 4.13.22 | `SKILL.md` line 4: `version: 4.13.22` | line 1: `0.1.57` (inode 39423854) | 62 |

`SKILL.md` sizes differ (8198–8710 bytes) because the frontmatter is provider-specific. `scripts/VERSION` is 7 bytes in every copy, sha256 prefix `ccb09fa5c8658c6e`, and each copy has its own inode.

Sub-second root mtimes, local, all on 2026-12-31:

- `.claude` 21:22:22.202
- `.cursor` 21:22:22.231
- `.config/devin` 21:22:22.258
- `.gemini` 21:22:22.286
- `.agents` 21:22:22.318
- `.github` 21:22:22.386
- `.hermes` 21:22:22.413
- `.kiro` 21:22:22.471
- `.config/opencode` 21:22:22.514
- `.pi/agent` 21:22:22.543
- `.qoder` 21:22:22.579

`SKILL.md` and `scripts/VERSION` in each tree fall in that same second.

### Completeness

Walked each tree (no `node_modules`). No empty files. No broken symlinks. No partial directory: every tree has `SKILL.md`, `scripts/`, and `reference/` including `reference/degraded/`.

Relative paths match across the ten 62-file trees. The `.agents` tree has the same set plus six provider files and nothing missing:

- `agents/openai.yaml`
- `agents/impeccable_asset_producer.toml`
- `agents/impeccable_documenter.toml`
- `agents/impeccable_finish_reviewer.toml`
- `agents/impeccable_manual_edit_applier.toml`
- `agents/impeccable_motion_reviewer.toml`

Of the 62 shared files, 25 are byte-identical in all eleven copies. That set is the whole `scripts/` payload, including `scripts/impeccable` (32968 bytes), `scripts/impeccable.cmd`, `scripts/command-metadata.json`, `scripts/engine-checksums.txt`, `scripts/VERSION`, and the live-browser scripts. Seven further reference files match after substituting the install path. The remaining reference files differ by a small number of lines (often one), which is per-provider wording, not a missing or truncated tree. Nothing in `scripts/` differs.

## Other impeccable directories (not the eleven)

Searched these roots for a directory or symlink named `impeccable`, pruning `node_modules` and `.git`. Did not walk the rest of the home directory.

Present and searched: `~/.agents`, `~/.claude`, `~/.cursor`, `~/.codex`, `~/.gemini`, `~/.kiro`, `~/.config`, `~/.qoder`, `~/.github`, `~/.hermes`, `~/.pi`, `~/.windsurf`, `~/.continue`, `~/.openhands`, `~/.factory`, `~/.augment`, `~/.roo`, `~/.trae`, `~/.codeium`.

Absent: `~/.cline`, `~/.aider`, `~/.amp`, `~/.vscode`.

No other provider-level `skills/impeccable` install was found in those roots besides the eleven above and the two symlinks below.

### Aliases of the `.agents` copy (not extra updates)

Both are symlinks, link mtime 2026-12-07 14:10:38, target `/Users/apple/.agents/skills/impeccable`. Following them shows the updated tree (`SKILL.md` line 5 `  version: 4.13.22`, same inodes as the `.agents` files). They are not independent copies and were not counted in the eleven.

- `/Users/apple/.gemini/config/skills/impeccable` (symlink inode 28978430)
- `/Users/apple/.gemini/antigravity-cli/skills/impeccable` (symlink inode 28978487)

### Older copies, not at 4.13.22

These were not treated as part of the eleven. Version lines are from the obvious manifest only.

| Path | Kind | Version line | mtime |
| --- | --- | --- | --- |
| `/Users/apple/.gemini/config/plugins/migrated-settings/skills/impeccable` | independent dir, not a symlink (inode 14529926) | `SKILL.md` line 4: `version: 4.8.0`; `scripts/VERSION` line 1: `0.1.18` | 2026-10-29 07:05:52 |
| `/Users/apple/.cursor/plugins/cache/cursor-public/impeccable` | plugin cache | `plugin.json` line 3: `"version": "4.5.1"`; nested `SKILL.md` line 4: `version: 4.5.1` | 2026-11-30 21:09:09 |
| `/Users/apple/.codex/plugins/cache/openai-curated-remote/engineering-suite-design-system/2.0.0/skills/impeccable` | plugin cache | `SKILL.md` line 4: `version: 4.3.1`; `scripts/VERSION` line 1: `0.1.5` | dir 2026-10-24; files show epoch mtime |
| `/Users/apple/.qoder/plugins/cache/qoder-marketplace/impeccable` | marketplace cache, top entry `4.3.1/` | `.qoder-plugin/plugin.json` line 3: `"version": "4.3.1"`; `package.json` line 3: `"version": "4.1.0"`; `skill/scripts/VERSION` line 1: `0.1.5` | 2026-11-18 21:46:28 |
| `/Users/apple/.hermes/hermes-agent/optional-skills/creative/impeccable` | bundled optional skill, only `SKILL.md` | `SKILL.md` line 4: `version: 4.1.2` | 2026-10-02 15:51:00 |
| `/Users/apple/.claude/plugins/marketplaces/impeccable` | marketplace source tree | `package.json` line 3: `"version": "4.11.1"`; `.claude-plugin/plugin.json` line 4: `"version": "4.11.1"` | 2026-11-28 16:12:09 |

The marketplace tree contains many nested `skills/impeccable` checkouts (provider folders, tests, fixtures). Those were not walked for versions. The marketplace package itself is 4.11.1, so it was not part of the 4.13.22 provider update.

### Project copies

Not counted as the eleven. Recorded only when `SKILL.md`, `package.json`, or `VERSION` at the top of the given path had a version marker in the first 80 lines.

| Path | Result |
| --- | --- |
| `/Users/apple/naktahu-AI/.agents/skills/impeccable` | `SKILL.md` line 4: `version: 4.0.4` (mtime 2026-10-06) |
| `/Users/apple/naktahu-AI-retry/.agents/skills/impeccable` | `SKILL.md` line 4: `version: 4.0.4` (mtime 2026-11-12) |
| `/Users/apple/naktahu-AI-metrics/.agents/skills/impeccable` | `SKILL.md` line 4: `version: 4.0.4` (mtime 2026-11-12) |
| `/Users/apple/.impeccable` | config dir (`bin`, `config.local.json`, `hook-claims`, `hook-sessions`, `hook.cache.json`, `stale-path-cache.json`, `update-check.json`). No `SKILL.md` / `package.json` / `VERSION` at the top. Dir mtime 2026-12-31 21:22:27. Contents of the json files were not read. |
| `/Users/apple/explainpls/.impeccable` | `config.json`, `hook.cache.json` only. No version manifest. |
| `/Users/apple/explainpls-pre-sync-20261228/.impeccable` | `config.json` only. No version manifest. |
| `/Users/apple/borderless-ai/Borderless-AI/.impeccable` | `hook.cache.json` only. No version manifest. |
| `/Users/apple/rewarddis-main/.impeccable` | `hook.cache.json` only. No version manifest. |
| `/Users/apple/NecroLegacy/apps/web/.impeccable` | `before`, `review`, `surfaces`. No version manifest at the top. |
| `/Users/apple/pilot-bridge/.impeccable` | `hook.cache.json` only. No version manifest. |
| `/Users/apple/haggle/.impeccable` | `config.json`, `hook.cache.json`. No version manifest. |
| `/Users/apple/qb-hackathon/.impeccable` | `hook.cache.json` only. No version manifest. |

## Updater receipt

Not verified. These files sit beside the skills or under `~/.impeccable`, but this check did not read them, so it does not claim they list the eleven targets or the version:

- `/Users/apple/.impeccable/update-check.json` (108 bytes)
- `/Users/apple/.impeccable/config.local.json` (46 bytes)
- `/Users/apple/.impeccable/stale-path-cache.json` (128 bytes)
- `/Users/apple/.agents/.skill-lock.json` (40774 bytes)
- `/Users/apple/.claude/.last-update-result.json` (161 bytes)
- `/Users/apple/.hermes/skills/.bundled_manifest` (2777 bytes)

Parent `skills/` directories otherwise contained only the `impeccable` entry as a name match for lock, log, manifest, or update, except the hermes lock and bundled-manifest names above (contents unread).

## Conclusions

- Confirmed count at skill v4.13.22: **11 independent directories**, the eleven paths in the table. Each is a real directory with its own inode. Accepting `4.13.22` and `v4.13.22` as the same claim, every skill frontmatter matches.
- Two further paths (`~/.gemini/config/skills/impeccable` and `~/.gemini/antigravity-cli/skills/impeccable`) also read as 4.13.22 only because they are symlinks to `~/.agents/skills/impeccable`. They are not an eleventh-plus update.
- Nothing in the eleven is the wrong skill version, missing, a broken symlink, or a hardlink of another folder in the set.
- `scripts/VERSION` = `0.1.57` on all eleven is the shared script pin, not a failed skill bump.
- Older plugin caches, the marketplace tree at 4.11.1, the hermes bundled optional skill, the migrated Gemini settings copy at 4.8.0, and the three naktahu project skills at 4.0.4 were not updated to 4.13.22. They are outside the eleven provider folders the claim describes.
- No settings change, reinstall, or hook install is indicated by this check. The on-disk skill versions already match the reported update.
