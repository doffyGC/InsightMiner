"""
The process where model-written queries run, apart from the app.

It receives the dataset once, then evaluates one query at a time and answers with text. Before the
first query it installs an audit hook (PEP 578), which cannot be removed, refusing what a data
query never needs: writing or deleting files, reading files outside the Python installation,
sockets, subprocesses and native code. If a query hangs, the parent kills this process.
"""
import os
import site
import sys

MAX_ROWS = 50
MAX_CHARS = 20_000

BLOCKED_EVENTS = (
    "subprocess.", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile", "os.fork",
    "os.kill", "os.remove", "os.unlink", "os.rename", "os.replace", "os.rmdir", "os.mkdir", "os.chmod",
    "os.truncate", "os.symlink", "os.link", "os.putenv", "os.unsetenv", "shutil.", "socket.", "urllib.",
    "http.", "ftplib.", "smtplib.", "ctypes.", "winreg.", "webbrowser.",
)
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


def library_roots() -> tuple[str, ...]:
    """Where Python and its packages live: lazy imports and time zone data are read from there."""
    roots = {sys.prefix, sys.base_prefix, sys.exec_prefix, os.path.dirname(os.__file__)}
    try:
        roots.update(site.getsitepackages())
        roots.add(site.getusersitepackages())
    except AttributeError:  # some virtualenvs
        pass
    return tuple(os.path.normcase(os.path.abspath(r)) for r in roots if r)


def install_guard() -> None:
    roots = library_roots()

    def guard(event: str, args: tuple) -> None:
        if event == "open":
            path, mode, flags = (tuple(args) + (None, None, None))[:3]
            if isinstance(path, int):
                return  # an already open descriptor
            writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or bool((flags or 0) & WRITE_FLAGS)
            where = os.path.normcase(os.path.abspath(os.fsdecode(path)))
            if writing or not where.startswith(roots):
                raise PermissionError(f"sandbox: file access is not allowed ({os.fsdecode(path)})")
        elif event.startswith(BLOCKED_EVENTS):
            raise PermissionError(f"sandbox: {event} is not allowed")

    sys.addaudithook(guard)


def format_result(result) -> str:
    import pandas as pd

    if isinstance(result, (pd.DataFrame, pd.Series)):
        text = result.head(MAX_ROWS).to_string()
        if len(result) > MAX_ROWS:
            text += f"\n... ({len(result)} rows in total, showing first {MAX_ROWS})"
    else:
        text = str(result)
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + f"\n... (output cut at {MAX_CHARS} characters)"
    return text


def warm_up(pd, np) -> None:
    """Run what pandas imports lazily, so the first real query doesn't need fresh imports."""
    frame = pd.DataFrame({"d": pd.to_datetime(["2024-01-01", "2024-02-01"]), "g": ["a", "b"], "x": [1.0, 2.0]})
    frame.describe(include="all").to_string()
    frame.groupby("g")["x"].agg(["mean", "sum"]).to_string()
    frame.set_index("d")["x"].resample("MS").mean().rolling(1).mean()
    frame["g"].str.lower().value_counts()
    pd.crosstab(frame["g"], frame["g"])
    pd.pivot_table(frame, index="g", values="x")
    pd.cut(frame["x"], 2)
    frame[["x"]].corr(method="spearman")
    frame["d"].dt.strftime("%Y-%m")
    np.percentile(frame["x"], 50)


def serve(conn, memory_limit: str = "1GB") -> None:
    """Child process entry point: load, lock down, then answer queries until told to stop."""
    import duckdb
    import numpy as np
    import pandas as pd

    from app.sandbox.policy import SAFE_BUILTINS, check

    warm_up(pd, np)
    install_guard()
    df, sql = None, None
    conn.send(("ready", ""))
    while True:
        try:
            message = conn.recv()
        except EOFError:
            return
        if message is None:
            return
        kind, payload = message
        try:
            if kind == "load":
                df = payload
                # DuckDB reads only this DataFrame: no files, no network, settings frozen
                sql = duckdb.connect(config={"enable_external_access": False, "memory_limit": memory_limit,
                                             "threads": 2})
                sql.register("df", df)
                sql.execute("SET lock_configuration = true")
                conn.send(("ok", ""))
            elif kind == "pandas":
                code = compile(check(payload), "<query>", "eval")
                namespace = {"__builtins__": SAFE_BUILTINS, "pd": pd, "np": np, "df": df}
                conn.send(("ok", format_result(eval(code, namespace))))
            elif kind == "sql":
                conn.send(("ok", format_result(sql.execute(payload).df())))
            else:
                conn.send(("error", f"ValueError: unknown kind {kind!r}"))
        except Exception as e:  # the query's own error, reported as text
            conn.send(("error", f"{type(e).__name__}: {e}"))
