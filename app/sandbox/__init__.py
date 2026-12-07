"""
Running model-written queries without trusting them.

Three layers, each enough to stop the common cases on its own:
1. policy: the expression's syntax tree must use only allowed syntax, names (df, pd, np, a few
   builtins) and attributes (no to_csv/read_*, no dunders, no '@' inside .query strings).
   SQL must be a single SELECT.
2. process: queries run in a separate process that holds a copy of the data, so a crash or a
   change to the DataFrame never reaches the app, and a query that runs too long is killed.
3. audit hook: inside that process, writing files, reading files outside Python's own
   installation, sockets, subprocesses and native code are refused (PEP 578). DuckDB runs with
   external access disabled, a memory limit and its settings locked.

Not covered: memory use of pandas queries (no portable per-process limit on Windows); the timeout
and the row/character caps on results are what bound it.
"""
import multiprocessing as mp
import threading

import duckdb
import pandas as pd

from app.sandbox.policy import SAFE_BUILTINS, UnsafeExpression, check
from app.sandbox.worker import format_result, serve

TIMEOUT = 15.0        # seconds a query may run
START_TIMEOUT = 120.0  # starting the process imports pandas and DuckDB


class SandboxError(RuntimeError):
    pass


def check_sql(sql: str) -> str:
    """One read-only statement, or UnsafeExpression."""
    try:
        statements = duckdb.extract_statements(sql)
    except duckdb.Error as e:
        raise UnsafeExpression(f"invalid SQL: {e}") from e
    if len(statements) != 1:
        raise UnsafeExpression("send exactly one SQL statement")
    if statements[0].type != duckdb.StatementType.SELECT:
        raise UnsafeExpression("only SELECT queries are allowed")
    return sql


def evaluate(code: str, df: pd.DataFrame):
    """In-process evaluation after the policy check, for small trusted-shape uses (chart filters)."""
    return eval(compile(check(code), "<expression>", "eval"),
                {"__builtins__": SAFE_BUILTINS, "pd": pd, "np": __import__("numpy"), "df": df})


class Sandbox:
    """A worker process that holds one DataFrame and answers queries about it as text."""

    def __init__(self, timeout: float = TIMEOUT):
        self.timeout = timeout
        self._process = None
        self._conn = None
        self._loaded = None  # the DataFrame the worker holds
        self._lock = threading.Lock()

    def _start(self) -> None:
        context = mp.get_context("spawn")
        parent, child = context.Pipe()
        process = context.Process(target=serve, args=(child,), daemon=True, name="insightminer-sandbox")
        process.start()
        child.close()
        if not parent.poll(START_TIMEOUT):
            process.kill()
            raise SandboxError("the query process did not start")
        parent.recv()
        self._process, self._conn, self._loaded = process, parent, None

    def _stop(self) -> None:
        if self._process is not None:
            if self._process.is_alive():
                self._process.kill()
            self._process.join(timeout=5)
        self._process = self._conn = self._loaded = None

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.send(None)
                except (OSError, EOFError):
                    pass
            self._stop()

    def _ask(self, message, timeout: float) -> tuple[str, str]:
        self._conn.send(message)
        if not self._conn.poll(timeout):
            self._stop()  # the next query starts a fresh process
            raise TimeoutError(f"the query took longer than {timeout:g}s and was stopped")
        return self._conn.recv()

    def run(self, kind: str, code: str, df: pd.DataFrame) -> tuple[bool, str]:
        """(True, result text) or (False, "ErrorType: message")."""
        if kind == "pandas":
            check(code)          # fail fast, without a round trip
        elif kind == "sql":
            check_sql(code)
        with self._lock:
            for attempt in range(2):
                try:
                    if self._process is None or not self._process.is_alive():
                        self._stop()
                        self._start()
                    if self._loaded is not df:
                        status, text = self._ask(("load", df), START_TIMEOUT)
                        if status != "ok":
                            return False, text
                        self._loaded = df
                    status, text = self._ask((kind, code), self.timeout)
                    return status == "ok", text
                except TimeoutError as e:
                    return False, f"TimeoutError: {e}"
                except (EOFError, OSError, BrokenPipeError):
                    self._stop()  # the process died: start again once
                    if attempt:
                        raise
        raise SandboxError("unreachable")


__all__ = ["Sandbox", "SandboxError", "UnsafeExpression", "check", "check_sql", "evaluate", "format_result"]
