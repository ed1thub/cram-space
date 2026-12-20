(() => {
    document.querySelectorAll("[data-booking-end]").forEach(startCountdown);

    function startCountdown(countdown) {
    const timer = countdown.querySelector("[data-booking-time]");
    const status = countdown.querySelector("[data-booking-end-status]");
    const progress = countdown.querySelector("[data-booking-progress]");
    const bookingContainer = countdown.closest(".booking-record, .panel");
    const bookingStatus = bookingContainer?.querySelector(".availability");
    const focusLink = bookingContainer?.querySelector("[data-focus-link]");
    const duration = Date.parse(countdown.dataset.bookingEnd) - Date.parse(countdown.dataset.serverNow);
    if (!Number.isFinite(duration) || status.textContent.trim()) return;

    const wallStart = Date.now();
    const monotonicStart = performance.now();
    const interval = window.setInterval(renderTime, 1000);
    document.addEventListener("visibilitychange", renderTime);
    window.addEventListener("pageshow", renderTime);
    renderTime();

    function renderTime() {
        if (status.textContent) return;

        // The wall clock also advances across sleep on platforms that pause the monotonic clock.
        const elapsed = Math.max(Date.now() - wallStart, performance.now() - monotonicStart);
        const seconds = Math.ceil((duration - elapsed) / 1000);
        if (seconds <= 0) {
            window.clearInterval(interval);
            timer.hidden = true;
            if (progress) progress.hidden = true;
            if (focusLink) focusLink.hidden = true;
            if (bookingStatus) {
                bookingStatus.dataset.status = "completed";
                bookingStatus.textContent = "Completed";
            }
            status.textContent = "Booking ended";
            return;
        }

        const minutes = Math.floor(seconds / 60);
        const secondsText = String(seconds % 60).padStart(2, "0");
        const timeText = `${minutes}:${secondsText}`;
        timer.textContent = timer.hasAttribute("data-compact-time") ? timeText : `Time remaining: ${timeText}`;
        timer.hidden = false;
        if (progress) {
            progress.value = Math.min(seconds, progress.max);
            progress.hidden = false;
        }
    }
    }
})();
