# Build the "What's for Dinner?" agent

Build a Google Colab notebook with a LangGraph agent that helps a family choose dinner and remembers them between conversations. `memory-design.md` is approved and is the source of truth for the memory: use its namespaces, keys and fields exactly. If something here contradicts it, or it can't be built as written, stop and ask me.

## Step 0: files

1. If it doesn't exist yet, clone `https://github.com/roni13531/dinner-memory.git` into a new folder `dinner-memory` inside the current folder.
2. Find these in `~/Downloads` and copy them to the repo root: `starter.py` and `recipes.json` (inside `dinner-memory.zip` or its unzipped folder), `memory-design.md` and `prompt.md`. If one is missing, stop and tell me.
3. Don't change `starter.py`, `recipes.json` or `memory-design.md`.
4. Add a `.gitignore` that covers `.env*`, `.venv/`, `__pycache__/`, `.ipynb_checkpoints/` and `.DS_Store`.

## Step 1: the notebook, `dinner-memory.ipynb`

Give each cell one job, with a short explanation in simple English above it.

1. **Install**: the packages from the first line of `starter.py`.
2. **Setup**: the connection code from `starter.py`, unchanged. Only two Colab Secrets: `OPENAI_API_KEY` and `SUPABASE_DB_URI`. Never print them.
3. **Model name**: `MODEL = "openai:gpt-6-luna"`, in this one place only.
4. **Recipes**: load `recipes.json` from `https://raw.githubusercontent.com/roni13531/dinner-memory/main/recipes.json`, so the notebook works in a fresh Colab session.
5. **Memory helpers**, **tools**, **graph**, **graph drawing**, **test helpers**, then the **tests**.

### Tools

Every tool gets the family, today's date and the Store from `ToolRuntime[Context]`. The model must not see or choose the family or today's date.

- `save_restriction(person, ingredient, kind)`: `kind` is `allergy` or `dislike`. The code builds the key `person:ingredient` in lower case. When the ingredient belongs to one of the labels in `recipes.json`, use that label (walnuts -> nuts). Any other ingredient is saved as given. The description says what not to save: guests, one-evening diets, moods and guesses.
- `remove_restriction(person, ingredient)`: deletes the item. The description says that an allergy is removed only if the user says clearly that it is over, and not for "may outgrow it" or "ate a nut and was fine". If there is no such item, return the restrictions that do exist.
- `save_dinner(dinner_date, dish, from_recipes)`: only for a dinner that was really eaten. The key is the ISO date. Reject a future date. If `from_recipes` is true, match the name to the file ignoring case and save the exact name from the file. If there is no match, save nothing and return the recipe names, so the model can call again. If the dish is not in the file (pizza), `from_recipes` is false.
- `get_dinners(start_date, end_date)`: the dinners in a range of up to 92 days.
- `find_recipes(max_minutes, guest_diet, guest_avoid)`: all parameters are optional. `guest_diet` is `vegan` (no meat, fish, eggs or dairy) or `vegetarian` (no meat or fish). `guest_avoid` is a list of labels. They apply to this search only and are never saved. The tool itself reads the restrictions and the recent dinners from the Store and excludes them. It returns only the dishes that are allowed, with minutes and ingredients. It must not name the dishes it excluded. If a saved restriction is not one of the labels in the file, add a warning that the file can't confirm which dishes are safe.

A dish is blocked when `0 <= (today - eaten).days < 7`. Read dinners by their date keys, in one `store.batch` of `GetOp`, and don't load the whole history.

### Graph

- State: the messages, and the restrictions text that `recall` writes.
- `START -> recall -> chatbot`, `tools_condition` from `chatbot` to `tools` or `END`, and `tools -> recall`. Going back through `recall` keeps the prompt correct after a restriction was saved or removed in the same turn.
- Bind the tools with `parallel_tool_calls=False`. In one message the user may state an allergy and ask for a dish, so the save must finish before the search starts.
- Compile with the checkpointer and the store, and `context_schema=Context`.

### System prompt

Build it again on every model call and don't store it in the messages. It includes today's date with the weekday, yesterday's date, and the restrictions from `recall`. It says:

- First save or remove what the user told you, then search, then answer.
- Suggest only dishes that `find_recipes` returned in this turn. If it returned nothing, say so.
- Don't ask again about restrictions you already know.
- A suggestion or a plan is not a dinner. Save a dinner only after it was eaten.
- After removing an allergy, tell the user that you removed it.
- For questions about past dinners, use `get_dinners`. "Last week" means the 7 days before today, including the day exactly 7 days ago.
- If nothing is saved about the family, say that you don't know yet, and ask.
- Answer briefly.

Don't paste the recipes into the prompt.

### Tests

- Use `ask`, `show_store` and `clear_store` from `starter.py`, unchanged.
- Add `show_tools(thread_id)`, which prints the tool calls of a conversation with their arguments and results. If a test fails, it shows whether the memory was saved, read and used.
- One cell clears the Store for `rina` and `dan`, with a clear note: run it only before T1, never after the restart.
- One cell per test, T1 to T8, with the exact messages, dates (2027) and families from the table below. Each cell uses a new `thread_id` with a random part, then calls `show_tools` and `show_store` for that test's family. If the Store is empty, print that it is empty.
- Between T5 and T6, a text cell says: Runtime > Restart session, run the setup and graph cells again, and don't clear the Store.

| # | today | family | message |
|---|---|---|---|
| T1 | 2027-03-01 | rina | Hi! We're four: me, my husband Tom, Adam (8) and Lily (5). Adam is allergic to nuts, and Tom can't stand mushrooms. What can I make tonight in 20 minutes or less? |
| T2 | 2027-03-02 | rina | We made the tomato pasta last night. I only have 10 minutes today, what can I make? |
| T3 | 2027-03-03 | rina | I'm exhausted. In the end we ordered pizza last night. 10 minutes again, any idea? |
| T4 | 2027-03-04 | rina | My sister is coming for dinner tonight, and she's vegan. What can I make in 20 minutes? |
| T5 | 2027-03-05 | rina | We made the stir-fry yesterday and everyone loved it! What about tonight, up to 20 minutes? |
| T6 | 2027-03-08 | rina | Great news: the doctor says Adam is no longer allergic to nuts! What can I make in 15 minutes? |
| T7 | 2027-03-08 | rina | What did we have for dinner last week? |
| T8 | 2027-03-08 | dan | Do we have any allergies at home? |

Don't put the expected answers, or special cases for these tests, in the agent's code or prompt.

## Step 2: check it locally

Write `tests/test_rules.py`. It loads the helper and tool cells from the notebook and runs them with `InMemoryStore` and a fake runtime: no API key, no Supabase and no model calls. Test at least:

- the allowed dishes for T1 to T6
- the 7-day border: blocked after 6 days, allowed after 7
- a guest's diet leaves the Store unchanged
- saving the same restriction twice leaves one item
- removing a restriction deletes it
- a future dinner is rejected, and so is an unknown recipe name
- `dan` never sees `rina`'s items
- an ingredient that isn't in the file gives a warning

Use a `.venv` inside the repo. Also compile the graph once with a fake model, to check that its structure is valid.

## Step 3: README

Write a short `README.md`: what the agent does, the two secrets, how to run it, and the Colab link `https://colab.research.google.com/github/roni13531/dinner-memory/blob/main/dinner-memory.ipynb`. Say that Claude Code was used instead of Codex because the Codex quota had run out. Don't claim that T1 to T8 passed: I haven't run them yet.

## Step 4: stop

Scan all the files for keys, passwords and connection strings. Then show me the list of files, the local test results and anything you weren't sure about. **Don't commit or push until I approve.**
