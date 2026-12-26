# Additional workflows

## Incomplete inventory
Search applies the hard filters first. When a compound dish is unavailable the planner searches for overlapping terms. If a cuisine is unavailable it can offer other cuisines. These are labelled alternatives. Nothing is added until an explicit choice. A follow-up such as “add the first” keeps quantity and dietary, budget and ETA constraints. The user still reviews the real preview. Where even the cheapest compatible item costs too much, Genie reports the floor and asks before changing the cap.

## Group cart
Open Group → Start group, copy the expiring link and send it privately. Invited users sign in or register and accept explicitly. In each account add items to the personal cart, open Group and choose Share my cart. The group uses snapshots. Share again after edits. Remove contributions with Withdraw my dishes. The host can revoke or replace an invitation, remove members or close the group.

The group page refreshes every four seconds. Up to 12 accounts share one restaurant and city. Each contribution respects its owner's cap. All dishes must satisfy the combined diets and allergens. The host's budget caps the group total. The host reviews and confirms the shared cart. The final order belongs to the host. Personal carts remain available after checkout. Invitations expire after 30 minutes. Localhost links work on this machine only. Use a secured public hostname for remote access.

## Voice and comparison
Use Chrome or Edge on localhost or HTTPS. Click the microphone beside Send, allow microphone access, and wait for Listening. The first use downloads a roughly 40 MB English speech model. Speak normally. Interim words appear directly in the chat field. Click Stop or press Escape to finish, then edit and press Send or Enter. The microphone stops after 90 seconds or when the tab is hidden. No recording is uploaded. Only submitted text enters the chat service. Browser-side dictation needs no provider key. Listen is separate and uses Gemini for playback.

If blocked, use the site controls next to the address bar to allow Microphone, then reload. Check the operating system microphone settings. The recognizer is English-only and may mishear regional names, prices or allergens. Check the text before sending.

Compare by value streams a model ranking of suggestions. Only returned IDs from the actual candidate set are displayed, with prices and timings from the server. The main chat continues to show deterministic commerce facts and completed tool events. Open Results for aggregate metrics. No private conversations are exposed.

## Evaluation interpretation
The runner uses all supplied profiles and datasets. A request for suggestions can receive alternative offers. An ordering request can use a simulated follow-up user choice. The report lists these and retains the baseline in evaluations/baseline.json. A separately verified impossible budget is recorded as a refusal, outside the pass count. The local runner is not the competition evaluator.