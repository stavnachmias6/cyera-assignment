# Automation Approach

This document explains how the UI test framework for the DSPM Portal is built, the decisions behind it, and the trade-offs.

**Stack:** Python 3.12 · Playwright (sync API) · pytest · pytest-playwright · pytest-html

---

## 1. How the solution is structured

```
automation/
├── conftest.py                     # fixtures (login, Reset Data teardown) + reporting hooks
├── pytest.ini                      # browser, artifacts, HTML report, logging configuration
├── requirements.txt
├── .env.example                    # BASE_URL, credentials, timeouts
├── config/
│   └── settings.py                 # typed settings read from env / .env
├── pages/
│   ├── base_page.py                # shared navigation + logger
│   ├── app.py                      # facade: one entry point to every page object
│   ├── login_page.py
│   ├── header.py                   # header component: Reset Data
│   ├── scans_page.py               # start a scan, wait for completion, empty state
│   ├── alerts_page.py              # find + open an alert by status / auto-remediate
│   └── components/
│       └── alert_drawer.py         # alert details drawer: every life-cycle action
├── utils/
│   ├── alert_status.py             # status enum + allowed transitions (single source of truth)
│   ├── test_data.py                # actor names, assignees
│   ├── exceptions.py               # domain exceptions
│   └── logger.py
└── tests/
    ├── test_flow_a_manual_remediation.py
    ├── test_flow_b_resolve_then_reopen.py
    └── test_flow_c_auto_remediation_then_reopen.py
```

Three layers, each with one job:

| Layer | Responsibility | Knows about |
|---|---|---|
| **Tests** | Describe the user flow and its expected outcome, step by step, in business terms | Page objects, statuses, test data |
| **Page objects / components** | Encapsulate *how* to do something in the UI (locators, clicks, waits) and verify that the action took effect | Playwright, the DOM |
| **Utils / config** | The domain model (statuses, transition rules), settings, logging, errors | Nothing UI-specific |

A test reads like the assignment's flow description:

```python
app.scans.go_to().start_scan_and_wait()
drawer = app.alerts.go_to().open_first_alert(status=S.OPEN, auto_remediate=False)
drawer.change_status(S.IN_PROGRESS)
drawer.expect_status_audited(S.OPEN, S.IN_PROGRESS, actor=USER_ACTOR)
drawer.assign_to(SECURITY_ANALYST)
drawer.remediate(REMEDIATION_NOTE)
drawer.wait_for_remediation_to_complete()
```

### Why the alert drawer is a *component*, not a page

Nearly all of the life-cycle work happens in the alert details drawer, a dialog that overlays the Alerts page. Modelling it as `AlertDrawer` (scoped to `get_by_role("dialog", name=<alert name>)`) means:

- All three flows share one implementation of status changes, remediation, comments and audit checks.
- Every locator is scoped to *that* alert's dialog, so nothing leaks into the page behind it.
- `AlertsPage` stays small: it finds an alert and hands back a drawer.

### The life cycle is data, not code

`utils/alert_status.py` encodes the assignment's *Alert Status Life Cycle* table once:

```python
USER_TRANSITIONS = {
    S.OPEN: {S.IN_PROGRESS},
    S.IN_PROGRESS: {S.RESOLVED},
    S.REMEDIATION_IN_PROGRESS: set(),
    S.AWAITING_USER_VERIFICATION: {S.RESOLVED, S.REOPENED},
    S.RESOLVED: {S.REOPENED},
    S.REOPENED: {S.IN_PROGRESS},
}
REMEDIABLE_STATUSES = {S.IN_PROGRESS}
```

Each `AlertStatus` member carries both its **UI label** ("Awaiting User Verification") and its **audit-log text** ("REMEDIATED WAITING FOR CUSTOMER"), which differ in the app. A single method, `AlertDrawer.verify_allowed_actions(status)`, uses this table at every status a flow passes through. It asserts that:

1. the status dropdown offers **exactly** the allowed transitions (set equality: nothing missing, nothing extra), and
2. the **Remediate** button is enabled only when the status is in `REMEDIABLE_STATUSES`.

If the product's rules change, only this table changes.

---

## 2. Handling asynchronous status changes

There are three sources of asynchrony, and each is handled differently. **No test uses a fixed sleep.**

### a. Scans (a few seconds)

`ScansPage.start_scan_and_wait()` records how many scans are listed, clicks **Start New Scan**, then waits with retrying assertions until:

- the scan table has one more row, and
- no row shows "Scanning In Progress".

The page polls the API every second while a scan runs, so the assertions simply follow the UI.

### b. Remediation (10–120 seconds)

While the status is *Remediation In Progress*, the drawer polls the alert every 2 seconds. The test relies on Playwright's auto-retrying assertion instead of writing its own loop:

```python
expect(self.status_value).to_have_text("Awaiting User Verification", timeout=150_000)
```

- The timeout (`REMEDIATION_TIMEOUT_MS`, default 150 s) is configurable and leaves headroom above the documented 120 s maximum.
- The test continues the moment the status flips. In observed runs that took 20–50 s, not the worst case.
- The wait goes through the UI, not the API, as the assignment requires ("through the web application only").

### c. System transitions that happen faster than the UI can show

- **Auto-remediation.** For an auto-remediate policy, the scan engine moves the alert from *Open* to *Remediation In Progress* about 30 ms after creating it. The UI therefore never displays these alerts as *Open*. Flow C accepts an alert in either status and then proves the system transition through the audit trail: `OPEN → REMEDIATION IN PROGRESS` by actor **Scan Engine**.
- **The audit panel does not poll.** It reloads only after a user action in the drawer. The *Remediation In Progress → Awaiting User Verification* entry (actor **Remediation Engine**) is therefore asserted right after the next user action (Resolve in Flow A, Reopen in Flow C). At that point it is guaranteed to have been fetched.

### Verifying the audit trail

`expect_status_audited(from, to, actor)` finds an audit entry matching `Status: <FROM> → <TO>`, anchored at the end, so that `IN PROGRESS` never matches `REMEDIATION IN PROGRESS`. It also checks the actor. User actions are attributed to **Admin**. The two system actors are recorded separately in `utils/test_data.py`. Assignment changes are also audited (`Assignee: Unassigned → Security Analyst`).

---

## 3. Locator strategy

The app deliberately avoids `data-testid`, so locators follow what a user (or assistive technology) perceives, in this order of preference:

| Priority | Locator | Used for |
|---|---|---|
| 1 | `get_by_role(role, name=...)` | Buttons (`Start new scan`, `Remediate`, `Post comment`), dialogs (drawer by alert name, Reset modal by title), dropdowns (`Change alert status`, `Assign alert`), listbox options, the `Alert audit log` (`role="log"`), the `Alerts list` table, sidebar links inside the `Main navigation` landmark |
| 2 | `get_by_label(...)` | Form inputs: `Email Address`, `Password`, `Remediation note`, `Comment message`, `Type RESET to confirm` |
| 3 | `get_by_text(..., exact=True)` | Content assertions: posted comment, saved remediation note, empty states |
| 4 | Scoped CSS / XPath | Only where no accessible name exists: table cells by column (`td:nth-child(4)` = Status), the label-adjacent value of the drawer's "Status" and "Was Remediated" fields, collapsible section toggles via `aria-controls` |

Principles:

- **Scope everything.** Drawer locators are children of the drawer dialog. Header actions are children of `<header>`. This matters because the header's *Reset data* button and the modal's confirm button share the accessible name "Reset environment".
- **Match exactly where substrings lie.** Status cells are matched with anchored regexes (`^Open$`), because "Open" is a case-insensitive substring of "Reopened", and "In Progress" is a substring of "Remediation In Progress".
- **Locators are properties**, evaluated lazily, so they never go stale across the app's polling re-renders.

Quirks found while building the tests (and handled):

- The username field is labelled **"Email Address"** but accepts `admin`.
- Pressing **Escape** to close a dropdown also closes the whole drawer, so dropdowns are closed by clicking their trigger again.
- An open drawer overlays the header, so `reset_data()` first navigates to a clean page.

---

## 4. Reuse: page objects, fixtures, utilities

**Page objects and components**

- `BasePage` provides sidebar navigation and a named logger to every page.
- `App` is a facade (`app.scans`, `app.alerts`, `app.header`, `app.login_page`), so tests need one fixture, not five.
- Page-object methods **verify their own effect**. For example, `change_status()` waits for the new status, `add_comment()` waits for the comment to render and the input to clear, and `assign_to()` checks the dropdown and the audit entry. Tests stay short, and a failure points at the step that broke.
- Navigation methods return `self` for readable chaining (`app.alerts.go_to().open_first_alert(...)`).

**Fixtures (`conftest.py`)**

| Fixture | Scope | Purpose |
|---|---|---|
| `base_url` | session | Overrides pytest-base-url from `BASE_URL`, so `page.goto("/scans")` works on any port |
| `browser_context_args` | session | Fixed 1440×900 viewport (the 600 px drawer and the table both fit) |
| `_default_timeouts` | autouse | Applies `DEFAULT_TIMEOUT_MS` to actions and `expect` |
| `app` | function | Logs in, yields the `App` facade, and in teardown **always** runs Reset Data, then verifies the scan list is empty. It runs even when the test fails, so every flow returns the system to its original state. |

**Utilities**

- `alert_status.py`: the status enum and transition rules (section 1).
- `test_data.py`: actor names and assignees shared by all flows.
- `exceptions.py`: domain errors (`LoginError`, `ScanError`, `AlertNotFoundError`, `ResetDataError`) wrap low-level Playwright errors with context about *what* was being attempted. The original error is kept as `__cause__`.
- `settings.py`: typed, validated configuration from the environment or `.env`. It uses `DSPM_USERNAME` rather than `USERNAME`, which Windows always defines.

**Logging, error handling and reporting**

- **Logging:** every page-object action logs at INFO (for example `At 'Resolved' the UI offers ['Reopened'] (expected ['Reopened'])`). Live output goes to the console and a DEBUG-level file goes to `logs/test_run.log`, both configured in `pytest.ini`. A `pytest_runtest_makereport` hook logs every pass, failure and setup/teardown error with its traceback.
- **Error handling:** expected failure points (login, scan, alert lookup, reset) raise domain exceptions with a clear message. Teardown logs a failed reset with its traceback and re-raises it, so it shows up as a test *error* instead of being silently swallowed.
- **Reporting:** `pytest-html` writes a self-contained `reports/report.html`. On failure, a full-page screenshot is embedded in the report, and Playwright keeps a **trace**, **video** and screenshot in `test-results/`. Open the trace with `playwright show-trace`.

---

## 5. What I would do differently or add with more time

1. **Parallel execution with isolated environments.** The tests can't run in parallel against one instance, because Reset Data is global and the flows would wipe each other's data. With pytest-xdist, I would give each worker its own stack (`docker compose -p dspm_<worker>` on distinct ports) and pass a per-worker `base_url`. That keeps the per-flow reset requirement intact.
2. **Faster, API-assisted setup.** Log in once per session and reuse the auth `storage_state`. Optionally seed scans through the API in setup, while still asserting only through the UI.
3. **Deterministic test data.** Today a flow picks the first matching alert from the table. With a seeding hook or a known policy fixture, each test would own a specific alert by ID. That's more predictable and required for parallel runs.
4. **Negative and boundary UI tests.** Invalid login; Reset dialog stays disabled until exactly `RESET` is typed; Remediate disabled and its explanation shown in every non-In-Progress status; empty comments can't be posted; assignee and severity locked when Resolved.
5. **More flows.** Policy create/edit/toggle (including turning auto-remediation on and checking the next scan's alerts), alert filters and search, the dashboard counters, scan history details, and the "re-detected after resolve" behaviour of auto-remediated alerts.
6. **CI pipeline.** A GitHub Actions workflow that starts the stack, waits on `/api/health`, runs the suite, and publishes the HTML report, traces and videos as artifacts.
7. **Richer reporting.** Allure, with steps derived from the page-object log calls, for a step-by-step timeline per flow.
8. **Fewer structural locators.** The XPath/CSS locators for field values and table columns are the most brittle part of the suite. I would ask the frontend team for accessible names (`aria-labelledby` on field values, `scope="col"` headers) or a few targeted test IDs.
9. **Faster remediation in test environments.** A configurable remediation delay (for example, an environment flag) would cut Flows A and C from about 30–60 s to a few seconds without changing the logic under test.
