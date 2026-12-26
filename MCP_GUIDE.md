# Connecting an assistant
Configure Streamable HTTP with the full URL http://127.0.0.1:8000/mcp or your HTTPS host plus /mcp. Send Authorization with Bearer and the JWT on every request. No additional evaluator password. tests/smoke.py is an executable official Python SDK example. Use a private test account because the script creates and cancels a simulated order.

| Tool | Arguments and behavior |
|---|---|
| search_restaurants | query for names, city, cuisine, restaurant_id, min_price, max_price, min_rating, min_spice, max_spice, open_only, sort by price, rating or eta, offset, limit. Results are dish rows with their restaurant |
| get_menu | restaurant_id like R001 and optional search filters |
| add_to_cart | dish_id like D0001, quantity from 1 to 50. operation add increments, set assigns, remove deletes, replace takes old dish_id and new replace_id, clear takes no dish |
| view_cart | {} for lines, checks, address, total and ETA |
| preview_order | {} for snapshot, confirmation_id, high_value and expires |
| place_order | confirmation_id after showing summary and getting consent. Set confirm_high_value true only after separate approval above ₹2,000 |
| track_order | order_id or {} for all owned orders |
| cancel_order | order_id before PREPARING |

Search, menu and edit accept diet, allergens, budget and max_minutes. Include explicit constraints on edits too. Profile restrictions cannot be weakened by arguments. Read structuredContent.ok, message and data. Invalid protocol parameters may return isError. Never retry a placement blindly. Inspect history first. A closed venue may be viewed by setting open_only false. An empty result can reflect profile restrictions.