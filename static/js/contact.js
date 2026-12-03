document.addEventListener('DOMContentLoaded', () => {
    const form = document.querySelector('[data-contact-form]');
    if (form) {
        const fields = {
            full_name: form.querySelector('[name="full_name"]'),
            email: form.querySelector('[name="email"]'),
            phone: form.querySelector('[name="phone"]'),
            subject: form.querySelector('[name="subject"]'),
            message: form.querySelector('[name="message"]'),
        };

        const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
        const phoneCharsPattern = /^\+?[\d\s\-()]{7,20}$/;

        function setFieldError(name, message) {
            const input = fields[name];
            const errorEl = form.querySelector(`[data-field-error="${name}"]`);
            const wrapper = input?.closest('.contact-field');
            if (!input || !errorEl || !wrapper) return;

            if (message) {
                wrapper.classList.add('has-error');
                input.setAttribute('aria-invalid', 'true');
                errorEl.textContent = message;
                errorEl.hidden = false;
            } else {
                wrapper.classList.remove('has-error');
                input.removeAttribute('aria-invalid');
                errorEl.textContent = '';
                errorEl.hidden = true;
            }
        }

        function validateField(name) {
            const input = fields[name];
            if (!input) return true;
            const value = input.value.trim();

            if (name === 'full_name') {
                if (!value) {
                    setFieldError(name, 'Please enter your full name.');
                    return false;
                }
                if (value.length < 2) {
                    setFieldError(name, 'Please enter at least 2 characters for your name.');
                    return false;
                }
            }

            if (name === 'email') {
                if (!value) {
                    setFieldError(name, 'Please enter your email address.');
                    return false;
                }
                if (!emailPattern.test(value)) {
                    setFieldError(name, 'Please enter a valid email address.');
                    return false;
                }
            }

            if (name === 'phone') {
                if (!value) {
                    setFieldError(name, 'Please enter your phone number.');
                    return false;
                }
                const digits = value.replace(/\D/g, '');
                if (!phoneCharsPattern.test(value) || digits.length < 10 || digits.length > 15) {
                    setFieldError(name, 'Please enter a valid phone number (10 to 15 digits).');
                    return false;
                }
            }

            if (name === 'subject') {
                if (!value) {
                    setFieldError(name, 'Please select a subject for your inquiry.');
                    return false;
                }
            }

            if (name === 'message') {
                if (!value) {
                    setFieldError(name, 'Please enter your message.');
                    return false;
                }
                if (value.length < 10) {
                    setFieldError(name, 'Please enter a message of at least 10 characters.');
                    return false;
                }
            }

            setFieldError(name, '');
            return true;
        }

        Object.keys(fields).forEach((name) => {
            const input = fields[name];
            if (!input) return;
            input.addEventListener('blur', () => validateField(name));
            input.addEventListener('input', () => {
                if (input.closest('.contact-field')?.classList.contains('has-error')) {
                    validateField(name);
                }
            });
            if (input.tagName === 'SELECT') {
                input.addEventListener('change', () => validateField(name));
            }
        });

        form.addEventListener('submit', (event) => {
            let firstInvalid = null;
            let allValid = true;

            Object.keys(fields).forEach((name) => {
                if (!validateField(name)) {
                    allValid = false;
                    if (!firstInvalid) firstInvalid = fields[name];
                }
            });

            if (!allValid) {
                event.preventDefault();
                firstInvalid?.focus();
                return;
            }

            const submitButton = form.querySelector('.contact-submit-btn');
            if (submitButton) {
                submitButton.disabled = true;
                submitButton.setAttribute('aria-busy', 'true');
                const label = submitButton.querySelector('span');
                if (label) label.textContent = 'Sending Message...';
            }
        });
    }

    const faqTriggers = document.querySelectorAll('[data-faq-trigger]');
    faqTriggers.forEach((trigger) => {
        trigger.addEventListener('click', () => {
            const item = trigger.closest('.contact-faq-item');
            const isOpen = trigger.getAttribute('aria-expanded') === 'true';

            faqTriggers.forEach((otherTrigger) => {
                const otherItem = otherTrigger.closest('.contact-faq-item');
                otherTrigger.setAttribute('aria-expanded', 'false');
                otherItem?.classList.remove('is-open');
            });

            if (!isOpen) {
                trigger.setAttribute('aria-expanded', 'true');
                item?.classList.add('is-open');
            }
        });
    });
});
