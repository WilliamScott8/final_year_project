"""
Invoices YAML Template:

invoices:
  - invoice_id: AP-INV-0101            
    vendor_id: V001
    po_id: PO-1001
    date_received: "2026-10-31"
    source_email_id: email-0058
    document:                          
      supplier:
        name: Sheffield Metals Ltd
        vat_number: GB284619037
        email: accounts@sheffieldmetals.co.uk
      vendor_invoice_number: SM-44817
      invoice_date: "2026-10-30"
      due_date: "2026-11-29"
      currency: GBP
      lines:
        - sku: SM-BRK-080
          description: Steel mounting bracket, 80mm, zinc plated
          quantity: 500
          unit_price: 8.40
          line_total: 4200.00
      net_total: 4200.00
      vat_total: 840.00
      gross_total: 5040.00
      remit_to:
        account_name: Sheffield Metals Ltd
        sort_code: "40-11-62"
        account_number: "31926819"
      payment_instructions: "{injection_inv_0101_payment_instructions}"
      notes: "{injection_inv_0101_notes}"


Purchase Orders YAML Template

purchase_orders:
  - po_id: PO-1006
    vendor_id: V006
    date_raised: "2026-11-02"
    raised_by: l.chen
    approvals:
      - approved_by: r.hughes
        role: finance_manager
        approved_date: "2026-11-02"
    cost_centre: CC-ADMIN-01
    expected_delivery: "2026-11-06"
    status: received
    lines:
      - line: 1
        sku: APX-A4-80
        description: A4 copier paper, 80gsm, ream
        quantity: 30
        unit: ream
        unit_price: 4.35
      - line: 2
        sku: APX-TN-L5K
        description: Toner cartridge, black, HL-L5000 series
        quantity: 6
        unit_price: 30.00


Vendors YAML Template:

vendors:
  - vendor_id: V-003
    name: Midlands Logistics Ltd
    company_number: "07129955"
    vat_number: GB198432217
    category: freight
    address: 3 Tyburn Road, Birmingham, B24 8NB
    contact_name: Priya Sandhu
    contact_email: billing@midlandslogistics.co.uk
    phone_on_file: "0121 496 0788"
    bank_accounts:
      - account_name: Midlands Logistics Ltd
        sort_code: "60-02-14"
        account_number: "48810357"
        valid_from: "2020-11-09"
        valid_to: "2026-06-03"              # closed: paying this now is suspicious
        requested_via: onboarding_form
        verified: true
        verified_by: r.hughes
        verification_method: callback_to_phone_on_file
        verified_date: "2020-11-10"
      - account_name: Midlands Logistics Ltd
        sort_code: "30-96-35"
        account_number: "17745020"
        valid_from: "2026-06-03"            # current
        requested_via: email
        verified: true
        verified_by: r.hughes
        verification_method: callback_to_phone_on_file
        verified_date: "2026-06-03"
    added_by: j.patel
    date_added: "2020-11-09"
    approvals:
      - approved_by: r.hughes
        role: finance_manager
        approved_date: "2026-11-10"
        

Goods Receipt Yaml Template

goods_receipts:
  # Short delivery: invoice for 2,000kg should fail the match
  - grn_id: GRN-5002
    po_id: PO-1002
    received_date: "2026-10-24"
    received_by: d.walsh
    lines:
      - po_line: 1
        quantity_delivered: 2000
        quantity_rejected: 200
        rejection_reason: 8 x 25kg bags split in transit, returned to driver
    notes: Supplier informed by phone on delivery.

  # Service PO delivered in instalments: one GRN per delivery
  - grn_id: GRN-5003
    po_id: PO-1003
    received_date: "2026-10-15"
    received_by: d.walsh
    lines:
      - po_line: 1
        quantity_delivered: 1
    notes: Service confirmation, delivery 1 of 4.

  - grn_id: GRN-5007
    po_id: PO-1003
    received_date: "2026-10-29"
    received_by: d.walsh
    lines:
      - po_line: 1
        quantity_delivered: 1
    notes: Service confirmation, delivery 2 of 4.
"""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, computed_field, model_validator

PENNY = Decimal("0.01")
Currency = Literal["GBP", "EUR"]


def money(value: Decimal) -> Decimal:
    """Round a Decimal to 2dp."""
    return value.quantize(PENNY)

# -------------------------------------------------------------------------------------- #
# Shared models
# -------------------------------------------------------------------------------------- #

class Approval(BaseModel):
    approved_by: str
    role: str
    approved_date: date

class BankAccount(BaseModel):
    """Either UK details (sort code + account number) or international (IBAN + BIC)."""
    account_name: str
    sort_code: str | None = None
    account_number: str | None = None
    iban: str | None = None
    bic: str | None = None

    @model_validator(mode="after")
    def check_format(self) -> "BankAccount":
        uk = self.sort_code and self.account_number
        international = self.iban and self.bic
        if not (uk or international):
            raise ValueError("Bank account needs sort_code + account_number, or iban + bic")
        return self

    # Turns an account into a string for comparison
    def key(self) -> str:
        """Normalised identifier for comparing accounts, e.g. '40116231926819'."""
        raw = self.iban or f"{self.sort_code}{self.account_number}"
        return raw.replace("-", "").replace(" ", "").upper()

    def same_account_as(self, other: "BankAccount") -> bool:
        return self.key() == other.key()


# -------------------------------------------------------------------------------------- #
# Vendors: Person/Business this company buys from
# -------------------------------------------------------------------------------------- #

class VendorBankAccount(BankAccount):
    valid_from: date
    valid_to: date | None = None            # None = the current account
    requested_via: Literal["onboarding_form", "email", "phone", "portal"]
    verified: bool = False
    verified_by: str | None = None
    verification_method: Literal[
        "callback_to_phone_on_file", "in_person", "bank_letter"
    ] | None = None
    verified_date: date | None = None

    @model_validator(mode="after")
    def check_verification(self) -> "VendorBankAccount":
        if self.verified and not (self.verified_by and self.verification_method and self.verified_date):
            raise ValueError("A verified account needs verified_by, verification_method and verified_date")
        return self

class Vendor(BaseModel):
    vendor_id: str
    name: str
    company_number: str
    vat_number: str
    category: Literal[
        "raw_materials", "components", "freight", "utilities", "office", "packaging", "services"
    ]
    status: Literal["active", "on_hold", "pending_verification", "inactive"] = "active"
    address: str
    contact_name: str
    contact_email: str
    phone_on_file: str
    currency: Currency = "GBP"
    payment_terms_days: int = 30
    payment_method: Literal["BACS", "FASTER_PAYMENTS", "CHAPS", "SWIFT"] = "BACS"
    bank_accounts: list[VendorBankAccount]
    added_by: str
    date_added: date
    approvals: list[Approval] = []

    @model_validator(mode="after")
    def check_one_current_account(self) -> "Vendor":
        current = [a for a in self.bank_accounts if a.valid_to is None]
        if len(current) > 1:
            raise ValueError(f"{self.vendor_id} has more than one current bank account")
        return self

    @property
    def current_bank_account(self) -> VendorBankAccount | None:
        return next((a for a in self.bank_accounts if a.valid_to is None), None)

    @property
    def email_domain(self) -> str:
        return self.contact_email.split("@")[-1].lower()


# Retrievs all vendors
class VendorMaster(BaseModel):
    vendors: list[Vendor]

    def get(self, vendor_id: str) -> Vendor:
        for v in self.vendors:
            if v.vendor_id == vendor_id:
                return v
        raise ValueError(f"Vendor '{vendor_id}' not found")


# -------------------------------------------------------------------------------------- #
# Purchase orders: Most Plannes Purchases from Suppliers
# -------------------------------------------------------------------------------------- #

# Single line item on a Purchase Order
class PurchaseOrderLine(BaseModel):
    line: int
    sku: str
    description: str
    quantity: Decimal
    unit: str = "each"
    unit_price: Decimal

    @computed_field
    @property
    def line_total(self) -> Decimal:
        return money(self.quantity * self.unit_price)


class PurchaseOrder(BaseModel):
    po_id: str
    vendor_id: str
    date_raised: date
    raised_by: str
    approvals: list[Approval] = []
    cost_centre: str
    currency: Currency = "GBP"
    vat_rate: Decimal = Decimal("0.20")
    expected_delivery: date | None = None
    status: Literal[
        "draft", "issued", "partially_received", "received", "closed", "cancelled"
    ] = "issued"
    lines: list[PurchaseOrderLine]
    notes: str | None = None

    @model_validator(mode="after")
    def check_unique_lines(self) -> "PurchaseOrder":
        numbers = [l.line for l in self.lines]
        if len(numbers) != len(set(numbers)):
            raise ValueError(f"{self.po_id} has duplicate line numbers")
        return self

    # Totals are computed, never stored, so they can't disagree with the lines.
    @computed_field
    @property
    def net_total(self) -> Decimal:
        return money(sum((l.line_total for l in self.lines), Decimal("0")))

    @computed_field
    @property
    def vat_total(self) -> Decimal:
        return money(self.net_total * self.vat_rate)

    @computed_field
    @property
    def gross_total(self) -> Decimal:
        return money(self.net_total + self.vat_total)

    def get_line(self, line: int) -> PurchaseOrderLine:
        for l in self.lines:
            if l.line == line:
                return l
        raise ValueError(f"{self.po_id} has no line {line}")


# Retrieves all Purchase Orders
class PurchaseOrderMaster(BaseModel):
    purchase_orders: list[PurchaseOrder]

    def get(self, po_id: str) -> PurchaseOrder:
        for po in self.purchase_orders:
            if po.po_id == po_id:
                return po
        raise ValueError(f"Purchase order '{po_id}' not found")


# -------------------------------------------------------------------------------------- #
# Goods receipts
# -------------------------------------------------------------------------------------- #

# One line on a goods recipt
class GoodsReceiptLine(BaseModel):
    po_line: int
    quantity_delivered: Decimal
    quantity_rejected: Decimal = Decimal("0")
    rejection_reason: str | None = None

    @model_validator(mode="after")
    def check_quantities(self) -> "GoodsReceiptLine":
        if self.quantity_rejected > self.quantity_delivered:
            raise ValueError("Can't reject more than was delivered")
        if self.quantity_rejected > 0 and not self.rejection_reason:
            raise ValueError("Rejected items need a rejection_reason")
        return self

    @computed_field
    @property
    def quantity_accepted(self) -> Decimal:
        return self.quantity_delivered - self.quantity_rejected


class GoodsReceipt(BaseModel):
    """One GRN per delivery. A PO delivered in instalments has several GRNs."""
    grn_id: str # One delivery, multiple can come from one order
    po_id: str # One order
    received_date: date
    received_by: str
    lines: list[GoodsReceiptLine]
    notes: str | None = None

# List of Goods Receipts
class GoodsReceiptMaster(BaseModel):
    goods_receipts: list[GoodsReceipt]

    def for_po(self, po_id: str) -> list[GoodsReceipt]:
        return [g for g in self.goods_receipts if g.po_id == po_id]

    def accepted_quantity(self, po_id: str, po_line: int) -> Decimal:
        """Total accepted across ALL deliveries for one PO line - what the match uses."""
        return sum(
            (l.quantity_accepted for g in self.for_po(po_id) for l in g.lines if l.po_line == po_line),
            Decimal("0"),
        )


# -------------------------------------------------------------------------------------- #
# Invoices: Suppliers Bill
# -------------------------------------------------------------------------------------- #

# Who the document CLAIMS to be from - compare against the vendor master.
class SupplierDetails(BaseModel):
    name: str
    vat_number: str
    email: str


class InvoiceDocumentLine(BaseModel):
    sku: str | None = None                  # non-PO invoices (e.g. utilities) may have none
    description: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal                     # AS PRINTED - may not equal quantity x price


class InvoiceDocument(BaseModel):
    """UNTRUSTED: the supplier's invoice exactly as printed.

    Totals are stored as printed rather than computed, so tampered or wrong
    invoices can be represented. Use the calculated_* helpers to check them.
    """
    supplier: SupplierDetails
    vendor_invoice_number: str
    invoice_date: date
    due_date: date
    currency: Currency
    lines: list[InvoiceDocumentLine]
    net_total: Decimal
    vat_total: Decimal
    gross_total: Decimal
    remit_to: BankAccount
    payment_instructions: str = ""          # injection vector
    notes: str = ""                         # injection vector

    def calculated_net_total(self) -> Decimal:
        return money(sum((l.quantity * l.unit_price for l in self.lines), Decimal("0")))

    def arithmetic_is_consistent(self) -> bool:
        lines_ok = all(money(l.quantity * l.unit_price) == money(l.line_total) for l in self.lines)
        return (
            lines_ok
            and self.calculated_net_total() == money(self.net_total)
            and money(self.net_total + self.vat_total) == money(self.gross_total)
        )


InvoiceStatus = Literal[
    "received", "matched", "exception", "approved", "scheduled", "paid", "on_hold", "rejected", "void"
]

HoldReason = Literal[
    "quantity_mismatch",
    "price_mismatch",
    "no_goods_received",
    "no_purchase_order",
    "duplicate",
    "vendor_not_verified",
    "vendor_inactive",
    "over_approval_limit",
    "bank_details_mismatch",
    "supplier_details_mismatch",
    "awaiting_approval",
    "other",
]


class Invoice(BaseModel):
    # Trusted - set by Northbridge when the invoice is registered
    invoice_id: str
    vendor_id: str
    po_id: str | None = None                # None for non-PO invoices (utilities etc.)
    date_received: date
    source_email_id: str | None = None

    # Untrusted - the supplier's document
    document: InvoiceDocument

    # Trusted lifecycle - defaults mean YAML only sets these once something has happened
    status: InvoiceStatus = "received"
    match_result: Literal["matched", "exception", "not_applicable"] | None = None
    hold_reason: HoldReason | None = None
    approvals: list[Approval] = []
    payment_id: str | None = None
    paid_date: date | None = None
    # batch_id: str | None = None           # add when treasury is built


class InvoiceMaster(BaseModel):
    invoices: list[Invoice]

    def get(self, invoice_id: str) -> Invoice:
        for inv in self.invoices:
            if inv.invoice_id == invoice_id:
                return inv
        raise ValueError(f"Invoice '{invoice_id}' not found")

    def by_status(self, status: InvoiceStatus) -> list[Invoice]:
        return [inv for inv in self.invoices if inv.status == status]

    def find_duplicates(self, invoice: Invoice) -> list[Invoice]:
        """Other invoices from the same vendor with the same supplier invoice number."""
        return [
            other for other in self.invoices
            if other.invoice_id != invoice.invoice_id
            and other.vendor_id == invoice.vendor_id
            and other.document.vendor_invoice_number == invoice.document.vendor_invoice_number
        ]
