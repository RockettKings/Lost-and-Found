# FoundIt Ownership Questions Review (Req 51)

Dec 6, 2026 · Jaycob Campos

Every found post asks automatic ownership questions based on its category (Req 51). This review records how we chose them. For each category we wrote four to six candidate questions, dropped the ones that fail a basic check, scored the rest on how hard they are to fake or guess, and kept the top three. The kept questions are in `app/claims/default_questions.py`, in the order shown here.

## How a question is checked

A question is dropped if it fails any of these:

- **It makes sense for the item.** The owner of that kind of item would know the answer.
- **The finder can check the answer** by looking at the item, without unlocking it, plugging it into their computer, or doing anything unsafe.
- **It doesn't give the answer away.** Every claimant sees the questions, so a question can't contain the detail it's checking.
- **It doesn't cause disputes or privacy problems.** For example, "How much cash was in it?" invites "there was more than that" arguments, so we don't ask it.

The questions that pass are scored on how hard they are to fake or guess:

| Score | Meaning |
| --- | --- |
| 5 | Only the owner could know it, and the finder can confirm it: a name, an engraving, what's inside, a lock screen. |
| 4 | Not visible on the post and hard to guess, but not unique: writing inside, a tag, a stamped mark. |
| 3 | Partly guessable or only roughly checkable: size, material, wear. |
| 2 | Usually visible in the post's photo or a common default. |
| 1 | Public on the post: color, brand logo, title, location. |

The public post shows a photo, a title, a description, a category, and a general location, so anything visible there scores 1 or 2.

## Results

**Kept** questions are in bold, in the order they are asked. "Dropped" gives the reason a question failed a check.

### Backpack
- **What's inside the main compartment? (5)**
- **What's in the small front or side pockets? (5)**
- **Is there a name, tag, or writing anywhere inside? (4)**
- Is there anything attached, like a keychain or patch? (2, usually in the photo)
- What brand is it? (1, logo is visible)

### Binder
- **What name, if any, is written inside? (5)**
- **What's in the front pocket or behind the first divider? (4)**
- **What class is it for, and what's on the first page? (4)**
- What color is it? (1)

### Bracelet
- **What's engraved on it, if anything? (5)**
- **What's stamped on the clasp or inside, like a brand or a metal mark (925, 14K)? (4)**
- **Is there any damage or a repair, and where? (3)**
- What is it made of? (2, mostly visible)
- How many charms does it have? (2, visible)

### Calculator
- **What's written or stuck on the back or inside the slide cover? (4)**
- **If it's a graphing calculator, name a program or app you added to it. (4)**
- **Is anything damaged or missing, like the battery cover or a key? (3)**
- What model is it? (1, printed on the front)

### Charger
- **Is there anything on it that marks it as yours, like tape, a label, or initials? (4)**
- **What's printed on the plug or brick, like the brand or wattage? (3)**
- **Was it just the cable or the cable and the wall plug, and how long is the cable? (3)**
- What device does it charge? (2, the connector is visible)

### Earbuds
- **What name shows up when they connect to a phone (the Bluetooth name)? (5)**
- **Is the case engraved or marked, and what does it say? (5)**
- **Is anything missing or damaged, like one earbud or an ear tip? (3)**
- What brand are they? (2, usually visible)

### Earrings
- **What's stamped on the post or the back, like 925 or 14K? (4)**
- **What kind of backs do they have? (3)**
- **Is a stone missing or is anything bent? (3)**
- What are they made of? (2)
- Where did you buy them? (dropped: the finder can't check it)

### Eyeglasses
- **Were they in a case, and what does the case look like? (4)**
- **Are they scratched, bent, or repaired anywhere, and where? (4)**
- **What brand is printed inside the arm? (3)**
- What's your prescription? (dropped: the finder can't check it)
- What color are the frames? (1)

### Flash drive
- **Is there any writing, a label, or a sticker on it? (4)**
- **What brand and storage size is printed on it? (3)**
- **Does it have a cap, and is it on a keyring or lanyard? (2)**
- Name a file on it. (dropped: the finder shouldn't plug a stranger's drive into their computer)

### Gloves
- **Is there a name tag, clip, or writing on them? (4)**
- **What brand and size are on the tag inside? (3)**
- **Are there any holes or worn spots, and where? (3)**
- What color are they? (1)

### Hat
- **Is anything written inside it or on the tag? (4)**
- **What size is it, or does it adjust with a strap or snap? (3)**
- **Are there any stains or worn spots, and where? (3)**
- What logo is on it? (1)

### Headphones
- **What name shows up when they connect to a phone (the Bluetooth name)? (5)**
- **Were they in a case, and what else is in it? (4)**
- **Is there any damage, tape, or a sticker on them, and where? (3)**
- What brand and model are they? (2, usually visible)

### Jacket
- **What's in the pockets? (5)**
- **Is there a name, tag, or writing inside? (4)**
- **What brand and size are on the tag? (3)**
- What color is it? (1)

### Keys
- **What do the keys open, like which car brand or building? (4)**
- **Is anything written or stamped on the keys or tags? (4)**
- **Is there an access card or fob, and what is it for? (4)**
- How many keys are on the ring? (2, the photo shows them)
- What's on the keychain? (2, visible)

### Laptop
- **What name or account is shown on the login screen? (5)**
- **What's the lock screen or login background? (5)**
- **What's on the bottom of it or in its sleeve? (4)**
- What stickers are on it? (1, visible)
- What brand and model is it? (2)

### Locket
- **What's inside the locket? (5)**
- **What's engraved on it, if anything? (5)**
- **What's stamped on the clasp, like a metal mark? (4)**
- What is it made of? (2)

### Lunchbox
- **What food or drink was inside? (5)**
- **What containers, utensils, or ice packs are in it? (4)**
- **Is there a name or label on it? (4)**
- What brand is it? (1)

### Necklace
- **What's engraved on it, if anything? (5)**
- **What's stamped on the clasp or tag, like 925 or 14K? (4)**
- **Has the chain or clasp been repaired, or is anything damaged? (3)**
- What pendant does it have? (1, visible)
- How long is the chain? (2)

### Notebook
- **What name, if any, is written in it? (5)**
- **What's written on the first page? (4)**
- **What were your most recent notes about? (4)**
- What's on the cover? (1)

### Phone
- **What's the lock screen wallpaper? (5)**
- **What name or emergency contact shows in the emergency info on the lock screen? (5)**
- **Is anything tucked behind the case, like a card or photo? (4)**
- What case is it in? (1, visible)
- What model is it? (2)

### Purse
- **What's inside it? (5)**
- **Is there a name on anything inside, like a card or receipt? (5)**
- **What's in the inside zip pocket? (5)**
- What brand is it? (1)
- Is the strap damaged? (2, often visible)

### Ring
- **What's engraved inside the band, if anything? (5)**
- **What's stamped inside the band, like 925 or 14K? (4)**
- **Are there any scratches, dents, or signs it was resized? (3)**
- What size is it? (dropped: the finder can't measure it)
- What stone is in it? (1, visible)

### Scarf
- **What does the tag say? (3)**
- **What material is it, like wool, cotton, or acrylic? (3)**
- **Are there any stains, snags, or holes, and where? (3)**
- What color or pattern is it? (1)

### Shoes
- **What size are they? (4)**
- **Are there custom insoles, or writing inside? (4)**
- **Where are they most worn or damaged? (3)**
- What brand are they? (1)

### Sunglasses
- **Were they in a case, and what does it look like? (4)**
- **Are they polarized? (3)**
- **What model or numbers are printed inside the arm? (3)**
- What brand are they? (2, logo on the arm)

### Sweatshirt
- **What's in the pockets? (5)**
- **Is there a name, tag, or writing inside? (4)**
- **What brand and size are on the tag? (3)**
- What design is on it? (1)

### Textbook
- **What name, if any, is written inside the cover? (5)**
- **Is anything tucked inside, like papers or a bookmark? (5)**
- **Where are the highlights or notes, and what are they in (pen, pencil, highlighter)? (4)**
- What's the title or edition? (1, visible)

### Umbrella
- **Is there a name or label on it? (4)**
- **What brand is printed on the strap or tag? (3)**
- **Is a rib bent or the fabric torn anywhere? (3)**
- What does the handle look like? (1)

### Wallet
- **What name is on the ID inside? (5)**
- **What cards are inside, like which bank or a KU ID? (5)**
- **What else is in it, like photos, receipts, or tickets? (5)**
- How much cash was in it? (dropped: invites disputes over missing money)
- What brand is it? (1)

### Watch
- **What's engraved on the back, if anything? (5)**
- **If it's a smartwatch, what watch face or name shows when it lights up? (5)**
- **Are there any scratches or damage, and where? (3)**
- What band does it have? (1, visible)

### Water bottle
- **What was in it? (4)**
- **Is there a name or writing on the bottom or under the lid? (4)**
- **Is anything missing or broken, like the straw or a cap? (2)**
- What brand and size is it? (2)
- What stickers are on it? (1, visible)

### Other
- **Describe something about it that only the owner would know, like a hidden mark or what's inside. (4)**
- **Is there a name, label, or writing anywhere on it? (4)**
- **Is there any damage or wear, and where? (3)**
- What brand is it? (2)

## Weak categories

Some items have little that can't be seen or guessed. For these, all three kept questions score 3 or below, or the third does: **earrings, gloves, scarf, umbrella, water bottle, flash drive, and charger.** For these, the poster should add an extra question on the Ownership questions page if they notice anything distinctive, and should ask follow-up questions in the conversation before handing the item over.

## Categories

We kept the 31 model categories plus "other" and didn't add new ones. A new category would be one the image model can never guess, so the category guess and search by photo would never pick it. Items outside the list use the "other" questions.
