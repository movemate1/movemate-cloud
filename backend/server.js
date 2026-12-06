const express = require("express");
const app = express();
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
app.get("/api/dashboard", (req, res) => {
    res.json({      
  "monthlySpend": 2438,
  "annualSpend": 29256,
  "subscriptionCount": 11

    });
});
app.get("/api/user", (req, res) => {
    res.json({
  "name": "SpendWise User",
  "email": "user@example.com",
  "plan": "Free"
});
});
app.get("/api/subscriptions", (req, res) => {
    res.json([
  {
    "name": "Netflix",
    "amount": 649
  },
  {
    "name": "Spotify",
    "amount": 119
  }
]);
});

app.listen(5000, () => {
    console.log("SpendWise server is running on port 5000");
});
