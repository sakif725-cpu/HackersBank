function showMessage(message) {
    const messageElement = document.getElementById("message");
    if (messageElement) {
        messageElement.textContent = message;
    }
}

async function postJSON(url, payload) {
    const response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    const result = await response.json();

    if (!response.ok) {
        throw new Error(result.message || "The request could not be completed.");
    }
    return result;
}

function togglePassword() {
    const password = document.getElementById("password");
    if (password) {
        password.type = password.type === "password" ? "text" : "password";
    }
}

function toggleRegistrationPasswords() {
    const showPassword = document.getElementById("showPassword").checked;
    document.getElementById("password").type = showPassword ? "text" : "password";
    document.getElementById("confirmPassword").type = showPassword ? "text" : "password";
}

const loginForm = document.getElementById("loginForm");
if (loginForm) {
    loginForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        showMessage("");

        try {
            await postJSON("/login", {
                username: document.getElementById("username").value.trim(),
                password: document.getElementById("password").value
            });
            window.location.assign("/dashboard");
        } catch (error) {
            showMessage(error.message);
        }
    });
}

const registrationForm = document.getElementById("registrationForm");
if (registrationForm) {
    registrationForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        showMessage("");

        const password = document.getElementById("password").value;
        if (password !== document.getElementById("confirmPassword").value) {
            showMessage("Passwords do not match.");
            return;
        }

        try {
            await postJSON("/register", {
                fullName: document.getElementById("fullName").value.trim(),
                email: document.getElementById("email").value.trim(),
                username: document.getElementById("username").value.trim(),
                password: password
            });
            window.location.assign("/dashboard");
        } catch (error) {
            showMessage(error.message);
        }
    });
}

async function initializeDashboard() {
    const messageElement = document.getElementById("dashboardMessage");
    try {
        const response = await fetch("/api/account");
        const result = await response.json();
        if (response.status === 401) {
            window.location.replace("/");
            return;
        }
        if (!response.ok) {
            throw new Error(result.message || "Unable to load account information.");
        }

        const account = result.account;
        const name = account.fullName || account.username;
        const initial = name.trim().charAt(0).toUpperCase();
        document.getElementById("dashboardUsername").textContent = name;
        document.getElementById("dashboardAvatar").textContent = initial;
        document.getElementById("profileAvatar").textContent = initial;
        document.getElementById("profileFullName").textContent = name;
        document.getElementById("profileEmail").textContent = account.email;
        document.getElementById("accountBalance").textContent =
            "₹ " + (account.balancePaise / 100).toLocaleString("en-IN", {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2
            });
        document.getElementById("accountNumber").textContent =
            "Account Number: " + account.accountNumber;
        await loadRecentTransfers();
    } catch (error) {
        console.error("Unable to load dashboard account data.", error);
        if (messageElement) {
            messageElement.textContent = error.message;
        }
    }
}

async function loadRecentTransfers() {
    const response = await fetch("/api/transfers");
    const result = await response.json();
    if (!response.ok) {
        throw new Error(result.message || "Unable to load recent transfers.");
    }

    const container = document.getElementById("transactionList");
    container.replaceChildren();
    if (result.transfers.length === 0) {
        const emptyMessage = document.createElement("p");
        emptyMessage.textContent = "No transfers yet.";
        container.appendChild(emptyMessage);
        return;
    }

    result.transfers.forEach(function (transfer) {
        const isOutgoing = transfer.direction === "sent";
        const row = document.createElement("div");
        row.className = "transaction-row";

        const info = document.createElement("div");
        info.className = "transaction-info";

        const icon = document.createElement("div");
        icon.className = "transaction-icon " + (isOutgoing ? "expense" : "income");
        icon.textContent = isOutgoing ? "↑" : "↓";

        const details = document.createElement("div");
        const title = document.createElement("h4");
        title.textContent = (isOutgoing ? "Transfer to " : "Transfer from ") + transfer.counterparty;
        const date = document.createElement("p");
        date.textContent = new Date(transfer.createdAt.replace(" ", "T") + "Z")
            .toLocaleString();
        details.append(title, date);
        info.append(icon, details);

        const amount = document.createElement("span");
        amount.className = isOutgoing ? "expense-amount" : "income-amount";
        const formattedAmount = (transfer.amountPaise / 100).toLocaleString("en-IN", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });
        amount.textContent = (isOutgoing ? "- " : "+ ") + "₹" + formattedAmount;

        row.append(info, amount);
        container.appendChild(row);
    });
}

if (window.location.pathname === "/dashboard") {
    initializeDashboard();
}

const logoutLink = document.getElementById("logoutLink");
if (logoutLink) {
    logoutLink.addEventListener("click", async function (event) {
        event.preventDefault();
        try {
            await postJSON("/logout", {});
            window.location.assign("/");
        } catch (error) {
            console.error("Unable to log out.", error);
            const messageElement = document.getElementById("dashboardMessage");
            if (messageElement) {
                messageElement.textContent = error.message;
            }
        }
    });
}

const transferForm = document.getElementById("transfer-form");
if (transferForm) {
    transferForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        showMessage("");
        const button = document.getElementById("transfer-btn");
        button.disabled = true;

        try {
            const result = await postJSON("/transfer", {
                username: document.getElementById("username").value.trim(),
                account_no: document.getElementById("account_no").value.trim(),
                amount: document.getElementById("amount").value
            });
            showMessage(result.message);
            transferForm.reset();
        } catch (error) {
            showMessage(error.message);
        } finally {
            button.disabled = false;
        }
    });
}
