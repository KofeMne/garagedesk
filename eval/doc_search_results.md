# Document search evaluation

25 questions from `eval/doc_questions.json`, top 3 sections, minimum score 2.0.

| Metric | Value |
|---|---|
| hit@1 | 95% |
| hit@3 | 100% |
| MRR | 0.98 |
| Out-of-scope questions refused | 3/3 |

| Question | Expected | Found (best first) | Rank |
|---|---|---|---|
| What time do you open in the morning? | faq#opening-hours-and-location | faq#opening-hours-and-location | 1 |
| Are you open on Saturdays? | faq#opening-hours-and-location | faq#opening-hours-and-location | 1 |
| Where is the workshop? Is there parking? | faq#opening-hours-and-location | faq#opening-hours-and-location | 1 |
| Do I need to know which service I need before booking? | faq#booking | faq#booking, faq#on-the-day | 1 |
| Can I just turn up without a booking? | faq#booking | faq#booking | 1 |
| Can I wait in the shop while you fix the car? | faq#on-the-day | faq#on-the-day, faq#booking | 1 |
| Do you give me a replacement car? | faq#on-the-day | faq#on-the-day, cancellation#if-you-do-not-come, price_list#standard-services | 1 |
| Do you repair electric cars like a Tesla? | faq#cars | faq#cars, warranty#how-to-make-a-claim, warranty#what-is-covered | 1 |
| Can I bring parts I bought online? | faq#cars | faq#cars | 1 |
| How much does a timing belt replacement cost? | price_list#standard-services | price_list#standard-services, faq#on-the-day | 1 |
| What is included in the oil change? | price_list#standard-services | price_list#standard-services, cancellation#changing-the-time | 1 |
| What is your hourly rate for other work? | price_list#other-work | price_list#other-work | 1 |
| Is the diagnostics fee taken off the repair? | price_list#other-work | price_list#other-work, warranty#how-to-make-a-claim, warranty#what-is-covered | 1 |
| Can I pay by MB WAY or card? | price_list#payment | price_list#payment | 1 |
| Can I get an invoice with my NIF? | price_list#payment | price_list#payment | 1 |
| How long is the warranty on parts? | warranty#what-is-covered | warranty#what-is-covered, faq#cars | 1 |
| Is wear on brake pads covered by the guarantee? | warranty#what-is-not-covered | warranty#what-is-not-covered, price_list#standard-services, warranty#what-is-covered | 1 |
| The part you fitted broke, how do I make a claim? | warranty#how-to-make-a-claim | warranty#how-to-make-a-claim, price_list#standard-services | 1 |
| Is it free to cancel my booking? | cancellation#cancelling-a-booking | cancellation#cancelling-a-booking, cancellation#if-we-have-to-cancel, cancellation#if-you-do-not-come | 1 |
| How do I move my booking to another day? | cancellation#changing-the-time | faq#on-the-day, cancellation#changing-the-time, warranty#what-is-not-covered | 2 ✗ |
| What happens if I'm running late? | cancellation#if-you-do-not-come | cancellation#if-you-do-not-come | 1 |
| What if the workshop has to cancel my appointment? | cancellation#if-we-have-to-cancel | cancellation#if-we-have-to-cancel | 1 |
| Do you sell second-hand cars? | (none) | (nothing) | - |
| What is the weather tomorrow? | (none) | (nothing) | - |
| Can you recommend a good restaurant nearby? | (none) | (nothing) | - |
