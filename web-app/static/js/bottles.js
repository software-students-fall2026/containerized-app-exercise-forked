document.querySelectorAll(".bottle-open").forEach((button) => {
    button.addEventListener("click", () => {
        const dialog = document.getElementById(button.dataset.dialog);

        if (dialog && !dialog.open) {
            dialog.showModal();
        }
    });
});

const randomButton = document.getElementById("random-bottle");
const bottleDialogs = document.querySelectorAll(".bottle-dialog");

randomButton.disabled = bottleDialogs.length === 0;

randomButton.addEventListener("click", () => {
    const index = Math.floor(Math.random() * bottleDialogs.length);
    bottleDialogs[index].showModal();
});