// Wallpaper panel — current preview, location browser, image grid.
async function loadWallpaper(container) {
  container.innerHTML = `<h1 class="panel-title">Wallpaper</h1>`;
  const data = await api.get("/api/wallpaper/list");

  const PAGE = 120;
  const state = {
    current: data.current || "",
    path: data.listing?.path || "",
    listing: data.listing || { folders: [], images: [] },
    locations: data.locations || { builtin: [], saved: [] },
    recursive: false,
    hidden: false,
    filter: "",
    shown: PAGE,
  };

  const imgUrl = (p, thumb) =>
    `/api/wallpaper/serve?path=${encodeURIComponent(p)}${thumb ? "&thumb=1" : ""}`;
  const baseName = p => p.split("/").pop();
  const dirName = p => p.slice(0, p.lastIndexOf("/")) || "/";

  // ── Current wallpaper ─────────────────────────────────────
  const previewGroup = group("Current Wallpaper");
  const previewImg = el("img", "wp-current");
  previewImg.onerror = () => previewImg.style.display = "none";
  const wrap = el("div", "");
  wrap.style.cssText = "padding:12px 18px 4px";
  wrap.appendChild(previewImg);
  previewGroup.appendChild(wrap);

  const revealBtn = btn("Show folder", "btn-default btn-sm", () => {
    if (state.current) navigate(dirName(state.current));
  });
  const pathRow = row("Path", state.current || "Not set", revealBtn);
  pathRow.querySelector(".row-sub").classList.add("wp-path-sub");
  previewGroup.appendChild(pathRow);
  container.appendChild(previewGroup);

  function showPreview(path) {
    const sub = pathRow.querySelector(".row-sub");
    if (path) {
      previewImg.style.display = "";
      previewImg.src = `${imgUrl(path)}&t=${Date.now()}`;
      sub.textContent = path;
      sub.title = path;
    } else {
      previewImg.style.display = "none";
      sub.textContent = "Not set";
    }
    revealBtn.disabled = !path;
  }
  showPreview(state.current);

  // ── Location bar ──────────────────────────────────────────
  const locGroup = group("Location");
  const bar = el("div", "wp-locbar");

  const upBtn = iconBtn("↑", "Up one folder", () => state.listing.parent && navigate(state.listing.parent));
  const homeBtn = iconBtn("⌂", "Home folder", () => navigate("~"));
  const pathInput = el("input", "wp-path-input");
  pathInput.type = "text";
  pathInput.spellcheck = false;
  pathInput.placeholder = "Type a folder path and press Enter";
  pathInput.addEventListener("keydown", e => {
    if (e.key === "Enter") navigate(pathInput.value.trim());
    if (e.key === "Escape") pathInput.value = state.path;
  });
  const starBtn = iconBtn("☆", "Save this location", toggleSaved);
  bar.append(upBtn, homeBtn, pathInput, starBtn);
  locGroup.appendChild(bar);

  const actions = el("div", "wp-actions");
  actions.append(
    btn("Browse folder…", "btn-accent btn-sm", () => pickNative("folder")),
    btn("Open image…", "btn-default btn-sm", () => pickNative("file")),
    btn("Open in Files", "btn-default btn-sm", () =>
      api.post("/api/wallpaper/open-folder", { path: state.path })
        .then(r => !r.ok && toast("Couldn't open file manager"))),
  );
  locGroup.appendChild(actions);

  const chips = el("div", "wp-chips");
  locGroup.appendChild(chips);
  container.appendChild(locGroup);

  // ── Grid ──────────────────────────────────────────────────
  const headerTools = el("div", "wp-tools");
  const filterInput = el("input", "wp-filter");
  filterInput.type = "search";
  filterInput.placeholder = "Filter…";
  filterInput.addEventListener("input", () => {
    state.filter = filterInput.value.toLowerCase();
    state.shown = PAGE;
    renderGrid();
  });
  const recLabel = checkLabel("Subfolders", v => { state.recursive = v; refresh(); });
  const hidLabel = checkLabel("Hidden", v => { state.hidden = v; refresh(); });
  headerTools.append(filterInput, recLabel, hidLabel);

  const gridGroup = group("Wallpapers", headerTools);
  const crumbs = el("div", "wp-crumbs");
  const info = el("div", "wp-info");
  const grid = el("div", "wp-grid");
  const moreWrap = el("div", "wp-more");
  gridGroup.append(crumbs, info, grid, moreWrap);
  container.appendChild(gridGroup);

  // ── Behaviour ─────────────────────────────────────────────
  async function navigate(path, opts = {}) {
    if (!path) return;
    grid.innerHTML = "";
    grid.appendChild(spinner());
    const q = new URLSearchParams({ path });
    if (state.recursive) q.set("recursive", "1");
    if (state.hidden) q.set("hidden", "1");
    const res = await api.get(`/api/wallpaper/browse?${q}`);
    if (!res.ok) {
      toast(res.error || "Couldn't open folder");
      pathInput.value = state.path;
      renderGrid();
      return;
    }
    state.listing = res;
    state.path = res.path;
    if (!opts.keepFilter) { state.filter = ""; filterInput.value = ""; }
    state.shown = PAGE;
    renderAll();
  }

  function refresh() { navigate(state.path, { keepFilter: true }); }

  async function pickNative(mode) {
    toast(mode === "folder" ? "Opening folder chooser…" : "Opening file chooser…");
    const res = await api.post("/api/wallpaper/pick", { mode, start: state.path });
    if (!res.ok) {
      if (!res.cancelled) toast(res.error || "Chooser failed");
      return;
    }
    if (mode === "folder") {
      navigate(res.path);
    } else {
      await applyWallpaper(res.path);
      navigate(dirName(res.path));
    }
  }

  async function toggleSaved() {
    const saved = state.locations.saved.some(l => l.path === state.path);
    const res = await fetch("/api/wallpaper/locations", {
      method: saved ? "DELETE" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: state.path }),
    }).then(r => r.json());
    state.locations = res;
    toast(saved ? "Location removed" : "Location saved");
    renderLocation();
  }

  async function removeSaved(path) {
    state.locations = await fetch("/api/wallpaper/locations", {
      method: "DELETE",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path }),
    }).then(r => r.json());
    renderLocation();
  }

  async function applyWallpaper(path) {
    const res = await api.post("/api/wallpaper/set", { path });
    if (res.ok === false) { toast(res.error || "Couldn't set wallpaper"); return; }
    state.current = path;
    showPreview(path);
    grid.querySelectorAll(".wp-thumb").forEach(t =>
      t.classList.toggle("selected", t.dataset.path === path));
    toast("Wallpaper set");
  }

  // ── Rendering ─────────────────────────────────────────────
  function renderAll() { renderLocation(); renderCrumbs(); renderGrid(); }

  function renderLocation() {
    pathInput.value = state.path;
    upBtn.disabled = !state.listing.parent;
    const isSaved = state.locations.saved.some(l => l.path === state.path);
    starBtn.textContent = isSaved ? "★" : "☆";
    starBtn.classList.toggle("on", isSaved);
    starBtn.title = isSaved ? "Remove from saved locations" : "Save this location";

    chips.innerHTML = "";
    const add = (loc, removable) => {
      const c = el("div", `wp-chip${loc.path === state.path ? " active" : ""}${removable ? " saved" : ""}`);
      c.title = loc.path;
      c.appendChild(el("span", "", removable ? "★ " : ""));
      c.appendChild(document.createTextNode(loc.name));
      c.addEventListener("click", () => navigate(loc.path));
      if (removable) {
        const x = el("span", "wp-chip-x", "×");
        x.title = "Remove";
        x.addEventListener("click", e => { e.stopPropagation(); removeSaved(loc.path); });
        c.appendChild(x);
      }
      chips.appendChild(c);
    };
    state.locations.saved.forEach(l => add(l, true));
    state.locations.builtin.forEach(l => add(l, false));
  }

  function renderCrumbs() {
    crumbs.innerHTML = "";
    const parts = state.path.split("/").filter(Boolean);
    const root = el("span", "wp-crumb", "/");
    root.addEventListener("click", () => navigate("/"));
    crumbs.appendChild(root);
    parts.forEach((part, i) => {
      if (i > 0) crumbs.appendChild(el("span", "wp-crumb-sep", "›"));
      const target = "/" + parts.slice(0, i + 1).join("/");
      const c = el("span", `wp-crumb${i === parts.length - 1 ? " last" : ""}`);
      c.textContent = part;
      c.addEventListener("click", () => navigate(target));
      crumbs.appendChild(c);
    });
  }

  function renderGrid() {
    grid.innerHTML = "";
    moreWrap.innerHTML = "";
    const f = state.filter;
    const folders = state.recursive ? [] :
      (state.listing.folders || []).filter(d => !f || d.name.toLowerCase().includes(f));
    const images = (state.listing.images || []).filter(p => !f || baseName(p).toLowerCase().includes(f));

    const bits = [];
    if (folders.length) bits.push(`${folders.length} folder${folders.length === 1 ? "" : "s"}`);
    bits.push(`${images.length} image${images.length === 1 ? "" : "s"}`);
    if (state.listing.truncated) bits.push("list truncated — narrow the folder");
    info.textContent = bits.join(" · ");

    folders.forEach(d => {
      const t = el("div", "wp-folder");
      t.title = d.path;
      t.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>`;
      t.appendChild(el("div", "wp-folder-name")).textContent = d.name;
      t.appendChild(el("div", "wp-folder-count")).textContent =
        d.count ? `${d.count >= 999 ? "999+" : d.count} image${d.count === 1 ? "" : "s"}` : "";
      t.addEventListener("click", () => navigate(d.path));
      grid.appendChild(t);
    });

    images.slice(0, state.shown).forEach(path => {
      const thumb = el("div", `wp-thumb${path === state.current ? " selected" : ""}`);
      thumb.dataset.path = path;
      thumb.title = state.recursive ? path.slice(state.path.length + 1) : baseName(path);
      const img = el("img");
      img.loading = "lazy";
      img.decoding = "async";
      img.src = imgUrl(path, true);
      img.onerror = () => thumb.classList.add("broken");
      thumb.appendChild(img);
      thumb.appendChild(el("div", "wp-thumb-name")).textContent = thumb.title;
      thumb.addEventListener("click", () => applyWallpaper(path));
      grid.appendChild(thumb);
    });

    if (!folders.length && !images.length) {
      grid.appendChild(el("div", "wp-empty",
        f ? "Nothing matches the filter." :
            "No images here. Open a sub-folder, tick “Subfolders”, or use Browse folder…"));
    }

    if (images.length > state.shown) {
      moreWrap.appendChild(btn(`Show ${Math.min(PAGE, images.length - state.shown)} more`,
        "btn-default btn-sm", () => { state.shown += PAGE; renderGrid(); }));
    }
  }

  // ── Small helpers ─────────────────────────────────────────
  function iconBtn(sym, title, onClick) {
    const b = btn(sym, "btn-default wp-icon-btn", onClick);
    b.title = title;
    return b;
  }

  function checkLabel(text, onChange) {
    const l = el("label", "wp-check");
    const c = el("input");
    c.type = "checkbox";
    c.addEventListener("change", () => onChange(c.checked));
    l.append(c, document.createTextNode(text));
    return l;
  }

  renderAll();
}
