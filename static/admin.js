function setAdminMessage(text, isError) {
    const message = document.getElementById("adminMessage");
    message.textContent = text;
    message.classList.toggle("error", Boolean(isError));
}

async function adminRequest(url, method, payload) {
    const options = { method: method };
    if (payload !== undefined) {
        options.headers = { "Content-Type": "application/json" };
        options.body = JSON.stringify(payload);
    }

    const response = await fetch(url, options);
    const result = await response.json();
    if (response.status === 401) {
        window.location.replace("/");
        throw new Error("Please sign in again.");
    }
    if (!response.ok) {
        throw new Error(result.message || "The admin request failed.");
    }
    return result;
}

function makeCell(text) {
    const cell = document.createElement("td");
    cell.textContent = text;
    return cell;
}

function formatAmount(amountPaise) {
    return (amountPaise / 100).toLocaleString("en-IN", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
}

async function loadAdminUsers() {
    const result = await adminRequest("/api/admin/users", "GET");
    const body = document.getElementById("adminUsersBody");
    body.replaceChildren();

    if (result.users.length === 0) {
        const row = document.createElement("tr");
        const cell = makeCell("No user accounts found.");
        cell.colSpan = 6;
        row.appendChild(cell);
        body.appendChild(row);
        return;
    }

    result.users.forEach(function (user) {
        const row = document.createElement("tr");
        row.append(
            makeCell(user.username),
            makeCell(user.fullName + " · " + (user.email || "No email")),
            makeCell(user.accountNumber),
            makeBalanceCell(user),
            makeStatusCell(user),
            makeUserActionsCell(user)
        );
        body.appendChild(row);
    });
}

function makeBalanceCell(user) {
    const cell = document.createElement("td");
    const input = document.createElement("input");
    input.className = "balance-input";
    input.type = "number";
    input.min = "0";
    input.step = "0.01";
    input.value = (user.balancePaise / 100).toFixed(2);
    input.setAttribute("aria-label", "New balance for " + user.username);

    const save = document.createElement("button");
    save.className = "action-button";
    save.type = "button";
    save.textContent = "Save";
    save.addEventListener("click", async function () {
        save.disabled = true;
        try {
            const result = await adminRequest(
                "/api/admin/users/" + user.id + "/balance",
                "PUT",
                { balance: input.value }
            );
            setAdminMessage(result.message, false);
            await loadAdminUsers();
        } catch (error) {
            setAdminMessage(error.message, true);
        } finally {
            save.disabled = false;
        }
    });

    cell.append(input, save);
    return cell;
}

function makeStatusCell(user) {
    const cell = document.createElement("td");
    const status = document.createElement("span");
    status.className = user.status === "active" ? "status-active" : "status-suspended";
    status.textContent = user.status;
    cell.appendChild(status);
    return cell;
}

function makeUserActionsCell(user) {
    const cell = document.createElement("td");
    const statusButton = document.createElement("button");
    statusButton.className = "action-button secondary";
    statusButton.type = "button";
    statusButton.textContent = user.status === "active" ? "Suspend" : "Reactivate";
    statusButton.addEventListener("click", async function () {
        statusButton.disabled = true;
        try {
            const nextStatus = user.status === "active" ? "suspended" : "active";
            const result = await adminRequest(
                "/api/admin/users/" + user.id + "/status",
                "PUT",
                { status: nextStatus }
            );
            setAdminMessage(result.message, false);
            await loadAdminUsers();
        } catch (error) {
            setAdminMessage(error.message, true);
        } finally {
            statusButton.disabled = false;
        }
    });

    const deleteButton = document.createElement("button");
    deleteButton.className = "action-button danger";
    deleteButton.type = "button";
    deleteButton.textContent = "Delete";
    deleteButton.addEventListener("click", async function () {
        const confirmed = window.confirm(
            "Permanently delete " + user.username +
            " and all transfer history linked to this account?"
        );
        if (!confirmed) {
            return;
        }
        deleteButton.disabled = true;
        try {
            const result = await adminRequest(
                "/api/admin/users/" + user.id,
                "DELETE"
            );
            setAdminMessage(result.message, false);
            await Promise.all([loadAdminUsers(), loadAdminTransfers()]);
        } catch (error) {
            setAdminMessage(error.message, true);
        } finally {
            deleteButton.disabled = false;
        }
    });

    cell.append(statusButton, deleteButton);
    return cell;
}

async function loadAdminTransfers() {
    const result = await adminRequest("/api/admin/transfers", "GET");
    const body = document.getElementById("adminTransfersBody");
    body.replaceChildren();

    if (result.transfers.length === 0) {
        const row = document.createElement("tr");
        const cell = makeCell("No transfers found.");
        cell.colSpan = 5;
        row.appendChild(cell);
        body.appendChild(row);
        return;
    }

    result.transfers.forEach(function (transfer) {
        const row = document.createElement("tr");
        const timestamp = new Date(transfer.createdAt.replace(" ", "T") + "Z");
        row.append(
            makeCell(timestamp.toLocaleString()),
            makeCell(transfer.sender),
            makeCell(transfer.recipient),
            makeCell("₹ " + formatAmount(transfer.amountPaise)),
            makeTransferActionCell(transfer)
        );
        body.appendChild(row);
    });
}

function makeTransferActionCell(transfer) {
    const cell = document.createElement("td");
    if (transfer.reversalOf !== null) {
        cell.textContent = "Reversal of #" + transfer.reversalOf;
        return cell;
    }
    if (transfer.isReversed) {
        cell.textContent = "Reversed";
        return cell;
    }

    const reverseButton = document.createElement("button");
    reverseButton.className = "action-button secondary";
    reverseButton.type = "button";
    reverseButton.textContent = "Reverse";
    reverseButton.addEventListener("click", async function () {
        const confirmed = window.confirm(
            "Create a compensating reversal for transfer #" + transfer.id + "?"
        );
        if (!confirmed) {
            return;
        }
        reverseButton.disabled = true;
        try {
            const result = await adminRequest(
                "/api/admin/transfers/" + transfer.id + "/reverse",
                "POST",
                {}
            );
            setAdminMessage(result.message, false);
            await Promise.all([loadAdminUsers(), loadAdminTransfers()]);
        } catch (error) {
            setAdminMessage(error.message, true);
            reverseButton.disabled = false;
        }
    });
    cell.appendChild(reverseButton);
    return cell;
}

async function loadAdminPanel() {
    try {
        await Promise.all([loadAdminUsers(), loadAdminTransfers()]);
    } catch (error) {
        setAdminMessage(error.message, true);
    }
}

document.getElementById("adminLogout").addEventListener("click", async function () {
    try {
        await adminRequest("/logout", "POST", {});
        window.location.assign("/");
    } catch (error) {
        setAdminMessage(error.message, true);
    }
});

loadAdminPanel();
