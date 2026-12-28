"""Session-scoped navigation for the Gradio verifier."""
from html import escape
import sqlite3

import gradio as gr

from .accounts import AccountError, make_entry, report_choices
from .auth import auth_error_html
from .result_views import result_card


def require_login(user):
    if not user:
        raise gr.Error("Please sign in first.")


def history_controls(items):
    choices = report_choices(items)
    return (items, gr.update(choices=choices, value=None),
            gr.update(choices=choices, value=None, visible=bool(items)),
            gr.update(visible=not items))


def reset_report():
    return (result_card(), "", "", "", "", "", "", "", {}, [], {})


def open_report(user, items, selected):
    require_login(user)
    item = next((row for row in items if row["id"] == selected), None)
    if not item:
        raise gr.Error("That search is unavailable. Select another entry.")
    storage = "Saved" if item["saved"] else "Session"
    return (*item["result"], item["context"], [], {}, item["claim"], item["mode"],
            gr.update(selected="evidence"), "", None,
            f"{storage} result · {item['created'][:16].replace('T',' ')} UTC · Refresh evidence to search again.",
            item["id"], gr.update(visible=True), gr.update(value=None), gr.update(value=None))


def account_actions(store, curated, verify, refresh):
    def switch_account(user=None, items=None, error=""):
        personal = bool(user and user["id"] != "demo")
        account = ""
        if user:
            storage = "Personal history · up to 20 saved reports" if personal else "Demo · history lasts for this session"
            account = f'<p class="mv-user">{escape(user["email"])} · {storage}</p>'
        return (user, gr.update(visible=not user), gr.update(visible=bool(user)), auth_error_html(error), "",
                account, gr.update(visible=personal, value=personal), *history_controls(items or []),
                *reset_report(), "", curated, gr.update(selected="evidence"), "", None, "", None,
                gr.update(visible=False), "", "")

    def login(email, password):
        try:
            user = store.login(email, password)
            return switch_account(user, store.history(user))
        except (AccountError, sqlite3.Error, OSError) as exc:
            message = str(exc) if isinstance(exc, AccountError) else "Could not open the account database."
            return switch_account(error=message)

    def logout():
        return switch_account()

    def register(email,password,confirm):
        try:
            message = store.signup(email,password,confirm)
        except (AccountError,sqlite3.Error,OSError) as exc:
            message = str(exc) if isinstance(exc,AccountError) else "The account database is unavailable."
            return (gr.skip(),gr.skip(),gr.skip(),"","",auth_error_html(message),"",gr.update(visible=False))
        return (gr.update(visible=True),gr.update(visible=False),email.strip(),"","","",
                '<div class="mv-success" role="status">'+escape(message)+'</div>',gr.update(visible=True))

    def check(user,items,save,claim,mode,google,gemini,cache,*,force=False):
        require_login(user)
        if not (claim or "").strip():
            raise gr.Error("Enter a health claim first.")
        callback = refresh if force else verify
        result = callback(claim,mode,google,gemini,cache)
        entry = make_entry(claim,mode,result)
        status = "This result is available in this session."
        if save and user["id"] != "demo":
            try:
                store.save(user,entry)
                status = "Saved to your search history."
            except (AccountError,sqlite3.Error,OSError):
                status = "Saved in this session only. Sign in again to reconnect to your database."
                gr.Warning(status)
        updated = [entry,*items][:20]
        return (*result,*history_controls(updated),gr.update(selected="evidence"),"",status,
                entry["id"],gr.update(visible=True))

    def remove(user,items,selected):
        require_login(user)
        if not any(row["id"]==selected for row in items):
            raise gr.Error("Select a previous search first.")
        try:
            store.delete(user,selected)
        except (AccountError,sqlite3.Error,OSError):
            raise gr.Error("Could not delete this result. Sign in again and retry.") from None
        return history_controls([row for row in items if row["id"]!=selected])

    def clear(user):
        require_login(user)
        try:
            store.delete(user)
        except (AccountError,sqlite3.Error,OSError):
            raise gr.Error("Could not clear history. Sign in again and retry.") from None
        return history_controls([])

    return login, logout, register, check, remove, clear
