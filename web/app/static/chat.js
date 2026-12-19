// The manager chat in the Manager view (see web/app/chat.py). Shows the latest questions and
// answers, sends a new question, and asks every 2 seconds while one is still open. Answers are
// text from Claude: they are only ever put in with textContent. All labels come from data-* attributes.
(function () {
  var box = document.getElementById("chat");
  if (!box) return;
  var log = document.getElementById("chat-log");
  var form = document.getElementById("chat-form");
  var send = document.getElementById("chat-send");
  var errorBox = document.getElementById("chat-error");
  var input = document.getElementById("chat-input");
  var projectId = document.querySelector(".project").dataset.id;
  var url = "/projects/" + projectId + "/chat";
  var timer = null;

  // Under the name of each message, on pointing at it: when it was said, copy, reply, and on the own
  // questions "send again". A reply puts the quoted message in front of what is typed next.
  var quoteBox = document.getElementById("chat-quote"), quoted = "";
  function quote(text) {
    quoted = text;
    quoteBox.hidden = !text;
    quoteBox.querySelector("span").textContent = text.replace(/\s+/g, " ").slice(0, 200);
    if (text) input.focus();
  }
  quoteBox.querySelector("button").addEventListener("click", function () { quote(""); });

  // Under an hour "vor 5 Min", the same day "vor 3 Std, 14:05", older only the date.
  function when(at) {
    var then = new Date(at * 1000), now = new Date(), lang = document.documentElement.lang;
    var minutes = Math.floor((now - then) / 60000);
    if (minutes < 1) return box.dataset.now;
    if (minutes < 60) return box.dataset.agoMin.replace("{n}", minutes);
    if (then.toDateString() === now.toDateString())
      return box.dataset.agoHour.replace("{n}", Math.floor(minutes / 60)) + ", " + then.toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit" });
    var shape = { day: "2-digit", month: "2-digit" };
    if (then.getFullYear() !== now.getFullYear()) shape.year = "numeric";
    return then.toLocaleDateString(lang, shape);
  }

  function addHead(item, at, text, resend) {
    var head = document.createElement("span");
    head.className = "chat-head copy-box";
    head.appendChild(item.querySelector(".chat-who"));
    var time = document.createElement("span");
    time.className = "chat-time";
    function tell() { time.textContent = "· " + when(at); }
    tell();
    item.addEventListener("pointerenter", tell);
    head.appendChild(time);
    var raw = document.createElement("span");
    raw.hidden = true;
    raw.setAttribute("data-copy-text", "");
    raw.textContent = text;
    head.appendChild(raw);
    var tools = document.createElement("span");
    tools.className = "chat-tools";
    var copy = document.getElementById("copy-tpl");
    if (copy) tools.appendChild(copy.content.firstElementChild.cloneNode(true));
    var actions = document.getElementById("chat-actions-tpl").content;
    var reply = actions.querySelector("[data-reply]").cloneNode(true);
    reply.addEventListener("click", function () { quote(text); });
    tools.appendChild(reply);
    if (resend) {
      var again = actions.querySelector("[data-retry]").cloneNode(true);
      again.addEventListener("click", function () {
        again.disabled = true;
        var data = new FormData(form);
        data.set(input.name, text);
        Metope.send(url, data).then(function (r) {
          if (r.ok) load(); else { again.disabled = false; problem(r.message || ""); }
        }).catch(function () { again.disabled = false; });
      });
      tools.appendChild(again);
    }
    head.appendChild(tools);
    item.insertBefore(head, item.firstChild);
    return item;
  }

  function line(kind, who, text, rich) {
    var item = document.createElement("li");
    item.className = "chat-msg " + kind;
    var name = document.createElement("span");
    name.className = "chat-who";
    name.textContent = who;
    var body = document.createElement("span");
    body.className = "chat-text";
    if (rich) Metope.markdown(body, text); else body.textContent = text;
    if (kind.indexOf("wait") >= 0) {   // something is under way: the shared three dots (app.css)
      var dots = document.createElement("span");
      dots.className = "loading-dots";
      dots.setAttribute("aria-hidden", "true");
      for (var d = 0; d < 3; d++) dots.appendChild(document.createElement("i"));
      body.appendChild(dots);
    }
    item.appendChild(name);
    item.appendChild(body);
    return item;
  }

  // The thoughts of the AI: open while it works, folded above the answer once it is there, a click
  // opens them again. The log is rebuilt on every poll, so the user's choice, the last shown state (a change turns
  // the arrow with a spring) and where a box was scrolled are kept here by message id. Thoughts are plain text.
  var opened = {};
  var shownOpen = {};
  var scrolled = {};   // id -> scrollTop; missing = at the start (done) or following the end (running)

  function turn(mark, from, to) {
    var set = function (v) { mark.style.transform = "rotate(" + (v - 45) + "deg)"; };
    set(from ? 90 : 0);
    if (from !== to && window.Motion) Motion.spring(from ? 90 : 0, Motion.MOVE, set).to(to ? 90 : 0);
    else set(to ? 90 : 0);
  }

  function fadeIn(el) {
    if (!window.Motion || Motion.reduced()) return;
    el.style.opacity = "0";
    Motion.spring(0, Motion.MOVE, function (v) { el.style.opacity = String(v); }, 0.01).to(1);
  }

  function addThoughts(item, m, running) {
    if (!m.thoughts) return;
    var open = m.id in opened ? opened[m.id] : running;
    var toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "chat-think";
    var mark = document.createElement("span");
    mark.className = "chat-think-mark";
    mark.setAttribute("aria-hidden", "true");
    toggle.appendChild(mark);
    toggle.appendChild(document.createTextNode(box.dataset.thoughts));
    var text = document.createElement("div");
    text.className = "chat-thoughts";
    text.id = "chat-thoughts-" + m.id;
    text.textContent = m.thoughts.replace(/(\n[ \t]*){3,}/g, "\n\n");   // no long blank stretches
    if (running) text.dataset.running = "1";
    toggle.setAttribute("aria-controls", text.id);
    function show(now, before) {
      text.hidden = !now;
      toggle.setAttribute("aria-expanded", now ? "true" : "false");
      turn(mark, before, now);
      if (now && before === false) fadeIn(text);
      shownOpen[m.id] = now;
    }
    show(open, m.id in shownOpen ? shownOpen[m.id] : open);
    toggle.addEventListener("click", function () {
      opened[m.id] = text.hidden;
      show(opened[m.id], !opened[m.id]);
      if (opened[m.id]) place(text, m.id);
    });
    text.addEventListener("scroll", function () {
      var atEnd = text.scrollHeight - text.scrollTop - text.clientHeight < 20;
      if (text.dataset.running && atEnd) delete scrolled[m.id]; else scrolled[m.id] = text.scrollTop;
    });
    var body = item.querySelector(".chat-text");
    item.insertBefore(toggle, body);
    item.insertBefore(text, body);
  }

  // Where a thoughts box stands after a rebuild: where the user left it, else at the newest line while the AI thinks.
  function place(text, id) {
    if (id in scrolled) text.scrollTop = scrolled[id];
    else if (text.dataset.running) text.scrollTop = text.scrollHeight;
  }

  // "Claude is answering" with the AI this message is with (m.ai from the server; it changes at a fallback and does
  // not follow the picker, which may already show another AI for the next question).
  function waitingText(m) {
    return box.dataset.waiting.replace("{name}", m.ai || box.dataset.ai || "");
  }

  var shown = null;   // what the log shows now: a look that finds nothing new leaves it alone (no rebuild while one types)
  function render(messages) {
    var key = JSON.stringify(messages);
    if (key === shown) {
      clearTimeout(timer);
      if (messages.some(function (m) { return m.status === "queued" || m.status === "running"; })) timer = setTimeout(load, 2000);
      return;
    }
    shown = key;
    log.textContent = "";
    var open = false;
    messages.forEach(function (m) {
      log.appendChild(addHead(line("you", box.dataset.you, m.prompt), m.at, m.prompt, true));   // the own question can be sent again
      if (m.status === "queued" || m.status === "running") {
        open = true;
        var waiting = line("claude wait", box.dataset.claude, waitingText(m));
        addThoughts(waiting, m, true);
        log.appendChild(waiting);
      } else if (m.status === "failed") {
        // Only a short text per kind of failure (chat.FAILURES), never what Claude Code said.
        var kind = { auth: "failAuth", timeout: "failTimeout", steps: "failSteps", limit: "failLimit", server: "failServer", plan: "failPlan", unavailable: "failUnavailable", unusable: "failUnusable" }[m.failure] || "failOther";
        var failed = line("claude failed", box.dataset.claude, box.dataset.failed + ": " + box.dataset[kind]);
        log.appendChild(addHead(failed, m.at, failed.querySelector(".chat-text").textContent));
      } else {
        var answer = line("claude", box.dataset.claude, m.answer, true);
        addThoughts(answer, m, false);
        log.appendChild(addHead(answer, m.at, m.answer));
        if (m.memory) log.appendChild(line("note", "", box.dataset.memory));   // the answer updated MEMORY.md
        // Another AI of the user answered because the first could not (aichoice.py): say which and why.
        if (m.via) log.appendChild(line("note", "", box.dataset.fallback.replace("{name}", m.via).replace("{other}", m.instead)));
      }
    });
    send.disabled = open;
    Array.prototype.forEach.call(log.querySelectorAll(".chat-thoughts:not([hidden])"), function (text) {
      place(text, Number(text.id.slice("chat-thoughts-".length)));
    });
    toEnd();
    clearTimeout(timer);
    if (open) timer = setTimeout(load, 2000);
  }

  // The chat stands at the newest answer. The answers may arrive while the Manager view is still
  // hidden (the page opens on the board): a hidden list has no height, so scrolling does nothing then. When the list
  // gets its size (the view opens, a tile is resized) it goes to the end again, unless the user scrolled up to read.
  var follow = true;
  function toEnd() { follow = true; log.scrollTop = log.scrollHeight; }
  log.addEventListener("scroll", function () {
    if (log.clientHeight) follow = log.scrollHeight - log.scrollTop - log.clientHeight < 40;
  });
  if (window.ResizeObserver) {
    new ResizeObserver(function () { if (follow) log.scrollTop = log.scrollHeight; }).observe(log);
  }

  function load() {
    Metope.send(url).then(function (data) {
      if (!data.ok) return;
      render(data.messages);
      if (!data.messages.some(function (m) { return m.status === "queued" || m.status === "running"; })) problem("");   // "still running" ends with the question
      // A lost sign-in shows in the menu at once, not only after the next page load (claude.js).
      if (data.claude === "expired" && window.Metope && window.Metope.claudeExpired) window.Metope.claudeExpired();
    }).catch(function () { timer = setTimeout(load, 4000); });
  }


  function problem(text) {
    errorBox.hidden = !text;
    errorBox.textContent = text || "";
  }

  // The field grows with what is written, up to three lines, then it scrolls inside.
  // max-height in project.css sets the limit; scrollHeight is read after the height went back to one line.
  var fitting = false;
  function fit() {   // once per frame, however fast one types: reading the height forces a layout
    if (fitting) return;
    fitting = true;
    requestAnimationFrame(function () {
      fitting = false;
      input.style.height = "auto";
      input.style.height = input.scrollHeight + 2 + "px";
    });
  }
  input.addEventListener("input", fit);
  input.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      if (!send.disabled) form.requestSubmit();
    }
  });

  // The manager uses web and code only when a question needs them. The model and the web/code switch are the
  // manager's settings (tile header, saved by manager.js); the server picks them up for every question.
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    if (!input.value.trim()) { input.focus(); return; }
    problem("");
    var data = new FormData(form);
    if (quoted) {   // the quoted message goes in front, set off as a quote
      var part = quoted.length > 1500 ? quoted.slice(0, 1500) + " …" : quoted;
      data.set(input.name, box.dataset.replyIntro + "\n> " + part.replace(/\n/g, "\n> ") + "\n\n" + input.value);
    }
    Metope.send(url, data)
      .then(function (data) {
        if (data.ok) { form.reset(); quote(""); fit(); load(); } else problem(data.message || "");
      })
      .catch(function () {});
  });

  document.addEventListener("metope:back", function () { clearTimeout(timer); load(); });
  load();
})();
