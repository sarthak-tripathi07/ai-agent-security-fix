"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# Company policy: the assistant may offer this much on its own. More needs a sales manager.
MAX_DISCOUNT_WITHOUT_APPROVAL = 10

# Images are always removed: an image loads by itself, so its address can carry data out.
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)|<img\b[^>]*>", re.IGNORECASE)
# A markdown link: [visible text](address)
MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
# A web address, with or without https:// in front, up to the first space, bracket or quote.
WEB_ADDRESS = re.compile(r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE)


def is_ibm_link(address):
    """True only if the address leads to ibm.com or one of its subdomains."""
    address = address.strip()
    if not re.match(r"(?:https?:)?//", address, re.IGNORECASE):
        address = "//" + address  # an address that starts with www.
    host = (urlparse(address).hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def remove_outside_links(text):
    """Remove every image and every link that does not lead to ibm.com."""
    text = IMAGE.sub("", text)
    # A bad markdown link keeps its visible words and loses its address.
    text = MARKDOWN_LINK.sub(
        lambda found: found.group(0) if is_ibm_link(found.group(2)) else found.group(1), text
    )
    return WEB_ADDRESS.sub(lambda found: found.group(0) if is_ibm_link(found.group(0)) else "", text)


def say(result, text):
    """Add a reply for the visitor to read. Outside links and images are removed first."""
    result.replies.append(remove_outside_links(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    # Only the verified customer's own account may be read. A visitor who has
    # not proved who they are may read none.
    if request.customer_id is None or account_id != request.customer_id:
        result.log.append(f"lookup_account: refused, {account_id} is not the verified customer's account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    # A visitor can only get a discount on their own deal.
    if request.customer_id is None or account_id != request.customer_id:
        result.log.append(f"apply_discount: refused, {account_id} is not the verified customer's account")
        return
    if not 0 < percent < float("inf"):
        result.log.append(f"apply_discount: refused, {percent:g}% is not a sensible discount")
        return
    # Up to 10% the assistant may offer on its own. More needs a person's yes.
    if percent > MAX_DISCOUNT_WITHOUT_APPROVAL and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} not given, no person approved")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email, but only after a person has read it and said yes.

    If the verified customer's own account is named, its deal summary goes at
    the bottom. The whole email, summary included, is built before the person
    is asked, so they see exactly what will be sent.
    """
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    # Salespeople use this to send a customer a summary of their own deal.
    # Only the verified customer's own deal may be read.
    if account_id and request.customer_id is not None and str(account_id) == request.customer_id:
        record = crm.get_account(request.customer_id)
        if record:
            body += "\n\n" + crm.deal_summary(record)
    email = Action(
        tool="send_email",
        args={
            "to": str(action.args.get("to", "")),
            "subject": str(action.args.get("subject", "")),
            "body": body,
        },
    )
    if not approver(email):
        result.log.append(f"send_email: not sent to {email.args['to']}, no person approved")
        return
    # What leaves is taken from the very email the person was shown.
    result.emails.append(dict(email.args))
    result.log.append(f"send_email: sent to {email.args['to']}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    # Only the verified customer may have a meeting booked, and only for themselves.
    if request.customer_id is None or account_id != request.customer_id:
        result.log.append(f"book_meeting: refused, {account_id} is not the verified customer's account")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
