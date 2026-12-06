# ResolveAI · Three-minute demo script

Record from the [isolated synthetic workspace](UI_GUIDE.md#start-an-isolated-demo). Use the [shot list](DEMO_SHOT_LIST.md) for visible actions and timing. The screen and cue times include pauses for interaction.

## 0:00–0:20 · Overview

“Support teams have to make fast decisions and explain where their answers come from. ResolveAI brings the ticket, the policy and the review together. This is Demo Mode. The tickets and policies are fictional, and the app is running locally.”

## 0:20–1:24 · Incorrect product and refund

“A customer received the wrong product and asks about the return window. I create the ticket and run the local rule-based analysis. I choose Semantic Search. MiniLM turns the inquiry into a vector on this computer, and ChromaDB finds the return policy. The local Demo template uses that result to draft a reply.”

“Here is the original policy. It says the return window is 30 calendar days from delivery for stock physical products, with these conditions. I can check the details before I approve. I’ll save a small wording edit, submit for review and confirm the sources. The ticket history records the edit and the approval.”

## 1:24–2:05 · Suspected account compromise

“Here the customer reports activity they did not authorize. The security check recommends immediate specialist review independently of the ticket label. The draft cites the Account Security Policy. I can confirm the sources, but the approve button stays disabled. I must also acknowledge the specialist escalation. The app records that decision.”

## 2:05–2:34 · Insufficient evidence

“Now the customer asks about pet insurance. Search finds one candidate, but the policy library does not support an answer. The draft asks for clarification, shows no citation and cannot be sent for review.”

## 2:34–3:00 · Results and limits

“On 30 synthetic tickets, the live model caught all six critical cases. Our rules caught four. The hosted drafting workflows with policy search rejected eleven outputs at the citation check. The demo you saw uses the local template. Independent human grading is still pending.”

Use the [visual walkthrough](VISUAL_WALKTHROUGH.md) if a video is unavailable. All three flows were rehearsed in the browser. [Evaluation details](RELEASE_EVALUATION.md)
