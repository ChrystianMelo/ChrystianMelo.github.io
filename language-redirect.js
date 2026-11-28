(() => {
  const supportedHomePaths = new Set(['/', '/index.html']);
  if (!supportedHomePaths.has(window.location.pathname)) return;

  const normalizeLanguage = (language) => {
    if (typeof language !== 'string') return null;

    const normalized = language.trim().toLowerCase().replace('_', '-');
    if (normalized === 'pt' || normalized.startsWith('pt-')) return 'pt-BR';
    if (normalized === 'en' || normalized.startsWith('en-')) return 'en';
    return null;
  };

  let storedLanguage = null;
  try {
    storedLanguage = normalizeLanguage(localStorage.getItem('portfolio-language'));
  } catch {
    // Storage can be unavailable in strict privacy modes; browser preferences remain usable.
  }

  const browserLanguages = Array.isArray(navigator.languages) && navigator.languages.length
    ? navigator.languages
    : [navigator.language];
  const preferredLanguage = storedLanguage
    || browserLanguages.map(normalizeLanguage).find(Boolean)
    || 'en';

  if (preferredLanguage === 'pt-BR') {
    window.location.replace(`/pt-br/${window.location.hash}`);
  }
})();
