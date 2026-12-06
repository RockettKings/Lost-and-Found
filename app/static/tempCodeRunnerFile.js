"use strict";

function setupReportForms() {
  document.querySelectorAll(".report-form").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();

      const button = form.querySelector('button[type="submit"]');
      const status = form.querySelector("[data-report-status]");

      renderFieldErrors(form);
      setStatus(status, "Submitting report...");

      button.disabled = true;

      const targetType = form.dataset.targetType;
      const targetId = form.dataset.targetId;

      const collection = targetType === "post" ? "posts" : "users";

      const reason = form.elements.namedItem("reason").value;
      const details = form.elements.namedItem("details").value;

      try {
        const { data } = await apiRequest(
          `/api/reports/${collection}/${targetId}`,
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json"
            },
            body: JSON.stringify({ reason, details })
          }
        );

        setStatus(status, data.message || "Report submitted successfully.");

        // Prevent submitting the same report again from this form.
        form.querySelectorAll("input, select, textarea").forEach((field) => {
          field.disabled = true;
        });

        button.disabled = true;

      } catch (error) {
        renderFieldErrors(form, error.data?.errors || {});

        setStatus(
          status,
          error.data?.error || error.message,
          true
        );

        button.disabled = false;
      }
    });
  });
}

document.addEventListener("DOMContentLoaded", setupReportForms);