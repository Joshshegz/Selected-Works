const entryForm = document.querySelector("#edit-entry-form");
const ongoing = entryForm.elements.ongoing;
const endDate = entryForm.elements.end_date;
const addAchievement = entryForm.querySelector("[data-add-achievement]");
const achievementRows = entryForm.querySelector("[data-achievement-rows]");
const template = entryForm.querySelector("[data-achievement-template]");
const totalForms = entryForm.elements["achievements-TOTAL_FORMS"];

function syncEndDate() {
    endDate.disabled = ongoing.checked;
}

ongoing.addEventListener("change", syncEndDate);
syncEndDate();
addAchievement.hidden = false;

addAchievement.addEventListener("click", () => {
    const index = Number(totalForms.value);
    const row = document.createElement("template");
    row.innerHTML = template.innerHTML.replaceAll("__prefix__", String(index)).replaceAll("__number__", String(index + 1));
    const firstField = row.content.querySelector("textarea");
    achievementRows.querySelector("[data-empty-achievements]")?.remove();
    achievementRows.append(row.content);
    totalForms.value = String(index + 1);
    firstField.focus();
});
