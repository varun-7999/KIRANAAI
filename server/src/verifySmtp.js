import dotenv from 'dotenv'
import nodemailer from 'nodemailer'

dotenv.config()

if (!process.env.SMTP_HOST || !process.env.SMTP_USER || !process.env.SMTP_PASS) {
  console.error('SMTP verification: configuration is incomplete')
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
  await transport.verify()
  console.log('SMTP verification: successful; no email was sent')
} catch (error) {
  console.error(`SMTP verification failed: ${error.code || error.name}${error.responseCode ? ` (${error.responseCode})` : ''}`)
  process.exitCode = 1
} finally {
  transport.close()
}
