(function () {
  var nav = document.querySelector(".tag-nav");
  if (!nav) return;
  var links = Array.prototype.slice.call(nav.querySelectorAll(".tag-link"));
  var chipLinks = Array.prototype.slice.call(document.querySelectorAll(".articles-list .tag-chip"));
  var cards = Array.prototype.slice.call(document.querySelectorAll(".article-card"));
  var list = cards.length ? cards[0].parentNode : null;
  if (list) {
    cards.sort(function (a, b) {
      var pinnedA = a.classList.contains("is-pinned") ? 1 : 0;
      var pinnedB = b.classList.contains("is-pinned") ? 1 : 0;
      if (pinnedA !== pinnedB) return pinnedB - pinnedA;
      var da = a.getAttribute("data-date") || "";
      var db = b.getAttribute("data-date") || "";
      return db.localeCompare(da);
    });
    cards.forEach(function (card) { list.appendChild(card); });
  }

  function normalizeTag(value) {
    return links.some(function (link) {
      return link.getAttribute("data-tag") === value;
    }) ? value : "all";
  }

  function applyTag(value) {
    var active = normalizeTag(value);
    links.forEach(function (link) {
      var isActive = link.getAttribute("data-tag") === active;
      link.classList.toggle("is-active", isActive);
      if (isActive) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    });
    cards.forEach(function (card) {
      var tags = (card.getAttribute("data-tags") || "").split(/\s+/).filter(Boolean);
      card.hidden = active !== "all" && tags.indexOf(active) === -1;
    });
    return active;
  }

  function tagFromLink(link) {
    var declared = link.getAttribute("data-tag");
    if (declared) return declared;
    var match = (link.getAttribute("href") || "").match(/[?&]tag=([^&#]+)/);
    return match ? decodeURIComponent(match[1]) : "all";
  }

  function onTagClick(link) {
    return function (event) {
      if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      var tag = applyTag(tagFromLink(link));
      if (window.history && window.history.pushState) {
        window.history.pushState({ tag: tag }, "", link.href);
      } else {
        window.location.href = link.href;
      }
    };
  }

  var params = new URLSearchParams(window.location.search);
  applyTag(params.get("tag") || "all");

  links.forEach(function (link) {
    link.addEventListener("click", onTagClick(link));
  });
  chipLinks.forEach(function (link) {
    link.addEventListener("click", onTagClick(link));
  });

  window.addEventListener("popstate", function () {
    var search = new URLSearchParams(window.location.search);
    applyTag(search.get("tag") || "all");
  });
})();
