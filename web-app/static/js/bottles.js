document.querySelectorAll(".bottle-open").forEach((button) => {
    button.addEventListener("click", () => {
        const dialog = document.getElementById(button.dataset.dialog);

        if (dialog && !dialog.open) {
            dialog.showModal();
        }
    });
});