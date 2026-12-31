/* 某一般路过的灵质空间 · 交互：主题、提示条、搜索筛选、灯箱、代码复制、目录高亮 */
(function () {
  "use strict";

  var root = document.documentElement;

  var store = {
    get: function (key) {
      try {
        return window.localStorage.getItem(key);
      } catch (error) {
        return null;
      }
    },
    set: function (key, value) {
      try {
        window.localStorage.setItem(key, value);
      } catch (error) {
        /* 本地文件或隐私模式下不可写时，静默降级 */
      }
    }
  };

  /* ------------------------------ 主题 ------------------------------ */

  var themeButton = document.getElementById("theme-toggle");

  function setTheme(theme) {
    var isDark = theme === "dark";
    root.setAttribute("data-theme", isDark ? "dark" : "light");
    if (themeButton) {
      var label = isDark ? "切换到浅色模式" : "切换到深色模式";
      themeButton.setAttribute("aria-label", label);
      themeButton.setAttribute("title", label);
    }
  }

  setTheme(root.getAttribute("data-theme") === "dark" ? "dark" : "light");

  if (themeButton) {
    themeButton.addEventListener("click", function () {
      var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      setTheme(next);
      store.set("shiguang-theme", next);
    });
  }

  if (window.matchMedia) {
    var colorScheme = window.matchMedia("(prefers-color-scheme: dark)");
    var followSystem = function (event) {
      if (!store.get("shiguang-theme")) {
        setTheme(event.matches ? "dark" : "light");
      }
    };
    if (colorScheme.addEventListener) {
      colorScheme.addEventListener("change", followSystem);
    } else if (colorScheme.addListener) {
      colorScheme.addListener(followSystem);
    }
  }

  /* --------------------------- 顶部样品提示条 --------------------------- */

  var banner = document.getElementById("demo-banner");
  var bannerClose = document.getElementById("demo-banner-close");

  if (banner) {
    if (store.get("shiguang-demo-dismissed") === "1") {
      banner.hidden = true;
    }
    if (bannerClose) {
      bannerClose.addEventListener("click", function () {
        banner.hidden = true;
        store.set("shiguang-demo-dismissed", "1");
      });
    }
  }

  /* ------------------------------ 工具函数 ------------------------------ */

  function isEditable(target) {
    if (!target || !(target instanceof Element)) {
      return false;
    }
    var tag = target.tagName;
    return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
  }

  function setPressed(buttons, activeFilter) {
    buttons.forEach(function (button) {
      var active = button.getAttribute("data-filter") === activeFilter;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", String(active));
    });
  }

  /* --------------------------- 文章搜索与标签筛选 --------------------------- */

  var archiveList = document.getElementById("archive-list");

  if (archiveList) {
    var archiveRows = Array.prototype.slice.call(archiveList.querySelectorAll(".archive-row"));
    var archiveFilters = document.getElementById("archive-filters");
    var archiveSearch = document.getElementById("archive-search");
    var archiveCount = document.getElementById("archive-count");
    var archiveEmpty = document.getElementById("archive-empty");
    var archiveReset = document.getElementById("archive-reset");
    var archiveButtons = archiveFilters
      ? Array.prototype.slice.call(archiveFilters.querySelectorAll("button[data-filter]"))
      : [];
    var activeTag = "all";
    var activeQuery = "";
    var totalPosts = archiveRows.length;
    var countUnit = archiveList.getAttribute("data-unit") || "篇文章";

    var applyArchiveFilters = function () {
      var needle = activeQuery.toLowerCase();
      var visible = 0;

      archiveRows.forEach(function (row) {
        var tags = (row.getAttribute("data-tags") || "").split("|");
        var haystack = (row.getAttribute("data-search") || "").toLowerCase();
        var matchesTag = activeTag === "all" || tags.indexOf(activeTag) !== -1;
        var matchesQuery = !needle || haystack.indexOf(needle) !== -1;
        var matches = matchesTag && matchesQuery;
        row.hidden = !matches;
        if (matches) {
          visible += 1;
        }
      });

      if (archiveCount) {
        archiveCount.textContent =
          visible === totalPosts && !needle && activeTag === "all"
            ? "共 " + totalPosts + " " + countUnit
            : "找到 " + visible + " / " + totalPosts + " " + countUnit;
      }
      if (archiveEmpty) {
        archiveEmpty.hidden = visible !== 0;
      }
      archiveList.hidden = visible === 0;
    };

    var setArchiveTag = function (tag) {
      activeTag = tag;
      setPressed(archiveButtons, tag);
      applyArchiveFilters();
    };

    if (archiveFilters) {
      archiveFilters.addEventListener("click", function (event) {
        var button = event.target.closest("button[data-filter]");
        if (!button) {
          return;
        }
        setArchiveTag(button.getAttribute("data-filter") || "all");
      });
    }

    if (archiveSearch) {
      archiveSearch.addEventListener("input", function () {
        activeQuery = archiveSearch.value.trim();
        applyArchiveFilters();
      });

      document.addEventListener("keydown", function (event) {
        if (
          event.key === "/" &&
          !event.ctrlKey &&
          !event.metaKey &&
          !event.altKey &&
          !isEditable(event.target)
        ) {
          event.preventDefault();
          archiveSearch.focus();
          if (archiveSearch.select) {
            archiveSearch.select();
          }
        }
      });
    }

    if (archiveReset) {
      archiveReset.addEventListener("click", function () {
        activeQuery = "";
        if (archiveSearch) {
          archiveSearch.value = "";
        }
        setArchiveTag("all");
        if (archiveSearch) {
          archiveSearch.focus();
        }
      });
    }

    var params = new URLSearchParams(window.location.search);
    var requestedTag = params.get("tag");
    if (
      requestedTag &&
      archiveButtons.some(function (button) {
        return button.getAttribute("data-filter") === requestedTag;
      })
    ) {
      activeTag = requestedTag;
      setPressed(archiveButtons, requestedTag);
    }
    var requestedQuery = params.get("q");
    if (requestedQuery && archiveSearch) {
      archiveSearch.value = requestedQuery;
      activeQuery = requestedQuery.trim();
    }
    applyArchiveFilters();
  }

  /* ------------------------------ 影像筛选 ------------------------------ */

  var galleryGrid = document.getElementById("gallery-grid");

  if (galleryGrid) {
    var galleryCards = Array.prototype.slice.call(galleryGrid.querySelectorAll(".photo-card"));
    var galleryFilters = document.getElementById("gallery-filters");
    var galleryEmpty = document.getElementById("gallery-empty");
    var galleryReset = document.getElementById("gallery-reset");
    var galleryButtons = galleryFilters
      ? Array.prototype.slice.call(galleryFilters.querySelectorAll("button[data-filter]"))
      : [];

    var applyGalleryFilter = function (category) {
      var visible = 0;
      galleryCards.forEach(function (card) {
        var matches = category === "all" || card.getAttribute("data-category") === category;
        card.hidden = !matches;
        if (matches) {
          visible += 1;
        }
      });
      galleryGrid.hidden = visible === 0;
      if (galleryEmpty) {
        galleryEmpty.hidden = visible !== 0;
      }
      setPressed(galleryButtons, category);
    };

    if (galleryFilters) {
      galleryFilters.addEventListener("click", function (event) {
        var button = event.target.closest("button[data-filter]");
        if (!button) {
          return;
        }
        applyGalleryFilter(button.getAttribute("data-filter") || "all");
      });
    }

    if (galleryReset) {
      galleryReset.addEventListener("click", function () {
        applyGalleryFilter("all");
      });
    }
  }

  /* ------------------------------ 图片灯箱 ------------------------------ */

  var lightbox = document.getElementById("lightbox");

  if (lightbox && typeof lightbox.showModal === "function") {
    var lightboxImage = document.getElementById("lightbox-image");
    var lightboxTitle = document.getElementById("lightbox-title");
    var lightboxCaption = document.getElementById("lightbox-caption");
    var lightboxCounter = document.getElementById("lightbox-counter");
    var lightboxClose = lightbox.querySelector(".lightbox-close");
    var lightboxPrev = lightbox.querySelector(".lightbox-prev");
    var lightboxNext = lightbox.querySelector(".lightbox-next");
    var lightboxShell = lightbox.querySelector(".lightbox-shell");
    var triggers = [];
    var currentIndex = 0;
    var lastTrigger = null;
    var touchStartX = null;

    var visibleTriggers = function () {
      return Array.prototype.slice
        .call(document.querySelectorAll("[data-lightbox]"))
        .filter(function (trigger) {
          return trigger.offsetParent !== null;
        });
    };

    var renderLightbox = function () {
      var trigger = triggers[currentIndex];
      if (!trigger) {
        return;
      }
      var sourceImage = trigger.querySelector("img");
      lightboxImage.src = trigger.getAttribute("data-full") || "";
      lightboxImage.alt = sourceImage ? sourceImage.alt : trigger.getAttribute("data-title") || "";
      lightboxTitle.textContent = trigger.getAttribute("data-title") || "";
      lightboxCaption.textContent = [
        trigger.getAttribute("data-meta"),
        trigger.getAttribute("data-caption")
      ]
        .filter(Boolean)
        .join(" · ");
      lightboxCounter.textContent =
        String(currentIndex + 1).padStart(2, "0") +
        " / " +
        String(triggers.length).padStart(2, "0");
      lightboxPrev.disabled = currentIndex === 0;
      lightboxNext.disabled = currentIndex === triggers.length - 1;
    };

    var stepLightbox = function (direction) {
      var nextIndex = currentIndex + direction;
      if (nextIndex < 0 || nextIndex >= triggers.length) {
        return;
      }
      currentIndex = nextIndex;
      renderLightbox();
    };

    var openLightbox = function (trigger) {
      triggers = visibleTriggers();
      currentIndex = triggers.indexOf(trigger);
      if (currentIndex < 0) {
        return;
      }
      lastTrigger = trigger;
      renderLightbox();
      document.body.classList.add("lightbox-open");
      lightbox.showModal();
    };

    document.addEventListener("click", function (event) {
      var trigger = event.target.closest("[data-lightbox]");
      if (!trigger) {
        return;
      }
      event.preventDefault();
      openLightbox(trigger);
    });

    lightboxClose.addEventListener("click", function () {
      lightbox.close();
    });
    lightboxPrev.addEventListener("click", function () {
      stepLightbox(-1);
    });
    lightboxNext.addEventListener("click", function () {
      stepLightbox(1);
    });

    lightbox.addEventListener("click", function (event) {
      if (event.target === lightbox || event.target === lightboxShell) {
        lightbox.close();
      }
    });

    lightbox.addEventListener("keydown", function (event) {
      if (event.key === "ArrowLeft") {
        event.preventDefault();
        stepLightbox(-1);
      } else if (event.key === "ArrowRight") {
        event.preventDefault();
        stepLightbox(1);
      }
    });

    lightbox.addEventListener(
      "touchstart",
      function (event) {
        if (event.touches.length === 1) {
          touchStartX = event.touches[0].clientX;
        }
      },
      { passive: true }
    );

    lightbox.addEventListener(
      "touchend",
      function (event) {
        if (touchStartX === null) {
          return;
        }
        var deltaX = event.changedTouches[0].clientX - touchStartX;
        touchStartX = null;
        if (Math.abs(deltaX) < 50) {
          return;
        }
        stepLightbox(deltaX > 0 ? -1 : 1);
      },
      { passive: true }
    );

    lightbox.addEventListener("close", function () {
      document.body.classList.remove("lightbox-open");
      lightboxImage.removeAttribute("src");
      if (lastTrigger && document.contains(lastTrigger)) {
        lastTrigger.focus({ preventScroll: true });
      }
    });
  }

  /* ------------------------------ 代码块复制 ------------------------------ */

  Array.prototype.slice.call(document.querySelectorAll(".prose pre")).forEach(function (pre) {
    var code = pre.querySelector("code");
    if (!code) {
      return;
    }

    var wrapper = document.createElement("div");
    wrapper.className = "code-block";

    var top = document.createElement("div");
    top.className = "code-top";

    var label = document.createElement("span");
    var languageMatch = /language-([A-Za-z0-9_+-]+)/.exec(code.className);
    label.textContent = languageMatch ? languageMatch[1] : "代码";

    var button = document.createElement("button");
    button.type = "button";
    button.className = "copy-code";
    button.textContent = "复制";
    button.setAttribute("aria-label", "复制代码");

    var originalParent = pre.parentNode;
    originalParent.insertBefore(wrapper, pre);
    wrapper.appendChild(top);
    top.appendChild(label);
    top.appendChild(button);
    wrapper.appendChild(pre);

    var resetTimer = null;

    var showButtonText = function (text) {
      button.textContent = text;
      window.clearTimeout(resetTimer);
      resetTimer = window.setTimeout(function () {
        button.textContent = "复制";
      }, 1800);
    };

    var fallbackCopy = function (text) {
      var textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.setAttribute("readonly", "");
      textarea.style.position = "fixed";
      textarea.style.opacity = "0";
      document.body.appendChild(textarea);
      textarea.select();
      var copied = false;
      try {
        copied = document.execCommand("copy");
      } catch (error) {
        copied = false;
      }
      textarea.remove();
      return copied;
    };

    button.addEventListener("click", function () {
      var text = code.innerText;
      var finish = function (copied) {
        showButtonText(copied ? "已复制" : "复制失败");
      };
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(
          function () {
            finish(true);
          },
          function () {
            finish(fallbackCopy(text));
          }
        );
      } else {
        finish(fallbackCopy(text));
      }
    });
  });

  /* ------------------------------ 目录高亮 ------------------------------ */

  var tocLinks = Array.prototype.slice.call(
    document.querySelectorAll('.toc a[href^="#section-"]')
  );

  if (tocLinks.length) {
    var headings = tocLinks
      .map(function (link) {
        return document.getElementById(link.getAttribute("href").slice(1));
      })
      .filter(Boolean);
    var updateToc = function () {
      if (!headings.length) {
        return;
      }
      var current = headings[0];
      var reachedBottom =
        window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 6;
      if (reachedBottom) {
        current = headings[headings.length - 1];
      } else {
        headings.forEach(function (heading) {
          if (heading.getBoundingClientRect().top <= 138) {
            current = heading;
          }
        });
      }
      tocLinks.forEach(function (link) {
        link.classList.toggle(
          "is-active",
          link.getAttribute("href") === "#" + current.id
        );
      });
    };
    var tocTicking = false;
    window.addEventListener(
      "scroll",
      function () {
        if (!tocTicking) {
          tocTicking = true;
          window.requestAnimationFrame(function () {
            tocTicking = false;
            updateToc();
          });
        }
      },
      { passive: true }
    );
    updateToc();
  }
})();
