"""Exercice 3-4 - Agent multi-outils piloté uniquement par le LLM (Gemini + LangChain).

Le LLM lit le catalogue (dans le prompt système), choisit les outils, enchaîne les appels,
réutilise les résultats intermédiaires (historique de messages) puis répond.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from catalog import CATALOG, ToolCatalog

MAX_ITERATIONS = 8      # tours de raisonnement max (Ex 4.19)
MAX_TOOL_CALLS = 15     # appels d'outils max par requête
DEFAULT_MODEL = "gemini-3.5-flash-lite"

SYSTEM_PROMPT = """Tu es un assistant pédagogique qui aide un responsable de formation d'un Master.
Tu disposes de ces outils (catalogue) :
{catalog}

Règles :
1. Utilise les outils pour toute information ou calcul. Ne calcule JAMAIS de tête, n'invente aucune donnée.
2. Volume horaire d'un cours : Course_Search puis Calculator(multiply, sessions, hours_per_session).
3. Volume total de tous les cours : Course_Search(name='*'), un Calculator(multiply) par cours, puis Calculator(add) pour cumuler.
4. Conflits d'une journée : Schedule_Checker(day). Pour toutes les journées : day='all'.
5. Rapport global : collecte d'abord volumes horaires ET conflits, puis appelle Report_Generator en dernier
   avec exactement ces données, et restitue le rapport.
6. Si un outil renvoie ok=False : lis 'error' et 'message'. Corrige l'appel UNE fois si c'est ton erreur ;
   si le cours n'existe pas, dis-le et propose les 'suggestions' ; ne devine jamais.
7. Dès que tu as tout, réponds de façon concise dans la langue de l'utilisateur, sans appeler d'outil inutile."""


class LimitReached(Exception):
    pass


@dataclass
class Step:
    n: int
    tool: str
    args: dict
    result: dict
    ms: float


@dataclass
class AgentResult:
    answer: str
    steps: list[Step] = field(default_factory=list)
    iterations: int = 0
    error: str | None = None


class ToolExecutor:
    """Exécute les outils, journalise chaque appel et garde les résultats intermédiaires (Ex 4.16-17)."""

    def __init__(self, catalog: ToolCatalog, max_calls: int = MAX_TOOL_CALLS):
        self.tools = {t.name: t for t in catalog.langchain_tools()}
        self.max_calls = max_calls
        self.steps: list[Step] = []
        self.memory: dict[str, list[dict]] = {}     # nom d'outil -> résultats successifs

    def call(self, name: str, args: dict) -> dict:
        if len(self.steps) >= self.max_calls:
            raise LimitReached(f"Limite de {self.max_calls} appels d'outils atteinte.")
        t0 = time.perf_counter()
        tool = self.tools.get(name)
        if tool is None:
            result = {"ok": False, "error": "UNKNOWN_TOOL", "message": f"Outil '{name}' inexistant.",
                      "available": list(self.tools)}
        else:
            try:
                result = tool.invoke(args)
            except Exception as e:  # arguments invalides... -> le LLM peut corriger
                result = {"ok": False, "error": "TOOL_EXCEPTION", "message": str(e)[:300]}
        self.steps.append(Step(len(self.steps) + 1, name, args, result, (time.perf_counter() - t0) * 1000))
        self.memory.setdefault(name, []).append(result)
        return result


class Agent:
    def __init__(self, catalog: ToolCatalog = CATALOG, model: str | None = None):
        self.catalog = catalog
        self.model = model or os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
        self._llm = None

    def _get_llm(self):
        if self._llm is None:
            key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
            if not key:
                raise RuntimeError("GOOGLE_API_KEY manquante (fichier .env).")
            # Pas de temperature/top_p/top_k : dépréciés sur Gemini 3.5 Flash-Lite
            llm = ChatGoogleGenerativeAI(model=self.model, google_api_key=key, max_retries=2)
            self._llm = llm.bind_tools(self.catalog.langchain_tools())
        return self._llm

    def run(self, query: str) -> AgentResult:
        ex = ToolExecutor(self.catalog)
        try:
            llm = self._get_llm()
            messages = [SystemMessage(SYSTEM_PROMPT.format(catalog=self.catalog.describe())), HumanMessage(query)]
            for it in range(1, MAX_ITERATIONS + 1):
                ai = llm.invoke(messages)
                messages.append(ai)
                if not ai.tool_calls:                       # réponse finale
                    return AgentResult(_text(ai.content), ex.steps, it)
                for tc in ai.tool_calls:                    # sélection + exécution dynamiques
                    result = ex.call(tc["name"], tc["args"])
                    messages.append(ToolMessage(json.dumps(result, ensure_ascii=False),
                                                tool_call_id=tc["id"], name=tc["name"]))
            raise LimitReached(f"Limite de {MAX_ITERATIONS} itérations atteinte.")
        except LimitReached as e:
            return AgentResult(f"⚠️ {e} Arrêt pour éviter une boucle infinie.", ex.steps, error="LIMIT")
        except Exception as e:
            return AgentResult(f"❌ Erreur : {e}", ex.steps, error=type(e).__name__)


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    return "".join(b if isinstance(b, str) else b.get("text", "") for b in content
                   if isinstance(b, str) or b.get("type") == "text")
