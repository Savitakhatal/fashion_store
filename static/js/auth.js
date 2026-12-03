document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-auth-password-toggle]').forEach((button) => {
        button.addEventListener('click', () => {
            const input = document.getElementById(button.dataset.authPasswordToggle);
            if (!input) return;
            const visible = input.type === 'text';
            input.type = visible ? 'password' : 'text';
            button.setAttribute('aria-pressed', String(!visible));
            button.setAttribute('aria-label', visible ? 'Show password' : 'Hide password');
            button.innerHTML = `<i class="fa-regular ${visible ? 'fa-eye' : 'fa-eye-slash'}" aria-hidden="true"></i>`;
        });
    });

    const form = document.querySelector('[data-auth-form]');
    if (form) {
        form.addEventListener('submit', (event) => {
            const password = form.querySelector('[name="password1"]');
            const confirmation = form.querySelector('[name="password2"]');
            const mismatch = form.querySelector('[data-password-mismatch]');
            if (password && confirmation && password.value !== confirmation.value) {
                event.preventDefault();
                mismatch.hidden = false;
                confirmation.setAttribute('aria-invalid', 'true');
                confirmation.focus();
                return;
            }
            const button = form.querySelector('button[type="submit"]');
            if (!button || button.disabled) {
                event.preventDefault();
                return;
            }
            button.disabled = true;
            button.setAttribute('aria-busy', 'true');
            const label = button.querySelector('span');
            if (label) label.textContent = form.dataset.loadingLabel || 'Please wait...';
        });
    }
});