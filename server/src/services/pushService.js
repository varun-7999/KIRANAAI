async function getPushClient() {
  const publicKey = process.env.VAPID_PUBLIC_KEY
  const privateKey = process.env.VAPID_PRIVATE_KEY
  const subject = process.env.VAPID_SUBJECT
  if (!publicKey || !privateKey || !subject) return null

  const webPush = await import('web-push')
  webPush.setVapidDetails(subject, publicKey, privateKey)
  return webPush
}

export async function notifyPushCustomers(customers, payload) {
  const eligible = customers.flatMap((customer) =>
    customer.optedInPush
      ? (customer.pushSubscriptions || []).map((subscription) => ({ customer, subscription }))
      : [],
  )
  const pushClient = await getPushClient()

  if (!pushClient) {
    return { notified: 0, eligible: eligible.length, failed: 0, skipped: 'VAPID push settings are not configured' }
  }
  if (eligible.length === 0) {
    return { notified: 0, eligible: 0, failed: 0, skipped: 'no opted-in push subscribers' }
  }

  const deliveryResults = await Promise.allSettled(eligible.map(({ subscription }) =>
    pushClient.sendNotification(subscription, JSON.stringify(payload)),
  ))
  return {
    notified: deliveryResults.filter((result) => result.status === 'fulfilled').length,
    eligible: eligible.length,
    failed: deliveryResults.filter((result) => result.status === 'rejected').length,
    skipped: null,
  }
}
