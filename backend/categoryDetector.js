
function categorizeTransaction(merchant, transactionType = "debit") {
  const name = String(merchant || "").toLowerCase().trim();
  const type = String(transactionType || "").toLowerCase().trim();

  if (type === "credit") return "Income";

  const rules = [
    {
      category: "Food & Dining",
      keywords: [
        "restaurant", "cafe", "coffee", "pizza", "burger",
        "mcdonald", "starbucks", "kfc", "subway", "zomato",
        "swiggy", "talabat", "food", "grocery", "supermarket",
        "carrefour", "lulu"
      ]
    },
    {
      category: "Transport",
      keywords: [
        "uber", "ola", "careem", "taxi", "metro",
        "fuel", "petrol", "shell", "parking", "bus",
        "transport", "rta"
      ]
    },
    {
      category: "Shopping",
      keywords: [
        "amazon", "flipkart", "noon", "mall", "store",
        "walmart", "target", "clothing", "fashion"
      ]
    },
    {
      category: "Bills & Utilities",
      keywords: [
        "electricity", "water", "utility", "internet",
        "broadband", "telecom", "du", "etisalat",
        "mobile", "recharge"
      ]
    },
    {
      category: "Entertainment",
      keywords: [
        "netflix", "spotify", "youtube", "disney",
        "cinema", "movie", "gaming", "steam"
      ]
    },
    {
      category: "Health",
      keywords: [
        "hospital", "clinic", "pharmacy", "medical",
        "doctor", "health", "dental", "gym", "fitness"
      ]
    },
    {
      category: "Education",
      keywords: [
        "school", "university", "college", "course",
        "tuition", "udemy", "coursera"
      ]
    },
    {
      category: "Travel",
      keywords: [
        "airlines", "airways", "flight", "hotel",
        "booking.com", "airbnb", "emirates"
      ]
    }
  ];

  for (const rule of rules) {
    if (rule.keywords.some(keyword => name.includes(keyword))) {
      return rule.category;
    }
  }

  return "Other";
}

module.exports = categorizeTransaction;

