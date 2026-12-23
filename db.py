import os, sqlite3

URL = os.getenv("DATABASE_URL")

SCHEMA = [
    "create table if not exists users(id KEY, email text unique, pw text, profile text)",
    "create table if not exists tokens(hash text primary key, user_id int)",
    "create table if not exists carts(user_id int, dish_id text, qty int, primary key(user_id,dish_id))",
    "create table if not exists confirms(id text primary key, user_id int, cart_hash text, expires NUM, used int default 0, asked int default 0)",
    "create table if not exists orders(id text primary key, user_id int, items text, total NUM, created NUM, cancelled int default 0)",
]

class Postgres:
    def __init__(self, url):
        import psycopg
        self.pg, self.url, self.conn, self.open = psycopg, url, None, []

    def raw(self, sql, params=()):
        if self.conn is None or self.conn.closed:
            self.conn = self.pg.connect(self.url, autocommit=True, prepare_threshold=None)
        return self.conn.execute(sql, params)

    def execute(self, sql, params=()):
        sql = sql.replace("?", "%s")
        try:
            return self.raw(sql, params)
        except self.pg.OperationalError:
            if self.open:
                raise
            self.conn = None
            return self.raw(sql, params)

    def __enter__(self):
        self.execute("select 1")
        t = self.conn.transaction()
        t.__enter__()
        self.open.append(t)

    def __exit__(self, *error):
        return self.open.pop().__exit__(*error)

if URL:
    import psycopg
    DB, Duplicate, KEY, NUM = Postgres(URL), psycopg.IntegrityError, "serial primary key", "double precision"
else:
    DB = sqlite3.connect(os.getenv("TWIGGY_DB", "twiggy.db"), check_same_thread=False)
    Duplicate, KEY, NUM = sqlite3.IntegrityError, "integer primary key", "real"

with DB:
    for statement in SCHEMA:
        DB.execute(statement.replace("KEY,", KEY + ",").replace("NUM", NUM))
