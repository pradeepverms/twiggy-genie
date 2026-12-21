import os, sys, pytest
os.environ["TWIGGY_DB"] = ":memory:"
sys.path.insert(0, os.getcwd())
import core
core.clock = lambda: "13:00"

def user(**kw):
    return core.user_for(core.create_user({"diet": "veg", "allergens": [], "city": "Bengaluru"} | kw))

def dish(u, **kw):
    return core.search(u[1], **kw)[0]["dish_id"]

def test_allergens_and_diet_never_leak():
    u = user(diet="jain", allergens=["tree nuts", "gluten"])
    for v in core.search(u[1]):
        d = core.DISH[v["dish_id"]]
        assert d["jain_friendly"] and not {"tree_nut", "gluten"} & set(d["allergens"])
    bad = next(i for i, d in core.DISH.items() if "tree_nut" in d["allergens"])
    with pytest.raises(core.Refused): core.set_item(*u, bad, 1)

def test_confirmation_single_use_and_bound_to_cart():
    u = user(); d = dish(u); core.set_item(*u, d, 1)
    old = core.preview(*u)["confirmation_id"]
    core.set_item(*u, d, 2)
    with pytest.raises(core.Refused): core.place(*u, old)
    new = core.preview(*u)["confirmation_id"]
    with pytest.raises(core.Refused): core.place(*user(), new)
    assert core.place(*u, new)["status"] == "PLACED"
    with pytest.raises(core.Refused): core.place(*u, new)

def test_high_value_asks_twice():
    u = user(); core.set_item(*u, max(core.search(u[1]), key=lambda v: v["price"])["dish_id"], 20)
    cid = core.preview(*u)["confirmation_id"]
    with pytest.raises(core.Refused): core.place(*u, cid, True)
    assert core.place(*u, cid, True)["total"] > 2000
