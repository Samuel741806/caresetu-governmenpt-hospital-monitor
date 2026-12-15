/* Hospital page — live OPD board refresh */
(() => {
  "use strict";
  const board = document.getElementById("hospital-live");
  if (!board) return;

  const hospitalId = board.dataset.hospitalId;
  const tbody = document.getElementById("hospital-queue-body");
  const updated = document.getElementById("live-updated");
  const refresh = document.getElementById("queue-refresh");
  let busy = false;

  const rowHTML = (doctor) => `
    <tr class="${doctor.current_token ? "" : "is-idle"}">
      <td class="doc-cell">
        <strong>${escapeHTML(doctor.name)}</strong>
        <span>${escapeHTML(doctor.department)}</span>
      </td>
      <td class="token-now">${doctor.current_token ?? "—"}</td>
      <td class="waiting">${doctor.waiting} <span class="text-muted">· ${doctor.est_wait}m</span></td>
    </tr>`;

  async function load() {
    if (busy) return;
    busy = true;
    refresh?.classList.add("is-spinning");
    try {
      const data = await fetchJSON(`/api/hospitals/${hospitalId}/queue`);
      if (tbody) {
        tbody.innerHTML = data.doctors.length
          ? data.doctors.map(rowHTML).join("")
          : '<tr><td colspan="3" class="table-empty">No OPD clinics scheduled today.</td></tr>';
      }
      if (updated) {
        const time = new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
        updated.textContent = `Updated ${time} · auto-refresh on`;
      }
    } catch (error) {
      if (updated) updated.textContent = "Live update paused · retrying shortly";
    } finally {
      busy = false;
      refresh?.classList.remove("is-spinning");
    }
  }

  refresh?.addEventListener("click", load);
  window.setInterval(() => {
    if (!document.hidden) load();
  }, 15000);
})();
