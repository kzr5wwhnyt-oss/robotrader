// Nur für Mitteilungen. Speichert nichts zwischen, die App lädt immer frisch.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("push", (e) => {
  let d = {}; try { d = e.data.json(); } catch {}
  e.waitUntil(self.registration.showNotification(d.title || "Robotrader", { body: d.body || "", icon: "icon-192.png", tag: d.tag }));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((c) => { const f = c.find((x) => x.url.startsWith(self.registration.scope)); return f ? f.focus() : self.clients.openWindow("./"); }));
});
