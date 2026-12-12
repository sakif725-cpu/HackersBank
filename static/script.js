const ACCOUNT_STORAGE_KEY = "secureBank.account";
const AUTH_SESSION_KEY = "secureBank.authenticatedUser";
const DEFAULT_ACCOUNT_BALANCE = 55000.00;

function showMessage(message) {
    const messageElement = document.getElementById("message");
    if (messageElement) {
        messageElement.textContent = message;
    }
}

function readStoredAccount() {
    try {
        const storedAccount = localStorage.getItem(ACCOUNT_STORAGE_KEY);
        return storedAccount ? JSON.parse(storedAccount) : null;
    } catch (error) {
        console.error("Unable to read the saved account.", error);
        throw new Error("Unable to read saved account data. Check browser storage and try again.");
    }
}

function saveAuthenticatedUser(account) {
    const { password, ...userProfile } = account;
    try {
        sessionStorage.setItem(AUTH_SESSION_KEY, JSON.stringify(userProfile));
    } catch (error) {
        console.error("Unable to save the demo sign-in session.", error);
        showMessage("Unable to start a session. Check browser storage and try again.");
        return false;
    }
    return true;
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
    loginForm.addEventListener("submit", function (event) {
        event.preventDefault();

        let account;
        try {
            account = readStoredAccount();
        } catch (error) {
            showMessage(error.message);
            return;
        }

        const username = document.getElementById("username").value.trim();
        const password = document.getElementById("password").value;
        if (!account || account.username !== username || account.password !== password) {
            showMessage("Invalid username or password. Register an account first if you are new.");
            return;
        }

        if (saveAuthenticatedUser(account)) {
            window.location.assign("/dashboard");
        }
    });
}

const registrationForm = document.getElementById("registrationForm");
if (registrationForm) {
    registrationForm.addEventListener("submit", function (event) {
        event.preventDefault();

        const password = document.getElementById("password").value;
        const confirmPassword = document.getElementById("confirmPassword").value;
        if (password !== confirmPassword) {
            showMessage("Passwords do not match.");
            return;
        }

        let existingAccount;
        try {
            existingAccount = readStoredAccount();
        } catch (error) {
            showMessage(error.message);
            return;
        }

        const username = document.getElementById("username").value.trim();
        if (existingAccount && existingAccount.username === username) {
            showMessage("That username is already registered.");
            return;
        }

        const account = {
            fullName: document.getElementById("fullName").value.trim(),
            email: document.getElementById("email").value.trim(),
            username: username,
            password: password,
            accountType: "Savings Account",
            accountStatus: "Active",
            accountBalance: DEFAULT_ACCOUNT_BALANCE
        };

        try {
            localStorage.setItem(ACCOUNT_STORAGE_KEY, JSON.stringify(account));
        } catch (error) {
            console.error("Unable to save the demo account.", error);
            showMessage("Unable to save the account. Check browser storage and try again.");
            return;
        }

        if (saveAuthenticatedUser(account)) {
            window.location.assign("/dashboard");
        }
    });
}

function initializeDashboard() {
    let userProfile;
    try {
        const authenticatedUser = sessionStorage.getItem(AUTH_SESSION_KEY);
        userProfile = authenticatedUser ? JSON.parse(authenticatedUser) : null;
    } catch (error) {
        console.error("Unable to read the demo sign-in session.", error);
        window.location.replace("/");
        return;
    }

    if (!userProfile) {
        window.location.replace("/");
        return;
    }

    const name = userProfile.fullName || userProfile.username;
    const initial = name.trim().charAt(0).toUpperCase();
    document.getElementById("dashboardUsername").textContent = name;
    document.getElementById("dashboardAvatar").textContent = initial;
    document.getElementById("profileAvatar").textContent = initial;
    document.getElementById("profileFullName").textContent = name;
    document.getElementById("profileEmail").textContent = userProfile.email;
    document.getElementById("accountBalance").textContent =
        "₹ " + Number(userProfile.accountBalance || DEFAULT_ACCOUNT_BALANCE).toLocaleString("en-IN", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });

    const logoutLink = document.getElementById("logoutLink");
    logoutLink.addEventListener("click", function () {
        sessionStorage.removeItem(AUTH_SESSION_KEY);
    });
}

if (window.location.pathname === "/dashboard") {
    initializeDashboard();
}
