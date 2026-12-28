import jwt from 'jsonwebtoken'

const PLACEHOLDER_SECRET = 'replace-with-a-long-random-secret'

export function configuredJwtSecret() {
  const secret = process.env.JWT_SECRET
  if (!secret || secret === PLACEHOLDER_SECRET || secret.length < 32) return null
  return secret
}

export function authenticate(request, response, next) {
  const secret = configuredJwtSecret()
  if (!secret) {
    return response.status(503).json({ error: 'Authentication is not configured. Set a strong JWT_SECRET.' })
  }

  const [scheme, token] = String(request.headers.authorization || '').split(' ')
  if (scheme !== 'Bearer' || !token) {
    return response.status(401).json({ error: 'Authentication required' })
  }

  try {
    const payload = jwt.verify(token, secret)
    request.auth = { userId: payload.sub, storeId: payload.storeId }
    return next()
  } catch {
    return response.status(401).json({ error: 'Invalid or expired access token' })
  }
}
