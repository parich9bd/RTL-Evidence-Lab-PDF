# Phase 11.7f-2: CI implementation

The [workflow](../.github/workflows/ci.yml) runs a clean Python 3.13 and Node 24 install, `pip check`, backend regressions, frontend lint and typecheck, the webpack build and the complete Playwright suite with its lock-matched Chromium headless shell. The E2E launcher checks port availability and deletes its private run directory on success; a subsequent diagnostic reports directory, port and matching server-process state even after a test failure. Failure retains synthetic test data on the ephemeral runner. No artifacts or caches are uploaded. Skips, failures, timeouts and cleanup must be read from the actual run; this file does not claim a CI pass.

The repository was reported public by GitHub's repository API. [GitHub's billing documentation](https://docs.github.com/en/billing/concepts/product-billing/github-actions) says standard GitHub-hosted runners in public repositories are free; this workflow selects `ubuntu-24.04`, not a larger runner. Repository Actions permissions and policy could not be inspected with the available read-only connection; the local `gh` login reported an invalid token. The workflow therefore uses a pull request **targeting** `feature/production-workspace`, rather than a push trigger. Pushing this file alone does not start it. The action revisions were checked against the official GitHub repositories' tag references; they remain pinned to full commit IDs. No deployment or hosted mode is enabled. The [release blockers](phase117f-ci-checkpoint.md#release-blockers) remain open.

## Owner: enable and inspect a run

1. In GitHub, open **Settings → Actions → General** for this public repository. Confirm Actions and standard GitHub-hosted runners are enabled and policy permits the pinned official checkout, setup-python and setup-node actions. Confirm the repository is still public and check applicable billing/usage policy before starting. Do not select a paid or larger runner. If policy does not permit the workflow, resolve that first.
2. The workflow listens for a pull request whose **base** is `feature/production-workspace`. In a separate clean clone, create a branch from the pushed feature branch, make an empty commit, push it, and open a draft PR into `feature/production-workspace` (not `main`). This triggers CI without merging or deploying:

   ```sh
   gh auth login
   git clone --branch feature/production-workspace https://github.com/parich9bd/RTL-Evidence-Lab-PDF.git rtl-ci-check
   cd rtl-ci-check
   git switch -c ci/verify-phase117f2
   git commit --allow-empty -m 'ci: trigger verification'
   git push -u origin ci/verify-phase117f2
   gh pr create --draft --base feature/production-workspace --head ci/verify-phase117f2 --title 'ci: verify phase 11.7f-2' --body 'Run the synthetic CI checks; do not merge.'
   ```

3. Open the PR's **Checks** tab or **Actions → CI verification**. Record the actual run URL, event, head and tested merge SHA, runner image, each step's conclusion, pytest and Playwright counts and skip reasons. Inspect **Inspect E2E cleanup** for zero remaining run directories and server processes and both ports free. The harness must itself report removal on success. A failed or skipped diagnostic, retained directory, timeout or unavailable port is not a cleanup pass. Do not publish logs or artifacts containing sensitive material. Close the draft PR after review without merging.

If no run appears, inspect repository Actions policy and the PR checks for workflow rejection. Do not infer success from the workflow file or a queued run. A normal `workflow_dispatch` cannot be used to bootstrap this branch-only workflow because GitHub requires that workflow to exist on the default branch. The PR event runs the proposed merge commit, so record both its SHA and the PR head rather than attributing the result solely to the feature-branch commit.
