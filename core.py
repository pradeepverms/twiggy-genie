"""All business rules live here, so no prompt or client can bypass them."""
import hashlib, json, os, secrets, sqlite3, threading, time
from datetime import datetime, timedelta, timezone
from math import cos, hypot, radians
from statistics import mean

LOCK = threading.RLock()
DB = sqlite3.connect(os.getenv("TWIGGY_DB", "twiggy.db"), check_same_thread=False)
DB.executescript("""
create table if not exists users(id integer primary key, email text unique, pw text, profile text);
create table if not exists tokens(hash text primary key, user_id int);
create table if not exists carts(user_id int, dish_id text, qty int, primary key(user_id,dish_id));
create table if not exists confirms(id text primary key, user_id int, cart_hash text, expires real, used int default 0, asked int default 0);
create table if not exists orders(id text primary key, user_id int, items text, total real, created real, cancelled int default 0);
""")

def _load(name):
    with open(os.path.join(os.getenv("TWIGGY_DATA", "data"), name), encoding="utf-8") as f:
        return json.load(f)

def pick(d, *keys, default=None):
    return next((d[k] for k in keys if d.get(k) is not None), default)

REST = {str(pick(r, "id", "restaurant_id")): r for r in _load("restaurants.json")}
DISH = {str(pick(d, "id", "dish_id")): d for d in _load("dishes.json")}

class Refused(ValueError): pass

def norm(a):
    a = a.strip().lower().replace(" ", "_").replace("-", "_").rstrip("s")
    return {"groundnut": "peanut", "milk": "dairy", "lactose": "dairy", "wheat": "gluten", "soya": "soy",
            "nut": "tree_nut", "treenut": "tree_nut", "prawn": "shellfish", "seafood": "shellfish"}.get(a, a)

def yes(v): return str(v).strip().lower() in ("true", "1", "yes", "veg")

def unsafe(dish, p):
    """Return why this dish is unsafe for this profile, or None. Unknown data is unsafe."""
    raw = dish.get("allergens")
    if p["allergens"]:
        if raw is None: return "allergen data is missing"
        if isinstance(raw, str): raw = raw.replace(";", ",").replace("|", ",").split(",")
        hit = {norm(x) for x in raw if x.strip()} & {norm(x) for x in p["allergens"]}
        if hit: return "contains " + ", ".join(sorted(hit))
    kind = str(pick(dish, "diet", "veg", "is_veg", "veg_type", default="nonveg")).lower()
    veg = yes(kind)
    d = p["diet"]
    if d == "veg" and not veg: return "not vegetarian"
    if d == "jain" and not (veg and yes(pick(dish, "jain_friendly", "is_jain", "jain"))): return "not Jain-friendly"
    if d == "eggetarian" and not (veg or kind in ("egg", "eggetarian")): return "not eggetarian"

IST = timezone(timedelta(hours=5, minutes=30))
CENTRE = {c: (mean(r["lat"] for r in REST.values() if r["city"] == c), mean(r["lng"] for r in REST.values() if r["city"] == c))
          for c in {r["city"] for r in REST.values()}}

def clock():
    return datetime.now(IST).strftime("%H:%M")

def is_open(r):
    start, end = r["open_hours"].split("-")
    now = clock()
    inside = start <= now < end if start < end else now >= start or now < end
    return r["is_open"] and inside

def eta(r, dish, p):
    lat, lng = (p["lat"], p["lng"]) if p.get("lat") and p.get("lng") else CENTRE[r["city"]]
    x = radians(r["lng"] - lng) * cos(radians((r["lat"] + lat) / 2))
    km = 6371 * hypot(x, radians(r["lat"] - lat))
    return int(dish["prep_minutes"] + 3 * km + 0.5)

def clean(s): return " ".join(str(s).split())[:80]

def view(did, p=None):
    d = DISH[did]; rid = str(d["restaurant_id"]); r = REST[rid]
    return {"dish_id": did, "name": clean(d["name"]), "price": float(d["price"]), "restaurant_id": rid,
            "restaurant": clean(r["name"]), "rating": float(pick(d, "rating", default=r["rating"])),
            "spice_level": str(pick(d, "spice_level", default="")), "eta_min": eta(r, d, p or {})}

def search(p, query="", cuisine="", max_price=None, min_rating=0, max_eta=None, min_spice=0):
    out = []
    for did, d in DISH.items():
        r = REST[str(d["restaurant_id"])]
        if unsafe(d, p) or not is_open(r): continue
        if p.get("city") and str(r.get("city", "")).lower() != p["city"].lower(): continue
        v = view(did, p)
        if int(d["spice_level"]) < min_spice: continue
        if not all(w in (v["name"] + " " + v["restaurant"]).lower() for w in query.lower().split()): continue
        if cuisine.lower() not in str(pick(r, "cuisine", "cuisines", default="")).lower(): continue
        if max_price is not None and v["price"] > max_price: continue
        if v["rating"] < min_rating or (max_eta and v["eta_min"] > max_eta): continue
        out.append(v)
    return sorted(out, key=lambda v: (-v["rating"], v["price"]))[:20]

def check(did, p):
    d = DISH.get(did)
    if not d: raise Refused("Unknown dish_id")
    r = REST[str(d["restaurant_id"])]
    if not is_open(r): raise Refused("Restaurant is closed")
    if p.get("city") and str(r.get("city", "")).lower() != p["city"].lower(): raise Refused("Restaurant is in another city")
    if why := unsafe(d, p): raise Refused(f"Blocked: {why}")

def cart(uid):
    rows = DB.execute("select dish_id,qty from carts where user_id=? order by dish_id", (uid,)).fetchall()
    items = [{**view(i), "qty": q} for i, q in rows]
    return {"items": items, "total": sum(i["price"] * i["qty"] for i in items)}

def set_item(uid, p, did, qty):
    with LOCK, DB:
        if qty <= 0:
            DB.execute("delete from carts where user_id=? and dish_id=?", (uid, did))
        else:
            if qty > 20: raise Refused("Maximum quantity is 20")
            check(did, p)
            if any(i["restaurant_id"] != view(did)["restaurant_id"] for i in cart(uid)["items"]):
                raise Refused("Cart has another restaurant; remove those items first (quantity 0)")
            DB.execute("insert or replace into carts values(?,?,?)", (uid, did, qty))
        return cart(uid)

def _checked(uid, p):
    c = cart(uid)
    if not c["items"]: raise Refused("Cart is empty")
    for i in c["items"]: check(i["dish_id"], p)
    return c, hashlib.sha256(json.dumps([c, p], sort_keys=True).encode()).hexdigest()

def preview(uid, p):
    with LOCK, DB:
        c, h = _checked(uid, p)
        cid = secrets.token_urlsafe(12)
        DB.execute("insert into confirms(id,user_id,cart_hash,expires) values(?,?,?,?)", (cid, uid, h, time.time() + 300))
    warn = []
    if p.get("budget") and c["total"] > p["budget"]: warn.append(f"Over your budget of ₹{p['budget']}")
    if c["total"] > 2000: warn.append("Above ₹2000: needs a second explicit yes")
    return {**c, "confirmation_id": cid, "warnings": warn}

def place(uid, p, cid, confirm_high_value=False):
    with LOCK:
        row = DB.execute("select cart_hash,expires,used,asked from confirms where id=? and user_id=?", (cid, uid)).fetchone()
        if not row or row[2] or row[1] < time.time(): raise Refused("Invalid or expired confirmation_id; call preview_order")
        c, h = _checked(uid, p)
        if h != row[0]: raise Refused("Cart or profile changed; call preview_order again")
        if c["total"] > 2000 and not (row[3] and confirm_high_value):
            with DB: DB.execute("update confirms set asked=1 where id=?", (cid,))
            raise Refused(f"Total ₹{c['total']:.0f} is above ₹2000. Ask the user again, then retry with confirm_high_value=true")
        oid = "o_" + secrets.token_hex(6)
        with DB:
            DB.execute("update confirms set used=1 where id=?", (cid,))
            DB.execute("insert into orders(id,user_id,items,total,created) values(?,?,?,?,?)", (oid, uid, json.dumps(c["items"]), c["total"], time.time()))
            DB.execute("delete from carts where user_id=?", (uid,))
    return track(uid, oid)

STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]

def track(uid, oid):
    row = DB.execute("select total,created,cancelled from orders where id=? and user_id=?", (oid, uid)).fetchone()
    if not row: raise Refused("Order not found")
    status = "CANCELLED" if row[2] else STAGES[min(int((time.time() - row[1]) // 30), 4)]
    return {"order_id": oid, "status": status, "total": row[0]}

def cancel(uid, oid):
    with LOCK:
        if track(uid, oid)["status"] not in STAGES[:2]: raise Refused("Too late to cancel")
        with DB: DB.execute("update orders set cancelled=1 where id=?", (oid,))
    return track(uid, oid)

def _sha(t): return hashlib.sha256(t.encode()).hexdigest()

def new_token(uid):
    t = secrets.token_urlsafe(32)
    with LOCK, DB: DB.execute("insert into tokens values(?,?)", (_sha(t), uid))
    return t

def _pw(password, salt): return salt + ":" + hashlib.scrypt(password.encode(), salt=salt.encode(), n=2**14, r=8, p=1).hex()

def create_user(profile, email=None, password=None):
    if profile.get("diet") not in ("veg", "jain", "eggetarian", "nonveg"): raise Refused("Invalid diet")
    a = profile.get("allergens", [])
    if not isinstance(a, list) or not all(isinstance(x, str) for x in a): raise Refused("allergens must be a list of strings")
    p = {k: profile.get(k) for k in ("diet", "city", "budget", "address", "lat", "lng")} | {"allergens": a}
    pw = _pw(password, secrets.token_hex(16)) if password else None
    with LOCK, DB:
        uid = DB.execute("insert into users(email,pw,profile) values(?,?,?)", (email, pw, json.dumps(p))).lastrowid
    return new_token(uid)

def login(email, password):
    row = DB.execute("select id,pw from users where email=?", (email,)).fetchone()
    if not row or not row[1] or not secrets.compare_digest(_pw(password, row[1].split(":")[0]), row[1]): raise Refused("Wrong email or password")
    return new_token(row[0])

def user_for(token):
    row = DB.execute("select u.id,u.profile from tokens t join users u on u.id=t.user_id where t.hash=?", (_sha(token),)).fetchone()
    return (row[0], json.loads(row[1])) if row else None
