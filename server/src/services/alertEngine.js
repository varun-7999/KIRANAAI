export function inferCategoryTier(category = '', itemName = '', isPerishable = false) {
  const text = `${category} ${itemName}`.toLowerCase()
  if (isPerishable) return 'Perishables'
  if (/atta|rice|dal|oil|sugar|salt|spice|flour|wheat/.test(text)) return 'Staples'
  if (/soap|detergent|toothpaste|shampoo|clean|personal care/.test(text)) return 'Household'
  return 'FMCG'
}

export function buildAlert({
  predictedDemand,
  currentStock,
  isPerishable,
  itemName,
  category = '',
  leadTimeDays,
  dailyDemandStd = 0,
  averageDailyDemand,
  monthlyDemand,
  rainRisk = false,
  contextReasons = [],
  categoryTier,
}) {
  const tier = categoryTier || inferCategoryTier(category, itemName, isPerishable)
  const averageDemand = Number.isFinite(averageDailyDemand)
    ? averageDailyDemand
    : predictedDemand / 7
  const leadTime = leadTimeDays ?? (isPerishable ? 1 : tier === 'FMCG' ? 3 : 5)
  const safetyStock = 1.28 * Number(dailyDemandStd || 0) * Math.sqrt(leadTime)
  const reorderPoint = averageDemand * leadTime + safetyStock
  const horizonDemand = Math.max(0, Number(predictedDemand) || 0)
  const contextReason = contextReasons.length ? ` ${contextReasons.join('; ')}` : ''

  if (currentStock < reorderPoint || currentStock < horizonDemand) {
    const target = Math.max(horizonDemand, reorderPoint)
    const orderQuantity = Math.ceil(Math.max(0, target - currentStock))
    return {
      severity: 'RED',
      title: 'Restock now',
      itemName,
      categoryTier: tier,
      orderQuantity,
      recommendedOrderQty: orderQuantity,
      rop: Math.ceil(reorderPoint),
      leadTimeDays: leadTime,
      reason: `Order ${orderQuantity} units of ${itemName}.${contextReason || ` Forecast demand or reorder point exceeds current stock.`}`.trim(),
      message: `Order ${orderQuantity} units of ${itemName}.${contextReason || ` Forecast demand or reorder point exceeds current stock.`}`.trim(),
    }
  }

  if (isPerishable) {
    const yellowThreshold = rainRisk ? 1.05 : 1.20
    if (currentStock > yellowThreshold * horizonDemand) {
      const excessRatio = currentStock / Math.max(horizonDemand, 1)
      const recommendedDiscountPct = excessRatio >= 1.8 ? 25 : excessRatio >= 1.5 ? 20 : excessRatio >= 1.3 ? 15 : 10
      return {
        severity: 'YELLOW',
        title: 'Perishable risk',
        itemName,
        categoryTier: tier,
        orderQuantity: 0,
        recommendedDiscountPct,
        yellowThreshold,
        reason: `${itemName} may exceed projected demand;${rainRisk ? ' rain risk triggers early clearance' : ' limited shelf life'}.${contextReason}`.trim(),
        message: `${itemName} may expire before it sells. Suggested clearance discount: ${recommendedDiscountPct}%.`,
      }
    }
  } else if (Number(monthlyDemand || 0) > 0 && currentStock > 1.6 * monthlyDemand) {
    return {
      severity: 'YELLOW',
      title: 'Overstock promo',
      itemName,
      categoryTier: tier,
      orderQuantity: 0,
      recommendedDiscountPct: 15,
      reason: `${itemName} has excess stock above 1.6x 30-day demand. Use an overstock promotion, not an expiry alert.${contextReason}`.trim(),
      message: `${itemName} is a slow-moving or overstocked non-perishable. Consider a 15% promotion.`,
    }
  }

  return {
    severity: 'GREEN',
    title: 'Stock is optimal',
    itemName,
    categoryTier: tier,
    orderQuantity: 0,
    rop: Math.ceil(reorderPoint),
    reason: `Stock for ${itemName} is within healthy demand and reorder bounds.${contextReason}`.trim(),
    message: `Stock for ${itemName} is aligned with forecast demand.`,
  }
}
