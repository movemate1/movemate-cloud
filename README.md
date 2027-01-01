# SpendWise – Smart Subscription & Spending Tracker

SpendWise is a web application that helps users track their expenses, identify recurring payments, and understand their spending habits through interactive dashboards and analytics.

## Features

- **User Authentication:** Secure registration and login using JWT authentication.
- **CSV Upload:** Import bank transactions using CSV files.
- **Transaction Validation:** Validate uploaded data and report invalid rows.
- **Automatic Categorization:** Categorize transactions based on merchant names.
- **Subscription Detection:** Identify likely recurring payments.
- **Price Increase Alerts:** Highlight detected increases in recurring payment amounts.
- **Spending Analysis:** View income, expenses, merchant summaries, and transaction history.
- **Monthly Trends:** Visualize monthly income and spending.
- **Multi-user Support:** Keep each user's transactions separate.
- **Responsive Design:** Access the application on desktop and mobile devices.

## Technology Stack

**Frontend**
- React
- Vite
- React Router
- CSS

**Backend**
- Node.js
- Express.js
- PostgreSQL
- JWT Authentication
- Multer
- csv-parse
- bcryptjs

**Database**
- PostgreSQL
- Docker

## Project Structure

```text
MoveMate-Cloud/
├── backend/
│   ├── authMiddleware.js
│   ├── authRoutes.js
│   ├── categoryDetector.js
│   ├── db.js
│   ├── server.js
│   └── subscriptionDetector.js
├── database/
│   └── schema.sql
├── frontend/
│   ├── public/
│   │   └── sample-transactions.csv
│   └── src/
│       ├── components/
│       ├── pages/
│       ├── App.jsx
│       └── main.jsx
├── docker-compose.yml
└── README.md
```

## Getting Started

### Prerequisites

- Node.js and npm
- Docker Desktop
- Git

### 1. Clone the repository

```bash
git clone https://github.com/movemate1/movemate-cloud.git
cd movemate-cloud
```

### 2. Configure environment variables

Create `backend/.env` using the following template:

```env
DB_USER=your_database_user
DB_HOST=localhost
DB_NAME=your_database_name
DB_PASSWORD=your_database_password
DB_PORT=5433
JWT_SECRET=your_secure_random_secret
PORT=5000
```

Use values matching your local PostgreSQL configuration. Never commit your actual `.env` file.

### 3. Install backend dependencies

```bash
cd backend
npm install
```

### 4. Install frontend dependencies

Open another terminal:

```bash
cd frontend
npm install
```

### 5. Start the database

From the project root, run:

```bash
docker compose up -d
```

### 6. Start the backend

From the backend directory:

```bash
node server.js
```

### 7. Start the frontend

From the frontend directory:

```bash
npm run dev
```

Open the local URL printed by Vite in your browser.

## Sample Data

A sample transaction CSV is available at:

`frontend/public/sample-transactions.csv`

Use it to test the CSV upload and transaction analysis features.

## Security

- Passwords are hashed before storage.
- Protected API endpoints use JWT authentication.
- User transaction data is isolated by authenticated user.
- Environment secrets and uploaded bank statements should not be committed.

## Future Improvements

- More advanced spending insights.
- Improved recurring payment detection.
- Additional transaction categories.
- Exportable financial reports.
- Automated testing and deployment.

## Disclaimer

SpendWise provides transaction analysis and spending insights for informational purposes. A detected recurring payment does not necessarily mean a subscription is unused. Users should review payments before making cancellation decisions.

## Author

Developed as a full-stack portfolio project.
