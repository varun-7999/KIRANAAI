self.addEventListener('push', (event) => {
  let message = {}
  try {
    message = event.data ? event.data.json() : {}
  } catch {
    message = { title: 'KiranaAI offer', body: event.data?.text() || 'A followed product is on discount.' }
  }

  event.waitUntil(self.registration.showNotification(message.title || 'KiranaAI offer', {
    body: message.body || 'A followed product is on discount.',
    icon: '/vite.svg',
    data: { itemId: message.itemId || '', url: message.url || '/' },
  }))
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  event.waitUntil(clients.openWindow(event.notification.data?.url || '/'))
})
