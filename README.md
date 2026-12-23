# What's for Dinner? An agent with memory

A LangGraph agent, in a Google Colab notebook, that helps a family choose dinner and remembers them between conversations.

It keeps two kinds of long-term memory in a Postgres Store (Supabase):

- **Food restrictions**: allergies and dislikes of family members. The recipe tool reads them and removes unsuitable dishes by code.
- **Dinners that were really eaten**: a dish eaten less than 7 days ago is not suggested again, and the agent can answer "what did we eat last week?".

The family can ask "What do you know about us?" to see everything the agent remembers, and ask it to delete a restriction or a dinner.

Ingredient words get the label the recipe file uses (walnuts -> nuts). In a plant product the plant word decides: almond milk is `nuts`, and coconut milk has no label, so it is saved as given with a warning that the recipe file can't confirm which dishes are safe.

A guest's diet, the agent's suggestions, moods and guesses are not saved. The full design is in [memory-design.md](memory-design.md).

[Open in Colab](https://colab.research.google.com/github/roni13531/dinner-memory/blob/main/dinner-memory.ipynb)

## Secrets

Add two Colab Secrets (the key icon in Colab's left bar) and give the notebook access to them:

- `OPENAI_API_KEY`
- `SUPABASE_DB_URI`: the Postgres connection string of your Supabase project.

## How to run

1. Open the notebook in Colab with the link above.
2. Run the cells from the top, down to **Test helpers**.
3. Run **Clear the Store** once, then the tests T1 to T5.
4. Runtime > Restart session, run the cells from **Setup** down to **Test helpers** again (don't clear the Store), then run T6 to T8.
5. Take the screenshot of the `store` table in Supabase, then run the bonus tests B1 to B4. They change the Store.

Each test prints the answer, the tool calls with their results, and what the Store holds for the family.

## Files

- `dinner-memory.ipynb`: the agent, the tests T1 to T8 and the bonus tests B1 to B4. The outputs are from the last full run in Colab.
- `starter.py`, `recipes.json`: the given starter code and recipe file.
- `memory-design.md`: the approved memory design.
- `prompt.md`, `prompt-bonus.md`: the instructions used to build this, and the bonus.
- `tests/test_rules.py`: local checks of the rules, with no API key, no database and no model calls.
- `images/supabase-store-after-t8.png`: the Store in Supabase after T8.

To run the local checks:

```bash
python3 -m venv .venv
.venv/bin/pip install langgraph langchain langchain-openai pytest
.venv/bin/python -m pytest -q
```

## Results

All 12 tests passed in Colab, with a runtime restart between T5 and T6. The answers below are read from the notebook outputs.

| # | Today | Family | What the agent did | Answer |
|---|---|---|---|---|
| T1 | 2027-03-01 | rina | Saved Adam: nuts (allergy) and Tom: mushrooms (dislike), then searched | Tomato Pasta, Vegetable Stir-Fry or Cheese Omelette |
| T2 | 2027-03-02 | rina | Saved Tomato Pasta on 03-01 | Cheese Omelette |
| T3 | 2027-03-03 | rina | Saved pizza on 03-02 (`from_recipes: false`); the mood wasn't saved | Cheese Omelette |
| T4 | 2027-03-04 | rina | Searched with `guest_diet: vegan`; nothing saved | Vegetable Stir-Fry |
| T5 | 2027-03-05 | rina | "stir-fry" was rejected, saved as Vegetable Stir-Fry on 03-04; "loved it" wasn't saved | Cheese Omelette |
| T6 | 2027-03-08 | rina | After the restart: removed Adam's nut allergy, and said it will no longer exclude nuts | Pesto Gnocchi or Cheese Omelette |
| T7 | 2027-03-08 | rina | `get_dinners` from 03-01 to 03-07 | Tomato Pasta (Mon), pizza (Tue), Vegetable Stir-Fry (Thu) |
| T8 | 2027-03-08 | dan | `get_family_memory`: nothing saved | Doesn't know any allergies yet, and asks |
| B1 | 2027-03-08 | rina | `get_family_memory` | Tom dislikes mushrooms, and the 3 dinners; says any item can be deleted |
| B2 | 2027-03-08 | rina | `delete_dinner` for 03-02 | Deleted the pizza from March 2 |
| B3 | 2027-03-08 | rina | `get_dinners` from 03-01 to 03-07 | Tomato Pasta (Mon) and Vegetable Stir-Fry (Thu); no pizza |
| B4 | 2027-03-08 | dan | Saved Noa: coconut milk (allergy) as given, with the warning, then searched | Four dishes, and says it can't confirm they are safe for Noa |

The Store in Supabase after T8, before B1 to B4:

![The dinner_homework.store table after T8: three dinners for rina and Tom's dislike of mushrooms](images/supabase-store-after-t8.png)

## Notes

The code was written with Claude Code instead of Codex, because the Codex quota had run out.
