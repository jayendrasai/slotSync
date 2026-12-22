# Antigravity Prompt — Build the SlotSync Full-Stack Prototype

Copy and paste everything below the line into Antigravity:

---

Build a full-stack working prototype of **SlotSync: An ML-Driven Queue Prediction and Adaptive Scheduling System** for Indian government offices.

### 1. Tech Stack
- **Frontend:** React.js (Vite + Tailwind CSS + Lucide Icons)
- **Backend:** Python FastAPI (with WebSockets and JWT authentication using `python-jose` and `passlib[bcrypt]`)
- **Database:** MongoDB (using `motor` async driver; include a fallback or clean `.env` config + a `seed.py` script that populates realistic Indian government departments, services, officers, and sample bookings)
- **ML Engine:** Scikit-learn `GradientBoostingRegressor` trained on a synthetic historical queue dataset (generated automatically on startup if no `.pkl` model exists) predicting wait time $\hat{y}$ from `[queue_length, active_officers, service_type_encoded, avg_processing_duration, time_of_day_hour]`.

### 2. User Roles & Authentication (JWT)
Implement 3 roles: **Citizen**, **Officer**, and **Admin**.
- **Landing Page:** Explains SlotSync, what it serves, and has Login / Register buttons for Citizens and Officers (plus a quick Demo Login switcher for testing).
- **Citizen Registration:** Name, 10-digit Phone Number with simulated 6-digit OTP verification (display the generated OTP in a toast/console for easy prototype testing), optional Email, Password, Confirm Password (bcrypt hashed).
- **Citizen Login:** Phone Number + Password $\rightarrow$ returns JWT.
- **Officer Registration:** Unique `employeeId`, Name, Phone (OTP), Department, Services handled (multi-select), Location, Password, Confirm Password. Sets `isApproved: false` until Admin approves (seed pre-approved officers for immediate testing).
- **Officer Login:** `employeeId` + Password $\rightarrow$ returns JWT.

### 3. Citizen UI & Workflow
- **Top Bar:**
  - **Top-Left Hamburger (3 lines):** Opens a slide-out drawer with `Services`, `My Bookings`, and `Settings`.
  - **Top-Right Profile Icon:** Opens `UserInfo` page to edit Name, Mobile, Email, Password, Age, Disability Status, and Logout.
- **Home Page (Hero Section):**
  - **My Bookings:** Horizontal scrollable list of booking cards showing Token Number (e.g., `RTO025`), Service Name, Slot Period, Live Queue Position, ML Estimated Wait Time, and a **Reschedule** button.
  - **Departments Grid:** Vertical list/grid of departments: `RTO`, `Banking`, `Revenue Department`, `Post Office`, `Municipal`, `Electrical Department`.
- **Department $\rightarrow$ Services Page:** Clicking a department shows its services (e.g., RTO: License Renewal, Vehicle Registration, Pollution Certificate, Number Plate & Insurance; Banking: Loan, Schemes, Account Updates, KYC; Revenue: Land Registration, Income Certificate; Post Office: Bank Account Updates, Schemes; Electrical: Meter Updation, Service Line Change).
- **Service Details Page:** Shows number of active counters, real-time ML average wait time, required documents checklist, and **Book Slot** button.
- **4-Day Slot Booking Page:**
  - Date selector for Today + next 3 days (4 days total).
  - Time slots: `09:30–11:00`, `11:00–12:30`, `12:30–01:30` (Lunch Break — disabled), `01:30–03:00`, `03:00–04:30`.
  - Each slot shows remaining seats (`maxCapacity = 15 × activeOfficersCount`).
  - Clicking a slot opens a booking form auto-filled with Name, Phone, Age, and Disability status from the user's profile (editable, with a checkbox to "Update Profile") plus service-specific fields.
  - Clicking **Book Now** generates a unique token and locks the citizen's queue position.

### 4. Core Business Logic (CRITICAL)
1. **Pooled Service Bookings:** Bookings are tied to `(locationId, serviceId, date, slotPeriod)`, NOT a single `officerId`. Any available officer assigned to that service can call the next token.
2. **Race-Condition Priority Queue (Non-Degrading):**
   - Priority tiers: `1` = Differently Abled, `2` = Senior Citizen (Age $\ge$ 60), `3` = Standard.
   - Use an async lock/batch queue on `POST /api/v1/bookings` so if multiple citizens click Book simultaneously for the same slot, they are ordered by `(priorityTier ASC, timestamp ASC)`.
   - Once confirmed, a booking's `queuePosition` is **never degraded** by later bookings.
3. **Dynamic Queue Shifting (WebSockets):**
   - When an officer marks a token `completed` or `no_show`, the backend recalculates remaining queue positions and ML wait times, and broadcasts `QUEUE_SHIFTED` via WebSocket so all citizens in that slot see live updates immediately.
4. **Officer Daily Attendance & Adaptive Rescheduling:**
   - Upon login, an Officer must mark their daily availability (`available`, `absent`, `on_break`).
   - If an Officer marks themselves `absent`, recalculate active capacity $C'_k = 15 \times \text{activeOfficersCount}$.
   - If $B_k > C'_k$, mark the excess bookings (last-booked) as `reschedule_required`, run the adaptive scheduler $k^* = \arg\min_k [\hat{y}(X_k) + \alpha \cdot |t_k - t_{\text{pref}}|]$ to find the fastest alternative slot, and push an instant WebSocket notification (`OFFICER_ABSENT_RESCHEDULE`) to affected citizens with a **1-Tap Accept Suggested Slot** button.

### 5. Officer & Admin Dashboards
- **Officer Dashboard:** Daily Attendance toggle, live queue table for their pooled services, and action buttons: **Call Next** (assigns token to officer & logs `calledAt`), **Complete** (logs `completedAt` & updates ML average duration), and **Mark No-Show** (shifts queue forward).
- **Admin Dashboard:** Approve/revoke pending officers and view live KPIs (total bookings, average wait time, active officers per department).

### 6. Deliverables
- Clean project structure (`/backend` and `/frontend`), `requirements.txt`, `package.json`, `seed.py`, and a `README.md` with exact commands to run both servers locally.
- Ensure all API calls, WebSocket connections, and ML predictions work end-to-end without placeholder/broken buttons.