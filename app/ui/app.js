// 3D Devis — Logique interface & pont PyWebView

const state = {
  presets: {},
  profiles: [],
  stock: [],
  quoteItems: [],
  lastCalc: null,
  config: null,
};

function fmtEur(val) {
  return (
    Number(val || 0).toLocaleString("fr-FR", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }) + " €"
  );
}

function fmtNum(val) {
  return Number(val || 0).toLocaleString("fr-FR", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 3000);
}

function getCalcInputs() {
  const num = (id) => parseFloat(document.getElementById(id).value) || 0;
  return {
    project_name: document.getElementById("project_name").value.trim() || "Projet 3D",
    quantity: Math.max(1, parseInt(document.getElementById("quantity").value, 10) || 1),
    technology: document.getElementById("technology").value,
    material_name: document.getElementById("material_name").value,
    material_price: num("material_price"),
    resin_density: num("resin_density") || 1,
    weight_used: num("weight_used"),
    waste_percent: num("waste_percent"),
    avg_power_w: num("avg_power_w"),
    print_hours: num("print_hours"),
    print_minutes: num("print_minutes"),
    kwh_price: num("kwh_price"),
    machine_price: num("machine_price"),
    machine_lifetime_h: num("machine_lifetime_h"),
    maintenance_per_h: num("maintenance_per_h"),
    prep_minutes: num("prep_minutes"),
    post_minutes: num("post_minutes"),
    labor_rate_per_h: num("labor_rate_per_h"),
    packaging_cost: num("packaging_cost"),
    fixed_fees: num("fixed_fees"),
    failure_risk_percent: num("failure_risk_percent"),
    margin_percent: num("margin_percent"),
    vat_percent: num("vat_percent"),
    rounding_mode: document.getElementById("rounding_mode").value,
  };
}

function setCalcInputs(data) {
  Object.entries(data).forEach(([k, v]) => {
    const el = document.getElementById(k);
    if (el) el.value = v;
  });
}

async function runCalculation() {
  if (!window.pywebview || !window.pywebview.api) return;
  const inputs = getCalcInputs();
  const res = await window.pywebview.api.calculate(inputs);
  state.lastCalc = { inputs, res };

  const unitLabel = inputs.technology === "RESIN" ? "ml" : "g";
  document.getElementById("box_material_cost").textContent = fmtEur(res.material_cost);
  document.getElementById("box_material_total").textContent = fmtEur(res.material_cost);
  document.getElementById("box_corrected_weight").textContent = `${fmtNum(res.corrected_weight)} ${unitLabel}`;
  document.getElementById("box_electricity_cost").textContent = fmtEur(res.electricity_cost);
  document.getElementById("box_depreciation_cost").textContent = fmtEur(res.depreciation_cost);
  document.getElementById("box_print_time").textContent = `${fmtNum(res.total_print_hours)} h`;
  document.getElementById("box_maintenance_cost").textContent = fmtEur(res.maintenance_cost);
  document.getElementById("box_labor_cost").textContent = fmtEur(res.labor_cost);
  document.getElementById("box_other_cost").textContent = fmtEur(res.other_costs);

  document.getElementById("sum_material").textContent = fmtEur(res.material_cost);
  document.getElementById("sum_electricity").textContent = fmtEur(res.electricity_cost);
  document.getElementById("sum_depreciation").textContent = fmtEur(res.depreciation_cost);
  document.getElementById("sum_maintenance").textContent = fmtEur(res.maintenance_cost);
  document.getElementById("sum_labor").textContent = fmtEur(res.labor_cost);
  document.getElementById("sum_other").textContent = fmtEur(res.other_costs);
  document.getElementById("sum_failure").textContent = fmtEur(res.failure_risk_cost);

  document.getElementById("sum_total_cost").textContent = fmtEur(res.total_cost_per_piece);
  document.getElementById("sum_margin").textContent = fmtEur(res.margin_amount_per_piece);
  document.getElementById("sum_ht").textContent = fmtEur(res.price_ht_per_piece);
  document.getElementById("sum_vat").textContent = fmtEur(res.vat_amount_per_piece);
  document.getElementById("sum_breakeven").textContent = res.break_even_units
    ? `${res.break_even_units} objets vendus`
    : "—";

  document.getElementById("sum_ttc").textContent = fmtEur(res.price_ttc_per_piece);
  document.getElementById("sum_batch_info").textContent =
    res.quantity > 1
      ? `par pièce (Total lot ×${res.quantity} : ${fmtEur(res.total_ttc_batch)})`
      : "par pièce";
}

function populateMaterialPresets() {
  const select = document.getElementById("material_name");
  select.innerHTML = "";
  Object.keys(state.presets).forEach((name) => {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    select.appendChild(opt);
  });
}

function onMaterialChange() {
  const name = document.getElementById("material_name").value;
  const preset = state.presets[name];
  if (!preset) return;
  document.getElementById("technology").value = preset.tech;
  document.getElementById("material_price").value = preset.price;
  document.getElementById("resin_density").value = preset.density;
  document.getElementById("avg_power_w").value = preset.power_w;
  runCalculation();
}

function renderQuoteItems() {
  const container = document.getElementById("quoteItemsContainer");
  document.getElementById("quoteCountBadge").textContent = String(state.quoteItems.length);

  if (state.quoteItems.length === 0) {
    container.innerHTML = `<div class="empty-state">Aucune ligne dans le devis.<br>Calculez un projet puis cliquez sur <strong>« + Ajouter ce projet au devis »</strong>.</div>`;
    updateQuoteTotals();
    return;
  }

  let html = `<table class="quote-table">
    <thead>
      <tr>
        <th>Désignation</th>
        <th class="num">Qté</th>
        <th class="num">P.U. HT</th>
        <th class="num">TVA</th>
        <th class="num">Total HT</th>
        <th></th>
      </tr>
    </thead>
    <tbody>`;

  state.quoteItems.forEach((item, idx) => {
    const lineHt = item.quantity * item.unit_ht;
    html += `<tr>
      <td>
        <input type="text" value="${escapeHtml(item.title)}" onchange="updateLine(${idx}, 'title', this.value)" style="margin-bottom:4px; font-weight:600;" />
        <input type="text" value="${escapeHtml(item.details)}" onchange="updateLine(${idx}, 'details', this.value)" placeholder="Détails (matière, temps...)" style="font-size:12px; color:#a1a1aa;" />
      </td>
      <td class="num" style="width:72px;">
        <input type="number" min="1" step="1" value="${item.quantity}" onchange="updateLine(${idx}, 'quantity', parseInt(this.value)||1)" />
      </td>
      <td class="num" style="width:96px;">
        <input type="number" min="0" step="0.01" value="${item.unit_ht.toFixed(2)}" onchange="updateLine(${idx}, 'unit_ht', parseFloat(this.value)||0)" />
      </td>
      <td class="num" style="width:72px;">
        <input type="number" min="0" step="0.5" value="${item.vat_percent}" onchange="updateLine(${idx}, 'vat_percent', parseFloat(this.value)||0)" />
      </td>
      <td class="num" style="font-weight:700;">${fmtEur(lineHt)}</td>
      <td style="text-align:right;">
        <button class="btn btn-danger" onclick="removeLine(${idx})">✕</button>
      </td>
    </tr>`;
  });

  html += `</tbody></table>`;
  container.innerHTML = html;
  updateQuoteTotals();
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

window.updateLine = function (idx, field, val) {
  if (!state.quoteItems[idx]) return;
  state.quoteItems[idx][field] = val;
  renderQuoteItems();
};

window.removeLine = function (idx) {
  state.quoteItems.splice(idx, 1);
  renderQuoteItems();
};

function updateQuoteTotals() {
  let subtotalHt = 0;
  let totalVat = 0;
  state.quoteItems.forEach((item) => {
    const lineHt = item.quantity * item.unit_ht;
    subtotalHt += lineHt;
    totalVat += lineHt * (item.vat_percent / 100);
  });

  const discountPct = Math.max(0, Math.min(100, parseFloat(document.getElementById("quote_discount").value) || 0));
  const discountVal = subtotalHt * (discountPct / 100);
  const totalHt = subtotalHt - discountVal;
  const effectiveVat = totalVat * (1 - discountPct / 100);
  const totalTtc = totalHt + effectiveVat;

  document.getElementById("q_subtotal_ht").textContent = fmtEur(subtotalHt);
  document.getElementById("q_discount_val").textContent = discountVal > 0 ? `- ${fmtEur(discountVal)}` : "0,00 €";
  document.getElementById("q_total_ht").textContent = fmtEur(totalHt);
  document.getElementById("q_total_vat").textContent = fmtEur(effectiveVat);
  document.getElementById("q_total_ttc").textContent = fmtEur(totalTtc);
}

function addCurrentProjectToQuote() {
  if (!state.lastCalc) return;
  const { inputs, res } = state.lastCalc;
  const unit = inputs.technology === "RESIN" ? "ml" : "g";
  state.quoteItems.push({
    title: inputs.project_name,
    details: `${inputs.technology} • ${inputs.material_name} • ${fmtNum(res.corrected_weight)} ${unit} • ${fmtNum(res.total_print_hours)} h`,
    quantity: res.quantity,
    unit_ht: res.price_ht_per_piece,
    vat_percent: inputs.vat_percent,
  });
  renderQuoteItems();
  showToast(`« ${inputs.project_name} » ajouté au devis !`);
}

function switchTab(tabName) {
  document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
}

function loadCompanyFields(cfg) {
  const c = cfg.company || {};
  document.getElementById("comp_name").value = c.name || "";
  document.getElementById("comp_address").value = c.address || "";
  document.getElementById("comp_phone").value = c.phone || "";
  document.getElementById("comp_email").value = c.email || "";
  document.getElementById("comp_siret").value = c.siret || "";
  document.getElementById("comp_validity").value = c.validity_days || 30;
  document.getElementById("comp_vat_mention").value = c.vat_mention || "";
  document.getElementById("comp_payment_terms").value = c.payment_terms || "";
}

async function renderHistory() {
  const history = await window.pywebview.api.get_history();
  const container = document.getElementById("historyContainer");
  if (!history || history.length === 0) {
    container.innerHTML = `<div class="empty-state">Aucun devis généré pour le moment.</div>`;
    return;
  }
  let html = `<table class="quote-table">
    <thead>
      <tr>
        <th>N° Devis</th>
        <th>Client</th>
        <th>Date</th>
        <th class="num">Total TTC</th>
        <th></th>
      </tr>
    </thead>
    <tbody>`;
  history.forEach((h, idx) => {
    const eid = escapeHtml(h.id || "");
    html += `<tr>
      <td style="font-weight:700;">${escapeHtml(h.quote_number)}</td>
      <td>${escapeHtml(h.client_name)}</td>
      <td>${escapeHtml(h.issue_date)}</td>
      <td class="num" style="font-weight:700; color:var(--accent);">${fmtEur(h.total_ttc)}</td>
      <td style="text-align:right; white-space:nowrap; display:flex; gap:6px; justify-content:flex-end;">
        <button class="btn btn-secondary btn-sm" onclick="openPdfFile('${escapeHtml(h.pdf_path).replace(/\\/g, "\\\\")}')">Ouvrir</button>
        <button class="btn btn-danger" title="Supprimer de l'historique" onclick="deleteHistoryEntry('${eid}', ${idx})">✕</button>
      </td>
    </tr>`;
  });
  html += `</tbody></table>`;
  container.innerHTML = html;
}

window.openPdfFile = async function (path) {
  const ok = await window.pywebview.api.open_path(path);
  if (!ok) showToast("Fichier introuvable.");
};

window.deleteHistoryEntry = async function (entryId, idx) {
  if (!confirm("Supprimer ce devis de l'historique (et son fichier PDF) ?")) return;
  await window.pywebview.api.delete_history_item(entryId || null, idx, true);
  await renderHistory();
  showToast("Devis supprimé de l'historique.");
};

/* --- PROFILS MACHINE --- */
function renderProfilesSelect(selectedId = null) {
  const select = document.getElementById("machine_profile_select");
  const current = selectedId || select.value;
  select.innerHTML = `<option value="">— Profil personnalisé —</option>`;
  state.profiles.forEach((p) => {
    const opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = `${p.name} (${p.technology})`;
    select.appendChild(opt);
  });
  if (current && state.profiles.some((p) => p.id === current)) {
    select.value = current;
  }
}

function applyMachineProfile(profileId) {
  const p = state.profiles.find((item) => item.id === profileId);
  if (!p) return;

  // Applique tous les champs sauvegardés dans le profil (les 9 blocs du calculateur)
  Object.entries(p).forEach(([key, val]) => {
    if (key === "id" || key === "name" || key === "stock_spool_id" || val === undefined || val === null) {
      return;
    }
    const el = document.getElementById(key);
    if (el) el.value = val;
  });

  const spoolSelect = document.getElementById("stock_spool_select");
  if (p.stock_spool_id && state.stock.some((s) => s.id === p.stock_spool_id)) {
    spoolSelect.value = p.stock_spool_id;
  } else if ("stock_spool_id" in p) {
    spoolSelect.value = "";
  }
  document.getElementById("btnDeductFromStock").style.display = spoolSelect.value ? "inline-flex" : "none";

  runCalculation();
  showToast(`Profil « ${p.name} » appliqué.`);
}

async function saveCurrentProfile() {
  const select = document.getElementById("machine_profile_select");
  const nameInput = document.getElementById("new_profile_name");
  const existing = state.profiles.find((p) => p.id === select.value);
  const name = nameInput.value.trim() || (existing ? existing.name : "");
  if (!name) {
    showToast("Entrez un nom de profil (ex : Bambu Lab P1S).");
    nameInput.focus();
    return;
  }
  const inputs = getCalcInputs();
  const profile = {
    id: !nameInput.value.trim() && existing ? existing.id : undefined,
    name,
    ...inputs,
    stock_spool_id: document.getElementById("stock_spool_select").value || "",
  };
  state.profiles = await window.pywebview.api.save_machine_profile(profile);
  const saved = state.profiles.find((p) => p.name === name);
  nameInput.value = "";
  renderProfilesSelect(saved ? saved.id : null);
  showToast(`Profil « ${name} » enregistré (tous les paramètres) !`);
}

async function deleteCurrentProfile() {
  const select = document.getElementById("machine_profile_select");
  if (!select.value) {
    showToast("Sélectionnez un profil à supprimer.");
    return;
  }
  const p = state.profiles.find((item) => item.id === select.value);
  if (!confirm(`Supprimer le profil « ${p ? p.name : ""} » ?`)) return;
  state.profiles = await window.pywebview.api.delete_machine_profile(select.value);
  renderProfilesSelect("");
  showToast("Profil supprimé.");
}

/* --- STOCK FILAMENT / RÉSINE --- */
function populateStockMaterialSelect() {
  const select = document.getElementById("stock_material");
  select.innerHTML = "";
  Object.keys(state.presets).forEach((name) => {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    select.appendChild(opt);
  });
}

function renderStockSpoolSelect() {
  const select = document.getElementById("stock_spool_select");
  const prev = select.value;
  select.innerHTML = `<option value="">— Saisie manuelle / Préréglage —</option>`;
  state.stock.forEach((s) => {
    const unit = s.technology === "RESIN" ? "ml" : "g";
    const opt = document.createElement("option");
    opt.value = s.id;
    opt.textContent = `${s.name} (${s.color_name || ""}) — ${Math.round(s.remaining_g)} ${unit}`;
    select.appendChild(opt);
  });
  if (prev && state.stock.some((s) => s.id === prev)) {
    select.value = prev;
  }
  document.getElementById("btnDeductFromStock").style.display = select.value ? "inline-flex" : "none";
}

function onStockSpoolSelected() {
  const sid = document.getElementById("stock_spool_select").value;
  document.getElementById("btnDeductFromStock").style.display = sid ? "inline-flex" : "none";
  if (!sid) return;
  const spool = state.stock.find((s) => s.id === sid);
  if (!spool) return;
  document.getElementById("technology").value = spool.technology || "FDM";
  if (state.presets[spool.material]) {
    document.getElementById("material_name").value = spool.material;
    document.getElementById("resin_density").value = state.presets[spool.material].density;
  }
  document.getElementById("material_price").value = spool.price_per_kg ?? 20;
  runCalculation();
  showToast(`Bobine « ${spool.name} » sélectionnée.`);
}

async function deductUsedFromStock() {
  const sid = document.getElementById("stock_spool_select").value;
  if (!sid || !state.lastCalc) return;
  const { inputs, res } = state.lastCalc;
  const totalUsed = round2(res.corrected_weight * res.quantity);
  const unit = inputs.technology === "RESIN" ? "ml" : "g";
  state.stock = await window.pywebview.api.deduct_stock_item(sid, totalUsed);
  renderStock();
  renderStockSpoolSelect();
  showToast(`${fmtNum(totalUsed)} ${unit} déduits du stock !`);
}

function round2(n) {
  return Math.round((Number(n) || 0) * 100) / 100;
}

function renderStock() {
  const container = document.getElementById("stockTableContainer");
  let totalWeight = 0;
  let totalValue = 0;
  let lowAlerts = 0;

  state.stock.forEach((s) => {
    const rem = Number(s.remaining_g) || 0;
    const price = Number(s.price_per_kg) || 0;
    const alert = Number(s.alert_g) || 0;
    totalWeight += rem;
    totalValue += (rem / 1000) * price;
    if (rem <= alert) lowAlerts++;
  });

  document.getElementById("kpi_stock_count").textContent = String(state.stock.length);
  document.getElementById("kpi_stock_weight").textContent = `${Math.round(totalWeight).toLocaleString("fr-FR")} g/ml`;
  document.getElementById("kpi_stock_value").textContent = fmtEur(totalValue);
  document.getElementById("kpi_stock_alerts").textContent = String(lowAlerts);

  const badge = document.getElementById("stockAlertBadge");
  badge.textContent = String(lowAlerts);
  badge.style.display = lowAlerts > 0 ? "inline-block" : "none";

  if (state.stock.length === 0) {
    container.innerHTML = `<div class="empty-state">Aucune bobine ou bouteille enregistrée.<br>Ajoutez votre stock via le formulaire à droite.</div>`;
    return;
  }

  let html = `<table class="quote-table">
    <thead>
      <tr>
        <th>Consommable</th>
        <th>Matière</th>
        <th>Niveau restant</th>
        <th class="num">Prix</th>
        <th></th>
      </tr>
    </thead>
    <tbody>`;

  state.stock.forEach((s) => {
    const unit = s.technology === "RESIN" ? "ml" : "g";
    const init = Math.max(1, Number(s.initial_g) || 1000);
    const rem = Math.max(0, Number(s.remaining_g) || 0);
    const alert = Number(s.alert_g) || 0;
    const pct = Math.min(100, Math.round((rem / init) * 100));
    const barClass = rem <= alert ? "progress-low" : pct <= 40 ? "progress-warn" : "progress-ok";
    const lowBadge = rem <= alert ? `<span class="badge-low">Stock bas</span>` : "";

    html += `<tr>
      <td>
        <div style="font-weight:700;">
          <span class="color-dot" style="background:${escapeHtml(s.color_hex || "#666")};"></span>
          ${escapeHtml(s.name)} ${lowBadge}
        </div>
        <div style="font-size:11.5px; color:var(--muted);">${escapeHtml(s.color_name || "")} • ${escapeHtml(s.technology)}</div>
      </td>
      <td>${escapeHtml(s.material)}</td>
      <td style="min-width:150px;">
        <div style="display:flex; justify-content:space-between; font-size:12px;">
          <strong>${Math.round(rem)} ${unit}</strong>
          <span style="color:var(--muted);">/ ${Math.round(init)} ${unit} (${pct}%)</span>
        </div>
        <div class="progress-track"><div class="progress-fill ${barClass}" style="width:${pct}%"></div></div>
      </td>
      <td class="num">${fmtEur(s.price_per_kg)}</td>
      <td style="text-align:right; white-space:nowrap;">
        <button class="btn btn-secondary btn-sm" onclick="editStockItem('${escapeHtml(s.id)}')">Éditer</button>
        <button class="btn btn-danger" onclick="removeStockItem('${escapeHtml(s.id)}')">✕</button>
      </td>
    </tr>`;
  });

  html += `</tbody></table>`;
  container.innerHTML = html;
}

window.editStockItem = function (sid) {
  const s = state.stock.find((item) => item.id === sid);
  if (!s) return;
  document.getElementById("stock_edit_id").value = s.id;
  document.getElementById("stock_name").value = s.name || "";
  document.getElementById("stock_tech").value = s.technology || "FDM";
  document.getElementById("stock_material").value = s.material || "PLA+";
  document.getElementById("stock_color_name").value = s.color_name || "";
  document.getElementById("stock_color_hex").value = s.color_hex || "#1f2937";
  document.getElementById("stock_initial_g").value = s.initial_g ?? 1000;
  document.getElementById("stock_remaining_g").value = s.remaining_g ?? 1000;
  document.getElementById("stock_price").value = s.price_per_kg ?? 20;
  document.getElementById("stock_alert_g").value = s.alert_g ?? 200;
  document.getElementById("stockFormTitle").textContent = "Modifier la bobine / bouteille";
  document.getElementById("btnCancelStockEdit").style.display = "inline-flex";
};

window.removeStockItem = async function (sid) {
  if (!confirm("Supprimer cet élément du stock ?")) return;
  state.stock = await window.pywebview.api.delete_stock_item(sid);
  renderStock();
  renderStockSpoolSelect();
  showToast("Élément supprimé du stock.");
};

function resetStockForm() {
  document.getElementById("stock_edit_id").value = "";
  document.getElementById("stock_name").value = "";
  document.getElementById("stock_color_name").value = "Noir";
  document.getElementById("stock_initial_g").value = "1000";
  document.getElementById("stock_remaining_g").value = "1000";
  document.getElementById("stock_price").value = "20";
  document.getElementById("stock_alert_g").value = "200";
  document.getElementById("stockFormTitle").textContent = "Ajouter une bobine / bouteille";
  document.getElementById("btnCancelStockEdit").style.display = "none";
}

async function saveStockForm() {
  const name = document.getElementById("stock_name").value.trim();
  if (!name) {
    showToast("Entrez un nom pour la bobine ou bouteille.");
    return;
  }
  const item = {
    id: document.getElementById("stock_edit_id").value || undefined,
    name,
    technology: document.getElementById("stock_tech").value,
    material: document.getElementById("stock_material").value,
    color_name: document.getElementById("stock_color_name").value.trim(),
    color_hex: document.getElementById("stock_color_hex").value,
    initial_g: parseFloat(document.getElementById("stock_initial_g").value) || 1000,
    remaining_g: parseFloat(document.getElementById("stock_remaining_g").value) || 0,
    price_per_kg: parseFloat(document.getElementById("stock_price").value) || 0,
    alert_g: parseFloat(document.getElementById("stock_alert_g").value) || 0,
  };
  state.stock = await window.pywebview.api.save_stock_item(item);
  resetStockForm();
  renderStock();
  renderStockSpoolSelect();
  showToast(`« ${name} » enregistré dans le stock.`);
}

async function initApp() {
  const boot = await window.pywebview.api.bootstrap();
  state.presets = boot.presets;
  state.config = boot.config;
  state.profiles = boot.profiles || [];
  state.stock = boot.stock || [];

  populateMaterialPresets();
  populateStockMaterialSelect();
  renderProfilesSelect();
  renderStockSpoolSelect();
  renderStock();
  loadCompanyFields(boot.config);
  document.getElementById("quote_number").value = boot.next_quote_number;
  document.getElementById("quote_date").value = new Date().toLocaleDateString("fr-FR");

  // Appliquer les valeurs par défaut de l'atelier
  const d = boot.config.defaults || {};
  if (d.kwh_price != null) document.getElementById("kwh_price").value = d.kwh_price;
  if (d.machine_price != null) document.getElementById("machine_price").value = d.machine_price;
  if (d.machine_lifetime_h != null) document.getElementById("machine_lifetime_h").value = d.machine_lifetime_h;
  if (d.maintenance_per_h != null) document.getElementById("maintenance_per_h").value = d.maintenance_per_h;
  if (d.labor_rate_per_h != null) document.getElementById("labor_rate_per_h").value = d.labor_rate_per_h;

  renderQuoteItems();
  await renderHistory();
  await runCalculation();
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  const calcInputs = document.querySelectorAll("#tab-calc input, #tab-calc select");
  calcInputs.forEach((el) => {
    if (el.id === "material_name") {
      el.addEventListener("change", onMaterialChange);
    } else if (el.id === "machine_profile_select" || el.id === "new_profile_name" || el.id === "stock_spool_select") {
      // gérés séparément
    } else {
      el.addEventListener("input", runCalculation);
      el.addEventListener("change", runCalculation);
    }
  });

  document.getElementById("machine_profile_select").addEventListener("change", (e) => {
    if (e.target.value) applyMachineProfile(e.target.value);
  });
  document.getElementById("btnSaveProfile").addEventListener("click", saveCurrentProfile);
  document.getElementById("btnDeleteProfile").addEventListener("click", deleteCurrentProfile);
  document.getElementById("stock_spool_select").addEventListener("change", onStockSpoolSelected);
  document.getElementById("btnDeductFromStock").addEventListener("click", deductUsedFromStock);
  document.getElementById("btnSaveStock").addEventListener("click", saveStockForm);
  document.getElementById("btnCancelStockEdit").addEventListener("click", resetStockForm);

  document.getElementById("quote_discount").addEventListener("input", updateQuoteTotals);

  document.getElementById("btnLoadExample").addEventListener("click", async () => {
    const ex = await window.pywebview.api.get_example();
    setCalcInputs(ex);
    await runCalculation();
    showToast("Exemple « Manège BTS » chargé.");
  });

  document.getElementById("btnAddToQuote").addEventListener("click", addCurrentProjectToQuote);

  document.getElementById("btnAddManualLine").addEventListener("click", () => {
    state.quoteItems.push({
      title: "Prestation personnalisée",
      details: "Modélisation / Finition",
      quantity: 1,
      unit_ht: 25.0,
      vat_percent: 0,
    });
    renderQuoteItems();
  });

  document.getElementById("btnSaveCompany").addEventListener("click", async () => {
    const company = {
      name: document.getElementById("comp_name").value.trim(),
      address: document.getElementById("comp_address").value.trim(),
      phone: document.getElementById("comp_phone").value.trim(),
      email: document.getElementById("comp_email").value.trim(),
      siret: document.getElementById("comp_siret").value.trim(),
      validity_days: parseInt(document.getElementById("comp_validity").value, 10) || 30,
      vat_mention: document.getElementById("comp_vat_mention").value.trim(),
      payment_terms: document.getElementById("comp_payment_terms").value.trim(),
    };
    await window.pywebview.api.save_company(company);
    showToast("Informations entreprise enregistrées !");
  });

  document.getElementById("btnGeneratePDF").addEventListener("click", async () => {
    if (state.quoteItems.length === 0) {
      showToast("Ajoutez au moins une ligne au devis avant d'exporter.");
      return;
    }
    const payload = {
      quote_number: document.getElementById("quote_number").value.trim(),
      issue_date: document.getElementById("quote_date").value.trim(),
      discount_percent: parseFloat(document.getElementById("quote_discount").value) || 0,
      delivery_delay: document.getElementById("quote_delay").value.trim(),
      notes: document.getElementById("quote_notes").value.trim(),
      client: {
        name: document.getElementById("client_name").value.trim() || "Client",
        email: document.getElementById("client_email").value.trim(),
        phone: document.getElementById("client_phone").value.trim(),
        address: document.getElementById("client_address").value.trim(),
      },
      items: state.quoteItems,
    };
    const res = await window.pywebview.api.export_quote_pdf(payload);
    if (res.ok) {
      document.getElementById("quote_number").value = res.next_quote_number;
      await renderHistory();
      showToast(`Devis PDF généré : ${res.filename}`);
    } else {
      showToast(`Erreur : ${res.error}`);
    }
  });

  document.getElementById("btnOpenFolder").addEventListener("click", () => {
    window.pywebview.api.open_export_folder();
  });

  window.addEventListener("pywebviewready", initApp);
  if (window.pywebview && window.pywebview.api) {
    initApp();
  }
});
