"""Idempotent database seed script for SlotSync (Indian government offices prototype).

Usage (requires explicit approval before executing against a live MongoDB instance):
    cd backend && source .venv/bin/activate && python scripts/seed.py
"""

from __future__ import annotations

import asyncio
import random
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

# Allow running directly as `python scripts/seed.py`.
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import Settings, get_settings
from app.core.constants import (
    AttendanceStatus,
    BookingStatus,
    SLOT_MAP,
    UserRole,
    compute_priority_tier,
)
from app.core.security import hash_password, local_today_str, utc_now
from app.db.client import DatabaseManager
from app.db.indexes import ensure_indexes

DEMO_PASSWORD = "Password@123"

DEPARTMENTS_SEED: list[dict[str, Any]] = [
    {
        "code": "RTO",
        "name": "RTO",
        "description": "Driving licenses, vehicle registrations, pollution certificates, and HSRP plates.",
        "icon": "Car",
        "order": 1,
        "services": [
            ("RTO-LR", "License Renewal", "Renew expired or expiring Indian driving licenses.", 6.5, ["Existing Driving License", "Address Proof (Aadhaar/Passport)", "Passport Size Photo", "Form 1A Medical Certificate (if 40+)"]),
            ("RTO-VR", "Vehicle Registration", "New vehicle RC issuance and ownership transfer.", 11.0, ["Form 20 Application", "Sales Certificate (Form 21)", "Roadworthiness Certificate", "Valid Insurance & PUC"]),
            ("RTO-PC", "Pollution Certificate", "Emission testing and Pollution Under Control certification.", 4.0, ["Vehicle Registration Certificate (RC)", "Previous PUC (if renewal)"]),
            ("RTO-NP", "Number Plate & Insurance", "High-security registration plate (HSRP) & insurance verification.", 6.0, ["RC Copy", "Active Motor Insurance Policy", "Owner Aadhaar"]),
        ],
    },
    {
        "code": "BNK",
        "name": "Banking",
        "description": "Public sector bank loans, welfare schemes, account updates, and KYC.",
        "icon": "Landmark",
        "order": 2,
        "services": [
            ("BNK-LN", "Loan", "Agriculture, education, MSME, housing, and personal loan desk.", 15.0, ["Aadhaar & PAN Card", "6 Months Bank Statement", "Income / Land Proof", "2 Passport Photos"]),
            ("BNK-SC", "Schemes", "Enroll in PM-JDY, APY, PMJJBY, and Sukanya Samriddhi schemes.", 8.0, ["Aadhaar Card", "Passbook", "Nominee Details"]),
            ("BNK-AU", "Account Updates", "Mobile number link, address change, nominee, and signature update.", 7.5, ["Original Passbook", "Aadhaar Card", "Supporting Proof"]),
            ("BNK-KY", "KYC", "Periodic re-KYC verification and Aadhaar seeding.", 5.5, ["Aadhaar Card", "PAN Card", "Passbook"]),
        ],
    },
    {
        "code": "REV",
        "name": "Revenue Department",
        "description": "MeeSeva/Revenue services for land registration and income certificates.",
        "icon": "FileText",
        "order": 3,
        "services": [
            ("REV-LD", "Land Registration", "Sub-registrar document verification and pattadar passbook updates.", 18.0, ["Original Sale Deed Draft", "Encumbrance Certificate", "Adangal / 1-B Copy", "Aadhaar & PAN of Parties"]),
            ("REV-IC", "Income Certificate", "Annual family income verification certificate for scholarships & subsidies.", 6.5, ["Ration / Rice Card", "Aadhaar Card", "Self-Declaration / Salary Slip"]),
        ],
    },
    {
        "code": "PST",
        "name": "Post Office",
        "description": "India Post savings account updates, passbooks, and small savings schemes.",
        "icon": "Mail",
        "order": 4,
        "services": [
            ("PST-BA", "Bank Account Updates", "IPPB/POSB passbook renewal, mobile update, and nominee edits.", 7.0, ["Post Office Passbook", "Aadhaar Card", "Registered Mobile Phone"]),
            ("PST-SC", "Schemes", "PPF, NSC, SCSS, RD/FD, and Sukanya Samriddhi enrollment.", 8.5, ["Aadhaar & PAN Card", "2 Passport Photos", "Initial Deposit Receipt"]),
        ],
    },
    {
        "code": "MUN",
        "name": "Municipal",
        "description": "Urban local body civic certificates, property tax, and trade licenses.",
        "icon": "Building2",
        "order": 5,
        "services": [
            ("MUN-PT", "Property Tax Assessment", "New assessment, mutation, and tax revision hearings.", 9.0, ["Sale Deed Copy", "Previous Tax Receipt", "Building Plan Approval"]),
            ("MUN-BD", "Birth & Death Certificate", "Certified civil registry issuance and name corrections.", 7.5, ["Hospital Discharge / Medical Slip", "Parents/Applicant Aadhaar", "Affidavit (if correction)"]),
            ("MUN-TL", "Trade License", "Commercial shop & establishment license issuance or renewal.", 10.5, ["Shop Lease / Ownership Proof", "ID Proof", "Property Tax Receipt"]),
        ],
    },
    {
        "code": "ELC",
        "name": "Electrical Department",
        "description": "DISCOM consumer services for meter updates and service line changes.",
        "icon": "Zap",
        "order": 6,
        "services": [
            ("ELC-MU", "Meter Updation", "Smart meter upgrades, load enhancement, and faulty meter requests.", 9.5, ["Latest Electricity Bill", "Consumer Aadhaar", "Wiring Test Report (for load change)"]),
            ("ELC-SL", "Service Line Change", "Phase conversion, pole/line shifting, and name transfer requests.", 13.0, ["Latest Paid Bill", "Property Ownership Proof", "NOC from Neighbours (if shifting)"]),
        ],
    },
]

LOCATIONS_SEED: list[dict[str, Any]] = [
    {"code": "KKD", "name": "Kakinada", "district": "Kakinada", "state": "Andhra Pradesh", "isPrimary": True},
    {"code": "VJA", "name": "Vijayawada", "district": "NTR", "state": "Andhra Pradesh", "isPrimary": False},
]


async def seed_database(db: Any, settings: Settings, *, include_scenario_3_bookings: bool = True) -> dict[str, Any]:
    """Idempotently populate locations, departments, services, users, officers, and sample bookings."""
    now = utc_now()
    today = local_today_str(settings.app_timezone)
    pw_hash = hash_password(DEMO_PASSWORD)

    # 1. Locations
    loc_ids: dict[str, Any] = {}
    for loc in LOCATIONS_SEED:
        await db.locations.update_one({"code": loc["code"]}, {"$setOnInsert": {**loc, "createdAt": now}}, upsert=True)
        doc = await db.locations.find_one({"code": loc["code"]})
        loc_ids[loc["code"]] = doc["_id"]

    # 2. Departments & Services
    dept_ids: dict[str, Any] = {}
    svc_ids: dict[tuple[str, str], Any] = {}  # (loc_code, service_code) -> _id

    for dept in DEPARTMENTS_SEED:
        await db.departments.update_one(
            {"code": dept["code"]},
            {
                "$setOnInsert": {
                    "code": dept["code"],
                    "name": dept["name"],
                    "description": dept["description"],
                    "icon": dept["icon"],
                    "order": dept["order"],
                    "createdAt": now,
                }
            },
            upsert=True,
        )
        dept_doc = await db.departments.find_one({"code": dept["code"]})
        dept_ids[dept["code"]] = dept_doc["_id"]

        for loc_code, loc_oid in loc_ids.items():
            for s_code, s_name, s_desc, avg_min, docs in dept["services"]:
                await db.services.update_one(
                    {"locationId": loc_oid, "serviceCode": s_code},
                    {
                        "$setOnInsert": {
                            "departmentId": dept_doc["_id"],
                            "departmentName": dept["name"],
                            "locationId": loc_oid,
                            "serviceCode": s_code,
                            "serviceName": s_name,
                            "description": s_desc,
                            "requiredDocs": docs,
                            "avgProcessingMinutes": avg_min,
                            "slotCapacityPerOfficer": settings.slot_capacity_per_officer,
                            "isActive": True,
                            "createdAt": now,
                        }
                    },
                    upsert=True,
                )
                s_doc = await db.services.find_one({"locationId": loc_oid, "serviceCode": s_code})
                svc_ids[(loc_code, s_code)] = s_doc["_id"]

    # 3. Users (Citizens + Admin)
    users_seed = [
        {"name": "Ravi Kumar", "phone": "+919876543210", "email": "ravi.kumar@example.in", "age": 28, "isDisabled": False, "role": UserRole.CITIZEN.value},
        {"name": "Lakshmi Devi", "phone": "+919876543211", "email": "lakshmi.devi@example.in", "age": 68, "isDisabled": False, "role": UserRole.CITIZEN.value},
        {"name": "Suresh Babu", "phone": "+919876543212", "email": "suresh.babu@example.in", "age": 41, "isDisabled": True, "role": UserRole.CITIZEN.value},
        {"name": "Ananya Sharma", "phone": "+919876543213", "email": "ananya.s@example.in", "age": 34, "isDisabled": False, "role": UserRole.CITIZEN.value},
        {"name": "SlotSync Admin", "phone": "+919800000001", "email": "admin@slotsync.gov.in", "age": 38, "isDisabled": False, "role": UserRole.ADMIN.value},
    ]
    user_ids: dict[str, Any] = {}
    for u in users_seed:
        await db.users.update_one(
            {"phone": u["phone"]},
            {
                "$setOnInsert": {
                    **u,
                    "isPhoneVerified": True,
                    "passwordHash": pw_hash,
                    "createdAt": now,
                    "updatedAt": now,
                }
            },
            upsert=True,
        )
        u_doc = await db.users.find_one({"phone": u["phone"]})
        user_ids[u["phone"]] = u_doc["_id"]

    # 4. Officers (pre-approved for immediate testing + 2 pending for Admin approval)
    officers_seed = [
        # Kakinada RTO has 2 officers for License Renewal (enabling SRS Scenarios 1, 2, 3)
        ("EMP_RTO_101", "K. Venkateswara Rao", "+919100000101", "RTO", "KKD", 1, ["RTO-LR", "RTO-VR", "RTO-PC", "RTO-NP"], True, AttendanceStatus.AVAILABLE.value),
        ("EMP_RTO_102", "M. Padmavathi", "+919100000102", "RTO", "KKD", 2, ["RTO-LR", "RTO-VR", "RTO-PC"], True, AttendanceStatus.AVAILABLE.value),
        # Other Kakinada Departments
        ("EMP_BNK_201", "S. Narayana Murthy", "+919100000201", "BNK", "KKD", 1, ["BNK-LN", "BNK-SC", "BNK-AU", "BNK-KY"], True, AttendanceStatus.AVAILABLE.value),
        ("EMP_BNK_202", "P. Haritha", "+919100000202", "BNK", "KKD", 2, ["BNK-AU", "BNK-KY"], True, AttendanceStatus.AVAILABLE.value),
        ("EMP_REV_301", "R. Subba Rao", "+919100000301", "REV", "KKD", 1, ["REV-LD", "REV-IC"], True, AttendanceStatus.AVAILABLE.value),
        ("EMP_PST_401", "G. Kavitha", "+919100000401", "PST", "KKD", 1, ["PST-BA", "PST-SC"], True, AttendanceStatus.AVAILABLE.value),
        ("EMP_MUN_501", "D. Prasad", "+919100000501", "MUN", "KKD", 1, ["MUN-PT", "MUN-BD", "MUN-TL"], True, AttendanceStatus.AVAILABLE.value),
        ("EMP_ELC_601", "T. Srinivas", "+919100000601", "ELC", "KKD", 1, ["ELC-MU", "ELC-SL"], True, AttendanceStatus.AVAILABLE.value),
        # Vijayawada Secondary Location Officers
        ("EMP_RTO_VJA1", "V. Rajasekhar", "+919100000701", "RTO", "VJA", 1, ["RTO-LR", "RTO-VR", "RTO-PC", "RTO-NP"], True, AttendanceStatus.AVAILABLE.value),
        ("EMP_BNK_VJA1", "N. Madhavi", "+919100000702", "BNK", "VJA", 1, ["BNK-LN", "BNK-SC", "BNK-AU", "BNK-KY"], True, AttendanceStatus.AVAILABLE.value),
        ("EMP_REV_VJA1", "B. Chandra Sekhar", "+919100000703", "REV", "VJA", 1, ["REV-LD", "REV-IC"], True, AttendanceStatus.AVAILABLE.value),
        ("EMP_PST_VJA1", "K. Swapna", "+919100000704", "PST", "VJA", 1, ["PST-BA", "PST-SC"], True, AttendanceStatus.AVAILABLE.value),
        ("EMP_MUN_VJA1", "M. Kishore", "+919100000705", "MUN", "VJA", 1, ["MUN-PT", "MUN-BD", "MUN-TL"], True, AttendanceStatus.AVAILABLE.value),
        ("EMP_ELC_VJA1", "A. Jagadish", "+919100000706", "ELC", "VJA", 1, ["ELC-MU", "ELC-SL"], True, AttendanceStatus.AVAILABLE.value),
        # Pending Officers (for Admin Approval Dashboard)
        ("EMP_RTO_901", "Ch. Ramesh (Pending)", "+919100000901", "RTO", "KKD", 3, ["RTO-LR", "RTO-NP"], False, None),
        ("EMP_MUN_902", "S. Deepika (Pending)", "+919100000902", "MUN", "KKD", 2, ["MUN-BD", "MUN-TL"], False, None),
    ]
    officer_ids: dict[str, Any] = {}
    for emp_id, name, phone, d_code, l_code, counter, s_codes, approved, att_status in officers_seed:
        att_doc = (
            {"date": today, "status": att_status, "checkInTime": now}
            if approved and att_status
            else None
        )
        await db.officers.update_one(
            {"employeeId": emp_id},
            {
                "$setOnInsert": {
                    "employeeId": emp_id,
                    "name": name,
                    "phone": phone,
                    "isPhoneVerified": True,
                    "passwordHash": pw_hash,
                    "departmentId": dept_ids[d_code],
                    "locationId": loc_ids[l_code],
                    "counterNumber": counter,
                    "serviceIds": [svc_ids[(l_code, sc)] for sc in s_codes],
                    "isApproved": approved,
                    "dailyAttendance": att_doc,
                    "createdAt": now,
                    "updatedAt": now,
                }
            },
            upsert=True,
        )
        o_doc = await db.officers.find_one({"employeeId": emp_id})
        officer_ids[emp_id] = o_doc["_id"]

    # 5. Historical Completed Bookings (~100 records) for ML & Admin Analytics
    existing_hist = await db.bookings.count_documents({"isSeedHistorical": True})
    if existing_hist == 0:
        rng = random.Random(42)
        all_svcs = await db.services.find({"locationId": loc_ids["KKD"]}).to_list(length=50)
        hist_docs: list[dict[str, Any]] = []
        ravi_id = user_ids["+919876543210"]
        periods = ["09:30-11:00", "11:00-12:30", "13:30-15:00", "15:00-16:30"]
        for i in range(96):
            svc = rng.choice(all_svcs)
            days_ago = rng.randint(1, 14)
            appt_date = (now - timedelta(days=days_ago)).date().isoformat()
            period = rng.choice(periods)
            q_len = rng.randint(1, 18)
            base_dur = float(svc.get("avgProcessingMinutes", 6.5))
            proc_min = max(2.0, round(base_dur * rng.uniform(0.75, 1.3), 2))
            actual_wait = max(2.0, round((q_len * proc_min) / 2.0 + rng.uniform(-1.5, 3.0), 1))
            pred_wait = max(1, int(round(actual_wait + rng.uniform(-2.5, 2.5))))
            created_at = now - timedelta(days=days_ago, minutes=int(actual_wait + proc_min + 10))
            called_at = created_at + timedelta(minutes=actual_wait)
            completed_at = called_at + timedelta(minutes=proc_min)
            d_code = svc["serviceCode"].split("-")[0]
            hist_docs.append(
                {
                    "tokenNumber": f"{d_code}H{i + 1:03d}",
                    "citizenId": ravi_id,
                    "applicantName": f"Historical Citizen {i + 1}",
                    "applicantPhone": "+919876543210",
                    "applicantAge": rng.randint(21, 72),
                    "applicantIsDisabled": rng.random() < 0.08,
                    "serviceId": svc["_id"],
                    "serviceName": svc["serviceName"],
                    "serviceCode": svc["serviceCode"],
                    "departmentName": svc["departmentName"],
                    "locationId": loc_ids["KKD"],
                    "assignedOfficerId": officer_ids["EMP_RTO_101"],
                    "appointmentDate": appt_date,
                    "slotPeriod": period,
                    "queuePosition": None,
                    "priorityTier": 3,
                    "priorityReason": "standard",
                    "serviceFormData": {},
                    "status": BookingStatus.COMPLETED.value,
                    "predictedWaitMinutes": pred_wait,
                    "actualWaitMinutes": actual_wait,
                    "processingMinutes": proc_min,
                    "historicalQueueLength": q_len,
                    "historicalActiveOfficers": 2,
                    "isSeedHistorical": True,
                    "calledAt": called_at,
                    "completedAt": completed_at,
                    "createdAt": created_at,
                    "updatedAt": completed_at,
                }
            )
        if hist_docs:
            await db.bookings.insert_many(hist_docs)

    # 6. Scenario 3 Live Bookings (Kakinada RTO License Renewal: 22 booked in 11:00-12:30, 6 in 13:30-15:00)
    if include_scenario_3_bookings:
        lr_id = svc_ids[("KKD", "RTO-LR")]
        kkd_id = loc_ids["KKD"]
        existing_today = await db.bookings.count_documents(
            {"locationId": kkd_id, "serviceId": lr_id, "appointmentDate": today, "slotPeriod": "11:00-12:30"}
        )
        if existing_today == 0:
            demo_citizens = [
                user_ids["+919876543210"],  # Ravi (Standard)
                user_ids["+919876543211"],  # Lakshmi (Senior)
                user_ids["+919876543212"],  # Suresh (Disabled)
                user_ids["+919876543213"],  # Ananya (Standard)
            ]
            names = [
                ("Ravi Kumar", 28, False),
                ("Lakshmi Devi", 68, False),
                ("Suresh Babu", 41, True),
                ("Ananya Sharma", 34, False),
            ]
            live_docs: list[dict[str, Any]] = []
            # 22 bookings in 11:00-12:30 (capacity = 30 with 2 officers; marking Officer 2 absent drops cap -> 15 -> 7 overflow!)
            for pos in range(1, 23):
                c_idx = (pos - 1) % len(demo_citizens)
                c_name, c_age, c_dis = names[c_idx]
                tier, reason = compute_priority_tier(c_age, c_dis)
                live_docs.append(
                    {
                        "tokenNumber": f"RTO{pos:03d}",
                        "citizenId": demo_citizens[c_idx],
                        "applicantName": c_name if pos <= 4 else f"{c_name} ({pos})",
                        "applicantPhone": f"+9198765432{10 + c_idx}",
                        "applicantAge": c_age,
                        "applicantIsDisabled": c_dis,
                        "serviceId": lr_id,
                        "serviceName": "License Renewal",
                        "serviceCode": "RTO-LR",
                        "departmentName": "RTO",
                        "locationId": kkd_id,
                        "assignedOfficerId": None,
                        "appointmentDate": today,
                        "slotPeriod": "11:00-12:30",
                        "queuePosition": pos,
                        "priorityTier": tier,
                        "priorityReason": reason,
                        "serviceFormData": {"licenseNumber": f"AP0520200012{pos:03d}", "vehicleClass": "LMV"},
                        "status": BookingStatus.CONFIRMED.value,
                        "predictedWaitMinutes": max(2, int(round(((pos - 1) * 6.5) / 2.0))),
                        "actualWaitMinutes": None,
                        "suggestedSlot": None,
                        "rescheduleReason": None,
                        "calledAt": None,
                        "completedAt": None,
                        "createdAt": now - timedelta(minutes=(60 - pos)),
                        "updatedAt": now - timedelta(minutes=(60 - pos)),
                    }
                )
            # 6 bookings in 13:30-15:00 (lots of seats left for adaptive reschedule!)
            for idx in range(1, 7):
                pos_token = 22 + idx
                c_idx = (idx - 1) % len(demo_citizens)
                c_name, c_age, c_dis = names[c_idx]
                tier, reason = compute_priority_tier(c_age, c_dis)
                live_docs.append(
                    {
                        "tokenNumber": f"RTO{pos_token:03d}",
                        "citizenId": demo_citizens[c_idx],
                        "applicantName": c_name,
                        "applicantPhone": f"+9198765432{10 + c_idx}",
                        "applicantAge": c_age,
                        "applicantIsDisabled": c_dis,
                        "serviceId": lr_id,
                        "serviceName": "License Renewal",
                        "serviceCode": "RTO-LR",
                        "departmentName": "RTO",
                        "locationId": kkd_id,
                        "assignedOfficerId": None,
                        "appointmentDate": today,
                        "slotPeriod": "13:30-15:00",
                        "queuePosition": idx,
                        "priorityTier": tier,
                        "priorityReason": reason,
                        "serviceFormData": {"licenseNumber": f"AP0520210045{idx:03d}", "vehicleClass": "MCWG + LMV"},
                        "status": BookingStatus.CONFIRMED.value,
                        "predictedWaitMinutes": max(1, int(round(((idx - 1) * 6.5) / 2.0))),
                        "actualWaitMinutes": None,
                        "suggestedSlot": None,
                        "rescheduleReason": None,
                        "calledAt": None,
                        "completedAt": None,
                        "createdAt": now - timedelta(minutes=(30 - idx)),
                        "updatedAt": now - timedelta(minutes=(30 - idx)),
                    }
                )
            await db.bookings.insert_many(live_docs)
            # Set atomic counter above seeded RTO tokens so new bookings start at RTO029.
            await db.counters.update_one(
                {"_id": f"{kkd_id}:RTO:{today}"},
                {"$max": {"seq": 28}},
                upsert=True,
            )
            await db.slot_schedules.update_one(
                {"locationId": kkd_id, "serviceId": lr_id, "date": today, "slotPeriod": "11:00-12:30"},
                {"$set": {"activeOfficersCount": 2, "maxCapacity": 30, "bookedCount": 22, "isLunchBreak": False}},
                upsert=True,
            )
            await db.slot_schedules.update_one(
                {"locationId": kkd_id, "serviceId": lr_id, "date": today, "slotPeriod": "13:30-15:00"},
                {"$set": {"activeOfficersCount": 2, "maxCapacity": 30, "bookedCount": 6, "isLunchBreak": False}},
                upsert=True,
            )

    return {
        "locationIds": loc_ids,
        "departmentIds": dept_ids,
        "serviceIds": svc_ids,
        "userIds": user_ids,
        "officerIds": officer_ids,
        "today": today,
    }


async def _main() -> None:
    settings = get_settings()
    manager = DatabaseManager(settings)
    await manager.connect()
    try:
        if settings.auto_create_indexes:
            await ensure_indexes(manager.db)
        summary = await seed_database(manager.db, settings)
        print("SlotSync seed completed successfully!")
        print(f"  Date seeded: {summary['today']}")
        print(f"  Locations: {len(summary['locationIds'])}, Departments: {len(summary['departmentIds'])}, Services: {len(summary['serviceIds'])}")
        print("\nDemo Credentials (all use password: Password@123):")
        print("  Citizen (Standard):       9876543210  (Ravi Kumar, Age 28)")
        print("  Citizen (Senior 60+):     9876543211  (Lakshmi Devi, Age 68)")
        print("  Citizen (Diff. Abled):    9876543212  (Suresh Babu, Tier 1)")
        print("  Officer 1 (RTO Ctr 1):    EMP_RTO_101 (Approved)")
        print("  Officer 2 (RTO Ctr 2):    EMP_RTO_102 (Approved — mark absent for Scenario 3!)")
        print("  Pending Officer:          EMP_RTO_901 (Needs Admin approval)")
        print("  Admin:                    admin@slotsync.gov.in")
    finally:
        await manager.close()


if __name__ == "__main__":
    asyncio.run(_main())
