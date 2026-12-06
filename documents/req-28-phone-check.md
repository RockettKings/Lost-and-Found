# Req 28d: Phone-Width Check

Dec 5, 2026 · Jonathan Kazmaier

This is the phone-width check for [Req 28](sprint-3-requirements.md#req-28-phone-friendly-pages). Req 28 left two choices to Jonathan before 28d: which pages count as main pages, and the phone width we check. Both are set below, and every main page passed.

## Decisions

- **Width:** 375 CSS pixels, the width of the iPhone SE and iPhone 13 mini. These are the narrowest phones in common use, so a page that fits at 375 also fits wider phones.
- **Main pages:** every page a student or admin reaches from the navigation during normal use. That is 13 pages, listed in the results table.

## How we checked

We ran the local site in the browser's device mode at 375 by 812 pixels. Then we opened each main page and compared the page's scroll width to the screen width. A page passes when the two match, so nothing scrolls sideways. Each page was checked with a normal account. The pages that show the bottom navigation were checked again with an admin account, since admins get a sixth Reports tab and a longer username in the header. The screenshots are in [req-28-phone-check](req-28-phone-check/).

## Results

| # | Page | Path | Result | Screenshot |
| --- | --- | --- | --- | --- |
| 1 | Log in | `/auth/login` | Pass | [01-login.png](req-28-phone-check/01-login.png) |
| 2 | Sign up | `/auth/register` | Pass | [02-sign-up.png](req-28-phone-check/02-sign-up.png) |
| 3 | Home feed and search | `/` | Pass | [03-home.png](req-28-phone-check/03-home.png) |
| 4 | Post details | `/posts/<id>` | Pass | [04-post-detail.png](req-28-phone-check/04-post-detail.png) |
| 5 | New or edit post | `/posts/new`, `/posts/<id>/edit` | Pass | [05-new-post.png](req-28-phone-check/05-new-post.png) |
| 6 | Messages inbox | `/messages/` | Pass | [06-messages.png](req-28-phone-check/06-messages.png) |
| 7 | Conversation | `/messages/<id>` | Pass | [07-conversation.png](req-28-phone-check/07-conversation.png) |
| 8 | My claims | `/claims/mine` | Pass | [08-my-claims.png](req-28-phone-check/08-my-claims.png) |
| 9 | Review claims on a post | `/posts/<id>/claims` | Pass | [09-review-claims.png](req-28-phone-check/09-review-claims.png) |
| 10 | Submit a claim | `/posts/<id>/claims/new` | Pass | [10-submit-claim.png](req-28-phone-check/10-submit-claim.png) |
| 11 | Profile | `/profiles/<id>` | Pass | [11-profile.png](req-28-phone-check/11-profile.png) |
| 12 | Notifications | `/notifications/` | Pass | [12-notifications.png](req-28-phone-check/12-notifications.png) |
| 13 | Admin report review | `/admin/reports/` | Pass | [13-admin-reports.png](req-28-phone-check/13-admin-reports.png) |

## Fixes made during the check

- The header's Log out button wrapped onto two lines at 375. It now stays on one line.
- A long username in the header pushed the page 11 pixels wider than the screen. The username now shortens with an ellipsis instead.

## Acceptance criteria

- **28a:** the shared layout in `base.html` is responsive and keeps the viewport tag.
- **28b:** on every screen size, the main navigation is a bottom tab bar: Home, Messages, Post, Claims, and Profile, plus Reports for admins. Notifications are under the bell in the header.
- **28c:** forms and post cards fit the screen width on every page above.
- **28d:** this check.
