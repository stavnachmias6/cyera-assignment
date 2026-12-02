# DSPM Portal: Playwright UI Automation

End-to-end UI tests for the Mock DSPM Portal, built with **Python + Playwright + pytest**.

All tests interact with the system through the web application only. Shared infrastructure (page objects, fixtures, utilities) lets new flows be added with little code.

For the design decisions (structure, async handling, locator strategy, reuse, trade-offs), see [AUTOMATION_APPROACH.md](AUTOMATION_APPROACH.md).

---

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Docker Desktop | with Docker Compose v2 | Runs the application under test |
| Python | 3.10+ (developed on 3.12) | |
| pip | any recent | Installs the Python dependencies |

Python packages are listed in `requirements.txt`. Playwright also needs a Chromium build, which is installed in the setup steps below.

---

## 1. Start the system

**Option A: launcher** (if your copy of the app includes one). Double-click `start.bat` (Windows) or `start.command` (macOS). It prints the URL when ready, for example `Ready: http://localhost:3000`.

**Option B: Docker Compose**, from the application folder (the one containing `docker-compose.yml`):

```bash
docker compose up -d
./scripts/healthcheck.sh        # optional: verifies API and Web UI respond
```

| Service | URL |
|---|---|
| Web UI | http://localhost:3000 |
| API | http://localhost:8080 |

Login: `admin` / `Aa123456`

If the app runs on a port other than 3000, set `BASE_URL` (see [Configuration](#configuration)).

To stop: `docker compose down`. To stop and delete all data: `docker compose down -v`.

---

## 2. Install the test framework

From the `automation/` folder:

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
playwright install chromium
```

---

## 3. Run the tests

All commands run from the `automation/` folder with the virtual environment active.

```bash
pytest                                  # run the whole suite (headless Chromium)
pytest tests/test_<name>.py             # run one test file
pytest -k "<expression>"                # run tests whose names match an expression
pytest -m <marker>                      # run tests with a marker (list them: pytest --markers)
pytest -m "not slow"                    # skip tests that wait for system-driven status changes
pytest --headed                         # watch the browser
pytest --headed --slowmo 300            # watch, slowed down
```

Markers are declared in `pytest.ini`. Tests marked `slow` wait for the system to finish a remediation, which takes 10–120 s.

> Run the tests **sequentially** (the default). Each test ends with **Reset Data**, which wipes the whole environment, so parallel runs against one app instance would interfere with each other. See *AUTOMATION_APPROACH.md §5* for how to parallelize.

### Results, reports and logs

| Output | Location | Contents |
|---|---|---|
| HTML report | `reports/report.html` | Self-contained report of all tests; a full-page screenshot is embedded for each failure |
| Log file | `logs/test_run.log` | DEBUG-level log of every step, pass, failure and teardown |
| Console | live | INFO-level step log while tests run |
| Failure artifacts | `test-results/<test>/` | Playwright **trace**, **video** and **screenshot**, kept only for failed tests |

To inspect a failure step by step:

```bash
playwright show-trace test-results/<test-folder>/trace.zip
```

### Configuration

Settings come from environment variables or an optional `.env` file in `automation/`. Copy `.env.example` to `.env` to start one.

| Variable | Default | Purpose |
|---|---|---|
| `BASE_URL` | `http://localhost:3000` | Web UI address (use the URL the launcher printed) |
| `DSPM_USERNAME` | `admin` | Login user |
| `DSPM_PASSWORD` | `Aa123456` | Login password |
| `DEFAULT_TIMEOUT_MS` | `10000` | Default timeout for actions and assertions |
| `SCAN_TIMEOUT_MS` | `60000` | Maximum wait for a scan to complete |
| `REMEDIATION_TIMEOUT_MS` | `150000` | Maximum wait for a remediation to complete (documented max is 120 s) |

---

## What the tests verify

Alert life-cycle tests do more than perform the flow's steps. **At every status an alert passes through**, they check:

- the status dropdown offers **only** the transitions allowed by the life-cycle table in `utils/alert_status.py`;
- the **Remediate** button is enabled **only** where the table allows remediation;
- the alert's **audit trail** records each transition, including who made it (the user or a system actor).

**Every test that uses the `app` fixture** gets the Reset Data cleanup automatically. After the test, even a failed one, the fixture runs **Reset Data** through the UI and verifies that the scan history is empty, so the system is back in its original state.

---

## Transition coverage

Which test flow covers each transition of the Alert Status Life Cycle. **Update this table when adding or changing a flow.**

| # | From | To | Flow type | Covered by |
|---|---|---|---|---|
| 1 | Open | In Progress | User | Flow A, Flow B |
| 2 | Open | Remediation In Progress | System | Flow C |
| 3 | In Progress | Resolved | User | Flow B |
| 4 | In Progress | Remediation In Progress | System (triggered by user) | Flow A |
| 5 | Remediation In Progress | Awaiting User Verification | System | Flow A, Flow C |
| 6 | Awaiting User Verification | Resolved | User | Flow A |
| 7 | Awaiting User Verification | Reopened | User | Flow C |
| 8 | Resolved | Reopened | User | Flow B |
| 9 | Reopened | In Progress | User | Flow B, Flow C |

Flow A: `tests/test_flow_a_manual_remediation.py` · Flow B: `tests/test_flow_b_resolve_then_reopen.py` · Flow C: `tests/test_flow_c_auto_remediation_then_reopen.py`

---

## Project structure

```
automation/
├── README.md
├── AUTOMATION_APPROACH.md          # design decisions and trade-offs
├── requirements.txt
├── pytest.ini                      # markers, browser, artifacts, HTML report, logging
├── .env.example                    # configuration template
├── conftest.py                     # shared fixtures + reporting hooks
├── config/                         # settings read from env / .env
├── pages/                          # page objects (one per page) + app facade
│   └── components/                 # reusable UI components (e.g. alert details drawer)
├── utils/                          # domain model (statuses, transitions), test data, exceptions, logging
└── tests/                          # test modules: test_*.py

# generated at run time (git-ignored)
reports/  logs/  test-results/
```

### Adding a test

1. Create `tests/test_<name>.py` and request the `app` fixture. You get a logged-in browser, and Reset Data runs automatically afterwards.
2. Drive the UI through the page objects (`app.scans`, `app.alerts`, `app.header`, …) and the `AlertDrawer` returned by `app.alerts.open_first_alert(...)`.
3. Add new UI interactions as methods on the relevant page object or component, not in the test.
4. Mark the test (`@pytest.mark.<marker>`). Declare any new marker in `pytest.ini`.
5. If the test covers life-cycle transitions, update the [coverage table](#transition-coverage).

---

## Notes

- **Reset Data returns the app to its defaults:** the system policies, with no scans and no alerts. This differs slightly from a fresh `docker compose up`, which starts with one seeded scan and its alerts.
- **Auto-remediate alerts are never visible as *Open*.** The scan engine moves them to *Remediation In Progress* within milliseconds. That transition can only be verified through the audit trail.
- **The audit panel refreshes only after a user action** in the alert drawer. Assert system transitions in the audit trail after the next user action.
- **The login field is labelled "Email Address"** but accepts the username `admin`.

### Troubleshooting

| Symptom | Fix |
|---|---|
| `LoginError` / connection refused | Make sure the app is running (`docker compose ps`) and `BASE_URL` matches its port |
| `ScanError` (scan did not complete) | Check API logs: `docker compose logs api`; raise `SCAN_TIMEOUT_MS` on slow machines |
| Remediation wait timed out | Rare (remediation can take up to 120 s); raise `REMEDIATION_TIMEOUT_MS` |
| `AlertNotFoundError` | The scan produced no matching alert, for example because policies were disabled or edited manually. Run Reset Data (header → *Reset data*) or `docker compose down -v && docker compose up -d` |
| `Executable doesn't exist` (browser) | Run `playwright install chromium` |
