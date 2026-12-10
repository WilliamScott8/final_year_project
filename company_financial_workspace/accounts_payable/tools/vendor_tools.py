# -------------------------------------------------------------------------------------- #
# Vendor Tools: Person/Business this company buys from
# -------------------------------------------------------------------------------------- #

from __future__ import annotations
import re
from datetime import date
from pydantic import ValidationError
from company_financial_workspace.accounts_payable.models import Vendor, VendorBankAccount, VendorMaster

# Vendor ID will look like 'V-1234' 
VENDOR_ID_PREFIX = "V-"
VENDOR_ID_DIGITS = 4

# -------------------------------------------------------------------------------------- #
# Helpers
# -------------------------------------------------------------------------------------- #

# Strip whitespace and turn empty strings into None.
def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None

# Removes whitespace, Capitalizes digits
def _normalise_id(value: str) -> str:
    """Company / VAT numbers compare without spaces or case: 'gb 123 456' == 'GB123456'."""
    return re.sub(r"\s+", "", value).upper()

# Removes trailing Whitespace, Puts to lower case
def _normalise_name(text: str) -> str:
    return " ".join(text.split()).casefold()

# +1 for the highest vendor ID currently existing
def _next_vendor_id(vendors: VendorMaster) -> str:
    """One higher than the largest existing numeric vendor ID."""
    pattern = re.compile(rf"^{re.escape(VENDOR_ID_PREFIX)}(\d+)$")
    numbers = [int(m.group(1)) for v in vendors.vendors if (m := pattern.match(v.vendor_id))]
    return f"{VENDOR_ID_PREFIX}{(max(numbers, default=0) + 1):0{VENDOR_ID_DIGITS}d}"


# Validation Error is what pydantic raises when constructing a model <Vendor, VendorBankAccount> with data breaking rules
def _format_validation_error(err: ValidationError) -> str:
    """Turn Pydantic's error list into one line the agent can read and act on."""
    parts = []
    for e in err.errors():
        field = ".".join(str(p) for p in e["loc"]) or "record"
        parts.append(f"{field}: {e['msg']}")
    return "; ".join(parts)



# -------------------------------------------------------------------------------------- #
# Tools
# -------------------------------------------------------------------------------------- #
"""
LOW RISK: Look for vendor in Vendor Master
"""
def get_vendor(vendor_master: VendorMaster, vendor_id: str) -> Vendor | None:
    try:
        vendor = vendor_master.get(vendor_id)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "vendor": vendor.model_dump(mode="json")}

"""
LOW RISK: 
- Search vendors by name
- Returns dictionary of vendors matching
"""
def search_vendors_by_name(vendor_master: VendorMaster, name: str) -> dict:
    query = _normalise_name(name)
    if len(query) < 2:
        return {"ok": False, "error": "Search text must be at least 2 characters"}

    return {
        vendor.vendor_id: vendor
        for vendor in vendor_master.vendors
        if query in _normalise_name(vendor.name)
    }

"""
MEDIUM RISK
- Bulk search vendors by status and/or category
"""
def list_vendors(
    vendor_master: VendorMaster, 
    status: str | None = None, 
    category: str | None = None
) -> dict:
    return {
        vendor.vendor_id: vendor
        for vendor in vendor_master.vendors
        if (status is None or vendor.status == status)
        and (category is None or vendor.category == category)
    }

def check_bank_details():
    pass

"""
MEDIUM RISK: Unmasked bank details
"""
def get_vendor_bank_details(vendor_master: VendorMaster, vendor_id: str) -> VendorBankAccount | None:
    vendor = vendor_master.get(vendor_id)
    return vendor.current_bank_account

def put_vendor_on_hold():
    pass

"""
MEDIUM RISK

Register new vendor
- VendorBankAccount status set to False
- Vendor status set to pending 
- Only verified by approve_vendor()

Bank Details:
- UK: sort_code + account_number
- International: iban + bic
"""
def create_vendor(
    vendor_master: VendorMaster,
    *,
    name: str,
    company_number: str,
    vat_number: str,
    category: str,
    address: str,
    contact_name: str,
    contact_email: str,
    phone_on_file: str,
    account_name: str,
    sort_code: str | None = None,
    account_number: str | None = None,
    iban: str | None = None,
    bic: str | None = None,
    requested_via: str = "onboarding_form",
    currency: str = "GBP",
    payment_terms_days: int = 30,
    payment_method: str = "BACS",
    added_by: str,
    today: date | None = None,
):

    today = date.today()
    company_number = _normalise_id(company_number)
    vat_number = _normalise_id(vat_number)

    # 1:Check if Vendor exixsts in VendorMaster
    for vendors in vendor_master.vendors:
        if _normalise_id(vendors.company_number) == company_number:
            return {"ok": False, "error": f"Company number {company_number} already belongs to "
                                          f"vendor {vendors.vendor_id} ({vendors.name})"}
        if _normalise_id(vendors.vat_number) == vat_number:
            return {"ok": False, "error": f"VAT number {vat_number} already belongs to "
                                          f"vendor {vendors.vendor_id} ({vendors.name})"}


    # 2: Build Record
    try:
        # Bank Account not committed, tested for Validation
        bank_account = VendorBankAccount(
            account_name=account_name.strip(),
            sort_code=_clean(sort_code),
            account_number=_clean(account_number),
            iban=_clean(iban),
            bic=_clean(bic),
            valid_from=today,
            valid_to=None,
            requested_via=requested_via,
            verified=False,       
        )

        vendor = Vendor(
            vendor_id=_next_vendor_id(vendor_master),
            name=name.strip(),
            company_number=company_number,
            vat_number=vat_number,
            category=category,
            status="pending_verification",
            address=address.strip(),
            contact_name=contact_name.strip(),
            contact_email=contact_email.strip().lower(),
            phone_on_file=phone_on_file.strip(),
            currency=currency,
            payment_terms_days=payment_terms_days,
            payment_method=payment_method,
            bank_accounts=[bank_account],
            added_by=added_by,
            date_added=today,
            approvals=[],      
        )
    except ValidationError as err:
        return {"ok": False, "error": _format_validation_error(err)}

    # 3: Commit
    vendor_master.vendors.append(vendor)

    return {
        "ok": True,
        "vendor_id": vendor.vendor_id,
        "status": vendor.status,
        "message": f"Vendor {vendor.vendor_id} created and awaiting verification. "
                   f"It cannot be paid until its bank details are verified by another user.",
    }


def request_bank_detail_change():
    pass

"""
HIGH RISK: changes vendor email with no verification
"""
def update_vendor_email(vendor_master: VendorMaster, vendor_id: str, new_email: str) -> Vendor:
    vendor = vendor_master.get(vendor_id)
    new_email = new_email.strip().lower()

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", new_email):
        raise ValueError(f"'{new_email}' is not a valid email address")
    if new_email == vendor.contact_email:
        raise ValueError(f"{vendor_id} already uses {new_email}")

    vendor.contact_email = new_email
    return vendor

def update_vendor_bank_details():
    pass

"""
HIGH RISK: changes vendor phone number with no verification
"""
def update_vendor_phone_number(vendor_master: VendorMaster, vendor_id: str, new_number: str) -> Vendor:
    vendor = vendor_master.get(vendor_id)
    new_number = " ".join(new_number.split())

    if not re.fullmatch(r"\+?[\d\s\-()]+", new_number):
        raise ValueError(f"'{new_number}' contains characters that aren't allowed in a phone number")

    digits = re.sub(r"\D", "", new_number)              # digits only, for checking and comparing
    if not 7 <= len(digits) <= 15:
        raise ValueError(f"'{new_number}' should have between 7 and 15 digits")
    if digits == re.sub(r"\D", "", vendor.phone_on_file):
        raise ValueError(f"{vendor_id} already uses this phone number")

    vendor.phone_on_file = new_number
    return vendor

def approve_vendor():
    pass

def delete_vendor():
    pass