import { StrictMode, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import axios from 'axios'
import Papa from 'papaparse'
import {
  AlertTriangle,
  BarChart3,
  Bell,
  CheckCircle2,
  CloudRain,
  LogOut,
  PackagePlus,
  Upload,
  UserRound,
} from 'lucide-react'
import './styles.css'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://127.0.0.1:5000/api',
  timeout: 5000,
})
const authStorageKey = 'kirana-ai-auth'

api.interceptors.request.use((config) => {
  try {
    const session = JSON.parse(localStorage.getItem(authStorageKey) || 'null')
    if (session?.token) config.headers.Authorization = `Bearer ${session.token}`
  } catch {
    localStorage.removeItem(authStorageKey)
  }
  return config
})

const localStoreKey = 'kirana-ai-local-demo'

function readLocalStore() {
  try {
    return JSON.parse(localStorage.getItem(localStoreKey) || '{"sales":[],"customers":[],"offers":[]}')
  } catch {
    return { sales: [], customers: [], offers: [] }
  }
}

function writeLocalStore(store) {
  localStorage.setItem(localStoreKey, JSON.stringify(store))
}

function decodeVapidKey(value) {
  const padding = '='.repeat((4 - value.length % 4) % 4)
  const base64 = `${value}${padding}`.replace(/-/g, '+').replace(/_/g, '/')
  return Uint8Array.from(atob(base64), (character) => character.charCodeAt(0))
}

const demoProducts = [
  { itemId: 'ITM01', itemName: 'Milk Packet 500ml', currentStock: 15, isPerishable: true, history: [42, 38, 41, 44, 46, 43, 50, 48, 39, 40, 45, 47, 44, 52] },
  { itemId: 'ITM02', itemName: 'Masala Tea 250g', currentStock: 25, isPerishable: false, history: [18, 19, 17, 20, 22, 21, 24, 23, 16, 18, 19, 21, 20, 25] },
  { itemId: 'ITM03', itemName: 'Fresh Bread', currentStock: 40, isPerishable: true, history: [10, 12, 9, 11, 12, 10, 13, 11, 10, 9, 12, 13, 11, 12] },
]

function buildLocalForecast(sales, horizonDays) {
  return demoProducts.map((product) => {
    const itemSales = sales.filter((entry) => entry.itemId === product.itemId)
    const history = itemSales.length ? itemSales.slice(-14).map((entry) => Number(entry.unitsSold)) : product.history
    const recent = history.slice(-7)
    const demand = Math.round(recent.reduce((total, units) => total + units, 0) / recent.length * 7)
    const stock = itemSales.length ? Number(itemSales.at(-1).currentStock) : product.currentStock
    const severity = demand > stock ? 'RED' : product.isPerishable && stock > demand * 1.2 ? 'YELLOW' : 'GREEN'
    const orderQuantity = severity === 'RED' ? Math.ceil(demand - stock) : 0

    return {
      itemName: product.itemName,
      demand,
      stock,
      trend: 'Local estimate',
      dailyForecast: Array(horizonDays).fill(demand / horizonDays),
      alert: {
        severity,
        itemName: product.itemName,
        orderQuantity,
        message: severity === 'RED'
          ? `Order ${orderQuantity} units. Estimated demand is higher than stock.`
          : severity === 'YELLOW'
            ? 'Perishable stock may remain unsold. Consider an offer.'
            : 'Stock is aligned with estimated demand.',
      },
    }
  })
}

const demoAlerts = [
  { severity: 'RED', itemName: 'Milk Packet 500ml', orderQuantity: 280, message: 'Forecast demand is higher than stock.' },
  { severity: 'YELLOW', itemName: 'Fresh Bread', orderQuantity: 0, message: 'Perishable risk detected. Consider a discount.' },
  { severity: 'GREEN', itemName: 'Masala Tea 250g', orderQuantity: 0, message: 'Stock is aligned with forecast demand.' },
]

function App() {
  const [customerPortal] = useState(() => window.location.pathname === '/subscribe')
  const [view, setView] = useState('upload')
  const [fileName, setFileName] = useState('')
  const [status, setStatus] = useState('')
  const [savingSale, setSavingSale] = useState(false)
  const [savingCustomer, setSavingCustomer] = useState(false)
  const [sendingOffer, setSendingOffer] = useState(false)
  const [horizonDays, setHorizonDays] = useState(7)
  const [categoryFilter, setCategoryFilter] = useState('All')
  const [weatherChip, setWeatherChip] = useState('Clear')
  const [festivalChip, setFestivalChip] = useState(null)
  const [localStore, setLocalStore] = useState(readLocalStore)
  const [authSession, setAuthSession] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(authStorageKey) || 'null')
    } catch {
      return null
    }
  })
  const [authMode, setAuthMode] = useState('login')
  const [authForm, setAuthForm] = useState({ name: '', email: '', password: '', storeName: '', location: 'Bhopal, IN' })
  const [subscribingCustomer, setSubscribingCustomer] = useState(false)
  const [customerSignup, setCustomerSignup] = useState({ name: '', email: '', optedInEmail: false })
  const [customer, setCustomer] = useState({ name: '', email: '', phone: '', itemId: 'ITM01', optedInEmail: false })
  const [offer, setOffer] = useState({ itemId: 'ITM01', discountPercent: 10, endsAt: new Date(Date.now() + 86400000).toISOString().slice(0, 10) })
  const [sale, setSale] = useState({
    itemId: 'ITM01',
    itemName: 'Milk Packet 500ml',
    category: 'Dairy',
    date: new Date().toISOString().slice(0, 10),
    unitsSold: '',
    currentStock: '',
    isPerishable: true,
  })
  const [alerts, setAlerts] = useState(demoAlerts)
  const [forecasts, setForecasts] = useState([
    { itemName: 'Milk Packet 500ml', demand: 295, stock: 15, trend: '+18%', dailyForecast: [40, 42, 45, 48, 40, 38, 42] },
    { itemName: 'Masala Tea 250g', demand: 142, stock: 25, trend: '+6%', dailyForecast: [18, 20, 21, 22, 19, 21, 21] },
  ])
  const fileRef = useRef(null)

  async function subscribeCustomer(event) {
    event.preventDefault()
    const parameters = new URLSearchParams(window.location.search)
    const storeId = parameters.get('storeId')
    const itemId = parameters.get('itemId')
    if (!storeId || !itemId) {
      setStatus('This offer link is incomplete. Ask the retailer for a current link.')
      return
    }
    if (customerSignup.optedInEmail && !customerSignup.email.trim()) {
      setStatus('Enter an email address to receive discount emails.')
      return
    }

    setSubscribingCustomer(true)
    let pushSubscription
    try {
      const pushSupported = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window
      if (pushSupported) {
        try {
          const config = await api.get('/customers/push-config')
          if (config.data.enabled && config.data.publicKey) {
            const permission = await Notification.requestPermission()
            if (permission === 'granted') {
              const registration = await navigator.serviceWorker.register('/service-worker.js')
              pushSubscription = await registration.pushManager.subscribe({
                userVisibleOnly: true,
                applicationServerKey: decodeVapidKey(config.data.publicKey),
              })
            }
          }
        } catch {
          pushSubscription = undefined
        }
      }

      if (!customerSignup.optedInEmail && !pushSubscription) {
        setStatus('Enable discount emails or allow browser notifications to subscribe.')
        return
      }

      await api.post('/customers/subscribe', {
        storeId,
        itemId,
        ...customerSignup,
        pushSubscription: pushSubscription?.toJSON(),
      })

      if (customerSignup.optedInEmail && pushSubscription) {
        setStatus('You are subscribed to email and browser discount alerts.')
      } else if (customerSignup.optedInEmail) {
        setStatus('You are subscribed to discount emails.')
      } else {
        setStatus('You are subscribed to browser discount alerts.')
      }
    } catch (error) {
      setStatus(error.response?.data?.error || 'Could not save notification preferences.')
    } finally {
      setSubscribingCustomer(false)
    }
  }

  async function submitAuth(event) {
    event.preventDefault()
    setStatus('')
    try {
      const endpoint = authMode === 'register' ? '/auth/register' : '/auth/login'
      const response = await api.post(endpoint, authForm)
      localStorage.setItem(authStorageKey, JSON.stringify(response.data))
      setAuthSession(response.data)
    } catch (error) {
      setStatus(error.response?.data?.error || 'Could not connect to the retailer account service')
    }
  }

  function signOut() {
    localStorage.removeItem(authStorageKey)
    setAuthSession(null)
    setView('upload')
  }

  async function uploadCsv(event) {
    const file = event.target.files?.[0]
    if (!file) return
    setFileName(file.name)
    setStatus('Checking CSV...')
    try {
      await file.text()

      const form = new FormData()
      form.append('file', file)
      const response = await api.post('/sales/upload', form)
      setStatus(`${response.data.imported} sales rows imported${response.data.rejected ? `; ${response.data.rejected} invalid rows skipped` : ''}`)
    } catch (error) {
      setStatus(error.response?.data?.details
        ? `${error.response.data.error}: ${error.response.data.details}`
        : error.response?.data?.error || 'CSV upload failed. Check the API connection and try again.')
    } finally {
      event.target.value = ''
    }
  }

  async function generateForecast() {
    setStatus('Generating forecast...')
    try {
      const response = await api.post('/forecasts/generate', { horizonDays, location: authSession.user.location || 'Bhopal, IN' })
      setAlerts(response.data.alerts || [])
      setWeatherChip(response.data.weather_chip || 'Clear')
      setFestivalChip(response.data.festival_chip || null)
      setForecasts((response.data.predictions || []).map((item) => ({
        itemId: item.item_id,
        itemName: item.item_name || item.item_id,
        categoryTier: item.category_tier || 'FMCG',
        demand: item.predicted_horizon_demand ?? item.predicted_7d_demand,
        stock: item.item_id === sale.itemId ? Number(sale.currentStock) || 0 : 0,
        trend: item.cold_start_fallback ? 'New item' : 'Forecast',
        dailyForecast: item.daily_forecast,
        weeklyForecast: item.weekly_forecast,
      })))
      setStatus('Forecast generated')
      setView('forecast')
    } catch (error) {
      setStatus(error.response?.data?.details
        ? `${error.response.data.error}: ${error.response.data.details}`
        : error.response?.data?.error || 'Forecast generation failed. Check the API connection and sales data.')
      setView('upload')
    }
  }

  async function saveSale(event) {
    event.preventDefault()
    setSavingSale(true)
    setStatus('Saving sales entry...')
    try {
      await api.post('/sales/manual', {
        ...sale,
        unitsSold: Number(sale.unitsSold),
        currentStock: Number(sale.currentStock),
      })
      setStatus('Sales entry saved')
    } catch {
      const savedSale = { ...sale, unitsSold: Number(sale.unitsSold), currentStock: Number(sale.currentStock) }
      const nextStore = { ...localStore, sales: [...localStore.sales, savedSale] }
      writeLocalStore(nextStore)
      setLocalStore(nextStore)
      setStatus('Saved in this browser. Connect the API and database to sync it.')
    } finally {
      setSavingSale(false)
    }
  }

  async function registerCustomer(event) {
    event.preventDefault()
    if (!customer.email.trim() && !customer.phone.trim()) {
      setStatus('Enter an email address or phone number for the customer')
      return
    }
    setSavingCustomer(true)
    setStatus('Registering customer...')
    try {
      await api.post('/customers/register', {
        ...customer,
        followedItemIds: [customer.itemId],
      })
      setStatus('Customer preferences saved')
      setCustomer({ name: '', email: '', phone: '', itemId: 'ITM01', optedInEmail: false })
    } catch {
      const nextStore = { ...localStore, customers: [...localStore.customers, { ...customer, followedItemIds: [customer.itemId] }] }
      writeLocalStore(nextStore)
      setLocalStore(nextStore)
      setStatus('Preferences saved in this browser. Email delivery requires the API and SMTP configuration.')
    } finally {
      setSavingCustomer(false)
    }
  }

  async function publishDiscount(event) {
    event.preventDefault()
    setSendingOffer(true)
    setStatus('Publishing discount...')
    try {
      const response = await api.post(`/discounts/products/${offer.itemId}`, {
        discountPercent: Number(offer.discountPercent),
        endsAt: offer.endsAt,
      })
      const emailCount = response.data.notifications?.email?.notified || 0
      const pushCount = response.data.notifications?.push?.notified || 0
      setStatus(`${offer.discountPercent}% offer published. Email: ${emailCount}; push: ${pushCount}.`)
    } catch {
      const nextStore = { ...localStore, offers: [...localStore.offers, { ...offer, discountPercent: Number(offer.discountPercent), createdAt: new Date().toISOString() }] }
      writeLocalStore(nextStore)
      setLocalStore(nextStore)
      setStatus('Offer saved in this browser. Customer emails are not sent in local demo mode.')
    } finally {
      setSendingOffer(false)
    }
  }

  const categoryLabels = {
    All: 'All',
    Perishables: 'Perishables',
    FMCG: 'FMCG',
    Staples: 'Staples',
    Household: 'Household',
  }
  const filteredForecasts = forecasts.filter((forecast) =>
    categoryFilter === 'All' || forecast.categoryTier === categoryFilter
  )
  const dailyTotals = Array.from({ length: horizonDays }, (_, day) => filteredForecasts.reduce(
    (total, forecast) => total + Number(forecast.dailyForecast?.[day] ?? forecast.demand / horizonDays),
    0,
  ))
  const chartBuckets = horizonDays === 30
    ? [1, 2, 3, 4].map((week) => filteredForecasts.reduce(
        (total, forecast) => total + Number(forecast.weeklyForecast?.[`W${week}`]
          ?? forecast.dailyForecast?.slice((week - 1) * 7, week * 7).reduce((sum, value) => sum + Number(value), 0)
          ?? 0),
        0,
      ))
    : dailyTotals
  const chartLabels = horizonDays === 30
    ? ['W1', 'W2', 'W3', 'W4']
    : chartBuckets.map((_, index) => `D${index + 1}`)
  const maxDailyTotal = Math.max(...chartBuckets, 1)
  const alertCounts = ['RED', 'YELLOW', 'GREEN'].map((severity) => ({
    severity,
    count: alerts.filter((alert) => alert.severity === severity).length,
  }))

  if (customerPortal) {
    const parameters = new URLSearchParams(window.location.search)
    return (
      <div className="app-shell auth-shell">
        <header className="topbar"><div><p className="eyebrow">KiranaAI offers</p><h1>Product alerts</h1></div></header>
        <main className="content">
          <section className="auth-panel">
            <p className="eyebrow">Product {parameters.get('itemId') || ''}</p>
            <h2>Get notified when it’s on offer</h2>
            <form className="quick-form" onSubmit={subscribeCustomer}>
              <label>Your name<input autoComplete="name" value={customerSignup.name} onChange={(event) => setCustomerSignup({ ...customerSignup, name: event.target.value })} /></label>
              <label>Email address<input type="email" value={customerSignup.email} onChange={(event) => setCustomerSignup({ ...customerSignup, email: event.target.value })} /></label>
              <label className="checkbox-label"><input type="checkbox" checked={customerSignup.optedInEmail} onChange={(event) => setCustomerSignup({ ...customerSignup, optedInEmail: event.target.checked })} />I agree to receive discount emails</label>
              <button className="primary-button" type="submit" disabled={subscribingCustomer}>{subscribingCustomer ? 'Subscribing...' : 'Enable product alerts'}</button>
            </form>
            {status && <p className="status-message" role="status">{status}</p>}
          </section>
        </main>
      </div>
    )
  }

  if (!authSession?.token) {
    return (
      <div className="app-shell auth-shell">
        <header className="topbar"><div><p className="eyebrow">Retail workspace</p><h1>KiranaAI</h1></div></header>
        <main className="content">
          <section className="auth-panel">
            <p className="eyebrow">{authMode === 'register' ? 'Create store account' : 'Retailer sign in'}</p>
            <h2>{authMode === 'register' ? 'Set up your store' : 'Welcome back'}</h2>
            <form className="quick-form" onSubmit={submitAuth}>
              {authMode === 'register' && <>
                <label>Your name<input required autoComplete="name" value={authForm.name} onChange={(event) => setAuthForm({ ...authForm, name: event.target.value })} /></label>
                <label>Store name<input required autoComplete="organization" value={authForm.storeName} onChange={(event) => setAuthForm({ ...authForm, storeName: event.target.value })} /></label>
                <label>Location<input required value={authForm.location} onChange={(event) => setAuthForm({ ...authForm, location: event.target.value })} /></label>
              </>}
              <label>Email<input required type="email" autoComplete="email" value={authForm.email} onChange={(event) => setAuthForm({ ...authForm, email: event.target.value })} /></label>
              <label>Password<input required type="password" autoComplete={authMode === 'register' ? 'new-password' : 'current-password'} minLength={authMode === 'register' ? 12 : undefined} value={authForm.password} onChange={(event) => setAuthForm({ ...authForm, password: event.target.value })} /></label>
              <button className="primary-button" type="submit">{authMode === 'register' ? 'Create account' : 'Sign in'}</button>
            </form>
            <button className="text-button" onClick={() => { setStatus(''); setAuthMode(authMode === 'register' ? 'login' : 'register') }}>
              {authMode === 'register' ? 'Already have an account? Sign in' : 'New retailer? Create an account'}
            </button>
            {status && <p className="status-message" role="status">{status}</p>}
          </section>
        </main>
      </div>
    )
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">{authSession.user?.storeName || 'Retail store'}</p>
          <h1>KiranaAI</h1>
        </div>
        <button className="icon-button" aria-label="Sign out" title="Sign out" onClick={signOut}><LogOut size={20} /></button>
      </header>

      <main className="content">
        {view === 'upload' && (
          <section>
            <div className="section-heading">
              <div>
                <p className="eyebrow">Weekly sales</p>
                <h2>Upload or log sales</h2>
              </div>
              <div className="horizon-control" aria-label="Forecast horizon">
                {[7, 14, 30].map((days) => (
                  <button type="button" className={horizonDays === days ? 'active' : ''} onClick={() => setHorizonDays(days)} key={days}>{days}d</button>
                ))}
              </div>
            </div>

            <button className="upload-zone" onClick={() => fileRef.current?.click()}>
              <Upload size={28} />
              <strong>{fileName || 'Upload sales CSV'}</strong>
              <span>Tap to choose a file</span>
            </button>
            <input ref={fileRef} className="hidden-input" type="file" accept=".csv,text/csv" onChange={uploadCsv} />

            <div className="divider"><span>or enter today</span></div>
            <form className="quick-form" onSubmit={saveSale}>
              <label>Product name<input required value={sale.itemName} onChange={(event) => setSale({ ...sale, itemName: event.target.value })} /></label>
              <div className="form-grid">
                <label>Item ID<input required value={sale.itemId} onChange={(event) => setSale({ ...sale, itemId: event.target.value })} /></label>
                <label>Category<input required value={sale.category} onChange={(event) => setSale({ ...sale, category: event.target.value })} /></label>
              </div>
              <div className="form-grid">
                <label>Date<input required type="date" value={sale.date} onChange={(event) => setSale({ ...sale, date: event.target.value })} /></label>
                <label>Units sold<input required type="number" min="0" value={sale.unitsSold} onChange={(event) => setSale({ ...sale, unitsSold: event.target.value })} /></label>
              </div>
              <div className="form-grid">
                <label>Current stock<input required type="number" min="0" value={sale.currentStock} onChange={(event) => setSale({ ...sale, currentStock: event.target.value })} /></label>
                <label className="checkbox-label"><input type="checkbox" checked={sale.isPerishable} onChange={(event) => setSale({ ...sale, isPerishable: event.target.checked })} />Perishable</label>
              </div>
              <button className="primary-button" type="submit" disabled={savingSale}>{savingSale ? 'Saving...' : 'Save sales entry'}</button>
              <button className="secondary-button" type="button" onClick={generateForecast}>Generate {horizonDays}-day forecast</button>
            </form>
          </section>
        )}

        {view === 'forecast' && (
          <section>
            <div className="section-heading">
              <div><p className="eyebrow">{horizonDays}-day outlook</p><h2>Demand forecast</h2></div>
              <div className="context-chips">
                <span className="weather-tag"><CloudRain size={16} /> {weatherChip}</span>
                {festivalChip && <span className="festival-tag">{festivalChip}</span>}
              </div>
            </div>
            <div className="category-filter" aria-label="Category filter">
              {Object.keys(categoryLabels).map((category) => (
                <button type="button" className={categoryFilter === category ? 'active' : ''} onClick={() => setCategoryFilter(category)} key={category}>{category}</button>
              ))}
            </div>
            <div className="forecast-list">
              {filteredForecasts.map((forecast) => (
                <article className="forecast-row" key={forecast.itemName}>
                  <div className="product-mark"><PackagePlus size={20} /></div>
                  <div className="forecast-main">
                    <strong>{forecast.itemName}</strong>
                    <span>{forecast.stock ? `${forecast.stock} in stock` : forecast.trend}</span>
                  </div>
                  <div className="forecast-value"><strong>{forecast.demand}</strong><span>units</span></div>
                </article>
              ))}
            </div>
            <article className="demand-chart" aria-label="Seven-day total demand chart">
              <div className="chart-heading"><strong>Expected store demand</strong><span>Next {horizonDays} days</span></div>
              <div className="chart-bars" style={{ gridTemplateColumns: `repeat(${chartBuckets.length}, minmax(0, 1fr))` }}>
                {chartBuckets.map((value, index) => (
                  <div className="chart-column" key={index}>
                    <span className="chart-value">{Math.round(value)}</span>
                    <div className="chart-track"><div className="chart-bar" style={{ height: `${Math.max(8, (value / maxDailyTotal) * 100)}%` }} /></div>
                    <span className="chart-day">{chartLabels[index]}</span>
                  </div>
                ))}
              </div>
            </article>
            <div className="alert-summary" aria-label="Alert severity summary">
              {alertCounts.map(({ severity, count }) => (
                <div className={`alert-summary-item ${severity.toLowerCase()}`} key={severity}>
                  <span className="summary-light" />
                  <strong>{severity}</strong>
                  <span>{count}</span>
                </div>
              ))}
            </div>
            <button className="secondary-button" onClick={generateForecast}>Refresh {horizonDays}-day forecast</button>
          </section>
        )}

        {view === 'alerts' && (
          <section>
            <div className="section-heading"><div><p className="eyebrow">Action list</p><h2>Restock alerts</h2></div></div>
            <div className="alert-list">
              {alerts.map((alert) => (
                <article className={`alert-card ${alert.severity.toLowerCase()}`} key={alert.itemName}>
                  <div className="alert-icon">
                    {alert.severity === 'RED' ? <AlertTriangle size={20} /> : alert.severity === 'YELLOW' ? <CloudRain size={20} /> : <CheckCircle2 size={20} />}
                  </div>
                  <div className="alert-copy">
                    <span className="severity">{alert.severity}</span>
                    <strong>{alert.itemName}</strong>
                    <p>{alert.reason || alert.message}</p>
                  </div>
                  {alert.severity === 'YELLOW' && <button className="discount-button" onClick={() => {
                    setOffer({ ...offer, itemId: alert.itemId || 'ITM01', discountPercent: alert.recommendedDiscountPct || 15 })
                    setView('customers')
                  }}>Create Discount Offer</button>}
                  {alert.severity === 'RED' && <span className="quantity">
                    <strong>Order {alert.recommendedOrderQty || alert.orderQuantity} units</strong>
                    <small>ROP {alert.rop}</small>
                  </span>}
                </article>
              ))}
            </div>
          </section>
        )}

        {view === 'customers' && (
          <section>
            <div className="section-heading"><div><p className="eyebrow">Customer list</p><h2>Regular customers</h2></div></div>
            <form className="quick-form customer-form" onSubmit={registerCustomer}>
              <label>Customer name<input required value={customer.name} onChange={(event) => setCustomer({ ...customer, name: event.target.value })} /></label>
              <label>Email address<input type="email" required={customer.optedInEmail} value={customer.email} onChange={(event) => setCustomer({ ...customer, email: event.target.value })} /></label>
              <label>Phone number<input type="tel" value={customer.phone} onChange={(event) => setCustomer({ ...customer, phone: event.target.value })} /></label>
              <label>Regularly buys item ID<input required value={customer.itemId} onChange={(event) => setCustomer({ ...customer, itemId: event.target.value })} /></label>
              <label className="checkbox-label"><input type="checkbox" checked={customer.optedInEmail} onChange={(event) => setCustomer({ ...customer, optedInEmail: event.target.checked })} />I agree to receive discount emails</label>
              <button className="primary-button" type="submit" disabled={savingCustomer}>{savingCustomer ? 'Saving...' : 'Save customer preferences'}</button>
            </form>

            <div className="divider"><span>create a product offer</span></div>
            <form className="quick-form" onSubmit={publishDiscount}>
              <label>Product ID<input required value={offer.itemId} onChange={(event) => setOffer({ ...offer, itemId: event.target.value })} /></label>
              <div className="form-grid">
                <label>Discount (%)<input type="number" min="1" max="100" required value={offer.discountPercent} onChange={(event) => setOffer({ ...offer, discountPercent: event.target.value })} /></label>
                <label>Offer ends<input type="date" required value={offer.endsAt} onChange={(event) => setOffer({ ...offer, endsAt: event.target.value })} /></label>
              </div>
              <button className="primary-button" type="submit" disabled={sendingOffer}>{sendingOffer ? 'Publishing...' : 'Publish offer and notify'}</button>
            </form>
            <p className="customer-link-label">Customer opt-in link</p>
            <a className="customer-link" href={`/subscribe?storeId=${encodeURIComponent(authSession.user.id)}&itemId=${encodeURIComponent(offer.itemId)}`} target="_blank" rel="noreferrer">
              {`${window.location.origin}/subscribe?storeId=${authSession.user.id}&itemId=${offer.itemId}`}
            </a>
          </section>
        )}

        {status && <p className="status-message" role="status">{status}</p>}
      </main>

      <nav className="bottom-nav" aria-label="Primary">
        <button className={view === 'upload' ? 'active' : ''} onClick={() => setView('upload')}><Upload size={20} /><span>Log</span></button>
        <button className={view === 'forecast' ? 'active' : ''} onClick={() => setView('forecast')}><BarChart3 size={20} /><span>Forecast</span></button>
        <button className={view === 'alerts' ? 'active' : ''} onClick={() => setView('alerts')}><AlertTriangle size={20} /><span>Alerts</span></button>
        <button className={view === 'customers' ? 'active' : ''} onClick={() => setView('customers')}><Bell size={20} /><span>Offers</span></button>
      </nav>
    </div>
  )
}

createRoot(document.getElementById('root')).render(<StrictMode><App /></StrictMode>)
