"""Local checks of the notebook's rules.

Loads the context, helper, tool and graph cells from dinner-memory.ipynb and runs them with an
InMemoryStore and a fake runtime: no API key, no Supabase and no model calls.

Run: .venv/bin/python -m pytest -q
"""
import json
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.base import GetOp
from langgraph.store.memory import InMemoryStore

REPO = Path(__file__).resolve().parents[1]


def _cells():
    nb = json.loads((REPO / "dinner-memory.ipynb").read_text())
    cells = {}
    for cell in nb["cells"]:
        for tag in cell.get("metadata", {}).get("tags", []):
            cells[tag] = "".join(cell["source"])
    return cells


CELLS = _cells()


def load(*tags, **extra):
    """Run the tagged notebook cells in a fresh namespace, with the local recipes.json."""
    ns = {"__name__": "notebook", "RECIPES": json.loads((REPO / "recipes.json").read_text()), **extra}
    for tag in tags:
        exec(compile(CELLS[tag], f"<cell {tag}>", "exec"), ns)
    return ns


NB = load("context", "model", "helpers", "tools")


class Family:
    """Calls the notebook's tools for one family with a fake runtime."""

    def __init__(self, store, family_id):
        self.store, self.family_id = store, family_id

    def run(self, tool_name, today, **args):
        runtime = SimpleNamespace(context=NB["Context"](family_id=self.family_id, today=today), store=self.store)
        return NB[tool_name].func(runtime=runtime, **args)

    def names(self, today, **args):
        return {r["name"] for r in self.run("find_recipes", today, **args)["recipes"]}

    def items(self):
        return {(tuple(i.namespace), i.key): i.value for i in self.store.search((self.family_id,), limit=1000)}


D = lambda day: date(2027, 3, day)  # noqa: E731


@pytest.fixture
def store():
    return InMemoryStore()


@pytest.fixture
def rina(store):
    return Family(store, "rina")


def run_t1_to_t5(rina):
    """What the model is expected to do in T1 to T5, applied with the tools directly."""
    results = {}
    rina.run("save_restriction", D(1), person="Adam", ingredient="nuts", kind="allergy")
    rina.run("save_restriction", D(1), person="Tom", ingredient="mushrooms", kind="dislike")
    results["T1"] = rina.names(D(1), max_minutes=20)
    rina.run("save_dinner", D(2), dinner_date="2027-03-01", dish="tomato pasta", from_recipes=True)
    results["T2"] = rina.names(D(2), max_minutes=10)
    rina.run("save_dinner", D(3), dinner_date="2027-03-02", dish="pizza", from_recipes=False)
    results["T3"] = rina.names(D(3), max_minutes=10)
    results["T4"] = rina.names(D(4), max_minutes=20, guest_diet="vegan")
    rina.run("save_dinner", D(5), dinner_date="2027-03-04", dish="Vegetable Stir-Fry", from_recipes=True)
    results["T5"] = rina.names(D(5), max_minutes=20)
    return results


# --- allowed dishes for T1 to T6 -------------------------------------------------------------

def test_allowed_dishes_t1_to_t6(rina):
    results = run_t1_to_t5(rina)
    assert results["T1"] == {"Tomato Pasta", "Vegetable Stir-Fry", "Cheese Omelette"}
    assert results["T2"] == {"Cheese Omelette"}
    assert results["T3"] == {"Cheese Omelette"}
    assert results["T4"] == {"Vegetable Stir-Fry"}
    assert results["T5"] == {"Cheese Omelette"}

    out = rina.run("remove_restriction", D(8), person="Adam", ingredient="nuts")
    assert out.startswith("Removed")
    assert rina.names(D(8), max_minutes=15) == {"Pesto Gnocchi", "Cheese Omelette"}


def test_t7_last_week_and_t8_other_family(store, rina):
    run_t1_to_t5(rina)
    week = rina.run("get_dinners", D(8), start_date="2027-03-01", end_date="2027-03-07")
    assert "Tomato Pasta" in week and "pizza" in week and "Vegetable Stir-Fry" in week
    dan = Family(store, "dan")
    assert dan.items() == {}
    assert "Nothing is saved" in NB["format_restrictions"](NB["read_restrictions"](store, "dan"))


def test_store_values_match_design(rina):
    run_t1_to_t5(rina)
    items = rina.items()
    assert items[(("rina", "restrictions"), "adam:nuts")] == {
        "person": "Adam", "ingredient": "nuts", "kind": "allergy", "said_on": "2027-03-01"}
    assert items[(("rina", "restrictions"), "tom:mushrooms")]["kind"] == "dislike"
    assert items[(("rina", "dinners"), "2027-03-01")] == {
        "date": "2027-03-01", "dish": "Tomato Pasta", "from_recipes": True}
    assert items[(("rina", "dinners"), "2027-03-02")] == {
        "date": "2027-03-02", "dish": "pizza", "from_recipes": False}
    assert len(items) == 5


def test_excluded_dishes_are_not_named(rina):
    rina.run("save_restriction", D(1), person="Adam", ingredient="nuts", kind="allergy")
    out = json.dumps(rina.run("find_recipes", D(1), max_minutes=20))
    assert "Pesto" not in out and "Pad Thai" not in out


def test_no_match_returns_note(rina):
    out = rina.run("find_recipes", D(1), max_minutes=5)
    assert out["recipes"] == [] and "note" in out


# --- the 7-day border ------------------------------------------------------------------------

def test_seven_day_border(rina):
    rina.run("save_dinner", D(1), dinner_date="2027-03-01", dish="Cheese Omelette", from_recipes=True)
    assert "Cheese Omelette" not in rina.names(D(1), max_minutes=10)   # same day: 0 days
    assert "Cheese Omelette" not in rina.names(D(7), max_minutes=10)   # 6 days: blocked
    assert "Cheese Omelette" in rina.names(D(8), max_minutes=10)       # 7 days: allowed


def test_is_blocked_border():
    assert NB["is_blocked"](D(1), D(7)) and not NB["is_blocked"](D(1), D(8))
    assert not NB["is_blocked"](D(9), D(8))   # a future date never blocks


class SpyStore(InMemoryStore):
    """Records batch calls, and fails if the dinners are ever listed with search."""

    def __init__(self):
        super().__init__()
        self.batches = []

    def batch(self, ops):
        ops = list(ops)
        self.batches.append(ops)
        return super().batch(ops)

    def search(self, namespace_prefix, /, **kwargs):
        assert namespace_prefix[-1] != "dinners", "dinners must not be searched"
        return super().search(namespace_prefix, **kwargs)


def test_dinners_read_by_keys_in_one_batch():
    spy = SpyStore()
    Family(spy, "rina").names(D(8))
    dinner_batches = [ops for ops in spy.batches if any(getattr(op, "namespace", None) == ("rina", "dinners") for op in ops)]
    assert len(dinner_batches) == 1
    assert all(isinstance(op, GetOp) for op in dinner_batches[0])
    assert [op.key for op in dinner_batches[0]] == [f"2027-03-0{d}" for d in range(2, 9)]


# --- what is (not) saved ---------------------------------------------------------------------

def test_guest_diet_leaves_store_unchanged(rina):
    rina.run("save_restriction", D(1), person="Adam", ingredient="nuts", kind="allergy")
    before = rina.items()
    rina.run("find_recipes", D(4), max_minutes=60, guest_diet="vegan", guest_avoid=["gluten"])
    rina.run("find_recipes", D(4), guest_diet="vegetarian")
    assert rina.items() == before


def test_guest_diets_filter():
    allowed = NB["allowed_recipes"]
    vegan = {r["name"] for r in allowed([], set(), guest_diet="vegan")}
    assert vegan == {"Tomato Pasta", "Lentil Soup", "Vegetable Stir-Fry", "Mushroom Burgers"}
    vegetarian = {r["name"] for r in allowed([], set(), guest_diet="vegetarian")}
    assert "Cheese Omelette" in vegetarian and "Baked Salmon" not in vegetarian


def test_same_restriction_twice_is_one_item(rina):
    rina.run("save_restriction", D(1), person="Adam", ingredient="nuts", kind="allergy")
    out = rina.run("save_restriction", D(2), person="adam", ingredient="Walnuts", kind="allergy")
    assert out.startswith("Updated")
    restrictions = [k for (ns, k) in rina.items() if ns[1] == "restrictions"]
    assert restrictions == ["adam:nuts"]


def test_label_mapping():
    key = NB["restriction_key"]
    assert key("Adam", "walnuts") == "adam:nuts"
    assert key("Tom", "Mushroom") == "tom:mushrooms"
    assert key("Lily", "Sesame") == "lily:sesame"


def test_remove_restriction(rina):
    rina.run("save_restriction", D(1), person="Adam", ingredient="nuts", kind="allergy")
    rina.run("save_restriction", D(1), person="Tom", ingredient="mushrooms", kind="dislike")
    rina.run("remove_restriction", D(8), person="Adam", ingredient="nuts")
    assert [k for (_, k) in rina.items()] == ["tom:mushrooms"]


def test_remove_missing_restriction_lists_existing(rina):
    rina.run("save_restriction", D(1), person="Tom", ingredient="mushrooms", kind="dislike")
    out = rina.run("remove_restriction", D(8), person="Adam", ingredient="nuts")
    assert "no saved restriction" in out and "Tom: mushrooms" in out
    assert len(rina.items()) == 1


# --- dinners ---------------------------------------------------------------------------------

def test_future_dinner_rejected(rina):
    out = rina.run("save_dinner", D(5), dinner_date="2027-03-06", dish="Shakshuka", from_recipes=True)
    assert out.startswith("Not saved") and rina.items() == {}


def test_unknown_recipe_rejected(rina):
    out = rina.run("save_dinner", D(5), dinner_date="2027-03-04", dish="stir-fry", from_recipes=True)
    assert out.startswith("Not saved") and "Vegetable Stir-Fry" in out
    assert rina.items() == {}


def test_recipe_name_saved_exactly(rina):
    rina.run("save_dinner", D(5), dinner_date="2027-03-04", dish="vegetable STIR-FRY", from_recipes=True)
    assert rina.items()[(("rina", "dinners"), "2027-03-04")]["dish"] == "Vegetable Stir-Fry"


def test_get_dinners_range_limit(rina):
    assert "too long" in rina.run("get_dinners", D(8), start_date="2027-01-01", end_date="2027-04-03")
    assert "No dinners" in rina.run("get_dinners", D(8), start_date="2027-01-01", end_date="2027-04-02")


# --- families and unknown ingredients --------------------------------------------------------

def test_dan_never_sees_rina(store, rina):
    run_t1_to_t5(rina)
    dan = Family(store, "dan")
    assert dan.items() == {}
    assert dan.names(D(5), max_minutes=20) == {"Tomato Pasta", "Pesto Gnocchi", "Vegetable Stir-Fry", "Cheese Omelette"}
    assert "No dinners" in dan.run("get_dinners", D(8), start_date="2027-03-01", end_date="2027-03-07")
    assert "no saved restriction" in dan.run("remove_restriction", D(8), person="Adam", ingredient="nuts")
    assert ("rina", "restrictions") in {ns for (ns, _) in rina.items()}


def test_unknown_ingredient_warning(rina):
    rina.run("save_restriction", D(1), person="Lily", ingredient="sesame", kind="allergy")
    assert rina.items()[(("rina", "restrictions"), "lily:sesame")]["ingredient"] == "sesame"
    out = rina.run("find_recipes", D(1), max_minutes=20)
    assert any("sesame" in w for w in out["warnings"])
    assert "warnings" not in Family(rina.store, "dan").run("find_recipes", D(1))


# --- the graph, with a fake model ------------------------------------------------------------

class ScriptedModel(GenericFakeChatModel):
    """Returns the scripted messages in order and records what it was sent."""
    seen: list = []
    bound: dict = {}

    def bind_tools(self, tools, **kwargs):
        self.bound.update(kwargs, tools=[t.name for t in tools])
        return self

    def _generate(self, messages, *args, **kwargs):
        self.seen.append(list(messages))
        return super()._generate(messages, *args, **kwargs)


def call(name, args, n):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"call_{n}", "type": "tool_call"}])


def test_graph_compiles_and_runs_t1_flow(monkeypatch):
    import langchain.chat_models
    script = [
        call("save_restriction", {"person": "Adam", "ingredient": "nuts", "kind": "allergy"}, 1),
        call("save_restriction", {"person": "Tom", "ingredient": "mushrooms", "kind": "dislike"}, 2),
        call("find_recipes", {"max_minutes": 20}, 3),
        AIMessage("Tomato Pasta, Vegetable Stir-Fry or Cheese Omelette."),
    ]
    model = ScriptedModel(messages=iter(script), seen=[], bound={})
    monkeypatch.setattr(langchain.chat_models, "init_chat_model", lambda name: model)
    store = InMemoryStore()
    ns = load("context", "model", "helpers", "tools", "graph", checkpointer=InMemorySaver(), store=store)
    graph = ns["graph"]

    assert model.bound["parallel_tool_calls"] is False
    nodes = set(graph.get_graph().nodes)
    assert {"recall", "chatbot", "tools"} <= nodes
    edges = {(e.source, e.target) for e in graph.get_graph().edges}
    assert {("__start__", "recall"), ("recall", "chatbot"), ("chatbot", "tools"),
            ("chatbot", "__end__"), ("tools", "recall")} <= edges

    result = graph.invoke({"messages": [HumanMessage("T1 message")]}, {"configurable": {"thread_id": "t1"}},
                          context=ns["Context"](family_id="rina", today=D(1)))
    # Every model call got a fresh system prompt; none is stored in the messages.
    assert len(model.seen) == 4
    assert all(isinstance(m[0], SystemMessage) for m in model.seen)
    assert not any(isinstance(m, SystemMessage) for m in result["messages"])
    assert "Monday, 2027-03-01" in model.seen[0][0].content
    assert "Sunday, 2027-02-28" in model.seen[0][0].content
    # recall ran again after each tool, so the prompt already shows the new restriction.
    assert "Nothing is saved" in model.seen[0][0].content
    assert "Adam: nuts (allergy" in model.seen[1][0].content
    assert "Tom: mushrooms (dislike" in model.seen[2][0].content
    # The tools got the family and date from the context.
    assert {i.key for i in store.search(("rina", "restrictions"))} == {"adam:nuts", "tom:mushrooms"}
    tool_out = [m for m in result["messages"] if m.type == "tool"][-1].content
    assert "Cheese Omelette" in tool_out and "Pesto" not in tool_out


def test_tool_schemas_hide_runtime():
    for t in NB["TOOLS"]:
        props = t.tool_call_schema.model_json_schema().get("properties", {})
        assert not {"runtime", "family_id", "today"} & set(props), t.name


def test_model_named_once():
    sources = "\n".join(CELLS.values())
    assert sources.count("gpt-6-luna") == 1


# --- bonus: get_family_memory ----------------------------------------------------------------

def test_family_memory_empty(rina):
    assert rina.run("get_family_memory", D(8)) == "Nothing is saved about this family yet."


def test_family_memory_after_t1_to_t5(rina):
    run_t1_to_t5(rina)
    out = rina.run("get_family_memory", D(8))
    assert "Adam: nuts (allergy, said on 2027-03-01)" in out
    assert "Tom: mushrooms (dislike, said on 2027-03-01)" in out
    assert "3 saved in total" in out
    lines = out.splitlines()
    newest = [l for l in lines if l.startswith("- 2027")]
    assert [l[2:12] for l in newest] == ["2027-03-04", "2027-03-02", "2027-03-01"]
    assert "get_dinners" not in out


def test_family_memory_only_restrictions_or_only_dinners(store):
    a, b = Family(store, "a"), Family(store, "b")
    a.run("save_restriction", D(1), person="Tom", ingredient="mushrooms", kind="dislike")
    assert "Dinners: none saved." in a.run("get_family_memory", D(8))
    b.run("save_dinner", D(2), dinner_date="2027-03-01", dish="pizza", from_recipes=False)
    out = b.run("get_family_memory", D(8))
    assert "- none saved" in out and "1 saved in total" in out


def test_family_memory_more_than_30_dinners(rina):
    start = date(2027, 1, 1)
    for n in range(35):
        day = start + timedelta(days=n)
        rina.run("save_dinner", D(8), dinner_date=day.isoformat(), dish="pizza", from_recipes=False)
    out = rina.run("get_family_memory", D(8))
    shown = [l[2:12] for l in out.splitlines() if l.startswith("- 2027")]
    assert "35 saved in total" in out and len(shown) == 30
    assert shown[0] == (start + timedelta(days=34)).isoformat()      # newest first
    assert shown[-1] == (start + timedelta(days=5)).isoformat()      # the 5 oldest are left out
    assert "get_dinners can show them" in out


def test_family_memory_reads_past_one_page(rina):
    for n in range(7):
        rina.run("save_dinner", D(8), dinner_date=(date(2027, 1, 1) + timedelta(days=n)).isoformat(),
                 dish="pizza", from_recipes=False)
    assert len(NB["read_all_dinners"](rina.store, "rina", page=3)) == 7


# --- bonus: delete_dinner --------------------------------------------------------------------

def test_delete_dinner(rina):
    run_t1_to_t5(rina)
    assert rina.run("delete_dinner", D(8), dinner_date="2027-03-02") == "Deleted: pizza on 2027-03-02."
    week = rina.run("get_dinners", D(8), start_date="2027-03-01", end_date="2027-03-07")
    assert "pizza" not in week and "Tomato Pasta" in week and "Vegetable Stir-Fry" in week
    assert len([k for (ns, k) in rina.items() if ns[1] == "restrictions"]) == 2


def test_delete_dinner_missing_date(rina):
    run_t1_to_t5(rina)
    before = rina.items()
    out = rina.run("delete_dinner", D(8), dinner_date="2027-03-03")
    assert out == "Nothing deleted: no dinner is saved on 2027-03-03."
    assert rina.items() == before
    assert rina.run("delete_dinner", D(8), dinner_date="March 2").startswith("Nothing deleted")


def test_correcting_a_dinner_replaces_it(rina):
    rina.run("save_dinner", D(2), dinner_date="2027-03-01", dish="Tomato Pasta", from_recipes=True)
    rina.run("save_dinner", D(2), dinner_date="2027-03-01", dish="Lentil Soup", from_recipes=True)
    assert rina.items() == {(("rina", "dinners"), "2027-03-01"):
                            {"date": "2027-03-01", "dish": "Lentil Soup", "from_recipes": True}}


def test_dan_cannot_see_or_delete_rina(store, rina):
    run_t1_to_t5(rina)
    before = rina.items()
    dan = Family(store, "dan")
    assert dan.run("get_family_memory", D(8)) == "Nothing is saved about this family yet."
    assert dan.run("delete_dinner", D(8), dinner_date="2027-03-02").startswith("Nothing deleted")
    assert "no saved restriction" in dan.run("remove_restriction", D(8), person="Tom", ingredient="mushrooms")
    assert rina.items() == before


# --- ingredient words ------------------------------------------------------------------------

@pytest.mark.parametrize("words, saved_as", [
    ("walnuts", "nuts"), ("peanuts", "nuts"), ("pine nuts", "nuts"), ("cheese", "dairy"),
    ("chicken stock", "meat"), ("eggplant", "eggplant"),
    ("almond milk", "nuts"), ("peanut butter", "nuts"), ("cashew cream", "nuts"),
    ("coconut milk", "coconut milk"), ("soy milk", "soy milk"), ("oat milk", "oat milk"),
    ("rice milk", "rice milk"), ("cocoa butter", "cocoa butter"), ("coconut yogurt", "coconut yogurt"),
    ("milk", "dairy"), ("butter", "dairy"), ("goat cheese", "dairy"),
])
def test_ingredient_words(words, saved_as):
    assert NB["canonical_ingredient"](words) == saved_as


def test_coconut_milk_allergy_saved_as_given_with_warning(store):
    dan = Family(store, "dan")
    out = dan.run("save_restriction", D(8), person="Noa", ingredient="coconut milk", kind="allergy")
    assert out.startswith("Saved: Noa - coconut milk (allergy).")
    assert "can't confirm which dishes are safe" in out and "Tell the user" in out
    assert dan.items() == {(("dan", "restrictions"), "noa:coconut milk"):
                           {"person": "Noa", "ingredient": "coconut milk", "kind": "allergy", "said_on": "2027-03-08"}}
    result = dan.run("find_recipes", D(8), max_minutes=20)
    assert {r["name"] for r in result["recipes"]} == {"Tomato Pasta", "Pesto Gnocchi", "Vegetable Stir-Fry", "Cheese Omelette"}
    assert any("coconut milk" in w for w in result["warnings"])


def test_label_ingredient_has_no_warning(rina):
    out = rina.run("save_restriction", D(1), person="Adam", ingredient="almond milk", kind="allergy")
    assert out == "Saved: Adam - nuts (allergy)."


def test_two_labels_save_and_remove_nothing(rina):
    out = rina.run("save_restriction", D(1), person="Lily", ingredient="milk and nuts", kind="allergy")
    assert out.startswith("Nothing was done") and "dairy, nuts" in out and "separately" in out
    assert rina.items() == {}
    rina.run("save_restriction", D(1), person="Lily", ingredient="milk", kind="allergy")
    out = rina.run("remove_restriction", D(8), person="Lily", ingredient="milk and nuts")
    assert out.startswith("Nothing was done")
    assert list(rina.items()) == [(("rina", "restrictions"), "lily:dairy")]


def test_guest_avoid_with_two_labels_excludes_both(rina):
    names = rina.names(D(1), guest_avoid=["milk and nuts"])
    assert names and not names & {"Pesto Gnocchi", "Pad Thai", "Cheese Omelette", "Mushroom Risotto"}
    assert "warnings" not in rina.run("find_recipes", D(1), guest_avoid=["milk and nuts"])
    assert rina.items() == {}


def test_prompt_has_bonus_rules():
    prompt = NB_GRAPH["build_system_prompt"](D(8), "x")
    assert "get_family_memory" in prompt and "ask first" in prompt and "don't say that you noted it" in prompt


# The graph cell, with a model that is never called (for the prompt test above).
class _NoModel:
    def bind_tools(self, tools, **kwargs):
        return self


def _load_graph_cell():
    import langchain.chat_models
    original = langchain.chat_models.init_chat_model
    langchain.chat_models.init_chat_model = lambda name: _NoModel()
    try:
        return load("context", "model", "helpers", "tools", "graph",
                    checkpointer=InMemorySaver(), store=InMemoryStore())
    finally:
        langchain.chat_models.init_chat_model = original


NB_GRAPH = _load_graph_cell()
