# FoundIt Final Sprint Requirement Artifacts: Claims Through Messages

Dec 6, 2026 · Jaycob Campos

These are the requirements for the Final Sprint, written with the Sprint 3 release on Sun Dec 6, 2026. The Final Sprint release is due 11:59 PM Sun Dec 13, 2026. The Final Sprint has 5 requirements worth 20 points.

During testing, the team found that having separate Claim and Message paths confused users: people didn't know whether to message the poster or claim the item, and claim updates landed in a different inbox from conversations. These five requirements make Messages the one place where people contact a poster, prove an item is theirs, and hear the decision. They build on the Dec 6 change that moved claim threads into Messages and added the unread badge (commit `412460d`).

The claim rules from Reqs 32 and 33 stay the same. Only found posts can be claimed, a user can't claim their own post, a user has at most one pending claim per item, an item has at most one approved claim, and only the poster decides. The data model gains one column. Each artifact gives the owner, the description, the acceptance criteria, and how we test it. Every test runs in pytest on the separate test database unless it says otherwise.

## Summary

| Req | Requirement | Owner | Pts |
| --- | --- | --- | --- |
| 47 | One contact button on a post | Jaycob | 2 |
| 48 | Automated first message, and a claim started from it | Jaycob | 5 |
| 49 | Claim decisions arrive as messages | Jaycob | 5 |
| 50 | Messages badge replaces the notification inbox | Jaycob | 3 |
| 51 | Automatic ownership questions by category | Jaycob | 5 |
| | **Total** | | **20** |

## Requirements

### Req 47: One contact button on a post

**Owner:** Jaycob Campos · **Points:** 2 · **Description:** A post shows one button for contacting the poster, worded for the kind of post, instead of separate Message and Claim buttons.

**Acceptance criteria**

- A signed-in user who didn't make the post sees one contact button, and it opens the message composer for that post.
- On an open found post the button reads "This is mine – message the finder."
- On a lost post the button reads "I found this – message the owner."
- On a resolved found post the button reads "Message the finder," because the post no longer takes claims.
- "Claim this item" and the note "The poster has not added ownership questions yet" are removed from the post page.
- The poster of a found post still sees "Ownership questions" on their own post, where they can add extra questions. They never have to (Req 51).
- The old claim form (`/posts/<id>/claims/new`) keeps working for existing links, but the app no longer links to it.

**How tested:** pytest loads an open found post, a resolved found post, and a lost post as a second user and checks the button text and link. It checks that the poster sees "Ownership questions" and no contact button, and that no page links to the old claim form.

### Req 48: Automated first message, and a claim started from it

**Owner:** Jaycob Campos · **Points:** 5 · **Description:** The first time a user contacts a poster about a post, the app adds an automated message that tells them what to say. On an open found post, that first message also starts their claim.

**Acceptance criteria**

- The composer shows the automated message above the text box before the user types, so they can answer it in their first message.
- On a found post, the automated message lists the category's questions (Req 51), then any extra questions the poster added, numbered, and asks the user to answer them.
- On a lost post, it asks the user to say where and when they found the item and how they'd like to return it.
- When the first message is sent, the automated message is saved before it in the same transaction, so the thread reads prompt, then answer. It is saved only once per user, post, and other user.
- Automated messages are stored in the messages table with `is_automated` set to true. A migration adds the column with a default of false, so existing messages are unchanged.
- Automated messages look different from people's messages: they're centered and labeled "Automated message."
- The sender of a first message doesn't get an unread notification for the automated prompt that comes with it.
- On an open found post, the first message also creates a pending claim, the same way the old claim form did. The poster gets the "New claim" marker in Messages. The claimant's answers are the messages themselves, so the claim stores no separate answer list.
- No claim is created when the user has a pending or approved claim on the item already, when the item is resolved or already has an approved claim, or when the post is a lost post.
- A banned user is refused the same as before. Nothing is saved, the automated message included.

**How tested:** pytest opens the composer for each post type and checks the prompt text. It sends a first message and checks the order of the two saved messages, the `is_automated` flags, the claim row, and that the sender has no new notification. It sends a second message and checks that no second prompt or claim is made. It checks the migration keeps existing messages.

### Req 49: Claim decisions arrive as messages

**Owner:** Jaycob Campos · **Points:** 5 · **Description:** The poster approves a claim or marks it not a match from inside the conversation, and the claimant hears the decision in the same thread.

**Acceptance criteria**

- In a conversation about their own found post that has a pending claim, the poster sees the claim card with **Approve** and **Not a match**. Not a match stores the existing `denied` status.
- Approving sends an automated message to the claimant: "Your claim was approved." The optional pickup note is sent after it as a normal message from the poster, as it is today.
- Not a match sends an automated message to the claimant: "The finder marked this claim as not a match."
- When a post closes automatically (Req 46), each pending claim gets the same not-a-match message.
- Each decision message gives the claimant one unread notification, so the Messages badge shows it.
- The claim card shows its ownership answers only for claims made through the old form, since claims started in Messages keep their answers in the thread.

**How tested:** pytest starts a claim through Messages, approves one and declines another as the poster, and checks the claim status, the automated messages, and the claimant's unread count. It runs the auto-close job and checks the message is sent.

### Req 50: Messages badge replaces the notification inbox

**Owner:** Jaycob Campos · **Points:** 3 · **Description:** The bell icon and the notification inbox page are removed. The unread badge on Messages is the only alert.

**Acceptance criteria**

- The top bar no longer shows the bell, and `/notifications/` no longer exists.
- Notifications are still stored for every message, and new claims are still stored for the poster, as Req 34 requires. Opening the conversation marks them read.
- The Messages badge counts unread message notifications and updates without a reload, as it does today.

**How tested:** pytest checks that the bell is gone and that `/notifications/` returns 404. The Req 34 storage tests still pass, and the badge count goes up for a new message and back to zero once the thread is opened.

### Req 51: Automatic ownership questions by category

**Owner:** Jaycob Campos · **Points:** 5 · **Description:** Every category has its own ownership questions, which are asked automatically, so the poster never has to write any. The poster can add up to three more if they know something only the owner would.

**Acceptance criteria**

- Each of the 31 categories, plus "other," has three default questions, stored in `app/claims/default_questions.py`. A category the app doesn't recognize uses the "other" questions.
- The questions were chosen as described in [Ownership Questions Review](ownership-questions.md): each one makes sense for the item, can be checked by the finder by looking at it, and doesn't give its answer away. The three that are hardest to fake or guess were kept. They ask about what the public post doesn't show, like names, engravings, contents, or a lock screen.
- The automated first message (Req 48) asks the category's questions first, then the poster's extras.
- The Ownership questions page lists the automatic questions and offers three optional extra questions. Saving it with every box blank is allowed and clears the extras.
- Extra questions lock once someone has contacted the poster about the item, as before.

**How tested:** pytest checks every category has exactly three questions, that the first message lists the category's questions before the poster's, and that the questions page shows the automatic questions and saves blank extras.

## What this changes in earlier requirements

- **Req 32** (ownership questions and claims): a claim can now start from the first message on a found post. Every category has automatic questions, and the poster's own questions are optional extras. The old form still works.
- **Req 33** (review claims): "Deny" is shown as "Not a match," and decisions are sent to the claimant as messages.
- **Req 34** (notification inbox): notifications are still stored, but the inbox page is replaced by the Messages badge.
- **Req 45** (claim flow tests): the end-to-end test now starts the claim from the contact button and the first message.
