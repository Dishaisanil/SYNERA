let latestSystems = {};
let selectedSystemKey = "nervous";

// Update lifestyle slider values
["sleep", "water", "steps"].forEach((id) => {
  const el = document.getElementById(id);
  const valEl = document.getElementById(id + "Val");

  if (el && valEl) {
    el.addEventListener("input", () => {
      valEl.textContent = el.value;
    });
  }
});

function getInputs() {
  return {
    sleep: document.getElementById("sleep")?.value ?? "5.0",
    water: document.getElementById("water")?.value ?? "1.2",
    steps: document.getElementById("steps")?.value ?? "3500",
    stress: document.getElementById("stress")?.value ?? "High",
    nutrition: document.getElementById("nutrition")?.value ?? "Poor",
  };
}

// Update Digital Twin
async function updateTwin() {
  const list = document.getElementById("insightList");

  try {
    const res = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(getInputs()),
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.error || `Server returned ${res.status}`);
    }

    latestSystems = data.systems || {};

    const scoreEl = document.getElementById("healthScore");
    if (scoreEl) {
      scoreEl.textContent = data.score ?? "--";
    }

    Object.entries(latestSystems).forEach(([key, info]) => {
      const node = document.getElementById("node-" + key);
      const statusLabel = document.getElementById("status-" + key);

      if (node && info) {
        node.classList.remove("level-green", "level-yellow", "level-red");
        if (info.level) {
          node.classList.add("level-" + info.level);
        }
      }

      if (statusLabel && info) {
        statusLabel.textContent = info.status || "--";
      }
    });

    if (list) {
      const insights = Array.isArray(data.insights) ? data.insights : [];
      list.replaceChildren(
        ...insights.map((item) => {
          const li = document.createElement("li");
          li.textContent = item;
          return li;
        })
      );
    }

    selectSystem(selectedSystemKey);
  } catch (err) {
    if (list) {
      const li = document.createElement("li");
      li.textContent = `Sync error: ${err.message}. Check Flask terminal or F12 Console.`;
      list.replaceChildren(li);
    }
  }
}

// Select a body system
function selectSystem(key) {
  selectedSystemKey = key;
  const info = latestSystems[key];

  document.querySelectorAll(".system-card").forEach((card) => {
    const isSelected = card.id === "node-" + key;
    card.classList.toggle("active", isSelected);
    card.setAttribute("aria-pressed", String(isSelected));
  });

  const titleEl = document.getElementById("sysTitle");
  const noteEl = document.getElementById("sysNote");
  const badgeEl = document.getElementById("sysStatus");

  if (!info || !titleEl || !noteEl) return;

  titleEl.textContent = `${key.toUpperCase()} SYSTEM`;
  noteEl.textContent = info.note;

  if (badgeEl) {
    badgeEl.textContent = info.status || "Unknown";
    badgeEl.className = "sys-status-badge";
    if (info.level) {
      badgeEl.classList.add("level-" + info.level);
    }
    badgeEl.hidden = false;
  }
}

// What-if simulation
async function runWhatIf() {
  const simResultEl = document.getElementById("simResult");

  try {
    const current = getInputs();
    const simulated = {
      sleep: 8.0,
      water: 2.5,
      steps: 9000,
      stress: "Low",
      nutrition: "Balanced",
    };

    const res = await fetch("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ current, simulated }),
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.error || `Simulation failed (${res.status})`);
    }

    const sign = data.delta >= 0 ? "+" : "";

    if (simResultEl) {
      simResultEl.textContent =
        `Current Index: ${data.current.score} -> ` +
        `Optimized Index: ${data.simulated.score} ` +
        `(${sign}${data.delta} pts)`;
    }
  } catch (err) {
    if (simResultEl) {
      simResultEl.textContent = err.message;
    }
  }
}

// Simulated IR hardware activity
async function simulateHardwarePing() {
  try {
    await fetch("/api/hardware", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        status: "IR Movement Detected (Simulated)",
      }),
    });

    await pollHardware();
  } catch (err) {
    console.error("Hardware ping error:", err);
  }
}

// Read hardware status
async function pollHardware() {
  try {
    const res = await fetch("/api/hardware");
    if (!res.ok) return;

    const hw = await res.json();
    const countEl = document.getElementById("irCount");
    const statusEl = document.getElementById("hwStatus");
    const noteEl = document.getElementById("irNote");

    if (countEl) {
      countEl.textContent = hw.ir_activity_count ?? 0;
    }

    if (hw.connected) {
      if (statusEl) {
        statusEl.textContent = `Live (${hw.last_seen})`;
      }
      if (noteEl) {
        noteEl.textContent = hw.ir_status;
      }
    } else {
      if (statusEl) {
        statusEl.textContent = "Waiting for hardware";
      }
      if (noteEl && hw.ir_status) {
        noteEl.textContent = hw.ir_status;
      }
    }
  } catch (err) {
    console.error("Hardware poll error:", err);
  }
}

// Initialize dashboard
document.addEventListener("DOMContentLoaded", () => {
  updateTwin();
  pollHardware();
  setInterval(pollHardware, 3000);
});
