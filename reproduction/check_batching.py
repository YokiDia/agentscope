"""Dependency-free, isolated checks of the actual batching method.

This is not the AgentScope integration suite: toolkit lookup and data carriers
are lightweight substitutes. Production method AST and ResetTools metadata are
loaded unchanged from the selected source files.
"""
from __future__ import annotations

import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest


ROOT = Path(__file__).resolve().parents[1]


def load_method(path: str, class_name: str, method_name: str):
    tree = ast.parse((ROOT / path).read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
               and n.name == class_name)
    method = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                  and n.name == method_name)
    module = ast.Module(body=[method], type_ignores=[])
    namespace = {"_ToolCallBatch": SimpleNamespace}
    exec(compile(module, path, "exec"), namespace)
    return namespace[method_name], method


def reset_is_safe():
    tree = ast.parse((ROOT / "src/agentscope/tool/_builtin/_meta.py").read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
               and n.name == "ResetTools")
    field = next(n for n in cls.body if isinstance(n, ast.AnnAssign)
                 and n.target.id == "is_concurrency_safe")
    return ast.literal_eval(field.value)


class ToolkitDouble:
    async def get_tool(self, name):
        if name == "unknown":
            return None
        safe = reset_is_safe() if name == "reset_tools" else name != "serial"
        return SimpleNamespace(is_concurrency_safe=safe)


class BatchingChecks(unittest.IsolatedAsyncioTestCase):
    async def check_batches(self, names, expected):
        method, _ = load_method("src/agentscope/agent/_agent.py",
                                "Agent", "_batch_tool_calls")
        agent = SimpleNamespace(toolkit=ToolkitDouble())
        batches = await method(agent, [SimpleNamespace(name=n) for n in names])
        self.assertEqual([(b.type, [c.name for c in b.tool_calls])
                          for b in batches], expected)

    async def test_reset_before_parallel(self):
        await self.check_batches(["reset_tools", "parallel"],
                                 [("sequential", ["reset_tools"]),
                                  ("concurrent", ["parallel"])])

    async def test_reset_after_parallel(self):
        await self.check_batches(["parallel", "reset_tools"],
                                 [("concurrent", ["parallel"]),
                                  ("sequential", ["reset_tools"])])

    async def test_reset_between_parallel(self):
        await self.check_batches(["parallel", "reset_tools", "parallel"],
                                 [("concurrent", ["parallel"]),
                                  ("sequential", ["reset_tools"]),
                                  ("concurrent", ["parallel"])])

    async def test_adjacent_sequential_calls_share_batch(self):
        await self.check_batches(["serial", "reset_tools", "serial"],
                                 [("sequential", ["serial", "reset_tools",
                                                  "serial"])])

    async def test_unrelated_concurrency_is_unchanged(self):
        await self.check_batches(["parallel", "unknown", "parallel"],
                                 [("concurrent", ["parallel", "unknown",
                                                  "parallel"])])

    async def test_empty(self):
        await self.check_batches([], [])

    def test_reset_call_has_no_coroutine_suspension(self):
        _, method = load_method("src/agentscope/tool/_builtin/_meta.py",
                                "ResetTools", "call")
        suspension = (ast.Await, ast.Yield, ast.YieldFrom, ast.AsyncFor,
                      ast.AsyncWith)
        self.assertFalse(any(isinstance(n, suspension) for n in ast.walk(method)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
