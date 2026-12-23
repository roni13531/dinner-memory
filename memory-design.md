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
| What happens when it changes? | Saving the same person and ingredient again replaces the old value. When the restriction is over, or when the user asks to delete or forget it, `remove_restriction` deletes the item. |

**Allergy and dislike are not equally dangerous.** Both are filtered by code. The difference is in deleting:

- A dislike is deleted when the user says that it changed, or asks to delete it.
- An allergy is deleted only when the user says clearly that it is over ("the doctor says Adam is no longer allergic"), or asks directly to delete or forget it. "He may outgrow it" or "he ate a nut and was fine" is not enough. The agent must then say that it removed the allergy, and that it will no longer exclude that ingredient, so a mistake is noticed.

**Ingredients that are not in the recipe file.** `recipes.json` marks only seven ingredients: nuts, dairy, gluten, eggs, meat, fish and mushrooms. If someone is allergic to something else, such as sesame, the restriction is saved anyway. `save_restriction` then says that the file can't confirm which dishes are safe, and the agent must tell the user. The recipe tool returns the same warning on every search.

**Ingredient words.** The code turns an ingredient into one of the seven labels when it can: walnuts, peanuts and pine nuts are `nuts`, cheese is `dairy`, chicken stock is `meat`. Anything else, such as eggplant, is saved as given.

- In a plant product (coconut, soy, oat, rice, almond, cashew, peanut or cocoa, followed by milk, butter, cream, yogurt or cheese), the second word does not mean `dairy`. The plant word decides: almond milk and peanut butter are `nuts`.
- If the plant word has no label, the ingredient is saved as given: `coconut milk`, with the warning above.
- If the text really contains more than one label ("milk and nuts"), `save_restriction` and `remove_restriction` do nothing and ask the model to call again for each ingredient. A guest's `guest_avoid` excludes all the labels it contains.

## 2. Dinners (events)

| Question | Answer |
|---|---|
| What is it? | What the family really ate on one evening. Example: Tomato Pasta on March 1. |
| What is its structure? | Namespace: `(family_id, "dinners")`. Key: the date of the dinner, for example `2027-03-01`. Value: `{"date": "2027-03-01", "dish": "Tomato Pasta", "from_recipes": true}`. |
| When is it saved? | When the user says that a dinner was eaten ("we made the pasta last night"). The model decides, by calling the tool `save_dinner`. The code rejects a future date, and a recipe name that isn't in the file. A suggestion is never saved. |
| When is it read? | Only when it's needed, by a tool. The recipe tool reads the last 7 days on every search, by their date keys. `get_dinners` reads a range of dates when the user asks what they ate. `get_family_memory` is the only tool that reads the whole history, because it runs only when the user asks what the agent knows. |
| What happens when it changes? | There is one dinner per date, so a correction ("actually it was soup") replaces the old value with `save_dinner`. When the user asks to delete a dinner, or says it didn't happen, `delete_dinner` deletes that date. Dinners on other dates are kept next to each other as a history. |

**The 7 days.** A dish is blocked if it was eaten less than 7 days ago. After exactly 7 days it is allowed again: a dish from March 1 is blocked until March 7, and allowed on March 8.

**Pizza is saved too**, with `"from_recipes": false`. It was a real dinner, so it belongs in the answer to "what did we eat last week?". It doesn't affect the recipe search.

## Seeing and deleting the memory

The family can ask "What do you know about us?". The agent calls `get_family_memory`, which returns all the restrictions, with their kind and the date they were said, and the number of saved dinners with the 30 newest. If there are more, it says that `get_dinners` can show older ones. The agent answers only from this result, and mentions that any item can be deleted.

To delete, the agent uses `remove_restriction` for a restriction and `delete_dinner` for the dinner of one date. It deletes only what the user asked for, asks first if it isn't clear which item they mean, and says what was really deleted. It never says that it noted something it didn't save, such as "everyone loved it".

## Who does what

| Decision | Who | Why |
|---|---|---|
| Is this worth saving? | Model | It needs to understand language |
| Which family, and what is today's date? | Code (context) | The model must not choose or guess them |
| Excluding allergies, dislikes and recent dishes | Code, inside the recipe tool | A rule about safety can't depend on the model remembering it |
| A guest's diet tonight | Model passes it to the recipe tool as a parameter; the code filters | It is true for one search only, so it never reaches the Store |
| Which item to delete | Model, only when the user asks; it asks first if it isn't clear | The user owns the memory |
| The label of an ingredient word | Code | "Coconut milk" must not become a dairy allergy because the model wrote "milk" |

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

## What changed while I worked, and why

1. **The bonus: seeing and deleting the memory.** It was added after the first full run of T1 to T8. Two tools were added (`get_family_memory` and `delete_dinner`), `remove_restriction` is now also used when the user asks to delete a restriction, and the prompt has three new rules. The namespaces, keys and fields did not change.
2. **The rule for ingredient words.** A check after the first full run showed that "coconut milk" was saved as `dairy`: the code took the first word it knew, and "milk" is a dairy word. A coconut allergy would have been saved as the wrong allergy, and dishes with coconut would not have been excluded. Now the plant word decides, an ingredient without a label is saved as given, and a text with two labels is not saved at all.
