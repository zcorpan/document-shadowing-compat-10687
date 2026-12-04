// Chrome preload (all frames, document start), mode "A" (today's behavior) or "B" (named elements
// never shadow the prototype chain). Blink installs each named item as an own native data property
// on the document wrapper and skips names that already have a non-configurable own property, so a
// non-configurable accessor per prototype-chain name sees every get and set. In A it returns what
// Blink would (the element, an iframe's window, or a list for several; a set is ignored); in B the
// prototype chain's value. Page calls to define or describe those properties on `document` are
// forwarded to a per-name record, so cookie shims and similar keep working. Logs each access made
// while a named element (per the HTML Standard's Document named getter filter) exists.
(mode, names) => {
  const dbg = console.debug.bind(console);
  const doc = document;
  const proto = Object.getPrototypeOf(doc);
  const byName = Document.prototype.getElementsByName;
  const byId = Document.prototype.getElementById;
  const qsa = Document.prototype.querySelectorAll;
  const esc = CSS.escape;
  const NAMED = new Set(["embed", "form", "iframe", "img", "object"]);
  const HTML = "http://www.w3.org/1999/xhtml";
  const seen = new Set();
  const own = new Map();  // name -> descriptor the page defined or assigned
  const named = (name) => {
    if (byId.call(doc, name) === null && byName.call(doc, name).length === 0) return null;
    const out = [];
    for (const el of byName.call(doc, name))
      if (el.namespaceURI === HTML && NAMED.has(el.localName)) out.push(el);
    const n = esc(name);
    for (const el of qsa.call(doc, `object[id="${n}"], img[id="${n}"][name]:not([name=""])`))
      if (el.namespaceURI === HTML && !out.includes(el)) out.push(el);
    return out.length ? out : null;
  };
  const today = (els) => {
    if (els.length > 1) return Object.assign(els.slice(), {item: (i) => els[i] ?? null});
    const el = els[0];
    return el.localName === "iframe" && el.contentWindow ? el.contentWindow : el;
  };
  const stack = () => {
    const ls = new Error().stack.split("\n");
    let i = ls.length - 1;
    while (i >= 0 && !ls[i].includes("__shadowPreload")) i--;  // frames after the accessor are the page's
    return ls.slice(i + 1, i + 5).join("\n");
  };
  const report = (op, name, els) => {
    const st = stack();
    const key = op + name + st;
    if (seen.has(key)) return;
    seen.add(key);
    dbg("__SHADOW__" + JSON.stringify({
      op, name, count: els.length, tags: els.slice(0, 3).map(e => e.localName),
      attr: els[0].getAttribute("name") === name ? "name" : "id",
      stack: st, frame: location.origin, top: window === window.top, readyState: doc.readyState,
    }));
  };
  const findDesc = (name) => {
    let p = proto, d;
    while (p && !(d = Object.getOwnPropertyDescriptor(p, name))) p = Object.getPrototypeOf(p);
    return d;
  };
  const fromOwn = (d) => d.get ? d.get.call(doc) : d.value;
  const mine = new Set();
  for (const name of names) {
    if (!(name in proto) || Object.getOwnPropertyDescriptor(doc, name)) continue; // e.g. location
    mine.add(name);
    Object.defineProperty(doc, name, {
      configurable: false,
      enumerable: false,
      get: function __shadowPreloadGet() {
        const els = named(name);
        if (els) report("get", name, els);
        if (own.has(name)) return fromOwn(own.get(name));
        if (els && mode === "A") return today(els);
        return Reflect.get(proto, name, doc);
      },
      set: function __shadowPreloadSet(val) {
        const els = named(name);
        if (els) report("set", name, els);
        const o = own.get(name);
        if (o) {
          if (o.set) o.set.call(doc, val);
          else if (o.writable) o.value = val;
          return;
        }
        if (els && mode === "A") return;  // Blink's EmptySetter
        const d = findDesc(name);
        if (d && d.set) d.set.call(doc, val);
        else if (!d || d.writable) own.set(name, {value: val, writable: true, enumerable: true, configurable: true});
      },
    });
  }
  const define = (o, k, d) => {
    if (o !== doc || typeof k !== "string" || !mine.has(k)) return false;
    const prev = own.get(k);
    if (prev && !prev.configurable) throw new TypeError("Cannot redefine property: " + k);
    own.set(k, Object.assign({enumerable: false, configurable: false, writable: false}, prev, d));
    return true;
  };
  const wrap = (obj, key, fn) => {
    const orig = obj[key];
    const w = {[key](...a) { return fn(orig, ...a); }}[key];
    Object.defineProperty(obj, key, {value: w, writable: true, configurable: true, enumerable: false});
  };
  wrap(Object, "defineProperty", function __shadowPreloadDef(orig, o, k, d) { return define(o, k, d) ? o : orig(o, k, d); });
  wrap(Reflect, "defineProperty", function __shadowPreloadRDef(orig, o, k, d) {
    try { if (define(o, k, d)) return true; } catch (e) { return false; }
    return orig(o, k, d);
  });
  wrap(Object, "defineProperties", function __shadowPreloadDefs(orig, o, ds) {
    if (o !== doc) return orig(o, ds);
    for (const k of Reflect.ownKeys(ds)) if (!define(o, k, ds[k])) orig(o, {[k]: ds[k]});
    return o;
  });
  wrap(Object, "getOwnPropertyDescriptor", function __shadowPreloadGOPD(orig, o, k) {
    if (o === doc && typeof k === "string" && mine.has(k)) return own.has(k) ? Object.assign({}, own.get(k)) : undefined;
    return orig(o, k);
  });
}
