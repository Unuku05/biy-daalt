(function () {
    document.querySelectorAll('[data-product-gallery]').forEach(function (gallery) {
        var view = gallery.querySelector('.product-gallery-view');
        var image = gallery.querySelector('.product-gallery-image');
        var thumbnails = gallery.querySelectorAll('[data-image-src]');

        function setZoom(zoomed) {
            view.classList.toggle('is-zoomed', zoomed);
            view.setAttribute('aria-pressed', String(zoomed));
            if (!zoomed) image.style.transformOrigin = '50% 50%';
        }

        view.addEventListener('pointerenter', function (event) {
            if (event.pointerType === 'mouse') setZoom(true);
        });
        view.addEventListener('pointermove', function (event) {
            if (!view.classList.contains('is-zoomed')) return;
            var bounds = view.getBoundingClientRect();
            var x = Math.max(0, Math.min(100, (event.clientX - bounds.left) / bounds.width * 100));
            var y = Math.max(0, Math.min(100, (event.clientY - bounds.top) / bounds.height * 100));
            image.style.transformOrigin = x + '% ' + y + '%';
        });
        view.addEventListener('pointerleave', function () { setZoom(false); });
        view.addEventListener('blur', function () { setZoom(false); });
        view.addEventListener('click', function (event) {
            if (event.detail === 0 || !window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
                setZoom(!view.classList.contains('is-zoomed'));
            }
        });
        view.addEventListener('keydown', function (event) {
            if (event.key === 'Escape') setZoom(false);
        });

        thumbnails.forEach(function (thumbnail) {
            thumbnail.addEventListener('click', function () {
                setZoom(false);
                image.src = thumbnail.dataset.imageSrc;
                image.alt = thumbnail.dataset.imageAlt;
                thumbnails.forEach(function (item) {
                    item.setAttribute('aria-pressed', String(item === thumbnail));
                });
            });
        });
    });
}());
