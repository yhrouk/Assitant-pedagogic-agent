# TP8 – Agent pédagogique multi-outils (LangChain + Gemini 3.5 Flash-Lite + NiceGUI)

## Installation & lancement
```bash
pip install -r requirements.txt
pytest -v                   # Ex 1 : tests des outils, du catalogue et des garde-fous (sans API)
python run_evaluation.py    # Ex 5 : les demandes de test avec Gemini
python app.py               # UI : http://localhost:8080
```

## Correspondance avec le sujet
| Exercice | Fichier |
|---|---|
| 1 – Outils + tests (cours inexistant, division par 0, opération inconnue, chevauchements) | `tools.py`, `test_tools.py` |
| 2 – Catalogue (nom, description, paramètres, types, retour, consultation) | `catalog.py` (`ToolSpec`, `ToolCatalog.describe()/search()`) |
| 3 – Décision (intention → outils, cas multi-outils) | `agent.py` : le LLM décide via le catalogue + `SYSTEM_PROMPT` |
| 4 – Agent (sélection dynamique, exécution, mémoire, chaînage, limite) | `agent.py` (`Agent`, `ToolExecutor`, `MAX_ITERATIONS`, `MAX_TOOL_CALLS`) |
| 5 – Tests fonctionnels | `run_evaluation.py` → `evaluation_results.md` |
| 6 – Analyse | ci-dessous |
| Front | `app.py` (chat, trace des appels, catalogue, données) |

## Choix techniques
- **Modèle** : `gemini-3.5-flash-lite` (modifiable via `GEMINI_MODEL`). Sur cette génération, `temperature`, `top_p`, `top_k` sont dépréciés : ils ne sont donc pas passés. Si une erreur de paramètre apparaît, `pip install -U langchain-google-genai`.
- **100 % LLM** : Gemini choisit les outils via tool-calling ; `ToolExecutor` journalise les appels et applique la limite.
- **Extensions mineures** : `Course_Search("*")` liste les cours et `Schedule_Checker("all")` vérifie toutes les journées, afin que l'agent puisse traiter « les trois cours » sans connaître les données.
- **Erreurs** : les outils ne lèvent jamais d'exception ; ils renvoient `{ok: False, error, message, ...}` que le LLM peut exploiter.

## Exercice 6 – Analyse (à confirmer avec vos propres traces)
**20. Outils appropriés ?** Oui : heures d'un cours → `Course_Search` puis `Calculator` ; volume total → `Course_Search('*')` puis `Calculator` ; conflits → `Schedule_Checker` seul (aucun calcul ni recherche inutile) ; rapport → les quatre. Le prompt impose « jamais de calcul de tête », donc les chiffres viennent toujours de `Calculator`.

**21. Chaînage du rapport ?** Oui : collecte des heures (recherche + calculs), puis conflits, puis `Report_Generator` en dernier avec les résultats déjà obtenus. La mémoire (`ToolExecutor.memory` + historique de messages) permet de réutiliser les sorties précédentes sans les redemander.

**22. Cours inexistant ?** `Course_Search` renvoie `COURSE_NOT_FOUND` + suggestions (`difflib`) + liste des cours. L'agent s'arrête sans calculer, signale l'erreur et propose des alternatives ; il n'invente jamais de données.

**23. Erreur ou résultat inattendu ?** Lire `error`/`message` ; corriger l'appel une seule fois si l'erreur vient des arguments (ex. jour mal écrit) ; sinon informer l'utilisateur et demander une précision. Jamais de boucle de retry : `MAX_ITERATIONS`/`MAX_TOOL_CALLS` coupent court. Les erreurs de validation ou outils inconnus sont aussi capturées (`TOOL_EXCEPTION`, `UNKNOWN_TOOL`).

**24. Réduire les appels inutiles ?** (a) interdire dans le prompt les opérations triviales (`0 + x`) ; (b) ajouter à `Course_Search` un champ `total_hours` précalculé, ou un outil de calcul batch ; (c) mettre en cache les résultats par requête (`memory`) ; (d) autoriser les appels d'outils en parallèle (Gemini en renvoie plusieurs par tour) ; (e) donner la liste des cours/jours dans le prompt.

**25. Validation humaine ?** Pour toute action à effet de bord ou irréversible : modifier/supprimer un cours ou l'emploi du temps, envoyer le rapport par e-mail ou le publier, ré-affecter une salle/un enseignant pour résoudre un conflit ; quand la demande est ambiguë (deux cours proches) ; quand les données sont incohérentes ; et pour les décisions à impact (évaluation, charge d'enseignement). Implémentation possible : marquer l'outil `requires_approval=True` dans le catalogue et afficher un `ui.dialog` NiceGUI avant l'exécution.
