document.addEventListener('DOMContentLoaded', () => {
    const mainImage = document.querySelector('[data-product-main-image]');
    document.querySelectorAll('[data-product-thumbnail]').forEach((button) => {
        button.addEventListener('click', () => {
            if (!mainImage) return;
            mainImage.src = button.dataset.imageUrl;
            document.querySelectorAll('[data-product-thumbnail]').forEach((thumbnail) => {
                thumbnail.classList.toggle('is-active', thumbnail === button);
                thumbnail.setAttribute('aria-pressed', String(thumbnail === button));
            });
        });
    });

    const quantityInput = document.querySelector('[data-product-quantity]');
    if (quantityInput) {
        const quantityForms = document.querySelectorAll('[data-quantity-form]');
        const syncQuantity = () => {
            const quantity = Math.min(99, Math.max(1, Number(quantityInput.value) || 1));
            quantityInput.value = String(quantity);
            quantityForms.forEach((form) => {
                const hiddenInput = form.querySelector('input[name="quantity"]');
                if (hiddenInput) hiddenInput.value = String(quantity);
            });
        };
        quantityInput.addEventListener('change', syncQuantity);
        document.querySelectorAll('[data-quantity-step]').forEach((button) => {
            button.addEventListener('click', () => {
                quantityInput.value = String(Number(quantityInput.value) + Number(button.dataset.quantityStep));
                syncQuantity();
            });
        });
        syncQuantity();
    }
});
