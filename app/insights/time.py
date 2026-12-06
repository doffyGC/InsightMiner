"""Findings over time: trends, level shifts and recurring peaks (weekday, hour, month)."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from app.insights.model import ChartData, Insight, fmt, pct, reliability
from app.semantic import DatasetSemantics
from app.semantic.heuristics import strip_accents
from app.tools.generate_insights import parse_dates_with_format

ALPHA = 0.001
MIN_PERIODS = 6           # points needed to call something a trend
MIN_TREND_CHANGE = 0.10   # start-to-end change of the fitted line, relative
MIN_CHANGE_POINTS = 20    # points needed to look for a level shift
STEP_VS_LINE = 0.8        # a step must leave < 80% of the error of a straight line
MIN_SEASON_ETA = 0.05     # share of the variance explained by the weekday / hour / month
MIN_SEASON_SWING = 0.10   # peak vs trough, relative to the mean
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]


# first three letters of month names in English and Portuguese
MONTH_PREFIXES = {"jan": 1, "feb": 2, "fev": 2, "mar": 3, "apr": 4, "abr": 4, "may": 5, "mai": 5, "jun": 6,
                  "jul": 7, "aug": 8, "ago": 8, "sep": 9, "set": 9, "oct": 10, "out": 10, "nov": 11,
                  "dec": 12, "dez": 12}
MONTH_WORDS = {"month", "mes", "mês", "months", "meses"}
GRANULARITIES = ["hour", "day", "month", "year"]  # finest first


@dataclass
class TimeAxis:
    column: str
    dates: pd.Series       # aligned with the DataFrame, NaT where missing
    granularity: str       # finest unit the dates vary in: "hour", "day", "month" or "year"
    span_days: float
    expr: str = ""         # pandas that builds `dates` from df, for the evidence of each finding

    def at_least(self, granularity: str) -> bool:
        """True when the dates are as fine as `granularity` (daily data is at least 'month')."""
        return GRANULARITIES.index(self.granularity) <= GRANULARITIES.index(granularity)


def month_numbers(series: pd.Series) -> pd.Series | None:
    """1-12 from month names ('Jan', 'março') or from a numeric month column; None if it isn't one."""
    s = series.dropna()
    if s.empty:
        return None
    if pd.api.types.is_integer_dtype(s):
        numbers = series if s.between(1, 12).all() and str(series.name).lower() in MONTH_WORDS else None
    else:
        numbers = series.map(lambda v: MONTH_PREFIXES.get(strip_accents(str(v)).strip().lower()[:3]))
        if numbers.notna().sum() < 0.95 * len(s):
            return None
    return numbers


def granularity_of(dates: pd.Series) -> str:
    d = dates.dropna()
    if (d.dt.hour != 0).any() or (d.dt.minute != 0).any():
        return "hour"
    if (d.dt.day != 1).any():
        return "day"
    if (d.dt.month != 1).any():
        return "month"
    return "year"


def year_dates(df: pd.DataFrame, column: str) -> pd.Series:
    """Dates from a year column, joined with a month column when the data has one (year + month)."""
    years = df[column].astype("Int64")
    for other in df.columns:
        if other != column and (months := month_numbers(df[other])) is not None:
            parts = pd.DataFrame({"year": years, "month": months, "day": 1}).astype("float")
            return pd.to_datetime(parts, errors="coerce")
    return pd.to_datetime(years.astype(str), format="%Y", errors="coerce")


def year_expr(df: pd.DataFrame, column: str) -> str:
    for other in df.columns:
        if other != column and month_numbers(df[other]) is not None:
            return (f'pd.to_datetime(pd.DataFrame({{"year": df["{column}"], "month": <{other} as month numbers>, '
                    f'"day": 1}}))')
    return f'pd.to_datetime(df["{column}"].astype(str), format="%Y")'


def series_expr(axis: TimeAxis, measure: str | None, agg: str, freq: str) -> str:
    """Runnable pandas for the series a time finding is about (before dividing totals by days)."""
    dates = axis.expr or f'pd.to_datetime(df["{axis.column}"])'
    if measure is None:
        return f'df.set_index({dates}).resample("{freq}").size()'
    return f'df.set_index({dates})["{measure}"].resample("{freq}").{"sum" if agg == "sum" else "mean"}()'


def time_axis(df: pd.DataFrame, semantics: DatasetSemantics) -> TimeAxis | None:
    """The finest time column: a full date beats a year column, which only gives a few points."""
    best = None
    for column in semantics.times:
        series = df[column]
        if pd.api.types.is_integer_dtype(series):
            dates, expr = year_dates(df, column), year_expr(df, column)
        else:
            parsed, fmt = parse_dates_with_format(series)
            if parsed is None:
                continue
            dates = parsed.reindex(df.index)
            how = f'format="{fmt}"' if fmt else "dayfirst=True"
            expr = f'pd.to_datetime(df["{column}"], {how})'
        if dates.notna().sum() < MIN_PERIODS or dates.nunique() < 2:
            continue
        if best is None or dates.nunique() > best.nunique():
            best, best_column, best_expr = dates, column, expr
    if best is None:
        return None
    valid = best.dropna()
    return TimeAxis(best_column, best, granularity_of(valid), (valid.max() - valid.min()).total_seconds() / 86400,
                    best_expr)


def measures_over_time(semantics: DatasetSemantics) -> list[tuple[str | None, str]]:
    """(measure, aggregation) pairs to follow over time; None is the number of rows."""
    return [(None, "count")] + [(m, semantics.columns[m].aggregation or "mean") for m in semantics.measures]


def measure_label(measure: str | None, agg: str) -> str:
    if measure is None:
        return "rows"
    return f"total {measure}" if agg == "sum" else f"average {measure}"


def series_by(df: pd.DataFrame, axis: TimeAxis, measure: str | None, agg: str, freq: str) -> tuple[pd.Series, str]:
    """
    The measure per period, and its unit ("per day"...). Weekly, monthly and yearly totals
    (counts, sums) of finer data are divided by the days in the period, so months of different
    lengths compare. The partial first and last periods are dropped.
    """
    frame = pd.DataFrame({"t": axis.dates, "v": 1 if measure is None else df[measure]}).dropna()
    grouped = frame.set_index("t")["v"].resample(freq)
    unit = ""
    if agg == "mean":
        values = grouped.mean().dropna()
    else:
        values = grouped.sum()  # empty periods are real zeros for totals
        if freq in DAYS_IN and freq != GRANULARITY_FREQ[axis.granularity]:
            days = values.index.to_series().diff().shift(-1).dt.days
            values, unit = values / days.fillna(DAYS_IN[freq]), "per day"
        else:  # the data's own unit (monthly data stays per month)
            unit = UNIT[freq]
    if len(values) >= MIN_PERIODS + 2:
        values = values.iloc[1:-1]
    return values, unit


FREQS = ["h", "D", "W", "MS", "YS"]  # finest first
GRANULARITY_FREQ = {"hour": "h", "day": "D", "month": "MS", "year": "YS"}
DAYS_IN = {"W": 7, "MS": 30.4, "YS": 365.25}
UNIT = {"h": "per hour", "D": "per day", "W": "per week", "MS": "per month", "YS": "per year"}


def coarsen(freq: str, axis: TimeAxis) -> str:
    """Never resample finer than the data: monthly data can't have a daily series."""
    return FREQS[max(FREQS.index(freq), FREQS.index(GRANULARITY_FREQ[axis.granularity]))]


def trend_freq(axis: TimeAxis) -> str:
    span = axis.span_days
    freq = "h" if span <= 3 else "D" if span <= 120 else "W" if span <= 2 * 365 else "MS"
    return coarsen(freq, axis)


def period_name(freq: str) -> str:
    return {"h": "hourly", "D": "daily", "W": "weekly", "MS": "monthly", "YS": "yearly"}[freq]


def line_chart(series: pd.Series, label: str, **marks) -> ChartData:
    rows = [{"period": t, "value": float(v)} for t, v in series.items()]
    return ChartData("line", "period", "value", rows, x_label="", y_label=label, marks=marks)


def find_trends(df: pd.DataFrame, axis: TimeAxis, semantics: DatasetSemantics) -> list[Insight]:
    freq = trend_freq(axis)
    found = []
    for measure, agg in measures_over_time(semantics):
        series, unit = series_by(df, axis, measure, agg, freq)
        if len(series) < MIN_PERIODS or series.nunique() < 2:
            continue
        x = np.arange(len(series))
        rho, p = stats.spearmanr(x, series.to_numpy())
        slope, intercept = np.polyfit(x, series.to_numpy(float), 1)
        start, end = intercept, intercept + slope * (len(series) - 1)
        if not np.isfinite(rho) or p >= ALPHA or start == 0:
            continue
        change = (end - start) / abs(start)
        if abs(change) < MIN_TREND_CHANGE:
            continue
        direction = "up" if change > 0 else "down"
        label = measure_label(measure, agg)
        per_day = f" {unit}" if unit else ""
        title = (f"{label.capitalize()}{per_day} went {direction} from {fmt(start)} to {fmt(end)} "
                 f"({'+' if change > 0 else ''}{pct(change)}) between {series.index[0]:%Y-%m-%d} and "
                 f"{series.index[-1]:%Y-%m-%d}, a steady {period_name(freq)} trend (Spearman {rho:.2f}).")
        found.append(Insight(
            "trend", (axis.column,) + ((measure,) if measure else ()), title,
            facts={"start": start, "end": end, "change": change, "rho": rho, "periods": len(series)},
            effect=abs(rho) * min(1.0, 0.3 + abs(change)), reliability=reliability(p, len(series) * 20),
            detail={"direction": direction, "agg": agg, "unit": unit, "freq": freq},
            chart=line_chart(series, label + per_day),
            evidence=series_expr(axis, measure, agg, freq),
        ))
    return found


def best_step(values: np.ndarray) -> tuple[int, float]:
    """Split index that best divides `values` into two flat levels, and the error left."""
    n = len(values)
    margin = max(5, n // 10)
    cumsum, cumsq = np.cumsum(values), np.cumsum(values ** 2)
    best_k, best_sse = -1, np.inf
    for k in range(margin, n - margin):
        left_n, right_n = k, n - k
        left_sum, right_sum = cumsum[k - 1], cumsum[-1] - cumsum[k - 1]
        left_sq, right_sq = cumsq[k - 1], cumsq[-1] - cumsq[k - 1]
        sse = (left_sq - left_sum ** 2 / left_n) + (right_sq - right_sum ** 2 / right_n)
        if sse < best_sse:
            best_k, best_sse = k, sse
    return best_k, best_sse


def find_change_points(df: pd.DataFrame, axis: TimeAxis, semantics: DatasetSemantics) -> list[Insight]:
    freq = coarsen("D" if axis.span_days <= 400 else "W", axis)
    found = []
    for measure, agg in measures_over_time(semantics):
        series, unit = series_by(df, axis, measure, agg, freq)
        if len(series) < MIN_CHANGE_POINTS:
            continue
        values = series.to_numpy(float)
        k, step_sse = best_step(values)
        x = np.arange(len(values))
        line_sse = float(np.sum((values - np.polyval(np.polyfit(x, values, 1), x)) ** 2))
        total_sse = float(np.sum((values - values.mean()) ** 2))
        if k < 0 or total_sse == 0 or step_sse >= STEP_VS_LINE * line_sse:
            continue
        before, after = values[:k], values[k:]
        p = stats.ttest_ind(before, after, equal_var=False).pvalue
        if not p < ALPHA:
            continue
        b, a = before.mean(), after.mean()
        change = (a - b) / abs(b) if b else np.nan
        at = series.index[k]
        label = measure_label(measure, agg) + (f" {unit}" if unit else "")
        shift = f" ({'+' if a > b else ''}{pct(change)})" if np.isfinite(change) else ""
        title = (f"{label.capitalize()} shifted from {fmt(b)} to {fmt(a)}{shift} around {at:%Y-%m-%d}, "
                 f"a level change rather than a gradual trend.")
        found.append(Insight(
            "change_point", (axis.column,) + ((measure,) if measure else ()), title,
            facts={"before": b, "after": a, "change": change, "at": at},
            effect=1 - step_sse / total_sse, reliability=reliability(p, len(values) * 10),
            detail={"direction": "up" if a > b else "down", "at": f"{at:%Y-%m-%d}", "agg": agg, "unit": unit,
                    "freq": freq},
            chart=line_chart(series, label, change_at=f"{at:%Y-%m-%d}", before=b, after=a),
            evidence=(f'{series_expr(axis, measure, agg, freq)}.pipe(lambda s: (s[s.index < "{at:%Y-%m-%d}"].mean(), '
                      f's[s.index >= "{at:%Y-%m-%d}"].mean()))'),
        ))
    return found


def season_periods(axis: TimeAxis) -> list[tuple[str, str, list]]:
    """(period, resample frequency of one occurrence, bucket order) the data is long enough for."""
    periods = []
    if axis.at_least("hour") and axis.span_days >= 2:
        periods.append(("hour", "h", [str(h) for h in range(24)]))
    if axis.at_least("day") and axis.span_days >= 21:
        periods.append(("weekday", "D", WEEKDAYS))
    if axis.at_least("month") and axis.span_days >= 2 * 365:
        periods.append(("month", "MS", MONTHS))
    return periods


def season_expr(axis: TimeAxis, measure: str | None, agg: str, period: str, freq: str) -> str:
    """Averages are taken per row; totals per occurrence (each day, each hour), then averaged."""
    dates = axis.expr or f'pd.to_datetime(df["{axis.column}"])'
    key = {"hour": "hour", "weekday": "day_name()", "month": "month_name()"}[period]
    if agg == "mean":
        return f'df.groupby({dates}.dt.{key})["{measure}"].mean()'
    totals = series_expr(axis, measure, agg, freq)
    return f"{totals}.pipe(lambda s: s.groupby(s.index.{key}).mean())"


def bucket_of(index: pd.DatetimeIndex, period: str) -> pd.Index:
    if period == "hour":
        return index.hour.astype(str)
    if period == "weekday":
        return index.day_name()
    return index.month_name()


def detrended_baseline(values: pd.Series, times: pd.DatetimeIndex) -> np.ndarray:
    """The straight-line trend of `values` over time (a constant when there's no time spread)."""
    t = (times - times.min()).total_seconds().to_numpy() / 86400
    if np.ptp(t) == 0:
        return np.full(len(values), values.mean())
    return np.polyval(np.polyfit(t, values.to_numpy(float), 1), t)


def eta_squared(values: pd.Series, groups: pd.Series) -> float:
    total = ((values - values.mean()) ** 2).sum()
    if total == 0:
        return 0.0
    means = values.groupby(groups).transform("mean")
    return float(((means - values.mean()) ** 2).sum() / total)


def find_seasonality(df: pd.DataFrame, axis: TimeAxis, semantics: DatasetSemantics) -> list[Insight]:
    found = []
    for period, freq, order in season_periods(axis):
        for measure, agg in measures_over_time(semantics):
            if agg == "mean":
                # each row is one observation of its hour / weekday / month
                frame = pd.DataFrame({"t": axis.dates, "v": df[measure]}).dropna()
                values, times = frame["v"], pd.DatetimeIndex(frame["t"])
            else:
                # totals per occurrence (each day, each hour) compared across weekdays / hours
                frame = pd.DataFrame({"t": axis.dates, "v": 1 if measure is None else df[measure]}).dropna()
                values = frame.set_index("t")["v"].resample(freq).sum()
                if len(values) > 2:
                    values = values.iloc[1:-1]
                times = values.index
            buckets = pd.Series(bucket_of(times, period), index=values.index)
            if values.nunique() < 2:
                continue
            # compare against the trend, so that growth doesn't hide (or fake) the recurring pattern
            residuals = values - detrended_baseline(values, times)
            groups = [g.to_numpy() for _, g in residuals.groupby(buckets) if len(g) >= 2]
            if len(groups) < 2:
                continue
            p = stats.kruskal(*groups).pvalue
            eta = eta_squared(residuals, buckets)
            present = [b for b in order if b in set(buckets)]
            by = values.groupby(buckets).mean().reindex(present)
            overall = values.mean()
            swing = (by.max() - by.min()) / abs(overall) if overall else np.inf
            if not (p < ALPHA and eta >= MIN_SEASON_ETA and swing >= MIN_SEASON_SWING):
                continue
            above_trend = residuals.groupby(buckets).mean().reindex(present)
            peak, trough = above_trend.idxmax(), above_trend.idxmin()
            label = measure_label(measure, agg)
            unit = UNIT[freq] if agg != "mean" else ""
            peak_name = f"{peak}h" if period == "hour" else peak
            trough_name = f"{trough}h" if period == "hour" else trough
            title = (f"{label.capitalize()} {unit + ' ' if unit else ''}peaks at {peak_name} ({fmt(by[peak])}) "
                     f"and is lowest at {trough_name} ({fmt(by[trough])}): a recurring {period} pattern.")
            rows = [{"bucket": f"{b}h" if period == "hour" else b, "value": float(v)} for b, v in by.items()]
            found.append(Insight(
                "seasonality", (axis.column,) + ((measure,) if measure else ()), title,
                facts={"peak": peak, "peak_value": by[peak], "trough": trough, "trough_value": by[trough],
                       "eta_squared": eta},
                effect=min(1.0, float(np.sqrt(eta))), reliability=reliability(p, len(values)),
                detail={"period": period, "peak": str(peak), "trough": str(trough), "agg": agg, "unit": unit},
                chart=ChartData("bar", "bucket", "value", rows, y_label=f"{label} {unit}".strip()),
                evidence=season_expr(axis, measure, agg, period, freq),
            ))
    return found


def find_time_insights(df: pd.DataFrame, semantics: DatasetSemantics) -> list[Insight]:
    axis = time_axis(df, semantics)
    if axis is None:
        return []
    return find_trends(df, axis, semantics) + find_change_points(df, axis, semantics) + find_seasonality(df, axis, semantics)
