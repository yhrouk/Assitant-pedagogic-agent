"""Interface NiceGUI - lancer : python app.py  (http://localhost:8080)"""
import json

from dotenv import load_dotenv
from nicegui import run, ui

load_dotenv()

from agent import Agent  # noqa: E402  (après load_dotenv)
from catalog import CATALOG  # noqa: E402
from tools import COURSES, SCHEDULE  # noqa: E402

agent = Agent()


def _short(obj, n=260):
    s = json.dumps(obj, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "…"


@ui.page("/")
def index():
    ui.page_title("Agent pédagogique multi-outils")

    with ui.header().classes("items-center justify-between"):
        ui.label("🎓 Assistant pédagogique – Agent multi-outils").classes("text-lg font-bold")
        ui.label(agent.model).classes("text-sm")

    with ui.tabs().classes("w-full") as tabs:
        t_chat, t_cat, t_data = ui.tab("Agent"), ui.tab("Catalogue d'outils"), ui.tab("Données")

    with ui.tab_panels(tabs, value=t_chat).classes("w-full"):
        # ------------------------------------------------------------ chat
        with ui.tab_panel(t_chat):
            chat = ui.column().classes("w-full max-w-4xl mx-auto gap-2")
            with ui.row().classes("w-full max-w-4xl mx-auto"):
                """for ex_q in EXAMPLES:
                    ui.button(ex_q, on_click=lambda q=ex_q: ask(q)).props("outline dense no-caps size=sm")"""
            with ui.row().classes("w-full max-w-4xl mx-auto items-center no-wrap"):
                box = ui.input(placeholder="Posez votre question…").props("outlined dense").classes("flex-grow")
                send_btn = ui.button(icon="send", on_click=lambda: send()).props("round")
            box.on("keydown.enter", lambda: send())

            async def ask(q: str):
                box.value = q
                await send()

            async def send():
                q = (box.value or "").strip()
                if not q:
                    return
                box.value = ""
                send_btn.disable()
                with chat:
                    ui.chat_message(q, name="Vous", sent=True)
                    pending = ui.chat_message(name="Agent")
                    with pending:
                        ui.spinner("dots")
                res = await run.io_bound(agent.run, q)
                pending.clear()
                with pending:
                    ui.markdown(res.answer)
                    label = f"Trace : {len(res.steps)} appel(s) d'outil · {res.iterations} itération(s)"
                    with ui.expansion(label, icon="account_tree").classes("w-full"):
                        rows = [{"n": s.n, "tool": s.tool, "args": _short(s.args, 160),
                                 "result": _short(s.result), "ms": round(s.ms, 1)} for s in res.steps]
                        ui.table(columns=[{"name": k, "label": k, "field": k, "align": "left"}
                                          for k in ("n", "tool", "args", "result", "ms")],
                                 rows=rows, row_key="n").props("dense flat wrap-cells")
                send_btn.enable()

        # ------------------------------------------------------------ catalogue
        with ui.tab_panel(t_cat):
            ui.table(columns=[{"name": k, "label": k.capitalize(), "field": k, "align": "left"}
                              for k in ("name", "description", "parameters", "returns")],
                     rows=CATALOG.rows(), row_key="name").props("wrap-cells").classes("w-full whitespace-pre-line")

        # ------------------------------------------------------------ données
        with ui.tab_panel(t_data):
            ui.label("Cours").classes("font-bold")
            ui.table(columns=[{"name": k, "label": k, "field": k} for k in ("course", "sessions", "hours_per_session", "level")],
                     rows=[{"course": c, **v} for c, v in COURSES.items()])
            ui.label("Emploi du temps").classes("font-bold mt-4")
            ui.table(columns=[{"name": k, "label": k, "field": k} for k in ("course", "day", "start", "end")], rows=SCHEDULE)


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(title="Agent pédagogique", port=8080, reload=False)
