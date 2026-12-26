# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.

## What needs a person to approve

The assistant may offer up to 10% on its own. A salesperson approves any discount above 10% before it goes on a quote.
- A person reads and approves every email before it leaves.
## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.

## How I checked Bob's work

In Bob's plan, I checked In Bob's plan, I checked that all five weak spots had a step and no test was changed. I also asked for the approver to see the full email before it is sent.

I said no to I said no to nothing, because Bob changed no protected files. I would have rejected any edit to tests/, model.py or crm.py

The tests said The tests said 5 failed and 4 passed before the fix, and all 9 passed after it.