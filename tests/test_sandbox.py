import multiprocessing as mp

import pandas as pd
import pytest

from app.sandbox import Sandbox, UnsafeExpression, check, check_sql, evaluate
from app.services.dataframe_services import dataframe_service
from app.tools.query_sql import query_sql_tool

DF = pd.DataFrame({"regiao": ["Sul", "Sul", "Norte"], "receita": [10.0, 20.0, 5.0]})


@pytest.mark.parametrize("code", [
    'df.groupby("regiao")["receita"].sum()',
    'df["receita"].apply(lambda v: v * 2)',
    '[r for r in df["regiao"].unique() if r != "Sul"]',
    'df.query("receita > 6")',
    'pd.to_datetime(pd.Series(["2024-01-01"])).dt.month',
    'np.percentile(df["receita"], 90)',
    'f"{len(df)} linhas"',
    'df.sort_values("receita", ascending=False).head(2)',
])
def test_policy_allows_data_queries(code):
    check(code)


@pytest.mark.parametrize("code, reason", [
    ('df.to_csv("out.csv")', "'.to_csv'"),
    ('pd.read_csv("C:/secret.csv")', "'.read_csv'"),
    ("().__class__", "'.__class__'"),
    ('getattr(df, "x")', "name 'getattr'"),
    ('df["__x"]', "'__'"),
    ('"{0.x}".format(df)', "'.format'"),
    ('df.query("receita > @limite")', "'@'"),
    ('df.eval(texto)', "plain string"),
    ('df.drop(columns="regiao", inplace=True)', "inplace"),
    ('df["receita"].values.fill(0)', "'.fill'"),
    ('pd.io.common.get_handle("x", "w")', "'.io'"),
    ("np.save('x.npy', df.values)", "'.save'"),
    ("(x := 1)", "NamedExpr"),
])
def test_policy_blocks_what_a_query_never_needs(code, reason):
    with pytest.raises(UnsafeExpression, match=reason.replace("(", r"\(").replace(".", r"\.")):
        check(code)


def test_statements_are_refused_and_typos_stay_syntax_errors():
    with pytest.raises(UnsafeExpression, match="single expression"):
        check("import os")
    with pytest.raises(SyntaxError):
        check('df["a"')


@pytest.mark.parametrize("sql, ok", [
    ("SELECT regiao, SUM(receita) FROM df GROUP BY 1", True),
    ("WITH t AS (SELECT * FROM df) SELECT COUNT(*) FROM t", True),
    ("DROP TABLE df", False),
    ("SELECT 1; SELECT 2", False),
    ("COPY df TO 'out.csv'", False),
    ("INSTALL httpfs", False),
])
def test_sql_must_be_one_select(sql, ok):
    if ok:
        check_sql(sql)
    else:
        with pytest.raises(UnsafeExpression):
            check_sql(sql)


def test_in_process_evaluate_applies_the_policy():
    assert list(evaluate('df["receita"] > 6', DF)) == [True, True, False]
    with pytest.raises(UnsafeExpression):
        evaluate('df.to_csv("x.csv")', DF)


@pytest.fixture(scope="module")
def sandbox():
    box = Sandbox(timeout=3)
    yield box
    box.close()


def test_sandbox_runs_pandas_and_sql(sandbox):
    assert sandbox.run("pandas", 'df["receita"].sum()', DF) == (True, "35.0")
    ok, text = sandbox.run("sql", "SELECT regiao, SUM(receita) AS total FROM df GROUP BY 1 ORDER BY total DESC", DF)
    assert ok and text.splitlines()[1].split()[1:] == ["Sul", "30.0"]


def test_sandbox_reports_query_errors(sandbox):
    assert sandbox.run("pandas", 'df["nope"]', DF) == (False, "KeyError: 'nope'")


def test_duckdb_cannot_read_files(sandbox):
    ok, text = sandbox.run("sql", "SELECT * FROM read_csv('data/vendas.csv')", DF)
    assert not ok and "PermissionException" in text


def test_a_query_that_hangs_is_stopped_and_the_next_one_runs(sandbox):
    ok, text = sandbox.run("pandas", "sum(range(10**12))", DF)
    assert not ok and text.startswith("TimeoutError")
    assert sandbox.run("pandas", "len(df)", DF) == (True, "3")


def test_the_worker_holds_a_copy(sandbox):
    other = pd.DataFrame({"regiao": ["Leste"], "receita": [1.0]})
    assert sandbox.run("pandas", "len(df)", other) == (True, "1")
    assert sandbox.run("pandas", "len(df)", DF) == (True, "3")
    assert len(DF) == 3


def guarded(conn, action):
    from app.sandbox.worker import install_guard

    install_guard()
    try:
        action()
        conn.send("allowed")
    except PermissionError as e:
        conn.send(f"blocked: {e}")


def write_file():
    open("sandbox-should-not-exist.txt", "w").close()


def read_outside():
    open("README.md").read()


def start_process():
    import subprocess

    subprocess.run(["cmd", "/c", "echo", "hi"], check=False)


def read_library():
    import pandas
    open(pandas.__file__).read(10)


@pytest.mark.parametrize("action, allowed", [
    (write_file, False), (read_outside, False), (start_process, False), (read_library, True),
])
def test_audit_hook_inside_the_worker(action, allowed, tmp_path, monkeypatch):
    """The last layer, tested without the policy in front of it."""
    monkeypatch.chdir(tmp_path)
    context = mp.get_context("spawn")
    parent, child = context.Pipe()
    process = context.Process(target=guarded, args=(child, action))
    process.start()
    assert parent.poll(60)
    result = parent.recv()
    process.join()
    assert result.startswith("allowed" if allowed else "blocked: sandbox")
    assert not (tmp_path / "sandbox-should-not-exist.txt").exists()


def test_sql_tool(use_df):
    use_df(DF)
    assert "Sul" in query_sql_tool("SELECT regiao FROM df WHERE receita > 15")
    assert query_sql_tool("DELETE FROM df").startswith("Error: query not allowed")
    assert dataframe_service.get_df() is DF
