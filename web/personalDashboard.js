/**
 * Gender-Based Personalized Health Dashboard, Menstrual Cycle Calendar,
 * Visual Charts, Onboarding & Privacy Controls for SYNERA BodyTwin.
 */

const $ = id => document.getElementById(id);

function escapeHtml(text) {
    return String(text ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}

function isoDate(year, monthZeroIndexed, day) {
    const mm = String(monthZeroIndexed + 1).padStart(2, "0");
    const dd = String(day).padStart(2, "0");
    return `${year}-${mm}-${dd}`;
}

function addDaysIso(dateStr, days) {
    const [y, m, d] = dateStr.split("-").map(Number);
    const dt = new Date(Date.UTC(y, m - 1, d + days));
    return dt.toISOString().slice(0, 10);
}

function expandRangeSet(startStr, endStr, set) {
    if (!startStr || !endStr) return;
    let cur = startStr;
    for (let guard = 0; guard < 45 && cur <= endStr; guard++) {
        set.add(cur);
        cur = addDaysIso(cur, 1);
    }
}

export function createPersonalDashboard({ apiRequest, getTwin, getState, onAlertsUpdated }) {
    let profileData = null;
    let dashboardData = null;
    let selectedOnboardGender = null;

    const today = new Date();
    let calYear = today.getFullYear();
    let calMonth = today.getMonth();

    // --------------------------------------------------------
    // Onboarding & Profile Modals
    // --------------------------------------------------------

    function openOnboarding() {
        const modal = $("onboardingModal");
        if (!modal) return;
        selectedOnboardGender = null;
        document.querySelectorAll("#onboardGenderGroup .gender-option").forEach(btn => {
            btn.classList.remove("selected");
        });
        const saveBtn = $("onboardSaveBtn");
        if (saveBtn) saveBtn.disabled = true;
        modal.hidden = false;
    }

    function closeOnboarding() {
        const modal = $("onboardingModal");
        if (modal) modal.hidden = true;
    }

    function openProfileModal() {
        const modal = $("profileModal");
        if (!modal || !profileData) return;
        const genderSel = $("editGender");
        const nameInput = $("editName");
        const ageInput = $("editAge");

        if (genderSel) genderSel.value = profileData.gender || "prefer_not_to_say";
        if (nameInput) nameInput.value = profileData.display_name || "";
        if (ageInput) ageInput.value = profileData.age ?? "";
        modal.hidden = false;
    }

    function closeProfileModal() {
        const modal = $("profileModal");
        if (modal) modal.hidden = true;
    }

    document.querySelectorAll("#onboardGenderGroup .gender-option").forEach(btn => {
        btn.addEventListener("click", () => {
            selectedOnboardGender = btn.dataset.gender;
            document.querySelectorAll("#onboardGenderGroup .gender-option").forEach(b => {
                b.classList.toggle("selected", b === btn);
            });
            const saveBtn = $("onboardSaveBtn");
            if (saveBtn) saveBtn.disabled = false;
        });
    });

    $("onboardSaveBtn")?.addEventListener("click", async () => {
        if (!selectedOnboardGender) return;
        const payload = {
            gender: selectedOnboardGender,
            onboarded: true,
            display_name: ($("onboardName")?.value || "").trim() || null,
            age: $("onboardAge")?.value ? Number($("onboardAge").value) : null
        };
        await saveProfileUpdate(payload);
        closeOnboarding();
    });

    $("profileBtn")?.addEventListener("click", openProfileModal);
    $("editProfileInlineBtn")?.addEventListener("click", openProfileModal);
    $("closeProfileModal")?.addEventListener("click", closeProfileModal);

    $("profileSettingsForm")?.addEventListener("submit", async event => {
        event.preventDefault();
        const payload = {
            gender: $("editGender")?.value || "prefer_not_to_say",
            onboarded: true,
            display_name: ($("editName")?.value || "").trim(),
            age: $("editAge")?.value ? Number($("editAge").value) : null
        };
        await saveProfileUpdate(payload);
        closeProfileModal();
    });

    $("clearDataBtn")?.addEventListener("click", async () => {
        if (!window.confirm("Delete all stored personal, menstrual, and metric data? This cannot be undone.")) {
            return;
        }
        try {
            const res = await apiRequest("/profile", { method: "DELETE" });
            applyResponse(res);
            closeProfileModal();
            openOnboarding();
        } catch (err) {
            console.error("Failed to clear profile data:", err);
        }
    });

    // --------------------------------------------------------
    // Female Settings, Period & Symptom Forms
    // --------------------------------------------------------

    $("femaleSettingsForm")?.addEventListener("submit", async event => {
        event.preventDefault();
        const payload = {
            lmp_date: $("fLmpInput")?.value || null,
            cycle_length: Number($("fCycleLenInput")?.value || 28),
            period_duration: Number($("fDurationInput")?.value || 5),
            reminder_days_before: Number($("fReminderDaysInput")?.value ?? 3),
            show_fertile_window: Boolean($("fFertileToggle")?.checked)
        };
        await saveProfileUpdate(payload);
    });

    $("logPeriodForm")?.addEventListener("submit", async event => {
        event.preventDefault();
        const startDate = $("pStartDate")?.value;
        if (!startDate) return;

        try {
            const res = await apiRequest("/cycle/period", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    start_date: startDate,
                    duration: Number($("pDuration")?.value || 5),
                    flow: $("pFlow")?.value || "moderate",
                    note: ($("pNote")?.value || "").trim()
                })
            });
            if ($("pNote")) $("pNote").value = "";
            applyResponse(res);
        } catch (err) {
            console.error("Failed to log period:", err);
        }
    });

    $("symptomForm")?.addEventListener("submit", async event => {
        event.preventDefault();
        const logDate = $("sDate")?.value;
        if (!logDate) return;

        const checked = Array.from(
            document.querySelectorAll("#symptomCheckboxes input[type='checkbox']:checked")
        ).map(el => el.value);

        try {
            const res = await apiRequest("/cycle/symptom", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    date: logDate,
                    symptoms: checked,
                    flow: $("sFlow")?.value || "none",
                    note: ($("sNote")?.value || "").trim()
                })
            });
            document.querySelectorAll("#symptomCheckboxes input[type='checkbox']").forEach(el => {
                el.checked = false;
            });
            if ($("sNote")) $("sNote").value = "";
            applyResponse(res);
        } catch (err) {
            console.error("Failed to log symptoms:", err);
        }
    });

    // --------------------------------------------------------
    // Male / General Metrics Form
    // --------------------------------------------------------

    $("maleMetricsForm")?.addEventListener("submit", async event => {
        event.preventDefault();
        const payload = {
            height_cm: $("mHeightInput")?.value ? Number($("mHeightInput").value) : null,
            weight_kg: $("mWeightInput")?.value ? Number($("mWeightInput").value) : null,
            systolic_bp: $("mSysInput")?.value ? Number($("mSysInput").value) : null,
            diastolic_bp: $("mDiaInput")?.value ? Number($("mDiaInput").value) : null,
            activity_goal_steps: $("mStepGoalInput")?.value ? Number($("mStepGoalInput").value) : 8000,
            sleep_goal_hrs: $("mSleepGoalInput")?.value ? Number($("mSleepGoalInput").value) : 7.5
        };
        await saveProfileUpdate(payload);
    });

    // Calendar navigation
    $("calPrev")?.addEventListener("click", () => {
        calMonth -= 1;
        if (calMonth < 0) {
            calMonth = 11;
            calYear -= 1;
        }
        renderCycleCalendar();
    });

    $("calNext")?.addEventListener("click", () => {
        calMonth += 1;
        if (calMonth > 11) {
            calMonth = 0;
            calYear += 1;
        }
        renderCycleCalendar();
    });

    // --------------------------------------------------------
    // API & Rendering
    // --------------------------------------------------------

    async function saveProfileUpdate(payload) {
        try {
            const res = await apiRequest("/profile", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            applyResponse(res);
        } catch (err) {
            console.error("Profile update failed:", err);
        }
    }

    function applyResponse(res) {
        if (!res) return;
        profileData = res.profile;
        dashboardData = res.dashboard;
        renderAll();
    }

    async function refresh() {
        try {
            const res = await apiRequest("/profile");
            applyResponse(res);
            if (!res.profile?.onboarded) {
                openOnboarding();
            }
        } catch (err) {
            console.error("Could not load profile:", err);
        }
    }

    function renderAll() {
        if (!profileData || !dashboardData) return;

        const gender = profileData.gender;
        const greeting = profileData.display_name ? `${profileData.display_name}'s ` : "";

        // Header chip & dynamic nav link
        const badgeIcon = $("profileBadgeIcon");
        const badgeLabel = $("profileBadgeLabel");
        const navPersonal = $("navPersonal");

        if (gender === "female") {
            if (badgeIcon) badgeIcon.textContent = "♀";
            if (badgeLabel) badgeLabel.textContent = profileData.display_name || "Female";
            if (navPersonal) {
                navPersonal.hidden = false;
                navPersonal.textContent = "Menstrual Hub";
                navPersonal.href = "#femaleSection";
            }
            if ($("personalTitle")) $("personalTitle").textContent = `${greeting}Female Health Overview`;
        } else if (gender === "male") {
            if (badgeIcon) badgeIcon.textContent = "♂";
            if (badgeLabel) badgeLabel.textContent = profileData.display_name || "Male";
            if (navPersonal) {
                navPersonal.hidden = false;
                navPersonal.textContent = "Men's Health";
                navPersonal.href = "#maleSection";
            }
            if ($("personalTitle")) $("personalTitle").textContent = `${greeting}Male Health Overview`;
        } else {
            if (badgeIcon) badgeIcon.textContent = "◎";
            if (badgeLabel) badgeLabel.textContent = profileData.display_name || "General";
            if (navPersonal) {
                navPersonal.hidden = false;
                navPersonal.textContent = "Personal Health";
                navPersonal.href = "#maleSection";
            }
            if ($("personalTitle")) $("personalTitle").textContent = `${greeting}General Health Overview`;
        }

        // Toggle gender-specific sections
        const femaleSec = $("femaleSection");
        const maleSec = $("maleSection");

        if (gender === "female") {
            if (femaleSec) femaleSec.hidden = false;
            if (maleSec) maleSec.hidden = true;
            renderFemaleSection();
        } else {
            if (femaleSec) femaleSec.hidden = true;
            if (maleSec) maleSec.hidden = false;
            if ($("maleSectionEyebrow")) {
                $("maleSectionEyebrow").textContent =
                    gender === "male" ? "MALE HEALTH MONITORING" : "GENERAL HEALTH MONITORING";
            }
            if ($("maleSectionTitle")) {
                $("maleSectionTitle").textContent =
                    gender === "male"
                        ? "Cardiovascular, Activity & Body Metrics"
                        : "General Vitals, Activity & Body Metrics";
            }
            renderMaleOrGeneralSection(gender === "male" ? dashboardData.male : dashboardData.general);
        }

        renderReminders();
        renderPersonalizedInsights();
        renderSystemsChart();
        onAlertsUpdated?.();
    }

    function renderReminders() {
        const box = $("remindersList");
        if (!box || !dashboardData) return;

        const reminders = dashboardData.reminders || [];
        box.innerHTML = "";
        box.hidden = reminders.length === 0;

        reminders.forEach(item => {
            const card = document.createElement("div");
            card.className = `reminder-banner ${item.type === "reminder" ? "accent" : "info"}`;
            card.innerHTML = `
                <div class="rem-icon">${item.type === "reminder" ? "🔔" : "💡"}</div>
                <div>
                    <strong>${escapeHtml(item.title)}</strong>
                    <p>${escapeHtml(item.message)}</p>
                </div>
            `;
            box.appendChild(card);
        });
    }

    function renderPersonalizedInsights() {
        const list = $("personalInsightsList");
        if (!list || !dashboardData) return;
        const items = dashboardData.insights || [];
        list.innerHTML = items.length
            ? items.map(text => `<li>${escapeHtml(text)}</li>`).join("")
            : "<li>Add daily logs or profile details to see personalized guidance.</li>";
    }

    function renderSystemsChart() {
        const wrap = $("systemsChart");
        const twin = getTwin?.();
        if (!wrap || !twin) return;

        const keys = [
            ["heart", "Heart"],
            ["lungs", "Lungs"],
            ["brain", "Brain"],
            ["spine", "Spine"],
            ["muscles", "Muscles"],
            ["gut", "Digestion"]
        ];
        const colorMap = { green: "#36dbc1", yellow: "#ffc66b", red: "#ff6477" };

        const rows = keys.map(([k, label], idx) => {
            const item = twin[k] || { score: 0, color: "green" };
            const y = idx * 34 + 10;
            const w = Math.max(4, Math.round((item.score / 100) * 230));
            const fill = colorMap[item.color] || "#36dbc1";
            return `
                <text x="0" y="${y + 15}" fill="#8fa6b8" font-size="12" font-family="DM Sans, sans-serif">${label}</text>
                <rect x="82" y="${y + 4}" width="230" height="14" rx="7" fill="rgba(255,255,255,0.06)"/>
                <rect x="82" y="${y + 4}" width="${w}" height="14" rx="7" fill="${fill}"/>
                <text x="322" y="${y + 15}" fill="#eef6fa" font-size="12" font-weight="700" font-family="Space Grotesk, sans-serif">${item.score}</text>
            `;
        }).join("");

        wrap.innerHTML = `<svg viewBox="0 0 360 215" class="chart-svg">${rows}</svg>`;
    }

    // --------------------------------------------------------
    // Female Section Rendering
    // --------------------------------------------------------

    function renderFemaleSection() {
        const f = dashboardData?.female;
        const settings = profileData?.female_settings || {};
        if (!f) return;

        // Populate form defaults
        if ($("fLmpInput") && settings.lmp_date) $("fLmpInput").value = settings.lmp_date;
        if ($("fCycleLenInput")) $("fCycleLenInput").value = settings.cycle_length || 28;
        if ($("fDurationInput")) $("fDurationInput").value = settings.period_duration || 5;
        if ($("fReminderDaysInput")) $("fReminderDaysInput").value = settings.reminder_days_before ?? 3;
        if ($("fFertileToggle")) $("fFertileToggle").checked = settings.show_fertile_window !== false;

        const todayIso = new Date().toISOString().slice(0, 10);
        if ($("pStartDate") && !$("pStartDate").value) $("pStartDate").value = todayIso;
        if ($("sDate") && !$("sDate").value) $("sDate").value = todayIso;

        // KPI cards
        if ($("fLmpValue")) $("fLmpValue").textContent = f.effective_lmp || "Not set";
        if ($("fNextPeriodValue")) $("fNextPeriodValue").textContent = f.estimated_next_start || "Set LMP date";

        const countBadge = $("fCountdownBadge");
        if (countBadge) {
            if (f.days_until_next === null || f.days_until_next === undefined) {
                countBadge.textContent = "Estimated (LMP needed)";
            } else if (f.days_until_next === 0) {
                countBadge.textContent = "Estimated today";
            } else if (f.days_until_next > 0) {
                countBadge.textContent = `Estimated · in ${f.days_until_next} day(s)`;
            } else {
                countBadge.textContent = `Estimated · ${Math.abs(f.days_until_next)}d ago`;
            }
        }

        if ($("fRegularityValue")) $("fRegularityValue").textContent = f.regularity_status;
        if ($("fAvgCycleText")) {
            $("fAvgCycleText").textContent = f.observed_average_cycle
                ? `Avg ${f.observed_average_cycle}d · Variation ${f.cycle_variation_days}d`
                : `Using ${f.effective_cycle_length}d baseline`;
        }
        if ($("cycleRegularityDetail")) $("cycleRegularityDetail").textContent = f.regularity_detail;

        const fertileCard = $("fFertileCard");
        const fertileLegend = $("calFertileLegend");
        if (f.fertile_window) {
            if (fertileCard) fertileCard.hidden = false;
            if (fertileLegend) fertileLegend.hidden = false;
            if ($("fFertileValue")) {
                $("fFertileValue").textContent = `${f.fertile_window.start_date.slice(5)} → ${f.fertile_window.end_date.slice(5)}`;
            }
            if ($("fOvulationText")) {
                $("fOvulationText").textContent = `Est. ovulation: ${f.fertile_window.ovulation_date}`;
            }
        } else {
            if (fertileCard) fertileCard.hidden = !settings.show_fertile_window;
            if (fertileLegend) fertileLegend.hidden = !settings.show_fertile_window;
            if ($("fFertileValue")) $("fFertileValue").textContent = settings.show_fertile_window ? "Set LMP date" : "Hidden";
        }

        renderCycleCalendar();
        renderCycleVariationChart(f);
        renderSymptomChart(f);
        renderCycleHistoryList(f);
    }

    function renderCycleCalendar() {
        const container = $("cycleCalendar");
        const f = dashboardData?.female;
        if (!container || !f) return;

        const monthNames = [
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December"
        ];
        if ($("calMonthLabel")) $("calMonthLabel").textContent = `${monthNames[calMonth]} ${calYear}`;

        const actualDays = new Set();
        (f.logged_periods || []).forEach(p => {
            const dur = Math.max(1, Number(p.duration || f.period_duration || 5));
            const end = addDaysIso(p.start_date, dur - 1);
            expandRangeSet(p.start_date, end, actualDays);
        });
        if (actualDays.size === 0 && f.effective_lmp) {
            const end = addDaysIso(f.effective_lmp, Math.max(1, Number(f.period_duration || 5)) - 1);
            expandRangeSet(f.effective_lmp, end, actualDays);
        }

        const estimatedDays = new Set();
        const fertileDays = new Set();
        const ovulationDays = new Set();
        (f.estimated_cycles || []).forEach(c => {
            expandRangeSet(c.start_date, c.end_date, estimatedDays);
            if (c.fertile_start && c.fertile_end) {
                expandRangeSet(c.fertile_start, c.fertile_end, fertileDays);
            }
            if (c.ovulation_date) {
                ovulationDays.add(c.ovulation_date);
            }
        });

        const symptomDays = new Set((f.recent_symptoms || []).map(s => s.date));

        const firstDay = new Date(calYear, calMonth, 1).getDay();
        const daysInMonth = new Date(calYear, calMonth + 1, 0).getDate();
        const todayStr = new Date().toISOString().slice(0, 10);

        container.innerHTML = "";

        for (let blank = 0; blank < firstDay; blank++) {
            const pad = document.createElement("div");
            pad.className = "cal-day empty";
            container.appendChild(pad);
        }

        for (let day = 1; day <= daysInMonth; day++) {
            const dStr = isoDate(calYear, calMonth, day);
            const cell = document.createElement("button");
            cell.type = "button";
            cell.className = "cal-day";
            cell.textContent = String(day);

            const tags = [];
            if (dStr === todayStr) cell.classList.add("today");

            if (actualDays.has(dStr)) {
                cell.classList.add("actual");
                tags.push("Actual / logged period");
            } else if (estimatedDays.has(dStr)) {
                cell.classList.add("estimated");
                tags.push("Estimated period date");
            } else if (ovulationDays.has(dStr)) {
                cell.classList.add("ovulation");
                tags.push("Estimated ovulation");
            } else if (fertileDays.has(dStr)) {
                cell.classList.add("fertile");
                tags.push("Estimated fertile window");
            }

            if (symptomDays.has(dStr)) {
                cell.classList.add("has-symptom");
                tags.push("Symptom logged");
            }

            cell.title = tags.length ? `${dStr}: ${tags.join(" · ")}` : dStr;
            cell.addEventListener("click", () => {
                if ($("sDate")) $("sDate").value = dStr;
                if ($("pStartDate")) $("pStartDate").value = dStr;
            });

            container.appendChild(cell);
        }
    }

    function renderCycleVariationChart(f) {
        const wrap = $("cycleVariationChart");
        if (!wrap) return;
        const history = f.cycle_history || [];

        if (history.length === 0) {
            wrap.innerHTML = `<p class="muted empty-chart">Log at least 2 actual periods to visualize cycle length variations over time.</p>`;
            return;
        }

        const items = history.slice(-8);
        const maxLen = Math.max(40, ...items.map(i => i.length_days));
        const colW = 300 / Math.max(1, items.length);

        const bars = items.map((c, idx) => {
            const barH = Math.max(12, Math.round((c.length_days / maxLen) * 95));
            const x = 35 + idx * colW + colW * 0.2;
            const y = 115 - barH;
            const bw = Math.max(14, colW * 0.55);
            const normal = c.length_days >= 21 && c.length_days <= 35;
            const fill = normal ? "#36dbc1" : "#ffc66b";
            return `
                <rect x="${x.toFixed(1)}" y="${y}" width="${bw.toFixed(1)}" height="${barH}" rx="4" fill="${fill}"/>
                <text x="${(x + bw / 2).toFixed(1)}" y="${y - 5}" text-anchor="middle" fill="#eef6fa" font-size="11" font-weight="700">${c.length_days}d</text>
                <text x="${(x + bw / 2).toFixed(1)}" y="133" text-anchor="middle" fill="#8fa6b8" font-size="10">${c.start_date.slice(5)}</text>
            `;
        }).join("");

        wrap.innerHTML = `<svg viewBox="0 0 360 145" class="chart-svg">${bars}</svg>`;
    }

    function renderSymptomChart(f) {
        const wrap = $("symptomChart");
        if (!wrap) return;
        const counts = f.symptom_counts || {};
        const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]).slice(0, 6);

        if (entries.length === 0) {
            wrap.innerHTML = `<p class="muted empty-chart">No symptoms logged in the past 35 days.</p>`;
            return;
        }

        const maxCount = Math.max(1, ...entries.map(e => e[1]));
        const rows = entries.map(([sym, count], idx) => {
            const y = idx * 28 + 8;
            const w = Math.max(12, Math.round((count / maxCount) * 185));
            const warn = sym === "fainting" ? "#ff6477" : ["severe_pain", "heavy_bleeding", "irregular_bleeding"].includes(sym) ? "#ffc66b" : "#36dbc1";
            return `
                <text x="0" y="${y + 13}" fill="#8fa6b8" font-size="11">${escapeHtml(sym.replace(/_/g, " "))}</text>
                <rect x="125" y="${y + 3}" width="185" height="12" rx="6" fill="rgba(255,255,255,0.06)"/>
                <rect x="125" y="${y + 3}" width="${w}" height="12" rx="6" fill="${warn}"/>
                <text x="320" y="${y + 13}" fill="#eef6fa" font-size="11" font-weight="700">${count}x</text>
            `;
        }).join("");

        wrap.innerHTML = `<svg viewBox="0 0 360 ${entries.length * 28 + 14}" class="chart-svg">${rows}</svg>`;
    }

    function renderCycleHistoryList(f) {
        const list = $("cycleHistoryList");
        if (!list) return;
        list.innerHTML = "";

        const periods = [...(f.logged_periods || [])].reverse().slice(0, 5);
        if (periods.length === 0) {
            list.innerHTML = `<p class="muted">No actual periods logged yet.</p>`;
            return;
        }

        periods.forEach(p => {
            const row = document.createElement("div");
            row.className = "history-row";
            row.innerHTML = `
                <div>
                    <strong>${escapeHtml(p.start_date)}</strong>
                    <span>${p.duration} days · ${escapeHtml(p.flow.replace(/_/g, " "))} flow${p.note ? " · " + escapeHtml(p.note) : ""}</span>
                </div>
                <button type="button" class="del-btn" title="Remove entry">✕</button>
            `;
            row.querySelector(".del-btn")?.addEventListener("click", async () => {
                try {
                    const res = await apiRequest(`/cycle/period/${encodeURIComponent(p.id)}`, { method: "DELETE" });
                    applyResponse(res);
                } catch (err) {
                    console.error("Could not remove period entry:", err);
                }
            });
            list.appendChild(row);
        });
    }

    // --------------------------------------------------------
    // Male / General Section Rendering
    // --------------------------------------------------------

    function renderMaleOrGeneralSection(metrics) {
        if (!metrics) return;
        const state = getState?.() || {};

        if ($("mHeightInput") && metrics.height_cm) $("mHeightInput").value = metrics.height_cm;
        if ($("mWeightInput") && metrics.weight_kg) $("mWeightInput").value = metrics.weight_kg;
        if ($("mSysInput") && metrics.systolic_bp) $("mSysInput").value = metrics.systolic_bp;
        if ($("mDiaInput") && metrics.diastolic_bp) $("mDiaInput").value = metrics.diastolic_bp;
        if ($("mStepGoalInput")) $("mStepGoalInput").value = metrics.activity_goal_steps || 8000;
        if ($("mSleepGoalInput")) $("mSleepGoalInput").value = metrics.sleep_goal_hrs || 7.5;

        if ($("mHrValue")) $("mHrValue").textContent = state.hr ? `${state.hr} BPM` : "-- BPM";
        if ($("mBpValue")) {
            $("mBpValue").textContent =
                metrics.systolic_bp && metrics.diastolic_bp
                    ? `${metrics.systolic_bp}/${metrics.diastolic_bp} mmHg`
                    : "Not logged";
        }
        if ($("mBpStatus")) $("mBpStatus").textContent = metrics.bp_status || "Manual entry";
        if ($("mBmiValue")) $("mBmiValue").textContent = metrics.bmi !== null ? String(metrics.bmi) : "Incomplete";
        if ($("mBmiContext")) $("mBmiContext").textContent = metrics.bmi_context || "Enter height & weight";

        const steps = state.steps ?? 0;
        const sleep = state.sleep ?? 0;
        if ($("mActivityValue")) $("mActivityValue").textContent = `${steps} steps · ${sleep}h`;
        if ($("mGoalStatus")) {
            $("mGoalStatus").textContent = `Goal: ${metrics.activity_goal_steps} steps · ${metrics.sleep_goal_hrs}h sleep`;
        }

        renderMaleCharts(metrics, state);
    }

    function renderMaleCharts(metrics, state) {
        const progWrap = $("maleProgressChart");
        const trendWrap = $("maleTrendChart");

        if (progWrap) {
            const stepPct = Math.min(100, Math.round(((state.steps || 0) / Math.max(1, metrics.activity_goal_steps || 8000)) * 100));
            const sleepPct = Math.min(100, Math.round(((state.sleep || 0) / Math.max(1, metrics.sleep_goal_hrs || 7.5)) * 100));
            const waterPct = Math.min(100, Math.round(((state.water || 0) / 3.0) * 100));

            const bars = [
                ["Steps Goal", stepPct, `${state.steps || 0}/${metrics.activity_goal_steps || 8000}`, "#36dbc1"],
                ["Sleep Goal", sleepPct, `${state.sleep || 0}/${metrics.sleep_goal_hrs || 7.5}h`, "#55aaff"],
                ["Hydration", waterPct, `${state.water || 0}/3 L`, "#36dbc1"]
            ].map(([lbl, pct, val, col], idx) => {
                const y = idx * 36 + 10;
                const w = Math.max(4, Math.round((pct / 100) * 185));
                return `
                    <text x="0" y="${y + 15}" fill="#8fa6b8" font-size="11">${lbl}</text>
                    <rect x="90" y="${y + 4}" width="185" height="13" rx="6.5" fill="rgba(255,255,255,0.06)"/>
                    <rect x="90" y="${y + 4}" width="${w}" height="13" rx="6.5" fill="${col}"/>
                    <text x="284" y="${y + 15}" fill="#eef6fa" font-size="11" font-weight="700">${escapeHtml(val)}</text>
                `;
            }).join("");

            progWrap.innerHTML = `<svg viewBox="0 0 360 124" class="chart-svg">${bars}</svg>`;
        }

        if (trendWrap) {
            const wh = metrics.weight_history || [];
            if (wh.length === 0) {
                trendWrap.innerHTML = `<p class="muted empty-chart">Save weight readings to track weight &amp; BMI trends over time.</p>`;
            } else {
                const recent = wh.slice(-8);
                const maxW = Math.max(...recent.map(r => r.weight_kg), 1);
                const minW = Math.min(...recent.map(r => r.weight_kg)) - 5;
                const span = Math.max(5, maxW - minW);
                const colW = 290 / Math.max(1, recent.length);

                const bars = recent.map((pt, idx) => {
                    const h = Math.max(14, Math.round(((pt.weight_kg - minW) / span) * 75));
                    const x = 35 + idx * colW + colW * 0.2;
                    const y = 96 - h;
                    const bw = Math.max(14, colW * 0.55);
                    return `
                        <rect x="${x.toFixed(1)}" y="${y}" width="${bw.toFixed(1)}" height="${h}" rx="4" fill="#55aaff"/>
                        <text x="${(x + bw / 2).toFixed(1)}" y="${y - 5}" text-anchor="middle" fill="#eef6fa" font-size="10" font-weight="700">${pt.weight_kg}kg</text>
                        <text x="${(x + bw / 2).toFixed(1)}" y="114" text-anchor="middle" fill="#8fa6b8" font-size="9">${pt.date.slice(5)}</text>
                    `;
                }).join("");

                trendWrap.innerHTML = `<svg viewBox="0 0 360 124" class="chart-svg">${bars}</svg>`;
            }
        }
    }

    return {
        refresh,
        renderSystemsChart,
        getDashboard: () => dashboardData
    };
}
