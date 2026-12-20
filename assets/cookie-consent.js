(function () {
  var key = 'plefir_cookie_consent';
  var banner = document.getElementById('cookie-banner');
  if (!banner) return;

  var accepted = false;
  try {
    accepted = window.localStorage.getItem(key) === 'accepted';
  } catch (error) {
    accepted = false;
  }

  if (!accepted) {
    banner.hidden = false;
  }

  banner.addEventListener('click', function (event) {
    var button = event.target.closest('[data-cookie-accept]');
    if (!button) return;
    try {
      window.localStorage.setItem(key, 'accepted');
    } catch (error) {
      return;
    }
    banner.hidden = true;
  });
})();
