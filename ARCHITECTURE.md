Twiggy Genie architecture
=========================

Live: https://twiggy-genie-ivbz.onrender.com

Diagram
-------

    Browser (static/index.html)            Any MCP client (Claude Desktop, Inspector)
        |  /api/chat (SSE), /api/cart               |  /mcp (Streamable HTTP, bearer token)
        v                                           v
    +-----------------------------------------------------------+
    | server.py  one process: REST API, MCP server, chat route  |
    |    |                                  ^                    |
    |    | genie.py (agent loop)            | tool calls         |
    |    +---- MCP client over HTTP --------+                    |
    |                                                            |
    | core.py  every rule: diet, allergens, hours, cart,         |
    |          confirmation, order lifecycle                     |
    +-----------------------------+------------------------------+
                                  |
                  db.py: Postgres (Neon) or SQLite locally
                  data/*.json: 120 restaurants, 3000 dishes, loaded at start

Genie calls the same MCP tools an outside client would, through the same /mcp endpoint and token, so there is one code path for rules.

Data model
----------

users(id, email, pw, profile)         profile is JSON: diet, allergens, city, budget, address, lat, lng
tokens(hash, user_id)                 only a SHA-256 of each token is stored
carts(user_id, dish_id, qty)          one cart per user, one restaurant at a time
confirms(id, user_id, cart_hash, expires, used, asked)
orders(id, user_id, items, total, created, cancelled)

Restaurants and dishes stay in the JSON files, which are read-only. The order status is computed from the time since the order was placed: 30 seconds per stage from PLACED to DELIVERED, so no background worker is needed.

Guardrails (all in core.py)
---------------------------

Diet and allergens: every search, add and order re-checks each dish against the profile. A dish with missing allergen data is treated as unsafe.
Closed restaurants: the is_open flag is checked at add, preview and place. Setting ENFORCE_HOURS=1 also checks open_hours in IST, including overnight hours. It is off by default so tests work at any time of day.
Confirmation: preview_order returns an id bound to the user and to a hash of the cart and profile. It expires after 5 minutes and works once. Changing the cart or profile invalidates it.
Above 2000 rupees: place_order refuses the first time and needs the user to confirm again.
Injection: restaurant descriptions are never returned by any tool. Dish and restaurant names are shortened and whitespace is cleaned.
Genie: the model is never given the place_order tool. The app calls it only when the user's own message is a plain yes after a preview.

Trade-offs
----------

One process: simple, and locks inside the process keep the confirmation check safe. It will not scale across several servers without database locks.
The server cannot tell whether a human said yes. An outside MCP client could confirm by itself. The preview id and the second confirmation above 2000 rupees make accidents unlikely, not impossible.
Order status by clock: no worker to run, but status is not event-driven, so live push (SSE) tracking is not built.
Free hosting: Render sleeps after idle time and Gemini's free tier has limits. A paid plan would remove both.
Travel time uses straight-line distance at 3 minutes per km, from the user's saved location or the city centre.
Search matches words in dish and restaurant names, so the agent asks or tries again when nothing matches.
