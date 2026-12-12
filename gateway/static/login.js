
(() => {
    "use strict";

    const form = document.getElementById("loginForm");
    const errorBox = document.getElementById("loginError");
    const button = document.getElementById("loginButton");

    if (!form || !errorBox || !button) {
        console.error("DataGate login elements missing.");
        return;
    }

    form.addEventListener("submit", async event => {
        event.preventDefault();

        const username = document
            .getElementById("username")
            .value.trim()
            .toLowerCase();

        const password = document
            .getElementById("password")
            .value;

        const requested_role = document
            .getElementById("role")
            .value;

        errorBox.textContent = "";
        button.disabled = true;
        button.textContent = "Signing in...";

        try {
            const response = await fetch("/login", {
                method: "POST",

                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json"
                },

                body: JSON.stringify({
                    username,
                    password,
                    requested_role,
                    access_code: ""
                }),

                cache: "no-store"
            });

            const responseText = await response.text();

            let data;

            try {
                data = JSON.parse(responseText);
            } catch {
                throw new Error(
                    "Server returned an invalid response " +
                    "(HTTP " + response.status + ")."
                );
            }

            if (!response.ok) {
                const detail = data.detail;

                throw new Error(
                    typeof detail === "string"
                        ? detail
                        : "Login failed (HTTP " +
                          response.status + ")."
                );
            }

            if (!data.token || !data.role || !data.page) {
                throw new Error(
                    "Login response is missing required information."
                );
            }

            const sessionData = {
                token: data.token,
                name: data.name || username,
                role: data.role,
                page: data.page
            };

            for (const [key, value] of Object.entries(sessionData)) {
                sessionStorage.setItem(key, value);
                localStorage.setItem(key, value);
            }

            window.location.replace("/" + data.page.replace(/^\/+/, ""));

        } catch (error) {
            console.error("DataGate login error:", error);

            if (error instanceof TypeError) {
                errorBox.textContent =
                    "Cannot reach the DataGate backend. " +
                    "Check that the FastAPI server is running.";
            } else {
                errorBox.textContent =
                    error.message || "Login failed.";
            }

        } finally {
            button.disabled = false;
            button.textContent = "Login";
        }
    });
})();
