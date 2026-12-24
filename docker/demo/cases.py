"""Hand-written tasks and plans (by the replicator, not model output, not OBiMan-Bench).

Sources: figs/*.png, the prompts, the authors' few-shot prompt that was deleted
in commit 94fdc3d (HIST). Objects, objectives and plans are written by hand in
the format of the final prompts.
"""
STILL = "keep the robot hands still"
INIT = "move the robot hands to the initial poses"
ALL = "<left hand> can approach all objects and <right hand> can approach all objects"


def obj(kind, color="grey", shape="cuboid", location="table", state=()):
    return {"type": kind, "color": color, "shape": shape,
            "location": location, "state": list(state)}


def goal(location, *state):
    return {"location": location, "state": list(state)}


def hands(where):
    return {"left": goal(where), "right": goal(where)}


def instruction(objective, workspace, post):
    return (f"## Objective: {objective}. ## Workspace: Notice that {workspace}. "
            f"## Post-task action: After completing the task, please {post}.")


def plan(text):
    """'L approach x; B handover x+right' -> list of stages in the paper's format."""
    names = {"L": "left hand", "R": "right hand", "B": "both hands"}
    out = []
    for item in text.split(";"):
        who, skill, what = item.strip().split(" ", 2)
        out.append(f"<{names[who]}> [{skill}] ({what})")
    return out


def answer(stages):
    lines = [f"- Stage {i}: {s}" for i, s in enumerate(stages, 1)]
    return "```json\nStages:\n" + "\n".join(lines) + "\n```"


def pick(hand, name):
    side = {"L": "left", "R": "right"}[hand]
    return f"{hand} approach {name}; {hand} grasp {side}+{name}"


def put(hand, name, where):
    return f"{hand} approach {where}; {hand} place {name}+{where}"


HOME = "R approach initial; L approach initial"

TASKS = {}


def task(name, source, text, workspace, post, objects, objective, stages,
         no_access=None, grounded=None):
    TASKS[name] = {
        "source": source,
        "instruction": instruction(text, workspace, post),
        "objects": objects,
        "objective": {**objective, **hands("initial" if post == INIT else "elsewhere")},
        "plan": plan(stages),
        "no_access": no_access or {"left": [], "right": []},
        "grounded": grounded,
    }


_CUP = {
    "rod-1": obj("others/rod", shape="cylinder", location="holder-3"),
    "cup-2": obj("container/cup", state=["with+water"]),
    "holder-3": obj("container/holder"),
}
_CUP_GOAL = {"rod": goal("right"), "cup": goal("table", "with+water", "stirred", "held"),
             "holder": goal("table")}
_HOT = "The water in the grey cup is very hot, please use the stirring rod to cool it up"

task("stir_cup", "figs/TAMP.png, its 6 stages; workspace constraint removed", _HOT, ALL, STILL,
     _CUP, _CUP_GOAL,
     "R approach rod-1; L approach cup-2; R grasp right+rod-1; L hold left+cup-2; "
     "R approach cup-2; R stir rod-1+cup-2",
     grounded={"rod-1": goal("right"), "cup-2": goal("table", "with+water", "stirred", "held"),
               "holder-3": goal("table"), **hands("elsewhere")})

task("stir_cup_constrained", "figs/TAMP.png with its own workspace constraint; plan is ours", _HOT,
     "<left hand> cannot approach (grey-cup), and <right hand> cannot approach (rod)", STILL,
     _CUP, _CUP_GOAL,
     f"{pick('L', 'rod-1')}; B handover rod-1+right; {put('R', 'rod-1', 'table')}; "
     f"{pick('R', 'cup-2')}; B handover cup-2+left; {put('L', 'cup-2', 'table')}; "
     f"{pick('R', 'rod-1')}; L approach cup-2; L hold left+cup-2; "
     "R approach cup-2; R stir rod-1+cup-2",
     no_access={"left": ["cup-2"], "right": ["rod-1"]})

task("twist_knobs", "figs/grounding.png", "The knobs on the toy frame have come loose, "
     "please twist the loose knobs using the screwdriver",
     "<left hand> cannot approach (screwdriver) and <right hand> can approach all objects", STILL,
     {"toy frame-1": obj("toy/frame", "white"),
      "knob-2": obj("toy/knob", "yellow", "cylinder", "toy frame-1"),
      "knob-3": obj("toy/knob", "green", "cylinder", "toy frame-1"),
      "knob-4": obj("toy/knob", "red", "cylinder", "toy frame-1"),
      "screwdriver-5": obj("tool/screwdriver", "orange", "cylinder")},
     {"knob": goal("frame", "twisted"), "frame": goal("table", "held"),
      "screwdriver": goal("right")},
     f"{pick('R', 'screwdriver-5')}; L approach toy frame-1; L hold left+toy frame-1; "
     + "; ".join(f"R approach knob-{i}; R twist screwdriver-5+knob-{i}+toy frame-1"
                 for i in (2, 3, 4)),
     no_access={"left": ["screwdriver-5"], "right": []},
     grounded={"toy frame-1": goal("table", "held"), "screwdriver-5": goal("right"),
               **{f"knob-{i}": goal("toy frame-1", "twisted") for i in (2, 3, 4)},
               **hands("elsewhere")})

_BOTTLES = {"bottle-1": obj("container/bottle", "red", "cylinder"),
            "bottle-2": obj("container/bottle", "blue", "cylinder"),
            "box-3": obj("container/box", "brown")}
_BOTTLES_GOAL = {"all-bottle": goal("box")}
_BOTTLES_GROUNDED = {"bottle-1": goal("box-3"), "bottle-2": goal("box-3"), **hands("initial")}

task("bottles_one_hand", "HIST successful example 1", "Please put all bottles in the box",
     "<right hand> cannot approach (blue-bottle) and (red-bottle), and "
     "<left hand> can approach all objects", INIT, _BOTTLES, _BOTTLES_GOAL,
     "; ".join(f"{pick('L', b)}; {put('L', b, 'box-3')}" for b in ("bottle-1", "bottle-2"))
     + "; " + HOME,
     no_access={"left": [], "right": ["bottle-1", "bottle-2"]}, grounded=_BOTTLES_GROUNDED)

task("bottles_handover", "HIST successful example 2", "Please put all bottles in the box",
     "<left hand> cannot approach (box) and <right hand> cannot approach (all-bottle)", INIT,
     _BOTTLES, _BOTTLES_GOAL,
     "; ".join(f"{pick('L', b)}; B handover {b}+right; {put('R', b, 'box-3')}"
               for b in ("bottle-1", "bottle-2")) + "; " + HOME,
     no_access={"left": ["box-3"], "right": ["bottle-1", "bottle-2"]}, grounded=_BOTTLES_GROUNDED)

task("pour_particles", "HIST successful example 3",
     "Please pour all particles in the glass into the pan", ALL, INIT,
     {"glass-1": obj("container/glass", "transparent", "cylinder", state=["with+particles"]),
      "pan-2": obj("container/pan", "black", "circle")},
     {"glass": goal("table"), "pan": goal("table", "with+particles")},
     f"{pick('R', 'glass-1')}; R approach pan-2; R pour glass-1+pan-2; "
     f"{put('R', 'glass-1', 'table')}; {HOME}")

task("handover_chip", "HIST successful example 4",
     "Please hand over the chip from the left hand to the right hand", ALL, STILL,
     {"chip-1": obj("food/snack", "red", "cylinder")}, {"chip": goal("right")},
     f"{pick('L', 'chip-1')}; B handover chip-1+right")

task("move_box", "HIST successful example 5", "Please put the black box on the shelf", ALL, STILL,
     {"box-1": obj("container/box", "black"), "shelf-2": obj("container/shelf", "brown")},
     {"black-box": goal("shelf")},
     "L approach box-1; R approach box-1; L grasp left+box-1; R grasp right+box-1; "
     "B move box-1+shelf-2; L place box-1+shelf-2; R place box-1+shelf-2")

task("wipe_liquid", "HIST successful example 6 (liquid marked fixed)",
     "Please wipe the spilled liquid using the cloth",
     "<left hand> cannot approach (cloth) and <right hand> can approach all objects", STILL,
     {"spilled liquid-1": obj("fluid/water", "transparent", "irregular", state=["fixed"]),
      "cloth-2": obj("cloth/towel", "white", "square")},
     {"liquid": goal("table", "wiped"), "cloth": goal("right")},
     f"{pick('R', 'cloth-2')}; R approach spilled liquid-1; R wipe cloth-2+spilled liquid-1",
     no_access={"left": ["cloth-2"], "right": []})

task("insert_plug", "deleted prompts/cp.txt example 1", "Please insert the plug to the power strip",
     ALL, INIT,
     {"plug-1": obj("electrical/plug", "white"),
      "power strip-2": obj("electrical/power strip", "white")},
     {"plug": goal("power strip")},
     f"{pick('R', 'plug-1')}; R approach power strip-2; L approach power strip-2; "
     "L hold left+power strip-2; R align plug-1+power strip-2; R insert plug-1+power strip-2; "
     + HOME)

task("open_cover", "stage prompt, cover example", "Please remove the cover of the pan "
     "and put it on the table", ALL, STILL,
     {"cover-1": obj("others/cover", "transparent", "circle", "pan-2"),
      "pan-2": obj("container/pan", "black", "circle", state=["closed"])},
     {"pan": goal("table", "opened"), "cover": goal("table")},
     "L approach cover-1; L open cover-1+pan-2; L approach table; L place cover-1+table")

task("close_laptop", "figs/benchmark.png title", "Please close the laptop", ALL, STILL,
     {"laptop-1": obj("articulated/laptop", state=["opened"])}, {"laptop": goal("table", "closed")},
     "R approach laptop-1; R close right+laptop-1")

_FRUIT = (("banana-1", "yellow", "paper-4"), ("apple-2", "red", "paper-5"),
          ("pear-3", "green", "paper-6"))
task("sort_fruits", "figs/benchmark.png title; color-fruit rule in task_planner.py",
     "Please sort the fruits to the papers by colors", ALL, INIT,
     {**{f: obj("food/fruit", c, "ellipsoid") for f, c, _ in _FRUIT},
      **{p: obj("others/paper", c, "rectangle") for _, c, p in _FRUIT}},
     {"color-fruit": goal("color-paper")},
     "; ".join(f"{pick('R', f)}; {put('R', f, p)}" for f, _, p in _FRUIT) + "; " + HOME,
     grounded={**{f: goal(p) for f, _, p in _FRUIT}, **hands("initial")})

task("peel_tomato", "figs/benchmark.png title", "Please peel the tomato", ALL, STILL,
     {"tomato-1": obj("food/vegetable", "red", "sphere")}, {"tomato": goal("table", "peeled")},
     "L approach tomato-1; R approach tomato-1; L hold left+tomato-1; R peel right+tomato-1")

task("cut_carrot", "figs/benchmark.png title; prompt example", "Please cut the carrot with the knife",
     ALL, STILL,
     {"carrot-1": obj("food/vegetable", "orange", "cone"),
      "knife-2": obj("cutlery/knife", "grey", "irregular")},
     {"carrot": goal("table", "cut")},
     f"{pick('R', 'knife-2')}; R approach carrot-1; L approach carrot-1; L hold left+carrot-1; "
     "R cut knife-2+carrot-1")

task("mash_potato", "stage prompt template, objects are ours",
     "Please mash the potato with the masher", ALL, STILL,
     {"potato-1": obj("food/vegetable", "yellow", "ellipsoid"),
      "masher-2": obj("tool/masher", "grey", "irregular")},
     {"potato": goal("table", "mashed")},
     f"{pick('L', 'masher-2')}; L approach potato-1; R approach potato-1; R hold right+potato-1; "
     "L mash masher-2+potato-1")

task("shake_yogurt", "stage prompt example", "Please shake the yogurt", ALL, STILL,
     {"yogurt-1": obj("food/snack", "white", "cylinder")}, {"yogurt": goal("right", "shaken")},
     f"{pick('R', 'yogurt-1')}; R shake right+yogurt-1")

# One deliberate error each: (label, task, edit, stage where it must fail or
# "goal"/"format", text that the feedback must contain).
# edit: ("drop", n) | ("cut", first, last) | ("swap", n, m) | ("set", n, "short stage")
#       | ("replace", {n: "short stage"}) | ("all", "whole short plan")
BAD_PLANS = [
    ("no access: right hand to bottle", "bottles_one_hand", ("set", 1, "R approach bottle-1"),
     1, "bottle-1 is in the no_access list of right"),
    ("no access: left hand to screwdriver", "twist_knobs", ("set", 1, "L approach screwdriver-5"),
     1, "screwdriver-5 is in the no_access list of left"),
    ("no access: no handover, left hand to box", "bottles_handover", ("set", 3, "L approach box-3"),
     3, "box-3 is in the no_access list of left"),
    ("hand occupied: grasp a second bottle", "bottles_one_hand", ("drop", 4),
     5, "left has already grasped an object"),
    ("hand occupied: hold with a full hand", "stir_cup", ("set", 4, "R hold right+cup-2"),
     4, "right has already grasped an object"),
    ("hand occupied: handover to a full hand", "stir_cup",
     ("all", "R approach rod-1; R grasp right+rod-1; L approach cup-2; L grasp left+cup-2; "
             "B handover cup-2+right"),
     5, "right is not empty"),
    ("wrong order: grasp before approach", "stir_cup", ("swap", 1, 3),
     1, "right did not approach to rod-1"),
    ("wrong order: insert before align", "insert_plug", ("swap", 6, 7),
     6, "did not [align] before"),
    ("wrong order: place before move", "move_box", ("swap", 5, 6),
     5, "left did not approach to shelf-2"),
    ("missing: cup not held while stirring", "stir_cup", ("drop", 4),
     5, "cup-2 dose not contain fixed and held"),
    ("missing: carrot not held while cutting", "cut_carrot", ("drop", 5),
     5, "carrot-1 dose not contain fixed and held"),
    ("missing: frame not held while twisting", "twist_knobs", ("drop", 4),
     5, "toy frame-1 dose not contain fixed and held"),
    ("missing: knife not grasped", "cut_carrot", ("drop", 2),
     5, "knife-2 is not in right"),
    ("missing: move with one hand only", "move_box", ("drop", 4),
     4, "right hand does not grasp box-1"),
    ("missing: handover of an object on the table", "handover_chip", ("drop", 2),
     2, "is not in hands"),
    ("missing: hand not at the pan when pouring", "pour_particles", ("drop", 3),
     3, "right did not approach to pan-2"),
    ("goal: cup never stirred", "stir_cup", ("drop", 6),
     "goal", "it should contain stirred state"),
    ("goal: blue bottle left on the table", "bottles_one_hand", ("cut", 5, 8),
     "goal", "the location field of bottle-2"),
    ("goal: hands not back to initial", "bottles_one_hand", ("drop", 10),
     "goal", "it should be initial but now is elsewhere"),
    ("goal: one knob not twisted", "twist_knobs", ("cut", 9, 10),
     "goal", "the state field of knob-4"),
    ("goal: fruit on the wrong paper", "sort_fruits",
     ("replace", {3: "R approach paper-5", 4: "R place banana-1+paper-5"}),
     "goal", "the location field of banana-1"),
    ("format: unknown skill", "stir_cup", ("set", 6, "R mix rod-1+cup-2"),
     "format", "[mix] is not supported"),
    ("format: unknown object", "stir_cup", ("set", 1, "R approach spoon-9"),
     "format", "app_target_name must be in the set of"),
    ("format: one hand for a two-hand skill", "handover_chip", ("set", 3, "L handover chip-1+right"),
     "format", "only support <both hands>"),
    ("format: hold with the other hand's name", "stir_cup", ("set", 4, "L hold right+cup-2"),
     "format", "tool_name must be set as left"),
]

# (label, object to change, field or special, new value, expected feedback)
BAD_OBJECTS = [
    ("superclass not in the list", "type", "other/rod", "superclass of an object must be chosen"),
    ("type without subclass", "type", "others", "'superclass/subclass'"),
    ("unknown colour", "color", "silver", "choose the closest color"),
    ("unknown shape", "shape", "stick", "choose the closest shape"),
    ("unknown location", "location", "floor", "Location of an object can only be"),
    ("located on itself", "location", "rod-1", "Location of an object can only be"),
    ("state is not a list", "state", "clean", "should be a list"),
    ("missing field", None, None, "should be a dict with properties"),
    ("name without id", "rename", "rod", "'xxx-id'"),
    ("repeated id", "rename", "rod-2", "Id part in object name cannot be repeated"),
]
