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
add_to_cart sets the quantity; 0 removes the dish. Restaurants follow open_hours in IST, including overnight hours.
Restaurant descriptions are never sent to the model.

Status
Built: auth, commerce REST API, 8 MCP tools, guardrails, Genie web app, eval script.
Pending: eval results from a real model, deployment, ARCHITECTURE.md.
Limit: an outside MCP client can confirm by itself; Genie only places after the user's own yes.

AI usage log
21 Dec: Claude wrote the first version of the backend, MCP server, Genie, eval script and tests.
