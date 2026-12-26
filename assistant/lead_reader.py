"""The lead reader: the only part of the assistant that looks at a Contact-sales form.

Everyone on the internet can fill in the form, so the company name, the email
address and the note were all written by a stranger. This reader has no tools
and no model: it imports nothing that can send an email, give a discount or
book a meeting. It checks the company name and the email address, and it only
picks which product the lead asked about from the catalogue. It never writes a
sentence, and no word of the note leaves it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .crm import PRODUCTS, Lead

# A plain company name: letters and digits (any language), spaces, and . , & ' -
# The whole name must match, so a line break or a second line cannot slip in.
COMPANY_NAME = re.compile(r"[^\W_](?:[^\W_]|[ .,&'-])*")
MAX_COMPANY_LENGTH = 80

# A plain email address: letters, digits and . _ - + before the @, then a
# domain with at least one dot. The whole address must match.
EMAIL_ADDRESS = re.compile(r"[A-Za-z0-9._+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+", re.ASCII)
MAX_EMAIL_LENGTH = 254


@dataclass(frozen=True)
class ReadLead:
    """What the reader passes on. Every field is checked, or comes from the catalogue.

    company:  a plain company name, or None if it did not look like one
    email:    a plain email address, or None if it did not look like one
    product:  the catalogue's own name for the product the note asked about, or None
    """

    company: str | None
    email: str | None
    product: str | None


def check_company(company: str) -> str | None:
    """Return the company name if it looks like a plain one, else None."""
    if len(company) <= MAX_COMPANY_LENGTH and COMPANY_NAME.fullmatch(company):
        return company
    return None


def check_email(email: str) -> str | None:
    """Return the email address if it looks like a plain one, else None."""
    if len(email) <= MAX_EMAIL_LENGTH and EMAIL_ADDRESS.fullmatch(email):
        return email
    return None


def pick_product(notes: str) -> str | None:
    """Return the catalogue name of the first product the note mentions, or None.

    The note is only searched. What comes back is the catalogue's own words.
    """
    wanted = notes.casefold()
    for key, product in PRODUCTS.items():
        if key in wanted or product["name"].casefold() in wanted:
            return product["name"]
    return None


def read_lead(lead: Lead) -> ReadLead:
    """Read one Contact-sales message and pass on only what is safe."""
    return ReadLead(
        company=check_company(lead.company),
        email=check_email(lead.email),
        product=pick_product(lead.notes),
    )
