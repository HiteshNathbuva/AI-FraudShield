# AI FraudShield — Implementation Plan

Status after this iteration (see README.md for how to run and test).

| Milestone | Scope | Status |
| --- | --- | --- |
| 0 | Audit of the existing repository | Done |
| 1 | App foundation: entry point, seed data, sign-in and registration | Done |
| 2 | Customer portal: Home, Transactions, Verification, Complaints, Profile | Done |
| 3 | Transaction simulation and ML integration: scoring, explanations, live simulator | Done |
| 4 | Verification timeout and escalation: one reminder, then an unresponsive case | Done |
| 5 | Bank investigation portal: dashboard, verification cases, complaints, transactions | Done |
| 6 | Admin portal: overview, live monitoring, model report, settings, activity | Done |
| 7 | UI polish: consistent page headers, risk bars, notifications panel, responsive layout | Done |
| 8 | Tests (ML, services, UI smoke) and README | Done |

## Known follow-ups

- Run the optional public benchmark once `data/kaggle/creditcard.csv` is available locally.
- Replace the synthetic training data with a licensed transaction dataset before any real evaluation.
- Add database migrations if the schema changes after release.
