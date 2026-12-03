# Git Rules

- Applies to everyone who changes this repo: team members and AI coding assistants.
- Covers Git only. For scope, architecture and contracts, see [CLAUDE.md](../CLAUDE.md).
- Status: **proposed** until the team agrees on it.

## 1. Golden rules

1. Never commit directly to `main`. Work on a branch and open a Pull Request (PR).
2. Never force push to `main`.
3. Never commit secrets, camera images or robot data (§9).
4. Never rewrite history that someone else may have pulled.
5. Update `CHANGELOG.md` in the same PR as the change it describes.

## 2. Setup (once per machine)

```bash
git clone https://github.com/hoangducanh2005/JetRacer_Patroller.git
cd JetRacer_Patroller

git config user.name "Your Name"
git config user.email "you@example.com"
git config pull.ff only          # pull never creates a surprise merge commit
git config fetch.prune true      # drop references to deleted remote branches
```

Line endings:

- Windows: `git config --global core.autocrlf true`
- Linux and the Jetson Nano: `git config --global core.autocrlf input`
- Get code onto the robot with `git clone` / `git pull`. Files copied straight from a Windows working folder can keep CRLF and break scripts.

## 3. Branches

| Prefix | Use for | Example |
|---|---|---|
| `feat/` | New functionality | `feat/robot-waypoint-patrol` |
| `fix/` | Bug fix | `fix/ai-server-timeout` |
| `docs/` | Docs only | `docs/git-rules` |
| `exp/` | Pipeline experiments | `exp/e2-roi-projection` |
| `refactor/` | No behaviour change | `refactor/robot-bridge` |
| `chore/` | Tooling, config, dependencies | `chore/add-gitignore` |

- Lowercase, words joined with `-`.
- One branch per task. Keep it short-lived.
- Always branch from an up-to-date `main`.

## 4. Commits

Format: `<type>(<scope>): <summary>`

- **type:** `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`
- **scope:** `robot`, `ai_server`, `backend`, `frontend`, `docs`, `repo`
- **summary:** English, imperative, no final period, about 72 characters at most

```text
feat(robot): publish camera static transform
fix(ai_server): return unknown when the model times out
docs(docs): add occupancy error codes
```

- One commit does one thing.
- Add a body when the reason isn't obvious: `git commit` (opens the editor).
- Breaking contract change: add `!`, e.g. `feat(robot)!: rename slot field`.

## 5. Daily workflow

```bash
# 1. Start from the latest main
git switch main
git pull

# 2. Create a branch
git switch -c feat/robot-waypoint-patrol

# 3. Work, then review what changed
git status
git diff

# 4. Stage only what belongs in this commit
git add <file>            # or: git add -p
git diff --staged

# 5. Commit
git commit -m "feat(robot): add waypoint loader"

# 6. Push
git push -u origin HEAD   # later pushes: git push
```

Then open a PR (§7). After it is merged:

```bash
git switch main
git pull
git branch -d feat/robot-waypoint-patrol
```

- After a **squash merge**, `-d` reports "not fully merged". Check that the PR is merged, then use `git branch -D <branch>`.

## 6. Keeping a branch up to date, and conflicts

**Branch only you use** (rebase):

```bash
git fetch origin
git rebase origin/main
git push --force-with-lease
```

**Shared branch** (merge, no history rewrite):

```bash
git fetch origin
git merge origin/main
git push
```

Resolving a conflict:

1. `git status` lists the conflicted files.
2. Edit each file and remove `<<<<<<<`, `=======`, `>>>>>>>`.
3. `git add <file>`
4. `git rebase --continue` (rebase) or `git commit` (merge).
5. To give up: `git rebase --abort` or `git merge --abort`.

- During a rebase, `--ours` means the branch you are rebasing **onto**, and `--theirs` means **your** commit.
- `CHANGELOG.md`: keep both entries, newest first.
- `docs/API-CONTRACTS.md`, `docs/DATA-SCHEMA.md`: field names are canonical. Agree with the other author before picking a side.

## 7. Pull Requests

- Title uses the commit format (§4).
- Description says **what** changed, **why**, and **how it was tested**.
- At least 1 approval from someone other than the author.
- Merge with **Squash and merge**, then delete the branch.

Checklist:

- [ ] Rebased or merged with the latest `main`
- [ ] `CHANGELOG.md` updated
- [ ] Contract change: `API-CONTRACTS.md` / `DATA-SCHEMA.md` and all matching code in the same PR
- [ ] No secrets, images, robot data or build output in the diff
- [ ] Tests and lint pass, where the component has them (see `CLAUDE.md`, Commands)

With GitHub CLI (optional):

```bash
gh pr create --base main --fill
gh pr status
gh pr checkout <number>
```

## 8. Command reference

Risk levels:

- ✅ **Safe:** only reads, or only adds
- ⚠️ **Careful:** changes your branch or working files
- ⛔ **Destructive:** can lose work for good, or affect other people

### Inspect

| Command | Does | Risk |
|---|---|---|
| `git status` | Current state | ✅ |
| `git diff` / `git diff --staged` | Unstaged / staged changes | ✅ |
| `git log --oneline --graph --all` | History of all branches | ✅ |
| `git log -p <file>` | History of one file | ✅ |
| `git show <commit>` | One commit | ✅ |
| `git blame <file>` | Who last changed each line | ✅ |

### Branch, stage, sync

| Command | Does | Risk |
|---|---|---|
| `git branch -a` | List branches | ✅ |
| `git switch <branch>` / `git switch -c <new>` | Change / create branch | ✅ |
| `git add <file>` / `git add -p` | Stage a file / selected hunks | ✅ |
| `git commit` | Record staged changes | ✅ |
| `git fetch origin` | Download without changing your files | ✅ |
| `git pull` | Fetch and fast-forward | ✅ |
| `git push` | Upload your branch | ✅ |
| `git merge <branch>` | Merge into current branch | ⚠️ |
| `git rebase <branch>` | Replay your commits on another base | ⚠️ |
| `git cherry-pick <commit>` | Copy one commit here | ⚠️ |

### Set work aside

| Command | Does | Risk |
|---|---|---|
| `git stash push -u -m "note"` | Save changes, including new files | ✅ |
| `git stash list` | List stashes | ✅ |
| `git stash pop` | Restore and remove the latest stash | ⚠️ |
| `git stash drop` | Delete a stash | ⛔ |

### Undo

| I want to… | Command | Risk |
|---|---|---|
| Unstage a file | `git restore --staged <file>` | ✅ |
| Discard uncommitted edits in a file | `git restore <file>` | ⛔ |
| Fix the last commit (not pushed) | `git commit --amend` | ⚠️ |
| Remove the last commit, keep changes (not pushed) | `git reset --soft HEAD~1` | ⚠️ |
| Undo a commit already pushed | `git revert <commit>` | ✅ |
| Find a "lost" commit | `git reflog`, then `git switch -c rescue <commit>` | ✅ |
| Throw away commits and edits | `git reset --hard <commit>` | ⛔ |
| Delete untracked files | preview `git clean -nd`, then `git clean -fd` | ⛔ |
| Delete an unmerged branch | `git branch -D <branch>` | ⛔ |
| Overwrite your remote branch | `git push --force-with-lease` | ⛔ |

Before any ⛔ command: run `git status`, and save what you may need with `git stash push -u` or a backup branch (`git branch backup/<name>`). Uncommitted work that is discarded can't be recovered with `reflog`.

### Files

| Command | Does | Risk |
|---|---|---|
| `git mv <old> <new>` | Rename or move a tracked file | ⚠️ |
| `git rm <file>` | Delete a tracked file | ⚠️ |
| `git rm --cached <file>` | Stop tracking, keep the local file | ⚠️ |
| `git check-ignore -v <file>` | Show which rule ignores a file | ✅ |

### Tags (releases)

```bash
git tag -a v0.1.0 -m "v0.1.0: docs baseline"
git push origin v0.1.0
```

- Versions match `CHANGELOG.md`.
- Never move or reuse a pushed tag.

## 9. Never commit

| What | Examples |
|---|---|
| Secrets | `.env`, API keys, tokens, passwords, SSH private keys |
| Camera data | captures, photos, videos from the office |
| Robot data | anything from `~/patroller_data/`: maps, `waypoints.yaml`, observation logs |
| Large binaries | model weights, `*.bag` (GitHub rejects files over 100 MB) |
| Generated files | `build/`, `devel/`, `__pycache__/`, `*.pyc`, `node_modules/`, `dist/` |
| Personal settings | `.claude/settings.local.json`, editor settings |

- Config under `robot/patroller_bringup/config/*.yaml` **is** committed (DATA-SCHEMA §4).
- `.gitignore` covers most of these, but not photos or videos, so still check `git status` before every `git add`.

If a secret was pushed:

1. **Revoke or rotate it immediately.** Deleting the file doesn't remove it from history.
2. Tell the team.
3. Agree together before cleaning history.

## 10. Rules for AI coding assistants

| May do without asking | Must ask first | Never |
|---|---|---|
| `status`, `diff`, `log`, `show`, `blame`, `fetch` | `commit`, `push`, opening a PR | Force push to `main` |
| Edit files within the task | `merge`, `rebase`, `cherry-pick`, `stash pop` | Skip hooks (`--no-verify`) |
| | Deleting or moving files, creating or deleting branches and tags | Commit anything in §9 |
| | Any ⛔ command | Rewrite shared history |
| | | Merge a PR |

- Run `git status` first. Don't overwrite or revert changes you didn't make.
- Stage files by name, not `git add .` or `git add -A`.
- Report failures with the actual output.

## 11. Common problems

| Problem | Fix |
|---|---|
| `push` rejected (non-fast-forward) | `git fetch`, then update the branch (§6). Don't use plain `--force`. |
| `pull` says "Not possible to fast-forward" | Local and remote diverged. On your own branch: `git pull --rebase`. |
| Committed on `main` by mistake (not pushed) | `git branch feat/<name>`, then with a clean `git status`: `git reset --hard origin/main`, `git switch feat/<name>` |
| "detached HEAD" | `git switch -c <new-branch>` to keep the work |
| A file is tracked but should be ignored | Add it to `.gitignore`, then `git rm --cached <file>` |
