"""
The check-in: who is reading, what for, and what they want to know.

Reading the free-text question is the one place the LLM helps here: "who misses appointments
the most?" is about `compareceu`, which no word in the question names. The LLM only proposes
columns and kinds of finding; code keeps the ones that exist. Without an LLM, or if it fails,
the question is read by word matching (app.insights.profile).
"""
from agno.agent import Agent
from pydantic import BaseModel, Field

from app.api.dashboard import Session
from app.core.llm import get_llm
from app.insights.profile import KINDS, Profile, columns_in, kinds_in

KIND_HELP = {
    "trend": "a measure going up or down over time",
    "change_point": "a measure shifting to a new level at some date",
    "seasonality": "a repeating pattern by weekday, month or hour",
    "segment_gap": "a measure differing between groups of a dimension",
    "pareto": "a few values concentrating most of a total",
    "correlation": "two measures moving together",
    "association": "two dimensions linked (some combinations more frequent)",
    "outliers": "extreme values of a measure",
    "missing": "missing values in a column",
    "duplicates": "duplicated rows",
}


class QuestionReading(BaseModel):
    columns: list[str] = Field(description="exact names of the columns the question is about, most relevant first")
    kinds: list[str] = Field(description="kinds of finding that would answer it, from the list given")


def reading_prompt(question: str, session: Session) -> str:
    columns = "\n".join(f"- {c.name} ({c.role}){': ' + c.description if c.description else ''}"
                        for c in session.semantics.columns.values())
    kinds = "\n".join(f"- {k}: {v}" for k, v in KIND_HELP.items())
    return f"""Someone exploring a dataset asked a question. Say which columns it is about and which kinds
of finding would answer it. Use only the exact column names and kinds listed. Pick at most 3 columns
(none if the question names no specific variable) and at most 3 kinds.

# Dataset: {session.name}. {session.semantics.summary}
# Columns
{columns}
# Kinds of finding
{kinds}
# Question
{question}
"""


def read_question(question: str, session: Session, llm: bool = True, model=None) -> tuple[list[str], list[str], str]:
    """(columns, kinds, how it was read). The LLM reading is used only if something valid survives."""
    columns = list(session.df.columns)
    if llm:
        try:
            agent = Agent(model=model or get_llm(), output_schema=QuestionReading, retries=1)
            reading = agent.run(reading_prompt(question, session)).content
            if isinstance(reading, QuestionReading):
                cols = [c for c in dict.fromkeys(reading.columns) if c in columns][:3]
                kinds = [k for k in dict.fromkeys(reading.kinds) if k in KINDS][:3]
                if cols or kinds:
                    return cols, kinds, "llm"
        except Exception:
            pass  # read it by words below
    return columns_in(question, columns), kinds_in(question), "words"


def check_in(session: Session, answers: dict, llm: bool = True, model=None) -> dict:
    """The answers, validated, with the question read once so dashboards don't read it again."""
    answers = dict(answers or {})
    answers.pop("asked_columns", None)
    answers.pop("asked_kinds", None)
    how = None
    question = str(answers.get("question") or "").strip()
    if question:
        answers["asked_columns"], answers["asked_kinds"], how = read_question(question, session, llm, model)
    profile = Profile.read(answers, list(session.df.columns))
    return {**profile.to_dict(), "read_by": how}
