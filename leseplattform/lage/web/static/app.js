// Die Lage – Lesesignale und Nachladen. Ohne JavaScript funktioniert die Seite trotzdem.
(() => {
  const queue = [];
  const MIN_VISIBLE_MS = 1500; // kürzer = vorbeigescrollt, zählt nicht als "gesehen"

  function flush() {
    if (!queue.length) return;
    const body = JSON.stringify(queue.splice(0));
    if (navigator.sendBeacon) {
      navigator.sendBeacon("/api/signale", new Blob([body], { type: "application/json" }));
    } else {
      fetch("/api/signale", { method: "POST", body, headers: { "Content-Type": "application/json" }, keepalive: true });
    }
  }
  setInterval(flush, 10000);
  document.addEventListener("visibilitychange", () => { if (document.hidden) { closeAll(); flush(); } });
  window.addEventListener("pagehide", () => { closeAll(); flush(); });

  // Verweildauer: Zeit, in der eine Karte zu mindestens 60 % sichtbar ist
  const visibleSince = new Map();
  function close(card) {
    const start = visibleSince.get(card);
    if (start === undefined) return;
    visibleSince.delete(card);
    const ms = Math.round(performance.now() - start);
    queue.push({ id: card.dataset.id, kind: "seen", ms: ms >= MIN_VISIBLE_MS ? ms : 0, context: "feed" });
  }
  function closeAll() { for (const card of [...visibleSince.keys()]) close(card); }

  const observer = "IntersectionObserver" in window ? new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (e.isIntersecting && e.intersectionRatio >= 0.6) {
        if (!visibleSince.has(e.target)) visibleSince.set(e.target, performance.now());
      } else {
        close(e.target);
      }
    }
  }, { threshold: [0, 0.6] }) : null;

  function watch(root) {
    if (observer) root.querySelectorAll(".card").forEach((c) => observer.observe(c));
    root.querySelectorAll(".heart").forEach(bindHeart);
    const more = root.querySelector(".load-more[data-next]");
    if (more) bindMore(more);
  }

  function bindHeart(btn) {
    btn.addEventListener("click", async () => {
      const res = await fetch(`/api/herz/${btn.dataset.id}`, { method: "POST" });
      if (res.ok) btn.setAttribute("aria-pressed", String((await res.json()).hearted));
    });
  }

  // Endloses Scrollen: der Link "Weitere Texte" lädt automatisch nach, sobald er sichtbar wird
  function bindMore(link) {
    let loading = false;
    const load = async () => {
      if (loading) return;
      loading = true;
      const res = await fetch(`/feed/mehr?offset=${link.dataset.next}`);
      if (!res.ok) { loading = false; return; }
      const tpl = document.createElement("template");
      tpl.innerHTML = await res.text();
      const frag = tpl.content;
      const container = link.parentElement;
      link.remove();
      const wrapper = document.createElement("div");
      wrapper.append(frag);
      container.append(...wrapper.childNodes);
      watch(container);
    };
    link.addEventListener("click", (ev) => { ev.preventDefault(); load(); });
    if ("IntersectionObserver" in window) {
      new IntersectionObserver((es, obs) => {
        if (es.some((e) => e.isIntersecting)) { obs.disconnect(); load(); }
      }, { rootMargin: "600px" }).observe(link);
    }
  }

  watch(document);
})();
