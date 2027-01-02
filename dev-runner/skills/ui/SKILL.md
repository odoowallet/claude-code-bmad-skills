---
name: ui
description: |
  Bring screens that are ALREADY BUILT in line with the UX design: picture the running app, an opus
  reviewer compares each picture with its drawing on the UX board, then the differences you pick are
  fixed (sonnet), looked at again (opus) and merged locally. For a UI/UX design made or changed after
  the code, or screens that came out ugly. Use when the user types /dev-runner:ui or says "apply the
  new design", "the UI does not match the design", "make the screens look like the board", "restyle
  the built screens", "giao diện không giống thiết kế", "giao diện xấu quá sửa lại", "áp dụng giao diện
  mới", "áp UX vào màn hình đã code", "so giao diện với bản vẽ". Never pushes.
allowed-tools: Bash, Read, Agent, SendMessage
effort: medium
---

# Apply the design to screens that are already built

Talk to the user in `languages.communication` from the project's config.yaml. Commands, paths, branch
names and commit messages stay as they are. Keep this session's context small: spawn every agent with
the `agent prompt:` line `R` prints, never open the pictures yourself, read a report only to decide.

`R` = `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/runner.py"`, written out
in full, one shell call each, nothing chained.

**Which way?** The look only (colours, spacing, layout, components, copy) → this skill. New behaviour,
a new screen or step, another route, new data → that is planning: `/bmad:ux` Update, then
`/bmad:correct-course` for the stories, then `/dev-runner:run`. Stories not started yet need nothing:
their brief takes the drawing as it is when they start.

**A Figma, artifact, image or web link given here** is a source, not yet a drawing: the comparison needs the
board. Tell the user to run `/bmad:ux <link>` first (it redraws the screens in that style), then this skill
with `--changed`. **The run's PR is already merged** → do not fix on its old branch: compare, then step 5's
"without one" way.

1. **Plan.** `R ui plan` takes the screens of the merged stories (the whole board without a run).
   - "only what I redrew" → `R ui plan --changed`; one app → `--app <app>`; named screens →
     `R ui plan S-05 S-07--empty`; everything on the board → `--all`.
   - No UX board → stop: `/bmad:ux` draws it first (intent Adopt takes the current UI or a Figma file).
   - More than about 24 screens → say how many pictures that is, and take one app first unless the
     user asked for all.
2. **Picture.** Spawn `dev-runner:evidence` with the printed line (implement model, background).
3. **Compare.** `R ui review` prints one brief per 12 screens. Spawn one `dev-runner:look-reviewer` for
   each, all in one message (review model, background). Then `R ui done` lists every difference.
   `NOT-VERIFIED` = nobody saw those screens: say so, never count them as fine.
4. **Choose.** Show the differences in a short table, **shared causes first** (a token, the button, the
   page shell), then per screen. Ask ONE question: which to fix (default: all). "sửa hết" / "fix all",
   or a user who already asked to apply the design = all, no question.
5. **Fix.** Fixes need a dev run (an integration branch). Without one, stop here: the list goes into
   stories through `/bmad:correct-course`, then `/bmad:dev-handoff` and `/dev-runner:run`.
   - Shared causes first, as ONE fix, merged before the others start; it often clears half the list:
     `R fix ui-shared --screens S-05,S-07 --bug "<what differs, one line>"`. List every screen it touches,
     12 at most.
   - Then one fix per screen or per small group in the same files:
     `R fix ui-<screen> --screens S-05--cart --bug "<what differs>"`. Groups with separate files run in
     parallel, up to the run's max parallel.
   - Spawn `dev-runner:fixer` with the printed line (implement model, background). When it is done,
     `R fix-review <name>` prints two briefs: spawn `dev-runner:reviewer` (code) and
     `dev-runner:look-reviewer` (pictures) in one message.
     - both PASS → `R merge-fix <name>`;
     - either BLOCKING → one round: SendMessage both lists to the same fixer, then the new commit to the
       same two reviewers;
     - the pictures still differ after it → `R look fix-<name> later --reason "<top difference>"`, then
       merge: it is better than before, and the report lists the rest;
     - the code still BLOCKING → `R fix-set <name> parked --note "…"`.
6. Run the tests that cover the changed files in the integration worktree, once. Snapshot or golden
   tests that changed only because of the new look: update them in the fix, and say which.
   Then `R cleanup`.
7. **Report**: fixed (with commits), still different, not verified, left by choice. The push stays with
   `/dev-runner:finish`.
