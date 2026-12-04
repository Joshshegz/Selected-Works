const review = document.querySelector("[data-import-review]");

if (review) {
    const blocks = [...review.querySelectorAll("[data-import-block]")];
    const save = review.querySelector("[data-save-import]");
    function updateSelection() {
        let count = 0;
        for (const block of blocks) {
            const skipped = block.querySelector("[data-skip]").checked;
            block.querySelector("[data-import-fields]").hidden = skipped;
            block.toggleAttribute("data-skipped", skipped);
            count += skipped ? 0 : 1;
        }
        save.textContent = count === 0 ? "Finish without saving" : `Save ${count} ${count === 1 ? "entry" : "entries"}`;
    }
    review.addEventListener("change", (event) => {
        if (event.target.matches("[data-skip]")) updateSelection();
    });
    for (const group of review.querySelectorAll("[data-achievements]")) {
        const count = group.querySelector("[data-extra-count]");
        const add = group.querySelector("[data-add-achievement]");
        const template = group.querySelector("[data-achievement-template]");
        const rows = group.querySelector("[data-achievement-rows]");
        const start = Number(group.dataset.start);
        const limit = Number(group.dataset.limit);
        add.hidden = false;
        add.disabled = Number(count.value) >= limit;
        add.addEventListener("click", () => {
            const extra = Number(count.value);
            if (!Number.isInteger(extra) || extra < 0 || extra >= limit) return;
            const row = template.content.cloneNode(true);
            for (const field of row.querySelectorAll("[name], [id], [for]")) {
                for (const attribute of ["name", "id", "for"]) {
                    if (field.hasAttribute(attribute)) {
                        field.setAttribute(attribute, field.getAttribute(attribute).replace("__INDEX__", start + extra));
                    }
                }
            }
            const input = row.querySelector("textarea");
            rows.append(row);
            count.value = extra + 1;
            add.disabled = extra + 1 >= limit;
            input.focus();
        });
    }
    updateSelection();
}
