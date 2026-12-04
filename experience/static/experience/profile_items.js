function setSelected(button, selected) {
    button.setAttribute("aria-pressed", String(selected));
    button.value = selected ? "remove" : "add";
    button.querySelector(".experience-check").textContent = selected ? "✓" : "";
}

for (const form of document.querySelectorAll("[data-profile-choice]")) {
    const button = form.querySelector("button");
    const status = form.closest(".experience-profile").querySelector("[data-profile-status]");

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        if (button.getAttribute("aria-busy") === "true") return;

        const previous = button.getAttribute("aria-pressed") === "true";
        const payload = new FormData(form);
        payload.set("action", button.value);
        status.textContent = "";
        button.setAttribute("aria-busy", "true");
        setSelected(button, !previous);

        try {
            const response = await fetch(form.getAttribute("action"), {
                method: "POST",
                body: payload,
                headers: {Accept: "application/json"},
                keepalive: true,
            });
            if (!response.ok || response.redirected) throw new Error("Selection was not saved.");
            const result = await response.json();
            setSelected(button, result.selected);
        } catch {
            setSelected(button, previous);
            status.textContent = "Couldn’t save that selection. Try again.";
        } finally {
            button.removeAttribute("aria-busy");
        }
    });
}
