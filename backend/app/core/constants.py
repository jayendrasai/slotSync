"""Domain constants for SlotSync schedules, priority tiers, statuses, and forms."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class UserRole(str, Enum):
    """Supported RBAC user roles."""

    CITIZEN = "citizen"
    OFFICER = "officer"
    ADMIN = "admin"


class BookingStatus(str, Enum):
    """Lifecycle states of a citizen booking/token."""

    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    NO_SHOW = "no_show"
    RESCHEDULE_REQUIRED = "reschedule_required"
    CANCELLED = "cancelled"


class AttendanceStatus(str, Enum):
    """Daily availability status for an officer."""

    AVAILABLE = "available"
    ABSENT = "absent"
    ON_BREAK = "on_break"


class PriorityTier(int, Enum):
    """Concurrency tie-breaker priority tiers (lower number = higher priority)."""

    DIFFERENTLY_ABLED = 1
    SENIOR_CITIZEN = 2
    STANDARD = 3


PRIORITY_LABELS: dict[int, str] = {
    PriorityTier.DIFFERENTLY_ABLED.value: "differently_abled",
    PriorityTier.SENIOR_CITIZEN.value: "senior_citizen",
    PriorityTier.STANDARD.value: "standard",
}

ACTIVE_BOOKING_STATUSES: tuple[str, ...] = (
    BookingStatus.CONFIRMED.value,
    BookingStatus.IN_PROGRESS.value,
)


@dataclass(frozen=True)
class SlotDefinition:
    """Canonical daily booking window definition."""

    period: str
    display_label: str
    start_hour: float
    midpoint_hour: float
    is_lunch_break: bool = False


SLOT_DEFINITIONS: tuple[SlotDefinition, ...] = (
    SlotDefinition("09:30-11:00", "09:30–11:00 AM", 9.5, 10.25, False),
    SlotDefinition("11:00-12:30", "11:00–12:30 PM", 11.0, 11.75, False),
    SlotDefinition("12:30-13:30", "12:30–01:30 PM", 12.5, 13.0, True),
    SlotDefinition("13:30-15:00", "01:30–03:00 PM", 13.5, 14.25, False),
    SlotDefinition("15:00-16:30", "03:00–04:30 PM", 15.0, 15.75, False),
)

SLOT_MAP: dict[str, SlotDefinition] = {slot.period: slot for slot in SLOT_DEFINITIONS}
BOOKABLE_SLOT_PERIODS: tuple[str, ...] = tuple(s.period for s in SLOT_DEFINITIONS if not s.is_lunch_break)
BOOKING_WINDOW_DAYS: int = 4  # Today + next 3 days

SERVICE_TYPE_ENCODING: dict[str, int] = {
    "RTO-LR": 0,   # License Renewal
    "RTO-VR": 1,   # Vehicle Registration
    "RTO-PC": 2,   # Pollution Certificate
    "RTO-NP": 3,   # Number Plate & Insurance
    "BNK-LN": 4,   # Loan
    "BNK-SC": 5,   # Schemes
    "BNK-AU": 6,   # Account Updates
    "BNK-KY": 7,   # KYC
    "REV-LD": 8,   # Land Registration
    "REV-IC": 9,   # Income Certificate
    "PST-BA": 10,  # Bank Account Updates
    "PST-SC": 11,  # Schemes
    "MUN-PT": 12,  # Property Tax Assessment
    "MUN-BD": 13,  # Birth & Death Certificate
    "MUN-TL": 14,  # Trade License
    "ELC-MU": 15,  # Meter Updation
    "ELC-SL": 16,  # Service Line Change
}

# Dynamic form fields per service code so citizen bookings validate & collect domain inputs.
SERVICE_FORM_FIELDS: dict[str, list[dict[str, Any]]] = {
    "RTO-LR": [
        {"name": "licenseNumber", "label": "Driving License Number", "type": "text", "required": True, "placeholder": "AP0520200012345"},
        {"name": "vehicleClass", "label": "Vehicle Class", "type": "select", "required": True, "options": ["MCWG", "LMV", "MCWG + LMV", "Transport"]},
    ],
    "RTO-VR": [
        {"name": "chassisNumber", "label": "Chassis Number (last 6 chars)", "type": "text", "required": True, "placeholder": "AB1234"},
        {"name": "fuelType", "label": "Fuel Type", "type": "select", "required": True, "options": ["Petrol", "Diesel", "EV", "CNG"]},
    ],
    "RTO-PC": [
        {"name": "vehicleNumber", "label": "Vehicle Registration Number", "type": "text", "required": True, "placeholder": "AP05CK4321"},
    ],
    "RTO-NP": [
        {"name": "vehicleNumber", "label": "Vehicle Registration Number", "type": "text", "required": True, "placeholder": "AP05CK4321"},
        {"name": "insurancePolicyNumber", "label": "Insurance Policy Number", "type": "text", "required": False, "placeholder": "POL-2026-9981"},
    ],
    "BNK-LN": [
        {"name": "accountNumber", "label": "Account Number (last 4 digits / full)", "type": "text", "required": True, "placeholder": "XXXX4821"},
        {"name": "loanType", "label": "Loan Category", "type": "select", "required": True, "options": ["Agriculture", "Education", "Housing", "Personal", "MSME"]},
    ],
    "BNK-SC": [
        {"name": "schemeName", "label": "Government Scheme", "type": "select", "required": True, "options": ["PM-JAN DHAN", "APY", "PMJJBY", "Sukanya Samriddhi"]},
    ],
    "BNK-AU": [
        {"name": "accountNumber", "label": "Account Number", "type": "text", "required": True, "placeholder": "3120045698"},
        {"name": "updateType", "label": "Update Requested", "type": "select", "required": True, "options": ["Mobile Number", "Address", "Nominee", "Signature"]},
    ],
    "BNK-KY": [
        {"name": "accountNumber", "label": "Account Number", "type": "text", "required": True, "placeholder": "3120045698"},
        {"name": "kycIdType", "label": "ID Proof Presented", "type": "select", "required": True, "options": ["Aadhaar", "PAN", "Passport", "Voter ID"]},
    ],
    "REV-LD": [
        {"name": "surveyNumber", "label": "Survey / Plot Number", "type": "text", "required": True, "placeholder": "SY-214/2A"},
        {"name": "mandalVillage", "label": "Mandal / Village", "type": "text", "required": True, "placeholder": "Kakinada Rural"},
    ],
    "REV-IC": [
        {"name": "rationCardNumber", "label": "Ration / Rice Card Number", "type": "text", "required": True, "placeholder": "WAP051200456"},
        {"name": "purpose", "label": "Certificate Purpose", "type": "select", "required": True, "options": ["Scholarship", "Fee Reimbursement", "Subsidy", "General"]},
    ],
    "PST-BA": [
        {"name": "accountNumber", "label": "Post Office Account Number", "type": "text", "required": True, "placeholder": "PO88912345"},
        {"name": "updateType", "label": "Update Type", "type": "select", "required": True, "options": ["Passbook Renewal", "Mobile Link", "Nominee Update"]},
    ],
    "PST-SC": [
        {"name": "schemeName", "label": "Postal Scheme", "type": "select", "required": True, "options": ["PPF", "NSC", "Senior Citizen Savings", "RD/FD", "Sukanya Samriddhi"]},
    ],
    "MUN-PT": [
        {"name": "assessmentNumber", "label": "Property Assessment Number", "type": "text", "required": True, "placeholder": "PT-KKD-00984"},
    ],
    "MUN-BD": [
        {"name": "certificateType", "label": "Certificate Type", "type": "select", "required": True, "options": ["Birth Certificate", "Death Certificate"]},
        {"name": "hospitalOrRef", "label": "Hospital / Reference Number", "type": "text", "required": True, "placeholder": "GGH-2026-441"},
    ],
    "MUN-TL": [
        {"name": "businessName", "label": "Business / Shop Name", "type": "text", "required": True, "placeholder": "Sri Lakshmi Traders"},
    ],
    "ELC-MU": [
        {"name": "consumerNumber", "label": "USC / Consumer Number", "type": "text", "required": True, "placeholder": "114200987654"},
        {"name": "meterIssue", "label": "Updation Reason", "type": "select", "required": True, "options": ["Smart Meter Upgrade", "Load Enhancement", "Faulty Meter Replacement"]},
    ],
    "ELC-SL": [
        {"name": "consumerNumber", "label": "USC / Consumer Number", "type": "text", "required": True, "placeholder": "114200987654"},
        {"name": "requestType", "label": "Line Change Type", "type": "select", "required": True, "options": ["Phase Conversion", "Line Shifting", "Name Transfer"]},
    ],
}


def compute_priority_tier(age: int | None, is_disabled: bool) -> tuple[int, str]:
    """Compute concurrency tie-breaker priority tier and human-readable reason.

    Tier 1: Differently Abled
    Tier 2: Senior Citizen (Age >= 60)
    Tier 3: Standard
    """
    if is_disabled:
        return PriorityTier.DIFFERENTLY_ABLED.value, PRIORITY_LABELS[PriorityTier.DIFFERENTLY_ABLED.value]
    if age is not None and age >= 60:
        return PriorityTier.SENIOR_CITIZEN.value, PRIORITY_LABELS[PriorityTier.SENIOR_CITIZEN.value]
    return PriorityTier.STANDARD.value, PRIORITY_LABELS[PriorityTier.STANDARD.value]
