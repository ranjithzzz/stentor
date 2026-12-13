"""Settings, dictionary, snippets and history in one local SQLite file."""
import json
import sqlite3
import time

DEFAULTS = {
    "hotkey": "Ctrl + Win",
    "microphone": "",
    "remove_fillers": True,
    "chat_style": False,
    "keep_history": True,
    "keep_days": 0,
    "make_lists": True,
    "fix_grammar": True,
    "trailing_space": True,
    "scratchpad": "",
}


class Store:
    def __init__(self, path):
        if path != ":memory:":
            path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        # Overwrite deleted transcripts instead of leaving them readable in the file.
        self.db.execute("pragma secure_delete=on")
        self.db.executescript(
            """
            create table if not exists settings(key text primary key, value text);
            create table if not exists pairs(id integer primary key, kind text, heard text, written text);
            create table if not exists history(
                id integer primary key, at real, text text, app text, words int, seconds real);
            """
        )
        # Databases from before the dashboard lack this column.
        if "fillers" not in {row[1] for row in self.db.execute("pragma table_info(history)")}:
            self.db.execute("alter table history add column fillers int default 0")

    def get(self, key):
        row = self.db.execute("select value from settings where key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else DEFAULTS[key]

    def set(self, key, value):
        with self.db:
            self.db.execute("insert or replace into settings values(?,?)", (key, json.dumps(value)))

    def pairs(self, kind):
        return self.db.execute(
            "select id, heard, written from pairs where kind=? order by id desc", (kind,)
        ).fetchall()

    def add_pair(self, kind, heard, written):
        with self.db:
            self.db.execute("insert into pairs(kind,heard,written) values(?,?,?)", (kind, heard, written))

    def delete_pair(self, id_):
        with self.db:
            self.db.execute("delete from pairs where id=?", (id_,))

    def add_history(self, text, app, words, seconds, fillers=0):
        with self.db:
            self.db.execute(
                "insert into history(at,text,app,words,seconds,fillers) values(?,?,?,?,?,?)",
                (time.time(), text, app, words, seconds, fillers),
            )

    def history(self, search="", limit=200):
        return self.db.execute(
            "select id, at, text, app, words, seconds, fillers from history where instr(lower(text), lower(?)) or ?='' "
            "order by id desc limit ?",
            (search, search, limit),
        ).fetchall()

    def delete_history(self, id_=None):
        with self.db:
            if id_ is None:
                self.db.execute("delete from history")
            else:
                self.db.execute("delete from history where id=?", (id_,))
        if id_ is None:
            self.db.execute("vacuum")

    def delete_expired(self, now=None):
        """Delete transcripts older than the keep_days setting. 0 keeps everything."""
        days = self.get("keep_days")
        if not days:
            return 0
        with self.db:
            gone = self.db.execute(
                "delete from history where at < ?", ((now or time.time()) - days * 86400,)).rowcount
        if gone:
            self.db.execute("vacuum")
        return gone

    def size(self):
        """Bytes used on disk."""
        return (self.db.execute("pragma page_count").fetchone()[0]
                * self.db.execute("pragma page_size").fetchone()[0])

    def rows(self):
        """(at, text, words, seconds) of every saved transcript."""
        return self.db.execute("select at, text, words, seconds from history").fetchall()
