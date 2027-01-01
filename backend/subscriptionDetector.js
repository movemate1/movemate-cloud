
const pool = require("./db");

async function detectSubscriptions(userId) {
  const result = await pool.query(
    `SELECT
        LOWER(TRIM(merchant_normalized)) AS merchant,
        amount,
        transaction_date
     FROM transactions
     WHERE user_id = $1
       AND LOWER(TRIM(transaction_type)) = 'debit'
       AND merchant_normalized IS NOT NULL
     ORDER BY LOWER(TRIM(merchant_normalized)), transaction_date`,
    [userId]
  );

  const groups = {};

  for (const transaction of result.rows) {
    const merchant = transaction.merchant;

    if (!groups[merchant]) groups[merchant] = [];

    groups[merchant].push({
      ...transaction,
      amount: Number(transaction.amount)
    });
  }

  const detected = [];

  for (const merchant of Object.keys(groups)) {
    const payments = groups[merchant];

    if (payments.length < 2) continue;

    const intervals = [];

    for (let i = 1; i < payments.length; i++) {
      const previous = new Date(payments[i - 1].transaction_date);
      const current = new Date(payments[i].transaction_date);

      const days = Math.round(
        (current - previous) / (1000 * 60 * 60 * 24)
      );

      intervals.push(days);
    }

    const monthlyIntervals = intervals.filter(
      days => days >= 25 && days <= 35
    );

    const quarterlyIntervals = intervals.filter(
      days => days >= 85 && days <= 95
    );

    let billingCycle = null;
    let matchingIntervals = [];

    if (monthlyIntervals.length >= 1) {
      billingCycle = "monthly";
      matchingIntervals = monthlyIntervals;
    } else if (quarterlyIntervals.length >= 1) {
      billingCycle = "quarterly";
      matchingIntervals = quarterlyIntervals;
    }

    if (!billingCycle) continue;

    // Compare the latest payment with historical payments.
    const historicalAmounts = payments
      .slice(0, -1)
      .map(payment => payment.amount);

    const previousAmount =
      historicalAmounts.reduce((sum, amount) => sum + amount, 0) /
      historicalAmounts.length;

    const latestAmount = payments[payments.length - 1].amount;

    const increasePercent =
      previousAmount > 0
        ? ((latestAmount - previousAmount) / previousAmount) * 100
        : 0;

    const priceIncreased = increasePercent > 5;

    // Calculate confidence using historical consistency.
    const historicalVariation =
      previousAmount > 0
        ? (Math.max(...historicalAmounts) -
            Math.min(...historicalAmounts)) / previousAmount
        : 0;

    const intervalConsistency =
      matchingIntervals.length / intervals.length;

    let confidence = 60;

    if (payments.length >= 3) confidence += 15;
    if (payments.length >= 4) confidence += 5;
    if (intervalConsistency >= 0.8) confidence += 10;
    if (historicalVariation <= 0.05) confidence += 10;

    detected.push({
      merchant,
      amount: latestAmount,
      billing_cycle: billingCycle,
      confidence: Math.min(confidence, 100),

      previous_amount: Number(previousAmount.toFixed(2)),
      price_increased: priceIncreased,
      increase_amount: Number(
        (latestAmount - previousAmount).toFixed(2)
      ),
      increase_percent: Number(increasePercent.toFixed(2))
    });
  }

  return detected;
}

module.exports = detectSubscriptions;
