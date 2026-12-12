# Demo Video Script & Checklist (Max 10 Minutes)

## Checklist
- [ ] Face visible on camera for the first 30 seconds introducing the project.
- [ ] All 3 tasks demonstrated live in the UI (`http://localhost:3000`).
- [ ] Show Tasks 2 and 3 calling Task 1 Knowledge Brain API.
- [ ] Show at least one failure/escalation case.
- [ ] Show `/evaluations` screen with measured results.

## Script Outline
1. **0:00 – 0:30 (Intro)**: Introduce yourself and the AI Tech Consultant platform (Knowledge Brain, Inbox Agent, Meeting-to-Scope).
2. **0:30 – 2:30 (Task 1: Knowledge Brain)**: Open `/knowledge`, ask *"How do I connect Stripe payment gateway?"*, show grounded answer + citations. Then ask *"What is the quantum teleportation protocol for Mars rovers?"* to demonstrate honest abstention + automatic human escalation. Resolve the escalation as an expert.
3. **2:30 – 5:00 (Task 2: Inbox Agent)**: Open `/inbox`, select a product how-to email, click **Classify & Draft Reply**, point out the Knowledge Brain citation panel, and approve/edit the draft. Show the **20-Approval Autonomy** panel and explain why high-risk intents (refunds/complaints) remain excluded.
4. **5:00 – 7:30 (Task 3: Meeting to Scope)**: Open `/meetings`, run the 5-agent pipeline on the Initial Discovery meeting, show Task 1 Feasibility results, SOW, deterministic hour estimates (with unconfigured rate safety), and approve the baseline. Then open the Follow-Up meeting to show `OUT_OF_SCOPE` and `REMOVED` change detection.
5. **7:30 – 9:00 (Evaluations & Audit)**: Open `/evaluations` and `/audit` to show measured pass rates, model comparisons, and traceable `model_runs`.
