/*
 * Navigation behaviour for the TITAN website.
 *
 * Both menus are native <details> elements, so they open, close and work
 * with a keyboard without this script. It only adds the expected
 * conveniences: Escape closes an open menu, clicking or tabbing elsewhere
 * closes it, and the page behind the full-screen mobile menu does not scroll.
 */
(function () {
  "use strict";

  const menus = Array.from(document.querySelectorAll("details[data-menu]"));
  const mobileMenu = document.querySelector(".nav-mobile");

  document.addEventListener("click", function (event) {
    menus.forEach(function (menu) {
      if (menu.open && !menu.contains(event.target)) {
        menu.open = false;
      }
    });
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") {
      return;
    }
    menus.forEach(function (menu) {
      if (menu.open) {
        menu.open = false;
        menu.querySelector("summary").focus();
      }
    });
  });

  // Close a menu when keyboard focus moves to something outside it. A null
  // relatedTarget means focus left via a mouse click, which the click
  // handler above already covers.
  menus.forEach(function (menu) {
    menu.addEventListener("focusout", function (event) {
      if (event.relatedTarget && !menu.contains(event.relatedTarget)) {
        menu.open = false;
      }
    });
  });

  if (mobileMenu) {
    mobileMenu.addEventListener("toggle", function () {
      document.documentElement.classList.toggle("menu-open", mobileMenu.open);
    });
  }
})();

/*
 * Browsers won't run the homepage animation's modules from pages opened
 * straight from disk (the zipped preview), so say so where the animation's
 * stage name would otherwise appear. The single-file preview isn't affected.
 */
(function () {
  "use strict";

  const stage = document.getElementById("molecular-stage");
  if (stage && window.location.protocol === "file:") {
    stage.textContent = "Animation plays on the live site and in the single-file preview";
  }
})();

/*
 * Full-size figure viewer.
 *
 * Each figure is a link to its own image (a[data-lightbox]), so without this
 * script a click just opens the image. With it, the image opens in a modal
 * <dialog> with its caption. The dialog closes with Escape (native), the
 * Close button, or a click on the dimmed backdrop.
 */
(function () {
  "use strict";

  const links = Array.from(document.querySelectorAll("a[data-lightbox]"));
  if (!links.length || typeof HTMLDialogElement !== "function") {
    return;
  }

  const dialog = document.createElement("dialog");
  dialog.className = "lightbox";
  dialog.setAttribute("aria-label", "Figure");

  const image = document.createElement("img");
  image.alt = "";

  const bar = document.createElement("div");
  bar.className = "lightbox-bar";

  const caption = document.createElement("p");
  caption.className = "lightbox-caption";

  const closeButton = document.createElement("button");
  closeButton.type = "button";
  closeButton.className = "lightbox-close";
  closeButton.textContent = "Close";

  bar.append(caption, closeButton);
  dialog.append(image, bar);
  document.body.append(dialog);

  links.forEach(function (link) {
    link.addEventListener("click", function (event) {
      // Let modified clicks (new tab, download) behave as normal links.
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
        return;
      }
      event.preventDefault();
      const figure = link.closest("figure");
      const figcaption = figure ? figure.querySelector("figcaption") : null;
      const thumbnail = link.querySelector("img");
      image.src = link.href;
      image.alt = thumbnail ? thumbnail.alt : "";
      caption.textContent = figcaption ? figcaption.textContent.replace(/\s+/g, " ").trim() : "";
      dialog.showModal();
      document.documentElement.classList.add("lightbox-open");
    });
  });

  closeButton.addEventListener("click", function () {
    dialog.close();
  });

  // A click on the dialog element itself (not its contents) is a click on
  // the backdrop, since the dialog has no padding of its own.
  dialog.addEventListener("click", function (event) {
    if (event.target === dialog) {
      dialog.close();
    }
  });

  dialog.addEventListener("close", function () {
    document.documentElement.classList.remove("lightbox-open");
    image.removeAttribute("src");
  });
})();
