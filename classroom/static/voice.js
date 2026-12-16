// Each page has a single, user-initiated player. No text in URLs or storage.
const Voice = (() => {
  let current = null;
  const player = new Audio();

  function stop(reason = "") {
    const job = current;
    if (!job) return;
    current = null;
    job.controller.abort();
    player.onended = player.onerror = null;
    player.pause();
    player.removeAttribute("src");
    if (job.url) URL.revokeObjectURL(job.url);
    if (job.native) window.speechSynthesis.cancel();
    job.button.textContent = job.label;
    job.button.setAttribute("aria-pressed", "false");
    job.status.textContent = reason;
  }

  function chunks(text) {
    const list = [];
    const limit = /[\u3040-\u30ff\u3400-\u9fff]/.test(text) ? 85 : 220;
    while (text.length > limit) {
      const part = text.slice(0, limit);
      let cut = Math.max(...Array.from(part.matchAll(/[。！？؟।.!?](?=\s|$)|[。！？]/gu),m=>m.index+1));
      if (cut < 25) cut = Math.max(part.lastIndexOf(" "),part.lastIndexOf("，")+1);
      if (cut < 1) cut = limit;
      if (/[\uD800-\uDBFF]/.test(text[cut-1])) cut--;
      list.push(text.slice(0, cut).trim());
      text = text.slice(cut).trim();
    }
    if (text) list.push(text);
    return list;
  }

  function localVoice(job, text) {
    const synth = window.speechSynthesis;
    const voices = synth?.getVoices().filter(v => v.localService) || [];
    const code = job.lang.toLowerCase();
    const voice = voices.find(v => v.lang.toLowerCase() === code) ||
      voices.find(v => v.lang.toLowerCase().split("-")[0] === code.split("-")[0]);
    if (!voice) return false;
    const line = new SpeechSynthesisUtterance(text);
    line.voice = voice;
    line.lang = voice.lang;
    line.onend = () => { if (job === current) next(job); };
    line.onerror = () => { if (job === current) stop("Playback failed. Check your speaker."); };
    job.native = true;
    job.status.textContent = "Playing";
    synth.speak(line);
    return true;
  }

  async function next(job) {
    if (job !== current) return;
    if (job.url) URL.revokeObjectURL(job.url);
    job.url = null;
    const text = job.parts.shift();
    if (!text) return stop();
    job.status.textContent = "Preparing audio…";
    try {
      const response = await fetch("/api/speech", {
        method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({text,lang:job.lang}), signal:job.controller.signal, cache:"no-store"
      });
      if (current !== job) return;
      if (!response.ok) {
        if (response.status === 503 && localVoice(job, text)) return;
        return stop(response.status === 429 ? "Voice busy. Try again." : "Audio unavailable for this passage.");
      }
      if (job.lang === "auto") job.lang = response.headers.get("Content-Language") || "auto";
      const blob = await response.blob();
      if (current !== job) return;
      job.url = URL.createObjectURL(blob);
      player.src = job.url;
      player.onended = () => next(job);
      player.onerror = () => { if (job === current) stop("Check your audio output and try again."); };
      await player.play();
      if (job === current) job.status.textContent = "Playing";
    } catch {
      if (job === current) stop("Playback failed. Check your speaker and browser permissions.");
    }
  }

  function add(parent, getText, lang = "en", label = "Listen") {
    const group = document.createElement("div");
    group.className = "voice-controls";
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.setAttribute("aria-pressed", "false");
    const status = document.createElement("span");
    status.setAttribute("role", "status");
    group.append(button, status);
    parent.append(group);
    button.onclick = async () => {
      const toggle = current?.button === button;
      stop();
      if (toggle) return;
      const language = typeof lang === "function" ? lang() : lang;
      const job = {button, label, status, lang:language, controller:new AbortController()};
      current = job;
      button.textContent = "Stop";
      button.setAttribute("aria-pressed", "true");
      status.textContent = "Preparing playback…";
      try {
        const text = await getText(job.controller.signal);
        if (current !== job) return;
        job.parts = chunks(text.trim().replace(/\s+/g, " "));
        next(job);
      } catch {
        if (current === job) stop("Could not prepare this language. Try again or change the language.");
      }
    };
    return button;
  }

  function clear(parent) {
    if (current && parent.contains(current.button)) stop();
  }
  window.addEventListener("pagehide", () => stop());
  document.addEventListener("visibilitychange", () => { if (document.hidden) stop(); });
  return {add, clear, stop};
})();
