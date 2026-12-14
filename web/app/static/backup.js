// The backup (backuppage.py): the recovery key, the schedule, the extra drive, "back up now", downloading, and putting
// a backup back (a second view of the window). Used in the administration's backup window and in the set-up assistant.
// Texts come from the server (data-*); every action is a fetch, the page never reloads. A running backup is followed
// with the page's one timer (Metope.live), opening one and asking for the drives are asked about every few seconds.
(function () {
  "use strict";

  function post(url, values) { return Metope.send(url, values || {}); }
  var say = Metope.say;
  function steps(root, name) {
    Array.prototype.forEach.call(root.children, function (child) {
      if (child.hasAttribute("data-step")) child.hidden = child.getAttribute("data-step") !== name;
    });
  }
  var dots = Metope.dots;

  // --- the recovery key: made on the server, shown once, copied or saved as a file
  document.querySelectorAll("[data-backup-key]").forEach(function (box) {
    var error = box.querySelector("[data-error]");
    var make = box.querySelector("[data-key-make]");
    var made = null;
    var card = box.closest("[data-setup]");
    // In the set-up, "go on" waits until the key is put away (the tick); the window of the administration has none.
    function lockNext(on) {
      if (card) card.querySelectorAll(".actions [data-go]").forEach(function (b) { b.disabled = on; });
    }
    make.addEventListener("click", function () {
      var password = box.querySelector("[data-key-password]");
      var ask = box.querySelector("[data-key-ask]");
      if (ask && ask.hidden) { ask.hidden = false; password.focus(); return; }   // replacing a key: the password first
      say(error, "");
      make.disabled = true;
      post(box.dataset.url, { confirm: password ? password.value : "" }).then(function (data) {
        make.disabled = false;
        if (!data.ok) { say(error, data.message || box.dataset.failed); return; }
        made = data;
        box.querySelector("[data-key-text]").textContent = data.key.trim().split("\n").pop();
        steps(box, "show");
        lockNext(true);
      }, function () { make.disabled = false; say(error, box.dataset.failed); });
    });
    box.querySelector("[data-key-file]").addEventListener("click", function () {
      if (!made) return;
      var link = document.createElement("a");
      link.href = URL.createObjectURL(new Blob([made.key], { type: "text/plain" }));
      link.download = made.name;
      document.body.appendChild(link);
      link.click();
      setTimeout(function () { URL.revokeObjectURL(link.href); link.remove(); }, 1000);
    });
    var saved = box.querySelector("[data-key-saved]");
    if (saved) saved.addEventListener("change", function () { lockNext(!saved.checked); });
  });

  // --- the regular backup: hour and minute are drop-downs, the weekdays a menu of ticks; every change is saved
  document.querySelectorAll("[data-backup-plan]").forEach(function (plan) {
    var days = plan.querySelector(".bk-days");
    var button = days.querySelector(".capsule-btn");
    var menu = days.querySelector(".select-menu");
    var shorts = days.dataset.short.split(",");
    var mask = parseInt(days.dataset.days, 10) || 0;
    // The same rule as backuppage.days_text: every day, never, three or more in a row as a range ("Mo–Fr").
    function label() {
      var parts = [];
      for (var n = 0; n < 7; n++) {
        if (!(mask >> n & 1)) continue;
        var end = n;
        while (end + 1 < 7 && mask >> (end + 1) & 1) end++;
        if (end - n >= 2) parts.push(shorts[n] + "–" + shorts[end]);
        else for (var k = n; k <= end; k++) parts.push(shorts[k]);
        n = end;
      }
      days.querySelector("[data-days-text]").textContent =
        mask === 127 ? days.dataset.all : !mask ? days.dataset.none : parts.join(", ");
    }
    function save() {
      post(plan.dataset.url, { hour: plan.querySelector('[name="hour"]').value,
                               minute: plan.querySelector('[name="minute"]').value, days: mask });
    }
    function setOpen(open) {
      menu.classList.toggle("open", open);
      days.classList.toggle("open", open);
      button.setAttribute("aria-expanded", open ? "true" : "false");
    }
    plan.querySelectorAll("select").forEach(function (select) { select.addEventListener("change", save); });
    button.addEventListener("click", function () { setOpen(!menu.classList.contains("open")); });
    menu.addEventListener("click", function (event) {
      var item = event.target.closest("[data-day]");
      if (!item) return;
      var bit = 1 << parseInt(item.dataset.day, 10);
      mask = mask & bit ? mask & ~bit : mask | bit;
      item.setAttribute("aria-checked", mask & bit ? "true" : "false");
      label();
      save();
    });
    document.addEventListener("click", function (event) {
      if (menu.classList.contains("open") && !days.contains(event.target)) setOpen(false);
    });
    days.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && menu.classList.contains("open")) { event.stopPropagation(); setOpen(false); button.focus(); }
    });
  });

  // --- the line under the rows: how a backup or the drive went
  function noteOf(el) {
    var group = el.closest(".bk-group");
    return group ? group.querySelector("[data-backup-note]") : null;
  }

  // --- back up now: start with the chosen content, then ask how it is going until it is over
  var list = document.getElementById("backup-list");
  // The list comes again from the server while a backup runs (escaped there); the folded older ones stay as they were.
  function refreshList(html) {
    if (!list || typeof html !== "string") return;
    var head = list.querySelector(".fold-head");
    var open = head && head.getAttribute("aria-expanded") === "true";
    list.innerHTML = html;
    head = list.querySelector(".fold-head");
    if (open && head) { head.setAttribute("aria-expanded", "true"); list.querySelector(".fold-body").hidden = false; }
  }
  document.querySelectorAll("[data-backup-now]").forEach(function (box) {
    var start = box.querySelector("[data-backup-start]");
    var kind = box.querySelector("[data-backup-kind]");
    var note = noteOf(box);
    var group = box.closest(".bk-group");
    var going = false;
    // While a backup runs the line under the rows is its own: nothing else writes there, the drive can not be changed.
    function running(on) {
      if (on === going) return;
      going = on;
      start.disabled = on;
      if (group) group.dataset.running = on ? "1" : "";
      var drive = group && group.querySelector("[data-backup-drives] select");
      if (drive) drive.disabled = on;
      if (on) { say(note, box.dataset.running); note.appendChild(dots()); }
    }
    function look() {
      return Metope.send(box.dataset.state).then(function (data) {
        if (!data.ok) return;                              // asked again in a moment
        refreshList(data.list);
        var was = going;
        running(data.job.state === "running");
        if (was && !going) say(note, data.job.text);
      }, function () {});
    }
    Metope.live({ every: 3000, inDialog: true, when: function () { return going; }, run: look });
    if (box.dataset.active === "1") running(true);         // already going (the regular one, or from another tab)
    document.addEventListener("click", function (event) {  // the window opens: how it stands now
      if (event.target.closest("[data-backup-open]")) look();
    });
    function send(tries) {
      post(box.dataset.url, { kind: kind.value }).then(function (data) {
        if (data.ok) return;
        // another job is on the server: often only the short look for drives, so wait for it
        if (data.http === 409 && tries < 8) { setTimeout(function () { send(tries + 1); }, 1500); return; }
        running(false);
        say(note, data.message || box.dataset.failed);
      }, function () { running(false); say(note, box.dataset.failed); });
    }
    start.addEventListener("click", function () { running(true); send(0); });
  });

  // --- the extra drive: the window asks the server for its drives when it opens; a choice is kept and checked
  document.querySelectorAll("[data-backup-drives]").forEach(function (box) {
    var select = box.querySelector("select");
    var note = noteOf(box);
    var asked = false;
    var group = box.closest(".bk-group");
    function tell(text) { if (!(group && group.dataset.running)) say(note, text); }
    function free() { select.disabled = !!(group && group.dataset.running); }
    function fill(options, chosen) {
      select.textContent = "";
      options.forEach(function (pair) {
        var option = document.createElement("option");
        option.value = pair[0];
        option.textContent = pair[1];
        option.selected = pair[0] === chosen;
        select.appendChild(option);
      });
      select.dispatchEvent(new Event("metope:options"));   // core.js builds the list again
    }
    function follow(job, tries) {
      Metope.send("/backup/drives/" + job).then(function (data) {
        if (data.state === "running" && tries < 60) { setTimeout(function () { follow(job, tries + 1); }, 1500); return; }
        free();
        if (data.state === "ok") fill(data.options, data.chosen);
        tell(data.text || "");
      }, free);
    }
    function ask(fields) {
      select.disabled = true;
      post(box.dataset.url, fields || {}).then(function (data) {
        if (!data.ok) {
          free();
          if (fields) tell(data.message || ""); else asked = false;   // the look by itself stays quiet and comes again
          return;
        }
        follow(data.job, 0);
      }, free);
    }
    select.addEventListener("change", function () { tell(""); ask({ choose: "1", path: select.value }); });
    var dialog = box.closest("dialog");
    document.addEventListener("click", function (event) {   // the window opens (system.js): ask once
      if (!asked && event.target.closest("[data-backup-open]") && dialog) { asked = true; ask(); }
    });
  });

  // --- the list: downloading (password first, then a one-time address), putting one back, a file of one's own
  var dialog = document.getElementById("backup-dialog");
  function view(name) {
    if (!dialog) return;
    dialog.querySelectorAll("[data-bk-view]").forEach(function (part) { part.hidden = part.dataset.bkView !== name; });
    dialog.querySelectorAll(".bk-body").forEach(function (body) { body.scrollTop = 0; });
  }
  if (dialog) {
    dialog.querySelector("[data-bk-back]").addEventListener("click", function () { view("main"); });
    var upload = dialog.querySelector("[data-backup-upload]");
    if (upload) upload.addEventListener("click", function () {
      view("restore");
      var restore = dialog.querySelector("[data-restore]");
      if (restore) restore.dispatchEvent(new CustomEvent("restore-upload"));
    });
  }
  if (list) {
    var ask = document.querySelector("[data-download]");
    var listError = ask.querySelector("[data-download-error]");
    var wanted = "";
    list.addEventListener("click", function (event) {
      var back = event.target.closest("[data-backup-restore]");
      if (back) {   // one of the server's own backups: straight to the key
        view("restore");
        var restore = document.querySelector("[data-restore]");
        if (restore) restore.dispatchEvent(new CustomEvent("restore-from", { detail: back.getAttribute("data-backup-restore") }));
        return;
      }
      var get = event.target.closest("[data-backup-get]");
      if (!get) return;
      wanted = get.getAttribute("data-backup-get");
      say(listError, "");
      ask.hidden = false;
      ask.querySelector("[data-download-password]").focus();
    });
    ask.querySelector("[data-download-cancel]").addEventListener("click", function () { ask.hidden = true; });
    ask.querySelector("[data-download-go]").addEventListener("click", function () {
      var field = ask.querySelector("[data-download-password]");
      post(ask.dataset.url, { name: wanted, confirm: field.value }).then(function (data) {
        if (!data.ok) { say(listError, data.message || ask.dataset.failed); return; }
        field.value = "";
        ask.hidden = true;
        location.href = data.url;
      }, function () { say(listError, ask.dataset.failed); });
    });
  }

  // --- putting a backup back: upload in pieces, open with the key, look at it, confirm, wait for the restart
  var PIECE = 8 * 1024 * 1024;
  document.querySelectorAll("[data-restore]").forEach(function (root) {
    var base = root.dataset.base;
    var de = root.dataset.de === "1";
    function mb(bytes) {
      var text = (bytes / 1e6).toFixed(bytes < 1e8 ? 1 : 0);
      return (de ? text.replace(".", ",") : text) + " MB";
    }
    function why(reason) { return root.getAttribute("data-err-" + reason) || root.dataset.failed; }
    function fail(reason) {
      root.querySelector("[data-restore-why]").textContent = why(reason);
      steps(root, "failed");
    }
    function stepError(step, text) {
      var box = root.querySelector('[data-step="' + step + '"] [data-error]');
      say(box, text);
    }

    var fileInput = root.querySelector("[data-restore-file]");
    var progress = root.querySelector("[data-restore-progress]");
    var bar = progress.querySelector(".rs-bar > i");
    var count = root.querySelector("[data-restore-count]");
    var pick = root.querySelector("[data-restore-pick]");
    pick.addEventListener("click", function () { fileInput.click(); });
    fileInput.addEventListener("change", function () {
      var file = fileInput.files[0];
      if (!file) return;
      pick.disabled = true;
      progress.hidden = false;
      Metope.hold(true, true);
      var tries = 0;
      var samples = [];   // [time, bytes] of the last seconds: the time left follows the speed of the line now
      function show(done) {
        var now = Date.now();
        if (samples.length && done < samples[samples.length - 1][1]) samples = [];   // a piece is sent again
        samples.push([now, done]);
        while (samples.length > 2 && now - samples[0][0] > 15000) samples.shift();
        var span = (now - samples[0][0]) / 1000, speed = span >= 3 ? (done - samples[0][1]) / span : 0;
        var share = Math.min(1, done / file.size);
        bar.style.transform = "scaleX(" + share + ")";
        count.textContent = root.dataset.uploading.replace("{done}", mb(done)).replace("{total}", mb(file.size))
          + " \u00b7 " + Math.floor(share * 100) + " %"
          + (speed > 0 && done < file.size ? " \u00b7 " + Metope.timeLeft(Math.round((file.size - done) / speed), root.dataset) : "");
      }
      // One piece per request, with its own progress (a slow line still shows it moves). A piece that hangs is given
      // up after a while and sent again; the server says how much it has, so nothing is sent twice (27.11.2026).
      function send(offset) {
        show(offset);
        var piece = file.slice(offset, offset + PIECE);
        var xhr = new XMLHttpRequest();
        xhr.open("POST", base + "/upload?offset=" + offset + "&total=" + file.size);
        xhr.timeout = 300000;
        xhr.upload.onprogress = function (event) { show(offset + event.loaded); };
        xhr.onload = function () {
          var data = {};
          try { data = JSON.parse(xhr.responseText); } catch (e) {}
          if (data.ok && data.state === "done") { finished(); steps(root, "key"); return; }
          if (data.ok) { tries = 0; send(offset + piece.size); return; }
          if (data.reason === "offset" && typeof data.have === "number" && tries < 3) { tries += 1; send(data.have); return; }
          finished();
          fail(data.reason === "size" || data.reason === "busy" ? data.reason : "failed");
        };
        xhr.onerror = xhr.ontimeout = function () {
          if (tries < 3) { tries += 1; setTimeout(function () { send(offset); }, 3000); return; }
          finished();
          fail("failed");
        };
        xhr.send(piece);
      }
      function finished() { Metope.hold(false, true); pick.disabled = false; progress.hidden = true; fileInput.value = ""; }
      send(0);
    });

    var source = "";   // the name of one of the server's own backups, or "" for an uploaded file
    var stage = "pick";
    root.addEventListener("restore-upload", function () {   // "restore a file" in the window: a file, unless one waits
      source = "";
      if (stage === "pick" || stage === "failed") steps(root, "pick");
    });
    root.addEventListener("restore-from", function (event) {
      source = event.detail || "";
      steps(root, "key");
      stepError("key", "");
      root.querySelector("[data-restore-key]").focus();
    });
    var keyField = root.querySelector("[data-restore-key]");
    var keyFile = root.querySelector("[data-restore-keyfile]");
    root.querySelector("[data-restore-keypick]").addEventListener("click", function () { keyFile.click(); });
    keyFile.addEventListener("change", function () {
      var file = keyFile.files[0];
      if (!file || file.size > 10000) return;
      var reader = new FileReader();
      reader.onload = function () { keyField.value = String(reader.result || ""); keyFile.value = ""; };
      reader.readAsText(file);
    });

    function waitCheck(job, tries) {
      Metope.send(base + "/state?job=" + job).then(function (data) {
        if (data.stage === "checking" && tries < 1200) { setTimeout(function () { waitCheck(job, tries + 1); }, 2000); return; }
        if (data.stage === "failed") {
          if ((data.upload || source) && (data.reason === "wrong_key" || data.reason === "bad_key")) {
            steps(root, "key");
            stepError("key", why(data.reason));
          } else fail(data.reason || "failed");
          return;
        }
        show(data);
      }, function () { setTimeout(function () { waitCheck(job, tries + 1); }, 4000); });
    }
    root.querySelector("[data-restore-check]").addEventListener("click", function () {
      stepError("key", "");
      post(base + "/check", { key: keyField.value, source: source }).then(function (data) {
        if (!data.ok) { stepError("key", why(data.reason)); return; }
        keyField.value = "";
        steps(root, "checking");
        waitCheck(data.job, 0);
      }, function () { stepError("key", root.dataset.failed); });
    });

    function show(data) {
      stage = data.stage === "summary" || data.stage === "key" ? data.stage : "pick";
      if (stage !== "pick") view("restore");   // a file waits for its key or its confirmation: the window shows it
      if (data.stage !== "summary") { steps(root, stage); return; }
      Object.keys(data.summary).forEach(function (key) {
        var cell = root.querySelector('[data-fact="' + key + '"]');
        if (cell) cell.textContent = data.summary[key];
      });
      // What putting it back replaces follows from its content (hubctl.check_restore); a tunnel matters only when the
      // settings come along.
      root.querySelector("[data-restore-replace]").textContent =
        data.summary.config ? root.dataset.replaceAll : root.dataset.replaceData;
      root.querySelector("[data-restore-tunnel]").hidden = !(data.summary.config && data.summary.tunnel);
      root.querySelector("[data-restore-apply]").disabled = !!data.newer;
      stepError("summary", data.newer ? why("newer") : "");
      steps(root, "summary");
    }

    function waitDone(tries) {
      // The hub stops and starts again; until then the requests fail. Then it says how it went.
      Metope.send("/restore/done").then(function (data) {
        if (data.done === true) { steps(root, "done"); return; }
        if (data.done === false) { fail("apply"); return; }
        if (tries < 900) setTimeout(function () { waitDone(tries + 1); }, 3000);
      }, function () { if (tries < 900) setTimeout(function () { waitDone(tries + 1); }, 3000); });
    }
    root.querySelector("[data-restore-apply]").addEventListener("click", function () {
      var password = root.querySelector("[data-restore-password]");
      stepError("summary", "");
      post(base + "/apply", { confirm: password ? password.value : "" }).then(function (data) {
        if (!data.ok) { stepError("summary", data.message || why(data.reason)); return; }
        steps(root, "applying");
        setTimeout(function () { waitDone(0); }, 4000);
      }, function () { stepError("summary", root.dataset.failed); });
    });

    root.querySelectorAll("[data-restore-cancel]").forEach(function (button) {
      button.addEventListener("click", function () {
        source = "";
        stage = "pick";
        var after = function () { steps(root, "pick"); view("main"); };
        post(base + "/cancel").then(after, after);
      });
    });
    root.querySelector("[data-restore-again]").addEventListener("click", function () {
      Metope.send(base + "/state").then(show, function () { steps(root, "pick"); });
    });
    Metope.send(base + "/state").then(show, function () {});
  });
})();
