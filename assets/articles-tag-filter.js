(function () {
  var nav = document.querySelector(".tag-nav");
  if (!nav) return;
  var links = Array.prototype.slice.call(nav.querySelectorAll(".tag-link"));
  var cards = Array.prototype.slice.call(document.querySelectorAll(".article-card"));
  var params = new URLSearchParams(window.location.search);
  var requested = params.get("tag") || "all";
  var active = links.some(function (link) { return link.getAttribute("data-tag") === requested; }) ? requested : "all";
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
})();
