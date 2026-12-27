---
name: release-addon
description: Orchestrate validation, version preparation, and publication of a new TaskList NVDA add-on release. Use when asked to release, publish, ship, tag, or create a GitHub release for a new add-on version.
argument-hint: "[version]"
---

# TaskList Release

Use this skill to take a TaskList version from local validation through the branch CI and the GitHub Release. Work only in the current repository and do not assume a release version or branch.

## Safety and stop conditions

- Never run a state-changing `git commit`, `git push`, tag creation/deletion, or `gh release` operation until you have presented a concise summary of the exact operation, target, affected files/version, and consequences, and received the user's explicit confirmation. A confirmation only covers the exact actions stated in that request; it does not authorize later release steps.
- Read-only inspection does not require user confirmation. This includes commands such as `git status`, `git show`, `git tag -l`, `git ls-remote`, and `gh release view`, as well as read-only GitHub Actions extension queries. Use the GitHub Actions extension tools in VS Code to inspect workflow runs and logs; do not use `gh run` for workflow monitoring.
- If any local validation or GitHub Actions workflow fails, stop forward progress immediately and show the failing command/run, relevant diagnostic output, and likely cause. Do not skip the failed gate or continue toward publication until it passes.
- Never force-push, overwrite/delete an existing tag, or create a GitHub Release manually to bypass the configured workflow.
- Do not stage unrelated existing work. Do not discard or overwrite user changes. Before removing a generated `.nvda-addon`, establish that this run created it and that it is untracked; preserve any package that existed before the build.

## Error recovery and questions

- Treat failures as blockers to resolve, not reasons to abandon the release. Diagnose the specific cause, make the smallest safe correction within the release scope, and rerun the failed check. After a code, version, documentation, build, or dependency correction, rerun the relevant local validations; continue the release only when they pass. Repeat this diagnose-fix-validate loop until the current gate succeeds.
- For a branch workflow failure, inspect its failed logs, correct the source, rerun local validation, and prepare a new commit. Present the changed files, commit, and push consequences and get explicit confirmation again before committing or pushing; then wait for the new CI run to succeed.
- For a tag workflow or publication failure, inspect the run logs first. If evidence points to a transient GitHub runner/service failure and the tagged source is correct, present the exact run and consequences and get explicit confirmation before using an available rerun action in the GitHub Actions extension; verify the rerun. If no rerun action is available, ask the user to rerun it through the extension UI and verify its result. If the tagged source or release metadata must change, never move or overwrite the pushed tag: prepare a corrected release at the next unused, higher version/tag and repeat the normal validation, commit, branch-CI, tag, and publication gates. Preserve the failed tag and clearly report that it did not publish successfully.
- If a failure depends on missing credentials, permissions, a secret, a release-version choice, or another decision only the user can make, diagnose it and use the Copilot Chat question tool (`ask_user`) with a focused structured question and suggested choices (include a recommended option when reasonable). Do not ask questions as plain chat text. Wait for the answer, then resume at the blocked step; do not request credentials or secrets in chat.
- If repeated attempts show the problem cannot be safely corrected with available information or access, explain what remains blocked and ask for the specific decision or access needed. Never claim success while any required gate or release asset is unverified.

## Repository conventions observed

Recheck these facts against the repository before each release in case its configuration changed:

- Tags use a `v` prefix (`vX.Y.Z`). The latest tag observed while this skill was created was `v1.4.0`.
- The package version is `addon_version` in `buildVars.py`. It was `1.4.0` when this skill was created.
- Release notes live in `changelog.md`; user documentation includes `readme.md` and `addon/doc/pt_BR/readme.md` (with generated `readme.html` under the locale documentation).
- `.github/workflows/build_addon.yml` runs on pushes to `main` and `master`, and on all tags. Its tag-only `upload_release` job publishes the built add-on and changelog through `softprops/action-gh-release`.
- `.github/workflows/tests.yml` runs on pushes to `master` and pull requests; it does not run on a push to `main`. The build workflow runs on both `main` and `master`.
- The workflow uses `uv run prek run --all-files`, `uv run scons`, and `uv run scons pot`. Project tests are documented as `uv run python -m unittest discover -s tests -v`.
- Use the GitHub Actions extension tools in VS Code for workflow status: list runs with `actions_list` (`list_workflow_runs`), fetch a run with `actions_get` (`get_workflow_run`), list jobs with `actions_list` (`list_workflow_jobs`), and retrieve failed-job logs with `get_job_logs`. Filter returned runs by the exact commit SHA or tag because the list operation may not support a head-SHA filter.

## 1. Check local prerequisites and working tree

1. Inspect the repository's current tag pattern and latest version with `git tag -l`, then identify the greatest stable semantic version; do not assume the highest-sorting string is the latest version.
2. Check terminal tools and GitHub access: `git --version`, `python --version`, `scons --version`, `ruff --version`, and `uv --version`; confirm the GitHub Actions extension tools are available and authenticated for this repository. If Python, SCons, or Ruff is not globally available, check the repository's `uv run` environment (`uv run python --version`, `uv run scons --version`, or `uv run ruff --version`). If a required tool or GitHub access is unavailable, use the question procedure above to explain the blocker and offer safe next steps; do not handle credentials or silently bypass a required check.
3. Record `git branch --show-current`, `git status --short`, and `git status`. Confirm the working branch and identify unrelated, staged, unstaged, and untracked files. Do not switch branches or stage anything automatically.
4. Run local validation from the repository root, stopping on the first failure:

   ```powershell
   uv run ruff check .
   uv run python -m unittest discover -s tests -v
   ```

   If a command fails, report its output, follow the error-recovery loop, and repeat the validation until it passes. Do not prepare a commit or tag while a check is failing.

## 2. Audit version, release notes, documentation, and build

1. Read `addon_version` and `addon_changelog` in `buildVars.py`; inspect the latest stable tag and the current `changelog.md`, `readme.md`, and files under `addon/doc/`.
2. The release version must be a valid stable `X.Y.Z` greater than the latest stable tag. Use the repository's `vX.Y.Z` tag form. If the user did not specify a version, recommend a version based on the changes and ask them to confirm it before editing version or release-note files. Never silently reuse a version or infer a release version when changes do not make the appropriate bump clear.
3. Verify that `buildVars.py`, the new dated/versioned section in `changelog.md`, and all version references and user-facing release notes in `readme.md` and `addon/doc/` agree. Move the relevant entries from an in-development section into the new release section. Keep translations and generated documentation consistent with existing project conventions. If updates are required, make only the release-related edits and preserve existing user changes.
4. Before building, record the exact `.nvda-addon` files already present in the repository root and whether they are tracked. Run:

   ```powershell
   uv run scons
   ```

   If the build fails, report the diagnostics, correct the cause, and repeat the build until it succeeds. Then verify that the expected versioned `.nvda-addon` was produced. Remove only a package newly generated by this build if it is untracked and did not exist beforehand; preserve existing or tracked packages. Report any package that could not safely be removed.
5. After release-file edits, rerun both local validations from step 1. If either fails, correct the cause and repeat both validations before continuing.

## 3. Review, commit, and push the branch

1. Review `git status --short` and the diffs of all intended release changes. Confirm no generated artifact or unrelated user file will be included. If there are no intended changes, skip commit/push and proceed to branch CI for the current intended commit.
2. Propose a commit message consistent with recent repository history. Present the exact files, concise diff summary, commit message, current branch, and commands (`git add <explicit paths>`, `git commit -m "<message>"`, and `git push origin <branch>`). Explain that pushing triggers the branch workflows.
3. Ask for explicit confirmation covering those exact operations. Only after confirmation, stage only the listed paths, commit, then push to `origin <branch>`. If a commit or push fails, show the diagnostics, correct the cause, and request confirmation again if another commit or push is needed. If the user declines, do not run any of them.
4. Verify the pushed commit SHA and confirm it is the intended release commit before checking CI.

## 4. Validate branch CI

1. Use the GitHub Actions extension in VS Code to list workflow runs for the repository (`actions_list` with `list_workflow_runs`). Identify the run(s) whose head SHA exactly matches the pushed commit. For a push to `main`, expect `build addon`; `Tests` is configured for pushes to `master` and pull requests only.
2. Monitor every applicable run by refreshing its details with `actions_get` (`get_workflow_run`) until it is completed. Do not start tag creation until all applicable branch runs have succeeded. If no run appears, verify extension access, workflow triggers, and the commit SHA; resolve the cause or ask the user with suggested choices if access or a decision is needed. Do not assume success.
3. On failure, use `actions_list` (`list_workflow_jobs`) and `get_job_logs` to inspect the failed job and diagnostic, correct the source or configuration, rerun local validations, then commit/push with fresh confirmation and monitor the new applicable workflow run. Repeat until branch CI succeeds; do not create or push a tag while it fails.

## 5. Confirm and create the annotated tag

1. Determine the intended tag as `v<addon_version>`. Check the local tag list with `git tag -l` and check the remote without mutation using `git ls-remote --exit-code origin refs/tags/<tag>`.
2. If the tag exists locally or remotely, never replace, move, or delete it. Select the next unused higher version/tag, update the version and release notes, and repeat the audit and validation steps. If choosing the next version is ambiguous, ask the user with suggested options. If the remote query fails for a reason other than “tag not found,” diagnose and resolve the access/network issue or ask the user; do not assume the tag is absent.
3. Verify the branch is clean for the release, the tag version matches `buildVars.py`, and the tested/pushed commit is the commit the tag should identify.
4. Present the proposed tag, commit SHA, version, and exact annotated-tag command:

   ```powershell
   git tag -a <tag> -m "Release <tag>"
   ```

   Ask for explicit confirmation to create this local tag. Create it only after confirmation, then verify the local tag points to the intended commit. This confirmation does not authorize pushing the tag.

## 6. Confirm tag push and verify publication

1. Explain that pushing the tag triggers `.github/workflows/build_addon.yml`, whose `upload_release` job creates and publishes the GitHub Release. Present the exact tag and commit and `git push origin <tag>`. Ask for explicit confirmation for the tag push; after it is confirmed, perform the read-only workflow and release checks without asking for additional approval.
2. Push only the confirmed tag:

   ```powershell
   git push origin <tag>
   ```

   If the push fails, diagnose the network or permission error and check the remote tag state with `git ls-remote`. If the tag was not pushed, resolve the issue or ask the user for needed access, then request explicit confirmation again before retrying. If the remote tag exists, verify it points to the intended commit and continue monitoring that run; never push over or move an existing remote tag.

3. Use the GitHub Actions extension in VS Code to list runs and identify the run triggered by the exact tag. Refresh its details with `actions_get` (`get_workflow_run`) until it is completed. If it fails, inspect jobs and logs with `actions_list` (`list_workflow_jobs`) and `get_job_logs`, then diagnose the failure. If a transient service/runner failure requires rerunning, use an available rerun action only after explicit user confirmation; if none is available, ask the user to rerun it through the extension UI and verify the result. For a source or metadata defect, fix it in the next unused higher version/tag and repeat the complete release gates; never move or overwrite the already-pushed tag. If the failure requires GitHub permissions or user decisions, use `ask_user` with suggested choices. Do not create a release manually.
4. After the workflow succeeds, verify the published release using the read-only command:

   ```powershell
   gh release view <tag>
   ```

   Confirm that the release and expected `.nvda-addon` asset are present. If not, inspect the relevant workflow/logs, diagnose the cause, and follow the tag-failure recovery loop. Do not create or edit the release manually.

## Completion report

Report the released version and tag, commit SHA and branch, exact local validation results, applicable branch and tag workflow results, and the GitHub Release URL and package asset. Clearly call out any check that could not be run. Do not report the release as complete unless the tag workflow succeeded and the published release asset was verified.
