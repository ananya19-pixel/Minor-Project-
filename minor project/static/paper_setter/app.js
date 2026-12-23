/**
 * ExamForge Frontend Application (Django REST + Vanilla JS)
 */
const app = (() => {
  const state = {
    authenticated: false,
    trial_active: false,
    trial_papers_used: 0,
    trial_limit: 2,
    profile: null,
    subjects: [],
    papers: [],
    blueprints: [],
    question_bank_count: 0,
    activePaper: null,
    wizardStep: 1,
    stagedFiles: [],
    feedbackRating: 5,
    lastExportFormat: "PDF",
  };

  function getCookie(name) {
    const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
    return match ? decodeURIComponent(match[2]) : "";
  }

  async function api(url, options = {}) {
    const opts = { credentials: "same-origin", ...options };
    const headers = new Headers(opts.headers || {});
    if (!(opts.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    if (opts.method && opts.method !== "GET") {
      headers.set("X-CSRFToken", getCookie("csrftoken"));
    }
    opts.headers = headers;

    const resp = await fetch(url, opts);
    const contentType = resp.headers.get("content-type") || "";
    const data = contentType.includes("application/json") ? await resp.json() : {};
    if (!resp.ok) {
      const err = new Error(data.error || data.message || `Request failed (${resp.status})`);
      err.status = resp.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function toast(msg, type = "info") {
    const wrap = document.getElementById("toast-container");
    const el = document.createElement("div");
    const colors = {
      info: "bg-slate-900 text-white",
      success: "bg-emerald-700 text-white",
      error: "bg-rose-700 text-white",
      warn: "bg-amber-600 text-white",
    };
    el.className = `pointer-events-auto px-4 py-3 rounded-xl shadow-lg text-xs font-semibold transition ${colors[type] || colors.info}`;
    el.textContent = msg;
    wrap.appendChild(el);
    setTimeout(() => el.remove(), 4000);
  }

  async function init() {
    await refreshState();
    const path = window.location.pathname;
    if (state.authenticated) {
      showWorkspace();
      if (path.includes("blueprints")) switchTab("blueprints");
      else if (path.includes("profile")) switchTab("profile");
      else if (path.includes("question-bank")) switchTab("bank");
      else if (path.includes("wizard") && state.papers.length) await openPaper(state.papers[0].id, "wizard", 1);
      else if (path.includes("preview") && state.papers.length) await openPaper(state.papers[0].id, "preview");
      else switchTab("dashboard");
    } else if (state.trial_active) {
      showWorkspace();
      if (path.includes("question-bank")) switchTab("bank");
      else if (path.includes("preview") && state.papers.length) await openPaper(state.papers[0].id, "preview");
      else if (state.papers.length) await openPaper(state.papers[0].id, "wizard", 1);
      else await createNewPaper(true, 1);
    } else {
      showWelcome();
    }
  }

  async function refreshState() {
    const data = await api("/api/state/");
    Object.assign(state, data);
    populateSubjectDropdowns();
    renderWorkspaceHeader();
    renderDashboard();
    renderBlueprints();
  }

  function showWelcome() {
    document.getElementById("view-welcome").classList.remove("hidden-view");
    document.getElementById("view-auth").classList.add("hidden-view");
    document.getElementById("view-workspace").classList.add("hidden-view");
  }

  function openAuth(mode = "register") {
    document.getElementById("view-welcome").classList.add("hidden-view");
    document.getElementById("view-workspace").classList.add("hidden-view");
    document.getElementById("view-auth").classList.remove("hidden-view");
    switchAuthTab(mode);
  }

  function switchAuthTab(mode) {
    const isReg = mode === "register";
    document.getElementById("form-register").classList.toggle("hidden-view", !isReg);
    document.getElementById("form-login").classList.toggle("hidden-view", isReg);
    document.getElementById("tab-auth-register").className = isReg
      ? "pb-3 px-4 text-sm font-semibold border-b-2 border-brand-800 text-brand-900"
      : "pb-3 px-4 text-sm font-semibold border-b-2 border-transparent text-slate-500 hover:text-slate-800";
    document.getElementById("tab-auth-login").className = !isReg
      ? "pb-3 px-4 text-sm font-semibold border-b-2 border-brand-800 text-brand-900"
      : "pb-3 px-4 text-sm font-semibold border-b-2 border-transparent text-slate-500 hover:text-slate-800";
  }

  function handleDashboardNav() {
    if (state.authenticated) {
      showWorkspace();
      switchTab("dashboard");
    } else {
      toast("Dashboard and Blueprints are available only for registered faculty accounts. Please sign in or create an account.", "warn");
      openAuth("login");
    }
  }

  function handleBrandClick() {
    if (state.authenticated) switchTab("dashboard");
    else switchTab("wizard");
  }

  async function startTrial() {
    try {
      await api("/api/trial/start/", { method: "POST" });
      await refreshState();
      showWorkspace();
      if (state.papers.length) {
        await openPaper(state.papers[0].id, "wizard", 1);
      } else {
        await createNewPaper(true, 1);
      }
      toast("Free Trial activated (up to 2 papers). Configure your exam structure to begin.", "success");
    } catch (e) {
      toast(e.message, "error");
    }
  }

  async function submitRegister(ev) {
    ev.preventDefault();
    const fd = new FormData(ev.target);
    const payload = Object.fromEntries(fd.entries());
    try {
      await api("/api/auth/register/", { method: "POST", body: JSON.stringify(payload) });
      await refreshState();
      showWorkspace();
      switchTab("dashboard");
      toast("Faculty account created!", "success");
    } catch (e) {
      toast(e.message, "error");
    }
  }

  async function submitLogin(ev) {
    ev.preventDefault();
    const fd = new FormData(ev.target);
    const payload = Object.fromEntries(fd.entries());
    try {
      await api("/api/auth/login/", { method: "POST", body: JSON.stringify(payload) });
      await refreshState();
      showWorkspace();
      switchTab("dashboard");
      toast("Signed in successfully.", "success");
    } catch (e) {
      toast(e.message, "error");
    }
  }

  async function logout() {
    await api("/api/auth/logout/", { method: "POST" });
    state.activePaper = null;
    await refreshState();
    showWelcome();
    toast("Signed out.", "info");
  }

  function showWorkspace() {
    document.getElementById("view-welcome").classList.add("hidden-view");
    document.getElementById("view-auth").classList.add("hidden-view");
    document.getElementById("view-workspace").classList.remove("hidden-view");
  }

  function renderWorkspaceHeader() {
    if (!state.profile) return;
    document.getElementById("user-initials-btn").textContent = state.profile.initials || "EF";
    document.getElementById("dash-welcome-name").textContent = `Welcome, ${state.profile.full_name}`;
    document.getElementById("dash-welcome-sub").textContent = `${state.profile.designation}, ${state.profile.department} • ${state.profile.institution}`;
    document.getElementById("dash-term").textContent = `Academic Term: ${state.profile.academic_term}`;

    const isReg = !!state.authenticated;
    ["nav-tab-dashboard", "nav-tab-blueprints", "nav-tab-profile"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.classList.toggle("hidden-view", !isReg);
    });
    const bankDashBtn = document.getElementById("btn-bank-dash");
    if (bankDashBtn) bankDashBtn.classList.toggle("hidden-view", !isReg);

    const upgradeBtn = document.getElementById("btn-upgrade-account");
    if (upgradeBtn) upgradeBtn.classList.toggle("hidden", isReg);

    const saveFinalBtn = document.getElementById("btn-save-paper-dash");
    if (saveFinalBtn) {
      saveFinalBtn.innerHTML = isReg
        ? `<span class="material-symbols-outlined text-[18px]">save</span> Save Paper to Dashboard`
        : `<span class="material-symbols-outlined text-[18px]">check_circle</span> Finalize Paper`;
    }

    const trialPill = document.getElementById("trial-pill");
    if (state.trial_active) {
      trialPill.className = "hidden sm:inline-flex whitespace-nowrap text-[11px] font-semibold px-2.5 py-1 rounded-full bg-amber-50 text-amber-800 border border-amber-200";
      trialPill.textContent = `Trial: ${state.trial_papers_used}/${state.trial_limit} papers`;
    } else {
      trialPill.classList.add("hidden");
      trialPill.classList.remove("sm:inline-flex");
    }
  }

  function switchTab(tabName, wizardStepNum = null) {
    if (!state.authenticated && ["dashboard", "blueprints", "profile"].includes(tabName)) {
      toast("Dashboard, Blueprints, and Profile require a registered faculty account.", "warn");
      openAuth("register");
      return;
    }

    const tabs = ["dashboard", "blueprints", "wizard", "bank", "preview", "profile"];
    for (const t of tabs) {
      document.getElementById(`tab-${t}`).classList.toggle("hidden-view", t !== tabName);
    }
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      const active = btn.dataset.tab === tabName;
      const hiddenForTrial = !state.authenticated && ["dashboard", "blueprints", "profile"].includes(btn.dataset.tab);
      btn.className = (active
        ? "nav-tab px-2.5 sm:px-4 py-2 sm:py-2.5 text-[11px] sm:text-sm font-semibold whitespace-nowrap border-b-2 border-brand-800 text-brand-900 bg-amber-50/40 rounded-t-lg transition"
        : "nav-tab px-2.5 sm:px-4 py-2 sm:py-2.5 text-[11px] sm:text-sm font-semibold whitespace-nowrap border-b-2 border-transparent text-slate-500 hover:text-slate-800 transition") +
        (hiddenForTrial ? " hidden-view" : "");
    });

    const urlMap = {
      dashboard: "/dashboard/",
      blueprints: "/blueprints/",
      wizard: "/wizard/",
      bank: "/question-bank/",
      preview: "/preview/",
      profile: "/profile/",
    };
    if (window.location.pathname !== urlMap[tabName]) {
      history.replaceState(null, "", urlMap[tabName]);
    }

    if (tabName === "wizard") {
      if (!state.activePaper) {
        if (state.papers.length) {
          openPaper(state.papers[0].id, "wizard", wizardStepNum || 1);
          return;
        }
        createNewPaper(true, wizardStepNum || 1);
        return;
      }
      setWizardStep(wizardStepNum || state.wizardStep || 1, true);
    } else if (tabName === "bank") {
      updateBankActiveBar();
      loadQuestionBank();
    } else if (tabName === "preview") {
      if (!state.activePaper && state.papers.length) {
        openPaper(state.papers[0].id, "preview");
        return;
      }
      renderPreview();
    } else if (tabName === "dashboard") {
      refreshState();
    } else if (tabName === "profile") {
      loadProfile();
    }
  }

  function populateSubjectDropdowns() {
    const subjOpts = state.subjects.map((s) => `<option value="${s.id}">${esc(s.code)} — ${esc(s.name)}</option>`).join("");
    const wizSubj = document.getElementById("wiz-subject");
    if (wizSubj) wizSubj.innerHTML = `<option value="">-- Other / Any Custom Subject (Enter Below) --</option>${subjOpts}`;
    const bankFilter = document.getElementById("bank-filter-subject");
    if (bankFilter) bankFilter.innerHTML = `<option value="">All Subjects</option>${subjOpts}`;
    const newQSubj = document.getElementById("new-q-subject");
    if (newQSubj) newQSubj.innerHTML = `<option value="">-- Use Custom Subject --</option>${subjOpts}`;
  }

  function renderDashboard() {
    document.getElementById("metric-papers").textContent = state.papers.length;
    document.getElementById("metric-papers-sub").textContent = state.papers.length
      ? `${state.papers.filter((p) => p.status === "Finalized").length} finalized • ${state.papers.filter((p) => p.status === "Draft").length} drafts`
      : "No papers yet";
    document.getElementById("metric-bank").textContent = state.question_bank_count;
    document.getElementById("metric-blueprints").textContent = state.blueprints.length;

    const tbody = document.getElementById("papers-table-body");
    if (!state.papers.length) {
      tbody.innerHTML = `<tr><td colspan="4" class="py-10 text-center text-slate-500 text-sm">No question papers created yet. Click <strong>Launch Paper Wizard</strong> above to start.</td></tr>`;
      return;
    }

    tbody.innerHTML = state.papers
      .map((p) => {
        const badge =
          p.status === "Finalized"
            ? `<span class="px-2.5 py-1 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">Finalized</span>`
            : `<span class="px-2.5 py-1 rounded-full text-[11px] font-semibold bg-amber-50 text-amber-800 border border-amber-200">Draft</span>`;
        const subj = p.subject_code ? `${esc(p.subject_code)} • ` : "";
        return `
          <tr class="hover:bg-slate-50/80 transition">
            <td class="py-3.5 px-5">
              <div class="font-semibold text-slate-900">${esc(p.title)}</div>
              <div class="text-xs text-slate-500">${subj}${p.question_count} Questions • Updated ${esc(p.updated_at)}</div>
            </td>
            <td class="py-3.5 px-4 font-semibold text-slate-700">${p.total_marks}M</td>
            <td class="py-3.5 px-4">${badge}</td>
            <td class="py-3.5 px-5 text-right whitespace-nowrap space-x-1.5">
              <button onclick="app.openPaper(${p.id}, 'wizard', 1)" class="px-2.5 py-1.5 rounded-lg bg-brand-50 text-brand-800 text-xs font-semibold hover:bg-brand-100">Open</button>
              <button onclick="app.duplicatePaper(${p.id})" class="px-2.5 py-1.5 rounded-lg bg-slate-100 text-slate-700 text-xs font-semibold hover:bg-slate-200">Duplicate</button>
              <a href="/api/papers/${p.id}/export/pdf/" class="inline-block px-2.5 py-1.5 rounded-lg bg-slate-100 text-slate-700 text-xs font-semibold hover:bg-slate-200">PDF</a>
              <button onclick="app.deletePaper(${p.id})" class="px-2.5 py-1.5 rounded-lg bg-rose-50 text-rose-700 text-xs font-semibold hover:bg-rose-100">Delete</button>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function renderBlueprints() {
    const grid = document.getElementById("blueprints-grid");
    if (!state.blueprints.length) {
      grid.innerHTML = `<div class="col-span-full bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-500">No Saved Blueprints Yet (0)</div>`;
      return;
    }
    grid.innerHTML = state.blueprints
      .map((bp) => {
        const secs = (bp.sections_config || []).length;
        return `
          <div class="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between gap-4">
            <div>
              <div class="flex items-center justify-between gap-2">
                <span class="text-[11px] font-bold uppercase px-2.5 py-0.5 rounded-full ${bp.is_preset ? "bg-brand-50 text-brand-800" : "bg-slate-100 text-slate-700"}">${bp.is_preset ? "Standard Preset" : "Custom"}</span>
                <span class="text-xs font-bold text-slate-700">${bp.total_marks}M • ${bp.duration_mins} Mins</span>
              </div>
              <h3 class="font-display font-bold text-slate-900 mt-3">${esc(bp.title)}</h3>
              <p class="text-xs text-slate-500 mt-1">${esc(bp.subject_label)} • ${secs} Sections</p>
            </div>
            <div class="flex gap-2">
              <button onclick="app.launchBlueprint(${bp.id})" class="flex-1 py-2 rounded-xl bg-brand-900 hover:bg-brand-800 text-white text-xs font-semibold">Launch in Wizard</button>
              ${!bp.is_preset ? `<button onclick="app.deleteBlueprint(${bp.id})" class="px-3 py-2 rounded-xl bg-rose-50 text-rose-700 text-xs font-semibold">Delete</button>` : ""}
            </div>
          </div>
        `;
      })
      .join("");
  }

  async function createNewPaper(openWizard = true, step = 1, customPayload = {}) {
    try {
      const res = await api("/api/papers/", {
        method: "POST",
        body: JSON.stringify(customPayload),
      });
      state.activePaper = res.paper;
      await refreshState();
      if (openWizard) {
        hydrateWizardFromPaper();
        switchTab("wizard", step);
      }
      toast("New draft paper created.", "success");
    } catch (e) {
      toast(e.message, "error");
      if (e.data && e.data.trial_limit_reached) openAuth("register");
    }
  }

  async function openPaper(paperId, targetTab = "wizard", step = 1) {
    try {
      const res = await api(`/api/papers/${paperId}/`);
      state.activePaper = res.paper;
      hydrateWizardFromPaper();
      switchTab(targetTab, step);
    } catch (e) {
      toast(e.message, "error");
    }
  }

  async function duplicatePaper(paperId) {
    try {
      await api(`/api/papers/${paperId}/duplicate/`, { method: "POST" });
      await refreshState();
      toast("Paper duplicated.", "success");
    } catch (e) {
      toast(e.message, "error");
      if (e.data && e.data.trial_limit_reached) openAuth("register");
    }
  }

  async function deletePaper(paperId) {
    try {
      await api(`/api/papers/${paperId}/`, { method: "DELETE" });
      if (state.activePaper && state.activePaper.id === paperId) state.activePaper = null;
      await refreshState();
      toast("Paper deleted.", "info");
    } catch (e) {
      toast(e.message, "error");
    }
  }

  async function launchBlueprint(bpId) {
    const bp = state.blueprints.find((b) => b.id === bpId);
    if (!bp) return;
    await createNewPaper(true, 1, {
      title: bp.title,
      subject_id: bp.subject_id,
      total_marks: bp.total_marks,
      duration_mins: bp.duration_mins,
      passing_marks: bp.passing_marks,
      negative_marking: bp.negative_marking,
      sections_config: bp.sections_config,
      difficulty_mix: bp.difficulty_weights,
    });
  }

  function openBlueprintModal() {
    document.getElementById("modal-backdrop").classList.remove("hidden-view");
    document.getElementById("modal-blueprint").classList.remove("hidden-view");
  }

  async function saveBlueprint() {
    const title = document.getElementById("bp-title").value.trim();
    const total_marks = parseInt(document.getElementById("bp-marks").value || "50", 10);
    const duration_mins = parseInt(document.getElementById("bp-duration").value || "90", 10);
    if (!title) return toast("Enter blueprint title", "warn");
    try {
      await api("/api/blueprints/", {
        method: "POST",
        body: JSON.stringify({
          title,
          total_marks,
          duration_mins,
          passing_marks: Math.round(total_marks * 0.4),
          sections_config: (state.activePaper && state.activePaper.sections_config) || [
            { name: "Section A: MCQs", question_type: "MCQ", count: 5, compulsory_count: 5, marks_per_q: 2 },
            { name: "Section B: Short Answer", question_type: "Short Answer", count: 4, compulsory_count: 4, marks_per_q: 5 },
          ],
        }),
      });
      closeModals();
      await refreshState();
      toast("Blueprint saved.", "success");
    } catch (e) {
      toast(e.message, "error");
    }
  }

  async function deleteBlueprint(bpId) {
    await api(`/api/blueprints/${bpId}/`, { method: "DELETE" });
    await refreshState();
    toast("Blueprint deleted.", "info");
  }

  // ==================== PAPER WIZARD ====================
  function validateStep1() {
    const title = document.getElementById("wiz-title").value.trim();
    const subjId = document.getElementById("wiz-subject").value;
    const subjName = document.getElementById("wiz-subject-name-custom").value.trim();
    const duration = Number(document.getElementById("wiz-duration").value || 0);
    const sections = (state.activePaper && state.activePaper.sections_config) || [];
    const errBox = document.getElementById("wiz-step1-error");

    const problems = [];
    if (!title || title === "Untitled Examination Paper") {
      problems.push("Enter a valid Exam Name.");
    }
    if (!subjId && !subjName) {
      problems.push("Select a Subject Preset or enter any Subject / Course Name.");
    }
    if (duration <= 0) {
      problems.push("Set Exam Duration (> 0 minutes).");
    }
    if (!sections.length) {
      problems.push("Add at least one exam section with marks.");
    } else {
      for (const s of sections) {
        if (!s.name || Number(s.count) < 1 || Number(s.compulsory_count ?? s.count) < 1 || Number(s.marks_per_q) < 1) {
          problems.push("Ensure every section has a title, Total Qs >= 1, Compulsory >= 1, and Marks/Q >= 1.");
          break;
        }
        if (Number(s.compulsory_count ?? s.count) > Number(s.count)) {
          problems.push(`In "${s.name}", Compulsory questions cannot exceed Total Qs.`);
          break;
        }
      }
    }

    if (problems.length) {
      const msg = "Please complete all required fields on this page before proceeding: " + problems.join(" ");
      if (errBox) {
        errBox.textContent = msg;
        errBox.classList.remove("hidden-view");
      }
      toast(problems[0], "warn");
      return false;
    }
    if (errBox) errBox.classList.add("hidden-view");
    return true;
  }

  function setWizardStep(step, skipValidation = false) {
    if (!skipValidation && step > state.wizardStep) {
      if (state.wizardStep === 1 && !validateStep1()) {
        return;
      }
      if (state.wizardStep === 3 && step === 4) {
        const totalDiff =
          Number(document.getElementById("rng-diff-easy").value) +
          Number(document.getElementById("rng-diff-medium").value) +
          Number(document.getElementById("rng-diff-hard").value);
        if (totalDiff !== 100) {
          toast("Difficulty Balance (Easy + Medium + Hard) must total 100% before continuing to Review.", "warn");
          return;
        }
      }
    }
    state.wizardStep = step;
    for (let i = 1; i <= 4; i++) {
      document.getElementById(`wizard-step-${i}`).classList.toggle("hidden-view", i !== step);
      const btn = document.getElementById(`wiz-step-btn-${i}`);
      btn.className =
        i === step
          ? "wiz-step-btn text-left p-3 rounded-xl border border-brand-700 bg-brand-50 text-brand-900 transition"
          : "wiz-step-btn text-left p-3 rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 transition";
    }
    if (step === 2) renderIngestedDocs();
    if (step === 4) renderReviewQuestions();
  }

  function onSubjectSelect() {
    const subjId = document.getElementById("wiz-subject").value;
    const found = state.subjects.find((s) => String(s.id) === String(subjId));
    if (found) {
      document.getElementById("wiz-subject-name-custom").value = found.name;
      document.getElementById("wiz-subject-custom").value = found.code;
    }
  }

  function hydrateWizardFromPaper() {
    const p = state.activePaper;
    if (!p) return;
    document.getElementById("wiz-title").value = p.title || "";
    document.getElementById("wiz-subject").value = p.subject_id || "";
    document.getElementById("wiz-subject-name-custom").value = p.subject_name || p.subject_name_custom || "";
    document.getElementById("wiz-subject-custom").value = p.subject_code || "";
    document.getElementById("wiz-term").value = p.academic_term || "Fall 2026";
    document.getElementById("wiz-date").value = p.exam_date_shift || "";
    document.getElementById("wiz-institution").value = p.institution || "";
    document.getElementById("wiz-department").value = p.department || "";
    document.getElementById("wiz-total-marks").value = p.total_marks || 0;
    document.getElementById("wiz-duration").value = p.duration_mins || 0;
    document.getElementById("wiz-passing").value = p.passing_marks || 0;
    document.getElementById("wiz-negative").checked = !!p.negative_marking;
    const errBox = document.getElementById("wiz-step1-error");
    if (errBox) errBox.classList.add("hidden-view");

    const logoPrev = document.getElementById("wiz-logo-preview");
    if (p.logo_url) {
      logoPrev.src = p.logo_url;
      logoPrev.classList.remove("hidden");
    } else {
      logoPrev.classList.add("hidden");
    }

    const diff = p.difficulty_mix || { Easy: 30, Medium: 50, Hard: 20 };
    document.getElementById("rng-diff-easy").value = diff.Easy ?? 30;
    document.getElementById("rng-diff-medium").value = diff.Medium ?? 50;
    document.getElementById("rng-diff-hard").value = diff.Hard ?? 20;
    syncSliders();

    const bm = p.bloom_mix || {};
    document.getElementById("bloom-remember").value = bm.Remember ?? 15;
    document.getElementById("bloom-understand").value = bm.Understand ?? 25;
    document.getElementById("bloom-apply").value = bm.Apply ?? 30;
    document.getElementById("bloom-analyze").value = bm.Analyze ?? 20;
    document.getElementById("bloom-evaluate").value = bm.Evaluate ?? 10;

    renderWizardSections();
    renderIngestedDocs();
    renderReviewQuestions();
  }

  function renderWizardSections() {
    const p = state.activePaper;
    if (!p) return;
    const list = document.getElementById("wiz-sections-list");
    const sections = p.sections_config || [];
    let totalMarks = 0;

    list.innerHTML = sections
      .map((s, idx) => {
        const comp = Number(s.compulsory_count ?? s.count ?? 0);
        const marks = comp * Number(s.marks_per_q || 0);
        totalMarks += marks;
        return `
          <div class="grid grid-cols-1 md:grid-cols-12 gap-2 items-end bg-slate-50 border border-slate-200 rounded-xl p-3">
            <div class="md:col-span-4">
              <label class="block text-[11px] font-semibold text-slate-600 mb-1">Section Title</label>
              <input type="text" value="${esc(s.name)}" onchange="app.updateSectionField(${idx}, 'name', this.value)" class="w-full px-3 py-1.5 rounded-lg border border-slate-300 text-xs bg-white" />
            </div>
            <div class="md:col-span-2">
              <label class="block text-[11px] font-semibold text-slate-600 mb-1">Type</label>
              <select onchange="app.updateSectionField(${idx}, 'question_type', this.value)" class="w-full px-2 py-1.5 rounded-lg border border-slate-300 text-xs bg-white">
                <option ${s.question_type === "MCQ" ? "selected" : ""}>MCQ</option>
                <option ${s.question_type === "Short Answer" ? "selected" : ""}>Short Answer</option>
                <option ${s.question_type === "Long Answer" ? "selected" : ""}>Long Answer</option>
                <option ${s.question_type === "Case-Based" ? "selected" : ""}>Case-Based</option>
              </select>
            </div>
            <div class="md:col-span-2">
              <label class="block text-[11px] font-semibold text-slate-600 mb-1">Total Qs</label>
              <input type="number" min="1" value="${s.count}" onchange="app.updateSectionField(${idx}, 'count', Number(this.value))" class="w-full px-2 py-1.5 rounded-lg border border-slate-300 text-xs bg-white" />
            </div>
            <div class="md:col-span-2">
              <label class="block text-[11px] font-semibold text-slate-600 mb-1">Compulsory</label>
              <input type="number" min="1" value="${comp}" onchange="app.updateSectionField(${idx}, 'compulsory_count', Number(this.value))" class="w-full px-2 py-1.5 rounded-lg border border-slate-300 text-xs bg-white" />
            </div>
            <div class="md:col-span-1">
              <label class="block text-[11px] font-semibold text-slate-600 mb-1">Marks/Q</label>
              <input type="number" min="1" value="${s.marks_per_q}" onchange="app.updateSectionField(${idx}, 'marks_per_q', Number(this.value))" class="w-full px-2 py-1.5 rounded-lg border border-slate-300 text-xs bg-white" />
            </div>
            <div class="md:col-span-1 flex justify-end">
              <button onclick="app.removeWizardSection(${idx})" class="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50" title="Remove">
                <span class="material-symbols-outlined text-[18px]">delete</span>
              </button>
            </div>
          </div>
        `;
      })
      .join("");

    document.getElementById("wiz-section-summary").textContent = `${sections.length} Active Sections • ${totalMarks} Marks`;
    if (sections.length) {
      document.getElementById("wiz-total-marks").value = totalMarks;
    }
  }

  function updateSectionField(idx, field, val) {
    state.activePaper.sections_config[idx][field] = val;
    renderWizardSections();
  }

  function addWizardSection() {
    if (!state.activePaper) return;
    const n = state.activePaper.sections_config.length;
    state.activePaper.sections_config.push({
      name: `Section ${String.fromCharCode(65 + n)}: New Section`,
      question_type: "Short Answer",
      count: 3,
      compulsory_count: 3,
      marks_per_q: 5,
    });
    renderWizardSections();
  }

  function removeWizardSection(idx) {
    state.activePaper.sections_config.splice(idx, 1);
    renderWizardSections();
  }

  function applyPreset(kind) {
    if (!state.activePaper) return;
    if (kind === "mid") {
      const cs401 = state.subjects.find((s) => s.code === "CS-401");
      document.getElementById("wiz-title").value = "CS-401 Mid-Semester Examination (Operating Systems)";
      if (cs401) {
        document.getElementById("wiz-subject").value = cs401.id;
        onSubjectSelect();
      }
      document.getElementById("wiz-duration").value = 90;
      document.getElementById("wiz-passing").value = 20;
      state.activePaper.sections_config = [
        { name: "Section A: Objective MCQs", question_type: "MCQ", count: 5, compulsory_count: 5, marks_per_q: 2 },
        { name: "Section B: Short Answer", question_type: "Short Answer", count: 4, compulsory_count: 4, marks_per_q: 5 },
        { name: "Section C: Long Answer", question_type: "Long Answer", count: 3, compulsory_count: 2, marks_per_q: 10 },
      ];
    } else if (kind === "end") {
      document.getElementById("wiz-title").value = "End-Semester University Examination";
      document.getElementById("wiz-subject-name-custom").value = document.getElementById("wiz-subject-name-custom").value || "Core Engineering Course";
      document.getElementById("wiz-duration").value = 180;
      document.getElementById("wiz-passing").value = 40;
      state.activePaper.sections_config = [
        { name: "Section A: Multiple Choice", question_type: "MCQ", count: 10, compulsory_count: 10, marks_per_q: 2 },
        { name: "Section B: Short Analytical", question_type: "Short Answer", count: 8, compulsory_count: 6, marks_per_q: 5 },
        { name: "Section C: Descriptive Long Answer", question_type: "Long Answer", count: 6, compulsory_count: 5, marks_per_q: 10 },
      ];
    } else {
      document.getElementById("wiz-title").value = "Untitled Examination Paper";
      document.getElementById("wiz-subject").value = "";
      document.getElementById("wiz-subject-name-custom").value = "";
      document.getElementById("wiz-subject-custom").value = "";
      document.getElementById("wiz-duration").value = 0;
      document.getElementById("wiz-passing").value = 0;
      document.getElementById("wiz-total-marks").value = 0;
      state.activePaper.sections_config = [];
    }
    const errBox = document.getElementById("wiz-step1-error");
    if (errBox) errBox.classList.add("hidden-view");
    renderWizardSections();
  }

  async function uploadLogo(file) {
    if (!file || !state.activePaper) return;
    const fd = new FormData();
    fd.append("logo", file);
    try {
      const res = await api(`/api/papers/${state.activePaper.id}/logo/`, { method: "POST", body: fd });
      state.activePaper = res.paper;
      hydrateWizardFromPaper();
      renderPreview();
      toast("College logo uploaded.", "success");
    } catch (e) {
      toast(e.message, "error");
    }
  }

  async function saveStep1AndContinue() {
    if (!state.activePaper) return;
    if (!validateStep1()) return;
    const payload = {
      title: document.getElementById("wiz-title").value.trim(),
      subject_id: document.getElementById("wiz-subject").value || null,
      subject_name_custom: document.getElementById("wiz-subject-name-custom").value.trim(),
      subject_code_custom: document.getElementById("wiz-subject-custom").value.trim(),
      academic_term: document.getElementById("wiz-term").value.trim(),
      exam_date_shift: document.getElementById("wiz-date").value.trim(),
      institution: document.getElementById("wiz-institution").value.trim(),
      department: document.getElementById("wiz-department").value.trim(),
      total_marks: Number(document.getElementById("wiz-total-marks").value || 0),
      duration_mins: Number(document.getElementById("wiz-duration").value || 0),
      passing_marks: Number(document.getElementById("wiz-passing").value || 0),
      negative_marking: document.getElementById("wiz-negative").checked,
      sections_config: state.activePaper.sections_config,
    };
    try {
      const res = await api(`/api/papers/${state.activePaper.id}/`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      state.activePaper = res.paper;
      setWizardStep(2, true);
      toast("Step 1 saved.", "success");
    } catch (e) {
      toast(e.message, "error");
    }
  }

  // ==================== STEP 2: SYLLABUS INGESTION ====================
  function stageFiles(fileList) {
    for (const f of fileList) state.stagedFiles.push(f);
    document.getElementById("staged-files-list").innerHTML = state.stagedFiles
      .map((f) => `<div class="inline-block mr-2 px-2 py-0.5 bg-white border border-slate-200 rounded-md">${esc(f.name)}</div>`)
      .join("");
  }

  async function ingestSyllabus() {
    if (!state.activePaper) return;
    const fd = new FormData();
    state.stagedFiles.forEach((f) => fd.append("files", f));
    const url = document.getElementById("ingest-url-input").value.trim();
    const txt = document.getElementById("ingest-text-input").value.trim();
    if (url) fd.append("source_url", url);
    if (txt) fd.append("pasted_text", txt);

    try {
      const res = await api(`/api/papers/${state.activePaper.id}/syllabus/`, { method: "POST", body: fd });
      state.activePaper = res.paper;
      state.stagedFiles = [];
      document.getElementById("staged-files-list").innerHTML = "";
      document.getElementById("ingest-text-input").value = "";
      document.getElementById("ingest-url-input").value = "";
      renderIngestedDocs();
      toast("Syllabus & notes ingested and topics extracted.", "success");
    } catch (e) {
      toast(e.message, "error");
    }
  }

  function renderIngestedDocs() {
    const wrap = document.getElementById("ingested-docs-container");
    const docs = (state.activePaper && state.activePaper.syllabus_docs) || [];
    if (!docs.length) {
      wrap.innerHTML = `<p class="text-xs text-slate-400">No syllabus documents ingested yet. Upload files or paste notes above (optional — repository topics will be used otherwise).</p>`;
      return;
    }
    wrap.innerHTML = docs
      .map(
        (d) => `
      <div class="bg-slate-50 border border-slate-200 rounded-xl p-4 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-slate-800">${esc(d.title)} (${d.char_count} chars)</span>
          <button onclick="app.deleteSyllabusDoc(${d.id})" class="text-xs text-rose-600 font-semibold hover:underline">Remove</button>
        </div>
        <div class="flex flex-wrap gap-1.5">
          ${(d.extracted_topics || []).map((t) => `<span class="px-2 py-0.5 rounded-full bg-brand-50 text-brand-800 text-[11px] font-semibold border border-brand-200">${esc(t)}</span>`).join("")}
        </div>
      </div>`
      )
      .join("");
  }

  async function deleteSyllabusDoc(docId) {
    const res = await api(`/api/papers/${state.activePaper.id}/syllabus/?doc_id=${docId}`, { method: "DELETE" });
    state.activePaper = res.paper;
    renderIngestedDocs();
  }

  // ==================== STEP 3 & 4: GENERATE & REVIEW ====================
  function syncSliders() {
    const e = Number(document.getElementById("rng-diff-easy").value);
    const m = Number(document.getElementById("rng-diff-medium").value);
    const h = Number(document.getElementById("rng-diff-hard").value);
    document.getElementById("lbl-diff-easy").textContent = `${e}%`;
    document.getElementById("lbl-diff-medium").textContent = `${m}%`;
    document.getElementById("lbl-diff-hard").textContent = `${h}%`;
    const total = e + m + h;
    const totalBadge = document.getElementById("lbl-diff-total");
    if (totalBadge) {
      totalBadge.textContent = `Total: ${total}%`;
      totalBadge.className = total === 100
        ? "px-3 py-1.5 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold shrink-0"
        : "px-3 py-1.5 rounded-full bg-rose-50 border border-rose-200 text-rose-800 text-xs font-bold shrink-0";
    }
  }

  async function generateQuestions() {
    if (!state.activePaper) return;
    const e = Number(document.getElementById("rng-diff-easy").value);
    const m = Number(document.getElementById("rng-diff-medium").value);
    const h = Number(document.getElementById("rng-diff-hard").value);
    if (e + m + h !== 100) {
      toast("Difficulty Balance (Easy + Medium + Hard) must total 100% before continuing.", "warn");
      return;
    }

    const btn = document.getElementById("btn-generate-paper");
    btn.disabled = true;
    btn.textContent = "Preparing Review...";
    try {
      const res = await api(`/api/papers/${state.activePaper.id}/generate/`, {
        method: "POST",
        body: JSON.stringify({
          sections_config: state.activePaper.sections_config,
          difficulty_mix: { Easy: e, Medium: m, Hard: h },
          bloom_mix: {
            Remember: Number(document.getElementById("bloom-remember").value),
            Understand: Number(document.getElementById("bloom-understand").value),
            Apply: Number(document.getElementById("bloom-apply").value),
            Analyze: Number(document.getElementById("bloom-analyze").value),
            Evaluate: Number(document.getElementById("bloom-evaluate").value),
          },
        }),
      });
      state.activePaper = res.paper;
      await refreshState();
      setWizardStep(4, true);
      toast(`Prepared ${res.paper.questions.length} duplicate-free questions for review.`, "success");
    } catch (e) {
      toast(e.message, "error");
    } finally {
      btn.disabled = false;
      btn.innerHTML = `Continue to Review &rarr;`;
    }
  }

  function renderReviewQuestions() {
    const wrap = document.getElementById("review-questions-list");
    const qs = (state.activePaper && state.activePaper.questions) || [];
    if (!qs.length) {
      wrap.innerHTML = `<div class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-500">No questions in this paper yet. Complete Steps 1–3 and click <strong>Generate Questions with AI</strong> or add questions from the Question Bank.</div>`;
      return;
    }

    wrap.innerHTML = qs
      .map(
        (q, idx) => `
      <div class="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex flex-wrap items-center gap-1.5 text-[11px] font-semibold">
            <span class="px-2.5 py-0.5 rounded-full bg-brand-50 text-brand-800">${esc(q.section_name)}</span>
            <span class="px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700">${esc(q.question_type)}</span>
            <span class="px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700">${esc(q.difficulty)}</span>
            <span class="px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700">${esc(q.bloom_level)}</span>
            <span class="px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-800">${q.marks} Marks</span>
            ${q.is_ai_generated ? `<span class="px-2 py-0.5 rounded-full bg-purple-50 text-purple-700">AI Synthesized</span>` : `<span class="px-2 py-0.5 rounded-full bg-blue-50 text-blue-700">Verified Bank</span>`}
          </div>
          <div class="flex flex-wrap gap-1.5">
            <button onclick="app.openEditPQ(${q.id})" class="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold">Edit</button>
            <button onclick="app.replacePQ(${q.id}, 'bank')" class="px-2.5 py-1 rounded-lg bg-brand-50 hover:bg-brand-100 text-brand-800 text-xs font-semibold">Replace</button>
            <button onclick="app.replacePQ(${q.id}, 'regenerate')" class="px-2.5 py-1 rounded-lg bg-purple-50 hover:bg-purple-100 text-purple-800 text-xs font-semibold">Regenerate</button>
            <button onclick="app.deletePQ(${q.id})" class="px-2.5 py-1 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 text-xs font-semibold">Remove</button>
          </div>
        </div>
        <p class="text-sm font-medium text-slate-900"><strong>Q${idx + 1}.</strong> ${esc(q.text)}</p>
        ${q.options && q.options.length ? `<div class="grid grid-cols-1 sm:grid-cols-2 gap-1.5 pl-4 text-xs text-slate-700">${q.options.map((o, i) => `<div>(${String.fromCharCode(65 + i)}) ${esc(o)}</div>`).join("")}</div>` : ""}
        ${q.marking_scheme ? `<p class="text-xs text-slate-500"><strong>Rubric:</strong> ${esc(q.marking_scheme)}</p>` : ""}
      </div>`
      )
      .join("");
  }

  function openEditPQ(pqId) {
    const pq = state.activePaper.questions.find((q) => q.id === pqId);
    if (!pq) return;
    document.getElementById("edit-pq-id").value = pq.id;
    document.getElementById("edit-pq-text").value = pq.text;
    document.getElementById("edit-pq-marks").value = pq.marks;
    document.getElementById("edit-pq-diff").value = pq.difficulty;
    document.getElementById("edit-pq-bloom").value = pq.bloom_level;
    document.getElementById("edit-pq-rubric").value = pq.marking_scheme || "";
    document.getElementById("modal-backdrop").classList.remove("hidden-view");
    document.getElementById("modal-edit-pq").classList.remove("hidden-view");
  }

  async function saveEditedPQ() {
    const pqId = document.getElementById("edit-pq-id").value;
    const res = await api(`/api/papers/${state.activePaper.id}/questions/${pqId}/`, {
      method: "PATCH",
      body: JSON.stringify({
        text: document.getElementById("edit-pq-text").value,
        marks: Number(document.getElementById("edit-pq-marks").value || 5),
        difficulty: document.getElementById("edit-pq-diff").value,
        bloom_level: document.getElementById("edit-pq-bloom").value,
        marking_scheme: document.getElementById("edit-pq-rubric").value,
      }),
    });
    state.activePaper = res.paper;
    closeModals();
    renderReviewQuestions();
    toast("Question updated.", "success");
  }

  async function replacePQ(pqId, mode) {
    const res = await api(`/api/papers/${state.activePaper.id}/questions/${pqId}/replace/`, {
      method: "POST",
      body: JSON.stringify({ mode }),
    });
    state.activePaper = res.paper;
    renderReviewQuestions();
    toast(mode === "bank" ? "Replaced from Question Bank." : "Regenerated with AI.", "success");
  }

  async function deletePQ(pqId) {
    const res = await api(`/api/papers/${state.activePaper.id}/questions/${pqId}/`, { method: "DELETE" });
    state.activePaper = res.paper;
    renderReviewQuestions();
    toast("Question removed from paper.", "info");
  }

  // ==================== QUESTION BANK ====================
  function updateBankActiveBar() {
    const p = state.activePaper;
    document.getElementById("bank-active-bar").textContent = p
      ? `Active Exam Paper — ${p.questions.length} Questions • ${p.assigned_marks} Marks`
      : "Active Exam Paper — 0 Questions • 0 Marks";
    document.getElementById("bank-active-title").textContent = p ? p.title : "Untitled Exam Paper (Create or open a paper first)";
  }

  async function loadQuestionBank() {
    const params = new URLSearchParams();
    const q = document.getElementById("bank-search").value.trim();
    const subj = document.getElementById("bank-filter-subject").value;
    const diff = document.getElementById("bank-filter-diff").value;
    const type = document.getElementById("bank-filter-type").value;
    const bloom = document.getElementById("bank-filter-bloom").value;
    if (q) params.set("q", q);
    if (subj) params.set("subject_id", subj);
    if (diff) params.set("difficulty", diff);
    if (type) params.set("question_type", type);
    if (bloom) params.set("bloom_level", bloom);

    const res = await api(`/api/questions/?${params.toString()}`);
    const list = document.getElementById("bank-questions-list");
    if (!res.questions.length) {
      list.innerHTML = `<div class="bg-white rounded-2xl border border-slate-200 p-8 text-center text-sm text-slate-500">No matching questions found.</div>`;
      return;
    }
    list.innerHTML = res.questions
      .map(
        (item) => `
      <div class="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div class="space-y-1.5">
          <div class="flex flex-wrap gap-1.5 text-[11px] font-semibold">
            <span class="px-2 py-0.5 rounded-full bg-brand-50 text-brand-800">${esc(item.subject_code)}</span>
            <span class="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">${esc(item.topic)}</span>
            <span class="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700">${esc(item.difficulty)}</span>
            <span class="px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700">${esc(item.bloom_level)}</span>
            <span class="px-2 py-0.5 rounded-full bg-amber-50 text-amber-800">${esc(item.question_type)} • ${item.marks}M</span>
          </div>
          <p class="text-sm font-medium text-slate-900">${esc(item.text)}</p>
        </div>
        <button onclick="app.addBankToPaper(${item.id})" class="shrink-0 px-3.5 py-2 rounded-xl bg-brand-900 hover:bg-brand-800 text-white text-xs font-semibold">
          + Add to Paper
        </button>
      </div>`
      )
      .join("");
  }

  async function addBankToPaper(questionId, force = false) {
    if (!state.activePaper) {
      await createNewPaper(false);
    }
    try {
      const res = await api(`/api/papers/${state.activePaper.id}/add-bank-question/`, {
        method: "POST",
        body: JSON.stringify({ question_id: questionId, force }),
      });
      state.activePaper = res.paper;
      updateBankActiveBar();
      toast("Added question to active paper.", "success");
    } catch (e) {
      if (e.status === 409 && e.data.duplicate_warning) {
        if (confirm(`${e.data.message}\n\nDo you still want to add it?`)) {
          await addBankToPaper(questionId, true);
        }
      } else {
        toast(e.message, "error");
      }
    }
  }

  function openAddBankModal() {
    document.getElementById("dup-check-result").innerHTML = "";
    document.getElementById("modal-backdrop").classList.remove("hidden-view");
    document.getElementById("modal-add-bank").classList.remove("hidden-view");
  }

  async function checkBankDuplicate() {
    const text = document.getElementById("new-q-text").value.trim();
    if (!text) return;
    const res = await api("/api/questions/check-duplicate/", {
      method: "POST",
      body: JSON.stringify({ text, paper_id: state.activePaper ? state.activePaper.id : null }),
    });
    const box = document.getElementById("dup-check-result");
    if (res.matches && res.matches.length) {
      box.innerHTML = `<div class="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-900"><strong>Semantic Match (${res.max_similarity}%):</strong> ${esc(res.matches[0].text)}</div>`;
    } else {
      box.innerHTML = `<div class="p-2 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800">No semantic duplicates detected (max similarity ${res.max_similarity}%).</div>`;
    }
  }

  async function saveNewBankQuestion(force = false) {
    const payload = {
      subject_id: document.getElementById("new-q-subject").value || null,
      custom_subject_name: document.getElementById("new-q-custom-subject").value.trim(),
      topic: document.getElementById("new-q-topic").value.trim(),
      text: document.getElementById("new-q-text").value.trim(),
      question_type: document.getElementById("new-q-type").value,
      difficulty: document.getElementById("new-q-diff").value,
      bloom_level: document.getElementById("new-q-bloom").value,
      marks: Number(document.getElementById("new-q-marks").value || 5),
      marking_scheme: document.getElementById("new-q-rubric").value.trim(),
      force,
    };
    try {
      await api("/api/questions/", { method: "POST", body: JSON.stringify(payload) });
      closeModals();
      await refreshState();
      await loadQuestionBank();
      toast("Question added to verified repository.", "success");
    } catch (e) {
      if (e.status === 409 && e.data.duplicate_warning) {
        document.getElementById("dup-check-result").innerHTML = `<div class="p-2.5 rounded-lg bg-rose-50 border border-rose-200 text-rose-800">Similar question exists (${e.data.max_similarity}%): "${esc(e.data.matches[0].text)}". <button onclick="app.saveNewBankQuestion(true)" class="underline font-bold ml-1">Save anyway</button></div>`;
      } else {
        toast(e.message, "error");
      }
    }
  }

  // ==================== PREVIEW & EXPORT ====================
  function renderPreview() {
    const sheet = document.getElementById("a4-paper-sheet");
    const p = state.activePaper;
    if (!p) {
      sheet.innerHTML = `<div class="py-16 text-center text-slate-500 text-sm">Select or create a question paper to preview.</div>`;
      return;
    }

    document.getElementById("prev-set-pill").textContent = `${p.set_label} • ${p.questions.length ? p.status : "Empty Draft"}`;
    document.getElementById("opt-header").checked = !!p.include_university_header;
    document.getElementById("opt-rubric").checked = !!p.include_marking_scheme;

    const search = (document.getElementById("prev-search").value || "").trim().toLowerCase();
    const qs = search
      ? p.questions.filter((q) => q.text.toLowerCase().includes(search) || q.topic.toLowerCase().includes(search))
      : p.questions;

    // Group by section
    const sections = {};
    qs.forEach((q) => {
      if (!sections[q.section_name]) sections[q.section_name] = [];
      sections[q.section_name].push(q);
    });

    let qCounter = 1;
    const secHtml = Object.keys(sections).length
      ? Object.entries(sections)
          .map(([secName, items]) => {
            const secMarks = items.reduce((a, b) => a + Number(b.marks || 0), 0);
            const qHtml = items
              .map((q) => {
                const num = qCounter++;
                const opts =
                  q.question_type === "MCQ" && q.options && q.options.length
                    ? `<div class="grid grid-cols-1 sm:grid-cols-2 gap-1 pl-6 pt-1 text-xs text-slate-700">${q.options
                        .slice(0, 4)
                        .map((o, idx) => `<div>(${String.fromCharCode(65 + idx)}) ${esc(o)}</div>`)
                        .join("")}</div>`
                    : "";
                return `
                  <div class="py-2">
                    <div class="flex justify-between items-start gap-4 text-sm">
                      <div><strong>Q${num}.</strong> ${esc(q.text)}</div>
                      <span class="font-bold text-slate-700 shrink-0">[${q.marks}M]</span>
                    </div>
                    ${opts}
                  </div>
                `;
              })
              .join("");
            return `
              <div class="mt-6">
                <div class="flex justify-between items-center border-b border-slate-300 pb-1 mb-2">
                  <h4 class="font-bold text-sm text-brand-900 uppercase tracking-wide">${esc(secName)}</h4>
                  <span class="text-xs font-bold text-slate-600">${secMarks} Marks</span>
                </div>
                <div class="divide-y divide-slate-100">${qHtml}</div>
              </div>
            `;
          })
          .join("")
      : `<div class="py-10 text-center text-slate-400 text-xs border border-dashed border-slate-200 rounded-xl mt-6">No questions added yet. Use the Paper Wizard or Question Bank to add questions.</div>`;

    const rubricHtml =
      p.include_marking_scheme && qs.length
        ? `<div class="mt-8 pt-6 border-t-2 border-brand-900">
            <h4 class="font-bold text-sm text-brand-900 uppercase mb-3">Marking Scheme &amp; Answer Key (${esc(p.set_label)})</h4>
            <div class="space-y-2 text-xs text-slate-700">
              ${qs
                .map(
                  (q, idx) =>
                    `<div><strong>Q${idx + 1} [${q.marks}M | ${esc(q.bloom_level)}]:</strong> Answer: ${esc(q.correct_answer || "See rubric")} — <em>${esc(q.marking_scheme)}</em></div>`
                )
                .join("")}
            </div>
          </div>`
        : "";

    sheet.innerHTML = `
      ${
        p.include_university_header
          ? `<div class="text-center space-y-1">
              ${p.logo_url ? `<img src="${esc(p.logo_url)}" alt="Logo" class="h-14 mx-auto object-contain mb-2" />` : ""}
              <p class="text-xs font-bold tracking-widest uppercase text-slate-800">${esc(p.institution)}</p>
              <p class="text-xs text-slate-600">${esc(p.department)}</p>
            </div>`
          : ""
      }
      <div class="text-center mt-2">
        <h2 class="font-display text-xl font-extrabold text-slate-900">${esc(p.title)}</h2>
        <p class="text-xs text-slate-600 mt-1">
          Max Marks: <strong>${p.total_marks}</strong> • Duration: <strong>${p.duration_mins} Minutes</strong> • Passing: <strong>${p.passing_marks}</strong> • <strong>${esc(p.set_label)}</strong>
        </p>
      </div>
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 sm:gap-3 text-xs text-slate-700 mt-5 pb-3 border-b-2 border-slate-900">
        <div>Student Name: _______________</div>
        <div>Roll No.: ____________</div>
        <div>Date: __________</div>
      </div>
      <div class="mt-4 bg-slate-50 border border-slate-200 rounded-xl p-4 text-xs text-slate-700">
        <p class="font-bold text-slate-900 mb-1">General Instructions:</p>
        <ul class="list-disc pl-5 space-y-0.5">
          ${(p.general_instructions || []).map((i) => `<li>${esc(i)}</li>`).join("")}
        </ul>
      </div>
      ${secHtml}
      ${rubricHtml}
    `;

    // Audit sidebar
    const audit = p.audit || { total_marks: 0, total_questions: 0, difficulty_pct: {}, bloom_counts: {} };
    document.getElementById("audit-totals").textContent = `${audit.total_marks} Marks • ${audit.total_questions} Qs`;
    document.getElementById("audit-difficulty-bars").innerHTML = ["Easy", "Medium", "Hard"]
      .map((lvl) => {
        const pct = audit.difficulty_pct[lvl] || 0;
        const barColor = lvl === "Easy" ? "bg-emerald-500" : lvl === "Medium" ? "bg-amber-500" : "bg-rose-500";
        return `
          <div>
            <div class="flex justify-between text-[11px] font-semibold mb-0.5"><span>${lvl}</span><span>${pct}%</span></div>
            <div class="w-full h-2 rounded-full bg-slate-100 overflow-hidden"><div class="h-full ${barColor}" style="width:${pct}%"></div></div>
          </div>
        `;
      })
      .join("");

    document.getElementById("audit-bloom-pills").innerHTML = Object.entries(audit.bloom_counts || {})
      .map(([k, v]) => `<span class="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-semibold">${k} (${v})</span>`)
      .join("");
  }

  async function updateFormatting() {
    if (!state.activePaper) return;
    const res = await api(`/api/papers/${state.activePaper.id}/`, {
      method: "PATCH",
      body: JSON.stringify({
        include_university_header: document.getElementById("opt-header").checked,
        include_marking_scheme: document.getElementById("opt-rubric").checked,
      }),
    });
    state.activePaper = res.paper;
    renderPreview();
  }

  async function shuffleSet() {
    if (!state.activePaper) return;
    const res = await api(`/api/papers/${state.activePaper.id}/shuffle/`, { method: "POST", body: JSON.stringify({}) });
    state.activePaper = res.paper;
    renderPreview();
    toast(`Shuffled for ${res.paper.set_label}.`, "success");
  }

  async function downloadPdf() {
    if (!state.activePaper) return;
    state.lastExportFormat = "PDF";
    try {
      const resp = await fetch(`/api/papers/${state.activePaper.id}/export/pdf/`);
      if (!resp.ok) throw new Error("PDF export failed");
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${(state.activePaper.title || "ExamPaper").replace(/\s+/g, "_")}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      openFeedbackModal();
    } catch (e) {
      toast(e.message, "error");
    }
  }

  async function downloadDocx() {
    if (!state.activePaper) return;
    state.lastExportFormat = "DOCX";
    try {
      const resp = await fetch(`/api/papers/${state.activePaper.id}/export/docx/`);
      if (!resp.ok) throw new Error("Word export failed");
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${(state.activePaper.title || "ExamPaper").replace(/\s+/g, "_")}.docx`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      openFeedbackModal();
    } catch (e) {
      toast(e.message, "error");
    }
  }

  async function savePaperFinal() {
    if (!state.activePaper) return;
    const res = await api(`/api/papers/${state.activePaper.id}/`, {
      method: "PATCH",
      body: JSON.stringify({ status: "Finalized" }),
    });
    state.activePaper = res.paper;
    await refreshState();
    if (state.authenticated) {
      switchTab("dashboard");
      toast("Paper finalized and saved to Dashboard!", "success");
    } else {
      renderPreview();
      toast("Paper finalized! Create a free Faculty Account to store unlimited papers in Dashboard.", "success");
    }
  }

  // ==================== PROFILE PAGE (REGISTERED) ====================
  async function loadProfile() {
    if (!state.authenticated) return;
    try {
      const res = await api("/api/profile/");
      const p = res.profile;
      const st = res.stats;
      document.getElementById("prof-avatar-large").textContent = p.initials || "EF";
      document.getElementById("prof-heading-name").textContent = p.full_name;
      document.getElementById("prof-heading-email").textContent = p.email;
      document.getElementById("prof-full-name").value = p.full_name || "";
      document.getElementById("prof-designation").value = p.designation || "";
      document.getElementById("prof-institution").value = p.institution || "";
      document.getElementById("prof-department").value = p.department || "";
      document.getElementById("prof-term").value = p.academic_term || "";
      document.getElementById("prof-email").value = p.email || "";
      document.getElementById("prof-new-password").value = "";
      document.getElementById("prof-stat-papers").textContent = st.papers_count;
      document.getElementById("prof-stat-finalized").textContent = st.finalized_count;
      document.getElementById("prof-stat-blueprints").textContent = st.blueprints_count;
      document.getElementById("prof-stat-questions").textContent = st.questions_added_count;
    } catch (e) {
      toast(e.message, "error");
    }
  }

  async function saveProfile(ev) {
    ev.preventDefault();
    const payload = {
      full_name: document.getElementById("prof-full-name").value.trim(),
      designation: document.getElementById("prof-designation").value.trim(),
      institution: document.getElementById("prof-institution").value.trim(),
      department: document.getElementById("prof-department").value.trim(),
      academic_term: document.getElementById("prof-term").value.trim(),
      email: document.getElementById("prof-email").value.trim(),
    };
    const newPass = document.getElementById("prof-new-password").value;
    if (newPass) payload.new_password = newPass;
    try {
      await api("/api/profile/", { method: "PATCH", body: JSON.stringify(payload) });
      await refreshState();
      await loadProfile();
      toast("Profile updated successfully.", "success");
    } catch (e) {
      toast(e.message, "error");
    }
  }

  function openFeedbackModal() {
    document.getElementById("modal-backdrop").classList.remove("hidden-view");
    document.getElementById("modal-feedback").classList.remove("hidden-view");
  }

  function setFeedbackRating(n) {
    state.feedbackRating = n;
    document.querySelectorAll(".star-btn").forEach((btn, idx) => {
      btn.className =
        idx + 1 === n
          ? "star-btn px-3 py-1.5 rounded-lg border text-sm bg-brand-50 border-brand-500 text-brand-900 font-bold"
          : "star-btn px-3 py-1.5 rounded-lg border text-sm";
    });
  }

  async function submitFeedback() {
    if (!state.activePaper) return closeModals();
    await api(`/api/papers/${state.activePaper.id}/feedback/`, {
      method: "POST",
      body: JSON.stringify({
        rating: state.feedbackRating,
        comments: document.getElementById("feedback-comments").value,
        export_format: state.lastExportFormat,
      }),
    });
    document.getElementById("feedback-comments").value = "";
    closeModals();
    toast("Thank you for your feedback!", "success");
  }

  function closeModals() {
    document.getElementById("modal-backdrop").classList.add("hidden-view");
    ["modal-edit-pq", "modal-add-bank", "modal-blueprint", "modal-feedback"].forEach((id) =>
      document.getElementById(id).classList.add("hidden-view")
    );
  }

  function toggleUserMenu() {
    if (state.authenticated) switchTab("profile");
    else openAuth("register");
  }

  document.addEventListener("DOMContentLoaded", init);

  return {
    showWelcome,
    openAuth,
    switchAuthTab,
    handleDashboardNav,
    handleBrandClick,
    startTrial,
    submitRegister,
    submitLogin,
    logout,
    switchTab,
    createNewPaper,
    openPaper,
    duplicatePaper,
    deletePaper,
    launchBlueprint,
    openBlueprintModal,
    saveBlueprint,
    deleteBlueprint,
    setWizardStep,
    onSubjectSelect,
    updateSectionField,
    addWizardSection,
    removeWizardSection,
    applyPreset,
    uploadLogo,
    saveStep1AndContinue,
    stageFiles,
    ingestSyllabus,
    deleteSyllabusDoc,
    syncSliders,
    generateQuestions,
    openEditPQ,
    saveEditedPQ,
    replacePQ,
    deletePQ,
    loadQuestionBank,
    addBankToPaper,
    openAddBankModal,
    checkBankDuplicate,
    saveNewBankQuestion,
    renderPreview,
    updateFormatting,
    shuffleSet,
    downloadPdf,
    downloadDocx,
    savePaperFinal,
    loadProfile,
    saveProfile,
    setFeedbackRating,
    submitFeedback,
    closeModals,
    toggleUserMenu,
  };
})();
