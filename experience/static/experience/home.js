const sample = document.querySelector("#sample");
const roleSwitches = [...document.querySelectorAll(".role-switch")];
const roleButtons = [...document.querySelectorAll("[data-role]")];
const versions = [...sample.querySelectorAll("[data-version]")];
const heroVersions = [...document.querySelectorAll("[data-hero-version]")];
const sources = [...sample.querySelectorAll("[data-source]")];
const bullets = [...sample.querySelectorAll("[data-evidence]")];
const evidence = sample.querySelector("#sample-evidence");
const inspector = sample.querySelector("#sample-inspector");
const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
let inspectedBullet = null;
let typingFrame = 0;
let typingText = null;

function finishTyping() {
    cancelAnimationFrame(typingFrame);
    if (typingText) {
        typingText.parentElement.classList.remove("is-writing");
        typingText.hidden = true;
        typingText = null;
    }
}

function typeHeroBullet(panel) {
    finishTyping();
    if (motionPreference.matches) return;

    const fullText = panel.querySelector(".hero-bullet-source").textContent;
    typingText = panel.querySelector(".hero-bullet-typed");
    typingText.textContent = "";
    typingText.hidden = false;
    typingText.parentElement.classList.add("is-writing");

    const start = performance.now();
    const duration = Math.min(1200, fullText.length * 12);
    function type(now) {
        const length = Math.floor((now - start) * fullText.length / duration);
        if (length >= fullText.length) {
            finishTyping();
        } else {
            typingText.textContent = fullText.slice(0, length);
            typingFrame = requestAnimationFrame(type);
        }
    }
    typingFrame = requestAnimationFrame(type);
}

function showSource(selectedBullet) {
    inspectedBullet = selectedBullet;
    for (const bullet of bullets) {
        bullet.setAttribute("aria-pressed", String(bullet === selectedBullet));
    }
    for (const source of sources) {
        source.classList.toggle("selected-source", source.dataset.source === selectedBullet?.dataset.evidence);
    }
    if (selectedBullet) {
        const source = sources.find((item) => item.dataset.source === selectedBullet.dataset.evidence);
        inspector.hidden = false;
        evidence.textContent = `${source.querySelector("[data-source-detail]").textContent} Job asks for: ${selectedBullet.dataset.requirement}`;
    } else {
        inspector.hidden = true;
        evidence.textContent = "";
    }
}

function showRole(role) {
    const version = versions.find((item) => item.dataset.version === role);
    const heroVersion = heroVersions.find((item) => item.dataset.heroVersion === role);
    const changed = heroVersion.hidden;
    const selectedSources = [...version.querySelectorAll("[data-evidence]")].map((item) => item.dataset.evidence);
    for (const item of versions) {
        item.hidden = item !== version;
    }
    for (const item of heroVersions) {
        item.hidden = item.dataset.heroVersion !== role;
    }
    for (const button of roleButtons) {
        button.setAttribute("aria-pressed", String(button.dataset.role === role));
    }
    for (const source of sources) {
        const included = selectedSources.includes(source.dataset.source);
        source.classList.toggle("included", included);
        source.classList.toggle("featured", source.dataset.source === selectedSources[0]);
        const badge = source.querySelector(".badge");
        badge.textContent = included ? "In résumé" : badge.dataset.kind;
    }
    showSource(null);
    if (changed) typeHeroBullet(heroVersion);
}

for (const button of roleButtons) {
    button.addEventListener("click", () => showRole(button.dataset.role));
}
for (const bullet of bullets) {
    bullet.addEventListener("click", () => {
        showSource(bullet.getAttribute("aria-pressed") === "true" ? null : bullet);
    });
}
sample.querySelector("#close-sample-inspector").addEventListener("click", () => {
    inspectedBullet?.focus();
    showSource(null);
});
for (const roleSwitch of roleSwitches) {
    roleSwitch.hidden = false;
}
motionPreference.addEventListener("change", finishTyping);
typeHeroBullet(heroVersions.find((item) => !item.hidden));
