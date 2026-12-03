"""Exercice 2 - Catalogue d'outils consultable par l'agent.

Chaque ToolSpec décrit : nom, description, paramètres (nom/type/description),
type de retour. Le schéma pydantic (args_schema) est la source unique : la liste
des paramètres et les outils LangChain en sont dérivés -> aucune incohérence.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

import tools as T


# ---- schémas d'arguments -------------------------------------------------
class CourseSearchArgs(BaseModel):
    name: str = Field(description="Nom exact du cours (ex: 'AI Agentic'). Utiliser '*' pour lister tous les cours.")


class CalculatorArgs(BaseModel):
    operation: str = Field(description="Opération : 'add', 'multiply' ou 'divide'.")
    a: float = Field(description="Premier opérande.")
    b: float = Field(description="Second opérande.")


class ScheduleCheckerArgs(BaseModel):
    day: str = Field(description="Jour (ex: 'Monday', 'lundi') ou 'all' pour toutes les journées.")


class HoursItem(BaseModel):
    course: str = Field(description="Nom du cours.")
    hours: float = Field(description="Volume horaire total du cours.")


class ConflictItem(BaseModel):
    day: str
    course_a: str
    course_b: str
    overlap_start: float
    overlap_end: float


class ReportArgs(BaseModel):
    hours_by_course: list[HoursItem] = Field(default_factory=list, description="Volume horaire par cours.")
    conflicts: list[ConflictItem] = Field(default_factory=list,
                                          description="Conflits renvoyés par Schedule_Checker (liste vide si aucun).")
    title: str = Field(default="Rapport pédagogique - Master", description="Titre du rapport.")


# ---- spécification d'un outil -------------------------------------------
def _type_name(ann) -> str:
    if isinstance(ann, type):
        return ann.__name__
    return re.sub(r"\b\w+\.(\w+)", r"\1", str(ann).replace("typing.", ""))


@dataclass
class ToolSpec:
    name: str
    description: str
    args_schema: type[BaseModel]
    returns: str
    func: Callable
    keywords: list[str] = field(default_factory=list)

    @property
    def parameters(self) -> list[dict]:
        return [{"name": n, "type": _type_name(f.annotation),
                 "description": f.description or "", "required": f.is_required()}
                for n, f in self.args_schema.model_fields.items()]

    def to_langchain(self) -> StructuredTool:
        return StructuredTool.from_function(func=self.func, name=self.name,
                                            description=self.description, args_schema=self.args_schema)


class ToolCatalog:
    def __init__(self, specs: list[ToolSpec]):
        self._specs = {s.name: s for s in specs}

    def names(self) -> list[str]:
        return list(self._specs)

    def get(self, name: str) -> ToolSpec | None:
        return self._specs.get(name)

    def all(self) -> list[ToolSpec]:
        return list(self._specs.values())

    def search(self, query: str) -> list[ToolSpec]:
        """Consultation du catalogue : outils classés par nombre de mots-clés trouvés."""
        q = T._norm(query)
        scored = [(sum(T._norm(k) in q for k in s.keywords), s) for s in self._specs.values()]
        return [s for score, s in sorted(scored, key=lambda x: -x[0]) if score > 0]

    def describe(self) -> str:
        """Texte injecté dans le prompt système pour que le LLM 'lise' le catalogue."""
        out = []
        for s in self._specs.values():
            params = ", ".join(f"{p['name']}: {p['type']}" for p in s.parameters)
            out.append(f"- {s.name}({params}) -> {s.returns}\n    {s.description}")
        return "\n".join(out)

    def rows(self) -> list[dict]:
        return [{"name": s.name, "description": s.description,
                 "parameters": "\n".join(f"{p['name']}: {p['type']}" + ("" if p["required"] else " (optionnel)")
                                         for p in s.parameters),
                 "returns": s.returns} for s in self._specs.values()]

    def langchain_tools(self) -> list[StructuredTool]:
        return [s.to_langchain() for s in self._specs.values()]


CATALOG = ToolCatalog([
    ToolSpec("Course_Search",
             "Recherche les informations d'un cours (sessions, heures par session, niveau) par son nom. "
             "Passer name='*' pour obtenir tous les cours. Retourne ok=False + suggestions si le cours n'existe pas.",
             CourseSearchArgs, "dict {ok, course, sessions, hours_per_session, level} | {ok:False, error, suggestions}",
             T.course_search, ["cours", "course", "heure", "volume", "information", "search", "rechercher"]),
    ToolSpec("Calculator",
             "Effectue une opération arithmétique : add, multiply ou divide. À utiliser pour TOUT calcul "
             "(ex: sessions x heures_par_session). Erreur si division par zéro ou opération inconnue.",
             CalculatorArgs, "dict {ok, result} | {ok:False, error}",
             T.calculator, ["calcul", "total", "somme", "multipl", "divis", "addition", "volume", "heure"]),
    ToolSpec("Schedule_Checker",
             "Détecte les chevauchements entre les cours d'une journée donnée de l'emploi du temps "
             "(day='all' pour toutes les journées).",
             ScheduleCheckerArgs, "dict {ok, has_conflict, conflicts:[{day, course_a, course_b, overlap_start, overlap_end}]}",
             T.schedule_checker, ["conflit", "chevauch", "emploi du temps", "overlap", "schedule", "clash", "jour"]),
    ToolSpec("Report_Generator",
             "Génère un rapport Markdown à partir des résultats déjà obtenus (volumes horaires par cours et conflits). "
             "À appeler en DERNIER, une fois les données collectées.",
             ReportArgs, "dict {ok, report: str (markdown)}",
             T.report_generator, ["rapport", "report", "synthese", "bilan", "global"]),
])
