(() => {
    document.querySelectorAll("[data-booking-end]").forEach(startCountdown);
    const refreshes = [...document.querySelectorAll("[data-booking-refresh-at]")].map(element => ({
        url: element.dataset.bookingRefreshUrl,
        delay: Date.parse(element.dataset.bookingRefreshAt) - Date.parse(element.dataset.serverNow),
    })).filter(item => Number.isFinite(item.delay) && item.delay > 0);
    if (refreshes.length) {
        const next = refreshes.reduce((first, item) => item.delay < first.delay ? item : first);
        const started = Date.now();
        let timeout;
        function refreshWhenDue() {
            clearTimeout(timeout);
            const remaining = next.delay - (Date.now() - started);
            if (remaining <= 0) window.location.replace(next.url);
            else timeout = window.setTimeout(refreshWhenDue, Math.min(remaining, 2147483647));
        }
        document.addEventListener("visibilitychange", refreshWhenDue);
        window.addEventListener("pageshow", refreshWhenDue);
        refreshWhenDue();
    }

    function startCountdown(countdown) {
    const timer = countdown.querySelector("[data-booking-time]");
    const status = countdown.querySelector("[data-booking-end-status]");
    const progress = countdown.querySelector("[data-booking-progress]");
    const bookingStatus = countdown.closest(".booking-record, .panel")?.querySelector(".availability");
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
            if (bookingStatus) {
                bookingStatus.dataset.status = "completed";
                bookingStatus.textContent = "Completed";
            }
            status.textContent = "Booking ended";
            return;
        }

        const minutes = Math.floor(seconds / 60);
        const secondsText = String(seconds % 60).padStart(2, "0");
        timer.textContent = `Time remaining: ${minutes}:${secondsText}`;
        timer.hidden = false;
        if (progress) {
            progress.value = Math.min(seconds, progress.max);
            progress.hidden = false;
        }
    }
    }
})();
