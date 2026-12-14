# ============================================================================
# Prologue
# Name:          app/claims/default_questions.py
# Description:   Req 51: the ownership questions asked automatically for each
#                category, three per category, chosen as recorded in
#                documents/ownership-questions.md.
# Inputs:        default_questions_for(category): a category string.
#                questions_for(item): an Item with category and
#                ownership_questions.
# Outputs:       A list of question strings: the category's questions, then
#                any extra questions the poster added.
# Errors/notes:  An unknown category falls back to the 'other' questions
#                instead of raising.
# Collaborators: None
# Author:        Jaycob Campos
# Created:       2026-12-06
# Revised:       None
# ============================================================================
"""Req 51: ownership questions asked automatically, by category.

Each category keeps the three questions that scored highest on "can't be faked or
guessed" in documents/ownership-questions.md, in that order. The public post shows a
photo and a description, so these ask about what it doesn't show: names, engravings,
contents, lock screens, stamped marks. Every claimant sees them, so none gives its
answer away, and the finder can check each one by looking at the item. Posters can
add up to three of their own, but they never have to type any.
"""

from app.categories import OTHER_CATEGORY

DEFAULT_QUESTIONS = {
    "backpack": [
        "What's inside the main compartment?",
        "What's in the small front or side pockets?",
        "Is there a name, tag, or writing anywhere inside?",
    ],
    "binder": [
        "What name, if any, is written inside?",
        "What's in the front pocket or behind the first divider?",
        "What class is it for, and what's on the first page?",
    ],
    "bracelet": [
        "What's engraved on it, if anything?",
        "What's stamped on the clasp or inside, like a brand or a metal mark (925, 14K)?",
        "Is there any damage or a repair, and where?",
    ],
    "calculator": [
        "What's written or stuck on the back or inside the slide cover?",
        "If it's a graphing calculator, name a program or app you added to it.",
        "Is anything damaged or missing, like the battery cover or a key?",
    ],
    "charger": [
        "Is there anything on it that marks it as yours, like tape, a label, or initials?",
        "What's printed on the plug or brick, like the brand or wattage?",
        "Was it just the cable or the cable and the wall plug, and how long is the cable?",
    ],
    "earbuds": [
        "What name shows up when they connect to a phone (the Bluetooth name)?",
        "Is the case engraved or marked, and what does it say?",
        "Is anything missing or damaged, like one earbud or an ear tip?",
    ],
    "earrings": [
        "What's stamped on the post or the back, like 925 or 14K?",
        "What kind of backs do they have?",
        "Is a stone missing or is anything bent?",
    ],
    "eyeglasses": [
        "Were they in a case, and what does the case look like?",
        "Are they scratched, bent, or repaired anywhere, and where?",
        "What brand is printed inside the arm?",
    ],
    "flash_drive": [
        "Is there any writing, a label, or a sticker on it?",
        "What brand and storage size is printed on it?",
        "Does it have a cap, and is it on a keyring or lanyard?",
    ],
    "gloves": [
        "Is there a name tag, clip, or writing on them?",
        "What brand and size are on the tag inside?",
        "Are there any holes or worn spots, and where?",
    ],
    "hat": [
        "Is anything written inside it or on the tag?",
        "What size is it, or does it adjust with a strap or snap?",
        "Are there any stains or worn spots, and where?",
    ],
    "headphones": [
        "What name shows up when they connect to a phone (the Bluetooth name)?",
        "Were they in a case, and what else is in it?",
        "Is there any damage, tape, or a sticker on them, and where?",
    ],
    "jacket": [
        "What's in the pockets?",
        "Is there a name, tag, or writing inside?",
        "What brand and size are on the tag?",
    ],
    "keys": [
        "What do the keys open, like which car brand or building?",
        "Is anything written or stamped on the keys or tags?",
        "Is there an access card or fob, and what is it for?",
    ],
    "laptop": [
        "What name or account is shown on the login screen?",
        "What's the lock screen or login background?",
        "What's on the bottom of it or in its sleeve?",
    ],
    "locket": [
        "What's inside the locket?",
        "What's engraved on it, if anything?",
        "What's stamped on the clasp, like a metal mark?",
    ],
    "lunchbox": [
        "What food or drink was inside?",
        "What containers, utensils, or ice packs are in it?",
        "Is there a name or label on it?",
    ],
    "necklace": [
        "What's engraved on it, if anything?",
        "What's stamped on the clasp or tag, like 925 or 14K?",
        "Has the chain or clasp been repaired, or is anything damaged?",
    ],
    "notebook": [
        "What name, if any, is written in it?",
        "What's written on the first page?",
        "What were your most recent notes about?",
    ],
    "phone": [
        "What's the lock screen wallpaper?",
        "What name or emergency contact shows in the emergency info on the lock screen?",
        "Is anything tucked behind the case, like a card or photo?",
    ],
    "purse": [
        "What's inside it?",
        "Is there a name on anything inside, like a card or receipt?",
        "What's in the inside zip pocket?",
    ],
    "ring": [
        "What's engraved inside the band, if anything?",
        "What's stamped inside the band, like 925 or 14K?",
        "Are there any scratches, dents, or signs it was resized?",
    ],
    "scarf": [
        "What does the tag say?",
        "What material is it, like wool, cotton, or acrylic?",
        "Are there any stains, snags, or holes, and where?",
    ],
    "shoes": [
        "What size are they?",
        "Are there custom insoles, or writing inside?",
        "Where are they most worn or damaged?",
    ],
    "sunglasses": [
        "Were they in a case, and what does it look like?",
        "Are they polarized?",
        "What model or numbers are printed inside the arm?",
    ],
    "sweatshirt": [
        "What's in the pockets?",
        "Is there a name, tag, or writing inside?",
        "What brand and size are on the tag?",
    ],
    "textbook": [
        "What name, if any, is written inside the cover?",
        "Is anything tucked inside, like papers or a bookmark?",
        "Where are the highlights or notes, and what are they in (pen, pencil, highlighter)?",
    ],
    "umbrella": [
        "Is there a name or label on it?",
        "What brand is printed on the strap or tag?",
        "Is a rib bent or the fabric torn anywhere?",
    ],
    "wallet": [
        "What name is on the ID inside?",
        "What cards are inside, like which bank or a KU ID?",
        "What else is in it, like photos, receipts, or tickets?",
    ],
    "watch": [
        "What's engraved on the back, if anything?",
        "If it's a smartwatch, what watch face or name shows when it lights up?",
        "Are there any scratches or damage, and where?",
    ],
    "water_bottle": [
        "What was in it?",
        "Is there a name or writing on the bottom or under the lid?",
        "Is anything missing or broken, like the straw or a cap?",
    ],
    OTHER_CATEGORY: [
        "Describe something about it that only the owner would know, like a hidden mark or what's inside.",
        "Is there a name, label, or writing anywhere on it?",
        "Is there any damage or wear, and where?",
    ],
}


def default_questions_for(category):
    """The automatic questions for a category; unknown categories use the "other" set."""
    return DEFAULT_QUESTIONS.get((category or "").strip().lower(), DEFAULT_QUESTIONS[OTHER_CATEGORY])


def questions_for(item):
    """Everything a claimant is asked: the category's questions, then the poster's own."""
    return default_questions_for(item.category) + list(item.ownership_questions or [])
