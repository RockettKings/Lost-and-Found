"use strict";

const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || "";

async function apiRequest(url, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.method && !["GET", "HEAD"].includes(options.method.toUpperCase())) {
    headers.set("X-CSRFToken", csrfToken);
  }

  const response = await fetch(url, {
    credentials: "same-origin",
    ...options,
    headers
  });

  if (response.status === 204) {
    return { response, data: null };
  }

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : { error: response.status >= 500
      ? "The server couldn't finish the request. Please try again in a moment."
      : "The request could not be completed." };

  if (!response.ok) {
    const error = new Error(data.error || "The request could not be completed.");
    error.status = response.status;
    error.data = data;
    throw error;
  }
  return { response, data };
}

function statusTag(post) {
  if (post.auto_closed) {
    return '<span class="tag resolved" title="Closed automatically 60 days after it was posted">Closed (60+ days)</span>';
  }
  return `<span class="tag ${post.resolved ? "resolved" : "open"}">${post.resolved ? "Resolved" : "Open"}</span>`;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[character]);
}

function setStatus(element, message, isError = false) {
  if (!element) return;
  element.textContent = message || "";
  element.classList.toggle("error", Boolean(isError));
}

function renderFieldErrors(form, errors = {}) {
  form.querySelectorAll("[data-error-for]").forEach((element) => {
    element.textContent = "";
  });
  Object.entries(errors).forEach(([field, message]) => {
    const target = form.querySelector(`[data-error-for="${CSS.escape(field)}"]`);
    if (target) target.textContent = message;
  });
}

function postCard(post) {
  const photo = post.photo_url
    ? `<img class="post-photo-thumb" src="${escapeHtml(post.photo_url)}" alt="Photo of ${escapeHtml(post.title)}">`
    : "";
  return `
    <li class="card post-card">
      <div class="post-card-head">
        <a class="post-title" href="/posts/${post.id}">${escapeHtml(post.title)}</a>
        <div class="tags">
          <span class="tag ${post.listing_type}">${post.listing_type === "lost" ? "Lost" : "Found"}</span>
          ${statusTag(post)}
        </div>
      </div>
      <div class="meta">${escapeHtml(post.category)} · ${escapeHtml(post.date_reported)}</div>
      ${photo}
    </li>`;
}

function renderPostPagination(pager, pagination, params) {
  if (!pager) return;
  pager.replaceChildren();
  if (!pagination || pagination.pages <= 1) return;

  function addPageLink(page, label) {
    const pageParams = new URLSearchParams(params);
    pageParams.set("page", String(page));

    const link = document.createElement("a");
    link.className = "button secondary";
    link.href = `${window.location.pathname}?${pageParams.toString()}`;
    link.textContent = label;

    pager.append(link);
  }

  if (pagination.has_prev) {
    addPageLink(pagination.page - 1, "Previous");
  }

  const pageLabel = document.createElement("span");
  pageLabel.className = "muted";
  pageLabel.textContent = `Page ${pagination.page} of ${pagination.pages}`;

  pager.append(pageLabel);

  if (pagination.has_next) {
    addPageLink(pagination.page + 1, "Next");
  }
}

async function loadPostList(params = new URLSearchParams()) {
  const list = document.querySelector("#post-list");
  const status = document.querySelector("#post-list-status");
  const pager = document.querySelector("#post-list-pagination");
  if (!list) return;

  setStatus(status, "Loading posts…");
  list.replaceChildren();

  try {
    const query = params.toString();
    const { data } = await apiRequest(`/api/posts/${query ? `?${query}` : ""}`);
    const posts = data.posts || [];
    const pagination = data.pagination;
    renderPostPagination(pager, pagination, params);  // display pagination controls
    if (!posts.length) {
      setStatus(status, "No matching posts.");
      return;
    }
    list.innerHTML = posts.map(postCard).join("");
    setStatus(status, `${pagination.total} post(s) found.`);
  } catch (error) {
    if (pager) pager.replaceChildren();
    setStatus(status, error.message, true);
  }
}

function setupSearch() {
  const form = document.querySelector("#post-search-form");
  if (!form) return;

  const paramsFromForm = () => {
    const params = new URLSearchParams();
    for (const [key, value] of new FormData(form).entries()) {
      if (String(value).trim()) params.set(key, String(value).trim());
    }
    return params;
  };

  const initial = new URLSearchParams(window.location.search);
  for (const [key, value] of initial.entries()) {
    const field = form.elements.namedItem(key);
    if (field) field.value = value;
  }
  if (!form.elements.namedItem("sort").value) form.elements.namedItem("sort").value = "newest";

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const params = paramsFromForm();
    const query = params.toString();
    history.pushState({}, "", `${window.location.pathname}${query ? `?${query}` : ""}`);
    loadPostList(params);
  });

  form.addEventListener("reset", () => {
    // Reset events fire before controls return to their defaults.
    window.setTimeout(() => {
      const sort = form.elements.namedItem("sort");
      if (sort) sort.value = "newest";
      history.pushState({}, "", window.location.pathname);
      loadPostList();
    }, 0);
  });

  window.addEventListener("popstate", () => {
    const params = new URLSearchParams(window.location.search);
    for (const field of form.elements) {
      if (field.name && params.has(field.name)) field.value = params.get(field.name);
      else if (field.name === "sort") field.value = "newest";
      else if (field.name) field.value = "";
    }
    loadPostList(params);
  });

  loadPostList(initial);
}

function populateForm(form, post) {
  for (const field of ["title", "description", "category", "listing_type",
    "general_location", "date_reported"]) {
    const input = form.elements.namedItem(field);
    if (input) input.value = post[field] ?? "";
  }

  if (post.photo_url) {
    const area = form.querySelector("#current-photo-area");
    area.innerHTML = `<img class="post-photo-thumb" src="${escapeHtml(post.photo_url)}" alt="Current post photo">`;
    form.querySelector("#remove-photo-label").hidden = false;
    setupRemovePhoto(form);
  }
}

// The server refuses "remove" and "replace" together, so ticking "Remove current
// photo" clears and disables the file picker, and fades the preview to show it.
function setupRemovePhoto(form) {
  const removeBox = form.querySelector("#remove_photo");
  const photoInput = form.querySelector("#photo");
  const preview = form.querySelector("#current-photo-area img");
  if (!removeBox || !photoInput) return;

  removeBox.addEventListener("change", () => {
    if (removeBox.checked) photoInput.value = "";
    photoInput.disabled = removeBox.checked;
    if (preview) preview.style.opacity = removeBox.checked ? "0.35" : "";
  });
}

async function resizePostPhoto(file) {
  const maxEdge = 1600;
  const maxBytes = 10 * 1024 * 1024;
  if (!file || file.type !== "image/jpeg" || !file.size || file.size > maxBytes) return file;

  let bitmap;
  try {
    bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
    const edge = Math.max(bitmap.width, bitmap.height);
    if (edge <= maxEdge) return file;

    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(bitmap.width * maxEdge / edge));
    canvas.height = Math.max(1, Math.round(bitmap.height * maxEdge / edge));
    const context = canvas.getContext("2d");
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const resized = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
    if (resized && resized.type === "image/jpeg" && resized.size < file.size) {
      return resized;
    }
  } catch {
    // Keep the original for browsers that cannot resize this image.
  } finally {
    bitmap?.close();
  }
  return file;
}

async function setupPostForm() {
  const form = document.querySelector("#post-form");
  if (!form) return;

  const status = form.querySelector("#post-form-status");
  const mode = form.dataset.mode;
  const postId = form.dataset.postId;
  const dateInput = form.elements.namedItem("date_reported");

  if (mode === "create" && dateInput) {
    const today = new Date();
    const localDate = new Date(today.getTime() - today.getTimezoneOffset() * 60000)
      .toISOString().slice(0, 10);
    dateInput.value = localDate;
  }

  if (mode === "edit") {
    try {
      setStatus(status, "Loading post…");
      const { data } = await apiRequest(`/api/posts/${postId}`);
      populateForm(form, data.post);
      setStatus(status, "");
    } catch (error) {
      setStatus(status, error.message, true);
      form.querySelector('button[type="submit"]').disabled = true;
      return;
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const submitButton = form.querySelector('button[type="submit"]');
    if (submitButton.disabled) return;
    submitButton.disabled = true;
    renderFieldErrors(form);
    setStatus(status, mode === "create" ? "Creating post…" : "Saving changes…");

    const formData = new FormData(form);
    if (mode === "edit") {
      formData.delete("remove_photo");
      if (form.querySelector("#remove_photo")?.checked) {
        formData.set("remove_photo", "true");
      }
    }

    try {
      const photo = formData.get("photo");
      const resized = await resizePostPhoto(photo);
      if (resized !== photo) formData.set("photo", resized, photo.name);

      const url = mode === "create" ? "/api/posts/" : `/api/posts/${postId}`;
      const method = mode === "create" ? "POST" : "PATCH";
      const { data } = await apiRequest(url, { method, body: formData });
      window.location.href = `/posts/${data.post.id}`;
    } catch (error) {
      const errors = error.data?.errors || {};
      renderFieldErrors(form, errors);
      const general = error.data?.error || errors.body || "Please correct the highlighted fields.";
      setStatus(status, general, true);
      submitButton.disabled = false;
    }
  });
}

function detailMarkup(post) {
  const photo = post.photo_url
    ? `<img class="post-detail-photo" src="${escapeHtml(post.photo_url)}" alt="Photo of ${escapeHtml(post.title)}">`
    : "";
  const ownerButtons = post.is_owner ? `
    <a class="button secondary" href="/posts/${post.id}/edit">Edit</a>
    ${
      post.resolved
        ? (!post.auto_closed
            ? '<button class="button secondary" type="button" id="reopen-post">Reopen post</button>'
            : "")
        : '<button class="button" type="button" id="resolve-post">Mark resolved</button>'
    }` : "";
  const deleteLabel = post.is_owner ? "Delete post" : "Delete post (admin)";
  const deleteButton = post.can_delete
    ? `<button class="button danger" type="button" id="delete-post">${deleteLabel}</button>`
    : "";
  const ownerActions = ownerButtons || deleteButton ? `
    <div class="actions">${ownerButtons}
      ${deleteButton}
    </div>` : "";

  return `
    <article class="card">
      <h1>${escapeHtml(post.title)}</h1>
      <div class="tags">
        <span class="tag ${post.listing_type}">${post.listing_type === "lost" ? "Lost" : "Found"}</span>
        ${statusTag(post)}
      </div>
      <dl class="details">
        <dt>Category</dt><dd>${escapeHtml(post.category)}</dd>
        <dt>Date reported</dt><dd>${escapeHtml(post.date_reported)}</dd>
        <dt>Location</dt><dd>${escapeHtml(post.general_location)}</dd>
        <dt>Posted by</dt><dd><a href="/profiles/${Number(post.user_id)}">@${escapeHtml(post.author)}</a></dd>
      </dl>
      <p class="description">${escapeHtml(post.description)}</p>
      ${photo}
      ${ownerActions}
      <p id="detail-status" class="status-message" role="status" aria-live="polite"></p>
    </article>`;
}

async function setupPostDetail() {
  const container = document.querySelector("#post-detail");
  if (!container) return;

  const postId = container.dataset.postId;
  try {
    const { data } = await apiRequest(`/api/posts/${postId}`);
    const post = data.post;
    container.innerHTML = detailMarkup(post);

    const status = container.querySelector("#detail-status");
    const resolveButton = container.querySelector("#resolve-post");
    const deleteButton = container.querySelector("#delete-post");

    resolveButton?.addEventListener("click", async () => {
      resolveButton.disabled = true;
      try {
        await apiRequest(`/api/posts/${postId}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ resolved: true })
        });
        window.location.reload();
      } catch (error) {
        setStatus(status, error.message, true);
        resolveButton.disabled = false;
      }
    });

    const reopenButton = container.querySelector("#reopen-post");

    reopenButton?.addEventListener("click", async () => {
      reopenButton.disabled = true;
      try {
        await apiRequest(`/api/posts/${postId}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ resolved: false })
        });
        window.location.reload();
      } catch (error) {
        setStatus(status, error.message, true);
        reopenButton.disabled = false;
      }
    });

    deleteButton?.addEventListener("click", async () => {
      if (!window.confirm("Delete this post permanently?")) return;
      deleteButton.disabled = true;
      try {
        await apiRequest(`/api/posts/${postId}`, { method: "DELETE" });
        window.location.href = "/";
      } catch (error) {
        setStatus(status, error.message, true);
        deleteButton.disabled = false;
      }
    });
  } catch (error) {
    setStatus(container.querySelector(".status-message"), error.message, true);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  setupSearch();
  setupPostForm();
  setupPostDetail();
});

// Req 5f (Jaycob): when a photo is chosen, ask the model for a category and
// prefill the field if it is confident enough. Appended below Khang's code;
// nothing above this line is changed. A second DOMContentLoaded listener is
// fine - they both run.
//
// The guess never blocks posting: a low-confidence guess, a model failure or a
// slow response all leave the field exactly as the poster left it, and the
// field stays editable throughout (Req 11).
async function setupCategoryGuess() {
  const form = document.querySelector("#post-form");
  const photoInput = form?.querySelector("#photo");
  const categoryInput = form?.querySelector("#category");
  if (!form || !photoInput || !categoryInput) return;

  const status = form.querySelector("#post-form-status");

  photoInput.addEventListener("change", async () => {
    const file = photoInput.files?.[0];
    if (!file) return;

    // Never overwrite a category the poster already selected.
    if (categoryInput.value.trim()) return;

    const body = new FormData();
    body.append("photo", file);

    setStatus(status, "Looking at the photo…");
    try {
      const { data } = await apiRequest("/api/posts/category-guess", { method: "POST", body });
      if (data.category && !categoryInput.value.trim()) {
        categoryInput.value = data.category;
        setStatus(status, "Category guessed from the photo. Change it if it is wrong.");
      } else {
        setStatus(status, "");
      }
    } catch (error) {
      // A failed guess is not a posting error, so it is not shown as one.
      setStatus(status, "");
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  setupCategoryGuess();
});

// Req 12 (Jaycob): search by photo. The model guesses a category from the
// uploaded photo and the server returns open FOUND posts in that category.
// Appended below setupCategoryGuess; nothing above this line is changed.
//
// Results go into the same #post-list as the keyword search, but this form is
// deliberately separate from #post-search-form and never pushes history state:
// the photo cannot live in a URL, so Back/Forward keep meaning keyword searches.
const PHOTO_SEARCH_MAX_BYTES = 10 * 1024 * 1024;
const PHOTO_TOO_BIG = "That photo is larger than 10 MB. Choose a smaller photo.";

function photoSearchSummary(data) {
  // "water_bottle" reads better as "water bottle" in a sentence.
  const category = String(data.category).replace(/_/g, " ");
  const percent = Math.round((data.confidence || 0) * 100);
  // "Looks like:" instead of "Looks like a", since categories like earbuds,
  // keys and umbrella don't all take "a".
  const guess = `Looks like: ${category} (${percent}% sure).`;

  if (!data.total) {
    return `${guess} No open found posts in that category yet.`;
  }
  return `${guess} ${data.total} open found post(s).`;
}

function showPhotoSearchFallback(status, data) {
  setStatus(status, data.message || "We couldn't tell what this item is from the photo.");

  const link = document.createElement("a");
  link.href = data.keyword_search_url || "/";
  link.textContent = "Search by keyword instead";

  // Requirement 12: a low-confidence guess falls back to keyword search. When the
  // keyword form is already on this page, focus it instead of reloading.
  link.addEventListener("click", (event) => {
    const keywordInput = document.querySelector("#q");
    if (!keywordInput) return;
    event.preventDefault();
    keywordInput.focus();
  });

  status.append(" ", link);
}

function setupPhotoSearch() {
  const form = document.querySelector("#photo-search-form");
  const photoInput = form?.querySelector("#search-photo");
  if (!form || !photoInput) return;

  const list = document.querySelector("#post-list");
  const status = document.querySelector("#post-list-status");
  const pager = document.querySelector("#post-list-pagination");
  const button = form.querySelector('button[type="submit"]');
  const keywordForm = document.querySelector("#post-search-form");

  // Both searches write into #post-list, and the model can take a few seconds.
  // Every search bumps this number, so a photo result that comes back after a
  // newer keyword search is dropped instead of covering it.
  let searchNumber = 0;
  keywordForm?.addEventListener("submit", () => { searchNumber += 1; });
  keywordForm?.addEventListener("reset", () => {
    searchNumber += 1;
    // Clear should clear the photo too.
    photoInput.value = "";
  });
  window.addEventListener("popstate", () => { searchNumber += 1; });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const file = photoInput.files?.[0];
    if (!file) {
      setStatus(status, "Choose a photo to search with.", true);
      return;
    }

    // Same 10 MB limit as a post photo (photo_settings.MAX_SIZE). Checking here
    // saves uploading a big file just to be told no.
    if (file.size > PHOTO_SEARCH_MAX_BYTES) {
      setStatus(status, PHOTO_TOO_BIG, true);
      return;
    }

    searchNumber += 1;
    const thisSearch = searchNumber;

    const body = new FormData();
    body.append("photo", file);

    // The model is slow on CPU, so stop double submits while it works.
    if (button) button.disabled = true;
    setStatus(status, "Looking at the photo…");
    if (list) list.replaceChildren();
    // Photo results are one capped page, so the keyword pagination does not apply.
    if (pager) pager.replaceChildren();

    try {
      const { data } = await apiRequest("/api/posts/photo-search", { method: "POST", body });
      if (thisSearch !== searchNumber) return;  // a newer search owns the list now
      if (data.fallback) {
        showPhotoSearchFallback(status, data);
        return;
      }
      const posts = data.posts || [];
      if (list) list.innerHTML = posts.map(postCard).join("");
      setStatus(status, photoSearchSummary(data));
    } catch (error) {
      if (thisSearch !== searchNumber) return;
      // apiRequest only reads data.error into the message; a rejected photo
      // comes back as {"errors": {"photo": "..."}}, so read that first.
      let message = error.data?.errors?.photo || error.message;
      // Flask answers 413 (over MAX_CONTENT_LENGTH) with an HTML page, not JSON,
      // so the raw message would be markup.
      if (error.status === 413) {
        message = PHOTO_TOO_BIG;
      }
      setStatus(status, message, true);
    } finally {
      if (button) button.disabled = false;
    }
  });
}

document.addEventListener("DOMContentLoaded", () => {
  setupPhotoSearch();
});
