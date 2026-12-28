<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Revolab AI Voice Agent</title>
  <style>
    :root {
      --bg: #0b1017;
      --panel: #121a24;
      --panel-2: #17212e;
      --border: #273649;
      --text: #e6edf5;
      --muted: #94a3b8;
      --accent: #22c55e;
      --accent-2: #38bdf8;
      --danger: #ef4444;
      --warn: #f59e0b;
      --log-bg: #18133a;
    }

    * { box-sizing: border-box; }

    body {
      margin: 0;
      font-family: Inter, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      padding: 20px;
    }

    .app {
      max-width: 1440px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }

    .topbar {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 16px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }

    .btn-group {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }

    button, select, input {
      font: inherit;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--panel-2);
      color: var(--text);
      padding: 8px 12px;
    }

    button {
      cursor: pointer;
      transition: opacity 0.15s ease, transform 0.05s ease;
    }

    button:hover:not(:disabled) { opacity: 0.92; }
    button:active:not(:disabled) { transform: translateY(1px); }
    button:disabled { opacity: 0.45; cursor: not-allowed; }

    .btn-start { background: #16a34a; border-color: #15803d; font-weight: 600; }
    .btn-end { background: #3f1d24; border-color: #7f1d1d; color: #fecaca; }
    .btn-primary { background: #0284c7; border-color: #0369a1; font-weight: 600; }
    .btn-danger { background: #7f1d1d; border-color: #991b1b; color: #fecaca; }
    .btn-warn { background: #78350f; border-color: #92400e; color: #fde68a; }
    .btn-success { background: #14532d; border-color: #166534; color: #bbf7d0; }

    .grid-2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 16px;
    }

    @media (max-width: 960px) {
      .grid-2 { grid-template-columns: 1fr; }
    }

    .panel {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    .panel-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-size: 12px;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--muted);
      font-weight: 700;
    }

    .transcript-box {
      min-height: 360px;
      max-height: 460px;
      overflow-y: auto;
      background: #0d131b;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }

    .empty-state {
      margin: auto;
      color: var(--muted);
      text-align: center;
      font-size: 14px;
    }

    .msg {
      padding: 10px 12px;
      border-radius: 10px;
      line-height: 1.45;
      font-size: 14px;
      max-width: 88%;
      white-space: pre-wrap;
    }

    .msg.user { background: #1e3a5f; align-self: flex-end; }
    .msg.agent { background: #1b2636; border: 1px solid var(--border); align-self: flex-start; }
    .msg.system { background: transparent; color: var(--muted); font-size: 12px; align-self: center; }

    .chat-form {
      display: flex;
      gap: 8px;
    }

    .chat-form input { flex: 1; }

    .log-box {
      min-height: 416px;
      max-height: 516px;
      overflow-y: auto;
      background: #0d131b;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }

    .log-entry {
      background: var(--log-bg);
      border: 1px solid #392d8a;
      border-radius: 10px;
      padding: 10px 12px;
    }

    .log-meta {
      display: flex;
      justify-content: space-between;
      font-size: 11px;
      color: #c4b5fd;
      margin-bottom: 6px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }

    .log-entry pre {
      margin: 0;
      font-size: 12px;
      color: #f8fafc;
      white-space: pre-wrap;
      word-break: break-word;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }

    .queue-form {
      display: grid;
      grid-template-columns: 1.1fr 1.2fr 1fr 0.9fr 1.6fr auto;
      gap: 8px;
    }

    @media (max-width: 1050px) {
      .queue-form { grid-template-columns: 1fr 1fr; }
    }

    .queue-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }

    .queue-row {
      background: #0d131b;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }

    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      background: #1e293b;
      color: #7dd3fc;
      margin-left: 6px;
    }

    .badge.done { background: #14532d; color: #86efac; }
    .badge.dnc { background: #7f1d1d; color: #fca5a5; }

    .sub {
      color: var(--muted);
      font-size: 12px;
      margin-top: 4px;
    }

    .footer {
      text-align: center;
      color: var(--muted);
      font-size: 12px;
      padding-bottom: 8px;
    }
  </style>
</head>
<body>
  <div class="app">
    <div class="topbar">
      <div class="btn-group">
        <button id="startCallBtn" class="btn-start">Start Call</button>
        <button id="endCallBtn" class="btn-end" disabled>End Call</button>
        <button id="bargeBtn" class="btn-primary">Barge-In: ON</button>
        <button id="clearLogBtn">Clear</button>
        <button id="newCallIdBtn">New Call ID</button>
      </div>
      <div class="btn-group">
        <button data-quick="check_order">Check ORD-102</button>
        <button data-quick="overdue_invoices">Overdue Invoices</button>
        <button data-quick="cancel_order">Cancel ORD-102</button>
        <button data-quick="queue_callback">Queue Callback</button>
      </div>
    </div>

    <div class="grid-2">
      <section class="panel">
        <div class="panel-header">
          <span>Live Transcript</span>
          <span id="callIdLabel">CALL-INIT</span>
        </div>
        <div id="transcriptBox" class="transcript-box">
          <div class="empty-state">Click <strong>Start Call</strong> for live voice, or type below once connected.</div>
        </div>
        <form id="chatForm" class="chat-form">
          <input id="chatInput" type="text" placeholder='Type a message (e.g. "Check order ORD-102")...' autocomplete="off" />
          <button id="sendBtn" class="btn-primary" type="submit">Send</button>
        </form>
      </section>

      <section class="panel">
        <div class="panel-header">
          <span>Tool Calls &amp; Backend Log</span>
          <a href="/api/db" target="_blank" style="color: inherit; text-decoration: none;">
            <button type="button">Inspect DB ↗</button>
          </a>
        </div>
        <div id="logBox" class="log-box"></div>
      </section>
    </div>

    <section class="panel">
      <div class="panel-header">
        <span>Outbound Call Queue</span>
        <div class="btn-group">
          <button id="refreshQueueBtn" type="button">Refresh</button>
          <button id="clearAllQueueBtn" class="btn-danger" type="button">Clear All</button>
        </div>
      </div>

      <form id="queueForm" class="queue-form">
        <input id="cbName" type="text" placeholder="Customer name" value="Aiman" required />
        <input id="cbPhone" type="text" placeholder="+60123456701" value="+60123456701" required />
        <select id="cbType">
          <option value="overdue_bill">overdue_bill</option>
          <option value="cancellation_notice">cancellation_notice</option>
          <option value="callback">callback</option>
        </select>
        <input id="cbRef" type="text" placeholder="INV-204" value="INV-204" />
        <input id="cbReason" type="text" placeholder="Reason" value="Overdue balance follow-up" />
        <button class="btn-success" type="submit">Queue</button>
      </form>

      <div id="queueList" class="queue-list"></div>
    </section>

    <div class="footer">
      Connected to Flask + SQLite backend · Sample orders: <strong>ORD-101</strong>, <strong>ORD-102</strong>, <strong>ORD-103</strong>, <strong>ORD-110</strong>
    </div>
  </div>

  <script>
    const state = {
      callId: makeCallId(),
      active: false,
      bargeIn: true,
      ws: null,
      audioCtx: null,
      micStream: null,
      processor: null,
      nextPlayTime: 0,
      lastAgentAudioAt: 0,
    };

    const $ = (id) => document.getElementById(id);

    function makeCallId() {
      return "CALL-" + Math.random().toString(36).slice(2, 8).toUpperCase();
    }

    function setCallId(id) {
      state.callId = id;
      $("callIdLabel").textContent = id;
    }

    function nowTime() {
      return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    }

    function addLog(title, payload) {
      const entry = document.createElement("div");
      entry.className = "log-entry";

      const meta = document.createElement("div");
      meta.className = "log-meta";
      meta.innerHTML = `<span>${escapeHtml(title)}</span><span>${nowTime()}</span>`;

      const pre = document.createElement("pre");
      pre.textContent = typeof payload === "string" ? payload : JSON.stringify(payload, null, 2);

      entry.append(meta, pre);
      $("logBox").prepend(entry);
    }

    function addTranscript(role, text) {
      const box = $("transcriptBox");
      const empty = box.querySelector(".empty-state");
      if (empty) empty.remove();

      const div = document.createElement("div");
      div.className = `msg ${role}`;
      div.textContent = text;
      box.appendChild(div);
      box.scrollTop = box.scrollHeight;
    }

    function escapeHtml(str) {
      return String(str ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }

    async function apiFetch(url, options = {}) {
      const headers = {
        "Content-Type": "application/json",
        "X-Call-Id": state.callId,
        ...(options.headers || {}),
      };
      const res = await fetch(url, { ...options, headers });
      let data = {};
      try { data = await res.json(); } catch (_) {}
      return { ok: res.ok, status: res.status, data };
    }

    // --- Quick Tool Buttons ---
    document.querySelectorAll("[data-quick]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const action = btn.dataset.quick;
        let res;
        if (action === "check_order") {
          res = await apiFetch("/api/tools/check_order_status", {
            method: "POST",
            body: JSON.stringify({ order_id: "ORD-102" }),
          });
        } else if (action === "overdue_invoices") {
          res = await apiFetch("/api/tools/get_overdue_invoices", {
            method: "POST",
            body: JSON.stringify({}),
          });
        } else if (action === "cancel_order") {
          res = await apiFetch("/api/tools/cancel_order", {
            method: "POST",
            body: JSON.stringify({ order_id: "ORD-102", reason: "Requested via quick action" }),
          });
        } else if (action === "queue_callback") {
          res = await apiFetch("/api/callbacks", {
            method: "POST",
            body: JSON.stringify({
              customer_name: "Aiman",
              phone: "+60123456701",
              task_type: "overdue_bill",
              reference_id: "INV-204",
              reason: "Overdue balance follow-up",
            }),
          });
          await loadCallbacks();
        }
        addLog(`QUICK · ${action.toUpperCase()}`, res);
      });
    });

    // --- Text Chat ---
    $("chatForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const text = $("chatInput").value.trim();
      if (!text) return;
      $("chatInput").value = "";
      addTranscript("user", text);

      const res = await apiFetch("/api/chat", {
        method: "POST",
        body: JSON.stringify({ message: text, call_id: state.callId }),
      });
      addLog("CHAT", res);

      const reply = res.data?.reply || res.data?.message || JSON.stringify(res.data);
      addTranscript("agent", reply);
      await loadCallbacks();
    });

    // --- Outbound Call Queue ---
    async function loadCallbacks() {
      const res = await apiFetch("/api/callbacks", { method: "GET" });
      const list = $("queueList");
      list.innerHTML = "";

      const items = res.data?.outbound_calls || res.data?.callbacks || res.data?.items || (Array.isArray(res.data) ? res.data : []);
      if (!items.length) {
        list.innerHTML = `<div class="sub">No queued outbound calls.</div>`;
        return;
      }

      for (const cb of items) {
        const id = cb.call_id;
        const status = String(cb.status || "queued");
        const statusLower = status.toLowerCase();
        const attempts = cb.attempt_count ?? 0;
        const maxAttempts = cb.max_attempts ?? 3;
        const isDnc = statusLower === "do_not_call" || cb.outcome === "opt_out";
        const isDone = statusLower === "completed" || cb.outcome === "paid";
        const isMaxed = statusLower === "simulated_completed" || attempts >= maxAttempts;

        const row = document.createElement("div");
        row.className = "queue-row";

        const badgeClass = isDnc ? "badge dnc" : ((statusLower === "simulated_completed" || isDone) ? "badge done" : "badge");

        const info = document.createElement("div");
        info.innerHTML = `
          <div>
            <strong>${escapeHtml(id)}</strong> · ${escapeHtml(cb.customer_name)} (${escapeHtml(cb.phone)})
            <span class="${badgeClass}">${escapeHtml(status)}</span>
          </div>
          <div class="sub">
            ${escapeHtml(cb.task_type)} · ref: ${escapeHtml(cb.reference_id || "-")} · attempts: ${attempts}/${maxAttempts} · outcome: ${escapeHtml(cb.outcome || "pending")}
          </div>
        `;

        const actions = document.createElement("div");
        actions.className = "btn-group";

        const dialBtn = document.createElement("button");
        dialBtn.textContent = "Dry-Run Dial";
        dialBtn.disabled = isDnc || isDone || isMaxed;
        dialBtn.addEventListener("click", async () => {
          const r = await apiFetch(`/api/callbacks/${encodeURIComponent(id)}/dial`, {
            method: "POST",
            body: JSON.stringify({ dry_run: true }),
          });
          addLog(`DIAL · ${id}`, r);
          await loadCallbacks();
        });

        const paidBtn = document.createElement("button");
        paidBtn.className = "btn-success";
        paidBtn.textContent = "Mark Paid";
        paidBtn.addEventListener("click", async () => {
          const r = await apiFetch(`/api/callbacks/${encodeURIComponent(id)}`, {
            method: "PATCH",
            body: JSON.stringify({ outcome: "paid" }),
          });
          addLog(`OUTCOME · ${id}`, r);
          await loadCallbacks();
        });

        const optOutBtn = document.createElement("button");
        optOutBtn.className = "btn-warn";
        optOutBtn.textContent = "Opt Out";
        optOutBtn.addEventListener("click", async () => {
          const r = await apiFetch(`/api/callbacks/${encodeURIComponent(id)}`, {
            method: "PATCH",
            body: JSON.stringify({ outcome: "opt_out" }),
          });
          addLog(`OPT_OUT · ${id}`, r);
          await loadCallbacks();
        });

        const delBtn = document.createElement("button");
        delBtn.className = "btn-danger";
        delBtn.textContent = "Delete";
        delBtn.addEventListener("click", async () => {
          let r = await apiFetch(`/api/callbacks/${encodeURIComponent(id)}`, { method: "DELETE" });
          if (r.status === 405) {
            r = await apiFetch(`/api/callbacks/${encodeURIComponent(id)}/delete`, { method: "POST" });
          }
          addLog(`DELETE · ${id}`, r);
          await loadCallbacks();
        });

        actions.append(dialBtn, paidBtn, optOutBtn, delBtn);
        row.append(info, actions);
        list.appendChild(row);
      }
    }

    $("queueForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {
        customer_name: $("cbName").value.trim(),
        phone: $("cbPhone").value.trim(),
        task_type: $("cbType").value,
        reference_id: $("cbRef").value.trim(),
        reason: $("cbReason").value.trim(),
      };
      const r = await apiFetch("/api/callbacks", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      addLog("QUEUE_CALLBACK", r);
      await loadCallbacks();
    });

    $("refreshQueueBtn").addEventListener("click", loadCallbacks);

    $("clearAllQueueBtn").addEventListener("click", async () => {
      let r = await apiFetch("/api/callbacks", { method: "DELETE" });
      if (r.status === 405) {
        r = await apiFetch("/api/callbacks/clear", { method: "POST" });
      }
      addLog("CLEAR_QUEUE", r);
      await loadCallbacks();
    });

    // --- Topbar Controls ---
    $("clearLogBtn").addEventListener("click", () => {
      $("logBox").innerHTML = "";
    });

    $("newCallIdBtn").addEventListener("click", () => {
      setCallId(makeCallId());
      addTranscript("system", `New Call ID: ${state.callId}`);
    });

    $("bargeBtn").addEventListener("click", () => {
      state.bargeIn = !state.bargeIn;
      $("bargeBtn").textContent = `Barge-In: ${state.bargeIn ? "ON" : "OFF"}`;
    });

    // --- Live Voice WebSocket (PCM16 16kHz -> Gemini Live proxy) ---
    function floatTo16BitPCM(float32Array) {
      const out = new Int16Array(float32Array.length);
      for (let i = 0; i < float32Array.length; i++) {
        const s = Math.max(-1, Math.min(1, float32Array[i]));
        out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
      }
      return out;
    }

    function playPcm16(base64Audio, sampleRate = 24000) {
      if (!state.audioCtx) return;
      const binary = atob(base64Audio);
      const bytes = new Uint8Array(binary.length);
      for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
      const pcm = new Int16Array(bytes.buffer);
      const float32 = new Float32Array(pcm.length);
      for (let i = 0; i < pcm.length; i++) float32[i] = pcm[i] / 0x8000;

      const buffer = state.audioCtx.createBuffer(1, float32.length, sampleRate);
      buffer.getChannelData(0).set(float32);

      const src = state.audioCtx.createBufferSource();
      src.buffer = buffer;
      src.connect(state.audioCtx.destination);

      const startAt = Math.max(state.audioCtx.currentTime, state.nextPlayTime);
      src.start(startAt);
      state.nextPlayTime = startAt + buffer.duration;
      state.lastAgentAudioAt = Date.now();
    }

    async function startCall() {
      if (state.active) return;
      state.active = true;
      $("startCallBtn").disabled = true;
      $("endCallBtn").disabled = false;

      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      state.audioCtx = new AudioContextClass({ sampleRate: 16000 });
      state.nextPlayTime = state.audioCtx.currentTime;

      const proto = location.protocol === "https:" ? "wss:" : "ws:";
      const ws = new WebSocket(`${proto}//${location.host}/ws/live?call_id=${encodeURIComponent(state.callId)}`);
      state.ws = ws;

      ws.onopen = async () => {
        addTranscript("system", `Connected (${state.callId})`);
        state.micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const source = state.audioCtx.createMediaStreamSource(state.micStream);
        const processor = state.audioCtx.createScriptProcessor(4096, 1, 1);
        state.processor = processor;

        processor.onaudioprocess = (ev) => {
          if (!state.active || ws.readyState !== WebSocket.OPEN) return;
          const input = ev.inputBuffer.getChannelData(0);
          const pcm = floatTo16BitPCM(input);

          if (state.bargeIn && Date.now() - state.lastAgentAudioAt > 400) {
            state.nextPlayTime = state.audioCtx.currentTime;
          }

          const b64 = btoa(String.fromCharCode(...new Uint8Array(pcm.buffer)));
          ws.send(JSON.stringify({ type: "audio", data: b64 }));
        };

        source.connect(processor);
        processor.connect(state.audioCtx.destination);
      };

      ws.onmessage = (event) => {
        let msg;
        try { msg = JSON.parse(event.data); } catch (_) { return; }

        if (msg.type === "audio" && msg.data) {
          playPcm16(msg.data, msg.sample_rate || 24000);
        } else if (msg.type === "transcript" && msg.text) {
          addTranscript(msg.role || "agent", msg.text);
        } else if (msg.type === "tool") {
          addLog(`LIVE_TOOL · ${msg.name || "tool"}`, msg);
          loadCallbacks();
        }
      };

      ws.onclose = () => endCall();
      ws.onerror = () => {
        addLog("WS_ERROR", { call_id: state.callId });
        endCall();
      };
    }

    function endCall() {
      state.active = false;
      $("startCallBtn").disabled = false;
      $("endCallBtn").disabled = true;

      if (state.processor) {
        try { state.processor.disconnect(); } catch (_) {}
        state.processor = null;
      }
      if (state.micStream) {
        state.micStream.getTracks().forEach((t) => t.stop());
        state.micStream = null;
      }
      if (state.ws && state.ws.readyState <= WebSocket.OPEN) {
        try { state.ws.close(); } catch (_) {}
      }
      state.ws = null;
      if (state.audioCtx) {
        try { state.audioCtx.close(); } catch (_) {}
        state.audioCtx = null;
      }
    }

    $("startCallBtn").addEventListener("click", startCall);
    $("endCallBtn").addEventListener("click", endCall);

    // Initial load
    setCallId(state.callId);
    loadCallbacks();
  </script>
</body>
</html>
