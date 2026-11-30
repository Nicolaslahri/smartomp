/* smartomp bridge: a tiny local HTTP server inside Premiere Pro.
 *   GET  /ping          -> {"ok":true,"app":"Premiere Pro","version":"..."}
 *   POST /eval  (body = ExtendScript code; use `return` to send a value back)
 *                       -> {"ok":true,"result":...} or {"ok":false,"error":"...","line":N}
 * Scripts run one at a time, in order. The helper library host/lib.jsx (object `P`) is always loaded.
 * Listens on 127.0.0.1 only: nothing outside this PC can reach it.
 */
(function () {
  var PORT = 7171;
  var st = document.getElementById("st");
  function show(msg, cls) { if (st) { st.textContent = msg; st.className = cls || ""; } }

  var nodeRequire = (typeof cep_node !== "undefined" && cep_node.require) ? cep_node.require : require;
  var http = nodeRequire("http");

  var ext = window.__adobe_cep__.getSystemPath("extension");
  ext = decodeURIComponent(ext.replace(/^file:\/{2,3}/, ""));
  if (/^\/[A-Za-z]:/.test(ext)) ext = ext.slice(1);
  var LIB = ext.replace(/\\/g, "/") + "/host/lib.jsx";

  function evalES(code) {
    return new Promise(function (res) { window.__adobe_cep__.evalScript(code, res); });
  }
  function jsString(s) {
    return JSON.stringify(s).replace(/\u2028/g, "\\u2028").replace(/\u2029/g, "\\u2029");
  }
  function wrap(code) {
    // eval inside try/catch so syntax errors come back with a line number instead of "EvalScript error."
    return "(function(){" +
      "if (typeof P === 'undefined' || !P.__v) { $.evalFile(new File(" + jsString(LIB) + ")); }" +
      "try { var __f = eval(" + jsString("(function(){\n" + code + "\n})") + "); var __r = __f();" +
      " return P.json({ok:true, result:(__r === undefined ? null : __r)}); }" +
      "catch (e) { return P.json({ok:false, error:String(e), line:(e.line ? e.line - 1 : null)}); }" +
      "})()";
  }

  var queue = Promise.resolve();
  function run(code) {
    var p = queue.then(function () { return evalES(wrap(code)); });
    queue = p.catch(function () {});
    return p;
  }

  function send(rs, status, body) {
    rs.writeHead(status, { "Content-Type": "application/json; charset=utf-8" });
    rs.end(body);
  }

  var server = http.createServer(function (rq, rs) {
    if (rq.method === "GET" && rq.url.indexOf("/ping") === 0) {
      evalES("app.version").then(function (v) {
        send(rs, 200, JSON.stringify({ ok: true, app: "Premiere Pro", version: v, lib: LIB }));
      });
      return;
    }
    if (rq.method === "POST" && rq.url.indexOf("/eval") === 0) {
      var chunks = [];
      rq.on("data", function (c) { chunks.push(c); });
      rq.on("end", function () {
        var code = Buffer.concat(chunks).toString("utf8").replace(/^\uFEFF/, "");
        run(code).then(function (out) {
          if (!out || out === "EvalScript error.") {
            send(rs, 200, JSON.stringify({ ok: false, error: "EvalScript error (Premiere busy, a modal dialog open, or the script crashed the engine)" }));
          } else {
            send(rs, 200, out);
          }
        });
      });
      return;
    }
    send(rs, 404, JSON.stringify({ ok: false, error: "use GET /ping or POST /eval" }));
  });
  server.on("error", function (e) {
    if (e.code === "EADDRINUSE") show("already running (port " + PORT + " in use by the other bridge copy)", "ok");
    else show("error: " + e.message, "err");
  });
  server.listen(PORT, "127.0.0.1", function () { show("listening on 127.0.0.1:" + PORT, "ok"); });
})();
