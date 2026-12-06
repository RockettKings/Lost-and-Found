const inboxLink = document.querySelector("[data-inbox-link]");
const unreadBadge = inboxLink?.querySelector("[data-unread-badge]");
const messageList = document.querySelector("[data-updates-url]");
const claimStatus = document.querySelector("[data-claim-status]");
const pollInterval = messageList ? 4000 : 15000;

function showUnreadCount(count) {
  unreadBadge.hidden = count === 0;
  unreadBadge.textContent = count > 99 ? "99+" : String(count);
  inboxLink.setAttribute("aria-label", count ? `Messages, ${count} unread ${count === 1 ? "message" : "messages"}` : "Messages");
}

async function refreshInbox() {
  if (!document.hidden) {
    try {
      const path = messageList?.dataset.updatesUrl || inboxLink.dataset.unreadUrl;
      const url = new URL(path, window.location.origin);
      if (messageList) {
        url.searchParams.set("after", messageList.dataset.cursor);
      }

      const response = await fetch(url, { cache: "no-store" });
      if (response.redirected || response.status === 403 || response.status === 404) {
        return;
      }
      if (response.ok) {
        const { html, cursor, unread, claim_status } = await response.json();
        if (html) {
          messageList.insertAdjacentHTML("beforeend", html);
          messageList.dataset.cursor = cursor;
        }
        if (claimStatus && claim_status && claimStatus.textContent !== claim_status) {
          claimStatus.textContent = claim_status;
          if (claim_status !== "Pending") {
            document.querySelector("[data-claim-review]")?.remove();
          }
        }
        showUnreadCount(unread);
      }
    } catch {
      // Retry after a transient connection failure.
    }
  }

  window.setTimeout(refreshInbox, pollInterval);
}

if (inboxLink) {
  window.setTimeout(refreshInbox, pollInterval);
}
