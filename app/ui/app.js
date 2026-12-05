// 3D Devis — Logique interface & pont PyWebView

const state = {
  presets: {},
  profiles: [],
  stock: [],
  clients: [],
  catalog: [],
  production: [],
  amsRows: [],
  importedFiles: [],
  quoteItems: [],
  lastCalc: null,
  config: null,
  currentThumbnail: "",
};

let viewer3d = null;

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

function fmtDurationHours(totalHours) {
  const totalMins = Math.max(0, Math.round((Number(totalHours) || 0) * 60));
  const h = Math.floor(totalMins / 60);
  const m = totalMins % 60;
  if (h === 0) return `${m} min`;
  return m > 0 ? `${h} h ${String(m).padStart(2, "0")} min` : `${h} h`;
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
    fixed_fees: num("fixed_fees") + num("shipping_cost"),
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

  // Tarif dégressif par quantité si activé
  let tierDiscountPct = 0;
  if (document.getElementById("tier_discount_enabled").checked) {
    if (res.quantity >= 50) tierDiscountPct = 20;
    else if (res.quantity >= 10) tierDiscountPct = 10;
  }
  const factor = 1 - tierDiscountPct / 100;
  const effHt = round2(res.price_ht_per_piece * factor);
  const effVat = round2(res.vat_amount_per_piece * factor);
  const effTtc = round2(effHt + effVat);
  const effBatchTtc = round2(effTtc * res.quantity);

  res.effective_ht_per_piece = effHt;
  res.effective_ttc_per_piece = effTtc;
  res.tier_discount_pct = tierDiscountPct;
  state.lastCalc = { inputs, res };

  const unitLabel = inputs.technology === "RESIN" ? "ml" : "g";
  document.getElementById("box_material_cost").textContent = fmtEur(res.material_cost);
  document.getElementById("box_material_total").textContent = fmtEur(res.material_cost);
  document.getElementById("box_corrected_weight").textContent = `${fmtNum(res.corrected_weight)} ${unitLabel}`;
  document.getElementById("box_electricity_cost").textContent = fmtEur(res.electricity_cost);
  document.getElementById("box_depreciation_cost").textContent = fmtEur(res.depreciation_cost);
  document.getElementById("box_print_time").textContent = fmtDurationHours(res.total_print_hours);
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

  const feePct = Math.max(0, parseFloat(document.getElementById("platform_fee_percent").value) || 0);
  const netRow = document.getElementById("sum_net_profit_row");
  if (feePct > 0) {
    const netProfit = round2(effHt - res.total_cost_per_piece - effTtc * (feePct / 100));
    document.getElementById("sum_net_profit").textContent = fmtEur(netProfit);
    netRow.style.display = "flex";
  } else {
    netRow.style.display = "none";
  }

  const isEn = document.getElementById("langSelect")?.value === "en";
  document.getElementById("sum_ht").textContent = fmtEur(effHt);
  document.getElementById("sum_vat").textContent = fmtEur(effVat);
  document.getElementById("sum_breakeven").textContent = res.break_even_units
    ? `${res.break_even_units} ${isEn ? "units sold" : "objets vendus"}`
    : "—";

  document.getElementById("sum_ttc").textContent = fmtEur(effTtc);
  const tierText = tierDiscountPct > 0 ? ` • ${isEn ? "Volume discount" : "Remise volume"} -${tierDiscountPct}%` : "";
  const perUnit = isEn ? "per piece" : "par pièce";
  const batchLabel = isEn ? "Batch total" : "Total lot";
  document.getElementById("sum_batch_info").textContent =
    res.quantity > 1
      ? `${perUnit} (${batchLabel} ×${res.quantity} : ${fmtEur(effBatchTtc)}${tierText})`
      : `${perUnit}${tierText}`;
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
    const thumbHtml = item.thumbnail
      ? `<img src="${item.thumbnail}" class="thumb-mini" style="margin-right:8px;" />`
      : "";
    html += `<tr>
      <td>
        <div style="display:flex; align-items:center;">
          ${thumbHtml}
          <div style="flex:1;">
            <input type="text" value="${escapeHtml(item.title)}" onchange="updateLine(${idx}, 'title', this.value)" style="margin-bottom:4px; font-weight:600;" />
            <input type="text" value="${escapeHtml(item.details)}" onchange="updateLine(${idx}, 'details', this.value)" placeholder="Détails (matière, temps...)" style="font-size:12px; color:#a1a1aa;" />
          </div>
        </div>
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

function getCurrentStockUsage() {
  if (!state.lastCalc) return [];
  const { inputs, res } = state.lastCalc;
  if (document.getElementById("ams_enabled").checked && state.amsRows.length > 0) {
    const wasteFactor = 1 + Math.max(0, Number(inputs.waste_percent) || 0) / 100;
    return state.amsRows
      .filter((r) => r.spool_id && Number(r.grams) > 0)
      .map((r) => ({
        spool_id: r.spool_id,
        grams_per_piece: round2(Number(r.grams) * wasteFactor),
      }));
  }
  const sid = document.getElementById("stock_spool_select").value;
  if (sid) {
    return [{ spool_id: sid, grams_per_piece: res.corrected_weight }];
  }
  return [];
}

function addCurrentProjectToQuote() {
  if (!state.lastCalc) return;
  const { inputs, res } = state.lastCalc;
  const unit = inputs.technology === "RESIN" ? "ml" : "g";
  const unitHt = res.effective_ht_per_piece ?? res.price_ht_per_piece;
  state.quoteItems.push({
    title: inputs.project_name,
    details: `${inputs.technology} • ${inputs.material_name} • ${fmtNum(res.corrected_weight)} ${unit} • ${fmtDurationHours(res.total_print_hours)}`,
    quantity: res.quantity,
    unit_ht: unitHt,
    vat_percent: inputs.vat_percent,
    thumbnail: state.currentThumbnail || "",
    stock_usage: getCurrentStockUsage(),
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
  document.getElementById("comp_iban").value = c.iban || "";
  document.getElementById("comp_payment_link").value = c.payment_link || "";
  const logoEl = document.getElementById("comp_logo_status");
  if (logoEl) {
    logoEl.textContent = c.logo_path ? "Logo configuré ✓" : "Aucun logo";
  }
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
        <th>Statut</th>
        <th class="num">Total TTC</th>
        <th></th>
      </tr>
    </thead>
    <tbody>`;
  history.forEach((h, idx) => {
    const eid = escapeHtml(h.id || "");
    const st = h.status || "En attente";
    html += `<tr>
      <td style="font-weight:700;">${escapeHtml(h.quote_number)}</td>
      <td>${escapeHtml(h.client_name)}</td>
      <td>${escapeHtml(h.issue_date)}</td>
      <td>
        <select class="status-select" onchange="changeQuoteStatus('${eid}', this.value)">
          <option value="En attente" ${st === "En attente" ? "selected" : ""}>En attente</option>
          <option value="Accepté" ${st === "Accepté" ? "selected" : ""}>Accepté</option>
          <option value="Annulé" ${st === "Annulé" ? "selected" : ""}>Annulé</option>
          <option value="Refusé" ${st === "Refusé" ? "selected" : ""}>Refusé</option>
        </select>
      </td>
      <td class="num" style="font-weight:700; color:var(--accent);">${fmtEur(h.total_ttc)}</td>
      <td style="text-align:right; white-space:nowrap; display:flex; gap:6px; justify-content:flex-end;">
        <button class="btn btn-secondary btn-sm" onclick="openPdfFile('${escapeHtml(h.pdf_path).replace(/\\/g, "\\\\")}')">Ouvrir</button>
        <button class="btn btn-primary btn-sm" title="Convertir ce devis en Facture PDF" onclick="convertToInvoice('${eid}')">Facture</button>
        <button class="btn btn-danger" title="Supprimer de l'historique" onclick="deleteHistoryEntry('${eid}', ${idx})">✕</button>
      </td>
    </tr>`;
  });
  html += `</tbody></table>`;
  container.innerHTML = html;
}

window.changeQuoteStatus = async function (entryId, status) {
  if (!entryId) return;
  const res = await window.pywebview.api.set_quote_status(entryId, status);
  if (res && res.stock) {
    state.stock = res.stock;
    renderStock();
    renderStockSpoolSelect();
  }
  if (res && res.production) {
    state.production = res.production;
    renderProduction();
  }
  if (res && res.deducted_g > 0) {
    showToast(`Statut : ${status} — ${fmtNum(res.deducted_g)} g/ml déduits du stock !`);
  } else if (res && res.restocked_g > 0) {
    showToast(`Statut : ${status} — ${fmtNum(res.restocked_g)} g/ml remis en stock !`);
  } else {
    showToast(`Statut mis à jour : ${status}`);
  }
};

window.convertToInvoice = async function (entryId) {
  if (!entryId) return;
  const res = await window.pywebview.api.convert_quote_to_invoice(entryId);
  if (res.ok) {
    if (res.stock) {
      state.stock = res.stock;
      renderStock();
      renderStockSpoolSelect();
    }
    if (res.production) {
      state.production = res.production;
      renderProduction();
    }
    await renderHistory();
    const extra = res.deducted_g > 0 ? ` (${fmtNum(res.deducted_g)} g/ml déduits du stock)` : "";
    showToast(`Facture PDF générée : ${res.filename}${extra}`);
  } else {
    showToast(`Erreur : ${res.error}`);
  }
};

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

/* --- IMPORT SLICER (.GCODE / .3MF / .STL) 1 PAR 1 --- */
function renderImportedFiles() {
  const listEl = document.getElementById("importedFilesList");
  const summaryEl = document.getElementById("importedFilesSummary");
  const clearBtn = document.getElementById("btnClearImportedFiles");

  if (state.importedFiles.length === 0) {
    listEl.style.display = "none";
    listEl.innerHTML = "";
    clearBtn.style.display = "none";
    summaryEl.textContent = "Aucun fichier importé";
    return;
  }

  listEl.style.display = "flex";
  clearBtn.style.display = "inline-flex";

  let totalW = 0;
  let totalH = 0;
  listEl.innerHTML = state.importedFiles
    .map((f, idx) => {
      const w = Number(f.weight_g) || 0;
      const h = (Number(f.print_hours) || 0) + (Number(f.print_minutes) || 0) / 60;
      totalW += w;
      totalH += h;
      const dur = fmtDurationHours(h);
      return `<div class="imported-file-chip">
        <span class="fname">${escapeHtml(f.filename)}</span>
        <span class="fmeta">${fmtNum(w)} g • ${dur}</span>
        <button class="fdel" type="button" title="Retirer ce fichier" onclick="removeImportedFile(${idx})">✕</button>
      </div>`;
    })
    .join("");

  summaryEl.textContent = `${state.importedFiles.length} fichier(s) • Total : ${fmtNum(totalW)} g • ${fmtDurationHours(totalH)}`;
}

window.removeImportedFile = async function (idx) {
  state.importedFiles.splice(idx, 1);
  await syncImportedFilesToCalculator();
};

async function clearImportedFiles() {
  state.importedFiles = [];
  document.getElementById("viewer3dCard").style.display = "none";
  state.currentThumbnail = "";
  renderImportedFiles();
}

async function syncImportedFilesToCalculator() {
  renderImportedFiles();
  if (state.importedFiles.length === 0) return;

  let totalW = 0;
  let totalH = 0;
  let anyEstimated = false;
  let totalVol = 0;
  let combinedTris = [];

  state.importedFiles.forEach((f) => {
    if (f.weight_g != null) totalW += Number(f.weight_g) || 0;
    if (f.print_hours != null) {
      totalH += (Number(f.print_hours) || 0) + (Number(f.print_minutes) || 0) / 60;
    }
    if (f.estimated) anyEstimated = true;
    totalVol += Number(f.volume_cm3) || 0;
    if (f.mesh && f.mesh.has_mesh && f.mesh.triangles) {
      combinedTris = combinedTris.concat(f.mesh.triangles);
    }
  });

  const hInt = Math.floor(totalH);
  let mInt = Math.round((totalH - hInt) * 60);
  let finalH = hInt;
  if (mInt === 60) {
    finalH += 1;
    mInt = 0;
  }

  document.getElementById("weight_used").value = round2(totalW);
  document.getElementById("print_hours").value = finalH;
  document.getElementById("print_minutes").value = mInt;

  const first = state.importedFiles[0];
  if (first && first.project_name) {
    document.getElementById("project_name").value =
      state.importedFiles.length === 1
        ? first.project_name
        : `${first.project_name} (${state.importedFiles.length} fichiers)`;
  }

  if (combinedTris.length > 0 && viewer3d) {
    document.getElementById("viewer3dCard").style.display = "block";
    viewer3d.setMesh(combinedTris);
    const dims = first.mesh && first.mesh.dimensions;
    const vol = totalVol > 0 ? ` • ${round2(totalVol)} cm³` : "";
    document.getElementById("viewer3dDims").textContent =
      state.importedFiles.length === 1 && dims
        ? `${dims.x} × ${dims.y} × ${dims.z} mm${vol}`
        : `${state.importedFiles.length} modèles${vol}`;
    state.currentThumbnail = viewer3d.captureThumbnail();
  }

  const noticeEl = document.getElementById("viewer3dNotice");
  if (noticeEl) {
    if (anyEstimated) {
      noticeEl.textContent = "Modèle non tranché : estimation depuis le volume 3D. Pour les valeurs exactes, exportez en .gcode ou .gcode.3mf depuis votre slicer.";
      noticeEl.style.display = "block";
    } else {
      noticeEl.style.display = "none";
    }
  }

  await runCalculation();
}

async function importSlicerFile() {
  const res = await window.pywebview.api.pick_slicer_file();
  if (res.cancelled) return;
  if (!res.ok) {
    showToast(`Erreur import : ${res.error}`);
    return;
  }

  const items = res.items || [res];
  items.forEach((item) => {
    const d = item.data || {};
    state.importedFiles.push({
      filename: d.filename || d.project_name || "fichier",
      project_name: d.project_name || "",
      weight_g: d.weight_g,
      print_hours: d.print_hours,
      print_minutes: d.print_minutes,
      material: d.material,
      estimated: Boolean(d.estimated),
      volume_cm3: (item.mesh && item.mesh.volume_cm3) || d.volume_cm3 || 0,
      mesh: item.mesh || null,
    });
    if (d.material && state.importedFiles.length === 1) {
      const match = Object.keys(state.presets).find((k) => k.toLowerCase().includes(d.material.toLowerCase()));
      if (match) {
        document.getElementById("material_name").value = match;
        onMaterialChange();
      }
    }
  });

  await syncImportedFilesToCalculator();
  const last = state.importedFiles[state.importedFiles.length - 1];
  showToast(`« ${last.filename} » ajouté (${state.importedFiles.length} fichier(s) au total)`);
}

/* --- MULTI-COULEURS / AMS --- */
function renderAmsRows() {
  const container = document.getElementById("amsRows");
  container.innerHTML = "";
  state.amsRows.forEach((row, idx) => {
    const div = document.createElement("div");
    div.className = "ams-row";

    const sel = document.createElement("select");
    state.stock.forEach((s) => {
      const opt = document.createElement("option");
      opt.value = s.id;
      opt.textContent = `${s.name} (${s.color_name || ""})`;
      if (s.id === row.spool_id) opt.selected = true;
      sel.appendChild(opt);
    });
    if (state.stock.length === 0) {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = "Aucune bobine en stock";
      sel.appendChild(opt);
    }
    sel.addEventListener("change", () => {
      state.amsRows[idx].spool_id = sel.value;
      syncAmsToInputs();
    });

    const inp = document.createElement("input");
    inp.type = "number";
    inp.min = "0";
    inp.step = "1";
    inp.value = row.grams;
    inp.placeholder = "g";
    inp.addEventListener("input", () => {
      state.amsRows[idx].grams = parseFloat(inp.value) || 0;
      syncAmsToInputs();
    });

    const delBtn = document.createElement("button");
    delBtn.className = "btn btn-danger";
    delBtn.textContent = "✕";
    delBtn.type = "button";
    delBtn.addEventListener("click", () => {
      state.amsRows.splice(idx, 1);
      renderAmsRows();
      syncAmsToInputs();
    });

    div.appendChild(sel);
    div.appendChild(inp);
    div.appendChild(delBtn);
    container.appendChild(div);
  });
}

function syncAmsToInputs() {
  if (!document.getElementById("ams_enabled").checked || state.amsRows.length === 0) return;
  let totalG = 0;
  let totalCost = 0;
  state.amsRows.forEach((r) => {
    const g = Math.max(0, Number(r.grams) || 0);
    const spool = state.stock.find((s) => s.id === r.spool_id);
    const price = spool ? Number(spool.price_per_kg) || 20 : Number(document.getElementById("material_price").value) || 20;
    totalG += g;
    totalCost += (g / 1000) * price;
  });
  document.getElementById("weight_used").value = round2(totalG);
  if (totalG > 0) {
    document.getElementById("material_price").value = round2((totalCost / totalG) * 1000);
  }
  runCalculation();
}

/* --- CATALOGUE DE PIÈCES --- */
async function saveCurrentToCatalog() {
  if (!state.lastCalc) return;
  const { inputs, res } = state.lastCalc;
  const entry = {
    name: inputs.project_name || "Pièce sans nom",
    inputs,
    thumbnail: state.currentThumbnail || "",
    stock_usage: getCurrentStockUsage(),
    summary: {
      price_ht: res.price_ht_per_piece,
      price_ttc: res.price_ttc_per_piece,
      corrected_weight: res.corrected_weight,
      total_print_hours: res.total_print_hours,
    },
  };
  state.catalog = await window.pywebview.api.save_catalog_entry(entry);
  renderCatalog();
  showToast(`« ${entry.name} » ajouté au catalogue !`);
}

function renderCatalog() {
  const container = document.getElementById("catalogContainer");
  if (!state.catalog || state.catalog.length === 0) {
    container.innerHTML = `<div class="empty-state">Votre catalogue est vide.<br>Calculez une pièce puis cliquez sur <strong>« Sauvegarder dans le catalogue »</strong>.</div>`;
    return;
  }
  let html = `<table class="quote-table">
    <thead>
      <tr>
        <th>Pièce / Modèle</th>
        <th>Matière</th>
        <th class="num">Poids</th>
        <th class="num">Durée</th>
        <th class="num">P.U. HT</th>
        <th class="num">P.U. TTC</th>
        <th></th>
      </tr>
    </thead>
    <tbody>`;
  state.catalog.forEach((c) => {
    const inp = c.inputs || {};
    const sum = c.summary || {};
    const unit = inp.technology === "RESIN" ? "ml" : "g";
    const thumb = c.thumbnail ? `<img src="${c.thumbnail}" class="thumb-mini" style="margin-right:8px;" />` : "";
    html += `<tr>
      <td style="font-weight:700;">${thumb}${escapeHtml(c.name)}</td>
      <td>${escapeHtml(inp.technology || "FDM")} • ${escapeHtml(inp.material_name || "")}</td>
      <td class="num">${fmtNum(sum.corrected_weight)} ${unit}</td>
      <td class="num">${fmtDurationHours(sum.total_print_hours)}</td>
      <td class="num">${fmtEur(sum.price_ht)}</td>
      <td class="num" style="font-weight:700; color:var(--accent);">${fmtEur(sum.price_ttc)}</td>
      <td style="text-align:right; white-space:nowrap; display:flex; gap:6px; justify-content:flex-end;">
        <button class="btn btn-secondary btn-sm" onclick="loadCatalogToCalc('${escapeHtml(c.id)}')">Calculateur</button>
        <button class="btn btn-primary btn-sm" onclick="addCatalogToQuote('${escapeHtml(c.id)}')">+ Devis</button>
        <button class="btn btn-danger" onclick="deleteCatalogEntry('${escapeHtml(c.id)}')">✕</button>
      </td>
    </tr>`;
  });
  html += `</tbody></table>`;
  container.innerHTML = html;
}

window.loadCatalogToCalc = async function (cid) {
  const item = state.catalog.find((c) => c.id === cid);
  if (!item || !item.inputs) return;
  setCalcInputs(item.inputs);
  await runCalculation();
  switchTab("calc");
  showToast(`« ${item.name} » chargé dans le calculateur.`);
};

window.addCatalogToQuote = function (cid) {
  const item = state.catalog.find((c) => c.id === cid);
  if (!item) return;
  const inp = item.inputs || {};
  const sum = item.summary || {};
  const unit = inp.technology === "RESIN" ? "ml" : "g";
  state.quoteItems.push({
    title: item.name,
    details: `${inp.technology || "FDM"} • ${inp.material_name || ""} • ${fmtNum(sum.corrected_weight)} ${unit} • ${fmtDurationHours(sum.total_print_hours)}`,
    quantity: inp.quantity || 1,
    unit_ht: sum.price_ht || 0,
    vat_percent: inp.vat_percent || 0,
    thumbnail: item.thumbnail || "",
    stock_usage: item.stock_usage || [],
  });
  renderQuoteItems();
  showToast(`« ${item.name} » ajouté au devis !`);
};

window.deleteCatalogEntry = async function (cid) {
  if (!confirm("Supprimer cette pièce du catalogue ?")) return;
  state.catalog = await window.pywebview.api.delete_catalog_entry(cid);
  renderCatalog();
  showToast("Pièce supprimée du catalogue.");
};

/* --- CARNET DE CLIENTS --- */
function renderClientsSelect(selectedId = null) {
  const select = document.getElementById("saved_client_select");
  const prev = selectedId ?? select.value;
  select.innerHTML = `<option value="">— Nouveau client —</option>`;
  state.clients.forEach((c) => {
    const opt = document.createElement("option");
    opt.value = c.id;
    opt.textContent = c.name;
    select.appendChild(opt);
  });
  if (prev && state.clients.some((c) => c.id === prev)) {
    select.value = prev;
  }
}

function onClientSelected() {
  const cid = document.getElementById("saved_client_select").value;
  if (!cid) return;
  const c = state.clients.find((x) => x.id === cid);
  if (!c) return;
  document.getElementById("client_name").value = c.name || "";
  document.getElementById("client_email").value = c.email || "";
  document.getElementById("client_phone").value = c.phone || "";
  document.getElementById("client_address").value = c.address || "";
  showToast(`Client « ${c.name} » chargé.`);
}

async function saveCurrentClient() {
  const name = document.getElementById("client_name").value.trim();
  if (!name) {
    showToast("Entrez un nom de client avant de sauvegarder.");
    return;
  }
  const select = document.getElementById("saved_client_select");
  const existing = state.clients.find((c) => c.id === select.value || c.name.toLowerCase() === name.toLowerCase());
  const client = {
    id: existing ? existing.id : undefined,
    name,
    email: document.getElementById("client_email").value.trim(),
    phone: document.getElementById("client_phone").value.trim(),
    address: document.getElementById("client_address").value.trim(),
  };
  state.clients = await window.pywebview.api.save_client_entry(client);
  const saved = state.clients.find((c) => c.name === name);
  renderClientsSelect(saved ? saved.id : null);
  showToast(`Client « ${name} » enregistré !`);
}

async function deleteSelectedClient() {
  const cid = document.getElementById("saved_client_select").value;
  if (!cid) {
    showToast("Sélectionnez un client à supprimer.");
    return;
  }
  if (!confirm("Supprimer ce client du carnet ?")) return;
  state.clients = await window.pywebview.api.delete_client_entry(cid);
  renderClientsSelect("");
  showToast("Client supprimé du carnet.");
}

/* --- VÉRIFICATION DE MISE À JOUR --- */
async function checkUpdates() {
  try {
    const upd = await window.pywebview.api.check_for_updates();
    if (upd && upd.available) {
      const btn = document.getElementById("btnUpdateAvailable");
      btn.textContent = `Mise à jour v${upd.latest_version} disponible`;
      btn.style.display = "inline-block";
      btn.onclick = () => window.pywebview.api.open_url(upd.url);
    }
  } catch (e) {
    // Hors-ligne : ignorer silencieusement
  }
}

/* --- THÈME & LANGUE --- */
function applyTheme(themeName) {
  const t = themeName || "ember";
  document.documentElement.setAttribute("data-theme", t);
  const sel = document.getElementById("themeSelect");
  if (sel) sel.value = t;
}

function applyLanguage(lang) {
  const l = lang === "en" ? "en" : "fr";
  const dict = (window.I18N && window.I18N[l]) || {};
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (dict[key]) el.textContent = dict[key];
  });
  const sel = document.getElementById("langSelect");
  if (sel) sel.value = l;
  if (state.importedFiles.length === 0) {
    document.getElementById("importedFilesSummary").textContent = l === "en" ? "No file imported" : "Aucun fichier importé";
  }
  runCalculation();
}

/* --- PRODUCTION & SUIVI CLIENT --- */
function renderProduction() {
  const container = document.getElementById("productionContainer");
  if (!container) return;

  const orders = state.production || [];
  const todo = orders.filter((o) => o.stage === "À imprimer").length;
  const wip = orders.filter((o) => o.stage === "En cours").length;
  const post = orders.filter((o) => o.stage === "Post-traitement").length;
  const done = orders.filter((o) => o.stage === "Prêt / Expédié").length;

  document.getElementById("prod_kpi_todo").textContent = String(todo);
  document.getElementById("prod_kpi_wip").textContent = String(wip);
  document.getElementById("prod_kpi_post").textContent = String(post);
  document.getElementById("prod_kpi_done").textContent = String(done);

  const activeCount = todo + wip + post;
  const badge = document.getElementById("prodCountBadge");
  if (badge) {
    badge.textContent = String(activeCount);
    badge.style.display = activeCount > 0 ? "inline-block" : "none";
  }

  if (orders.length === 0) {
    container.innerHTML = `<div class="empty-state">Aucune commande en production.<br>Passez un devis en statut <strong>« Accepté »</strong> dans l'historique pour l'ajouter automatiquement ici.</div>`;
    return;
  }

  let html = `<table class="quote-table">
    <thead>
      <tr>
        <th>Commande / Client</th>
        <th>Pièces</th>
        <th>Étape</th>
        <th>N° de suivi</th>
        <th></th>
      </tr>
    </thead>
    <tbody>`;

  orders.forEach((o) => {
    const oid = escapeHtml(o.id);
    const itemsSummary = (o.items || [])
      .map((i) => `${i.quantity || 1}× ${escapeHtml(i.title || "Pièce")}`)
      .join(", ");
    const st = o.stage || "À imprimer";

    html += `<tr>
      <td>
        <div style="font-weight:700;">${escapeHtml(o.quote_number || "—")}</div>
        <div style="font-size:12px; color:var(--muted);">${escapeHtml(o.client_name || "")}</div>
      </td>
      <td style="max-width:260px; font-size:12.5px;">${itemsSummary || "—"}</td>
      <td>
        <select class="status-select" onchange="changeProdStage('${oid}', this.value)">
          <option value="À imprimer" ${st === "À imprimer" ? "selected" : ""}>À imprimer</option>
          <option value="En cours" ${st === "En cours" ? "selected" : ""}>En cours</option>
          <option value="Post-traitement" ${st === "Post-traitement" ? "selected" : ""}>Post-traitement</option>
          <option value="Prêt / Expédié" ${st === "Prêt / Expédié" ? "selected" : ""}>Prêt / Expédié</option>
        </select>
      </td>
      <td style="width:155px;">
        <input type="text" value="${escapeHtml(o.tracking_number || "")}" placeholder="N° suivi colis..." onchange="updateProdTracking('${oid}', this.value)" style="font-size:12px; padding:5px 8px;" />
      </td>
      <td style="text-align:right; white-space:nowrap; display:flex; gap:6px; justify-content:flex-end;">
        <button class="btn btn-secondary btn-sm" title="Envoyer un email d'avancement au client" onclick="notifyProdClient('${oid}')">Email</button>
        <button class="btn btn-primary btn-sm" title="Générer le Bon de livraison PDF" onclick="exportDeliveryNote('${oid}')">Bon livraison</button>
        <button class="btn btn-danger" onclick="removeProdOrder('${oid}')">✕</button>
      </td>
    </tr>`;
  });

  html += `</tbody></table>`;
  container.innerHTML = html;
}

window.changeProdStage = async function (oid, stage) {
  state.production = await window.pywebview.api.update_production_item(oid, stage, null, null);
  renderProduction();
  showToast(`Production : ${stage}`);
};

window.updateProdTracking = async function (oid, tracking) {
  state.production = await window.pywebview.api.update_production_item(oid, null, tracking.trim(), null);
  showToast("Numéro de suivi enregistré !");
};

window.notifyProdClient = function (oid) {
  const o = state.production.find((x) => x.id === oid);
  if (!o) return;
  const isEn = document.getElementById("langSelect")?.value === "en";
  const stageMapEn = {
    "À imprimer": "Queued for printing",
    "En cours": "Currently printing",
    "Post-traitement": "In post-processing",
    "Prêt / Expédié": "Ready / Shipped",
  };
  const stageTxt = isEn ? stageMapEn[o.stage] || o.stage : o.stage;
  const trk = o.tracking_number
    ? isEn
      ? `\nTracking number: ${o.tracking_number}`
      : `\nNuméro de suivi : ${o.tracking_number}`
    : "";
  const subject = isEn
    ? `Order update ${o.quote_number} — ${stageTxt}`
    : `Suivi de votre commande ${o.quote_number} — ${stageTxt}`;
  const body = isEn
    ? `Hello ${o.client_name},\n\nYour 3D printing order (${o.quote_number}) status is now: ${stageTxt}.${trk}\n\nBest regards.`
    : `Bonjour ${o.client_name},\n\nVoici l'avancement de votre commande d'impression 3D (${o.quote_number}) : ${stageTxt}.${trk}\n\nCordialement.`;
  window.pywebview.api.open_url(`mailto:${encodeURIComponent(o.client_email || "")}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`);
};

window.exportDeliveryNote = async function (oid) {
  const res = await window.pywebview.api.export_delivery_note_pdf(oid);
  if (res.ok) {
    showToast(`Bon de livraison généré : ${res.filename}`);
  } else {
    showToast(`Erreur : ${res.error}`);
  }
};

window.removeProdOrder = async function (oid) {
  if (!confirm("Retirer cette commande de la file de production ?")) return;
  state.production = await window.pywebview.api.delete_production_item(oid);
  renderProduction();
  showToast("Commande retirée de la production.");
};

/* --- TABLEAU DE BORD / STATISTIQUES --- */
async function renderDashboard() {
  if (!window.pywebview || !window.pywebview.api) return;
  const stats = await window.pywebview.api.get_dashboard_stats();
  document.getElementById("stat_ca_accepted").textContent = fmtEur(stats.ca_accepted);
  document.getElementById("stat_ca_pending").textContent = fmtEur(stats.ca_pending);
  document.getElementById("stat_counts").textContent = `${stats.accepted_count} / ${stats.total_quotes}`;
  document.getElementById("stat_conv_rate").textContent = `${stats.conversion_rate} %`;

  const monthEl = document.getElementById("statsMonthChart");
  if (!stats.by_month || stats.by_month.length === 0) {
    monthEl.innerHTML = `<div class="empty-state">Aucune donnée acceptée pour le moment.</div>`;
  } else {
    const maxVal = Math.max(1, ...stats.by_month.map((m) => m.total));
    monthEl.innerHTML = stats.by_month
      .map((m) => {
        const pct = Math.round((m.total / maxVal) * 100);
        return `<div class="bar-row">
          <span>${escapeHtml(m.month)}</span>
          <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
          <strong style="text-align:right;">${fmtEur(m.total)}</strong>
        </div>`;
      })
      .join("");
  }

  const cliEl = document.getElementById("statsTopClients");
  if (!stats.top_clients || stats.top_clients.length === 0) {
    cliEl.innerHTML = `<div class="empty-state">Aucun client avec devis accepté.</div>`;
  } else {
    cliEl.innerHTML = `<table class="quote-table"><thead><tr><th>Client</th><th class="num">CA TTC</th></tr></thead><tbody>${stats.top_clients
      .map((c) => `<tr><td style="font-weight:700;">${escapeHtml(c.name)}</td><td class="num" style="color:var(--accent); font-weight:700;">${fmtEur(c.total)}</td></tr>`)
      .join("")}</tbody></table>`;
  }
}

/* --- GLISSER-DÉPOSER FICHIERS --- */
function setupDragAndDrop() {
  const zone = document.getElementById("tab-calc");
  if (!zone) return;
  zone.addEventListener("dragover", (e) => {
    e.preventDefault();
    zone.classList.add("drag-over");
  });
  zone.addEventListener("dragleave", () => zone.classList.remove("drag-over"));
  zone.addEventListener("drop", async (e) => {
    e.preventDefault();
    zone.classList.remove("drag-over");
    const files = Array.from(e.dataTransfer?.files || []);
    for (const file of files) {
      const lower = file.name.toLowerCase();
      if (!lower.endsWith(".gcode") && !lower.endsWith(".3mf") && !lower.endsWith(".stl")) continue;
      const b64 = await new Promise((resolve) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result || "").split(",")[1] || "");
        reader.readAsDataURL(file);
      });
      const res = await window.pywebview.api.parse_slicer_bytes(file.name, b64);
      if (res && res.ok) {
        const d = res.data || {};
        state.importedFiles.push({
          filename: d.filename || file.name,
          project_name: d.project_name || file.name,
          weight_g: d.weight_g,
          print_hours: d.print_hours,
          print_minutes: d.print_minutes,
          material: d.material,
          estimated: Boolean(d.estimated),
          volume_cm3: (res.mesh && res.mesh.volume_cm3) || d.volume_cm3 || 0,
          mesh: res.mesh || null,
        });
      }
    }
    if (state.importedFiles.length > 0) {
      await syncImportedFilesToCalculator();
      showToast(`${files.length} fichier(s) importé(s) par glisser-déposer !`);
    }
  });
}

async function initApp() {
  const boot = await window.pywebview.api.bootstrap();
  state.presets = boot.presets;
  state.config = boot.config;
  state.profiles = boot.profiles || [];
  state.stock = boot.stock || [];
  state.clients = boot.clients || [];
  state.catalog = boot.catalog || [];
  state.production = boot.production || [];

  if (boot.app_version) {
    document.getElementById("appVersionBadge").textContent = `v${boot.app_version}`;
  }

  applyTheme(boot.config.theme || "ember");
  applyLanguage(boot.config.language || "fr");

  populateMaterialPresets();
  populateStockMaterialSelect();
  renderProfilesSelect();
  renderStockSpoolSelect();
  renderStock();
  renderClientsSelect();
  renderCatalog();
  renderProduction();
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
  await renderDashboard();
  await runCalculation();
  setupDragAndDrop();
  checkUpdates();
}

document.addEventListener("DOMContentLoaded", () => {
  if (window.SimpleViewer3D) {
    viewer3d = new window.SimpleViewer3D("viewer3dCanvas");
  }
  const btnCap = document.getElementById("btnCaptureThumb");
  if (btnCap) {
    btnCap.addEventListener("click", () => {
      if (!viewer3d) return;
      state.currentThumbnail = viewer3d.captureThumbnail();
      showToast("Miniature 3D capturée pour le devis et le catalogue !");
    });
  }

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      switchTab(btn.dataset.tab);
      if (btn.dataset.tab === "stats") renderDashboard();
    });
  });

  document.getElementById("themeSelect").addEventListener("change", async (e) => {
    const t = e.target.value;
    applyTheme(t);
    await window.pywebview.api.save_preferences(null, t);
    showToast("Thème appliqué (interface & PDF) !");
  });

  document.getElementById("langSelect").addEventListener("change", async (e) => {
    const l = e.target.value;
    applyLanguage(l);
    await window.pywebview.api.save_preferences(l, null);
    showToast(l === "en" ? "Language switched to English!" : "Langue passée en Français !");
  });

  document.getElementById("shipping_preset").addEventListener("change", (e) => {
    if (e.target.value !== "custom") {
      document.getElementById("shipping_cost").value = e.target.value;
      runCalculation();
    }
  });

  document.getElementById("platform_fee_preset").addEventListener("change", (e) => {
    if (e.target.value !== "custom") {
      document.getElementById("platform_fee_percent").value = e.target.value;
      runCalculation();
    }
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
  document.getElementById("btnImportSlicer").addEventListener("click", importSlicerFile);
  document.getElementById("btnClearImportedFiles").addEventListener("click", clearImportedFiles);
  document.getElementById("stock_spool_select").addEventListener("change", onStockSpoolSelected);
  document.getElementById("btnDeductFromStock").addEventListener("click", deductUsedFromStock);
  document.getElementById("btnSaveStock").addEventListener("click", saveStockForm);
  document.getElementById("btnCancelStockEdit").addEventListener("click", resetStockForm);
  document.getElementById("btnSaveToCatalog").addEventListener("click", saveCurrentToCatalog);
  document.getElementById("saved_client_select").addEventListener("change", onClientSelected);
  document.getElementById("btnSaveClient").addEventListener("click", saveCurrentClient);
  document.getElementById("btnDeleteClient").addEventListener("click", deleteSelectedClient);

  document.getElementById("ams_enabled").addEventListener("change", (e) => {
    const show = e.target.checked;
    document.getElementById("amsContainer").style.display = show ? "block" : "none";
    if (show && state.amsRows.length === 0) {
      state.amsRows.push({ spool_id: state.stock[0]?.id || "", grams: 50 });
      renderAmsRows();
    }
    syncAmsToInputs();
  });

  document.getElementById("btnAddAmsRow").addEventListener("click", () => {
    state.amsRows.push({ spool_id: state.stock[0]?.id || "", grams: 20 });
    renderAmsRows();
    syncAmsToInputs();
  });

  document.getElementById("btnPickLogo").addEventListener("click", async () => {
    const res = await window.pywebview.api.pick_logo_file();
    if (res.cancelled) return;
    if (res.ok) {
      document.getElementById("comp_logo_status").textContent = "Logo configuré ✓";
      showToast("Logo enregistré !");
    } else {
      showToast(`Erreur logo : ${res.error}`);
    }
  });

  document.getElementById("btnClearLogo").addEventListener("click", async () => {
    await window.pywebview.api.clear_company_logo();
    document.getElementById("comp_logo_status").textContent = "Aucun logo";
    showToast("Logo retiré.");
  });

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
      iban: document.getElementById("comp_iban").value.trim(),
      payment_link: document.getElementById("comp_payment_link").value.trim(),
    };
    await window.pywebview.api.save_company(company);
    showToast("Informations entreprise enregistrées !");
  });

  document.getElementById("btnSendEmail").addEventListener("click", () => {
    const email = document.getElementById("client_email").value.trim();
    const qnum = document.getElementById("quote_number").value.trim();
    const cname = document.getElementById("client_name").value.trim() || "Client";
    const total = document.getElementById("q_total_ttc").textContent;
    const isEn = document.getElementById("langSelect").value === "en";
    const subject = isEn ? `3D Printing Quote ${qnum}` : `Devis impression 3D N° ${qnum}`;
    const body = isEn
      ? `Hello ${cname},\n\nPlease find attached our quote ${qnum} for a total of ${total}.\n\nBest regards.`
      : `Bonjour ${cname},\n\nVeuillez trouver ci-joint notre devis N° ${qnum} d'un montant total de ${total}.\n\nCordialement.`;
    window.pywebview.api.open_url(`mailto:${encodeURIComponent(email)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`);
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
