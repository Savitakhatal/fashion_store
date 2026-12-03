document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-password-toggle]').forEach((button) => {
        button.addEventListener('click', () => {
            const input = document.getElementById(button.dataset.passwordToggle);
            if (!input) return;
            const showing = input.type === 'text';
            input.type = showing ? 'password' : 'text';
            button.setAttribute('aria-pressed', String(!showing));
            button.innerHTML = showing
                ? '<i class="fa-regular fa-eye"></i> Show'
                : '<i class="fa-regular fa-eye-slash"></i> Hide';
        });
    });

    const photoInput = document.querySelector('[data-photo-input]');
    const photoPreview = document.querySelector('[data-photo-preview]');
    if (photoInput && photoPreview) {
        photoInput.addEventListener('change', () => {
            const file = photoInput.files && photoInput.files[0];
            const error = document.querySelector('[data-photo-error]');
            if (!file) return;
            const allowedTypes = ['image/jpeg', 'image/png', 'image/gif', 'image/webp'];
            if (!allowedTypes.includes(file.type) || file.size > 5 * 1024 * 1024) {
                photoInput.value = '';
                if (error) {
                    error.textContent = file.size > 5 * 1024 * 1024
                        ? 'Choose an image smaller than 5 MB.'
                        : 'Choose a JPG, PNG, GIF or WebP image.';
                }
                return;
            }
            if (error) error.textContent = '';
            photoPreview.src = URL.createObjectURL(file);
            photoPreview.hidden = false;
            const fallback = photoPreview.nextElementSibling;
            if (fallback) fallback.hidden = true;
        });
    }

    document.querySelectorAll('[data-cancel-order-form]').forEach((form) => {
        form.addEventListener('submit', (event) => {
            if (!window.confirm('Are you sure you want to cancel this order?')) {
                event.preventDefault();
            }
        });
    });
});