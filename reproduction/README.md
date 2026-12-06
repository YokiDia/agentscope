Title: test(tool): reproduce upstream reset_tools batching fix

## Purpose and attribution

Fork-only reproduction of [agentscope-ai/agentscope#4502](https://github.com/agentscope-ai/agentscope/pull/4502), authored by **shengzhaowei**, referencing [upstream issue #4501](https://github.com/agentscope-ai/agentscope/issues/4501). This is not an original fix or a competing upstream contribution. Keep this PR in draft; do not merge.

Reviewed base: `b21bb911796c9bade255786080b300332f72fb53`.
Reviewed PR head: `d06c1e5696e88572bcc49603ba655a161dd40eaa`.

## Observed cause and reproduced change

At the reviewed base, ResetTools declares `is_concurrency_safe = True`. Agent._batch_tool_calls therefore places reset_tools and neighboring concurrency-safe calls in the same concurrent batch. Reproduce the original two-file patch: set that flag to False and add the original AgentBasicTest regression test. The upstream patch changes 2 files, with 57 additions and 1 deletion.

This establishes a sequential execution boundary relative to concurrency-safe calls. Adjacent non-concurrent calls can still share one sequential batch; the fix does not guarantee a singleton batch in all cases.

## Important review qualification

The original issue/comment claims that another coroutine can observe the gap between `activated_groups.clear()` and `extend()`. In the inspected implementation, ResetTools.call has no await, yield, async-for or async-with, and those list operations are adjacent synchronous statements. The claimed mid-reset interleaving is therefore **not demonstrated for ordinary cooperative execution on one event loop**. The original regression test checks metadata and batch classification, not an actual ToolGroupInactiveError. Middleware or other scheduling effects need a separate integration reproduction before claiming that runtime failure was reproduced. The original wording is retained in the copied patch for fidelity, not endorsed as an experimentally established root cause.

## Actual validation

Environment: macOS arm64, CPython 3.11.15.

| Check | Actual result |
| --- | --- |
| Isolated source-method checks on reviewed base | 7 run: 4 failed, 3 passed |
| Same checks after original PR patch | 7 run: all passed |
| git diff --check | Passed for original two-file patch |
| Original project pytest test | Could not run: pytest unavailable |
| Full pytest tests / pre-commit | Not run: dependencies unavailable |
| Runtime ToolGroupInactiveError | Not reproduced |

The isolated runner compiles the actual `_batch_tool_calls` method from the retrieved source AST and reads the actual ResetTools flag. Toolkit lookup and batch/call carriers are substitutes. It tests reset before, after and between concurrent calls; adjacent sequential calls; unaffected concurrent calls; empty input; and absence of coroutine suspension in ResetTools.call. These are isolated checks, **not full AgentScope integration tests**.

Local git clone failed because github.com could not resolve. Installing pytest, pydantic and jinja2 failed because pypi.org could not resolve. Only the source subset required for review was retrieved through the GitHub connector; the local directory is not a complete clone. The local snapshot root commit must never be pushed as upstream history. Any remote reproduction branch must start at the actual upstream base SHA above.

## Remaining acceptance checks before ready-for-review

- Obtain a complete checkout and install `.[dev]` in a network-enabled Python 3.11+ environment.
- Run the original new test against the base implementation (expected failure), then the fixed implementation (expected pass).
- Run `pytest tests/agent_basic_test.py -q`, `pytest tests`, and `pre-commit run --all-files`; record actual outcomes.
- Add an integration test for any claimed runtime error, or revise the rationale to describe conservative serialization without asserting the unproven clear/extend race.

AI-assisted reproduction and review; the human contributor should review the diff and evidence before any upstream contribution.

## Run the isolated checks

From a complete checkout on the reproduction branch:

```sh
python3 reproduction/check_batching.py
```

To reproduce the baseline failures without changing the branch history, save the fixed meta-tool file, restore only that file from the reviewed base commit, run the same command, then restore the fixed file. Four failures are expected on the base. The supplied logs replace local filesystem prefixes with placeholders.
