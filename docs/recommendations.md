# How suggestions work

The official catalogue has no meal-time tags or dietary health advice. Breakfast, lunch, dinner, snack and quick choices are suggestions. A dish's name, restaurant, price, rating, preparation time, diet and allergen fields always come from verified catalogue rows.

## Ranking

The search tool evaluates eligible records in the delivery city before pagination. It enforces availability and the applicable diet, allergy, cart, budget, time, spice and search filters. Explicit sorts such as highest rated and cheapest bypass meal scoring and rotation. Ties for highest dish rating use price, ETA and then the original ID.

For general recommendations, the score combines dish and restaurant stars (80/20, scaled to five), with small penalties for price and ETA and a bounded bonus for noncancelled orders. Price, prep and ETA are scaled by the largest eligible value of each field. See [the scoring function](../app/recommendations.py) for weights.

- Breakfast favours short prep and lower spice. Without model preferences, South Indian and Healthy categories get priority.
- Lunch places more weight on price and estimated delivery time.
- Dinner increases the rating weight and favours menu variants marked Combo.
- Snacks favour Street Food and Desserts, lower price and shorter prep. Main meals give those categories lower priority.
- Tired or hurried requests increase the weight of delivery time. This makes no health claim.

For suggestions, Gemini or Groq can prefer up to twelve names from the official menu, grouped across parenthesized variants. The server discards unknown choices. Only eligible database rows can appear. The same scoring works without a provider.

## Variety and location

Results favour different dish families, restaurants and cuisines. The last five unexpired displays for the current account and thread inform rotation, capped at 100 IDs. A request for more options excludes those recent families and asks for clarification if exhausted. Limited matches and explicit top-rated requests can repeat.

Nearest restaurants use straight-line distance from saved coordinates or the labelled city centre. Best nearby restaurants rank by venue stars within the delivery city, then distance. Each shows its highest-rated eligible dish. Ambiguous restaurant references require clarification.

A request for advice leaves the cart alone. An explicit order request can prepare a cart for review. Placing the order still requires confirmation.
