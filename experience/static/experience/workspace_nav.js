const workspaceMenu = document.querySelector(".workspace-menu");
const workspaceToggle = document.querySelector(".workspace-menu-toggle");

if (workspaceMenu && workspaceToggle) {
    const mobile = matchMedia("(max-width: 959px)");
    function setMenu(open) {
        workspaceMenu.hidden = !open;
        workspaceToggle.setAttribute("aria-expanded", String(open));
    }
    function syncMenu() {
        workspaceToggle.hidden = !mobile.matches;
        setMenu(!mobile.matches);
    }
    workspaceToggle.addEventListener("click", () => setMenu(workspaceMenu.hidden));
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && mobile.matches && !workspaceMenu.hidden) {
            setMenu(false);
            workspaceToggle.focus();
        }
    });
    mobile.addEventListener("change", syncMenu);
    syncMenu();
}

for (const button of document.querySelectorAll("[data-pending-label]")) {
    const form = button.form;
    if (!form) continue;

    const label = button.textContent;
    form.addEventListener("submit", (event) => {
        if (form.getAttribute("aria-busy") === "true") {
            event.preventDefault();
        } else if (event.submitter === button) {
            form.setAttribute("aria-busy", "true");
            button.setAttribute("aria-disabled", "true");
            button.textContent = button.dataset.pendingLabel;
        }
    });
    window.addEventListener("pageshow", () => {
        form.removeAttribute("aria-busy");
        button.removeAttribute("aria-disabled");
        button.textContent = label;
    });
}
