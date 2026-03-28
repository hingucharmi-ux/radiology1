# Radiology AI Platform (Frontend + Backend)

This project includes a React (Vite) frontend and an Express + PostgreSQL backend with JWT auth and Google OAuth.

## 1) Install Dependencies

From the project root:

```bash
npm install
```

From the backend folder:

```bash
cd server
npm install
```

## 2) Database Setup (PostgreSQL)

1. Create the database and users table:

```sql
-- run this in MySQL
psql -d radiology_ai -f server/schema.sql\r\n```

Or copy/paste `server/schema.sql` using psql or your PostgreSQL client.

## 3) Configure Environment

Create `server/.env` using `server/.env.example` as a template:

```
PORT=5000
JWT_SECRET=replace_with_strong_secret
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=radiology_ai
DB_PORT=3306
GOOGLE_CLIENT_ID=your_google_client_id
GOOGLE_CLIENT_SECRET=your_google_client_secret
GOOGLE_CALLBACK_URL=http://localhost:5000/api/auth/google/callback
FRONTEND_URL=http://localhost:5173
```

Optional frontend envs (create `.env` in the project root if desired):

```
# If you want to point the frontend to a different API
VITE_API_URL=http://localhost:5000/api

# If you want to simulate Google login from the UI
VITE_GOOGLE_SIMULATE=true
```

## 4) Run the App

### Option A: Run both frontend + backend together

From the project root:

```bash
npm run app:full
```

Frontend runs at `http://localhost:5173`
Backend runs at `http://localhost:5000`

### Option B: Run separately

Frontend:

```bash
npm run dev
```

Backend:

```bash
cd server
npm run dev
```

## 5) API Endpoints

- `POST /api/register`  `{ email, password }`
- `POST /api/login`     `{ loginId, password }`
- `GET  /api/auth/google`

## Notes

- Passwords are securely hashed with bcrypt on the backend.
- JWTs are issued on login and Google OAuth callback.
- The dashboard route is protected on the frontend using a stored token.
- Google OAuth requires valid Google credentials in `.env`.



