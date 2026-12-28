const DAY_MS = 24 * 60 * 60 * 1000

export function buildForecastItems(records) {
  const itemsById = new Map()

  for (const record of records) {
    const itemId = record.itemId
    if (!itemsById.has(itemId)) {
      itemsById.set(itemId, {
        item_id: itemId,
        category: record.category,
        current_stock: record.currentStock,
        is_perishable: record.isPerishable,
        item_name: record.itemName,
        salesByDate: new Map(),
        stockByDate: new Map(),
        zeroTypeByDate: new Map(),
        firstDay: null,
        lastDay: null,
      })
    }

    const item = itemsById.get(itemId)
    const date = new Date(record.date).toISOString().slice(0, 10)
    const dayTimestamp = Date.parse(`${date}T00:00:00.000Z`)
    item.salesByDate.set(date, Number(record.unitsSold) || 0)
    item.stockByDate.set(date, Number(record.currentStock) || 0)
    item.zeroTypeByDate.set(date, record.zeroType)
    if (item.firstDay === null || dayTimestamp < item.firstDay) item.firstDay = dayTimestamp
    if (item.lastDay === null || dayTimestamp >= item.lastDay) {
      item.lastDay = dayTimestamp
      item.category = record.category
      item.current_stock = record.currentStock
      item.is_perishable = record.isPerishable
      item.item_name = record.itemName
    }
  }

  return [...itemsById.values()].map((item) => {
    const history = []
    for (let timestamp = item.firstDay; timestamp <= item.lastDay; timestamp += DAY_MS) {
      const date = new Date(timestamp).toISOString().slice(0, 10)
      if (!item.salesByDate.has(date)) {
        history.push({ date, units_sold: 0, zero_type: 'unlogged' })
      } else {
        const unitsSold = item.salesByDate.get(date)
        const stock = item.stockByDate.get(date)
        const zeroType = unitsSold === 0
          ? (stock === 0 ? 'stockout-censored' : (item.zeroTypeByDate.get(date) || 'genuine'))
          : undefined
        history.push(zeroType
          ? { date, units_sold: unitsSold, zero_type: zeroType }
          : { date, units_sold: unitsSold })
      }
    }

    return {
      item_id: item.item_id,
      item_name: item.item_name,
      category: item.category,
      current_stock: item.current_stock,
      is_perishable: item.is_perishable,
      history,
    }
  })
}
