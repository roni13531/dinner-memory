# Bonus: "What do you know about us?", and a fix for ingredient words

Work in the existing `dinner-memory` repo. Run `git pull` first. Two changes: Rina can see and delete what the agent remembers, and ingredient words like "coconut milk" get the right label. Keep everything else as it is. If something here conflicts with the code or the design, stop and ask me.

Copy this file from `~/Downloads/prompt-bonus.md` to the repo root. Don't change `prompt.md`, `starter.py` or `recipes.json`.

## 1. Two new tools

- `get_family_memory()`: for "what do you know about us?" and similar questions. It returns all the saved restrictions, with the kind and the date they were said, then the total number of saved dinners and the 30 newest by dinner date. If there are more than 30, it says that `get_dinners` can show older ones. If nothing is saved, it says so. This is the only tool that may read the whole dinner history, because it runs only when the user asks.
- `delete_dinner(dinner_date)`: deletes the dinner of one ISO date, only when the user asks to delete it or says it didn't happen. It returns what was deleted. If nothing is saved on that date, it deletes nothing and says so. To correct a dinner, the agent uses `save_dinner` with the same date, which replaces it.

Both take the family from `ToolRuntime[Context]`, like the other tools.

## 2. Deleting a restriction on request

`remove_restriction` already exists. Extend its description: it is also used when the user asks directly to delete or forget a saved restriction. For an allergy, the agent then says that it removed it, and that it will no longer exclude that ingredient. "He may outgrow it" and "he ate a nut and was fine" are still not enough.

## 3. System prompt

Add short rules:

- When asked what you know or remember about the family, call `get_family_memory`, and answer only from its result. Mention that the user can ask to delete any item.
- Delete only what the user asked to delete. If it isn't clear which item they mean, ask first.
- Say only what was really saved or deleted. If the user liked a dish, don't say that you noted it.

## 4. Ingredient words

Now `to_label` takes the first word it knows, so "coconut milk" becomes `dairy` and a coconut allergy would be saved as the wrong allergy. "Soy milk", "oat milk" and "cocoa butter" have the same problem. The rule should be:

- In a plant product (such as coconut, soy, oat, rice, almond, cashew, peanut or cocoa, followed by milk, butter, cream, yogurt or cheese), the second word does not mean `dairy`. The plant word decides: almond milk and peanut butter are `nuts`.
- If the plant word has no label, save the ingredient as given, for example `coconut milk`.
- If the text really contains more than one label ("milk and nuts"), `save_restriction` saves nothing and asks the model to save each ingredient separately. `remove_restriction` does the same. In `guest_avoid`, exclude all the labels.
- When `save_restriction` saves an ingredient that isn't a label in the recipe file, its result says that the file can't confirm which dishes are safe, and that the agent must tell the user.

Everything that worked before must still work: walnuts, peanuts, pine nuts, cheese, chicken stock, eggplant.

## 5. Notebook

- Add the changes to the existing cells. After T8, add a text cell: **Stop here and take the screenshot of the `store` table in Supabase before you go on. The bonus tests change the Store.**
- Then add four bonus tests, one cell each, in the same style as T1 to T8, all on 2027-03-08:

| # | family | message |
|---|---|---|
| B1 | rina | What do you know about us? |
| B2 | rina | Please forget the pizza from March 2. |
| B3 | rina | What did we have for dinner last week? |
| B4 | dan | My daughter Noa is allergic to coconut milk. What can I make in 20 minutes? |

- T1 to T8 stay exactly as they are. Don't put expected answers or special cases for the tests in the code or the system prompt.
- Clear all the outputs, because I will run the whole notebook again.

## 6. Design, README and local tests

- `memory-design.md`: add the bonus (see and delete), the new rule for ingredient words, and a section "What changed while I worked, and why": the bonus was added after the first full run, and the ingredient rule was fixed because a check after that run showed that "coconut milk" was saved as `dairy`. Update any sentence that is no longer true. The namespaces, keys and fields don't change.
- `README.md`: update the description and the files, and say that the results table belongs to the run before the bonus and will be replaced after the new run.
- Add local tests for both new tools (including an empty Store, a missing date, more than 30 dinners, and `dan` not seeing or deleting `rina`'s items), and for all the ingredient words above. The existing tests must still pass. If one needs to change, tell me which and why.

## 7. Stop

Run all the tests and scan for secrets. Show me the changed files, the test results and anything you weren't sure about. **Don't commit or push until I approve.**
