(function () {
  "use strict";
  const KEY = "rockid.v1";
  const SPECS = window.SPECIMENS.filter(s => s.photos && s.photos.length);
  const BY_ID = Object.fromEntries(SPECS.map(s => [s.id, s]));
  const $ = id => document.getElementById(id);

  // ---------- storage ----------
  function load() {
    try {
      const s = JSON.parse(localStorage.getItem(KEY));
      if (s && s.cards) return s;
    } catch (e) { /* fall through */ }
    return { turn: 0, cards: {}, order: [], opts: { star: true, minerals: true, rocks: true } };
  }
  const store = load();
  store.opts = Object.assign({ star: true, minerals: true, rocks: true }, store.opts);
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(store)); } catch (e) { /* quota */ } };

  function pool() {
    const o = store.opts;
    return SPECS.filter(s => (o.star || !s.star) && (s.kind === "Mineral" ? o.minerals : o.rocks)).map(s => s.id);
  }
  let sched = new SRS.Scheduler(store, pool());

  // ---------- state for the current card ----------
  let cur = null;   // {id, why, photo, hints, retried, done, snapshot}

  const imgSrc = (sp, i) => `images/${sp.id}/${sp.photos[i].f}`;
  const classLine = sp => [sp.kind === "Rock" ? `${sp.cls} rock` : `Mineral · ${sp.cls}`, sp.grp].filter(Boolean).join(" · ");

  function hintList(sp) {
    const h = [];
    h.push(sp.kind === "Rock" ? `It's a rock: ${sp.cls.toLowerCase()}.` : `It's a mineral: ${sp.cls.toLowerCase()}.`);
    h.push((sp.grp ? sp.grp + ". " : "") + sp.props[0]);
    if (sp.props[1]) h.push(sp.props[1]);
    const target = sp.name.split("/")[0].replace(/\s*\(.*?\)/g, "");
    h.push(`<span class="letters">${target.split("").map((ch, i) => i === 0 ? ch : (/[a-z]/i.test(ch) ? "_" : ch === " " ? "&nbsp;&nbsp;" : ch)).join(" ")}</span>`);
    return h;
  }

  function preload(sp, i) { const im = new Image(); im.src = imgSrc(sp, i); }

  function showPhoto(sp, i) {
    const img = $("photo");
    img.classList.add("loading");
    img.onload = () => img.classList.remove("loading");
    img.src = imgSrc(sp, i);
    $("photoCount").textContent = `Photo ${i + 1} of ${sp.photos.length}`;
  }

  function nextCard() {
    sched.pool = pool();
    const pick = sched.next();
    if (!pick) {
      $("badge").textContent = "";
      $("photo").removeAttribute("src");
      $("photoCount").textContent = "No specimens selected. Turn some on in Settings.";
      return;
    }
    const sp = BY_ID[pick.id];
    const photo = sched.photoFor(pick.id, sp.photos.length);
    sched.card(pick.id).photo = photo;
    cur = { id: pick.id, why: pick.why, photo, hints: 0, retried: false, done: false, snapshot: null };
    const labels = { new: "New specimen", relearn: "Relearning", review: "Review", extra: "Extra practice" };
    const b = $("badge"); b.textContent = labels[pick.why]; b.className = "badge " + pick.why;
    showPhoto(sp, photo);
    $("askPanel").hidden = false;
    $("resultPanel").hidden = true;
    $("partialMsg").hidden = true;
    $("hints").innerHTML = "";
    $("btnHint").disabled = false;
    $("answer").value = "";
    $("answer").focus();
    renderStats();
    // Warm the cache for whatever is likely next.
    const peek = sched.next();
    if (peek && peek.id !== pick.id) preload(BY_ID[peek.id], 0);
  }

  function showHint() {
    if (!cur || cur.done) return;
    const sp = BY_ID[cur.id], list = hintList(sp);
    if (cur.hints >= list.length) return;
    const li = document.createElement("li");
    li.innerHTML = list[cur.hints++];
    $("hints").appendChild(li);
    if (cur.hints >= list.length) $("btnHint").disabled = true;
    $("answer").focus();
  }

  function newPhoto() {
    if (!cur) return;
    const sp = BY_ID[cur.id];
    if (sp.photos.length < 2) return;
    let p; do { p = Math.floor(Math.random() * sp.photos.length); } while (p === cur.photo);
    cur.photo = p;
    sched.card(cur.id).photo = p;
    showPhoto(sp, p);
    if (cur.done) renderMorePhotos(sp);
    else $("answer").focus();
  }

  function submit(e) {
    if (e) e.preventDefault();
    if (!cur || cur.done) return;
    const input = $("answer").value;
    if (!input.trim()) { $("answer").focus(); return; }
    const sp = BY_ID[cur.id];
    const g = Grader.grade(input, sp, SPECS);
    if (g.result === "partial" && !cur.retried) {
      cur.retried = true;
      const m = $("partialMsg");
      m.textContent = g.note + " One more try.";
      m.hidden = false;
      $("answer").select();
      return;
    }
    let quality;
    if (g.result === "correct") quality = (cur.hints || cur.retried) ? "hard" : "good";
    else quality = "again";
    // The user agreed that a not-specific-enough first answer counts as a miss.
    if (cur.retried && g.result === "correct") quality = "again";
    finish(quality, g, input);
  }

  function giveUp() {
    if (!cur || cur.done) return;
    finish("again", { result: "wrong", guessId: null }, "");
  }

  function finish(quality, g, input) {
    cur.done = true;
    cur.snapshot = JSON.stringify(sched.card(cur.id));
    cur.snapTurn = store.turn;
    cur.quality = quality;
    sched.answer(cur.id, quality, g.guessId);
    save();
    renderResult(quality, g, input);
    renderStats();
  }

  function renderResult(quality, g, input) {
    const sp = BY_ID[cur.id];
    $("askPanel").hidden = true;
    $("resultPanel").hidden = false;
    const v = $("verdict");
    const you = input ? `<span class="you">You said: ${escapeHtml(input)}</span>` : "";
    if (g.result === "correct" && quality === "good") {
      v.className = "verdict good"; v.innerHTML = (g.typo ? "Correct (check spelling)" : "Correct!") + you;
    } else if (g.result === "correct") {
      v.className = "verdict hard";
      v.innerHTML = (cur.retried ? "Right after a retry. Counted as a miss, it'll come back soon" : "Correct with hints. It'll come back sooner") + you;
    } else {
      v.className = "verdict bad"; v.innerHTML = (input ? "Not quite" : "Here's the answer") + you;
    }
    $("answerName").textContent = sp.name;
    $("answerClass").textContent = classLine(sp) + (sp.star ? " · State/Nationals only (*)" : "");
    $("answerProps").innerHTML = sp.props.map(p => `<li>${escapeHtml(p)}</li>`).join("");
    const cmp = $("compare");
    if (g.result === "wrong" && g.guessId && BY_ID[g.guessId]) {
      const o = BY_ID[g.guessId];
      cmp.hidden = false;
      cmp.innerHTML = `<h3>What ${escapeHtml(o.name)} looks like:</h3>
        <div class="cmp-row"><img src="${imgSrc(o, 0)}" alt="${escapeHtml(o.name)}" data-zoom="${imgSrc(o, 0)}">
        <p>${o.props.map(escapeHtml).join("<br>")}</p></div>`;
    } else { cmp.hidden = true; cmp.innerHTML = ""; }
    renderMorePhotos(sp);
    $("btnOverride").hidden = g.result !== "wrong" || !input;
    $("btnNext").focus();
  }

  function renderMorePhotos(sp) {
    const box = $("morePhotos");
    box.innerHTML = sp.photos.map((p, i) =>
      `<img src="${imgSrc(sp, i)}" data-i="${i}" class="${i === cur.photo ? "on" : ""}" alt="${escapeHtml(sp.name)} photo ${i + 1}" loading="lazy">`).join("");
    const p = sp.photos[cur.photo];
    $("credit").innerHTML = `Photo: ${escapeHtml(p.a || "Unknown")} · <a href="${p.lu || "#"}" target="_blank" rel="noopener">${escapeHtml(p.l)}</a> · <a href="${p.u}" target="_blank" rel="noopener">source</a>`;
  }

  function override() {
    if (!cur || !cur.done || !cur.snapshot) return;
    store.cards[cur.id] = JSON.parse(cur.snapshot);
    store.turn = cur.snapTurn;
    sched.answer(cur.id, "good", null);
    save();
    const v = $("verdict");
    v.className = "verdict good"; v.textContent = "Marked correct";
    $("btnOverride").hidden = true;
    renderStats();
  }

  // ---------- header stats ----------
  function renderStats() {
    const c = sched.counts();
    $("stats").innerHTML =
      `<span class="chip c-due">Due <b>${c.due}</b></span>` +
      `<span class="chip c-learning">Learning <b>${c.learning}</b></span>` +
      `<span class="chip">New <b>${c.new}</b></span>` +
      `<span class="chip c-known">Learned <b>${c.known}</b>/${c.total}</span>`;
  }

  // ---------- progress dialog ----------
  function renderProgress() {
    const inPool = new Set(pool());
    const groups = {};
    SPECS.forEach(s => {
      const k = s.kind === "Rock" ? `Rocks · ${s.cls}` : `Minerals · ${s.cls}`;
      (groups[k] = groups[k] || []).push(s);
    });
    const tally = { new: 0, learning: 0, known: 0, mastered: 0 };
    SPECS.forEach(s => { if (inPool.has(s.id)) tally[sched.mastery(s.id)]++; });
    const total = inPool.size || 1;
    const seg = k => `<span class="m-${k}" style="width:${tally[k] / total * 100}%"></span>`;
    let html = `<div class="prog-sum">
      <div><b>${tally.mastered}</b>mastered</div><div><b>${tally.known}</b>learned</div>
      <div><b>${tally.learning}</b>learning</div><div><b>${tally.new}</b>not seen</div></div>
      <div class="bar">${seg("mastered")}${seg("known")}${seg("learning")}</div>`;
    // Most-confused pairs.
    const conf = [];
    for (const [id, c] of Object.entries(store.cards)) {
      for (const [other, n] of Object.entries(c.confused || {})) if (BY_ID[id] && BY_ID[other]) conf.push([n, id, other]);
    }
    conf.sort((a, b) => b[0] - a[0]);
    if (conf.length) {
      html += `<div class="prog-group"><h3>Most mixed up</h3><ul class="confusions">` +
        conf.slice(0, 8).map(([n, id, o]) => `<li><b>${escapeHtml(BY_ID[id].name)}</b> called <b>${escapeHtml(BY_ID[o].name)}</b> ${n}×</li>`).join("") +
        `</ul></div>`;
    }
    for (const [g, list] of Object.entries(groups)) {
      html += `<div class="prog-group"><h3>${escapeHtml(g)}</h3><div class="prog-grid">` + list.map(s => {
        const c = store.cards[s.id], m = sched.mastery(s.id);
        const acc = c && c.seen ? Math.round(c.right / c.seen * 100) + "%" : "";
        return `<div class="prog-item${inPool.has(s.id) ? "" : " off"}" title="${c ? `${c.right}/${c.seen} right` : "not seen"}"><i class="m-${m}"></i>${escapeHtml(s.name)}${s.star ? "*" : ""}<span class="acc">${acc}</span></div>`;
      }).join("") + `</div></div>`;
    }
    $("progressBody").innerHTML = html;
  }

  // ---------- settings ----------
  function syncSettings() {
    $("optStar").checked = store.opts.star;
    $("optMinerals").checked = store.opts.minerals;
    $("optRocks").checked = store.opts.rocks;
    $("poolInfo").textContent = `${pool().length} of ${SPECS.length} specimens selected.`;
  }
  function onOpt() {
    store.opts.star = $("optStar").checked;
    store.opts.minerals = $("optMinerals").checked;
    store.opts.rocks = $("optRocks").checked;
    save(); syncSettings();
    sched.pool = pool();
    renderStats();
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function zoom(src) { $("zoomImg").src = src; $("dlgZoom").showModal(); }

  // ---------- wiring ----------
  $("answerForm").addEventListener("submit", submit);
  $("btnHint").onclick = showHint;
  $("btnNewPhoto").onclick = newPhoto;
  $("btnGiveUp").onclick = giveUp;
  $("btnNext").onclick = nextCard;
  $("btnOverride").onclick = override;
  $("photo").onclick = () => $("photo").src && zoom($("photo").src);
  $("btnZoom").onclick = () => $("photo").src && zoom($("photo").src);
  $("morePhotos").onclick = e => {
    const i = e.target.dataset && e.target.dataset.i;
    if (i === undefined) return;
    cur.photo = +i; showPhoto(BY_ID[cur.id], cur.photo); renderMorePhotos(BY_ID[cur.id]);
  };
  $("compare").onclick = e => { if (e.target.dataset.zoom) zoom(e.target.dataset.zoom); };
  $("btnProgress").onclick = () => { renderProgress(); $("dlgProgress").showModal(); };
  $("btnSettings").onclick = () => { syncSettings(); $("dlgSettings").showModal(); };
  $("btnHow").onclick = () => $("dlgHow").showModal();
  ["optStar", "optMinerals", "optRocks"].forEach(id => $(id).onchange = onOpt);
  $("btnReset").onclick = () => {
    if (!confirm("Erase all progress? This can't be undone.")) return;
    store.turn = 0; store.cards = {}; store.order = [];
    save(); $("dlgSettings").close(); nextCard();
  };
  document.querySelectorAll("[data-close]").forEach(b => b.onclick = () => b.closest("dialog").close());
  document.querySelectorAll("dialog").forEach(d => d.addEventListener("click", e => { if (e.target === d) d.close(); }));
  $("dlgSettings").addEventListener("close", () => { if (!cur || cur.done || !pool().includes(cur.id)) nextCard(); });

  document.addEventListener("keydown", e => {
    if (document.querySelector("dialog[open]")) return;
    if (e.altKey && !e.ctrlKey) {
      const k = e.key.toLowerCase();
      if (k === "h") { e.preventDefault(); showHint(); }
      else if (k === "p") { e.preventDefault(); newPhoto(); }
      else if (k === "d") { e.preventDefault(); giveUp(); }
      return;
    }
    if (e.key === "Enter" && cur && cur.done && document.activeElement.tagName !== "BUTTON") {
      e.preventDefault(); nextCard();
    }
  });

  nextCard();
})();
