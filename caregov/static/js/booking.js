/* Doctor profile — book a token */
(() => {
  "use strict";
  const form = document.getElementById("booking-form");
  if (!form) return;

  const submitBtn = document.getElementById("book-btn");
  const dialog = document.getElementById("booking-dialog");
  let booked = false;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const dateInput = form.querySelector('input[name="date"]:checked');
    if (!dateInput) {
      toast("Choose an OPD date before booking.", "error");
      return;
    }

    setButtonLoading(submitBtn, true, "Booking token…");
    try {
      const payload = {
        doctor_id: Number(form.dataset.doctorId),
        date: dateInput.value,
        reason: form.elements.reason.value.trim(),
      };
      const data = await fetchJSON("/api/appointments", { method: "POST", body: payload });
      const appt = data.appointment;
      const q = appt.queue || {};

      document.getElementById("success-token").textContent = appt.token_no;
      document.getElementById("success-doctor").textContent = appt.doctor_name || "—";
      document.getElementById("success-hospital").textContent = appt.hospital_short || appt.hospital_name || "—";
      document.getElementById("success-date").textContent = appt.date_human || appt.date;
      document.getElementById("success-wait").textContent =
        q.is_today && q.est_wait != null ? `About ${q.est_wait} minutes` : "At OPD on visit day";
      document.getElementById("success-position").textContent =
        q.is_today && q.position ? `#${q.position} in the live queue` : "Confirmed";

      booked = true;
      if (dialog) dialog.showModal();
      toast(data.message || "Token booked.", "success");
    } catch (error) {
      toast(error.message, "error", 6000);
      if (error.status === 401) {
        setTimeout(() => {
          window.location.href = `/login?next=${encodeURIComponent(window.location.pathname)}`;
        }, 900);
      }
    } finally {
      setButtonLoading(submitBtn, false);
    }
  });

  if (dialog) {
    dialog.addEventListener("close", () => {
      if (booked) window.location.reload();
    });
  }
})();
