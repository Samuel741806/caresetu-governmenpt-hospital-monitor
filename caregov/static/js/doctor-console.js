/* Doctor console — live queue controls */
(() => {
  "use strict";
  const queueBody = document.getElementById("doctor-queue-body");
  if (!queueBody) return;

  const nowContent = document.getElementById("now-serving-content");
  const statusSelect = document.getElementById("doctor-status");
  const synced = document.getElementById("console-updated");
  let summary = null;
  let filter = "all";
  let actionPending = false;

  const ACTION_HTML = {
    booked: (id) => `<button class="btn btn-secondary btn-sm" type="button" data-appointment-id="${id}" data-status="checked_in">Check in</button>`,
    checked_in: (id) => `<button class="btn btn-primary btn-sm" type="button" data-appointment-id="${id}" data-status="in_consultation">Start</button>`,
    in_consultation: (id) => `<button class="btn btn-secondary btn-sm" type="button" data-appointment-id="${id}" data-status="completed">Complete</button>`,
  };

  function tokenChipClass(status) {
    if (status === "in_consultation") return "is-current";
    if (status === "completed") return "is-done";
    if (status === "no_show") return "is-no-show";
    return "";
  }

  function renderNow(current) {
    if (!nowContent) return;
    if (current) {
      nowContent.innerHTML = `
        <div class="now-serving-body">
          <div class="token-huge">
            <span>Token</span>
            <strong>${current.token_no}</strong>
            <small>IN CONSULTATION</small>
          </div>
          <div class="serving-patient">
            <span class="status-line"><span class="live-dot" aria-hidden="true"></span>In the consulting room</span>
            <h3>${escapeHTML(current.patient_name || "Patient")}</h3>
            <p class="reason">${escapeHTML(current.reason || "General consultation")}</p>
            <div class="meta">
              <span>Phone: ${escapeHTML(current.patient_phone || "Not shared")}</span>
              <span>Checked in: ${current.checked_in_at ? formatTime(current.checked_in_at) : "—"}</span>
            </div>
          </div>
          <div class="serving-actions">
            <button class="btn btn-primary js-call-next" type="button">Complete &amp; call next</button>
            <button class="btn btn-secondary" type="button" data-appointment-id="${current.id}" data-status="no_show">Mark no-show</button>
          </div>
        </div>`;
    } else {
      nowContent.innerHTML = `
        <div class="now-serving-empty">
          <span class="icon-tile" aria-hidden="true">🪑</span>
          <div style="flex:1">
            <h3>Consulting room is clear</h3>
            <p>When you're ready, call the next patient from the waiting queue. Checked-in patients are prioritised.</p>
          </div>
          <button class="btn btn-primary js-call-next" type="button">Call next patient</button>
        </div>`;
    }
  }

  function visibleAppointments(appointments) {
    return (appointments || [])
      .filter((a) => a.status !== "cancelled")
      .filter((a) => {
        if (filter === "waiting") return a.status === "booked" || a.status === "checked_in";
        if (filter === "completed") return a.status === "completed" || a.status === "no_show";
        return true;
      })
      .sort((a, b) => a.token_no - b.token_no);
  }

  function renderQueue(appointments) {
    const list = visibleAppointments(appointments);
    if (!list.length) {
      queueBody.innerHTML = `<tr id="queue-empty-row"><td colspan="5" class="table-empty">${
        filter === "waiting" ? "No patients waiting right now." :
        filter === "completed" ? "No completed consultations yet." :
        "No OPD appointments booked for today."
      }</td></tr>`;
      return;
    }
    queueBody.innerHTML = list.map((appt) => `
      <tr data-appointment-row="${appt.id}" data-status="${appt.status}">
        <td><span class="token-chip ${tokenChipClass(appt.status)}">${appt.token_no}</span></td>
        <td>
          <span class="patient-name">${escapeHTML(appt.patient_name || "Patient")}</span>
          <span class="patient-phone">${escapeHTML(appt.patient_phone || "No phone on file")}</span>
        </td>
        <td><span class="reason-cell">${escapeHTML(appt.reason || "General consultation")}</span></td>
        <td>${statusBadge(appt.status)}</td>
        <td>
          <div class="queue-actions">
            ${ACTION_HTML[appt.status] ? ACTION_HTML[appt.status](appt.id) : '<span class="text-xs text-muted">—</span>'}
          </div>
        </td>
      </tr>`).join("");
  }

  function render(data) {
    summary = data;
    Object.entries(data.stats || {}).forEach(([key, value]) => {
      const el = document.querySelector(`[data-doc-stat="${key}"]`);
      if (el) el.textContent = value;
    });
    renderNow(data.current);
    renderQueue(data.appointments);
    if (statusSelect && data.doctor && document.activeElement !== statusSelect) {
      statusSelect.value = data.doctor.status;
    }
    if (synced) {
      const time = new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
      synced.textContent = `Synced ${time} · auto-refresh`;
    }
  }

  async function load() {
    if (actionPending) return;
    try {
      const data = await fetchJSON("/api/doctor/summary");
      render(data);
    } catch (error) {
      if (synced) synced.textContent = "Reconnecting to queue…";
    }
  }

  async function callNext(button) {
    if (actionPending) return;
    actionPending = true;
    const allButtons = Array.from(document.querySelectorAll(".js-call-next"));
    allButtons.forEach((btn) => { btn.disabled = true; });
    setButtonLoading(button, true, "Calling…");
    try {
      const data = await fetchJSON("/api/doctor/call-next", { method: "POST" });
      render(data.summary);
      toast(data.message || "Next patient called.", data.summary.current ? "success" : "info");
    } catch (error) {
      toast(error.message, "error");
      allButtons.forEach((btn) => { if (document.contains(btn)) { btn.disabled = false; setButtonLoading(btn, false); } });
    } finally {
      actionPending = false;
    }
  }

  async function updateAppointment(button, appointmentId, status) {
    if (actionPending) return;
    if (status === "no_show" && !window.confirm("Mark this patient as a no-show? The token will be closed.")) return;
    actionPending = true;
    setButtonLoading(button, true, "Saving…");
    try {
      const data = await fetchJSON(`/api/doctor/appointments/${appointmentId}/status`, {
        method: "POST",
        body: { status },
      });
      render(data.summary);
      toast(data.message || "Queue updated.", "success");
    } catch (error) {
      toast(error.message, "error");
      if (document.contains(button)) setButtonLoading(button, false);
    } finally {
      actionPending = false;
    }
  }

  document.addEventListener("click", (event) => {
    const callBtn = event.target.closest(".js-call-next");
    if (callBtn) {
      callNext(callBtn);
      return;
    }
    const actionBtn = event.target.closest("[data-appointment-id][data-status]");
    if (actionBtn && !actionBtn.classList.contains("queue-filter")) {
      updateAppointment(actionBtn, actionBtn.dataset.appointmentId, actionBtn.dataset.status);
      return;
    }
    const filterBtn = event.target.closest("[data-queue-filter]");
    if (filterBtn) {
      filter = filterBtn.dataset.queueFilter;
      document.querySelectorAll("[data-queue-filter]").forEach((btn) => {
        btn.classList.toggle("is-active", btn === filterBtn);
      });
      renderQueue(summary ? summary.appointments : []);
    }
  });

  statusSelect?.addEventListener("change", async () => {
    const value = statusSelect.value;
    statusSelect.disabled = true;
    try {
      const data = await fetchJSON("/api/doctor/status", { method: "POST", body: { status: value } });
      let message = data.message || "Status updated.";
      if (value === "on_leave" && summary && summary.stats.waiting > 0) {
        message += " Existing patients today remain in the queue.";
      }
      toast(message, "success");
    } catch (error) {
      toast(error.message, "error");
      if (summary && summary.doctor) statusSelect.value = summary.doctor.status;
    } finally {
      statusSelect.disabled = false;
    }
  });

  load();
  window.setInterval(() => {
    if (!document.hidden) load();
  }, 12000);
})();
