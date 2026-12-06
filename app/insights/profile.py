"""
Who is reading and what they want: a quick check-in that reorders the findings.

The profile never changes what was found or any number: it multiplies each finding's score by a
`fit` that code computes from three answers, so the reordering can be shown and checked.

    fit = goal weight of the kind x focus boost (a column picked, or the first one the question names)
          x question boost (a kind of finding the question asks about)

The free-text question is read by code: column names matched word by word (accents, case and
underscores ignored) and keywords for each kind of finding, in Portuguese and English.
"""
import re
import unicodedata
from dataclasses import dataclass, field

from app.insights.model import KIND_WEIGHT, Insight

ROLES = ("manager", "analyst", "researcher", "other")

# what each goal brings forward; kinds not listed keep weight 1
GOALS: dict[str, dict[str, float]] = {
    "overview": {},
    "performance": {"trend": 1.6, "change_point": 1.6, "seasonality": 1.4},
    "compare": {"segment_gap": 1.6, "pareto": 1.4, "association": 1.4},
    "drivers": {"correlation": 1.6, "association": 1.5, "segment_gap": 1.3},
    "problems": {"outliers": 1.8, "missing": 1.8, "duplicates": 1.8, "change_point": 1.3},
}
KINDS = set(KIND_WEIGHT)
FOCUS_BOOST = 1.6
QUESTION_BOOST = 1.3
MAX_FOCUS = 5

# words that point to a kind of finding (accent-free, lowercase stems)
KIND_WORDS: dict[tuple[str, ...], tuple[str, ...]] = {
    ("trend", "change_point", "seasonality"): (
        "tendenc", "cresc", "aument", "subi", "caiu", "cair", "caem", "queda", "diminu", "evolu", "ao longo",
        "meses", "mensal", "semana", "sazonal", "mudou", "mudanca", "trend", "grow", "increas", "decreas", "drop",
        "over time", "season", "month", "week", "change"),
    ("segment_gap", "association"): (
        "diferen", "compar", "entre", "grupo", "segment", "por regiao", "categoria", "versus", "vs",
        "differ", "group", "between"),
    ("correlation", "association", "segment_gap"): (
        "influenc", "afeta", "impact", "relac", "correl", "explica", "depende", "fator", "causa",
        "driver", "drive", "affect", "relat", "explain", "factor", "cause"),
    ("pareto",): ("concentr", "maiores", "principais", "pareto", "poucos", "concentrat", "largest"),
    ("outliers", "missing", "duplicates"): (
        "anomal", "outlier", "extrem", "estranh", "erro", "problema", "faltando", "ausen", "vazi", "duplic",
        "qualidade", "weird", "error", "problem", "missing", "empty", "quality"),
}


def plain(text: str) -> str:
    """Lowercase, no accents, underscores as spaces: 'Tempo_Espera' and 'tempo de espera' meet."""
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"[_\W]+", " ", text.lower()).strip()


def words(text: str) -> set[str]:
    return {w for w in plain(text).split() if len(w) >= 4}


def columns_in(question: str, columns: list[str]) -> list[str]:
    """
    Columns the question names: the whole name, or one of its distinctive words (4+ letters,
    matched on the first 5). A word shared by 3 or more columns ("consulta" in data_consulta,
    valor_consulta...) says nothing about which one is meant, so it doesn't count.
    """
    q = plain(question)
    q_words = words(question)
    shared: dict[str, int] = {}
    for column in columns:
        for c in words(column):
            shared[c[:5]] = shared.get(c[:5], 0) + 1
    found = []
    for column in columns:
        name = plain(column)
        if not name:
            continue
        whole = f" {name} " in f" {q} "
        stem = any(w[:5] == c[:5] and shared[c[:5]] < 3 for w in q_words for c in words(column))
        if whole or stem:
            found.append(column)
    return found


def kinds_in(question: str) -> list[str]:
    """Kinds of finding the question asks about. A stem counts at the start of a word only."""
    q = plain(question)
    kinds: list[str] = []
    for group, stems in KIND_WORDS.items():
        if any(re.search(r"\b" + re.escape(stem.strip()), q) for stem in stems):
            kinds.extend(k for k in group if k not in kinds)
    return kinds


@dataclass
class Profile:
    role: str = "other"
    goal: str = "overview"
    focus: tuple[str, ...] = ()        # columns picked in the check-in
    question: str = ""
    asked_columns: tuple[str, ...] = field(default=(), init=False)  # read from the question
    asked_kinds: tuple[str, ...] = field(default=(), init=False)

    @classmethod
    def read(cls, answers: dict | None, columns: list[str]) -> "Profile":
        """Answers from the page, kept only where valid: a known role and goal, existing columns."""
        answers = answers or {}
        role = answers.get("role") if answers.get("role") in ROLES else "other"
        goal = answers.get("goal") if answers.get("goal") in GOALS else "overview"
        focus = tuple(c for c in dict.fromkeys(answers.get("focus") or []) if c in columns)[:MAX_FOCUS]
        question = str(answers.get("question") or "").strip()[:500]
        profile = cls(role, goal, focus, question)
        if question:
            # a reading already made at check-in (possibly by the LLM) is kept if it is valid
            asked = answers.get("asked_columns")
            kinds = answers.get("asked_kinds")
            if asked is None or kinds is None:
                asked, kinds = columns_in(question, columns), kinds_in(question)
            profile.asked_columns = tuple(c for c in dict.fromkeys(asked) if c in columns and c not in focus)
            profile.asked_kinds = tuple(k for k in dict.fromkeys(kinds) if k in KINDS)
        return profile

    @property
    def is_default(self) -> bool:
        return self.goal == "overview" and not self.focus and not self.question

    def fit(self, i: Insight) -> float:
        fit = GOALS[self.goal].get(i.kind, 1.0)
        # the columns picked, and the first one the question names, count fully; the others less
        main = set(self.focus) | set(self.asked_columns[:1])
        if set(i.columns) & main:
            fit *= FOCUS_BOOST
        elif set(i.columns) & set(self.asked_columns):
            fit *= QUESTION_BOOST
        if i.kind in self.asked_kinds:
            fit *= QUESTION_BOOST
        return round(fit, 3)

    def matches_question(self, i: Insight) -> bool:
        """A finding about what the question named: its columns, or (if none named) its kind."""
        if self.asked_columns:
            return bool(set(i.columns) & set(self.asked_columns))
        return i.kind in self.asked_kinds

    def to_dict(self) -> dict:
        return {"role": self.role, "goal": self.goal, "focus": list(self.focus), "question": self.question,
                "asked_columns": list(self.asked_columns), "asked_kinds": list(self.asked_kinds)}


def personalize(insights: list[Insight], profile: Profile | None) -> list[Insight]:
    """The same findings, reordered by score x fit (ties keep the engine's order)."""
    if profile is None or profile.is_default:
        return list(insights)
    return sorted(insights, key=lambda i: i.score * profile.fit(i), reverse=True)
