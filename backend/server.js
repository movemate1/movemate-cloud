
const cors = require("cors");
const express = require("express");
const pool = require("./db");
const multer = require("multer");
const fs = require("fs");
const path = require("path");
const { parse } = require("csv-parse/sync");

const detectSubscriptions = require("./subscriptionDetector");
const categorizeTransaction = require("./categoryDetector");
const authRoutes = require("./authRoutes");
const authenticateToken = require("./authMiddleware");

const app = express();

app.use(cors());
app.use(express.json());

// Authentication routes
app.use("/api/auth", authRoutes);

// Create uploads directory
const uploadDirectory = path.join(__dirname, "uploads");
fs.mkdirSync(uploadDirectory, { recursive: true });

// Multer configuration
const storage = multer.diskStorage({
  destination: (req, file, cb) => {
    cb(null, uploadDirectory);
  },
  filename: (req, file, cb) => {
    cb(null, `${Date.now()}-${path.basename(file.originalname)}`);
  }
});

const upload = multer({
  storage,
  fileFilter: (req, file, cb) => {
    if (path.extname(file.originalname).toLowerCase() !== ".csv") {
      return cb(new Error("Only CSV files are allowed"));
    }
    cb(null, true);
  },
  limits: {
    fileSize: 5 * 1024 * 1024
  }
});

// --------------------------------------------------
// PUBLIC ROUTES
// --------------------------------------------------

app.get("/", (req, res) => {
  res.json({
    message: "Welcome to SpendWise API!"
  });
});

app.get("/api/status", (req, res) => {
  res.json({
    project: "SpendWise",
    status: "Running",
    message: "Backend is working successfully"
  });
});

app.get("/api/db-test", async (req, res) => {
  try {
    const result = await pool.query(
      "SELECT current_database() AS database"
    );

    res.json({
      message: "Database connection successful!",
      database: result.rows[0].database
    });
  } catch (error) {
    console.error(error.message);
    res.status(500).json({
      message: "Database connection failed"
    });
  }
});

// --------------------------------------------------
// UPLOAD CSV - AUTHENTICATED + AUTO CATEGORIZATION
// --------------------------------------------------


app.post(
  "/api/upload",
  authenticateToken,
  upload.single("statement"),
  async (req, res) => {
    let client;
    let transactionStarted = false;
    let keepUploadedFile = false;

    try {
      if (!req.file) {
        return res.status(400).json({
          message: "Please upload a CSV file"
        });
      }

      const userId = req.user.id;
      const fileContent = fs.readFileSync(req.file.path, "utf8");

      let records;

      try {
        records = parse(fileContent, {
          columns: true,
          skip_empty_lines: true,
          trim: true,
          bom: true,
          relax_column_count: false
        });
      } catch (error) {
        return res.status(400).json({
          message: "Invalid CSV format",
          errors: [
            {
              row: null,
              issue: error.message
            }
          ]
        });
      }

      if (records.length === 0) {
        return res.status(400).json({
          message: "CSV file contains no transactions"
        });
      }

      const requiredColumns = ["merchant", "amount", "date"];
      const actualColumns = Object.keys(records[0] || {});

      const missingColumns = requiredColumns.filter(
        column => !actualColumns.includes(column)
      );

      if (missingColumns.length > 0) {
        return res.status(400).json({
          message: "CSV is missing required columns",
          missingColumns
        });
      }

      const validationErrors = [];

      const validRecords = records.map((row, index) => {
        const rowNumber = index + 2;

        const merchant = String(row.merchant || "").trim();
        const amountText = String(row.amount || "").trim();
        const amount = Number(amountText);
        const transactionDate = String(row.date || "").trim();
        const type = String(row.type || "debit")
          .trim()
          .toLowerCase();

        if (!merchant) {
          validationErrors.push({
            row: rowNumber,
            issue: "Merchant name is missing"
          });
        }

        if (
          !amountText ||
          !Number.isFinite(amount) ||
          amount <= 0
        ) {
          validationErrors.push({
            row: rowNumber,
            issue: "Amount must be a valid number greater than zero"
          });
        }

        if (
          !transactionDate ||
          Number.isNaN(new Date(transactionDate).getTime())
        ) {
          validationErrors.push({
            row: rowNumber,
            issue: "Transaction date is missing or invalid"
          });
        }

        if (!["debit", "credit"].includes(type)) {
          validationErrors.push({
            row: rowNumber,
            issue: "Transaction type must be debit or credit"
          });
        }

        return {
          merchant,
          amount,
          transactionDate,
          type
        };
      });

      if (validationErrors.length > 0) {
        return res.status(400).json({
          message: "CSV validation failed. Please correct the following rows.",
          errorCount: validationErrors.length,
          errors: validationErrors
        });
      }

      client = await pool.connect();

      await client.query("BEGIN");
      transactionStarted = true;

      const statementResult = await client.query(
        `INSERT INTO statements
         (user_id, file_name, file_path, status)
         VALUES ($1, $2, $3, $4)
         RETURNING id`,
        [
          userId,
          req.file.originalname,
          req.file.path,
          "processed"
        ]
      );

      const statementId = statementResult.rows[0].id;

      let savedCount = 0;
      const categoryCounts = {};

      for (const row of validRecords) {
        const category = categorizeTransaction(
          row.merchant,
          row.type
        );

        await client.query(
          `INSERT INTO transactions
           (user_id, statement_id, merchant_raw,
            merchant_normalized, amount, transaction_date,
            transaction_type, category)
           VALUES ($1, $2, $3, $4, $5, $6, $7, $8)`,
          [
            userId,
            statementId,
            row.merchant,
            row.merchant.toLowerCase(),
            row.amount,
            row.transactionDate,
            row.type,
            category
          ]
        );

        categoryCounts[category] =
          (categoryCounts[category] || 0) + 1;

        savedCount++;
      }

      await client.query("COMMIT");
      transactionStarted = false;
      keepUploadedFile = true;

      return res.status(201).json({
        message: "CSV uploaded and categorized successfully!",
        statementId,
        transactionsSaved: savedCount,
        categoryCounts
      });

    } catch (error) {
      if (client && transactionStarted) {
        await client.query("ROLLBACK");
        transactionStarted = false;
      }

      console.error("Upload error:", error.message);

      return res.status(500).json({
        message: "CSV upload failed",
        error: "An unexpected server error occurred"
      });

    } finally {
      if (client) {
        client.release();
      }

      if (
        req.file &&
        !keepUploadedFile &&
        fs.existsSync(req.file.path)
      ) {
        fs.unlinkSync(req.file.path);
      }
    }
  }
);


// --------------------------------------------------
// CURRENT USER - AUTHENTICATED
// --------------------------------------------------

app.get("/api/user", authenticateToken, async (req, res) => {
  try {
    const result = await pool.query(
      `SELECT id, name, email
       FROM users
       WHERE id = $1`,
      [req.user.id]
    );

    if (result.rows.length === 0) {
      return res.status(404).json({
        message: "User not found"
      });
    }

    res.json(result.rows[0]);

  } catch (error) {
    console.error(error.message);
    res.status(500).json({
      message: "Failed to fetch user"
    });
  }
});

// --------------------------------------------------
// DASHBOARD - AUTHENTICATED
// --------------------------------------------------

app.get("/api/dashboard", authenticateToken, async (req, res) => {
  try {
    const userId = req.user.id;

    const result = await pool.query(
      `SELECT
         COALESCE(SUM(amount), 0) AS monthly_spend,
         COUNT(*) AS subscription_count,
         COUNT(*) FILTER (
           WHERE review_status = 'pending'
         ) AS review_count
       FROM subscriptions
       WHERE user_id = $1
         AND billing_cycle = 'monthly'`,
      [userId]
    );

    const data = result.rows[0];
    const monthlySpend = Number(data.monthly_spend);

    res.json({
      monthlySpend,
      annualSpend: monthlySpend * 12,
      subscriptionCount: Number(data.subscription_count),
      reviewCount: Number(data.review_count)
    });

  } catch (error) {
    console.error(error.message);
    res.status(500).json({
      message: "Dashboard data failed"
    });
  }
});

// --------------------------------------------------
// SUBSCRIPTIONS - AUTHENTICATED
// --------------------------------------------------

app.get("/api/subscriptions", authenticateToken, async (req, res) => {
  try {
    const userId = req.user.id;

    const result = await pool.query(
      `SELECT
         merchant_name AS name,
         amount,
         billing_cycle,
         detection_confidence,
         status,
         review_status
       FROM subscriptions
       WHERE user_id = $1
       ORDER BY merchant_name`,
      [userId]
    );

    res.json(result.rows);

  } catch (error) {
    console.error(error.message);
    res.status(500).json({
      message: "Failed to fetch subscriptions"
    });
  }
});

// --------------------------------------------------
// SUBSCRIPTION PRICE INCREASE ALERTS
// --------------------------------------------------

app.get(
  "/api/subscriptions/price-alerts",
  authenticateToken,
  async (req, res) => {
    try {
      const userId = req.user.id;
      const detected = await detectSubscriptions(userId);

      const alerts = detected
        .filter((sub) => sub.price_increased)
        .map((sub) => ({
          merchant: sub.merchant,
          previousAmount: sub.previous_amount,
          currentAmount: sub.amount,
          increaseAmount: sub.increase_amount,
          increasePercent: sub.increase_percent,
          billingCycle: sub.billing_cycle
        }));

      res.json({
        count: alerts.length,
        alerts
      });

    } catch (error) {
      console.error("Price alert error:", error.message);
      res.status(500).json({
        message: "Failed to fetch subscription price alerts"
      });
    }
  }
);

// --------------------------------------------------
// DETECT SUBSCRIPTIONS - AUTHENTICATED
// --------------------------------------------------

app.get(
  "/api/detect-subscriptions",
  authenticateToken,
  async (req, res) => {
    try {
      const userId = req.user.id;
      const subscriptions = await detectSubscriptions(userId);

      for (const sub of subscriptions) {
        const existing = await pool.query(
          `SELECT id
           FROM subscriptions
           WHERE user_id = $1
             AND LOWER(merchant_name) = LOWER($2)`,
          [userId, sub.merchant]
        );

        if (existing.rows.length > 0) {
          await pool.query(
            `UPDATE subscriptions
             SET amount = $1,
                 billing_cycle = $2,
                 detection_confidence = $3,
                 status = 'detected'
             WHERE user_id = $4
               AND LOWER(merchant_name) = LOWER($5)`,
            [
              sub.amount,
              sub.billing_cycle,
              sub.confidence,
              userId,
              sub.merchant
            ]
          );

        } else {
          await pool.query(
            `INSERT INTO subscriptions
             (user_id, merchant_name, amount, billing_cycle,
              detection_confidence, status, review_status)
             VALUES ($1, $2, $3, $4, $5, 'detected', 'pending')`,
            [
              userId,
              sub.merchant,
              sub.amount,
              sub.billing_cycle,
              sub.confidence
            ]
          );
        }
      }

      res.json({
        message: "Subscriptions detected and saved!",
        count: subscriptions.length,
        subscriptions
      });

    } catch (error) {
      console.error(error.message);
      res.status(500).json({
        message: "Subscription detection failed"
      });
    }
  }
);

// --------------------------------------------------
// TRANSACTIONS - AUTHENTICATED
// --------------------------------------------------

app.get("/api/transactions", authenticateToken, async (req, res) => {
  try {
    const userId = req.user.id;

    const result = await pool.query(
      `SELECT
         id,
         merchant_raw,
         merchant_normalized,
         amount,
         currency,
         transaction_date,
         category,
         transaction_type
       FROM transactions
       WHERE user_id = $1
       ORDER BY transaction_date DESC`,
      [userId]
    );

    res.json(result.rows);

  } catch (error) {
    console.error(error.message);
    res.status(500).json({
      message: "Failed to fetch transactions"
    });
  }
});

// --------------------------------------------------
// REVIEW SUBSCRIPTION - AUTHENTICATED
// --------------------------------------------------

app.put(
  "/api/subscriptions/:name/review",
  authenticateToken,
  async (req, res) => {
    try {
      const userId = req.user.id;

      const result = await pool.query(
        `UPDATE subscriptions
         SET review_status = 'reviewed'
         WHERE user_id = $1
           AND LOWER(merchant_name) = LOWER($2)
         RETURNING *`,
        [userId, req.params.name]
      );

      if (result.rows.length === 0) {
        return res.status(404).json({
          message: "Subscription not found"
        });
      }

      res.json({
        message: "Subscription marked as reviewed!",
        subscription: result.rows[0]
      });

    } catch (error) {
      console.error(error.message);
      res.status(500).json({
        message: "Failed to update subscription"
      });
    }
  }
);

// --------------------------------------------------
// MONTHLY SPENDING TRENDS - AUTHENTICATED
// --------------------------------------------------

app.get(
  "/api/analytics/monthly-trends",
  authenticateToken,
  async (req, res) => {
    try {
      const userId = req.user.id;

      const result = await pool.query(
        `SELECT
           TO_CHAR(
             DATE_TRUNC('month', transaction_date),
             'YYYY-MM'
           ) AS month,

           COALESCE(
             SUM(amount) FILTER (
               WHERE LOWER(transaction_type) = 'debit'
             ), 0
           ) AS spending,

           COALESCE(
             SUM(amount) FILTER (
               WHERE LOWER(transaction_type) = 'credit'
             ), 0
           ) AS income,

           COUNT(*) AS transaction_count

         FROM transactions
         WHERE user_id = $1

         GROUP BY DATE_TRUNC('month', transaction_date)
         ORDER BY DATE_TRUNC('month', transaction_date)`,
        [userId]
      );

      res.json(
        result.rows.map((row) => ({
          month: row.month,
          spending: Number(row.spending),
          income: Number(row.income),
          transactionCount: Number(row.transaction_count)
        }))
      );

    } catch (error) {
      console.error("Monthly analytics error:", error.message);
      res.status(500).json({
        message: "Failed to fetch monthly spending trends"
      });
    }
  }
);

app.put(
  "/api/transactions/recategorize",
  authenticateToken,
  async (req, res) => {
    try {
      const userId = req.user.id;

      const result = await pool.query(
        `SELECT id, merchant_raw, transaction_type
         FROM transactions
         WHERE user_id = $1
           AND (
             category IS NULL
             OR TRIM(category) = ''
             OR LOWER(category) = 'uncategorized'
           )`,
        [userId]
      );

      let updatedCount = 0;

      for (const transaction of result.rows) {
        const category = categorizeTransaction(
          transaction.merchant_raw,
          transaction.transaction_type
        );

        await pool.query(
          `UPDATE transactions
           SET category = $1
           WHERE id = $2 AND user_id = $3`,
          [category, transaction.id, userId]
        );

        updatedCount++;
      }

      res.json({
        message: "Transactions recategorized successfully",
        updatedCount
      });
    } catch (error) {
      console.error("Recategorization error:", error.message);

      res.status(500).json({
        message: "Failed to recategorize transactions"
      });
    }
  }
);


// --------------------------------------------------
// SERVER
// --------------------------------------------------

app.listen(5000, () => {
  console.log("SpendWise server is running on port 5000");
});

