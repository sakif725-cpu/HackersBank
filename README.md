# SecureBank demo

## Run locally

From the `AuthMechanism` directory, install the packages in `requirements.txt` and run `python app.py`. Open `http://127.0.0.1:5000/`.

Set a stable `SECRET_KEY` environment variable before running outside a disposable local session. The app creates or migrates `users.db` when it starts.

Create an admin account from the project directory with `flask --app app create-admin`. The command prompts for a username and password; it creates a zero-balance admin account or promotes an existing username and resets that account's password.

## Demo flow

- Register and sign in through Flask endpoints; the server hashes passwords and keeps the signed-in user in a session cookie.
- Admins can open the separate admin panel to review transfers, reverse them with compensating ledger entries, set demo account balances, suspend/reactivate accounts, and permanently delete regular users.
- Admin sign-in opens the admin panel directly; admin sessions are redirected away from customer dashboard and transfer pages.
- New accounts start with a simulated INR 55,000.00 balance and receive a generated 9-digit account number.
- Signed-in users can edit their full name and email from the dashboard profile section.
- Transfers validate the recipient username and account number, check the sender's balance, and update both balances and the transfer ledger atomically in SQLite.
- The dashboard displays the server-side account balance and recent transfers.

Suspending an account blocks sign-in and protected actions. Deleting a user permanently removes that user's linked transfer records. Reversals debit the transfer recipient and credit the original sender, and are rejected if the recipient no longer has enough balance.

This is a local learning demo only. It does not connect to a bank or move real money and is not suitable for real financial accounts or production banking.
