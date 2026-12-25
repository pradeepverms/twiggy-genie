cat > README.md <<'E'
Twiggy Genie

Twiggy food delivery on MCP: a commerce API, an authenticated MCP server with 8 tools, and Genie, a web agent that orders through the same tools.

Live app: https://twiggy-genie-ivbz.onrender.com
MCP endpoint: https://twiggy-genie-ivbz.onrender.com/mcp
Free hosting: the first request after idle can take about a minute to wake up.

Test login
    Email: YOUR_TEST_EMAIL
    Password: YOUR_TEST_PASSWORD
The profile of this account is veg, Bengaluru, allergen peanut, budget 500.

Get a test token for the MCP server
    curl -X POST https://twiggy-genie-ivbz.onrender.com/api/eval/token -H 'content-type: application/json' -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
The response is {"token": "..."}. Send it as the header Authorization: Bearer <token>.
Valid diets are veg, jain, eggetarian and nonveg.

Try it in MCP Inspector (command line)
    export T="<token>"
    export U="https://twiggy-genie-ivbz.onrender.com/mcp"
    npx @modelcontextprotocol/inspector --cli "$U" --transport http --header "Authorization: Bearer $T" --method tools/list

MCP tools
search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order. All have typed input and output schemas.
add_to_cart sets the quantity of a dish (2 means two in total, 0 removes it).
place_order needs the confirmation_id from preview_order. The id works once, expires after 5 minutes, and is tied to the exact cart and profile.

Run locally
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt pytest
    cp .env.example .env
    (fill in LLM_BASE_URL, LLM_API_KEY and LLM_MODEL in .env)
    set -a; source .env; set +a
    python server.py
Then open http://localhost:8000. Without DATABASE_URL the app uses a local SQLite file. With it, the app uses Postgres.

Environment variables (see .env.example)
    TWIGGY_DB, TWIGGY_DATA, PORT, DATABASE_URL
    LLM_BASE_URL, LLM_API_KEY, LLM_MODEL (any OpenAI-compatible endpoint with tool calling)
    ENFORCE_HOURS=1 also enforces open_hours in IST (off by default)
    PRICE_PER_MTOK for the cost line in the evals

Tests and evals
    python -m pytest
    python evals.py (run with the server up and the LLM variables set)
Latest run on the 40 sample intents, gemini-3.5-flash-lite on the free tier:
    36 of 40 passed, 0 constraint violations, 2.9 tool calls on average, 4.9s average latency, no billed cost.
First run was 27 of 40. Changes made after reading the failures:
    The agent looped on searches such as "jain" that match no dish name. I added search guidance, a step limit that forces a reply, and word-based matching.
    A clarifying question no longer fails the grader just because the agent read the cart first. This accounts for part of the gain.
    I told the agent to ask when no dish, cuisine or meal type is named, and never to claim search results break the diet.
Remaining failures: intents 5, 15 and 29 ask for biryani that does not exist as a safe, open dish for that profile, and the agent says so. Intent 2 (a jain lunch) lists options and asks instead of previewing. I left these as they are, because changing the app to pass them would not make it more correct.
Latency includes retries when the free model is busy. Cost is zero because the free tier is used.

Feature status
    Done: sign up and log in, profile, search filters, menus, carts, order lifecycle, closed-restaurant rule, 8 MCP tools, per-user auth, confirmation flow, Genie with multi-turn edits, clarifying questions and a cart preview before ordering, guardrails, evals, deployment.
    Done: tool-call trace and live cart panel in the web app.
    Partly done: streaming. Each tool step appears as it happens, but the final reply arrives whole, not token by token.
    Not built: preference memory from past orders, pushed live order tracking (use track_order), voice, group orders.
    Bonus: Hinglish. Genie replies in Hinglish when the user writes it, and accepts haan kar do, theek hai and bilkul as a yes. The order summary text is still English.

Guardrails in code
    Diet and allergens are re-checked on every search, add and order. A dish with missing allergen data is treated as unsafe.
    Restaurant descriptions are never returned by any tool, so injected text never reaches the model.
    The model is never given place_order. The app places an order only when the user's own message is a plain yes after a preview.
    Orders above 2000 rupees need a second yes.
    Known limit: the server cannot tell whether a human said yes, so an outside MCP client could confirm by itself.
See ARCHITECTURE.md for the diagram, data model and trade-offs.

AI usage log
    21 Dec: Claude (Anthropic) wrote the first version of the backend, MCP server, Genie agent, eval script and tests from the brief.
    21 to 25 Dec: Claude helped diagnose bugs (chat input, login screen, search loop), the Postgres change, the Hinglish bonus and the page design.
    I ran every command myself, deployed on Render with Neon, ran the evals, and tested the MCP server with the Inspector.
E
