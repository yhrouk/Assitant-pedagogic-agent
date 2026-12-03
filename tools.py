"""Exercice 1 - Les quatre outils (fonctions Python pures, sans dépendance LLM).

Convention : chaque outil retourne un dict {"ok": True, ...} ou
{"ok": False, "error": "<CODE>", "message": "..."} -> jamais d'exception
qui remonte à l'agent, il peut ainsi raisonner sur l'erreur.
"""
from __future__ import annotations

import difflib
import itertools
import re
import unicodedata
from typing import Any

# ----------------------------------------------------------------- données
COURSES = {
    "AI Agentic": {"sessions": 6, "hours_per_session": 3, "level": "Master"},
    "Machine Learning": {"sessions": 8, "hours_per_session": 2, "level": "Master"},
    "Deep Learning": {"sessions": 5, "hours_per_session": 3, "level": "Master"},
}

SCHEDULE = [
    {"course": "AI Agentic", "day": "Monday", "start": 9, "end": 12},
    {"course": "Machine Learning", "day": "Monday", "start": 10, "end": 12},
    {"course": "Deep Learning", "day": "Tuesday", "start": 14, "end": 17},
]

DAY_ALIASES = {
    "monday": "Monday", "lundi": "Monday",
    "tuesday": "Tuesday", "mardi": "Tuesday",
    "wednesday": "Wednesday", "mercredi": "Wednesday",
    "thursday": "Thursday", "jeudi": "Thursday",
    "friday": "Friday", "vendredi": "Friday",
    "saturday": "Saturday", "samedi": "Saturday",
    "sunday": "Sunday", "dimanche": "Sunday",
}


# ----------------------------------------------------------------- utilitaires
def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _norm(s: str) -> str:
    return " ".join(strip_accents(s).lower().split())


def _err(code: str, message: str, **extra: Any) -> dict:
    return {"ok": False, "error": code, "message": message, **extra}


def _num(x: float) -> float | int:
    return int(x) if float(x).is_integer() else x


def _as_dict(item: Any) -> dict:
    """Accepte dict ou objet pydantic (selon la version de LangChain)."""
    if isinstance(item, dict):
        return item
    if hasattr(item, "model_dump"):
        return item.model_dump()
    return dict(item)


# ----------------------------------------------------------------- 1. Course_Search
def course_search(name: str) -> dict:
    """Retourne les infos d'un cours. name='*' (ou 'all') liste tous les cours."""
    if not isinstance(name, str) or not name.strip():
        return _err("INVALID_INPUT", "Le nom du cours doit être une chaîne non vide.")
    key = _norm(name)
    if key in {"*", "all", "tous", "tout"}:
        return {"ok": True, "courses": [{"course": c, **info} for c, info in COURSES.items()]}
    by_norm = {_norm(c): c for c in COURSES}
    if key in by_norm:
        c = by_norm[key]
        return {"ok": True, "course": c, **COURSES[c]}
    close = difflib.get_close_matches(key, list(by_norm), n=3, cutoff=0.5)
    return _err(
        "COURSE_NOT_FOUND",
        f"Le cours '{name}' n'existe pas.",
        suggestions=[by_norm[k] for k in close],
        available=list(COURSES),
    )


# ----------------------------------------------------------------- 2. Calculator
_OP_ALIASES = {
    "add": "add", "addition": "add", "+": "add", "plus": "add",
    "multiply": "multiply", "multiplication": "multiply", "*": "multiply", "x": "multiply", "×": "multiply",
    "divide": "divide", "division": "divide", "/": "divide",
}


def calculator(operation: str, a: float, b: float) -> dict:
    """add, multiply ou divide sur deux nombres."""
    op = _OP_ALIASES.get(str(operation).strip().lower())
    if op is None:
        return _err("UNSUPPORTED_OPERATION", f"Opération '{operation}' non prise en charge.",
                    supported=["add", "multiply", "divide"])
    try:
        a, b = float(a), float(b)
    except (TypeError, ValueError):
        return _err("INVALID_INPUT", "Les opérandes doivent être numériques.")
    if op == "divide" and b == 0:
        return _err("DIVISION_BY_ZERO", "Division par zéro impossible.")
    res = {"add": a + b, "multiply": a * b, "divide": a / b if b else 0}[op]
    return {"ok": True, "operation": op, "a": _num(a), "b": _num(b), "result": _num(res)}


# ----------------------------------------------------------------- 3. Schedule_Checker
def schedule_checker(day: str, schedule: list[dict] | None = None) -> dict:
    """Détecte les chevauchements d'une journée (day='all' = toutes les journées)."""
    schedule = SCHEDULE if schedule is None else schedule
    if not isinstance(day, str) or not day.strip():
        return _err("INVALID_INPUT", "Le jour doit être une chaîne non vide.")
    key = _norm(day)
    if key in {"all", "*", "tous", "tout"}:
        days = list(dict.fromkeys(s["day"] for s in schedule))
    elif key in DAY_ALIASES:
        days = [DAY_ALIASES[key]]
    else:
        return _err("INVALID_DAY", f"Jour '{day}' non reconnu.", accepted=sorted(set(DAY_ALIASES.values())))

    conflicts = []
    for d in days:
        slots = [s for s in schedule if s["day"] == d]
        for s1, s2 in itertools.combinations(slots, 2):
            start, end = max(s1["start"], s2["start"]), min(s1["end"], s2["end"])
            if start < end:  # des créneaux qui se touchent (12-12) ne sont pas un conflit
                conflicts.append({"day": d, "course_a": s1["course"], "course_b": s2["course"],
                                  "overlap_start": start, "overlap_end": end})
    return {"ok": True, "day": day, "days_checked": days,
            "has_conflict": bool(conflicts), "conflicts": conflicts}


# ----------------------------------------------------------------- 4. Report_Generator
def report_generator(hours_by_course: list | None = None, conflicts: list | None = None,
                     title: str = "Rapport pédagogique - Master") -> dict:
    """Génère un rapport Markdown à partir des résultats obtenus."""
    hours = [_as_dict(h) for h in (hours_by_course or [])]
    confs = [_as_dict(c) for c in (conflicts or [])]
    if not hours and not confs:
        return _err("EMPTY_REPORT", "Aucune donnée à mettre dans le rapport "
                    "(fournir hours_by_course et/ou conflicts).")
    lines = [f"# {title}", ""]
    if hours:
        total = sum(float(h["hours"]) for h in hours)
        lines += ["## Volume horaire", "", "| Cours | Heures |", "|---|---|"]
        lines += [f"| {h['course']} | {_num(float(h['hours']))} h |" for h in hours]
        lines += [f"| **Total** | **{_num(total)} h** |", ""]
    lines += ["## Conflits d'emploi du temps", ""]
    if confs:
        lines += [f"- **{c['day']}** : {c['course_a']} / {c['course_b']} se chevauchent de "
                  f"{_num(c['overlap_start'])}h à {_num(c['overlap_end'])}h" for c in confs]
    else:
        lines.append("Aucun conflit détecté.")
    return {"ok": True, "report": "\n".join(lines)}
