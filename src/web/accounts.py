"""Private accounts and saved verification reports. Credentials stay on the server."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import scrypt
from hmac import compare_digest
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
from uuid import uuid4

import httpx

from src.config import PROJECT_ROOT
from .auth import DEMO_USERNAME, authenticate_user


class AccountError(Exception):
    """A message suitable for the account screen."""


class AccountStore:
    def __init__(self, path=None, url="", key=""):
        self.path = Path(path or PROJECT_ROOT / "private" / "accounts.sqlite3").expanduser()
        self.url = url.rstrip("/")
        self.key = key
        self.cloud = bool(url or key)

    def request(self, route, body=None, *, token="", method="POST", params=None):
        if not self.url.startswith("https://") or not self.key or self.key.startswith("sb_secret_"):
            raise AccountError("Check Supabase URL and publishable key on the server.")
        headers = {"apikey": self.key}
        if token:
            headers["Authorization"] = "Bearer " + token
        try:
            res = httpx.request(method, self.url + route, headers=headers, json=body,
                                params=params, timeout=12)
            res.raise_for_status()
            return res.json() if res.content else {}
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 429:
                raise AccountError("Too many attempts. Please wait and try again.") from None
            if route.startswith("/auth/v1/token"):
                raise AccountError("Check your email and password and confirm your email first.") from None
            if route.endswith("/signup"):
                raise AccountError("Could not register. Check your email and password or try signing in.") from None
            raise AccountError("History unavailable. Sign in again or check database setup.") from None
        except (httpx.RequestError, ValueError):
            raise AccountError("Account service unavailable. Please try again.") from None

    @contextmanager
    def database(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path.touch(mode=0o600, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=8)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, "
                           "email TEXT UNIQUE NOT NULL, salt BLOB NOT NULL, digest BLOB NOT NULL)")
                db.execute("CREATE TABLE IF NOT EXISTS searches (id TEXT PRIMARY KEY, "
                           "owner TEXT NOT NULL, created TEXT NOT NULL, report TEXT NOT NULL)")
                db.execute("CREATE INDEX IF NOT EXISTS recent ON searches(owner,created DESC)")
                yield db
        finally:
            db.close()

    @staticmethod
    def digest(password, salt):
        return scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=64*1024**2)

    def signup(self, email, password, confirmation):
        email = (email or "").strip().lower()
        if len(email)>254 or not re.fullmatch(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+", email) or email==DEMO_USERNAME:
            raise AccountError("Enter a personal email address.")
        if not password or not 10 <= len(password) <= 128:
            raise AccountError("Use a password with 10–128 characters.")
        if password != confirmation:
            raise AccountError("Passwords do not match.")
        if self.cloud:
            self.request("/auth/v1/signup", {"email":email, "password":password})
            return "Check your email for a confirmation link, then sign in."
        salt = secrets.token_bytes(16)
        with self.database() as db:
            db.execute("INSERT OR IGNORE INTO users VALUES (?,?,?,?)",
                       (uuid4().hex, email, salt, self.digest(password,salt)))
        return "If this email was available, your account was created. Sign in to continue."

    def login(self,email,password):
        email = (email or "").strip().lower()
        if authenticate_user(email,password)[0]:
            return {"email":DEMO_USERNAME,"id":"demo"}
        if not email or not password or len(password)>128 or len(email)>254:
            raise AccountError("Enter a valid email and password.")
        if self.cloud:
            data = self.request("/auth/v1/token", {"email":email,"password":password},
                                params={"grant_type":"password"})
            return {"email":email, "id":data["user"]["id"], "token":data["access_token"]}
        with self.database() as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        digest = self.digest(password,user["salt"] if user else bytes(16))
        if not user or not compare_digest(user["digest"],digest):
            raise AccountError("Invalid email or password.")
        return {"id":user["id"],"email":email}

    def history(self,user):
        if user["id"]=="demo":
            return []
        if self.cloud:
            rows = self.request("/rest/v1/search_history", method="GET",token=user["token"],
                                params={"select":"id,created_at,report","user_id":"eq."+user["id"],
                                        "order":"created_at.desc,id.desc","limit":"20"})
            return [dict(row["report"],id=row["id"],created=row["created_at"],saved=True) for row in rows]
        with self.database() as db:
            rows = db.execute("SELECT * FROM searches WHERE owner=? ORDER BY created DESC LIMIT 20",
                              (user["id"],)).fetchall()
        return [dict(json.loads(r["report"]),id=r["id"],created=r["created"],saved=True) for r in rows]

    def save(self,user,entry):
        if user["id"]=="demo":
            return
        report = {key:entry[key] for key in ("claim","mode","result","context")}
        if self.cloud:
            self.request("/rest/v1/search_history",
                         {"user_id":user["id"],"report":report,"id":entry["id"]},token=user["token"])
        else:
            with self.database() as db:
                db.execute("INSERT INTO searches VALUES (?,?,?,?)",
                           (entry["id"],user["id"],entry["created"],json.dumps(report,ensure_ascii=False)))
                db.execute("DELETE FROM searches WHERE owner=? AND id NOT IN "
                           "(SELECT id FROM searches WHERE owner=? ORDER BY created DESC LIMIT 20)",
                           (user["id"],user["id"]))
        entry["saved"]=True

    def delete(self,user,entry_id=None):
        if user["id"]=="demo":
            return
        if self.cloud:
            params={"user_id":"eq."+user["id"]}
            if entry_id:
                params["id"]="eq."+entry_id
            self.request("/rest/v1/search_history",method="DELETE",token=user["token"],params=params)
        else:
            with self.database() as db:
                if entry_id:
                    db.execute("DELETE FROM searches WHERE owner=? AND id=?", (user["id"],entry_id))
                else:
                    db.execute("DELETE FROM searches WHERE owner=?", (user["id"],))


def make_entry(claim, mode, result):
    # Save the displayed report and follow-up evidence only. The workflow cache contains key hashes.
    return dict(id=str(uuid4()),created=datetime.now(timezone.utc).isoformat(),claim=claim.strip(),
                mode=mode,result=list(result[:8]),context=result[8],saved=False)


def report_choices(entries):
    choices=[]
    for item in entries:
        when=datetime.fromisoformat(item["created"].replace("Z","+00:00")).strftime("%d %b %Y · %H:%M UTC")
        mode="Live" if "Live" in item["mode"] else "Curated"
        storage="Saved" if item["saved"] else "This session"
        label=f"{item['claim']}  ·  {item['result'][3]}  ·  {mode}  ·  {when}  ·  {storage}"
        choices.append((label,item["id"]))
    return choices


def configured_store():
    return AccountStore(os.getenv("MEDVERIFY_DB"),os.getenv("SUPABASE_URL","").strip(),
                        os.getenv("SUPABASE_PUBLISHABLE_KEY","").strip())
