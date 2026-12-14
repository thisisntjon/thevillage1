/* Lazy loader for The Last Ferry and Lanternhold static bundles.
 * Keeps initial Astro page JS under 1 KB gz and loads the simulation bundles
 * strictly on interaction or explicit mount, under connect-src 'self'.
 */
const FERRY_SCRIPTS = ["engine.js", "variants.js", "quay-stage.js", "app.js", "trials.js"];
const LANTERNHOLD_SCRIPTS = ["fantasy-stage.js"];

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[data-sim-src="${src}"]`);
    if (existing) {
      if (existing.dataset.loaded === "true") {
        resolve();
        return;
      }
      existing.addEventListener("load", () => resolve(), {once: true});
      existing.addEventListener("error", () => reject(new Error(`Failed to load ${src}`)), {once: true});
      return;
    }
    const script = document.createElement("script");
    script.src = src;
    script.defer = true;
    script.dataset.simSrc = src;
    script.addEventListener("load", () => {
      script.dataset.loaded = "true";
      resolve();
    }, {once: true});
    script.addEventListener("error", () => reject(new Error(`Failed to load ${src}`)), {once: true});
    document.head.append(script);
  });
}

const pendingLoads = new Map();

function loadChain(key, basePath, files) {
  if (pendingLoads.has(key)) return pendingLoads.get(key);
  const prefix = basePath.endsWith("/") ? basePath.slice(0, -1) : basePath;
  const promise = files.reduce(
    (chain, file) => chain.then(() => loadScript(`${prefix}/${file}`)),
    Promise.resolve()
  );
  pendingLoads.set(key, promise);
  return promise;
}

export function mountFerry(basePath = ".") {
  return loadChain("ferry", basePath, FERRY_SCRIPTS);
}

export function mountLanternhold(basePath = ".") {
  return loadChain("lanternhold", basePath, LANTERNHOLD_SCRIPTS);
}

function wireLazyTrigger(selector, mountFn) {
  const trigger = document.querySelector(selector);
  if (!trigger) return;
  const basePath = trigger.dataset.simBase || trigger.dataset.ferryBase || ".";
  const activate = () => mountFn(basePath);
  trigger.addEventListener("click", activate, {once: true});
  if ("IntersectionObserver" in window) {
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        observer.disconnect();
        activate();
      }
    }, {rootMargin: "160px"});
    observer.observe(trigger);
  }
}

wireLazyTrigger("[data-ferry-lazy]", mountFerry);
wireLazyTrigger("[data-lanternhold-lazy]", mountLanternhold);
