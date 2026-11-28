const menuToggle = document.querySelector('.menu-toggle');
const navigation = document.querySelector('#primary-menu');
const year = document.querySelector('#year');
const languageLinks = document.querySelectorAll('[data-language]');

function setMenuState(isOpen) {
  if (!menuToggle || !navigation) return;

  navigation.classList.toggle('is-open', isOpen);
  menuToggle.classList.toggle('is-open', isOpen);
  menuToggle.setAttribute('aria-expanded', String(isOpen));
  const menuLabel = menuToggle.querySelector('.sr-only');
  if (menuLabel) {
    menuLabel.textContent = isOpen
      ? document.body.dataset.menuCloseLabel
      : document.body.dataset.menuOpenLabel;
  }
  document.body.classList.toggle('menu-open', isOpen);
}

menuToggle?.addEventListener('click', () => {
  const isOpen = menuToggle.getAttribute('aria-expanded') === 'true';
  setMenuState(!isOpen);
});

navigation?.addEventListener('click', (event) => {
  if (event.target.closest('a')) setMenuState(false);
});

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') {
    setMenuState(false);
    menuToggle?.focus();
  }
});

window.addEventListener('resize', () => {
  if (window.matchMedia('(min-width: 761px)').matches) setMenuState(false);
});

if (year) year.textContent = new Date().getFullYear();

languageLinks.forEach((link) => {
  link.addEventListener('click', (event) => {
    try {
      localStorage.setItem('portfolio-language', link.dataset.language);
    } catch {
      // The language link still works when storage is unavailable.
    }

    if (link.dataset.preserveHash !== 'true' || !window.location.hash) return;

    const destination = new URL(link.href, window.location.href);
    destination.hash = window.location.hash;
    event.preventDefault();

    if (destination.href !== window.location.href) {
      window.location.assign(destination.href);
    }
  });
});
