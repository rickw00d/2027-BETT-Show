// 共用：session、心跳、串流解析、簡易 Markdown、影像縮圖、批改結果渲染。
const Edge = (() => {
  function sessionId() {
    let id = null;
    try { id = sessionStorage.getItem("edge_sid"); } catch (_) {}
    if (!id || !/^[a-f0-9]{32}$/.test(id)) {
      id = Array.from(crypto.getRandomValues(new Uint8Array(16)), n=>n.toString(16).padStart(2,"0")).join("");
      try { sessionStorage.setItem("edge_sid", id); } catch (_) {}
    }
    return id;
  }

  function startHeartbeat(sid) {
    const ping = () => fetch("/api/hello", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sid }),
    }).catch(() => {});
    ping();
    setInterval(ping, 20000);
  }

  // 解析 text/event-stream，對每個事件呼叫 onEvent(name, data)
  async function streamPost(url, body, onEvent) {
    // The tutor sends headers before queuing or inference. Bound only the connection wait.
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 12000);
    let resp;
    try {
      resp = await fetch(url, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body), signal: controller.signal,
      });
    } finally {
      clearTimeout(timer);
    }
    if (!resp.ok) {
      let msg = `HTTP ${resp.status}`;
      try { msg = (await resp.json()).detail || msg; } catch (_) {}
      throw new Error(msg);
    }
    if (!resp.body || !resp.headers.get("content-type")?.startsWith("text/event-stream")) {
      throw new TypeError("The tutor stream is unavailable.");
    }
    const reader = resp.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) throw new TypeError("The tutor connection ended early.");
      buf += dec.decode(value, { stream: true });
      let idx;
      while ((idx = buf.indexOf("\n\n")) >= 0) {
        const raw = buf.slice(0, idx); buf = buf.slice(idx + 2);
        let name = "message", data = "";
        for (const line of raw.split("\n")) {
          if (line.startsWith("event:")) name = line.slice(6).trim();
          else if (line.startsWith("data:")) data += line.slice(5).trim();
        }
        const payload = data ? JSON.parse(data) : {};
        if (name === "error" || name === "done") {
          await reader.cancel().catch(() => {});
          if (name === "error") throw new Error(payload.message || "Please try again.");
          onEvent(name, payload);
          return;
        }
        onEvent(name, payload);
      }
    }
  }

  function esc(s) {
    return s.replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  // 只支援粗體、斜體、行內程式碼、清單、段落：足夠家教回覆使用
  function md(text) {
    const lines = esc(text).split("\n");
    let html = "", inList = false;
    for (const l of lines) {
      const item = l.match(/^\s*(?:[-*•]|\d+[.)])\s+(.*)$/);
      if (item) {
        if (!inList) { html += "<ul>"; inList = true; }
        html += `<li>${inline(item[1])}</li>`;
      } else {
        if (inList) { html += "</ul>"; inList = false; }
        if (l.trim()) html += `<p>${inline(l)}</p>`;
      }
    }
    if (inList) html += "</ul>";
    return html;
  }
  function inline(s) {
    return s.replace(/`([^`]+)`/g, "<code>$1</code>")
            .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
            .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>");
  }

  // 把 <video> 或 File 轉成最長邊 maxSide 的 JPEG data URL(照片不離開這台機器)
  function frameToDataURL(source, maxSide = 1280, filter = "none") {
    const w = source.videoWidth || source.naturalWidth || source.width;
    const h = source.videoHeight || source.naturalHeight || source.height;
    const s = Math.min(1, maxSide / Math.max(w, h));
    const c = document.createElement("canvas");
    c.width = Math.round(w * s); c.height = Math.round(h * s);
    const ctx = c.getContext("2d");
    ctx.filter = filter;   // 套用與預覽相同的色彩校正，模型看到的就是螢幕上的
    ctx.drawImage(source, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", 0.85);
  }

  function fileToDataURL(file, maxSide = 1280) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => { resolve(frameToDataURL(img, maxSide)); URL.revokeObjectURL(img.src); };
      img.onerror = reject;
      img.src = URL.createObjectURL(file);
    });
  }

  async function grade(image, sid) {
    const resp = await fetch("/api/grade", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image, session_id: sid, send_to_teacher: !!document.querySelector("#reviewMode:checked") }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || `HTTP ${resp.status}`);
    return data;
  }

  function renderGrade(el, data) {
    Voice.clear(el);
    if(data.pending){ el.textContent="Submitted for teacher review."; return; }
    const r = data.result;
    if (!r.readable) {
      el.innerHTML = `<div class="tip">🤔 ${esc(r.hint || "I couldn't read that. Try a closer, brighter photo with dark pen.")}</div>`;
      return;
    }
    const verified = r.verification === "sympy";
    const steps = (r.steps || []).map((s, i) => `
      <li class="${verified ? (s.ok ? "ok" : "bad") : ""}">
        <span class="mark">${verified ? (s.ok ? "✓" : "✗") : "·"}</span>
        <div><div class="line">${i + 1}. ${esc(s.text)}</div>${s.comment ? `<div class="comment">${esc(s.comment)}</div>` : ""}</div>
      </li>`).join("");
    const correct = r.final_answer_correct && !r.first_error_step;
    const verdict = !verified ? "AI feedback · Please check with your teacher"
      : r.first_error_step ? "Check step " + r.first_error_step
      : !r.finished ? "Keep going" : "✓ Correct!";
    const note = !verified ? "No independent maths check available."
      : !r.finished ? "The variable is not isolated yet."
      : r.final_answer_correct ? "The final answer satisfies the original equation."
      : "The final answer does not satisfy the original equation.";
    el.innerHTML = `
      <div class="verdict ${verified ? (correct ? "ok" : "bad") : ""}">${esc(verdict)}</div>
      <p>${note}</p>
      ${r.repeats?.length ? '<div class="tip">Repeated working at step '+esc(r.repeats.join(", "))+'. Check the transcription against your paper.</div>' : ""}
      ${verified ? "<small>SymPy checked the equations as read. Each tick compares a line with the previous one.</small>" : ""}
      ${r.problem ? `<div style="margin-top:6px;color:var(--text-2)">Problem: <b>${esc(r.problem)}</b></div>` : ""}
      <ul class="steps">${steps}</ul>
      ${r.hint && !correct ? `<div class="tip">💡 <b>Hint:</b> ${esc(r.hint)}</div>` : ""}
      ${r.encouragement ? `<p style="color:var(--accent);font-weight:700">${esc(r.encouragement)}</p>` : ""}
      <div style="font-size:14px;color:var(--muted)">Checked in ${data.seconds}s · photo not stored</div>`;
    if (r.hint && !correct) Voice.add(el, () => r.hint, "Listen to hint");
  }

  return { sessionId, startHeartbeat, streamPost, md, esc, frameToDataURL, fileToDataURL, grade, renderGrade };
})();
