(function () {
	'use strict';

	var hero = document.querySelector('.hero-video');
	var overlay = document.querySelector('.hero-overlay');
	if (!hero || !overlay) return;

	var update = function () {
		var distance = Math.max(300, hero.offsetHeight * 0.5);
		var opacity = 1 - window.scrollY / distance;
		overlay.style.opacity = opacity > 0 ? opacity : 0;
	};

	window.addEventListener('scroll', update, { passive: true });
	window.addEventListener('resize', update);
	update();
})();
