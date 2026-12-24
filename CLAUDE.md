# OBiMan (IROS 2025)

Zero-shot task planner for bimanual dexterous manipulation. A VLM (gpt-4o) lists the objects in an image and
proposes a stage sequence; rules ground the hands and the objective, and a rule-based skill world model checks
each plan and returns feedback to the VLM.

## Layout
- `task_planner.py`: the method. `TaskSimulator` = grounding (`validate_object_success`, `generate_hands_dict`,
  `generate_objective_dict`); `TaskPlannerRule` = prompts, format check (`validate_stages_format`), skill world model
  (`_modification_function_*`), goal check, loop of at most 15 rounds (`run_with_validation`).
- `task_planner_{wo_image,wo_feedback,GT_w_image,GT_wo_image}.py`: ablations; the skill functions are identical.
- `llm_api.py`: litellm client; hard-coded third-party base URL. `llm_logger.py` writes `logs/` in the current directory.
- `prompts/`: system prompts and output formats. `exp/OBiMan-Bench` (100 tasks) is not published.

## Run
Upstream: `python task_planner.py` with `exp/OBiMan-Bench/middle.txt` (lines `Middle level <task> <GT steps>`) and per
task `instruction.txt`, `objective.json`, `robot.jpg`. It needs an API key and the unpublished benchmark.

## Docker (replication)
```
docker build -t osrr/zixin-tang__obiman:demo .
docker run --rm --network none osrr/zixin-tang__obiman:demo
```
- `docker/demo/cases.py`: hand-written tasks, plans and deliberate errors.
- `docker/demo/run_entry.py`: runs an unchanged entry point against a stub model on 127.0.0.1.
- `docker/demo/run_demo.py`: all checks; ends with `[demo] RESULT: PASS|FAIL`. `DEMO_OUT` keeps the files.

No VLM is called: the result says nothing about the success rates of the paper.
