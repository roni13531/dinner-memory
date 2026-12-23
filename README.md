# What's for Dinner? An agent with memory

A LangGraph agent, in a Google Colab notebook, that helps a family choose dinner and remembers them between conversations.

It keeps two kinds of long-term memory in a Postgres Store (Supabase):

- **Food restrictions**: allergies and dislikes of family members. The recipe tool reads them and removes unsuitable dishes by code.
- **Dinners that were really eaten**: a dish eaten less than 7 days ago is not suggested again, and the agent can answer "what did we eat last week?".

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

Each test prints the answer, the tool calls with their results, and what the Store holds for the family.

## Files

- `dinner-memory.ipynb`: the agent and the tests T1 to T8.
- `starter.py`, `recipes.json`: the given starter code and recipe file.
- `memory-design.md`: the approved memory design.
- `prompt.md`: the instructions used to build this.
- `tests/test_rules.py`: local checks of the rules, with no API key, no database and no model calls.

To run the local checks:

```bash
python3 -m venv .venv
.venv/bin/pip install langgraph langchain langchain-openai pytest
.venv/bin/python -m pytest -q
```

## Notes

The code was written with Claude Code instead of Codex, because the Codex quota had run out.

T1 to T8 have not been run against the real model and database yet.
