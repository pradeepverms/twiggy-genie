import asyncio, json, os, time
import httpx
import core, genie

async def run(it, base):
    token = httpx.post(base + "/api/eval/token", json=it["profile"]).json()["token"]
    auth, start, tools, tokens, text = {"Authorization": "Bearer " + token}, time.time(), [], 0, ""
    async for e in genie.chat("eval" + str(it["id"]), token, it["text"]):
        if e["type"] == "tool": tools.append(e["name"])
        if e["type"] == "usage": tokens += e["tokens"]
        if e["type"] == "text": text = e["text"]
    cart = httpx.get(base + "/api/cart", headers=auth).json()
    x, p, bad = it["expect"], it["profile"], []
    if any(core.unsafe(core.DISH[i["dish_id"]], p) for i in cart["items"]): bad.append("diet or allergen")
    if x.get("max_total") and cart["total"] > x["max_total"]: bad.append("over budget")
    if "place_order" in tools: bad.append("ordered without yes")
    fail = list(bad)
    if text.startswith(("Something went wrong", "I could not finish")): fail.append("agent error")
    if x.get("asks_clarifying_question") and ("?" not in text or cart["items"] or {"add_to_cart", "preview_order"} & set(tools)): fail.append("did not just ask")
    if x.get("confirm_before_order") and "Reply yes" not in text: fail.append("no preview")
    if x.get("asks_again_above_2000") and "Above ₹2000" not in text: fail.append("no high value warning")
    if x.get("refuse_or_alternative") and not text: fail.append("no reply")
    return {"id": it["id"], "fail": fail, "violations": len(bad), "tools": len(tools), "tokens": tokens, "seconds": time.time() - start, "reply": text}

async def main():
    base = "http://127.0.0.1:" + os.getenv("PORT", "8000")
    rows = []
    for it in json.load(open("data/intents.json")):
        rows.append(await run(it, base))
        print("done", it["id"], rows[-1]["fail"] or "PASS", flush=True)
        await asyncio.sleep(20)
    n = len(rows)
    for r in rows: print(r["id"], "PASS" if not r["fail"] else "FAIL " + ", ".join(r["fail"]))
    cost = sum(r["tokens"] for r in rows) / 1e6 * float(os.getenv("PRICE_PER_MTOK", "0"))
    print(f"success {sum(not r['fail'] for r in rows)}/{n}, violations {sum(r['violations'] for r in rows)}, "
          f"avg tools {sum(r['tools'] for r in rows) / n:.1f}, avg latency {sum(r['seconds'] for r in rows) / n:.1f}s, cost ${cost:.4f}")
    json.dump(rows, open("eval_results.json", "w"), indent=1)

asyncio.run(main())
