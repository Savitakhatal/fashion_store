document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-dismiss-message]').forEach((button) => {
        button.addEventListener('click', () => dismissMessage(button.closest('.savira-message')));
    });

    function dismissMessage(message) {
        if (!message || message.classList.contains('is-dismissing')) return;
        message.classList.add('is-dismissing');
        window.setTimeout(() => message.remove(), 360);
    }

    document.querySelectorAll('[data-auto-dismiss-message]').forEach((message) => {
        const kind = message.dataset.autoDismissMessage;
        const delay = kind === 'error' ? 6000 : kind === 'warning' ? 5000 : 3000;
        window.setTimeout(() => dismissMessage(message), delay);
    });

    document.querySelectorAll('form[data-lock-submit]').forEach((form) => {
        form.addEventListener('submit', (event) => {
            if (event.defaultPrevented) return;
            if (form.hasAttribute('data-ajax-cart')) return;
            if (form.matches('form[action*="/add-to-cart/"]')) return;
            if (form.hasAttribute('data-wishlist-form')) return;
            const button = form.querySelector('button[type="submit"]');
            if (!button || button.disabled) {
                event.preventDefault();
                return;
            }
            button.disabled = true;
            button.setAttribute('aria-busy', 'true');
        });
    });

    const feedback = document.querySelector('[data-savira-feedback]');
    let feedbackTimer;
    let feedbackHideTimer;
    function hideFeedback() {
        if (!feedback) return;
        window.clearTimeout(feedbackTimer);
        window.clearTimeout(feedbackHideTimer);
        feedback.classList.remove('is-visible');
        feedbackHideTimer = window.setTimeout(() => {
            feedback.hidden = true;
        }, 320);
    }

    function showFeedback(message, isError = false) {
        if (!feedback) return;
        window.clearTimeout(feedbackTimer);
        window.clearTimeout(feedbackHideTimer);

        const icon = document.createElement('span');
        icon.className = 'savira-feedback-icon';
        icon.setAttribute('aria-hidden', 'true');
        icon.textContent = isError ? '!' : '✓';

        const text = document.createElement('span');
        text.className = 'savira-feedback-text';
        text.textContent = message;

        const closeBtn = document.createElement('button');
        closeBtn.type = 'button';
        closeBtn.className = 'savira-feedback-close';
        closeBtn.setAttribute('aria-label', 'Dismiss notification');
        closeBtn.innerHTML = '<i class="fa-solid fa-xmark" aria-hidden="true"></i>';
        closeBtn.addEventListener('click', hideFeedback);

        feedback.replaceChildren(icon, text, closeBtn);
        feedback.classList.toggle('is-error', isError);
        feedback.classList.remove('is-visible');
        feedback.hidden = false;
        void feedback.offsetWidth;
        requestAnimationFrame(() => feedback.classList.add('is-visible'));
        feedbackTimer = window.setTimeout(hideFeedback, 3000);
    }

    document.querySelectorAll('form[data-ajax-cart], form[action*="/add-to-cart/"]').forEach((form) => {
        if (form.dataset.cartBound === 'true') return;
        form.dataset.cartBound = 'true';

        form.addEventListener('submit', async (event) => {
            event.preventDefault();
            if (form.dataset.cartSubmitting === 'true') return;
            const button = form.querySelector('button[type="submit"]');
            if (!button || button.disabled) return;

            form.dataset.cartSubmitting = 'true';
            const originalContent = button.innerHTML;
            button.disabled = true;
            button.setAttribute('aria-busy', 'true');
            button.textContent = 'Adding...';
            try {
                const csrfInput = form.querySelector('[name="csrfmiddlewaretoken"]');
                const headers = {
                    'X-Requested-With': 'XMLHttpRequest',
                    'Accept': 'application/json',
                };
                if (csrfInput && csrfInput.value) {
                    headers['X-CSRFToken'] = csrfInput.value;
                }
                const response = await fetch(form.action, {
                    method: 'POST',
                    body: new FormData(form),
                    credentials: 'same-origin',
                    headers,
                });
                const result = await response.json();
                if (response.status === 401 && result.login_url) {
                    window.location.assign(result.login_url);
                    return;
                }
                if (!response.ok || !result.success) {
                    throw new Error(result.message || 'This item could not be added to your bag.');
                }

                document.querySelectorAll('[data-cart-count]').forEach((badge) => {
                    badge.textContent = String(result.cart_count);
                    badge.hidden = result.cart_count < 1;
                });
                const cartLink = document.querySelector('.savira-cart-link');
                if (cartLink) {
                    cartLink.setAttribute(
                        'aria-label',
                        `Shopping bag, ${result.cart_count} ${result.cart_count === 1 ? 'item' : 'items'}`
                    );
                }
                showFeedback('Product successfully added to your cart!');
            } catch (error) {
                showFeedback(error.message || 'We could not update your bag. Please try again.', true);
            } finally {
                delete form.dataset.cartSubmitting;
                button.disabled = false;
                button.removeAttribute('aria-busy');
                button.innerHTML = originalContent;
            }
        });
    });

    document.querySelectorAll('[data-wishlist-form]').forEach((form) => {
        form.addEventListener('submit', async (event) => {
            event.preventDefault();
            const button = form.querySelector('button[type="submit"]');
            if (!button || button.disabled) return;
            button.disabled = true;
            button.setAttribute('aria-busy', 'true');
            try {
                const response = await fetch(form.action, {
                    method: 'POST',
                    body: new FormData(form),
                    credentials: 'same-origin',
                    headers: {
                        'X-Requested-With': 'XMLHttpRequest',
                        'X-CSRFToken': form.querySelector('[name="csrfmiddlewaretoken"]').value,
                        'Accept': 'application/json',
                    },
                });
                const result = await response.json();
                if (response.status === 401 && result.login_url) {
                    window.location.assign(result.login_url);
                    return;
                }
                if (!response.ok || !result.success) {
                    throw new Error(result.message || 'Your wishlist could not be updated.');
                }

                document.querySelectorAll(`[data-wishlist-count]`).forEach((badge) => {
                    badge.textContent = String(result.wishlist_count);
                    badge.hidden = result.wishlist_count < 1;
                });
                document.querySelectorAll('[data-wishlist-page-count]').forEach((count) => {
                    count.textContent = String(result.wishlist_count);
                });
                const wishlistLink = document.querySelector('.savira-wishlist-link');
                if (wishlistLink) {
                    wishlistLink.setAttribute(
                        'aria-label',
                        `Wishlist, ${result.wishlist_count} ${result.wishlist_count === 1 ? 'item' : 'items'}`
                    );
                }

                document.querySelectorAll(`[data-wishlist-product-id="${result.product_id}"]`).forEach((productForm) => {
                    const productButton = productForm.querySelector('button[type="submit"]');
                    if (!productButton || productForm.hasAttribute('data-wishlist-remove')) return;
                    productButton.classList.toggle('is-wishlisted', result.is_wishlisted);
                    productButton.setAttribute('aria-pressed', String(result.is_wishlisted));
                    productButton.setAttribute(
                        'aria-label',
                        `${result.is_wishlisted ? 'Remove' : 'Add'} ${productButton.dataset.productName || ''} ${result.is_wishlisted ? 'from' : 'to'} wishlist`.trim()
                    );
                    const icon = productButton.querySelector('i');
                    if (icon) {
                        icon.classList.toggle('fa-solid', result.is_wishlisted);
                        icon.classList.toggle('fa-regular', !result.is_wishlisted);
                    }
                    const label = productButton.querySelector('span');
                    if (label) label.textContent = result.is_wishlisted ? 'Saved to wishlist' : 'Add to wishlist';
                });

                if (form.hasAttribute('data-wishlist-remove')) {
                    const item = form.closest('[data-wishlist-item]');
                    item?.remove();
                    const list = document.querySelector('.savira-wishlist-grid');
                    if (list && !list.querySelector('[data-wishlist-item]')) {
                        list.remove();
                        const emptyState = document.querySelector('.savira-wishlist-empty, .wishlist-empty-state');
                        if (emptyState) emptyState.hidden = false;
                    }
                }
                showFeedback(result.message);
            } catch (error) {
                showFeedback(error.message || 'Your wishlist could not be updated. Please try again.', true);
            } finally {
                button.disabled = false;
                button.removeAttribute('aria-busy');
            }
        });
    });

    const menuToggle = document.querySelector('[data-savira-menu-toggle]');
    const navigation = document.querySelector('[data-savira-menu]');
    if (menuToggle && navigation) {
        menuToggle.addEventListener('click', () => {
            const open = navigation.classList.toggle('is-open');
            menuToggle.setAttribute('aria-expanded', String(open));
            menuToggle.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
            menuToggle.innerHTML = `<i class="fa-solid ${open ? 'fa-xmark' : 'fa-bars'}" aria-hidden="true"></i>`;
        });
        navigation.querySelectorAll('a').forEach((link) => {
            link.addEventListener('click', () => {
                navigation.classList.remove('is-open');
                menuToggle.setAttribute('aria-expanded', 'false');
                menuToggle.setAttribute('aria-label', 'Open navigation');
                menuToggle.innerHTML = '<i class="fa-solid fa-bars" aria-hidden="true"></i>';
            });
        });
    }

    const searchToggle = document.querySelector('[data-search-toggle]');
    const searchForm = document.querySelector('[data-search-form]');
    const searchResults = document.querySelector('[data-search-results]');
    if (searchToggle && searchForm) {
        searchToggle.addEventListener('click', () => {
            const open = !searchForm.classList.contains('is-open');
            searchForm.classList.toggle('is-open', open);
            searchToggle.setAttribute('aria-expanded', String(open));
            searchToggle.setAttribute('aria-label', open ? 'Close product search' : 'Open product search');
            if (open) {
                searchForm.querySelector('input')?.focus();
            } else if (searchResults) {
                searchResults.hidden = true;
            }
        });
    }

    if (searchForm && searchResults) {
        const searchInput = searchForm.querySelector('input[name="q"]');
        let searchTimer;
        let searchRequest;

        function renderSearchResults(results, message = '') {
            searchResults.replaceChildren();
            if (message) {
                const status = document.createElement('p');
                status.className = 'savira-search-status';
                status.textContent = message;
                searchResults.append(status);
            } else {
                results.forEach((result) => {
                    const link = document.createElement('a');
                    link.className = 'savira-search-result';
                    link.href = result.url;
                    link.setAttribute('role', 'option');
                    const details = document.createElement('span');
                    details.className = 'savira-search-result-details';
                    const name = document.createElement('span');
                    name.className = 'savira-search-result-name';
                    name.textContent = result.name;
                    const category = document.createElement('span');
                    category.className = 'savira-search-result-category';
                    category.textContent = result.category;
                    details.append(name, category);
                    const price = document.createElement('span');
                    price.className = 'savira-search-result-price';
                    price.textContent = `₹${result.price}`;
                    link.append(details, price);
                    searchResults.append(link);
                });
                if (!results.length) {
                    const status = document.createElement('p');
                    status.className = 'savira-search-status';
                    status.textContent = 'No matching products found. Press Enter to search.';
                    searchResults.append(status);
                }
            }
            searchResults.hidden = false;
        }

        searchInput?.addEventListener('input', () => {
            window.clearTimeout(searchTimer);
            searchRequest?.abort();
            const query = searchInput.value.trim();
            if (query.length < 2) {
                searchResults.hidden = true;
                return;
            }
            searchTimer = window.setTimeout(async () => {
                searchRequest = new AbortController();
                try {
                    const endpoint = new URL(searchForm.dataset.suggestionsUrl, window.location.origin);
                    endpoint.searchParams.set('q', query);
                    const response = await fetch(endpoint, { signal: searchRequest.signal });
                    if (!response.ok) throw new Error('Search suggestions could not be loaded.');
                    const data = await response.json();
                    renderSearchResults(data.results);
                } catch (error) {
                    if (error.name === 'AbortError') return;
                    renderSearchResults([], 'Suggestions are unavailable. Press Enter to search.');
                }
            }, 180);
        });
    }

    const accountToggle = document.querySelector('[data-account-toggle]');
    const accountMenu = document.querySelector('[data-account-menu]');
    if (accountToggle && accountMenu) {
        accountToggle.addEventListener('click', () => {
            const open = accountMenu.hidden;
            accountMenu.hidden = !open;
            accountToggle.setAttribute('aria-expanded', String(open));
            accountToggle.setAttribute('aria-label', open ? 'Close account menu' : 'Open account menu');
        });
    }

    document.addEventListener('click', (event) => {
        if (searchForm && !searchForm.contains(event.target) && !searchToggle?.contains(event.target)) {
            searchForm.classList.remove('is-open');
            searchToggle?.setAttribute('aria-expanded', 'false');
            searchToggle?.setAttribute('aria-label', 'Open product search');
            if (searchResults) searchResults.hidden = true;
        }
        if (accountMenu && !accountMenu.contains(event.target) && !accountToggle?.contains(event.target)) {
            accountMenu.hidden = true;
            accountToggle?.setAttribute('aria-expanded', 'false');
            accountToggle?.setAttribute('aria-label', 'Open account menu');
        }
        if (navigation?.classList.contains('is-open') && !navigation.contains(event.target) && !menuToggle?.contains(event.target)) {
            navigation.classList.remove('is-open');
            menuToggle?.setAttribute('aria-expanded', 'false');
            menuToggle?.setAttribute('aria-label', 'Open navigation');
            if (menuToggle) menuToggle.innerHTML = '<i class="fa-solid fa-bars" aria-hidden="true"></i>';
        }
    });

    document.addEventListener('keydown', (event) => {
        if (event.key !== 'Escape') return;
        searchForm?.classList.remove('is-open');
        if (searchResults) searchResults.hidden = true;
        searchToggle?.setAttribute('aria-expanded', 'false');
        searchToggle?.setAttribute('aria-label', 'Open product search');
        if (accountMenu) accountMenu.hidden = true;
        accountToggle?.setAttribute('aria-expanded', 'false');
        accountToggle?.setAttribute('aria-label', 'Open account menu');
        navigation?.classList.remove('is-open');
        menuToggle?.setAttribute('aria-expanded', 'false');
        menuToggle?.setAttribute('aria-label', 'Open navigation');
        if (menuToggle) menuToggle.innerHTML = '<i class="fa-solid fa-bars" aria-hidden="true"></i>';
    });
});