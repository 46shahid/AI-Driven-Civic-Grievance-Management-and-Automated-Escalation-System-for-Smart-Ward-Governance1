# Project audit

Audited state: `main` at commit `a1e15b1`. Work described as "fixed" or "added" is on the `research-ui-upgrade` branch.
Findings marked **confirmed** were reproduced by running the code; the others come from reading it.

## 1. Technology stack

| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite 5, Tailwind CSS 3, React Router 6, Axios, Recharts, Leaflet |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, APScheduler |
| Authentication | JWT (HS256), bcrypt password hashes, four roles |
| Database | SQLite by default; PostgreSQL 16 through Docker Compose |
| AI in the app | Google Gemini (optional), keyword rules (default), TF-IDF, scikit-learn gradient boosting |
| Research | pandas, scikit-learn, matplotlib, NYC 311 open data |

No framework change is needed. All upgrades keep this stack.

## 2. Architecture

```
React single-page app ── JSON over HTTP, bearer token ──> FastAPI routers (backend/app/api)
                                                            │
                                                            ├─ services: AI, duplicates, priority, assignment,
                                                            │            risk, wards, storage, audit, notifications
                                                            ├─ scheduler thread: deadlines, waiting complaints, retraining
                                                            └─ SQLAlchemy models ──> SQLite or PostgreSQL

ml/  offline experiments on public data. The app does not load any model from here.
```

The backend is a modular monolith, which suits this size. The scheduler runs inside the API process, so running several API
workers would also run several schedulers. Keep one worker, or move the scheduler to its own process before scaling.

## 3. Database

Sixteen tables. `complaints` is the centre, with one-to-one `complaint_locations`, `priority_analysis` and `resolutions`, and
one-to-many `complaint_images`, `complaint_analysis`, `complaint_assignments`, `complaint_duplicates`, `escalations`,
`status_history`, `audit_logs` and `notifications`. Supporting tables: `users`, `departments`, `wards`, `system_settings`.

| Finding | Status |
|---|---|
| Alembic is installed but has no migrations. Tables come from `create_all`, and new columns from a startup helper. | Fixed: migrations run at startup and accept databases made by earlier versions |
| Frequently filtered columns (`complaints.status`, `citizen_id`, `department_id`, `ward_id`) have no index. | Fixed |
| Times are stored as UTC without a timezone. | Display fixed in the frontend; storage unchanged |
| Deleting a complaint left rows pointing at it, which fails when foreign keys are enforced (**confirmed**). | Fixed |
| Deleting a complaint left its photos in storage (**confirmed**). | Fixed |
| Wards are centre points, so a complaint goes to the nearest centre and not to the ward that contains it. | Open |

## 4. AI and ML components

| Component | What it really is |
|---|---|
| Image and text analysis | Gemini when configured. Otherwise keyword rules that do **not** look at the image. |
| Complaint writing | Gemini, or a text template |
| Duplicate detection | TF-IDF similarity ≥ 0.70, distance ≤ 100 m, same category |
| Priority | Weighted sum of five factors, with an explanation |
| SLA-breach risk | Gradient boosting trained on the installation's own history; a smoothed historical rate until 120 outcomes exist |
| Offline research | Breach prediction and duplicate detection on NYC 311 |

The demo mode's "confidence" is a fixed number, not a probability.

## 5. Implemented features

Registration and login, guided complaint submission, map location, duplicate warning, priority with explanation, automatic and
manual officer assignment, acknowledgement, two deadline escalations, early risk warnings, resolution with a photo, citizen
close and reopen, notifications, audit log, role dashboards, analytics, ward summary API, and editable settings.

## 6. Missing or incomplete at the audited commit

| Gap | Status |
|---|---|
| Commit `a1e15b1` is titled "Citizen can withdraw a complaint", but it contains no withdraw feature | Added in the UI, using the existing delete endpoint |
| Reassigning an escalated complaint existed in the API only | Added in the UI |
| No landing page; ward analytics had no screen | Added |
| No silent-ward detection, fairness view, risk explanation or evidence check | Added |
| Admins could edit the AI mode and scheduler interval with no effect | Interval now applies; AI mode is read-only |
| No password reset or login rate limit | Added, with email or an administrator's link |
| No email or SMS about complaints | Email to residents added, to confirmed addresses only; SMS open |
| No before-and-after repair verification model | Open; needs labelled image pairs |

## 7. Code quality and security

| Severity | Finding | Status |
|---|---|---|
| High | An officer from another department could edit and resolve a complaint they could not view (**confirmed**) | Fixed |
| High | Any signed-in user could read another complaint's assignment, escalations and resolution (**confirmed**) | Fixed |
| High | An HTML file labelled as an image was stored and served as a web page (**confirmed**) | Fixed: type comes from file content |
| High | In live AI mode the server fetched any URL a user supplied | Fixed: only the configured storage bucket |
| High | Acknowledged work that was never started did not escalate; a second missed deadline was ignored (**confirmed**) | Fixed |
| High | After a resolution escalation the officer's page offered no way to finish the work | Fixed |
| Medium | Escalations stayed open after the complaint was resolved (**confirmed**) | Fixed |
| Medium | The analytics endpoint used an SQLite-only function | Fixed |
| Medium | Docker saved uploads outside the mounted folder, and the frontend proxy pointed at its own container | Fixed; GitHub builds and starts the Docker setup on every pull request |
| Medium | Server errors returned internal exception text | Fixed |
| Medium | Officers and heads could read the audit log of every department | Fixed |
| Medium | The default JWT secret is public | Fixed: a public or short secret is never used, and PostgreSQL installations do not start with one |
| High | `python-jose`, `python-multipart`, `starlette` and `pillow` had published vulnerabilities, including in code that reads uploads and logins | Updated; `python-jose` replaced by PyJWT. One Pillow entry (CVE-2026-137940) had no fix on 1 January 2027 |
| Medium | Sessions lasted 24 hours and could not be ended; disabling and enabling an account revived them | Fixed: 1 hour idle, 12 hours at most, and ended by a password change |
| Medium | A department head without a department was shown every complaint that had no department | Fixed |
| High | On PostgreSQL, escalating a complaint nobody acknowledged failed halfway: it was marked as escalated, but neither the department head nor the resident was told. SQLite was not affected | Fixed, with a test on both databases |
| Medium | The Docker database used a public default password | Fixed: you set your own, and it does not start without one |
| Low | Access tokens are kept in `localStorage` | Open; shorter sessions limit the harm |
| Low | Anyone with a photo's link can open it | Open |
| Low | `results.zip`, `results_all.zip`, two `.patch` files and editor files in `.github/modernize/` are committed | Left in place for the owner to decide |

## 8. Performance

| Finding | Status |
|---|---|
| The admin complaints page made one request per complaint (up to 30) to draw its map | Fixed: one endpoint |
| Each new complaint loaded every same-category location with its own query, and stored a row for each comparison | Fixed: one joined query, nearby complaints only |
| The frontend shipped as one 868 kB script (248 kB compressed) | Fixed: pages load on demand |
| Risk training runs several queries per complaint | Open; fine for thousands of complaints, not for hundreds of thousands |
| The complaint list returned the newest 50 items, and search, filters and the officer's "Do next" list only looked at those | Fixed: pages, search and order come from the database. With 200,000 synthetic complaints on PostgreSQL, a first page took 1–65 ms and a search up to 0.5 s |

## 9. UI/UX weaknesses at the audited commit

Fixed sidebar that left little room on phones; no dark theme; table rows that only worked with a mouse; form fields without
linked labels on several pages; full page reloads on navigation; failed requests left an endless spinner; times shown 5.5 hours
off in India; raw setting keys shown to admins; pie charts with arbitrary colours.

## 10. Existing research contributions

1. Breach prediction at creation time with a replay of early against deadline-based escalation, on real NYC 311 data.
2. Learned duplicate detection against rule baselines, using agencies' own "closed as duplicate" labels.
3. Good practice already present: time-based splits, creation-time features, strong baselines, bootstrap intervals.

### Two problems found in the existing experiments

**Time windows were wrong (confirmed).** `ml/features.py` assumed nanosecond timestamps, but pandas 3 loads this data in
microseconds, so every window was 1,000 times too long. In the committed Queens features, "district reports in the last 24 hours"
averages 10,839 for the busiest district; the correct value is 64. The "GPS, 30 days" duplicate rule had, in effect, no time limit.
This is fixed and covered by a regression test. Rerunning the same experiments changes the numbers slightly and leaves
the conclusions the same:

| Queens 2025 | As committed | Corrected |
|---|---|---|
| Breach prediction, gradient boosting, ROC-AUC | 0.703 | 0.709 |
| Duplicates, gradient boosting, F1 | 0.671 | 0.682 |
| Duplicates, GPS rule, F1 | 0.248 | 0.270 |

**Labels leaked across the split.** Training labels near the cutoff used closures that happened after it, and complaints still open
but not yet due were dropped. The new pipeline uses a complaint only when its outcome was already observable.

Use `research_results/` in any paper. `results_queens/`, `results.zip` and `results_all.zip` are superseded.

## 11. Implementation roadmap

| Step | Scope | Status |
|---|---|---|
| 1 | Fix access control, escalation gaps, uploads and deletion, with tests | Done |
| 2 | Fix the time-window bug; leakage-controlled pipeline; rerun on two boroughs | Done |
| 3 | Ward equity, risk explanation, inflation-resistant recurrence, evidence reuse check | Done |
| 4 | Interface redesign on a shared component set | Done |
| 5 | Alembic migrations, indexes, login limits, password reset, shorter sessions, automatic checks | Done |
| 6 | Paging and search | Done |
| 7 | Email updates to residents | Done |
| 8 | Silent-ward method tested on public Bengaluru data | Done; weak in small wards |
| 9 | Silent-ward alert suited to small wards | Done; better, still misses many drops |
| 10 | Indian complaint history with closing dates, labelled photos, pilot with a municipal partner | Research dependency |
| 11 | Ward boundary polygons, SMS | Next |
