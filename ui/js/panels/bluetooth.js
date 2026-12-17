let btPollTimer = null;
let btPollActive = false;

function btStopPolling() {
  btPollActive = false;
  if (btPollTimer) { clearTimeout(btPollTimer); btPollTimer = null; }
}

async function loadBluetooth(container) {
  btStopPolling();
  container.innerHTML = `<h1 class="panel-title">Bluetooth</h1>`;

  const toggleGroup = group();
  const sw = toggle(false, async (v) => {
    await api.post("/api/bluetooth/toggle", { enabled: v });
    setTimeout(() => loadDevices(true), 900);
  });
  toggleGroup.appendChild(row("Bluetooth", "Allow wireless device connections", sw));
  container.appendChild(toggleGroup);

  const scanBtn = btn("Scan", "btn-ghost btn-sm", () => startScan());
  const pairedGroup = group("Paired Devices");
  const nearbyGroup = group("Nearby Devices", scanBtn);
  container.appendChild(pairedGroup);
  container.appendChild(nearbyGroup);

  let scanning = false;
  let lastSig = null;
  let inFlight = null;   // mac currently being acted on, so we can show its label

  function setScanning(state) {
    scanning = state;
    scanBtn.textContent = state ? "Scanning…" : "Scan";
    scanBtn.disabled = state;
    scanBtn.style.opacity = state ? "0.6" : "1";
  }

  // Sequential poll loop — each pass waits for the previous to finish, so
  // status reads never overlap and stack up.
  function pollFor(ms, interval = 2000) {
    btStopPolling();
    btPollActive = true;
    const end = Date.now() + ms;
    const tick = async () => {
      if (!btPollActive || currentPanel !== "bluetooth") { btStopPolling(); return; }
      await loadDevices();
      if (!btPollActive) return;
      if (Date.now() > end) {
        setScanning(false);
        inFlight = null;
        await loadDevices(true);   // final authoritative redraw
        btStopPolling();
        return;
      }
      btPollTimer = setTimeout(tick, interval);
    };
    btPollTimer = setTimeout(tick, interval);
  }

  async function startScan() {
    setScanning(true);
    lastSig = null;
    const res = await api.post("/api/bluetooth/scan", { duration: 20 });
    if (!res.ok) { setScanning(false); toast("Couldn't start scan"); return; }
    toast("Scanning for devices…");
    await loadDevices(true);
    pollFor(21000, 2500);
  }

  // Run a device action, then immediately reflect the real state.
  async function act(mac, endpoint, pendingLabel, opts = {}) {
    inFlight = { mac, label: pendingLabel };
    renderFromCache();                       // show the pending label on the row
    const res = await api.post(endpoint, { mac });
    inFlight = null;
    await loadDevices(true);                 // authoritative redraw right away
    if (opts.failMsg && res && res.ok === false) toast(opts.failMsg);
    pollFor(opts.pollMs || 8000, 1800);      // safety net for slow settle
  }

  let cache = { enabled: false, devices: [] };

  async function loadDevices(force = false) {
    const data = await api.get("/api/bluetooth/status");
    cache = data;
    sw.querySelector("input").checked = data.enabled;

    const sig = JSON.stringify(data.devices.map(d =>
      [d.mac, d.connected, d.paired].join(":"))) + "|" + (inFlight ? inFlight.mac : "");
    if (!force && sig === lastSig) return;
    lastSig = sig;
    renderFromCache();
  }

  function renderFromCache() {
    pairedGroup.querySelectorAll(".row, .empty").forEach(r => r.remove());
    nearbyGroup.querySelectorAll(".row, .empty").forEach(r => r.remove());

    const paired   = cache.devices.filter(d => d.paired);
    const unpaired = cache.devices.filter(d => !d.paired);

    if (!paired.length) {
      pairedGroup.appendChild(el("div", "empty", "No paired devices"));
    } else {
      paired.forEach(d => pairedGroup.appendChild(makeDevRow(d)));
    }
    if (!unpaired.length) {
      nearbyGroup.appendChild(el("div", "empty",
        scanning ? "Searching…" : "No nearby devices — click Scan"));
    } else {
      unpaired.forEach(d => nearbyGroup.appendChild(makeDevRow(d)));
    }
  }

  function makeDevRow(dev) {
    const iconMap = {
      Headphones: "🎧", Headset: "🎧", Speaker: "🔊", Keyboard: "⌨️",
      Mouse: "🖱", Controller: "🎮", Phone: "📱", Computer: "💻"
    };
    const icon = iconMap[dev.type] || "📡";
    const busyThis = inFlight && inFlight.mac === dev.mac;
    const sub = dev.type + (dev.connected ? " · Connected" : "");

    const rr = el("div", "row-right");

    if (busyThis) {
      // An action is running on this device — show its status, no buttons.
      rr.appendChild(el("span", "row-sub", inFlight.label));
    } else {
      if (dev.connected) rr.appendChild(badge("connected", "success"));
      if (dev.paired) {
        rr.appendChild(dev.connected
          ? btn("Disconnect", "btn-ghost btn-sm",
              () => act(dev.mac, "/api/bluetooth/disconnect", "Disconnecting…", { pollMs: 5000 }))
          : btn("Connect", "btn-ghost btn-sm",
              () => act(dev.mac, "/api/bluetooth/connect", "Connecting…",
                        { pollMs: 12000, failMsg: "Connection failed" })));
        rr.appendChild(btn("Remove", "btn-ghost btn-sm", () => {
          dialog(`Remove ${dev.name}?`,
            "This unpairs the device. You'll need to pair it again to reconnect.",
            () => act(dev.mac, "/api/bluetooth/remove", "Removing…", { pollMs: 3000 }),
            "Remove");
        }));
      } else {
        rr.appendChild(btn("Pair", "btn-ghost btn-sm",
          () => act(dev.mac, "/api/bluetooth/pair", "Pairing…",
                    { pollMs: 12000, failMsg: "Pairing failed" })));
      }
    }

    const nameEl = el("div", "row-left");
    nameEl.appendChild(el("div", "row-label", `${icon}  ${dev.name}`));
    nameEl.appendChild(el("div", "row-sub", sub));

    const r = el("div", "row");
    r.appendChild(nameEl);
    r.appendChild(rr);
    return r;
  }

  loadDevices(true);
}
