# ============================================================================
# Prologue
# Name:          app/categories.py
# Description:   The fixed list of item categories (Req 5a). The image model
#                predicts one of these, and Req 11 checks a submitted category
#                against it, so the poster's choice and the model's guess
#                share one vocabulary.
# Inputs:        None. Imported by app/model.py, the post routes and the post
#                form.
# Outputs:       CATEGORIES (31 trained labels), OTHER_CATEGORY, and
#                POST_CATEGORIES (the trained labels plus 'other').
# Errors/notes:  None raised here. Callers reject a category that is not in
#                POST_CATEGORIES.
# Collaborators: Jonathan Kazmaier (added the 'other' choice for the category
#                dropdown); Claude Opus 5 (AI assistant; co-author on commit
#                f60b66c)
# Author:        Jaycob Campos
# Created:       2026-11-17
# Revised:       2026-11-20 Jaycob Campos: labels lined up with the model's
#                class order (Req 5c-5f)
#                2026-12-05 Jonathan Kazmaier: added OTHER_CATEGORY and
#                POST_CATEGORIES
# ============================================================================
"""Requirement 5a: the labeled categories the image model is trained on.

These are the folder names under documents/dataset, so predict() returns one of
these exact strings. Requirement 11 checks a submitted category against this
set, which keeps the poster's choice and the model's guess on one vocabulary.
"""

CATEGORIES = {
    "backpack",
    "binder",
    "bracelet",
    "calculator",
    "charger",
    "earbuds",
    "earrings",
    "eyeglasses",
    "flash_drive",
    "gloves",
    "hat",
    "headphones",
    "jacket",
    "keys",
    "laptop",
    "locket",
    "lunchbox",
    "necklace",
    "notebook",
    "phone",
    "purse",
    "ring",
    "scarf",
    "shoes",
    "sunglasses",
    "sweatshirt",
    "textbook",
    "umbrella",
    "wallet",
    "watch",
    "water_bottle",
}

# Posters may pick "other" for items outside the trained labels. It is kept out
# of CATEGORIES because the model's label list is built from that set.
OTHER_CATEGORY = "other"
POST_CATEGORIES = CATEGORIES | {OTHER_CATEGORY}
