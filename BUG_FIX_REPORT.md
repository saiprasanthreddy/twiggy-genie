# Defects reproduced and addressed

* A price filter prevented a second serving even with sufficient order budget. The menu now submits max_price separately from the order cap.
* The mobile account menu closed before dispatching Group. Its explicit action now changes the page.
* Matching a recommendation by its text lost the original ID. Recommendation replies carry the chosen ID. A comparative follow-up retains the immutable ordered snapshot.
* Unknown high ratings now trigger a five-star question, including hyphenated forms.
* A follow-up dropped an explicitly stated peanut restriction. Persist the exclusion in the thread and include it on subsequent searches and browse calls. Use Profile to enforce an allergy across all channels.
* A request for something cheaper swapped a ₹92 item for ₹138. Replacement now uses a strict per-unit ceiling and keeps the existing line if no eligible replacement exists.
* Totals, tracking, placement preview and quantity follow-ups were routed as searches. They now resolve to commerce actions before model planning.
* A signup test filled the old email field during a screen transition. Browser tests wait for the registration form first.
