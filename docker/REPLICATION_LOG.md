---
venue: IROS
year: 2025
repo: Zixin-Tang__OBiMan
url: https://github.com/Zixin-Tang/OBiMan
commit: ddc00bf
paper: "Open-World Task Planning for Humanoid Bimanual Dexterous Manipulation via Vision-Language Models"
languages: Python
ros: none
upstream_docker: none
replication_files: CLAUDE.md, Dockerfile, docker/demo/{cases,run_entry,run_demo}.py
base_image: python:3.10-slim-bookworm
gpu_required: "no"
data: "synthetic: 17 hand-written tasks and plans (figures, prompts, deleted few-shot prompt); OBiMan-Bench is not published"
demo: "Feeds the unchanged planner with hand-written answers from a local stub model: valid plans, plans with one deliberate error, feedback loop, five entry points"
run_command: "docker build -t osrr/zixin-tang__obiman:demo . && docker run --rm --network none osrr/zixin-tang__obiman:demo"
result: partial
result_detail: "Rule layer only, no VLM: 17/17 hand-written valid plans accepted (all 18 skills), 25/25 one-error plans and 10/10 wrong object dicts rejected with the expected reason, 11/11 loop checks; Table I not tested (paid gpt-4o, unpublished benchmark)"
fixes: "duplicate opencv_python pin removed; Pillow 11.2.0 (not on PyPI) replaced by 11.2.1; hard-coded third-party model URL redirected at run time to a local stub"
image_size: 737 MB
build_minutes: 1
work_minutes: 15
date: "2026-12-24"
---

## Summary

OBiMan-Planner asks a vision-language model (gpt-4o) for the objects in an image and for a sequence of stages. Rules
then ground the hands and the objective, and a rule-based "skill world model" checks the plan and returns feedback.

The paper's results could not be tested: they need a paid model and OBiMan-Bench, which is not published. What ran is
the authors' rule layer, world model and feedback loop, unchanged. **All model answers were written by hand by the
replicator (Claude). They are not output of the method, and the counts below are not success rates of the paper.**

The rules behave as described on these cases. The checks also found crashes and contradictions between the prompts,
the figures and the code, listed under Result; two of the crashes have a tested one-line fix.

## Repository

- `task_planner.py` (the method) and four ablations. Compared by syntax tree, the skill functions, the format check and
  the goal check are the same in all five files; loading, prompts and the loop differ.
- `llm_api.py`: litellm client with a hard-coded third-party proxy as base URL.
- No test, no example task, no evaluation script for SR/AS. `level = "middle.txt"` is fixed in every entry point.
- OBiMan-Bench is "comming soon" in the README. On 2026-12-24 there was nothing in GitHub releases, branches, issues,
  forks or the author's other repositories, on Hugging Face, or in a web search. The paper is closed access and no open copy was
  found, so only the README and the figures of the repository were used, not the paper text.

## Steps

1. Read the code, prompts, figures and git history. Commit 94fdc3d deleted older prompts with worked examples by the
   authors; seven of the tasks come from them, adapted by hand to the final plan format.
2. Wrote the pass criterion before the first run (2026-12-24): all valid plans accepted, every one-error plan and object dict
   rejected at the expected stage for the expected reason, and the loop of the five entry points as coded. It was not changed.
3. Documented installation, as a non-root user. None of the three commands works as written:
   - `conda create env -n obiman python==3.10` (tried with `-y`): `error: unrecognized arguments: python==3.10`; without the word `env` it resolves. Same with conda 4.12.0 and 26.9.4.
   - `pip install -r requirments.txt`: no such file (it is `requirements.txt`).
   - `pip install -r requirements.txt`: `opencv_python==4.9.0.80` and `==4.10.0.84` conflict. With one removed,
     `No matching distribution found for Pillow==11.2.0`.
4. Built the image with opencv 4.10.0.84 and Pillow 11.2.1, the other pins unchanged.
5. The demo runs `python task_planner*.py` through `runpy` with a stub that speaks the streaming chat API on 127.0.0.1, in a
   container with `--network none`. Only the base URL is replaced; litellm and the authors' main loop are real. No key was used and
   the proxy was never contacted.
6. Three complete runs gave the same result, about one minute each. Between them only the text of one observation and a
   docstring were edited.
7. Checked that the demo can fail: with the no-access test removed from `task_planner.py` it reports 3 failures; with the
   "held" test removed and the object loop cut to 3 rounds, 5 failures.

## Result

```
[demo] A1: 18/18     17 valid plans (2 to 16 stages) + coverage of the 18 skills
[demo] A2: 25/25     plans with one deliberate error
[demo] A3: 27/27     17 groundings of hands (5 also of the objective) + 10 wrong object dicts
[demo] B: 11/11      loop and entry points
[demo] RESULT: PASS
```

(The descriptions on the right are added here.)

| Deliberate error | Cases | Feedback of the authors' code (excerpt) |
| --- | --- | --- |
| Workspace constraint | 3 | `bottle-1 is in the no_access list of right` |
| Hand occupied | 3 | `left has already grasped an object before` |
| Wrong order | 3 | `plug-1 did not [align] before` |
| Missing precondition | 7 | `the state list of cup-2 dose not contain fixed and held` |
| Goal not reached | 5 | `it should contain stirred state but now it is missing` |
| Format | 4 | `[mix] is not supported` |

Loop: feedback reaches the next request (4 of 4); planning and grounding both stop after 15 rounds; a plan longer than twice
the reference length ends the task; `wo_feedback` stops at the first wrong plan; the two `wo_image` variants send no image.

### Observations (outside the pass criterion)

Shown by a run:

1. **The example in `figs/TAMP.png`.** The text says that the left hand cannot approach the cup and the right hand cannot approach
   the rod; the plan starts with `<right hand> [approach] (rod-1)`. Three readings were run through the code:

   | Workspace given to the code | The 6 stages of the figure |
   | --- | --- |
   | as printed | rejected at stage 1 |
   | left and right exchanged | accepted up to stage 4, rejected at stage 5, `<right hand> [approach] (cup-2)` |
   | no constraint | accepted |

   The robot is seen from the front, so the text may name the hands as the viewer sees them, and the plan as the robot does. This
   explains stage 1. For stage 5, the picture shows the left hand lifting the cup and bringing it to the middle, within reach of the
   right hand. In the code, `[hold]` does not change the `no_access` list; only skills that put an object somewhere, and `[handover]`, do. With
   the hands exchanged, a 10-stage plan is accepted, in which the left hand first puts the cup back on the table. With the text as
   printed, plans of 16 and 14 stages (ours) are accepted; neither is shown to be the shortest.
   The figure's `other/rod` type is rejected (the code wants `others`), and its hands dict names `drawer-2` and `chip-1`, which are not
   in this scene; they probably come from another example.
2. **Crash on a badly formatted plan.** `task_planner.py:425` reads `self.stage_list` before it exists: `AttributeError`, and the whole
   task list stops. The four variants recover from one such answer, but stop with the same error, when they write `fail.txt`, if no
   answer has the format. With `self.stage_list = []` in the constructor (in place of `self.stages`, which is not used), all five
   scripts recover from one bad answer and record a normal failure if all are bad.
3. **Crash on wiping the table.** The prompt gives `<right hand> [wipe] (scrub sponge-1+table)` as an example and the format check
   accepts it, but the world model raises `KeyError: 'table'` (`task_planner.py:1274`); the following task is not run. The prompt also says
   that "table" is always "fixed". With `self.object_state_status["table"] = ["fixed"]` after the loop that fills this dict, the plan is accepted and
   the next task runs. The goal check still cannot ask for a wiped table, because "table" is not in the objects dict.
4. The stage prompt's template `<both hands> [align]` is rejected by the format check. The message names the wrong skill
   (`For [approach], only support ...`, line 570), so the model would be told to correct another step. The prompt's handover example,
   `<both hands> [align] (bag of chips-2+right)`, is rejected in the same way; `[handover]` is probably meant. The stage number in format messages
   counts from 0, and in the world model from 1.
5. Two implausible plans are accepted: cutting a carrot with the bare hand, and one hand grasping an object that the
   other hand holds, without `[handover]`.
6. An instruction with one part per line does not match the template, so the task is skipped with only a message.
   The format of the benchmark's files is unknown.
7. The client appends its path to the hard-coded URL: requests go to `/v1/chat/completions/chat/completions`. Whether the proxy
   accepts this was not tested. The key in `OPENAI_API_KEY` is sent to that host, also when `OPENAI_BASE_URL` is set (checked with a dummy key
   and a local server). With a base URL that ends in `/v1`, the requests go to `/v1/chat/completions`.

From reading or arithmetic only:

8. The object prompt offers the superclasses `other` (in an example) and `kitchenware`, and the shape `Torus`; `task_planner.py` accepts none of them
   (the four ablations accept `Torus` and not `torus`). The feedback names the allowed values.
9. Table I (`figs/exp.png`): weighting by 31/38/31 tasks reproduces every average except the success rate "w/o Feedback": 0.553, not the printed 0.480.

## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/Zixin-Tang__OBiMan.git
cd Zixin-Tang__OBiMan
docker build -t osrr/zixin-tang__obiman:demo .
docker run --rm --network none osrr/zixin-tang__obiman:demo
```

To keep the working files (requests, logs, results), add `--user "$(id -u):$(id -g)" -e DEMO_OUT=/out -v "$PWD/out:/out"` (create `out` first).

## Limitations / notes

- No VLM was called, so object recognition, plan quality, SR and AS (Table I) are untested. A stand-in model was not tried.
- Tasks, object dicts, objectives, plans and errors are the replicator's. The liquid in the wiping task is marked "fixed" by us.
- The image sent is a crop of `figs/TAMP.png` with a black right half (the code keeps the left half); the stub ignores it.
- The deliberate errors are single and chosen by hand; this is not a proof that the world model is complete.
- No GPU is used.

## Reviewer note (main session, 2026-12-24)

- Image built again from a fresh clone of the upstream code (ddc00bf): same result, 18/18, 25/25, 27/27 and 11/11, in 41 s without network.
- `docker/demo/run_entry.py` now replaces scheme and host of whatever URL `llm_api.py` contains, and keeps its path. The result is the same.
- Added in this review: the readings of `figs/TAMP.png`, the runs of all five scripts with badly formatted answers, the two one-line fixes (the
  complete demo also passes with them; they are not applied in the image), the check of where the key is sent, and the installation with two
  versions of conda.
- The average of Table I in observation 9 was computed again: 0.553.
- The source behind the two crashes was read: `stage_list` is set only after the format check of the plan (task_planner.py, line 495), and the states dictionary holds only the listed objects (lines 681 to 684), so "table" is missing.
