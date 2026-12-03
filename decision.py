"""Exercice 3 - Mécanisme de prise de décision (analyse de la demande -> intention -> outils).

Utilisé par le mode « règles » de l'agent (déterministe, hors-ligne, testable)
et affiché dans l'UI. Le mode LLM prend la même décision via le tool-calling Gemini.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from tools import COURSES, DAY_ALIASES, _norm


class Intent(str, Enum):
    COURSE_HOURS = "course_hours"            # volume horaire d'un cours
    TOTAL_HOURS = "total_hours"              # volume horaire de tous les cours
    SCHEDULE_CONFLICTS = "schedule_conflicts"
    GLOBAL_REPORT = "global_report"
    UNKNOWN = "unknown"


# Exercice 3.10 : type de demande -> outils (dans l'ordre d'enchaînement)
INTENT_TOOLS: dict[Intent, list[str]] = {
    Intent.COURSE_HOURS: ["Course_Search", "Calculator"],
    Intent.TOTAL_HOURS: ["Course_Search", "Calculator"],
    Intent.SCHEDULE_CONFLICTS: ["Schedule_Checker"],
    Intent.GLOBAL_REPORT: ["Course_Search", "Calculator", "Schedule_Checker", "Report_Generator"],
    Intent.UNKNOWN: [],
}

# ordre = priorité (le rapport englobe les autres intentions)
_KEYWORDS: list[tuple[Intent, list[str]]] = [
    (Intent.GLOBAL_REPORT, ["rapport", "report", "synthese", "bilan"]),
    (Intent.SCHEDULE_CONFLICTS, ["conflit", "chevauch", "overlap", "conflict", "clash", "se superpos"]),
    (Intent.TOTAL_HOURS, ["total", "trois cours", "tous les cours", "all courses", "ensemble des cours"]),
    (Intent.COURSE_HOURS, ["heure", "hours", "volume", "duree", "combien"]),
]


@dataclass
class Analysis:
    intent: Intent
    course: str | None = None
    day: str | None = None
    tools: list[str] | None = None


def detect_day(query: str) -> str | None:
    q = _norm(query)
    for alias in DAY_ALIASES:
        if re.search(rf"\b{alias}\b", q):
            return DAY_ALIASES[alias]
    return None


def detect_course(query: str) -> str | None:
    """Cours connu cité dans la phrase, sinon candidat extrait après « cours / course »."""
    q = _norm(query)
    for c in COURSES:
        if _norm(c) in q:
            return c
    m = re.search(r"\b(?:cours|course)\s+(?:de\s+|d'|of\s+)?(.+?)\s*[?.!]*$", q)
    return m.group(1).strip().title() if m else None


def analyze(query: str) -> Analysis:
    q = _norm(query)
    intent = next((i for i, kws in _KEYWORDS if any(k in q for k in kws)), Intent.UNKNOWN)
    course = detect_course(query) if intent == Intent.COURSE_HOURS else None
    day = detect_day(query) if intent in (Intent.SCHEDULE_CONFLICTS, Intent.GLOBAL_REPORT) else None
    return Analysis(intent, course, day, INTENT_TOOLS[intent])
