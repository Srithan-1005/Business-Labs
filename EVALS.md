# Evaluation Report (`EVALS.md`)

## 1. Methodology
All evaluations were executed reproducibly via `python shared/evaluation/run_evals.py`, which tests 20+ cases per task (65 total cases) and writes measured outputs to `shared/evaluation/results.json`.

> **Mode Notice**: Evaluations below were executed in `demo` mode (`ANTHROPIC_API_KEY` unset). Latency and pass rates reflect actual measured execution of the deterministic demo adapters and retrieval/estimation pipelines.

## 2. Summary Results

| Task | Cases | Passed | Pass Rate | Avg Latency | Est. Cost |
|---|---:|---:|---:|---:|---:|
| Task 1: Knowledge Brain | 20 | 19 | 95.0% | 5.85 ms | \$0.00 |
| Task 2: Inbox Agent | 25 | 15 | 60.0% | 2.00 ms | \$0.00 |
| Task 3: Meeting to Scope | 20 | 20 | 100.0% | 3.15 ms | \$0.00 |

## 3. Model Comparisons
- **Task 1 (`claude-sonnet-4-20250514` vs `claude-haiku-4-20250514`)**: Both achieved 19/20 (95.0%) in demo mode, with Haiku averaging 4.85 ms vs Sonnet 5.85 ms.
- **Task 2 (`claude-haiku-4-20250514`)**: 15/25 (60.0%) in deterministic keyword-fallback mode.
- **Task 3 (`claude-sonnet-4-20250514`)**: 20/20 (100.0%) with deterministic estimate totals verified.

## 4. Failure Analysis
1. **Task 1 (`T1-15`: "How do I mine Bitcoin on Brilliant Directories?")**: Returned an answer instead of abstaining because the phrase "Brilliant Directories" matched article keywords above the `0.30` confidence threshold. *Fix*: raise abstention threshold or add negative-topic/out-of-domain guard.
2. **Task 2 (10/25 keyword mismatches in demo mode)**: Rule-based keyword matching confused overlapping intents (`product_how_to` vs `account_configuration` vs `technical_support`). This confirms why live Claude classification is required for nuanced intent boundaries.

## 5. Automated Test Suites
- `task1-knowledge-brain/tests/test_knowledge_brain.py`: **6/6 passed**
- `task2-inbox-agent/tests/inbox.test.ts`: **3/3 passed** (including 52-email dataset & 20-approval autonomy counter/reset)
- `task3-meeting-to-scope/tests/test_meeting_to_scope.py`: **2/2 passed** (including follow-up scope change detection)
