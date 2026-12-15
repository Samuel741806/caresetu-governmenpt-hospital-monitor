/* Admin console — monitoring, rosters and beds */
(() => {
  "use strict";
  const tabs = Array.from(document.querySelectorAll("[data-admin-tab]"));
  if (!tabs.length) return;

  const boot = window.CARESETU_ADMIN_BOOT || { hospitals: [], departments: [] };
  const today = window.CARESETU_TODAY || new Date().toISOString().slice(0, 10);
  const state = {
    tab: "overview",
    summary: null,
    doctors: null,
    hospitals: null,
    loading: { overview: false, doctors: false, hospitals: false, appointments: false },
  };

  const statusSelectOptions = (selected) => ["available", "busy", "on_break", "on_leave"]
    .map((value) => `<option value="${value}" ${selected === value ? "selected" : ""}>${statusLabel(value)}</option>`)
    .join("");

  /* -------------------------------------------------------------------------
     Tabs
     ------------------------------------------------------------------------- */
  function showTab(name) {
    state.tab = name;
    tabs.forEach((btn) => {
      const active = btn.dataset.adminTab === name;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll("[data-panel]").forEach((panel) => {
      const active = panel.dataset.panel === name;
      panel.classList.toggle("is-active", active);
      panel.hidden = !active;
    });
    if (name === "overview") loadSummary({ silent: Boolean(state.summary) });
    else if (name === "doctors") loadDoctors();
    else if (name === "hospitals") loadHospitals();
    else if (name === "appointments") loadAppointments();
  }

  tabs.forEach((btn) => btn.addEventListener("click", () => showTab(btn.dataset.adminTab)));
  document.addEventListener("click", (event) => {
    const jump = event.target.closest("[data-admin-goto]");
    if (jump) {
      event.preventDefault();
      showTab(jump.dataset.adminGoto);
    }
  });

  /* -------------------------------------------------------------------------
     Overview
     ------------------------------------------------------------------------- */
  function setStat(name, value) {
    document.querySelectorAll(`[data-admin-stat="${name}"]`).forEach((el) => {
      el.textContent = value;
    });
  }

  function renderOverview(data) {
    state.summary = data;
    const s = data.stats;
    setStat("patients", s.patients);
    setStat("doctors", s.doctors);
    setStat("appointments", s.appointments_today);
    setStat("waiting", s.waiting);
    setStat("beds", s.beds_available);
    setStat("beds-note", `${s.beds_available} of ${s.beds_total} free · ${s.beds_occupancy}% occupied`);

    const hospitalBody = document.getElementById("admin-hospital-body");
    if (hospitalBody) {
      hospitalBody.innerHTML = data.hospitals.map((h) => `
        <tr>
          <td><span class="cell-stack"><strong>${escapeHTML(h.short_name)}</strong><span>${escapeHTML(h.district)}</span></span></td>
          <td class="num">${h.queue.waiting}</td>
          <td class="num">${h.queue.in_consultation}</td>
          <td class="num">${h.queue.completed}</td>
          <td class="num">${h.available_beds} / ${h.total_beds}</td>
          <td class="num">${h.on_duty}</td>
        </tr>`).join("") || '<tr><td colspan="6" class="table-empty">No hospital data available.</td></tr>';
    }

    const leaveBody = document.getElementById("admin-on-leave");
    if (leaveBody) {
      leaveBody.innerHTML = data.on_leave.length
        ? data.on_leave.map((d) => `
            <div class="duty-item">
              <span class="duty-dot red" aria-hidden="true"></span>
              <div class="info"><strong>${escapeHTML(d.name)}</strong><span>${escapeHTML(d.department)} · ${escapeHTML(d.hospital_short)}</span></div>
              <span class="badge badge-muted">On leave</span>
            </div>`).join("")
        : '<p class="text-small text-muted">All active doctors are currently available or consulting.</p>';
    }

    const recentBody = document.getElementById("admin-recent-body");
    if (recentBody) {
      recentBody.innerHTML = data.recent.length
        ? data.recent.map((appt) => `
            <tr>
              <td><span class="token-chip">${appt.token_no}</span></td>
              <td>${escapeHTML(appt.patient_name || "Patient")}</td>
              <td>${escapeHTML(appt.doctor_name || "—")}</td>
              <td>${escapeHTML(appt.department || "—")}</td>
              <td>${escapeHTML(appt.hospital_short || "—")}</td>
              <td>${statusBadge(appt.status)}</td>
            </tr>`).join("")
        : '<tr><td colspan="6" class="table-empty">No tokens issued today yet.</td></tr>';
    }
  }

  async function loadSummary({ silent = false } = {}) {
    if (state.loading.overview) return;
    state.loading.overview = true;
    try {
      const data = await fetchJSON("/api/admin/summary");
      renderOverview(data);
    } catch (error) {
      if (!silent) toast(error.message, "error");
    } finally {
      state.loading.overview = false;
    }
  }

  /* -------------------------------------------------------------------------
     Doctors
     ------------------------------------------------------------------------- */
  function doctorRow(d) {
    return `
      <tr data-doctor-row="${d.id}">
        <td>
          <div style="display:flex;align-items:center;gap:9px">
            <span class="avatar avatar-sm tone-${d.id % 8}" aria-hidden="true">${initials(d.name)}</span>
            <span class="cell-stack">
              <strong>${escapeHTML(d.name)}</strong>
              <span>${escapeHTML(d.qualification)} · ${d.experience_years} yrs</span>
            </span>
          </div>
        </td>
        <td>${escapeHTML(d.hospital_short)}</td>
        <td>${escapeHTML(d.department)}</td>
        <td><span class="text-xs text-muted">${escapeHTML(d.schedule_label)}</span></td>
        <td><span class="cell-stack"><strong>${d.today_total} tokens</strong><span>${d.today_waiting} waiting</span></span></td>
        <td>
          <select class="select status-select" data-doctor-status="${d.id}" aria-label="Availability for ${escapeHTML(d.name)}">
            ${statusSelectOptions(d.current_status)}
          </select>
        </td>
        <td>
          <label class="toggle-switch" title="${d.is_active ? "Deactivate" : "Activate"} doctor">
            <input type="checkbox" data-doctor-active="${d.id}" ${d.is_active ? "checked" : ""}>
            <span class="toggle-track"></span>
            <span class="sr-only">Active status</span>
          </label>
        </td>
        <td><div class="row-actions"><a class="btn btn-secondary btn-sm" href="/doctors/${d.id}" target="_blank" rel="noopener">View</a></div></td>
      </tr>`;
  }

  function renderDoctors() {
    const body = document.getElementById("admin-doctors-body");
    if (!body || !state.doctors) return;
    const q = (document.getElementById("doctor-search")?.value || "").trim().toLowerCase();
    const hospital = document.getElementById("doctor-hospital-filter")?.value || "";
    const status = document.getElementById("doctor-status-filter")?.value || "";

    const filtered = state.doctors.filter((d) => {
      if (hospital && String(d.hospital_id) !== hospital) return false;
      if (status && d.current_status !== status) return false;
      if (q) {
        const haystack = `${d.name} ${d.department} ${d.hospital_short} ${d.hospital_name}`.toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });

    const count = document.getElementById("doctor-count");
    if (count) count.textContent = `Showing ${filtered.length} of ${state.doctors.length} doctors`;
    body.innerHTML = filtered.length
      ? filtered.map(doctorRow).join("")
      : '<tr><td colspan="8" class="table-empty">No doctors match these filters.</td></tr>';
  }

  async function loadDoctors(force = false) {
    if (state.doctors && !force) {
      renderDoctors();
      return;
    }
    if (state.loading.doctors) return;
    state.loading.doctors = true;
    const body = document.getElementById("admin-doctors-body");
    if (body) body.innerHTML = '<tr><td colspan="8" class="table-empty">Loading doctor roster…</td></tr>';
    try {
      const data = await fetchJSON("/api/admin/doctors");
      state.doctors = data.doctors;
      renderDoctors();
    } catch (error) {
      toast(error.message, "error");
      if (body) body.innerHTML = '<tr><td colspan="8" class="table-empty">Could not load the roster. Refresh to retry.</td></tr>';
    } finally {
      state.loading.doctors = false;
    }
  }

  ["doctor-search", "doctor-hospital-filter", "doctor-status-filter"].forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener(id === "doctor-search" ? "input" : "change", renderDoctors);
  });

  document.getElementById("admin-doctors-body")?.addEventListener("change", async (event) => {
    const statusEl = event.target.closest("[data-doctor-status]");
    if (statusEl) {
      const doctorId = statusEl.dataset.doctorStatus;
      const previous = state.doctors.find((d) => String(d.id) === doctorId)?.current_status;
      statusEl.disabled = true;
      try {
        const data = await fetchJSON(`/api/admin/doctors/${doctorId}`, {
          method: "PATCH",
          body: { current_status: statusEl.value },
        });
        const doctor = state.doctors.find((d) => String(d.id) === doctorId);
        if (doctor) doctor.current_status = statusEl.value;
        toast(data.message || "Doctor status updated.", "success");
      } catch (error) {
        toast(error.message, "error");
        if (previous) statusEl.value = previous;
      } finally {
        statusEl.disabled = false;
      }
      return;
    }

    const activeEl = event.target.closest("[data-doctor-active]");
    if (activeEl) {
      const doctorId = activeEl.dataset.doctorActive;
      const desired = activeEl.checked;
      activeEl.disabled = true;
      try {
        const data = await fetchJSON(`/api/admin/doctors/${doctorId}`, {
          method: "PATCH",
          body: { is_active: desired },
        });
        const doctor = state.doctors.find((d) => String(d.id) === doctorId);
        if (doctor) doctor.is_active = desired ? 1 : 0;
        toast(data.message || "Doctor updated.", "success");
        renderDoctors();
      } catch (error) {
        toast(error.message, "error");
        activeEl.checked = !desired;
        activeEl.disabled = false;
      }
    }
  });

  /* Add doctor dialog ------------------------------------------------------ */
  const addDialog = document.getElementById("add-doctor-dialog");
  document.getElementById("add-doctor-btn")?.addEventListener("click", () => {
    if (addDialog) addDialog.showModal();
  });

  document.getElementById("add-doctor-form")?.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const submit = document.getElementById("add-doctor-submit");
    const fd = new FormData(form);
    const payload = {
      name: fd.get("name"),
      qualification: fd.get("qualification"),
      department_id: Number(fd.get("department_id")),
      hospital_id: Number(fd.get("hospital_id")),
      experience_years: Number(fd.get("experience_years") || 0),
      avg_minutes: Number(fd.get("avg_minutes") || 8),
      start_time: fd.get("start_time"),
      end_time: fd.get("end_time"),
      max_tokens: Number(fd.get("max_tokens") || 30),
      days: fd.getAll("days").map(Number),
      room_no: fd.get("room_no"),
      languages: fd.get("languages"),
      phone: fd.get("phone"),
      email: fd.get("email"),
      bio: fd.get("bio"),
    };

    setButtonLoading(submit, true, "Adding…");
    try {
      const data = await fetchJSON("/api/admin/doctors", { method: "POST", body: payload });
      toast(data.message || "Doctor added.", "success");
      form.reset();
      addDialog?.close();
      state.doctors = null;
      await loadDoctors(true);
      loadSummary({ silent: true });
    } catch (error) {
      toast(error.message, "error", 6000);
    } finally {
      setButtonLoading(submit, false);
    }
  });

  /* -------------------------------------------------------------------------
     Hospitals & beds
     ------------------------------------------------------------------------- */
  function hospitalCard(h) {
    const tone = h.occupancy > 85 ? "danger" : h.occupancy > 70 ? "warning" : "success";
    const progressClass = h.occupancy > 85 ? "is-danger" : h.occupancy > 70 ? "is-warning" : "";
    return `
      <article class="admin-hospital-card" data-hospital-card="${h.id}">
        <div class="flex items-center justify-between gap-10" style="align-items:flex-start">
          <div>
            <div class="district">${escapeHTML(h.district)}</div>
            <h3>${escapeHTML(h.name)}</h3>
          </div>
          <span class="badge badge-${tone}">${h.occupancy}% full</span>
        </div>
        <div class="bed-numbers">
          <div class="bn"><strong>${h.available_beds}</strong><span>Beds free</span></div>
          <div class="bn"><strong>${h.total_beds}</strong><span>Total beds</span></div>
          <div class="bn"><strong>${h.icu_available} / ${h.icu_total}</strong><span>ICU beds free</span></div>
        </div>
        <div class="progress ${progressClass}"><span style="width: ${h.occupancy}%"></span></div>
        <form class="bed-update-form" data-bed-form="${h.id}">
          <div class="field"><label for="bed-avail-${h.id}">Beds free</label><input class="input" id="bed-avail-${h.id}" type="number" min="0" name="available_beds" value="${h.available_beds}" required></div>
          <div class="field"><label for="bed-total-${h.id}">Total beds</label><input class="input" id="bed-total-${h.id}" type="number" min="0" name="total_beds" value="${h.total_beds}" required></div>
          <div class="field"><label for="bed-icu-${h.id}">ICU free</label><input class="input" id="bed-icu-${h.id}" type="number" min="0" name="icu_available" value="${h.icu_available}" required></div>
          <div class="field"><label for="bed-icu-total-${h.id}">ICU total</label><input class="input" id="bed-icu-total-${h.id}" type="number" min="0" name="icu_total" value="${h.icu_total}" required></div>
          <button class="btn btn-secondary btn-sm" type="submit">Update bed counts</button>
        </form>
        <div class="text-xs text-muted" style="margin-top:10px">${h.queue.waiting} waiting · ${h.on_duty} doctors on duty · ${h.doctor_count} total doctors</div>
      </article>`;
  }

  function renderHospitals(list) {
    const grid = document.getElementById("admin-hospitals");
    if (!grid) return;
    grid.innerHTML = list.map(hospitalCard).join("");
  }

  async function loadHospitals() {
    const grid = document.getElementById("admin-hospitals");
    if (grid && !state.hospitals) {
      grid.innerHTML = '<div class="loading-block panel" style="grid-column:span 2"><span class="spinner"></span>Loading hospital beds…</div>';
    }
    try {
      const data = await fetchJSON("/api/admin/summary");
      state.summary = data;
      state.hospitals = data.hospitals;
      renderHospitals(data.hospitals);
    } catch (error) {
      toast(error.message, "error");
      if (grid) grid.innerHTML = '<div class="admin-empty panel" style="grid-column:span 2">Could not load bed data. Refresh to retry.</div>';
    }
  }

  document.getElementById("admin-hospitals")?.addEventListener("submit", async (event) => {
    const form = event.target.closest("[data-bed-form]");
    if (!form) return;
    event.preventDefault();
    const hospitalId = form.dataset.bedForm;
    const submit = form.querySelector('button[type="submit"]');
    const fd = new FormData(form);
    setButtonLoading(submit, true, "Saving…");
    try {
      const data = await fetchJSON(`/api/admin/hospitals/${hospitalId}`, {
        method: "PATCH",
        body: {
          available_beds: Number(fd.get("available_beds")),
          total_beds: Number(fd.get("total_beds")),
          icu_available: Number(fd.get("icu_available")),
          icu_total: Number(fd.get("icu_total")),
        },
      });
      state.hospitals = state.hospitals.map((h) => (String(h.id) === String(hospitalId) ? data.hospital : h));
      renderHospitals(state.hospitals);
      toast(data.message || "Bed availability updated.", "success");
      loadSummary({ silent: true });
    } catch (error) {
      toast(error.message, "error", 6000);
      setButtonLoading(submit, false);
    }
  });

  /* -------------------------------------------------------------------------
     Appointments
     ------------------------------------------------------------------------- */
  async function loadAppointments() {
    const dateInput = document.getElementById("admin-appt-date");
    const body = document.getElementById("admin-appts-body");
    const count = document.getElementById("admin-appt-count");
    if (!body) return;
    const date = dateInput?.value || today;
    const status = document.getElementById("admin-appt-status")?.value || "";
    const hospital = document.getElementById("admin-appt-hospital")?.value || "";
    body.innerHTML = '<tr><td colspan="8" class="table-empty">Loading appointments…</td></tr>';
    try {
      const params = new URLSearchParams({ date });
      if (status) params.set("status", status);
      if (hospital) params.set("hospital", hospital);
      const data = await fetchJSON(`/api/admin/appointments?${params.toString()}`);
      if (count) count.textContent = data.returned < data.total
        ? `Showing ${data.returned} of ${data.total} token${data.total === 1 ? "" : "s"} on ${date}`
        : `${data.total} token${data.total === 1 ? "" : "s"} on ${date}`;
      body.innerHTML = data.appointments.length
        ? data.appointments.map((appt) => `
            <tr>
              <td><span class="token-chip">${appt.token_no}</span></td>
              <td class="num">${escapeHTML(appt.date_human || appt.date)}</td>
              <td>${escapeHTML(appt.patient_name || "Patient")}</td>
              <td>${escapeHTML(appt.doctor_name || "—")}</td>
              <td>${escapeHTML(appt.department || "—")}</td>
              <td>${escapeHTML(appt.hospital_short || "—")}</td>
              <td><span class="reason-cell" title="${escapeHTML(appt.reason || "")}">${escapeHTML((appt.reason || "—").slice(0, 60))}${(appt.reason || "").length > 60 ? "…" : ""}</span></td>
              <td>${statusBadge(appt.status)}</td>
            </tr>`).join("")
        : '<tr><td colspan="8" class="table-empty">No appointments match these filters.</td></tr>';
    } catch (error) {
      toast(error.message, "error");
      body.innerHTML = '<tr><td colspan="8" class="table-empty">Could not load appointments. Try refreshing.</td></tr>';
    }
  }

  ["admin-appt-date", "admin-appt-status", "admin-appt-hospital"].forEach((id) => {
    document.getElementById(id)?.addEventListener("change", loadAppointments);
  });
  document.getElementById("admin-appt-refresh")?.addEventListener("click", loadAppointments);

  /* -------------------------------------------------------------------------
     Boot & background refresh
     ------------------------------------------------------------------------- */
  showTab("overview");
  window.setInterval(() => {
    if (state.tab === "overview" && !document.hidden) loadSummary({ silent: true });
  }, 30000);
})();
