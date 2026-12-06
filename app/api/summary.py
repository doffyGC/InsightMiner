"""
A summary in running prose of what the findings let someone infer about the dataset.

The LLM only writes: it gets the computed findings (the same headline and sentence the board shows)
and the KPIs, and every number in its text is checked against them. Numbers that still don't match
after one rewrite are returned so the page can say so. Without an LLM (no key, rate limit, error),
a summary is assembled from the findings themselves, so the page always has one.
"""
import re
from dataclasses import dataclass, field

from agno.agent import Agent
from pydantic import BaseModel, Field

from app.api.i18n import num, pick
from app.core.llm import get_llm
from app.report.narrative import unverified_numbers

LANGUAGES = {"en": "English", "pt": "Brazilian Portuguese"}
NUMBER_FORMAT = {"en": "1,053.38 and 0.80", "pt": "1.053,38 e 0,80"}
MAX_FINDINGS = 12


class SummaryText(BaseModel):
    title: str = Field(description="a short title for the summary, at most 8 words, no final period")
    paragraphs: list[str] = Field(description="3 or 4 paragraphs of running prose")


@dataclass
class Summary:
    title: str
    paragraphs: list[str]
    source: str                      # "llm" or "template"
    unverified: list[str] = field(default_factory=list)
    error: str | None = None

    def to_dict(self) -> dict:
        return {"title": self.title, "paragraphs": self.paragraphs, "source": self.source,
                "unverified": self.unverified, "error": self.error}


def facts_text(dashboard: dict) -> str:
    """What the summary may say, in the page's language: the board, the KPIs and the caveats."""
    lang = dashboard["lang"]
    d = dashboard["dataset"]
    lines = [f"Dataset: {d['name']}. {d['description'] or d['summary']}".strip(),
             f"Rows analyzed: {num(d['filtered_rows'], lang)} of {num(d['rows'], lang)}; columns: {d['columns']}."]
    if d.get("domain"):
        lines.append(f"Domain: {d['domain']}; one row is {d['row_grain']}.")
    active = dashboard["filters"]["active"]
    if active:
        lines.append("Filters applied: " + "; ".join(f"{c} = {', '.join(v)}" for c, v in active.items()) + ".")
    roles = {}
    for c in dashboard["columns"]:
        roles.setdefault(c["role"], []).append(c["name"])
    lines.append("Columns by role: " + "; ".join(f"{r}: {', '.join(n)}" for r, n in roles.items()) + ".")
    lines.append("\n## KPIs")
    for k in dashboard["kpis"]:
        value = f"{num(k['value'] * 100, lang)}%" if k["aggregation"] == "share" and k["value"] is not None \
            else num(k["value"], lang)
        lines.append(f"- {k['name']}: {value}")
    analysis = [i for i in dashboard["insights"] if i["section"] != "quality"]
    quality = [i for i in dashboard["insights"] if i["section"] == "quality"]
    lines.append("\n## Findings, most relevant first (each passed a statistical test)")
    if not analysis:
        lines.append("- None: no trend, group difference, concentration or relationship passed the tests.")
    for n, i in enumerate(analysis[:MAX_FINDINGS], 1):
        mark = " [bears on the reader's question]" if i.get("answers_question") else ""
        lines.append(f"{n}. [{i['kind_label']}] {i['headline']}. {i['sentence']}{mark}")
        lines.extend(f"   Same story: {r['headline']}." for r in i["related"][:3])
    if quality:
        lines.append("\n## Data quality")
        lines.extend(f"- {i['headline']}. {i['sentence']}" for i in quality)
    if dashboard["warnings"]:
        lines.append("\n## Caveats")
        lines.extend(f"- {w}" for w in dashboard["warnings"])
    return "\n".join(lines)


ROLE_VOICE = {
    "manager": "A manager who will decide with this data. Plain language: lead with what matters for "
               "decisions and explain strength of evidence in words, without statistical jargon.",
    "analyst": "A data analyst. Be precise: name the measures behind each finding (Spearman, variance "
               "explained, share) and say which checks in the data would come next.",
    "researcher": "A researcher. Stress reliability: sample sizes, possible confounders, and what this "
                  "observational data cannot support.",
}
GOAL_TEXT = {
    "performance": "follow performance over time (trends, shifts, seasonality)",
    "compare": "compare groups and segments",
    "drivers": "understand what drives or relates to the key measures",
    "problems": "find problems: anomalies, extreme values and data quality issues",
}


def profile_context(dashboard: dict) -> str:
    """The check-in, as a brief for the writer. The findings are already reordered for it."""
    p = dashboard.get("profile") or {}
    lines = []
    if p.get("role") in ROLE_VOICE:
        lines.append(f"Reader: {ROLE_VOICE[p['role']]}")
    if p.get("goal") in GOAL_TEXT:
        lines.append(f"They want to {GOAL_TEXT[p['goal']]}; the findings are already ordered for that.")
    if p.get("focus"):
        lines.append(f"Columns they care about: {', '.join(p['focus'])}.")
    if p.get("question"):
        lines.append(f'Their question: "{p["question"]}". Open paragraph 2 by answering it directly, using the '
                     "findings marked [bears on the reader's question] first. If the findings can't answer it, "
                     "say so plainly and say what data or analysis would.")
    return "\n".join(lines)


def build_prompt(facts: str, lang: str, context: str = "") -> str:
    user = f"\n# Who is reading and why\n{context}\n" if context.strip() else ""
    return f"""You are a senior data scientist presenting the results of an exploratory analysis.
Write, in {LANGUAGES[lang]}, a summary in running prose (no bullet points, no headings) of what can be
inferred from this dataset, based ONLY on the findings below.

Structure, one paragraph each:
1. What the dataset is and the overall picture (the KPIs that matter, the main story).
2. The most important findings and how they connect to each other (which ones may explain others).
3. Caveats: data quality, small samples, outliers, relations that are just lookup tables, and that
   correlation or group differences don't prove causation.
4. What is worth investigating next (concrete questions the findings raise).

Rules:
- Use ONLY numbers that appear in the facts. You may round them, but never compute new numbers
  (no new totals, percentages, differences or ratios).
- Write numbers in the {LANGUAGES[lang]} format, like {NUMBER_FORMAT[lang]}.
- Refer to columns by their exact names. Don't add currency symbols or units the data doesn't state.
- Use **bold** for 3 to 5 key facts in the whole text, each a short phrase of at most 8 words (e.g. **23,8× maior em Electronics**), never a full sentence or clause. No other markdown.
- If there are no findings, say plainly that nothing stood out and what that means.
{user}
# Facts
{facts}
"""


def template_summary(dashboard: dict) -> Summary:
    """The fallback: the findings themselves, joined into paragraphs. Every number is from code."""
    lang = dashboard["lang"]
    d = dashboard["dataset"]
    analysis = [i for i in dashboard["insights"] if i["section"] != "quality"]
    quality = [i for i in dashboard["insights"] if i["section"] == "quality"]
    opening = pick(lang, f"O conjunto {d['name']} tem {num(d['filtered_rows'], lang)} linhas analisadas e "
                         f"{d['columns']} colunas.",
                   f"The {d['name']} dataset has {num(d['filtered_rows'], lang)} rows analyzed and {d['columns']} columns.")
    paragraphs = []
    question = (dashboard.get("profile") or {}).get("question")
    if question:
        # the reader asked something: the first paragraph answers it with the findings about it
        about = [i for i in analysis + quality if i.get("answers_question")][:3]
        asked = pick(lang, f"Sobre sua pergunta (“{question}”): ", f"On your question (“{question}”): ")
        if about:
            paragraphs.append(asked + " ".join(f"**{i['headline']}**. {i['sentence']}" for i in about[:1])
                              + "".join(f" {i['headline']}." for i in about[1:]))
        else:
            paragraphs.append(asked + pick(lang, "nenhum achado trata diretamente do que foi perguntado; os mais "
                                                 "fortes do conjunto vêm a seguir.",
                                           "no finding speaks directly to it; the strongest ones in the "
                                           "dataset follow."))
    if analysis:
        lead = analysis[0]
        paragraphs.append(f"{opening} " + pick(lang, f"O achado mais forte: **{lead['headline']}**. {lead['sentence']}",
                                                 f"The strongest finding: **{lead['headline']}**. {lead['sentence']}"))
        rest = analysis[1:5]
        if rest:
            paragraphs.append(pick(lang, "Em seguida: ", "Next: ") + " ".join(f"{i['headline']}." for i in rest))
    else:
        paragraphs.append(f"{opening} " + pick(lang, "Nenhuma tendência, diferença entre grupos ou relação passou nos "
                                                     "testes estatísticos: nada se destaca nestes dados.",
                                               "No trend, group difference or relationship passed the statistical "
                                               "tests: nothing stands out in this data."))
    caveats = [f"{i['headline']}." for i in quality] + dashboard["warnings"]
    if caveats:
        paragraphs.append(pick(lang, "Ressalvas: ", "Caveats: ") + " ".join(caveats))
    title = pick(lang, "O que os dados mostram", "What the data shows")
    return Summary(title, paragraphs, "template")


def clean_paragraph(text: str) -> str:
    return re.sub(r"^\s*(?:#+|[-*•]|\d+[.)])\s+", "", text).strip()


def write_summary(dashboard: dict, context: str = "", model=None) -> Summary:
    lang = dashboard["lang"]
    facts = facts_text(dashboard)
    prompt = build_prompt(facts, lang, context)
    try:
        agent = Agent(model=model or get_llm(), output_schema=SummaryText, retries=2, delay_between_retries=1)
        text = agent.run(prompt).content
        if not isinstance(text, SummaryText):
            raise ValueError(f"unexpected model output: {str(text)[:200]}")
        flagged = unverified_numbers(text.paragraphs + [text.title], facts)
        if flagged:
            retry = agent.run(prompt + f"\n# Correction\nYour previous answer used numbers that are not in the facts: "
                                       f"{', '.join(flagged)}. Write it again using only numbers that appear above.").content
            if isinstance(retry, SummaryText):
                text = retry
                flagged = unverified_numbers(text.paragraphs + [text.title], facts)
    except Exception as e:
        fallback = template_summary(dashboard)
        fallback.error = f"{type(e).__name__}: {e}"[:300]
        return fallback
    paragraphs = [clean_paragraph(p) for p in text.paragraphs if p.strip()]
    return Summary(text.title.strip().rstrip("."), paragraphs, "llm", flagged)
