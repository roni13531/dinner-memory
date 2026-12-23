# Memory design: What's for Dinner?

The agent keeps two kinds of long-term memory: **food restrictions** and **dinners that were really eaten**. Everything else stays in the conversation.

The main rule: **the model understands the message, and the code applies the rules.** The model decides that "Adam is allergic to nuts" should be saved. It never has to remember to exclude nuts, because the recipe tool reads the Store by itself.

## 1. Food restrictions (facts)

| Question | Answer |
|---|---|
| What is it? | Something a family member can't or won't eat. Examples: Adam is allergic to nuts; Tom can't stand mushrooms. |
| What is its structure? | Namespace: `(family_id, "restrictions")`. Key: `person:ingredient`, in lower case, for example `adam:nuts`. Value: `{"person": "Adam", "ingredient": "nuts", "kind": "allergy", "said_on": "2027-03-01"}`. `kind` is `allergy` or `dislike`. |
| When is it saved? | During the conversation, when the user states a lasting restriction of a family member. The model decides, by calling the tool `save_restriction`. The code builds the key and adds the family and the date. |
| When is it read? | On every turn, in two places. The `recall` node puts the restrictions in the prompt, so the agent can talk about them. The recipe tool also reads them from the Store and removes the unsuitable dishes. |
| What happens when it changes? | Saving the same person and ingredient again replaces the old value. When the restriction is over, `remove_restriction` deletes the item. |

**Allergy and dislike are not equally dangerous.** Both are filtered by code. The difference is in deleting:

- A dislike is deleted when the user says that it changed.
- An allergy is deleted only when the user says clearly that it is over ("the doctor says Adam is no longer allergic"). "He may outgrow it" or "he ate a nut and was fine" is not enough. The agent must then say that it removed the allergy, so a mistake is noticed.

**Ingredients that are not in the recipe file.** `recipes.json` marks only seven ingredients: nuts, dairy, gluten, eggs, meat, fish and mushrooms. If someone is allergic to something else, such as sesame, the restriction is saved anyway. The recipe tool then returns a warning that the file can't confirm which dishes are safe.

## 2. Dinners (events)

| Question | Answer |
|---|---|
| What is it? | What the family really ate on one evening. Example: Tomato Pasta on March 1. |
| What is its structure? | Namespace: `(family_id, "dinners")`. Key: the date of the dinner, for example `2027-03-01`. Value: `{"date": "2027-03-01", "dish": "Tomato Pasta", "from_recipes": true}`. |
| When is it saved? | When the user says that a dinner was eaten ("we made the pasta last night"). The model decides, by calling the tool `save_dinner`. The code rejects a future date, and a recipe name that isn't in the file. A suggestion is never saved. |
| When is it read? | Only when it's needed, by a tool. The recipe tool reads the last 7 days on every search. `get_dinners` reads a range of dates when the user asks what they ate. |
| What happens when it changes? | There is one dinner per date, so a correction ("actually it was soup") replaces the old value. Dinners on other dates are kept next to each other as a history. |

**The 7 days.** A dish is blocked if it was eaten less than 7 days ago. After exactly 7 days it is allowed again: a dish from March 1 is blocked until March 7, and allowed on March 8.

**Pizza is saved too**, with `"from_recipes": false`. It was a real dinner, so it belongs in the answer to "what did we eat last week?". It doesn't affect the recipe search.

## Who does what

| Decision | Who | Why |
|---|---|---|
| Is this worth saving? | Model | It needs to understand language |
| Which family, and what is today's date? | Code (context) | The model must not choose or guess them |
| Excluding allergies, dislikes and recent dishes | Code, inside the recipe tool | A rule about safety can't depend on the model remembering it |
| A guest's diet tonight | Model passes it to the recipe tool as a parameter; the code filters | It is true for one search only, so it never reaches the Store |

**Order of tools.** In T1 the same message contains the allergy and the question. The agent must save first and search second, so tool calls run one at a time and not in parallel.

**Nothing runs after the conversation.** There is no `reflect` as in class. Both kinds of memory are stated directly in the message, and they are needed immediately. A summary at the end could also save guesses, such as a mood.

## What is not saved

1. **A guest's diet** ("my sister is vegan"). It is true for one evening. If it were saved, the family would get vegan suggestions from then on.
2. **The agent's suggestions.** Rina decides, not the agent. If the omelette were saved when it was suggested, it would be blocked for a week without being eaten.
3. **Moods and passing details** ("I'm exhausted", "I only have 10 minutes"). They are not true tomorrow.
4. **Guesses** ("everyone loved it", so they like stir-fry). One evening isn't enough to turn a dinner into a fact.
5. **Ages and the list of family members.** No rule or recipe uses them, and these are details about children. A name is saved only as part of a restriction.

## The alternative I rejected

**One profile document per family**, with a list of allergies, a list of dislikes and a list of dinners.

- Every small change rewrites the whole document. A mistake while adding a pizza could erase Adam's allergy.
- The list of dinners grows forever, and all of it is loaded each time, although only the last 7 days matter.

I also didn't use random keys, as the facts in class do. With random keys, saying "Adam is allergic to nuts" twice creates two items. Deleting one of them would leave the other, and the agent would still believe in the allergy.
