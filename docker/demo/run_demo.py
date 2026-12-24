"""Test the rule layer, the skill world model and the feedback loop of OBiMan-Planner.

All model answers are hand-written (cases.py); no VLM is called. PASS means that the
authors' code accepts the valid plans, rejects each plan with one deliberate error
for the expected reason, and runs its loop as written. It is not the paper's result.
Set DEMO_OUT to keep the working files (default: a temporary directory).
"""
import base64
import contextlib
import copy
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(Path(__file__).resolve().parent)]
OUT = Path(os.environ.get("DEMO_OUT") or tempfile.mkdtemp(prefix="obiman_"))
OUT.mkdir(parents=True, exist_ok=True)
os.chdir(OUT)  # llm_logger.py writes logs/ to the current directory
os.environ["OPENAI_API_KEY"] = "unused-local-stub"

from cases import (ALL, BAD_OBJECTS, BAD_PLANS, STILL, TASKS, answer, goal, hands,  # noqa: E402
                   instruction, obj, pick, plan, put)

RESULTS = []


def check(part, name, passed, note=""):
    RESULTS.append((part, name, bool(passed)))
    print(f"[{part}] {'ok  ' if passed else 'FAIL'} {name}{' | ' + note if note else ''}")


def quiet(func, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return func(*args)


def make_planner(module, case):
    """Authors' planner with the hand-written objects, then the authors' grounding rules."""
    os.chdir(REPO)  # prompts/ is read relative to the current directory
    planner = quiet(module.TaskPlannerRule, "openai", "gpt-4o", 0.2)
    os.chdir(OUT)
    planner.objects = copy.deepcopy(case["objects"])
    ok, error = planner.validate_object_success()
    planner.candidate_object = list(planner.objects)
    planner.generate_hands_dict(case["instruction"])
    planner.generate_objective_dict(copy.deepcopy(case["objective"]))
    return planner, ok, error


def validate(planner, stages):
    """-> (accepted, stage | 'format' | 'goal' | None, feedback)"""
    ok, parsed = planner.validate_stages_format(answer(stages))
    if not ok:
        return False, "format", parsed
    ok, info = planner.validate_stages_with_skill_world_model(parsed)
    if ok:
        return True, None, ""
    where = int(info.split("Stage ")[1].split(":")[0]) if info.startswith("Cannot") else "goal"
    return False, where, info


def edited(stages, edit):
    stages, kind = list(stages), edit[0]
    if kind == "drop":
        del stages[edit[1] - 1]
    elif kind == "cut":
        del stages[edit[1] - 1:edit[2]]
    elif kind == "swap":
        a, b = edit[1] - 1, edit[2] - 1
        stages[a], stages[b] = stages[b], stages[a]
    elif kind == "set":
        stages[edit[1] - 1] = plan(edit[2])[0]
    elif kind == "replace":
        for n, text in edit[1].items():
            stages[n - 1] = plan(text)[0]
    elif kind == "all":
        stages = plan(edit[1])
    return stages


def part_a(module):
    print("\n== A1/A3 grounding and valid plans (hand-written) ==")
    skills = set()
    for name, case in TASKS.items():
        planner, ok, error = make_planner(module, case)
        text_ok = quiet(module.validate_task_instruction, case["instruction"])
        no_access = {h: sorted(planner.hands[h]["no_access"]) for h in ("left", "right")}
        grounded = no_access == case["no_access"]
        if case["grounded"]:
            grounded = grounded and planner.objective == case["grounded"]
        accepted, where, info = validate(planner, case["plan"])
        skills |= {s.split("[")[1].split("]")[0] for s in case["plan"]}
        check("A1", f"{name} ({len(case['plan'])} stages)", ok and text_ok and grounded and accepted,
              f"{error}{info}" or case["source"])
        check("A3", f"{name} hands" + (" and objective" if case["grounded"] else ""), grounded)
    check("A1", f"skills covered: {len(skills)} of 18", len(skills) == 18)

    print("\n== A2 plans with one deliberate error ==")
    for label, name, edit, where, text in BAD_PLANS:
        planner, _, _ = make_planner(module, TASKS[name])
        accepted, got, info = validate(planner, edited(TASKS[name]["plan"], edit))
        check("A2", f"{label} [{name}]", not accepted and got == where and text in info,
              f"at {got}: {info[:230]}")

    print("\n== A3 object dicts with one deliberate error ==")
    for label, field, value, text in BAD_OBJECTS:
        case = copy.deepcopy(TASKS["stir_cup"])
        if field is None:
            del case["objects"]["rod-1"]["color"]
        elif field == "rename":
            case["objects"][value] = case["objects"].pop("rod-1")
        else:
            case["objects"]["rod-1"][field] = value
        planner, _, _ = make_planner(module, TASKS["stir_cup"])
        planner.objects = case["objects"]
        ok, error = planner.validate_object_success()
        check("A3", label, not ok and text in error, error[:160])


def stereo_image(path):
    """Picture of figs/TAMP.png with a black right half: the planner keeps the left half."""
    figure = cv2.imread(str(REPO / "figs" / "TAMP.png"))
    view = figure[288:700, 92:632]
    cv2.imwrite(str(path), np.hstack([view, np.zeros_like(view)]))


def run_entry(label, entry, answers, names=("stir_cup",), gt_steps=None):
    """Run the authors' main loop in a fresh copy of the repo."""
    root = OUT / label
    shutil.copytree(REPO / "prompts", root / "prompts")
    for source in REPO.glob("*.py"):
        shutil.copy(source, root)
    bench = root / "exp" / "OBiMan-Bench"
    lines, folders = [], {}
    for name in names:
        case = TASKS[name]
        folder = folders[name] = bench / "Middle level" / name
        folder.mkdir(parents=True)
        lines.append(f"Middle level {name} {gt_steps or len(case['plan'])}")
        (folder / "instruction.txt").write_text(case["instruction"], encoding="utf-8")
        (folder / "objective.json").write_text(json.dumps(case["objective"]), encoding="utf-8")
        stereo_image(folder / "robot.jpg")
        planner, _, _ = make_planner(PLANNER, case)
        if entry != "task_planner.py":
            info = folder / ("GT" if "GT" in entry else "grounded")
            info.mkdir()
            for part in ("objects", "hands", "objective"):
                (info / f"{part}.json").write_text(json.dumps(getattr(planner, part)),
                                                   encoding="utf-8")
    (bench / "middle.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (root / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
    script = Path(__file__).resolve().with_name("run_entry.py")
    done = subprocess.run([sys.executable, str(script), entry, "answers.json"], cwd=root,
                          capture_output=True, text=True, timeout=300, check=False)
    (root / "output.txt").write_text(done.stdout + "\n--- stderr\n" + done.stderr, encoding="utf-8")
    requests = json.loads((root / "requests.json").read_text(encoding="utf-8"))
    save = {"task_planner.py": "grounded", "task_planner_wo_image.py": "grounded_wo_image",
            "task_planner_wo_feedback.py": "grounded_wo_feedback",
            "task_planner_GT_w_image.py": "GT_w_image",
            "task_planner_GT_wo_image.py": "GT_wo_image"}[entry]
    files = {}
    for name, folder in folders.items():
        files[name] = {p.name: p.read_text(encoding="utf-8") for p in (folder / save).glob("*")}
    return done, requests, files


def images_in(request):
    return [part["image_url"]["url"] for message in request["body"]["messages"]
            if isinstance(message["content"], list)
            for part in message["content"] if part["type"] == "image_url"]


def last_text(request):
    return request["body"]["messages"][-1]["content"]


def outcome(files, name="stir_cup"):
    data = json.loads(files[name].get("data.json", "{}"))
    return ("success" if "success.txt" in files[name] else "fail" if "fail.txt" in files[name]
            else "none", data.get("feedback"), data.get("stage"))


def part_b():
    print("\n== B unchanged entry points, hand-written answers from a local stub ==")
    case = TASKS["stir_cup"]
    objects = json.dumps(case["objects"])
    good = answer(case["plan"])
    no_hold = answer(edited(case["plan"], ("drop", 4)))
    no_stir = answer(edited(case["plan"], ("drop", 6)))
    main = "task_planner.py"

    done, req, files = run_entry("first_try", main, [objects, good])
    check("B", "main: correct answers at once", done.returncode == 0 and len(req) == 2
          and outcome(files) == ("success", 0, 6), f"requests {len(req)}, {outcome(files)}")
    raw = base64.b64decode(images_in(req[0])[0].split(",")[1])
    shape = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR).shape
    check("B", "main: left half of the stereo image is sent", shape[:2] == (412, 540),
          f"{shape}; model {req[0]['body']['model']}, URL path {req[0]['path']}")

    bad_objects = json.dumps({**case["objects"], "rod-1": obj("others/rod", "silver")})
    done, req, files = run_entry(
        "feedback", main, ["I see a cup.", bad_objects, objects, no_hold, no_stir, good])
    fed = [last_text(r) for r in req[1:] if isinstance(last_text(r), str)]
    expected = ["Cannot be decoded into dict", "silver is incorrect",
                "cup-2 dose not contain fixed and held", "should contain stirred state"]
    check("B", "main: 2 object errors and 2 plan errors, then correct",
          outcome(files) == ("success", 2, 6) and len(req) == 6 and len(fed) == 4
          and all(e in f for e, f in zip(expected, fed)),
          f"requests {len(req)}, {outcome(files)}, feedback in next request {len(fed)}/4")

    done, req, files = run_entry("plan_limit", main, [objects, no_hold])
    check("B", "main: plan always wrong, stops after 15 rounds",
          outcome(files) == ("fail", 14, 13) and len(req) == 16,
          f"requests {len(req)} (1+15), {outcome(files)}")

    done, req, files = run_entry("object_limit", main, [bad_objects])
    check("B", "main: objects always wrong, stops after 15 rounds",
          len(req) == 15 and files["stir_cup"].get("fail.txt") == "Grounding error.",
          f"requests {len(req)}, fail.txt: {files['stir_cup'].get('fail.txt')}")

    done, req, files = run_entry("too_long", main, [objects, good], gt_steps=2)
    check("B", "main: plan longer than 2 x GT steps stops the loop",
          len(req) == 2 and outcome(files) == ("fail", 0, 5),
          f"requests {len(req)}, {outcome(files)}")

    done, req, files = run_entry("two_tasks", main, [objects, good,
                                 json.dumps(TASKS["cut_carrot"]["objects"]),
                                 answer(TASKS["cut_carrot"]["plan"])], ("stir_cup", "cut_carrot"))
    check("B", "main: two tasks in one list", outcome(files) == ("success", 0, 6)
          and outcome(files, "cut_carrot") == ("success", 0, 6), f"requests {len(req)}")

    for entry, with_image in (("task_planner_wo_image.py", False),
                              ("task_planner_GT_w_image.py", True),
                              ("task_planner_GT_wo_image.py", False)):
        done, req, files = run_entry(entry[13:-3], entry, [no_hold, good])
        check("B", f"{entry}: one plan error, then correct",
              outcome(files)[0] == "success" and len(req) == 2
              and all(bool(images_in(r)) == with_image for r in req)
              and expected[2] in str(last_text(req[-1])),
              f"requests {len(req)}, images {sum(len(images_in(r)) for r in req)}, {outcome(files)}")

    entry = "task_planner_wo_feedback.py"
    done, req, files = run_entry("wo_feedback", entry, [no_hold, good])
    check("B", f"{entry}: stops after the first wrong plan",
          outcome(files)[0] == "fail" and len(req) == 1, f"requests {len(req)}, {outcome(files)}")


def observe(name, text):
    print(f"[observation] {name}: {text}")


def crash_line(done):
    if done.returncode == 0:
        return "exit 0"
    lines = [line for line in done.stderr.splitlines() if "Error" in line]
    return f"exit {done.returncode}, {lines[-1] if lines else 'no error line'}"


def observations(module):
    print("\n== Observations (not part of PASS) ==")
    case = copy.deepcopy(TASKS["stir_cup"])
    case["instruction"] = TASKS["stir_cup_constrained"]["instruction"]
    printed = copy.deepcopy(case)
    printed["objects"]["rod-1"]["type"] = "other/rod"
    _, ok, error = make_planner(module, printed)
    observe("figs/TAMP.png objects as printed", f"accepted={ok} {error}")
    planner, _, _ = make_planner(module, case)
    observe("figs/TAMP.png hands, grounded by the code",
            {h: planner.hands[h]["no_access"] for h in ("left", "right")})
    accepted, _, info = validate(planner, case["plan"])
    observe("figs/TAMP.png plan with its own workspace constraint", f"accepted={accepted} {info}")

    planner, _, _ = make_planner(module, TASKS["insert_plug"])
    stages = [s.replace("<right hand> [align]", "<both hands> [align]")
              for s in TASKS["insert_plug"]["plan"]]
    observe("<both hands> [align], as in the stage prompt template", validate(planner, stages))

    planner, _, _ = make_planner(module, TASKS["cut_carrot"])
    observe("cutting with the bare hand", validate(planner, plan(
        "R approach carrot-1; L approach carrot-1; L hold left+carrot-1; R cut right+carrot-1")))

    planner, _, _ = make_planner(module, TASKS["handover_chip"])
    observe("taking the chip from the other hand without [handover]", validate(planner, plan(
        f"{pick('L', 'chip-1')}; {pick('R', 'chip-1')}")))

    lines = TASKS["stir_cup"]["instruction"].replace(" ## ", "\n## ")
    observe("instruction with one part per line passes the template",
            quiet(module.validate_task_instruction, lines))

    sponge = {"objects": {"scrub sponge-1": obj("tool/sponge", "yellow")},
              "instruction": instruction("Please wipe the table with the sponge", ALL, STILL),
              "objective": {"sponge": goal("right"), **hands("elsewhere")}, "no_access": {},
              "plan": plan(f"{pick('R', 'scrub sponge-1')}; {put('R', 'x', 'table')}")[:3]
              + plan("R wipe scrub sponge-1+table")}
    TASKS["wipe_table"] = sponge
    done, _, files = run_entry("wipe_table", "task_planner.py",
                               [json.dumps(sponge["objects"]), answer(sponge["plan"])],
                               ("wipe_table", "stir_cup"))
    observe("[wipe] (scrub sponge-1+table), as in the stage prompt",
            f"{crash_line(done)}; next task: {outcome(files)[0]}")

    case = TASKS["stir_cup"]
    for entry in ("task_planner.py", "task_planner_GT_w_image.py"):
        answers = ["1. approach the rod", answer(case["plan"])]
        if entry == "task_planner.py":
            answers.insert(0, json.dumps(case["objects"]))
        done, req, files = run_entry("format_" + entry[13:-3], entry, answers)
        observe(f"{entry}, first plan not in the format",
                f"{crash_line(done)}; requests {len(req)}, {outcome(files)[0]}")


def main():
    print("Model answers are hand-written; no VLM is called. These are not the paper's results.")
    print("working files:", OUT)
    part_a(PLANNER)
    part_b()
    observations(PLANNER)
    print()
    for part in ("A1", "A2", "A3", "B"):
        marks = [passed for p, _, passed in RESULTS if p == part]
        print(f"[demo] {part}: {sum(marks)}/{len(marks)}")
    good = all(passed for _, _, passed in RESULTS)
    print(f"[demo] RESULT: {'PASS' if good else 'FAIL'}")
    return 0 if good else 1


if __name__ == "__main__":
    import task_planner as PLANNER
    sys.exit(main())
