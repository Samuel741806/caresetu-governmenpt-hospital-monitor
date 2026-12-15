/* Public live hospital monitoring board */
(() => {
  "use strict";
  const grid = document.getElementById("monitor-grid");
  if (!grid) return;

  const clock = document.getElementById("monitor-clock");
  const dateLine = document.getElementById("monitor-date");
  const updated = document.getElementById("monitor-updated");
  const refresh = document.getElementById("monitor-refresh");
  const fullscreen = document.getElementById("monitor-fullscreen");

  function tick() {
    const now = new Date();
    if (clock) {
      clock.textContent = now.toLocaleTimeString("en-IN", { hour12: false });
    }
    if (dateLine) {
      dateLine.textContent = now.toLocaleDateString("en-IN", {
        weekday: "long", day: "numeric", month: "long", year: "numeric",
      });
    }
  }

  function setStat(key, value) {
    const el = document.querySelector(`[data-monitor-stat="${key}"]`);
    if (el) el.textContent = value;
  }

  function renderStats(stats) {
    setStat("waiting", stats.waiting);
    setStat("consulting", stats.consulting);
    setStat("completed", stats.completed);
    setStat("beds", stats.beds_available);
    setStat("occupancy", stats.beds_occupancy);
    setStat("duty", stats.doctors_on_duty);
  }

  function hospitalCard(h) {
    const busy = h.queue.waiting > 30;
    const occupancyClass = h.occupancy > 85 ? "is-danger" : h.occupancy > 70 ? "is-warning" : "";
    return `
      <article class="monitor-card ${busy ? "is-busy" : ""}" data-hospital-id="${h.id}">
        <div class="monitor-card-head">
          <div>
            <span class="district">${escapeHTML(h.district)}</span>
            <h3><a href="/hospitals/${h.id}">${escapeHTML(h.short_name)}</a></h3>
          </div>
          <span class="badge badge-success"><span class="dot"></span>Live</span>
        </div>
        <div class="monitor-queue">
          <div class="q is-wait"><strong>${h.queue.waiting}</strong><span>Waiting</span></div>
          <div class="q"><strong>${h.queue.est_wait}<small style="font-size:11px">m</small></strong><span>Est. wait</span></div>
          <div class="q is-serve"><strong>${h.queue.in_consultation}</strong><span>In consult</span></div>
          <div class="q is-done"><strong>${h.queue.completed}</strong><span>Completed</span></div>
        </div>
        <div class="monitor-beds">
          <div>
            <div class="monitor-bed-head"><span>General beds free</span><strong>${h.available_beds} / ${h.total_beds}</strong></div>
            <div class="progress is-thin ${occupancyClass}"><span style="width: ${h.occupancy}%"></span></div>
          </div>
          <div>
            <div class="monitor-bed-head"><span>ICU beds free</span><strong>${h.icu_available} / ${h.icu_total}</strong></div>
            <div class="progress is-thin is-warning"><span style="width: ${h.icu_occupancy}%"></span></div>
          </div>
        </div>
        <div class="monitor-card-foot">
          <span class="monitor-duty"><span class="live-dot" aria-hidden="true"></span>${h.on_duty} doctors on duty</span>
          <a href="/hospitals/${h.id}">Hospital details →</a>
        </div>
      </article>`;
  }

  async function load() {
    refresh?.classList.add("is-loading");
    if (updated) updated.innerHTML = '<span class="live-dot" aria-hidden="true"></span> Updating live board…';
    try {
      const data = await fetchJSON("/api/overview");
      renderStats(data.stats);
      if (data.hospitals && data.hospitals.length) {
        grid.innerHTML = data.hospitals.map(hospitalCard).join("");
      }
      if (updated) {
        const time = new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
        updated.innerHTML = `<span class="live-dot" aria-hidden="true"></span> Updated ${time} · auto-refresh every 15s`;
      }
    } catch (error) {
      if (updated) updated.innerHTML = "Live updates paused — retrying shortly";
    } finally {
      refresh?.classList.remove("is-loading");
    }
  }

  refresh?.addEventListener("click", load);
  fullscreen?.addEventListener("click", async () => {
    try {
      if (!document.fullscreenElement) {
        await document.documentElement.requestFullscreen();
        document.body.classList.add("monitor-fullscreen");
      } else {
        await document.exitFullscreen();
        document.body.classList.remove("monitor-fullscreen");
      }
    } catch (error) {
      toast("Full-screen mode is not available in this browser.", "error");
    }
  });
  document.addEventListener("fullscreenchange", () => {
    if (!document.fullscreenElement) document.body.classList.remove("monitor-fullscreen");
  });

  tick();
  window.setInterval(tick, 1000);
  window.setInterval(() => {
    if (!document.hidden) load();
  }, 15000);
})();
