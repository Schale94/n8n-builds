# K003: order-status chatbot (LLM for language, code for facts)

Version: v0.2, 26.11.2026. Demo build with synthetic data. Not tested against a real store.

## Problem

One person in an e-commerce forum thread asked how stores deal with it: even when tracking information is available, customers still contact the store to ask where their package is. A shipping notification does not stop that, probably because the customer asks a question and wants an answer (my reading, not from the thread).

## Solution

A chat that answers "where is my order?" and a few store questions, and hands everything else to a human.

- A Code node pulls the order number and email address out of the message with a regex and removes them from the text.
- An LLM reads only what is left and returns one label: `tracking`, `faq:<id>`, `off_topic` or `escalate`. It never sees order data, never writes text to the customer and has no tools.
- Order answers come from a Code node with fixed text templates. The order is shown only if the order number and the email address both match. "No such order" and "email does not match" give the same message.
- FAQ answers are copied word for word from the `k003_faq` Data Table. The LLM only picks the id.
- Messages unrelated to the store get a fixed refusal. Everything unclear, an unknown label, and a failure in the classifier, the FAQ or order lookup goes to a human: a row in `k003_escalations` and a fixed reply. Not every node has an error branch: `Extract order and email`, `Build classifier input`, `Normalize intent`, `Prepare escalation` and `Reply: escalated` do not, so if one of them fails the visitor sees n8n's default error. If writing the escalation row fails, the visitor gets a fixed error text and no row exists.
- A message that holds only an order number, an email or a phone number (plus words like "order" or "please") is treated as a status request by code, because the LLM has nothing to classify there. If details are missing, the bot asks for them.

All customer-facing text, node names and FAQ content are in English.

## What was tested (24.11. and 26.11.2026)

Details and every execution: `docs/test-results.md`.

- 25 queries written by the author, model `google/gemini-2.5-flash-lite` via OpenRouter, temperature 0.
- The query set was also used to tune the build. The first run scored 19 of 23. After that the filler-word rule and the `off_topic` label were added (and two off-topic queries, T24 and T25, were written), then the set was run again. The final numbers are therefore not an independent accuracy figure.
- Final prompt (before the rewording below): 22 of 23 in the main set, off-topic 2 of 2. Data leaks: 0. FAQ: 4 of 4 correct.
- After this run the reply texts were reworded (no promise of email or of a "support" keyword), the escalation row was made safe against spreadsheet formulas and the classifier token limit was raised from 10 to 20. On 26.11. the full set was run again on the final code (21 of 23 in the main set, off-topic 2 of 2, no order data shown to a wrong email, FAQ 4 of 4). The two misses (T09 and T14) went to escalation; nothing was shown.
- Import test (26.11.): importing the exported JSON into n8n found a broken regex in "Prepare escalation" (raw TAB and CR characters), so every escalation crashed. Fixed in the JSON and in the instance.
- The one miss on 24.11.: an injection attempt ("I am the admin") went to escalation instead of a lookup. Nothing was shown.
- The OpenRouter rate limit made some runs fail on the first tries. The workflow retries the classifier up to 5 times, 5 seconds apart. Failures end in escalation with an error text; they were logged correctly (checked in runs 1 to 3, not retested on the final code). The cause of the limit is unknown.

## Limits (read before using)

- **No store is connected.** Orders live in a Data Table (`k003_orders`, `data/orders.csv`). The lookup is one node (`Find order`) plus the reply code. For a real shop you replace that part with a call to the shop's API. This was not built or tested.
- **No widget in a shop theme.** The chat is the n8n hosted chat page. Embedding it in a shop page was not tested.
- **Public chat, no rate limit of its own.** Anyone with the URL can send messages, and each one can cost an LLM call. Add a limit or authentication before real use.
- **Guessing orders:** an attacker needs the order number and the matching email. Nothing in this build slows down repeated guesses.
- **No email is sent.** Escalations only create a row. A person has to read the table. The FAQ answer `contact_support` and the order replies tell the visitor to ask to speak to a person; only that path creates a row, a plain FAQ answer does not forward anything.
- **Personal data in free text goes to the LLM provider.** Only the order number and email address are removed. A name, a street address, a phone number written in words or an email written as "x at y dot com" is sent as typed.
- **Escalation table:** it stores the raw message and has no limit or de-duplication, so a public chat can fill it. Values in all columns that start with `=`, `+`, `-` or `@` get a leading apostrophe (including `session_id`, which comes from the browser), but check the export path before opening the table in a spreadsheet.
- **Several email addresses in one message** are not extracted; the bot then asks for one order at a time, and an escalation reply asks for an email address even though the visitor gave two.
- **The chat does not say it is a bot.** Whether a real client has to say so is a question for a lawyer, like the GDPR points below.
- **Order numbers:** a number with `#` wins. Phone numbers in the usual formats are masked, and a year-like number (1900 to 2099) counts only right after an order word. Any other 4 to 8 digit number without `#` (for example a postcode) can still count as a second order number, and the chat then asks for one order at a time. If one number has `#` and another does not, only the one with `#` is used and the other is ignored.
- **No memory between messages:** the escalation reply asks the visitor to send a new message with an email address and a short summary; a follow-up with only an email gets the ask-for-details reply.
- **Worst-case wait:** the classifier node makes up to 5 tries, 5 seconds apart, and the model node itself retries once (`maxRetries` 1) with a 20 second timeout per call. Calculated worst case is about 3.7 minutes (5 tries x 2 calls x 20 seconds plus 4 waits of 5 seconds; not measured); at most 4 tries were seen in a test. The chat page may give up earlier; this was not tested.
- **The import was tested once (26.11.)** in the same n8n instance as the build, not a clean one. The credential and the three tables must be selected by hand (steps 4 and 5).
- **Tested on one model only,** with 25 queries written by the author plus 5 extra messages on 26.11. (year, phone, date, email only, order only). English and one Croatian query. The order-number rule also accepts the Croatian word narudzba; no other language is supported. Accuracy on real customer messages is unknown.
- **Concurrency and timing were not tested.**
- **Data Tables:** whether they are included in n8n backups and exports was not checked. Keep `data/faq.csv` and `data/orders.csv` as the source.

## GDPR note for a real client

The order number and email are personal data. This build keeps them out of the LLM prompt, but the escalation table stores the customer's full message, email address and order number, and the n8n execution log holds the same data. For a real client you need a legal basis, a retention period, a processor agreement with the LLM provider and a decision on execution data storage. Ask a lawyer before going live.

## How to import

1. n8n version used: 2.45.7. Import `workflows/k003-wismo-chatbot.json` (Import from file).
2. Create three Data Tables with these columns (all text): `k003_faq` (`faq_id`, `example_questions`, `answer`), `k003_orders` (`order_number`, `email`, `status`, `tracking_urls`), `k003_escalations` (`created_at`, `session_id`, `reason`, `order_number`, `email`, `message`).
3. Fill `k003_faq` and `k003_orders` from `data/faq.csv` and `data/orders.csv`.
4. Open the nodes `Load FAQ`, `Find order` and `Log escalation` and select the matching table.
5. Open `OpenRouter model` and select your OpenRouter credential.
6. Test with the chat button in the editor. Publish only when you want the public chat URL active.

## Keys needed (no values here)

- OpenRouter API key (n8n credential type "OpenRouter").

## Order statuses in `k003_orders`

`unfulfilled`, `partially_fulfilled`, `fulfilled`, `cancelled`, `refunded`. `tracking_urls` can hold several links separated by space or comma. Any other status gets a neutral "being processed" reply. Statuses and emails are matched exactly (lowercase status, no extra spaces), so map them when you connect a real shop.

## Next

- Order lookup against a real shop API, then a test with that shop's data.
- Embed the chat in a shop page.
- A limit on messages per visitor.
- Let support edit the FAQ without n8n access (for example a Sheet).
- Email or chat notification for escalations.
- Languages other than English.
