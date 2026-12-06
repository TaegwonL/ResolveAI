const statusLabel = document.querySelector("#health-status");
const refreshButton = document.querySelector("#refresh-health");

function showStatus(state, message) {
  statusLabel.dataset.state = state;
  statusLabel.textContent = message;
}

async function refreshHealth() {
  if (refreshButton.getAttribute("aria-disabled") === "true") {
    return;
  }

  refreshButton.setAttribute("aria-disabled", "true");
  showStatus("pending", "Checking…");

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);

  try {
    const response = await fetch("/api/health", {
      cache: "no-store",
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new Error("Health request failed");
    }

    const data = await response.json();
    if (data.status !== "ok" || data.service !== "resolveai") {
      throw new Error("Unexpected health response");
    }

    showStatus("healthy", "Operational");
  } catch {
    showStatus("unavailable", "Unavailable");
  } finally {
    clearTimeout(timeout);
    refreshButton.removeAttribute("aria-disabled");
  }
}

refreshButton.hidden = false;
refreshButton.addEventListener("click", refreshHealth);
refreshHealth();
