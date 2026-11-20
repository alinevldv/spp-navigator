# Usability session: script and note sheet

A 30-minute session with one colleague at a time, to see where people hesitate. Two or three sessions
find most of the problems. Watching people work shows more than asking what they would like.

## Who

- People who would use the tool but have not seen it: ideally one from Regulatory Affairs, one from
  Supply Chain, one from Quality Assurance.
- You facilitate. If you can, a second person takes notes so you can watch.

## Before each session (10 minutes)

1. Open the web app in a **private browser window**, so the training tour appears as on a first visit.
2. Datasets → copy "Alpenrose Pharma (fictional)" as **"Usability test – <name>"** and select it. The
   participant can then change data freely; delete the copy afterwards.
3. Set the assessment date to **19.11.2026** (the date the Alpenrose answer key assumes).
4. Have this sheet open, and a timer.

## What to say at the start (2 minutes)

> "Thanks for helping. We're testing the tool, not you: if something is hard, that's the tool's fault and
> exactly what we want to find. Please think out loud: say what you're looking for, what you expect, and
> what surprises you. I won't help much, because I want to see where the tool doesn't. All data is
> invented. There's no right speed; stop whenever you want."

## Tasks (about 20 minutes)

Read each task aloud, as written. Don't name the screen or the button. Start the timer, then watch.
Help only after 3 minutes of being stuck, and note that you did.

| # | Task (read aloud) | Done when the participant… | Watch for |
| --- | --- | --- | --- |
| 1 | "You've just opened this tool for the first time. Have a look around, then tell me in one sentence what it's for." | takes or skips the tour and describes the purpose | Do they read the tour or skip it? Is the purpose clear afterwards? |
| 2 | "Amoxicillin capsules are classed HIGH. Find out why." | opens G01 and names the reasons (on the Union list; one active substance supplier and one plant; many shortage notifications) | Do they find the product page? Do they use the "i" icons? Do they understand "patient impact" and "supply risk"? |
| 3 | "The German authority has just asked for the plan for esomeprazole powder for injection. Can you send it today? If not, what's missing?" | finds that G04's export is blocked and that M-02 has no description | Which route do they take: Authority requests, Export, Checklist, My tasks? Do they understand the block message? |
| 4 | "Your active substance supplier in Zibo announces a six-month stop. Which products are affected, and which would run out?" | runs a what-if on S11 (perhaps after searching "Zibo") | Do they think of search (Ctrl+K)? Are the what-if results clear? |
| 5 | "Amoxiclav is now also sold in Germany in packs of 56 tablets (besides 28 and 98). Add that." | adds a pack-size row for P02, DE, 56, tablets in Company data | Can they find where data is entered? Are the form fields and their descriptions clear? |
| 6 | "Oops, that pack size was wrong. Take it back." | undoes the change from the change history, or deletes the row | Do they find Undo? Would they expect it somewhere else? |
| 7 | "You work in Supply Chain. What do you need to do this week?" | opens My tasks and picks the Supply Chain role | Is the list useful or overwhelming? Is the priority order sensible to them? |
| 8 *(if time)* | "What would happen to Amoxiclav's class if we stopped buying from the Zibo site?" | uses the constructor (or a what-if) on G02 without S11 | Do they understand "draft" and "apply"? |

After each task ask: **"On a scale from 1 (very hard) to 5 (very easy), how easy was that?"** and note it.

## Closing questions (5 minutes)

1. "What was the most confusing moment?"
2. "Which word or label didn't mean what you expected?"
3. "What would you need before you'd use this for a real plan?"
4. "Anything you expected to find and didn't?"

## Note sheet (one per participant)

Participant: ______________________ Role: ______________________ Date: __________

| Task | Done? (yes / with help / no) | Time | Ease 1–5 | Where they hesitated, what they said (quote) |
| --- | --- | --- | --- | --- |
| 1 Purpose | | | | |
| 2 Why HIGH | | | | |
| 3 Request for G04 | | | | |
| 4 Zibo stops | | | | |
| 5 Add a pack size | | | | |
| 6 Take it back | | | | |
| 7 My week | | | | |
| 8 Scenario | | | | |

Closing answers:

1. Most confusing:
2. Unclear words:
3. Needed before real use:
4. Missing:

## After the sessions: turning notes into changes

1. Write every problem on its own line: what happened, in which task, how many participants hit it.
2. Rate each one: **blocker** (could not finish), **slowdown** (finished with effort or help), **irritation**.
3. Fix blockers first, then problems that more than one person hit. One person's wish is a note, not
   yet a change.
4. Bring the list to Claude as a new plan step; it will propose changes and tests for each.
5. Delete the "Usability test" dataset copies (Datasets → Delete).
