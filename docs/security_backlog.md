# Security Backlog

Source: security review of `main` at `d5469f5` (2026-12-08).

| ID | Title | Closes | Acceptance criteria | Depends on | Status |
|----|-------|--------|---------------------|------------|--------|
| B1 | Register cannot set role | V1 admin self-registration | `/auth/register` ignores `role`; new users are always `instructor`. Admins are created only via `python -m src.api.create_admin`. A self-registered user gets 403 on admin endpoints. | – | done |
| B4 | User-to-instructor link | prerequisite for V2 | `users.instructor_id` nullable unique FK (ON DELETE SET NULL). Migration 004 backfills it by case-insensitive email match. Register does **not** auto-link (emails are unverified); admins link with `PATCH /auth/users/{id}/instructor`. | – | done |
| B2 | Instructors router auth | V3 unauthenticated PII and edits | Writes need admin. Reads need login. Availability writes: admin or the linked instructor. Anonymous → 401, instructor write → 403. | – | done |
| B3 | Event-dates create/update auth | V4 unauthenticated schedule edits | POST/PUT need admin. POST and PUT enforce the `registered_students` bounds (0..`max_students`). | – | done |
| B5 | Allocation ownership | V2 allocations IDOR | List needs login. Create/delete: admin can act on any allocation; an instructor only on their own linked `instructor_id`, otherwise 403 (includes self-withdrawal). | B4 | done |
| B7 | Fail closed on missing JWT secret | hardening | The API refuses to start when `JWT_SECRET_KEY` is unset or shorter than 32 chars. `manage.sh api:start` supplies one. | – | done |
| B8 | Frontend login | enables B6 | Login screen posts to `/auth/token`. Token is kept in sessionStorage and sent as a Bearer header. A 401 logs the user out. The dashboard is picked from the `/auth/me` role. | – | done |
| B6 | Lock down reads | data exposure | All GETs on events, event-dates, reports and allocations need login. `/health` and `/auth/token` stay open. | B8 | done |
| B9 | Admin-verified accounts | open signup (residual after B1–B8) | Only emails of existing instructors can register, and `/auth/register` answers identically for every email (202). New and existing accounts start unverified and cannot log in or use old tokens. Admins approve or reject requests under Admin View → Accounts; approval links the account to the instructor with the same email. Migration 005 marks all existing users unverified, so admins re-enable themselves with `python -m src.api.create_admin --email …`. | B4 | done |
