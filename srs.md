# SlotSync: Software Requirements Specification (SRS), Workflows & Schema

**Project Title:** SlotSync — An ML-Driven Queue Prediction and Adaptive Scheduling System  
**Tech Stack:** React.js (Frontend) · Python FastAPI (Backend) · MongoDB (Database) · Scikit-learn Gradient Boosting (ML) · WebSockets (Real-Time) · JWT (Auth)

---

## 1. Key Architectural Decisions

1. **Race-Condition Priority Queue (Non-Degrading):**  
   Priority tiers (`1` = Differently Abled, `2` = Senior Citizen 60+, `3` = Standard) act strictly as a **concurrency tie-breaker** when multiple users click *Book Now* simultaneously for the same slot (or compete for the final seat). Once a booking is confirmed, its queue position is **locked against degradation**—later senior/disabled bookings will never push an already-booked citizen backward.
2. **Pooled Service Bookings:**  
   Bookings are bound to `(locationId, serviceId, date, slotPeriod)` rather than a single `officerId`. Any available officer handling that service pulls the next waiting token via **Call Next**. Rescheduling is triggered only when active capacity drops below total bookings ($B_k > C'_k$).
3. **ML Feature Logging:**  
   Every booking logs `createdAt`, `calledAt`, and `completedAt` to compute actual wait time ($y$) and rolling average service duration ($D$) for Gradient Boosting Regression.

---

## 2. Software Requirements Specification (SRS)

### 2.1 Functional Requirements

| ID | Module | Requirement Description |
| :--- | :--- | :--- |
| **FR-01** | Citizen Auth | Citizens register with Name, OTP-verified Phone, optional Email, and bcrypt-hashed Password; login via Phone + Password with JWT issuance. |
| **FR-02** | Officer Auth | Officers register with unique `employeeId`, Name, OTP-verified Phone, Department, Services (1 or many), Location, and Password; account requires Admin approval before login. |
| **FR-03** | Citizen Profile | Citizens can view/edit Name, Email, Password, Age, and Disability status on `UserInfo`, and log out securely. |
| **FR-04** | Service Discovery | Citizens browse Departments (RTO, Banking, Revenue, Post Office, Municipal, Electrical), view department-specific services, active counter counts, required documents, and real-time ML average wait time. |
| **FR-05** | Slot Availability | System displays a 4-day booking window (Today + next 3 days) with 1.5-hour slots (`09:30–11:00`, `11:00–12:30`, `01:30–03:00`, `03:00–04:30`) and a blocked lunch window (`12:30–01:30`), showing live remaining seats based on pooled active officers (`15 × activeOfficers`). |
| **FR-06** | Race-Condition Priority Booking | Concurrent booking requests for the same slot are ordered by `(priorityTier ASC, requestTimestamp ASC)`. Once confirmed, a booking's queue position never degrades due to later bookings. |
| **FR-07** | Token & Auto-Fill | Booking form auto-fills Name, Phone, Age, and Disability status from the user profile (with an option to save edits back to profile) and issues a unique token (e.g., `RTO025`). |
| **FR-08** | Dynamic Queue Shifting | When an officer marks a citizen `completed` or `no_show` (after a 5-minute grace period), all subsequent waiting tokens in that service pool shift forward automatically. |
| **FR-09** | Officer Attendance | Officers must submit daily availability (`available`, `absent`, `on_break`) upon login before accessing their counter queue. |
| **FR-10** | Pooled Counter Dispatch | Bookings are pooled by service rather than locked to one officer. Any available officer handling that service pulls the next waiting token via **Call Next**. |
| **FR-11** | ML Wait-Time Prediction | A Scikit-learn Gradient Boosting Regression model predicts wait time $\hat{y}$ from queue length ($q$), active officers ($a$), service type ($s$), average processing duration ($D$), and time of day ($t$). |
| **FR-12** | Adaptive Rescheduling | If an officer absence causes booked count to exceed active capacity ($B_k > C'_k$), the scheduler flags excess bookings and recommends the optimal alternative slot minimizing $\hat{y}(X_k) + \alpha \cdot \|t_k - t_{\text{pref}}\|$. |
| **FR-13** | Real-Time Alerts | Citizens receive live WebSocket updates for queue position changes, counter calls, officer absences, and 1-tap reschedule suggestions. |
| **FR-14** | Admin Governance | Admins approve/suspend officer accounts, manage departments/services/locations, and monitor live wait-time and utilization metrics. |

### 2.2 Non-Functional Requirements

| ID | Category | Target Specification |
| :--- | :--- | :--- |
| **NFR-01** | Concurrency & Atomicity | Slot capacity checks and token allocation must prevent double-booking or overbooking under simultaneous requests using atomic MongoDB transactions or priority locks. |
| **NFR-02** | Performance | Standard REST API responses must complete in $< 250\text{ ms}$; ML wait-time inference must complete in $< 100\text{ ms}$. |
| **NFR-03** | Real-Time Latency | WebSocket broadcasts for queue shifts, counter calls, and absence alerts must reach connected clients within $1\text{ second}$. |
| **NFR-04** | Security | Passwords hashed with bcrypt; all protected endpoints enforce JWT authentication and RBAC (`citizen`, `officer`, `admin`); OTPs expire in 5 minutes with rate limiting. |
| **NFR-05** | Reliability & Consistency | If a WebSocket connection drops, the frontend automatically reconnects and syncs current queue state via REST. |
| **NFR-06** | Auditability | Every booking records `createdAt`, `calledAt`, and `completedAt` timestamps to continuously feed historical logs back into the ML model. |

---

## 3. MongoDB Data Collections

### 3.1 `users` (Citizens)
```json
{
  "_id": "ObjectId('...')",
  "name": "Ravi Kumar",
  "phone": "+919876543210",
  "isPhoneVerified": true,
  "email": "ravi@example.com",
  "passwordHash": "$2b$12$...",
  "age": 28,
  "isDisabled": false,
  "role": "citizen",
  "createdAt": "2026-12-01T10:00:00Z"
}
```

### 3.2 `officers` (Employees & Attendance)
```json
{
  "_id": "ObjectId('...')",
  "employeeId": "EMP_RTO_101",
  "name": "K. Venkateswara Rao",
  "phone": "+919876543211",
  "passwordHash": "$2b$12$...",
  "departmentId": "ObjectId('dept_rto')",
  "locationId": "ObjectId('loc_kakinada')",
  "counterNumber": 2,
  "serviceIds": ["ObjectId('srv_license')", "ObjectId('srv_veh_reg')"],
  "isApproved": true,
  "dailyAttendance": {
    "date": "2026-12-05",
    "status": "available",
    "checkInTime": "2026-12-05T09:14:00Z"
  }
}
```

### 3.3 `services` (Department & Service Metadata)
```json
{
  "_id": "ObjectId('srv_license')",
  "departmentName": "RTO",
  "serviceName": "License Renewal",
  "serviceCode": "RTO",
  "locationId": "ObjectId('loc_kakinada')",
  "requiredDocs": ["Existing Driving License", "Address Proof", "Passport Photo"],
  "avgProcessingMinutes": 6.5,
  "slotCapacityPerOfficer": 15
}
```

### 3.4 `bookings` (Tokens, Queue State & ML Logs)
```json
{
  "_id": "ObjectId('...')",
  "tokenNumber": "RTO025",
  "citizenId": "ObjectId('user_101')",
  "serviceId": "ObjectId('srv_license')",
  "locationId": "ObjectId('loc_kakinada')",
  "assignedOfficerId": null,
  "appointmentDate": "2026-12-05",
  "slotPeriod": "11:00-12:30",
  "queuePosition": 9,
  "priorityTier": 3,
  "priorityReason": "standard",
  "serviceFormData": {
    "licenseNumber": "AP0520200012345"
  },
  "status": "confirmed",
  "predictedWaitMinutes": 18,
  "calledAt": null,
  "completedAt": null,
  "createdAt": "2026-12-04T15:30:00Z"
}
```
*(Allowed `status` values: `"confirmed"`, `"in_progress"`, `"completed"`, `"no_show"`, `"reschedule_required"`, `"cancelled"`)*

### 3.5 `slot_schedules` (Fast Capacity Lookups)
```json
{
  "_id": "ObjectId('...')",
  "serviceId": "ObjectId('srv_license')",
  "locationId": "ObjectId('loc_kakinada')",
  "date": "2026-12-05",
  "slotPeriod": "11:00-12:30",
  "activeOfficersCount": 2,
  "maxCapacity": 30,
  "bookedCount": 22,
  "isLunchBreak": false
}
```

---

## 4. FastAPI REST & WebSocket Endpoints

### 4.1 REST APIs (`/api/v1`)

| Method | Endpoint | Role | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/otp/send` | Public | Send 6-digit SMS OTP for phone verification. |
| `POST` | `/auth/citizen/register` | Public | Verify OTP, hash password, create citizen account, return JWT. |
| `POST` | `/auth/citizen/login` | Public | Authenticate citizen via phone + password, return JWT. |
| `POST` | `/auth/officer/register` | Public | Register officer (`isApproved: false`) with `employeeId`, dept, services, location. |
| `POST` | `/auth/officer/login` | Public | Authenticate approved officer via `employeeId` + password, return JWT. |
| `GET` / `PATCH` | `/users/me` | Citizen | Fetch or update `UserInfo` (name, email, password, age, disability status). |
| `GET` | `/departments` | Citizen | List all departments (RTO, Banking, Revenue, Post Office, Municipal, Electrical). |
| `GET` | `/departments/{dept_id}/services` | Citizen | List services with active counter count, docs, and ML avg time. |
| `GET` | `/services/{service_id}/slots` | Citizen | Return 4-day slot grid (`seatsLeft`, `maxCapacity`, `isLunchBreak`, predicted wait). |
| `POST` | `/bookings` | Citizen | Enter priority lock, verify capacity, lock `queuePosition`, generate token. |
| `GET` | `/bookings/my` | Citizen | Fetch active & past bookings with live queue position and predicted wait time. |
| `PATCH` | `/bookings/{booking_id}/reschedule` | Citizen | Move booking to a suggested or user-selected slot; release old seat atomically. |
| `DELETE` | `/bookings/{booking_id}` | Citizen | Cancel booking, free seat, and trigger queue shift broadcast. |
| `POST` | `/officer/attendance` | Officer | Mark daily status (`available`, `absent`, `on_break`). Triggers adaptive rescheduling if `absent`. |
| `GET` | `/officer/queue` | Officer | Fetch live sorted queue for the officer's assigned services and current slot. |
| `POST` | `/officer/queue/call-next` | Officer | Atomically claim the top waiting token in the service pool, assign `officerId`, set `calledAt`. |
| `PATCH` | `/officer/bookings/{booking_id}/complete` | Officer | Mark token `completed`, log `completedAt`, recalculate ML wait times, broadcast update. |
| `PATCH` | `/officer/bookings/{booking_id}/no-show` | Officer | Mark token `no_show` after grace period, shift remaining queue forward, broadcast update. |
| `PATCH` | `/admin/officers/{officer_id}/approve` | Admin | Approve or revoke an officer account. |
| `GET` | `/admin/analytics` | Admin | Return department-wide wait times, completed counts, and officer attendance stats. |

### 4.2 WebSocket Endpoints

| Endpoint | Subscribers | Events Pushed |
| :--- | :--- | :--- |
| `WS /ws/queue/{location_id}/{service_id}/{date}/{slot_period}` | Citizens & Officers in that slot | `QUEUE_SHIFTED`, `TOKEN_CALLED`, `SLOT_CAPACITY_CHANGED` |
| `WS /ws/user/{user_id}` | Individual Citizen | `YOUR_TURN`, `OFFICER_ABSENT_RESCHEDULE`, `BOOKING_CONFIRMED` |

---

## 5. Detailed Real-World Step-by-Step Workflows

### Scenario 1: Simultaneous Booking (Race-Condition Priority) vs. Later Booking
**Setup:** Kakinada RTO has **2 active officers** for *License Renewal* in `11:00–12:30` (`maxCapacity = 30`). Currently, **28 seats** are booked (`2 seats left`).

1. **10:00:00.120 AM (Simultaneous Click — Race Condition):**
   - **Ravi** (Age 28, Standard — `priorityTier: 3`) and **Lakshmi** (Age 68, Senior — `priorityTier: 2`) click **Book Now** at the exact same millisecond.
   - Both requests enter the booking priority lock keyed by `Kakinada:LicenseRenewal:2026-12-05:11:00-12:30`.
   - Pending requests are sorted by `(priorityTier ASC, timestamp ASC)`: **Lakshmi** is processed first, **Ravi** second.
   - **Result:** Lakshmi gets **Position #29** (`RTO029`), Ravi gets **Position #30** (`RTO030`).
2. **10:05:00 AM (Non-Degrading Rule):**
   - If Ravi had already booked at **10:00 AM** and received **Position #9** (`RTO009`), and **Suresh** (Differently Abled — `priorityTier: 1`) books at **10:05 AM**, Ravi stays at **Position #9**. Suresh receives **Position #10** (`RTO010`).

### Scenario 2: Pooled Service Execution & Dynamic Shifting (No-Show)
**Setup:** At **11:00 AM**, Officers at **Counter 1** and **Counter 2** serve the *License Renewal* pool. Ravi is waiting at **Position #9** (`RTO009`).

1. **11:00 AM:** Officer 1 clicks **Call Next** (`RTO001`); Officer 2 clicks **Call Next** (`RTO002`). Ravi sees **7 people ahead** and an ML-predicted wait of **24 minutes**.
2. **11:06 AM:** Officer 1 completes `RTO001` (`completedAt: 11:06`), updates rolling average duration ($D$), and calls `RTO003`.
3. **11:11 AM (No-Show):** `RTO003` misses the 5-minute grace period. Officer 1 clicks **Mark No-Show** and calls `RTO004`.
4. **Live Shift:** Backend recalculates queue length ($q$) and ML wait time, pushing `QUEUE_SHIFTED` via WebSocket. Ravi's screen updates live without refresh.

### Scenario 3: Officer Unavailability & Adaptive Rescheduling
**Setup:** Kakinada RTO has **2 officers** for *License Renewal* on `2026-12-05`.
- `11:00–12:30`: `maxCapacity = 30`, `bookedCount = 22`.
- `01:30–03:00`: `maxCapacity = 30`, `bookedCount = 6`.

1. **09:15 AM:** Officer 2 marks daily attendance as **Absent**.
2. **Capacity Check:** `activeOfficersCount` drops from `2` $\rightarrow$ `1`, so $C'_k = 15$. For `11:00–12:30`, $B_k (22) > C'_k (15)$ $\rightarrow$ **7 overflow bookings** (`#16`–`#22`).
3. **Adaptive Cost Function:** Scheduler evaluates feasible slots using $k^* = \arg\min_k [\hat{y}(X_k) + \alpha \cdot \|t_k - t_{\text{pref}}\|]$ and selects Today `01:30–03:00` (9 seats left, low predicted wait).
4. **1-Tap Reschedule:** Citizens `#1`–`#15` remain confirmed. Citizens `#16`–`#22` receive an instant WebSocket + SMS alert with a **1-Tap Accept Suggested Slot** button.

---

## 6. 4-Member Team Task Division

| Member | Role | Core Responsibilities |
| :--- | :--- | :--- |
| **Member 1** | Frontend (Citizen App) | Landing page, Auth (OTP + JWT), Home hero (My Bookings + Departments), Service Details, 4-day Slot Booking UI, `UserInfo`, WebSocket live tracker. |
| **Member 2** | Frontend (Officer & Admin) | Officer Registration/Login, Daily Attendance gate, Counter Queue Dashboard (Call Next, Complete, No-Show), Admin Officer Approval & Analytics Dashboard. |
| **Member 3** | Backend (FastAPI & DB) | MongoDB schemas (`users`, `officers`, `services`, `bookings`, `slot_schedules`), JWT + RBAC middleware, Race-Condition Priority Lock, REST APIs, WebSocket manager. |
| **Member 4** | ML & Adaptive Scheduler | Synthetic/historical dataset generation, Scikit-learn Gradient Boosting wait-time model (`predict_wait`), Adaptive Rescheduling engine ($k^*$), model evaluation (MAE, RMSE, $R^2$). |