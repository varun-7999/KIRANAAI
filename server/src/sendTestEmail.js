import dotenv from 'dotenv'
import nodemailer from 'nodemailer'

dotenv.config()

if (!process.env.SMTP_HOST || !process.env.SMTP_USER || !process.env.SMTP_PASS) {
  console.error('Test email not sent: SMTP configuration is incomplete')
  process.exit(2)
}

const transport = nodemailer.createTransport({
  host: process.env.SMTP_HOST,
  port: Number(process.env.SMTP_PORT || 465),
  secure: process.env.SMTP_SECURE === 'true',
  auth: {
    user: process.env.SMTP_USER,
    pass: process.env.SMTP_PASS.replace(/\s+/g, ''),
  },
})

try {
  await transport.sendMail({
    from: process.env.NOTIFICATION_FROM || process.env.SMTP_USER,
    to: process.env.SMTP_USER,
    subject: 'KiranaAI email delivery test',
    text: 'This is a one-time delivery test for KiranaAI discount notifications.',
  })
  console.log('Test email accepted for delivery to the configured sender account.')
} catch (error) {
  console.error(`Test email failed: ${error.code || error.name}${error.responseCode ? ` (${error.responseCode})` : ''}`)
  process.exitCode = 1
} finally {
  transport.close()
}
