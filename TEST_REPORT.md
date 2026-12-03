# Test and verification report (3 December 2026)

Environment: Windows 11, AMD Ryzen 7 5800HS (16 logical CPUs), 16 GB, Python 3.12.10.

## Automated tests
Command: `python -m pytest --cov` → **139 passed, 0 failed, 0 skipped**, 1 deprecation warning
(Starlette test client), 84 s with coverage. Total coverage **94%** (statements and branches combined).
Core modules: engine, temporal, normalize, policy, redact 100%; detect 96%; storage 92%; ingest 91%.
Lowest: contextual 82%, bench 85%; `__main__` 0% (exercised by the demo, not by pytest).

| Directory | Scope |
|---|---|
| `tests/unit` | validation, strict JSON, normalisation, redaction, policy loading, state rules, metrics, leakage |
| `tests/integration` | demo, storage, concurrency, API, CLI, parallel batch, benchmark smoke, dashboard (AppTest) |
| `tests/property` | Hypothesis checks of I1-I6, I8-I10 and termination (derandomised) |
| `tests/adversarial` | obfuscation, negation, rhetorical requests, injection, long and pathological input |

I7 is checked by the concurrent-duplicate tests in `tests/integration`.

## Other checks performed
| Check | Result |
|---|---|
| `python -m voiceguard demo` | 9/9 invariant and integrity checks pass, exit 0; 2.4 s warm wall clock |
| Clean copy, new venv, no pip cache | install 177 s; demo 2.2 s; 138/138 tests (before the last dashboard test) |
| `pip check` in that venv | no broken requirements |
| Live API on localhost | `/ready`, `/audit` (FAIL P001), `/metrics`, `/docs` responded |
| Dashboard in a browser | overview empty and filled, playground, explorer, policies, benchmarks, architecture, 375 px width |
| Secret and personal-path scan (pattern search) | no matches |
| 100,000-call benchmark | completed, 0 errors; resubmitted 10,000 calls: 10,000 duplicates, 0 new records |
| ASCII fast path A/B | 283 vs 261 calls/s (8%), identical decisions |

## Three-minute requirement
| Path (Windows, fresh `git clone`, no pip cache) | Time |
|---|---|
| `py -3.12 scripts/run_demo.py` (core dependencies only) | **27 s** cold, 6.7 s second run |
| Full dev install (`requirements-dev.txt`) then demo | 197 s — **exceeds** three minutes |
| Demo with dependencies already installed | 2.4 s |

The launcher was added because of the 197 s result. The 27 s run used a clone of the committed code plus
the new launcher and core lockfile before they were committed. Repeated afterwards from a clone of the committed
head: 29 s, exit 0, no pip cache. A later fresh-clone run of the full install
also passed 139/139 tests with `pip check` clean. Docker build time was not measured.

## Not verified
- Docker build and run (Docker not installed). CI is configured to do it; **it has never run**.
- Linux, GitHub Actions, any hosted deployment.
- Dashboard file-upload interaction in a browser; error banner for a corrupted benchmark file.
- 1,000,000-call benchmark (not run).
- Independent code review; independently authored blind evaluation data.
