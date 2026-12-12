# SecureBank registration and sign-in demo

## Pages and flow

- `GET /` serves the existing login page.
- `GET /register` serves the registration page.
- `GET /dashboard` serves the existing dashboard.
- Registration collects the dashboard profile's full name and email address, plus a username and password for the demo sign-in. The account type is set to Savings Account, the status to Active, and the initial balance to INR 55,000.00.
- Successful registration or sign-in opens the dashboard. The dashboard reads the active user's profile from the browser session, and logout clears that session.

## Frontend demo authentication

`static/script.js` currently stores the registered account in `localStorage` under `secureBank.account` and the signed-in profile in `sessionStorage` under `secureBank.authenticatedUser`. This keeps the UI flow usable before a backend is connected.

This is not production authentication: browser storage is user-editable and the demo password is stored in plain text. Do not use real credentials or sensitive data. Replace this client-side storage and checks with server-side registration, password hashing, and authenticated sessions before deployment.

## Run locally

From the `AuthMechanism` directory, install the packages in `requirements.txt` and run `python app.py`. Open `http://127.0.0.1:5000/`.
