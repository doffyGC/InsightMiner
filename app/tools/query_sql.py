from app.sandbox import UnsafeExpression
from app.services.dataframe_services import dataframe_service


def query_sql_tool(sql: str) -> str:
    """
    Run one read-only SQL query (DuckDB dialect) over the FULL loaded dataset, available as the
    table `df`. Good for joins of aggregates, window functions, percentiles and readable GROUP BYs.
    Quote column names with spaces or accents in double quotes. Only a single SELECT is allowed;
    the query cannot read files or the network, and runs with a time and memory limit.

    Examples:
        SELECT regiao, SUM(receita) AS total FROM df GROUP BY regiao ORDER BY total DESC
        SELECT "Tipo de Vacina", COUNT(*) FROM df WHERE "Status" = 'CONFIRMADA' GROUP BY 1
        SELECT quantile_cont(receita, 0.9) FROM df

    args:
        sql (str): A DuckDB SELECT over the table `df`.
    """
    try:
        df = dataframe_service.get_df()
        ok, result = dataframe_service.sandbox().run("sql", sql, df)
        return result if ok else f"Error running query: {result}"
    except UnsafeExpression as e:
        return f"Error: query not allowed: {e}."
    except Exception as e:
        return f"Error running query: {type(e).__name__}: {str(e)}"
