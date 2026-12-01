/*
 * Click-to-load video. Nothing is requested from YouTube until the poster is
 * activated. Without this script the poster is a plain link to the video.
 * Delegated listeners and document$ keep it working with instant navigation.
 */
(function () {
  function poster(event) {
    return event.target.closest("[data-ael-video]");
  }

  function play(link) {
    var frame = document.createElement("iframe");
    frame.title = link.dataset.title;
    frame.allow = "autoplay; encrypted-media; fullscreen; picture-in-picture";
    frame.referrerPolicy = "strict-origin-when-cross-origin";
    frame.src =
      "https://www.youtube-nocookie.com/embed/" + link.dataset.aelVideo + "?autoplay=1";
    link.replaceWith(frame);
    frame.focus();
  }

  document.addEventListener("click", function (event) {
    var link = poster(event);
    var modified = event.ctrlKey || event.metaKey || event.shiftKey || event.altKey;
    if (!link || modified || event.button !== 0) return;
    event.preventDefault();
    play(link);
  });

  document.addEventListener("keydown", function (event) {
    var link = poster(event);
    if (!link || event.key !== " ") return;
    event.preventDefault();
    play(link);
  });

  document$.subscribe(function () {
    document.querySelectorAll("[data-ael-video]").forEach(function (link) {
      link.setAttribute("role", "button");
    });
  });
})();
