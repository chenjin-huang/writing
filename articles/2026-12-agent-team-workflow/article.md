## The problem isn't speed. It's trust.

AI agents can now write a working inverse-kinematics solver in an evening. That part is no longer impressive. The hard question is the one every factory asks before letting software near a production line: *how do you know it's right?*

In web development, a wrong answer is a bug report. In robotics, a wrong answer is a collision, a broken gripper or a scrapped part. And an AI agent that writes the code, writes the tests and reports "all tests pass" is grading its own homework.

So when I started a robotics portfolio project with a team of AI agents, I spent more effort on one thing than on any algorithm: a workflow in which **the agent that builds is never the one that judges**, the pass mark is fixed before anyone starts, and every number I publish can be traced to a file anyone can rerun.

This post describes that workflow, the first milestone it produced, and, most usefully, the four problems it caught along the way.

## The project and the team

The project is a desktop cell where a camera finds defective parts and a low-cost SO-101 robot arm removes them. It's built first in simulation (MuJoCo), then on the real arm, over eight milestones. Each milestone ends with a measured gate.

The team runs in Claude Code on my Ubuntu workstation:

- **Orchestrator** (the main session): splits a milestone into tasks, keeps the task board, tracks loops and budget. It never writes the code or the results.
- **Builder agent:** writes the code in `src/` and `sim/`.
- **Evaluator agent:** runs the gate and writes `results/`. It never edits the builder's code.
- **Me:** I write and approve the spec, own the safety limits for the real arm, and approve anything that goes public.

![The build-and-verify loop: orchestrator, builder, evaluator and gate](media/build-verify-loop.png)

Six rules make it work:

1. **Spec first, then frozen.** Each milestone's spec names the metric, the threshold and the test protocol. Once I approve it, nobody changes it, including me, without a new approval.
2. **The gate is for examination, not development.** The builder only runs a quick smoke test while working. The full gate runs once per submission. A pass means stop: no polishing toward the numbers.
3. **Fresh targets every time.** The evaluator draws new random targets for each gate run, so the builder can't tune to the test.
4. **Ownership enforced by CI, not by trust.** Every agent commit carries a trailer such as `Agent: builder-sim`. A GitHub Action fails any builder commit that touches `eval/`, `results/`, `specs/` or the safety config.
5. **Humans at checkpoints only.** Agents run freely in simulation. Spec approval, anything on real hardware, spending money and publishing all wait for me.
6. **Every public number comes from a results file.** Posts, including this one, quote only numbers that exist in `results/`.

## The first run: inverse kinematics

Milestone N1 was the arm's kinematics: given a gripper position and pointing direction, find the five joint angles. The gate allowed at most 2 unsolved targets out of 100.

The builder's solver solved **100 of 100**, every one on the first attempt from the home pose, at a median of **0.85 ms** per call. A simple damped-least-squares baseline, given the same targets, left 11 unsolved. All seven gate checks passed on the first loop. (Full method and numbers: [N1 write-up on GitHub](https://github.com/chenjin-huang/vision-robot-cell/blob/main/posts/N1/post_en.md).)

![The simulated SO-101 reaching five random targets](https://raw.githubusercontent.com/chenjin-huang/vision-robot-cell/main/posts/N1/media/n1_ik_reach.gif)

A clean first pass is nice. But the workflow earned its keep in what happened around that result.

## Four things the process caught

### 1. A result that looked too good

**What happened:** the gate reported a median position error of 2.3e-16 m, at the level of floating-point rounding. That is the kind of number that usually means something is wrong: a solver reading the answer from the test, or a test that measures nothing.

**How it was caught:** the evaluator flagged it itself. After the gate run, it read the builder's code and confirmed the solver never touched the evaluation harness, the true joint angles or the `eval/` folder. The explanation held: in simulation the robot model is exact, and a geometric starting guess refined by Levenberg–Marquardt converges to machine precision.

**Lesson:** a suspiciously perfect result deserves the same scrutiny as a failure. The post says so plainly: this proves the math, not the arm. The real arm, in milestone 5, will show millimetre-level error.

### 2. A test that had to prove it could fail

**What happened:** a test harness that passes everything is worse than none.

**How it was caught:** before any solver existed, the harness was run against deliberately broken solvers: one that returns joint angles outside the limits, and one that ignores the target. Both were reported as FAIL, with 100 of 100 targets unsolved.

**Lesson:** test the test first. It takes minutes and removes the most dangerous failure mode, a gate that can't say no.

### 3. The safety check broke itself

**What happened:** before making the repo public, I rewrote the git history to remove my personal email from old commits. Right after the force push, the ownership check on GitHub went red.

**How it was caught:** the log showed it wasn't a violation. The check compares new commits with the commit that was there before the push, and after a history rewrite that commit no longer exists. The fix: if the previous commit can't be found, check every commit. The check went green again, and a full-history run confirmed no agent had touched a folder it doesn't own.

**Lesson:** a guard that crashes is not a guard that passes. Read the log before trusting either colour.

### 4. A wrong credit in the draft post

**What happened:** the first draft of the N1 post said the evaluator agent wrote the test harness. It didn't: the harness was written during project setup, in a separate planning session, and the repo's evaluator agent only ran the gate.

**How it was caught:** reviewing the draft against the repo's history before publishing.

**Lesson:** honest attribution is part of the result. If AI wrote the code, the post says so, and says exactly which part of the work was mine: the spec, the gate, the team design and the reviews.

## What it cost

- **Agent usage:** about 47k tokens for the builder and 32k for the evaluator on N1, one loop.
- **My time:** mostly approving commands. In this first session I ran Claude Code in manual mode, so every Python run, commit and push asked first. That's tiring, but it's how I learned what the agents actually do.
- **Over-polishing is real:** on a small task with no gate, a GIF for the post, the builder went through about six render rounds of camera angles and marker sizes before I capped it at one final change. The "a pass means stop" rule needs to cover small tasks too.

## What isn't proven yet

- **The gate hasn't blocked a failure yet.** N1 passed first time, so the full fail → report → fix loop is still untested in practice. Milestones 2 and 6 (hand-eye calibration, sim-to-real) are where it should earn its place.
- **Everything so far is simulation.** The real arm, its backlash and its millimetres of error arrive in milestone 5.
- **I still have to own the code.** An agent wrote the solver, so I read it until I can explain the geometric seed and the Levenberg–Marquardt step without notes. A workflow can verify results; it can't do the understanding for you.

## Take it and use it

Everything is in the repo, ready to copy:

- `CLAUDE.md`: the orchestrator's rules, checkpoints and budget.
- `.claude/agents/`: the builder and evaluator definitions.
- `eval/N1/`: a gate harness with fresh random targets, negative tests and a reproducibility check.
- `scripts/check_ownership.py` and `.github/workflows/guard.yml`: folder ownership enforced in CI.

Repo: https://github.com/chenjin-huang/vision-robot-cell

Next up is hand-eye calibration, measured against simulation ground truth. If the gate finally blocks something, that'll be the next post.
