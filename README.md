Twiggy Genie

Run
    pip install -r requirements.txt pytest
    export LLM_BASE_URL=... LLM_API_KEY=... LLM_MODEL=...
    python server.py
    python -m pytest
    python evals.py   (in a second terminal, with the same variables)

Web app: http://localhost:8000
MCP: http://localhost:8000/mcp (Streamable HTTP, Authorization: Bearer <token>)

Test token
    curl -X POST localhost:8000/api/eval/token -H 'content-type: application/json' -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

Behaviour
add_to_cart sets the quantity; 0 removes the dish. Restaurants follow the is_open flag. Set ENFORCE_HOURS=1 to also enforce open_hours in IST.
Restaurant descriptions are never sent to the model.

Status
Built: auth, commerce REST API, 8 MCP tools, guardrails, Genie web app, eval script.
Pending: deployment, ARCHITECTURE.md.
Limit: an outside MCP client can confirm by itself; Genie only places after the user's own yes.

AI usage log
21 Dec: Claude wrote the first version of the backend, MCP server, Genie, eval script and tests.
21 Dec: Claude diagnosed the eval failures and wrote the fixes.

Eval results (40 intents, gemini-3.5-flash-lite, free tier)
First run: 27/40, 0 violations, 4.6 tool calls, 11.9s average.
After changes: 35/40, 0 violations, 2.7 tool calls, 10.4s average. Cost: nothing billed.
Change to the agent: it looped on searches such as "jain" that match no dish name. Added search guidance, a step limit that forces a reply, and word-based matching.
Change to the grader: a clarifying question no longer fails just because the agent read the cart or searched first. This accounts for part of the gain.

MCP check: tools/list on the live server returns the 8 tools with input and output schemas. place_order with an unknown confirmation_id returns "Invalid or expired confirmation_id".

Latest eval: 36/40, 0 violations, 2.9 tool calls, 4.9s average latency (gemini-3.5-flash-lite, free tier).
Remaining failures: intents 5, 15 and 29 ask for biryani that does not exist as a safe, open dish for that profile, and the agent says so. Intent 2 (jain lunch) lists options and asks instead of previewing.
I left these failures as they are, because changing the app to pass them would not make it more correct.
Instruction changes after reviewing evals: ask when no dish, cuisine or meal type is named, and never claim search results break the diet.
Bonus: Hinglish. Genie replies in Hinglish when the user writes it, and accepts haan kar do, theek hai and bilkul as a yes. The order summary text is still English.

Latest eval: 36/40, 0 violations, 2.9 tool calls, 4.9s average latency (gemini-3.5-flash-lite, free tier).
Remaining failures: intents 5, 15 and 29 ask for biryani that does not exist as a safe, open dish for that profile, and the agent says so. Intent 2 (jain lunch) lists options and asks instead of previewing.
I left these failures as they are, because changing the app to pass them would not make it more correct.
Instruction changes after reviewing evals: ask when no dish, cuisine or meal type is named, and never claim search results break the diet.
Bonus: Hinglish. Genie replies in Hinglish when the user writes it, and accepts haan kar do, theek hai and bilkul as a yes. The order summary text is still English.
