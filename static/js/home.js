document.addEventListener('DOMContentLoaded', () => {
    const backToTop = document.querySelector('[data-back-to-top]');
    if (backToTop) {
        const updateBackToTop = () => {
            backToTop.classList.toggle('is-visible', window.scrollY > 560);
        };
        window.addEventListener('scroll', updateBackToTop, { passive: true });
        updateBackToTop();
        backToTop.addEventListener('click', () => {
            window.scrollTo({
                top: 0,
                behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
            });
        });
    }

    const carousel = document.querySelector('[data-carousel]');
    if (!carousel) return;

    const slides = Array.from(carousel.querySelectorAll('[data-slide]'));
    const dots = Array.from(carousel.querySelectorAll('[data-carousel-dot]'));
    const indexLabel = carousel.querySelector('[data-slide-index]');
    const progressBar = carousel.querySelector('[data-carousel-progress]');
    const previous = carousel.querySelector('[data-carousel-previous]');
    const next = carousel.querySelector('[data-carousel-next]');
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const AUTOPLAY_INTERVAL_MS = 4500;
    let activeSlide = 0;
    let timer;
    let isHovering = false;
    let isFocused = false;
    let touchStartX = null;

    function resetProgress() {
        if (!progressBar) return;
        progressBar.classList.remove('is-running', 'is-paused');
        void progressBar.offsetWidth;
        if (slides.length > 1 && !reducedMotion.matches) {
            progressBar.classList.add('is-running');
            if (isHovering || isFocused || document.hidden) {
                progressBar.classList.add('is-paused');
            }
        }
    }

    function showSlide(index) {
        activeSlide = (index + slides.length) % slides.length;
        slides.forEach((slide, slideIndex) => {
            const active = slideIndex === activeSlide;
            slide.classList.toggle('is-active', active);
            slide.setAttribute('aria-hidden', String(!active));
        });
        dots.forEach((dot, dotIndex) => {
            const active = dotIndex === activeSlide;
            dot.classList.toggle('is-active', active);
            dot.setAttribute('aria-pressed', String(active));
        });
        if (indexLabel) indexLabel.textContent = String(activeSlide + 1).padStart(2, '0');
        resetProgress();
    }

    function stopTimer() {
        window.clearInterval(timer);
        if (progressBar) progressBar.classList.add('is-paused');
    }

    function startTimer() {
        stopTimer();
        if (slides.length > 1 && !reducedMotion.matches && !isHovering && !isFocused && !document.hidden) {
            if (progressBar) progressBar.classList.remove('is-paused');
            timer = window.setInterval(() => showSlide(activeSlide + 1), AUTOPLAY_INTERVAL_MS);
        }
    }

    previous?.addEventListener('click', () => {
        showSlide(activeSlide - 1);
        startTimer();
    });
    next?.addEventListener('click', () => {
        showSlide(activeSlide + 1);
        startTimer();
    });
    dots.forEach((dot) => {
        dot.addEventListener('click', () => {
            showSlide(Number(dot.dataset.carouselDot));
            startTimer();
        });
    });

    carousel.addEventListener('keydown', (event) => {
        if (event.key === 'ArrowLeft') {
            showSlide(activeSlide - 1);
            startTimer();
        } else if (event.key === 'ArrowRight') {
            showSlide(activeSlide + 1);
            startTimer();
        }
    });
    carousel.addEventListener('touchstart', (event) => {
        if (event.touches.length === 1) {
            touchStartX = event.touches[0].clientX;
        }
    }, { passive: true });
    carousel.addEventListener('touchend', (event) => {
        if (touchStartX === null || event.changedTouches.length !== 1) return;
        const deltaX = event.changedTouches[0].clientX - touchStartX;
        touchStartX = null;
        if (Math.abs(deltaX) >= 40) {
            showSlide(deltaX < 0 ? activeSlide + 1 : activeSlide - 1);
            startTimer();
        }
    }, { passive: true });
    carousel.addEventListener('mouseenter', () => {
        isHovering = true;
        stopTimer();
    });
    carousel.addEventListener('mouseleave', () => {
        isHovering = false;
        startTimer();
    });
    carousel.addEventListener('focusin', () => {
        isFocused = true;
        stopTimer();
    });
    carousel.addEventListener('focusout', (event) => {
        if (!carousel.contains(event.relatedTarget)) {
            isFocused = false;
            startTimer();
        }
    });
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) stopTimer();
        else startTimer();
    });
    reducedMotion.addEventListener?.('change', startTimer);
    showSlide(0);
    startTimer();
});
