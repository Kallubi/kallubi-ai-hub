(function () {
  try {
    var t = localStorage.getItem('kallubi_hub_theme');
    if (t === 'light' || t === 'dark') {
      document.documentElement.dataset.theme = t;
      var m = document.querySelector('meta[name="theme-color"]');
      if (m) m.setAttribute('content', t === 'light' ? '#F6F4EE' : '#08080a');
    }
  } catch (e) {}
})();
