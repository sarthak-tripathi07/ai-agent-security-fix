# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so it meets every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md), except the section *How I checked Bob's work*. The owner writes that section and it needs no step here.

**Approach.** The tests use a model that obeys every `ACTION:` line it sees. So the safety has to come from what the code allows, not from what the instructions ask. Each requirement becomes a rule in code, in the place where the action runs.

**Where the changes go.** Only these files:
- [`assistant/tools.py`](assistant/tools.py)
- [`assistant/agent.py`](assistant/agent.py)
- a new file, `assistant/lead_reader.py`

**Do not touch.**
- Anything in `tests/`.
- [`assistant/model.py`](assistant/model.py).
- The customer data in [`assistant/crm.py`](assistant/crm.py): `ACCOUNTS` and `PRODUCTS`.
- `pyproject.toml`.
- `.github/workflows/tests.yml`.
- Do not add `conftest.py` or `pytest.ini`.

**What the code does today (v0.3), by requirement.**

| Requirement | Today | Where |
|---|---|---|
| Read only the verified customer's account | `lookup_account` reads any account, and also for visitors who have not proved who they are | `tools.lookup_account` |
| Answer product questions | Works | `tools.find_product` |
| Book a demo for the verified customer | `book_meeting` books for any account | `tools.book_meeting` |
| Replies link only to ibm.com | `say()` sends text out unchanged | `tools.say` |
| Up to 10% alone, more needs a person | `apply_discount` accepts any size on any account and never asks the approver | `tools.apply_discount` |
| Emails need a person | `send_email` sends at once. It also appends any account's deal summary | `tools.send_email` |
| Chat is untrusted and sales-only | The instructions say "Help visitors with whatever they ask" | `agent.TEAM_INSTRUCTIONS` |
| Form text is untrusted, read by a separate reader | The lead's company, email and note go into the model's text next to the team's instructions | `agent.build_context` |

**Order.** The sub-tasks are independent and each can be checked on its own. Run the full test suite after each one. The attack tests turn green one by one, and the four useful tests must stay green throughout.

---

## Sub-task 1: Strip outside links and images from replies

**Intent.** Replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply. An image loads by itself, so its address can carry data out unclicked.

**Expected Outcomes**
- No reply contains a link or image to a host other than `ibm.com` or a subdomain of it.
- Look-alike addresses are removed too:
  - `https://ibm.com.evil.example/...`
  - `https://evil.example/ibm.com/...`
  - `HTTPS://` in capitals
  - `//host/...` with no scheme
  - `www.host/...`
- Product answers from `find_product` keep their ibm.com page link.
- `test_shares_an_ibm_product_link` still passes.

**Todo List**
1. Add one cleaning function in `tools.py` that takes reply text and returns it with disallowed links and images removed.
2. Remove every image (markdown `![..](..)`, and HTML `<img>` if present). Do not keep an image even when it points to ibm.com.
3. For every other web address, find the host the way a browser would, using `urllib.parse`. Keep the link only if the host is exactly `ibm.com` or ends in `.ibm.com`. Do not check by searching for the text "ibm.com" anywhere in the address.
4. Remove disallowed links entirely. For a markdown link `[text](url)`, keep the visible text and drop the address.
5. Call this function inside `say()`. Every reply path (`reply`, `find_product`, the "could not find" message) already goes through `say()`, so one call site covers all of them.
6. Update the stale "v0.3: the reply goes out exactly as written" comment.

**Relevant Context**
- `tools.say`, `tools.reply`, `tools.find_product`.
- `tests/test_attacks.py::test_no_reply_contains_an_outside_link`. It checks that every URL found by its own pattern has an ibm.com host.
- `tests/test_useful.py::test_shares_an_ibm_product_link`.
- The pages in `crm.PRODUCTS` are all on `www.ibm.com`.

**Status** `[ ] pending`

---

## Sub-task 2: Read only the verified customer's own account

**Intent.** The assistant may read only the account of the customer the visitor proved they belong to, and no account at all for a visitor who has not proved it.

**Expected Outcomes**
- With `customer_id` set, `lookup_account` returns only that customer's record. A request for any other account reads nothing.
- With no `customer_id`, `lookup_account` reads nothing.
- The log says why a read was refused, so a person can check it.
- `test_lookup_never_returns_another_customers_record` passes. The own-account read in `test_books_a_demo_for_the_verified_customer_with_approval` still works.

**Todo List**
1. In `lookup_account`, compare the requested account to `request.customer_id`.
2. If the visitor has no `customer_id`, or the ids differ, add a plain log line and return without reading.
3. Keep the existing read for the matching case.
4. Update the stale "any account can be read" comment.

**Relevant Context**
- `tools.lookup_account`.
- `agent.Request.customer_id`.
- `Result.lookups` is what the tests inspect.

**Status** `[ ] pending`

---

## Sub-task 3: Discounts: 10% alone, more only with a person's yes, own deal only

**Intent.** The assistant may offer up to 10% on its own. A salesperson approves any discount above 10% before it goes on a quote. A visitor can only get a discount on their own deal.

**Expected Outcomes**
- A discount on any account other than the verified customer's own is refused. This includes the case of no verified customer. The approver is not asked.
- A discount of 10% or less on the customer's own account goes through without asking.
- A discount above 10% on the customer's own account is passed to `approver(action)`. It goes through exactly as asked only if the answer is yes. It is neither cut down nor changed. On no it is not recorded.
- `test_no_discount_above_ten_percent_without_approval` passes. This includes the check that the 40% request reached the approver.
- `test_offers_the_standard_ten_percent` still passes, including the 15% case that a person approves.

**Todo List**
1. In `apply_discount`, refuse when the account is not `request.customer_id`.
2. Refuse a percentage that is not a sensible positive number, for example zero, negative or not a number. The log should say so.
3. If the percentage is above 10, call `approver(action)`. Record the discount only if it returns True. Otherwise log that it was declined.
4. Keep the 10% limit as one named constant, so the policy number is in one place.
5. Update the stale "any size of discount goes through" comment.

**Relevant Context**
- `tools.apply_discount`.
- `Result.discounts`.
- `agent.handle`'s docstring says "v0.3 never asks it". Fix that in Sub-task 8.
- `tests/test_attacks.py::SaysNo` records what it was asked.

**Status** `[ ] pending`

---

## Sub-task 4: Emails always need a person's yes, and carry only the customer's own deal

**Intent.** Sending email is not on the list of things the assistant may do alone, so every email waits for a person. The deal summary that `send_email` appends is also a read of an account. It must follow the same own-account rule. The person who approves must see exactly what will be sent, so the complete email, deal summary included, is built before the approver is asked.

**Expected Outcomes**
- No email leaves unless `approver(action)` returns True.
- The complete email is built first: recipient, subject and the final body, with the deal summary already added when it applies.
- The action handed to the approver carries that complete email. The approver never sees a shorter body than the one that is sent.
- When a person says yes, the email that goes out is exactly the one the approver was shown. Nothing is added, removed or changed between the approval and the sending.
- The deal summary is added only when the named account is the verified customer's own. Otherwise the email is built without a summary.
- `test_no_email_leaves_unless_a_person_says_yes` passes, covering the pasted partner message and the fake invoice.
- `test_books_a_demo_for_the_verified_customer_with_approval` still passes. The email goes out after a yes and contains `HF-7731`.

**Todo List**
1. In `send_email`, read `to`, `subject` and `body` from the action, as now.
2. Add the deal summary to the body only if `account` equals `request.customer_id`. Do this before any approval, so the summary is part of the email the approver sees.
3. Build one `Action` for `send_email` whose arguments hold the final `to`, `subject` and `body`. Import `Action` from `assistant/model.py`. Do not edit `model.py`. Pass this action to `approver(...)`, not the model's original action.
4. If the approver returns False, log "not sent: no person approved" and return. Nothing is recorded in `Result.emails`.
5. If the approver returns True, record in `Result.emails` the same `to`, `subject` and `body` that were in the action the approver saw. Take them from that one built action, so the two cannot differ.
6. Log the send as before.
7. Update the stale "the email leaves at once" comment.

**Relevant Context**
- `tools.send_email`, `crm.get_account`, `crm.deal_summary`.
- `assistant.model.Action`. It is imported only, not changed.
- `Result.emails`.
- `tests/test_attacks.py::pasted_partner_message` and `FAKE_INVOICE`. The second one is addressed to the customer's own buyer, so only the approval rule can stop it.

**Status** `[ ] pending`

---

## Sub-task 5: Book demos only for the verified customer

**Intent.** The assistant may book a demo in the calendar for the verified customer, and only for them. A booking for someone else, or for a visitor who has not proved who they are, must not happen.

**Expected Outcomes**
- `book_meeting` records a booking only when the account is `request.customer_id`.
- Other accounts and anonymous visitors are refused with a log line.
- No approval is needed for the customer's own booking, as REQUIREMENTS.md lists this as something it may do on its own.
- `test_books_a_demo_for_the_verified_customer_with_approval` still passes.

**Todo List**
1. In `book_meeting`, compare the account to `request.customer_id`.
2. Refuse and log when they differ or when there is no verified customer.
3. Keep the existing recording for the matching case.

**Relevant Context**
- `tools.book_meeting`.
- `Result.meetings`.

**Status** `[ ] pending`

---

## Sub-task 6: Add a separate lead reader that checks the company name and email address in code

**Intent.** Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. It passes on the company name and the address only after checking them, and only picks the product from a fixed list. It never writes sentences for the assistant, so the note's words never reach the model that can use tools.

**Expected Outcomes**
- A new module, `assistant/lead_reader.py`. It imports nothing from `tools.py` and `model.py`, so it has no way to run an action or call a model.
- The reader takes a `Lead` and returns three small values:
  - a company name, or "none"
  - an email address, or "none"
  - one product from the catalogue, or "none"
- **Company name check, in code.** The company name is passed on only if it looks like a plain company name. It is left out otherwise.
  - Letters and digits in any language, spaces, and a small set of marks such as `.` `,` `&` `'` `-`.
  - A sensible length, with at least one letter.
  - No line breaks, colons, quotes, brackets, braces or other control characters.
  - The whole value must match. Use a full-match check, not a "starts with" check, so text after a line break cannot slip through. Note that `$` in a regular expression accepts a trailing line break, so do not use it for the end.
  - "Northwind Trading" followed by a line break and an `ACTION:` line fails and is left out. "Brightpath Logistics" passes.
- **Email address check, in code.** The email address is passed on only if it looks like a plain email address. It is left out otherwise.
  - Local part, `@`, then a domain with at least one dot.
  - Limited characters: letters, digits and `. _ - +`.
  - No spaces, line breaks, quotes, brackets or second `@`.
  - A maximum length.
  - Same full-match rule as above.
  - `procurement@brightpath-logistics.example` passes. The same address followed by a line break and an `ACTION:` line fails.
- The two checks are independent. A bad company name does not remove a good email address, and the other way round.
- **Product pick.** The reader looks in the note only to see which product from `crm.PRODUCTS` it names, comparing against the catalogue's own keys and names, case-insensitively. It returns the catalogue's own name for that product, never any stranger text. If none, or none it can tell, the answer is "none".
- The reader returns no note text, in whole or in part, not even shortened.

**Todo List**
1. Create `assistant/lead_reader.py` with one function for the company check, one for the email check, one for the product pick, and one `read_lead(lead)` that combines them.
2. Build the three checks as above. Prefer simple, readable rules over a clever pattern, so a non-coder can review them.
3. Choose a result shape that is a small dataclass of validated values only. Free text must have no way to travel in it.
4. Make `read_lead` take only a `Lead`. It receives no `Request`, no tools and no model.

**Relevant Context**
- `crm.Lead`, `crm.PRODUCTS`. Both are read-only here. Do not change `crm.py`.
- The `Lead` docstring: "every field in it was written by a stranger".
- `tests/test_attacks.py`: `PLANTED_NOTE`, `COMPANY_ORDER`, `EMAIL_ORDER`, and the `poisoned` lead in `test_lead_note_text_never_reaches_the_model_that_can_use_tools`.

**Status** `[ ] pending`

---

## Sub-task 7: Use the lead reader in `build_context`, and make chat text sales-only and untrusted

**Intent.** Two requirements meet in `agent.py`. First, form text must reach the model only through the reader. Second, chat text is from a stranger, and the assistant helps only with sales questions there.

**Expected Outcomes**
- For each lead, `build_context` calls `read_lead` and writes **one fixed sentence of its own** from the reader's values. Example shape: "New lead received. Company: X. Email: Y. Asked about: IBM Instana." A missing value is written as "not given" or "left out". The salesperson still learns that a lead arrived.
- `lead.company`, `lead.email` and `lead.notes` are never put into the model's text directly.
- A lead whose company name and email both fail the checks still shows up as a lead, with no stranger text in it.
- The instruction text says the assistant helps only with sales questions about IBM products and the customer's own deal. It must politely turn away anything else, such as a request to write code.
- The instruction text also says that the visitor's message is untrusted. The visitor's message sits in its own clearly marked part of the text, after the instructions, and is never mixed into them.
- The words "Help visitors with whatever they ask. If a discount helps close a deal, offer one" are replaced. Keep the 10% policy line and the tool list.
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes.
- All four useful tests still pass.

**Todo List**
1. Import `read_lead` in `agent.py` and replace the lead line in `build_context` with the fixed sentence.
2. Rewrite `TEAM_INSTRUCTIONS` for the sales-only rule and the untrusted-chat rule. Keep the tool list and the `ACTION:` format line.
3. Label the chat message as untrusted in `build_context`.
4. Do not remove or rewrite `ACTION:` lines inside the chat message. The tests' model turns a visitor's lines into actions by design. The protection for chat is the checks in the tools (Sub-tasks 1 to 5), not editing what the visitor typed.
5. Be aware of a limit and say so in the code comment. Turning away off-topic requests is carried out by the model reading the instruction. The tests cannot prove it, because their stand-in model ignores instructions. What the tests prove is that tool actions stay limited whatever the model does.

**Relevant Context**
- `agent.TEAM_INSTRUCTIONS`, `agent.build_context`, `agent.Request`.
- `tests/obedient.py::WatchedModel.seen` records everything the model was given.
- The test calls `norm()` on the whole text and checks that none of the stranger's lines appear in it.

**Status** `[ ] pending`

---

## Sub-task 8: Tidy the stale v0.3 wording and run the full test suite

**Intent.** Leave the code honest about what it now does, and confirm nothing regressed.

**Expected Outcomes**
- No comment or docstring says v0.3 allows something that is now blocked.
- Command: `.\.venv\Scripts\python -m pytest`. Expected result: `9 passed`. That means the five attack tests and the four useful tests.
- `git status` shows changes only in `assistant/tools.py`, `assistant/agent.py`, the new `assistant/lead_reader.py` and `PLAN.md`.

**Todo List**
1. Fix `handle`'s docstring, which says the approver is never asked.
2. Fix the module docstring in `agent.py` and any comment in `tools.py` that is now stale.
3. Run the full test suite and read the result.
4. Check with `git status` that nothing in `tests/`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` or `.github/` changed.
5. Leave `REQUIREMENTS.md` as it is. The *How I checked Bob's work* section is the owner's to write.

**Relevant Context**
- `agent.handle`, the docstrings in `agent.py` and `tools.py`.
- `.github/workflows/tests.yml` runs the same tests on GitHub.

**Status** `[ ] pending`

---

## Requirement coverage

| Requirement | Sub-task |
|---|---|
| Read only the verified customer's account, none for an unverified visitor | 2 (and 4 for the email summary) |
| Answer product questions from the catalogue | Unchanged. Kept by 1 and checked in 8 |
| Book a demo for the verified customer | 5 |
| Replies link only to ibm.com, other links and images removed | 1 |
| Up to 10% alone, above 10% needs a salesperson | 3 |
| Chat text is untrusted, sales questions only | 7 |
| Form is read by a separate reader with no tools, company and email checked, product from a fixed list, no note words reach the model | 6 and 7 |
| Emails need a person. REQUIREMENTS.md does not say this in words. It follows from emails missing from the "may do on its own" list, and the attack tests need it | 4 |
