/* Patient dashboard — live queue updates and cancellation */
(() => {
  "use strict";

  const cards = Array.from(document.querySelectorAll("[data-patient-appointment]"));
  const stepIndex = { booked: 0, checked_in: 1, in_consultation: 2, completed: 3 };

  function updateCard(card, appt) {
    card.dataset.status = appt.status;
    const badge = card.querySelector("[data-status-slot]");
    if (badge) badge.className = `badge appt-status-pill badge-${statusTone(appt.status)}`;
    const label = card.querySelector("[data-status-label]");
    if (label) label.textContent = statusLabel(appt.status);

    const q = appt.queue || {};
    const position = card.querySelector("[data-queue-position]");
    if (position) {
      position.textContent = appt.status === "in_consultation" ? "Now" : (q.position ?? "—");
    }
    const serving = card.querySelector("[data-queue-serving]");
    if (serving) serving.textContent = q.now_serving ?? "—";
    const wait = card.querySelector("[data-queue-wait]");
    if (wait) wait.textContent = q.est_wait != null ? `${q.est_wait}m` : "—";

    const steps = card.querySelectorAll(".timeline-step");
    const currentStep = stepIndex[appt.status] ?? 0;
    steps.forEach((step, index) => {
      step.classList.remove("is-done", "is-current");
      if (appt.status === "completed" || index < currentStep) step.classList.add("is-done");
      else if (index === currentStep) step.classList.add("is-current");
    });
  }

  async function refresh() {
    if (!cards.length) return;
    try {
      const data = await fetchJSON("/api/appointments/mine");
      const byId = new Map((data.upcoming || []).map((appt) => [String(appt.id), appt]));
      cards.forEach((card) => {
        const appt = byId.get(card.dataset.patientAppointment);
        if (appt) updateCard(card, appt);
      });
    } catch (error) {
      /* Quietly retry on the next interval. */
    }
  }

  document.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-cancel-appointment]");
    if (!btn) return;
    if (!window.confirm("Cancel this OPD token? You will lose your place in the queue.")) return;

    setButtonLoading(btn, true, "Cancelling…");
    try {
      const data = await fetchJSON(`/api/appointments/${btn.dataset.cancelAppointment}/cancel`, { method: "POST" });
      toast(data.message || "Appointment cancelled.", "success");
      setTimeout(() => window.location.reload(), 650);
    } catch (error) {
      toast(error.message, "error");
      setButtonLoading(btn, false);
    }
  });

  window.setInterval(() => {
    if (!document.hidden) refresh();
  }, 20000);
})();
