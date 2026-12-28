import { randomBytes } from 'node:crypto'
import { readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import * as webPush from 'web-push'
import dotenv from 'dotenv'

const serverDirectory = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const envPath = path.join(serverDirectory, '.env')
let contents = ''

try {
  contents = await readFile(envPath, 'utf8')
} catch {
  console.error('Create server/.env from server/.env.example first.')
  process.exit(1)
}

const values = dotenv.parse(contents)
const updates = new Map()

if (!values.JWT_SECRET || values.JWT_SECRET.length < 32 || values.JWT_SECRET.startsWith('replace-')) {
  updates.set('JWT_SECRET', randomBytes(32).toString('hex'))
}

if (!values.VAPID_PUBLIC_KEY || !values.VAPID_PRIVATE_KEY) {
  const keys = webPush.generateVAPIDKeys()
  updates.set('VAPID_PUBLIC_KEY', keys.publicKey)
  updates.set('VAPID_PRIVATE_KEY', keys.privateKey)
}

if (!values.VAPID_SUBJECT || values.VAPID_SUBJECT.endsWith('example.com')) {
  const sender = values.SMTP_USER || 'admin@example.com'
  updates.set('VAPID_SUBJECT', `mailto:${sender}`)
}

let lines = contents.split(/\r?\n/)
for (const [key, value] of updates) {
  const lineIndex = lines.findIndex((line) => line.startsWith(`${key}=`))
  const replacement = `${key}=${value}`
  if (lineIndex >= 0) lines[lineIndex] = replacement
  else lines.push(replacement)
}

if (updates.size > 0) {
  await writeFile(envPath, `${lines.join('\n').replace(/\n+$/, '')}\n`, 'utf8')
}

console.log(updates.size ? 'Local JWT/VAPID settings generated and saved; secret values were not printed.' : 'Local JWT/VAPID settings are already present; no changes made.')
