import nodemailer from 'nodemailer'

export function createTransport() {
  if (!process.env.SMTP_HOST || !process.env.SMTP_USER || !process.env.SMTP_PASS) return null
  const smtpPassword = process.env.SMTP_PASS.replace(/\s+/g, '')
  return nodemailer.createTransport({
    host: process.env.SMTP_HOST,
    port: Number(process.env.SMTP_PORT || 587),
    secure: process.env.SMTP_SECURE === 'true',
    auth: { user: process.env.SMTP_USER, pass: smtpPassword },
  })
}

export async function notifyRegularCustomers(customers, product, discountPercent) {
  const eligible = customers.filter((customer) =>
    customer.optedInEmail &&
    customer.email &&
    customer.followedItemIds.includes(product.itemId)
  )

  const transport = createTransport()
  if (!transport || eligible.length === 0) {
    return { notified: 0, skipped: eligible.length === 0 ? 'no eligible opted-in customers' : 'SMTP is not configured' }
  }

  const subject = `${discountPercent}% off ${product.itemName} at your kirana store`
  const text = `${product.itemName} is now ${discountPercent}% off. Buy ASAP while the offer lasts.`

  const deliveryResults = await Promise.allSettled(eligible.map((customer) => transport.sendMail({
    from: process.env.NOTIFICATION_FROM || 'KiranaAI <offers@example.com>',
    to: customer.email,
    subject,
    text,
  })))
  const delivered = deliveryResults.filter((result) => result.status === 'fulfilled').length
  const failed = deliveryResults.filter((result) => result.status === 'rejected').length

  return { notified: delivered, eligible: eligible.length, failed, skipped: null }
}
