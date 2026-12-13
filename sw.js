// 트윈 알림용 서비스 워커: 알림을 띄우고, 알림을 누르면 트윈 화면을 열어 줌
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((list) => {
    for (const c of list) if (c.url.includes('/dorm-twin/') || c.url.includes('index.html')) return c.focus();
    return self.clients.openWindow('./?id=0415');
  }));
});
