(function () {
    const form = document.querySelector('[data-review-rating]');
    if (!form) return;

    const output = form.querySelector('[data-rating-output]');
    const choices = Array.from(form.querySelectorAll('.review-rating-input'));
    const update = () => {
        const selected = choices.find((choice) => choice.checked);
        if (output) {
            output.textContent = selected
                ? `Your rating: ${selected.value}/5`
                : 'Choose 1–5 stars';
        }
    };

    choices.forEach((choice) => choice.addEventListener('change', update));
    update();
})();
