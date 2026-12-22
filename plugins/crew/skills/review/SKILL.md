---
name: review
description: Independent review of the current branch or working-tree changes by the principal reviewer, adding the security reviewer when risky code is touched. For changes made outside /crew:deliver.
disable-model-invocation: true
argument-hint: "[base ref, default: merge-base with the default branch] [--security] [--qa]"
---

# /crew:review

Arguments: $ARGUMENTS

1. **Find the base.** Use the ref the user gave. Otherwise use the merge base with the default branch: `git merge-base HEAD origin/HEAD`, falling back to `main` or `master`. If the branch has no commits of its own and the tree is clean, tell the user there is nothing to review and stop.
2. **Set up a review folder.** Create `.crew/work/review-<short-sha>-<yyyymmdd>/`, and `.crew/.gitignore` with `work/` if it is missing. Write `ledger.md` with `status: reviewing`, `lane: review` and `base: <sha>`. Write a short `spec.md`: what the change appears to intend, from the commit messages and the user's words. Say that it was inferred.
3. **Evidence.** Run `crew-verify --out <folder>/evidence` and note the `RESULT:` line. Do not fix anything. This is a review.
4. **Reviewers.** Start them in parallel with "Work folder: <folder>. Base: <sha>. Ad-hoc review: the spec is inferred, so judge intent from the commits and code."
   - always `principal-reviewer`
   - `security-reviewer` (mode: review) when `--security` is given, or when the diff touches auth, input handling, secrets, crypto, infrastructure or any `riskPaths` from `.crew/config.json`
   - `qa-engineer` (mode: verification) when `--qa` is given
5. **Report back** in at most 12 lines: each verdict, the CRITICAL and HIGH findings with file:line, and where the full reports are. Offer to fix the findings. Do not start fixing unless the user says so.

`crew-verify` is on PATH while the plugin is enabled. If the command is not found, run `${CLAUDE_PLUGIN_ROOT}/bin/crew-verify` instead.
