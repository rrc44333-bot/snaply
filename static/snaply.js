/* ==========================================================================
   SNAPLY SHARED CLIENT INTERACTIONS
   - Theme persistence & squash-style switcher
   - Squash binary toggle feedback
   - Magnetic desktop buttons
   - Sliding Followers / Following pill navigation
   - Expandable search
   - Hold-to-start topic controller
   ========================================================================== */

(function () {
  'use strict';

  var THEME_KEY = 'snaply-theme';
  var SEG_FROM_KEY = 'snaply-seg-from';

  function prefersReducedMotion() {
    return Boolean(
      window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
    );
  }

  function triggerSquash(el) {
    if (!el || prefersReducedMotion()) return;
    el.classList.remove('is-squashing');
    void el.offsetWidth;
    el.classList.add('is-squashing');
    window.setTimeout(function () {
      el.classList.remove('is-squashing');
    }, 380);
  }

  /* ------------------------------------------------------------------
     1. THEME SWITCHER (Squash Toggle + localStorage + OS preference)
     ------------------------------------------------------------------ */
  function getCurrentTheme() {
    var attr = document.documentElement.getAttribute('data-theme');
    if (attr === 'dark' || attr === 'light') return attr;
    return (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches)
      ? 'dark'
      : 'light';
  }

  function applyTheme(theme, persist) {
    document.documentElement.setAttribute('data-theme', theme);
    document.documentElement.style.colorScheme = theme;
    if (persist) {
      try {
        localStorage.setItem(THEME_KEY, theme);
      } catch (e) {}
    }

    var toggle = document.getElementById('themeToggle');
    if (toggle) {
      var isDark = theme === 'dark';
      toggle.setAttribute('aria-pressed', isDark ? 'true' : 'false');
      toggle.setAttribute('aria-label', isDark ? 'Switch to light mode' : 'Switch to dark mode');
    }
  }

  function initThemeToggle() {
    var toggle = document.getElementById('themeToggle');
    applyTheme(getCurrentTheme(), false);

    // Enable smooth theme transitions only after initial frame
    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () {
        document.documentElement.classList.add('theme-ready');
      });
    });

    if (toggle) {
      toggle.addEventListener('click', function () {
        var next = getCurrentTheme() === 'dark' ? 'light' : 'dark';
        triggerSquash(toggle);
        applyTheme(next, true);
      });
    }

    // Respect OS theme updates only if user has not explicitly saved a preference
    if (window.matchMedia) {
      var mq = window.matchMedia('(prefers-color-scheme: dark)');
      var onSystemChange = function (event) {
        try {
          if (localStorage.getItem(THEME_KEY)) return;
        } catch (e) {}
        applyTheme(event.matches ? 'dark' : 'light', false);
      };
      if (typeof mq.addEventListener === 'function') {
        mq.addEventListener('change', onSystemChange);
      }
    }
  }

  /* ------------------------------------------------------------------
     2. SQUASH FEEDBACK FOR BINARY CONTROLS
     ------------------------------------------------------------------ */
  function initSquashControls() {
    document.querySelectorAll('[data-squash]').forEach(function (el) {
      el.addEventListener('click', function () {
        triggerSquash(el);
      });
    });
  }

  /* ------------------------------------------------------------------
     3. MAGNETIC BUTTONS (Desktop pointer-only, restrained offset)
     ------------------------------------------------------------------ */
  function initMagneticButtons() {
    if (prefersReducedMotion()) return;
    if (!window.matchMedia || !window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
      return;
    }

    var MAX_OFFSET = 6;
    var STRENGTH = 0.2;

    document.querySelectorAll('.magnetic-btn').forEach(function (btn) {
      btn.addEventListener('pointermove', function (event) {
        if (event.pointerType && event.pointerType !== 'mouse') return;
        if (btn.disabled || btn.classList.contains('is-holding')) return;

        var rect = btn.getBoundingClientRect();
        if (!rect.width || !rect.height) return;

        var dx = (event.clientX - (rect.left + rect.width / 2)) * STRENGTH;
        var dy = (event.clientY - (rect.top + rect.height / 2)) * STRENGTH;

        dx = Math.max(-MAX_OFFSET, Math.min(MAX_OFFSET, dx));
        dy = Math.max(-MAX_OFFSET, Math.min(MAX_OFFSET, dy));

        btn.classList.add('is-magnetic-active');
        btn.style.setProperty('--mag-x', dx.toFixed(2) + 'px');
        btn.style.setProperty('--mag-y', dy.toFixed(2) + 'px');
      });

      function resetMagnet() {
        btn.classList.remove('is-magnetic-active');
        btn.style.setProperty('--mag-x', '0px');
        btn.style.setProperty('--mag-y', '0px');
      }

      btn.addEventListener('pointerleave', resetMagnet);
      btn.addEventListener('blur', resetMagnet);
    });
  }

  /* ------------------------------------------------------------------
     4. SLIDING FOLLOWERS / FOLLOWING PILL NAVIGATION
     ------------------------------------------------------------------ */
  function initSegmentedNav() {
    var nav = document.querySelector('[data-seg-nav]');
    if (!nav) return;

    var items = Array.prototype.slice.call(nav.querySelectorAll('[data-seg-item]'));
    if (items.length < 2) return;

    function syncActiveIndex() {
      var activeIdx = items.findIndex(function (item) {
        return item.classList.contains('is-active');
      });
      if (activeIdx < 0) activeIdx = 0;
      nav.setAttribute('data-active-index', String(activeIdx));
      return activeIdx;
    }

    var currentIndex = syncActiveIndex();

    // If arriving after a direct URL load from the other tab without pre-slide
    try {
      var fromTab = sessionStorage.getItem(SEG_FROM_KEY);
      sessionStorage.removeItem(SEG_FROM_KEY);
      if (fromTab && !prefersReducedMotion()) {
        var fromIdx = items.findIndex(function (item) {
          return item.getAttribute('data-tab') === fromTab;
        });
        if (fromIdx >= 0 && fromIdx !== currentIndex) {
          nav.classList.add('no-transition');
          nav.setAttribute('data-active-index', String(fromIdx));
          void nav.offsetWidth;
          nav.classList.remove('no-transition');
          window.requestAnimationFrame(function () {
            nav.setAttribute('data-active-index', String(currentIndex));
          });
        }
      }
    } catch (e) {}

    items.forEach(function (item, idx) {
      item.addEventListener('click', function (event) {
        if (idx === currentIndex) {
          event.preventDefault();
          return;
        }
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) {
          return;
        }

        if (prefersReducedMotion()) {
          return;
        }

        event.preventDefault();
        var href = item.getAttribute('href');
        nav.setAttribute('data-active-index', String(idx));
        items.forEach(function (el, i) {
          el.classList.toggle('is-active', i === idx);
        });
        window.setTimeout(function () {
          window.location.href = href;
        }, 210);
      });
    });

    window.addEventListener('pageshow', function () {
      syncActiveIndex();
      items.forEach(function (item) {
        var isCurrent = item.getAttribute('aria-current') === 'page';
        item.classList.toggle('is-active', isCurrent);
      });
      syncActiveIndex();
    });
  }

  /* ------------------------------------------------------------------
     5. EXPANDABLE SEARCH
     ------------------------------------------------------------------ */
  function initExpandableSearch() {
    var shell = document.querySelector('[data-expandable-search]');
    if (!shell) return;

    var form = shell.querySelector('form');
    var input = shell.querySelector('input[name="q"]');
    var trigger = shell.querySelector('#searchTrigger');
    var clearBtn = shell.querySelector('#searchCollapseBtn');
    if (!form || !input) return;

    var hasServerQuery = shell.getAttribute('data-has-query') === 'true';

    function updateClearVisibility() {
      if (!clearBtn) return;
      var shouldShow = shell.classList.contains('is-expanded') || input.value.trim().length > 0 || hasServerQuery;
      clearBtn.classList.toggle('is-visible', shouldShow);
    }

    function expand(focusInput) {
      shell.classList.add('is-expanded');
      updateClearVisibility();
      if (focusInput) {
        input.focus();
      }
    }

    function collapse() {
      if (input.value.trim().length > 0 || hasServerQuery) return;
      shell.classList.remove('is-expanded');
      updateClearVisibility();
    }

    updateClearVisibility();

    if (trigger) {
      trigger.addEventListener('click', function () {
        if (shell.classList.contains('is-expanded') && input.value.trim().length > 0) {
          form.submit();
          return;
        }
        expand(true);
      });
    }

    input.addEventListener('focus', function () {
      expand(false);
    });

    input.addEventListener('input', updateClearVisibility);

    input.addEventListener('blur', function () {
      window.setTimeout(function () {
        if (document.activeElement !== clearBtn && document.activeElement !== trigger) {
          collapse();
        }
      }, 80);
    });

    input.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        if (hasServerQuery) {
          window.location.href = '/search';
          return;
        }
        input.value = '';
        input.blur();
        shell.classList.remove('is-expanded');
        updateClearVisibility();
      }
    });

    if (clearBtn) {
      clearBtn.addEventListener('click', function () {
        if (hasServerQuery) {
          window.location.href = '/search';
          return;
        }
        if (input.value.length > 0) {
          input.value = '';
          input.focus();
          updateClearVisibility();
        } else {
          input.blur();
          shell.classList.remove('is-expanded');
          updateClearVisibility();
        }
      });
    }
  }

  /* ------------------------------------------------------------------
     6. HOLD-TO-START TOPIC CONTROLLER
     ------------------------------------------------------------------ */
  function initHoldToStart() {
    var btn = document.getElementById('holdStartBtn');
    var form = document.getElementById('topicForm');
    var textEl = document.getElementById('topicText');
    var labelEl = document.getElementById('holdStartLabel');
    var hintEl = document.getElementById('holdHint');

    if (!btn || !form || !textEl) return;

    var HOLD_DURATION = 950;
    var COOLDOWN_DURATION = 750;
    var defaultLabel = labelEl ? labelEl.textContent : 'Hold to start';
    var defaultHint = hintEl ? hintEl.textContent : 'Press and hold for 1s to publish';

    var rafId = null;
    var startTime = 0;
    var isHolding = false;
    var isCoolingDown = false;
    var holdApproved = false;
    var activePointerId = null;

    function setProgress(ratio) {
      var clamped = Math.max(0, Math.min(1, ratio));
      btn.style.setProperty('--hold-progress', clamped.toFixed(4));
      btn.setAttribute('aria-valuenow', String(Math.round(clamped * 100)));
    }

    function showEmptyError() {
      if (hintEl) {
        hintEl.textContent = 'Write a topic first, then press and hold.';
        hintEl.classList.add('is-error');
      }
      if (!prefersReducedMotion()) {
        btn.classList.remove('is-shaking');
        void btn.offsetWidth;
        btn.classList.add('is-shaking');
      }
      textEl.focus();
    }

    function resetHint() {
      if (hintEl) {
        hintEl.textContent = defaultHint;
        hintEl.classList.remove('is-error');
      }
    }

    function cancelHold() {
      if (!isHolding) return;
      isHolding = false;
      activePointerId = null;
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId);
        rafId = null;
      }
      btn.classList.remove('is-holding');
      setProgress(0);
      if (labelEl && !isCoolingDown) {
        labelEl.textContent = defaultLabel;
      }
    }

    function completeHold() {
      isHolding = false;
      activePointerId = null;
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId);
        rafId = null;
      }
      setProgress(1);
      btn.classList.remove('is-holding');
      btn.classList.add('is-complete');
      if (labelEl) labelEl.textContent = 'Topic started!';
      resetHint();

      isCoolingDown = true;
      holdApproved = true;

      if (typeof form.requestSubmit === 'function') {
        form.requestSubmit();
      } else {
        form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
      }
      holdApproved = false;

      window.setTimeout(function () {
        btn.classList.remove('is-complete');
        setProgress(0);
        if (labelEl) labelEl.textContent = defaultLabel;
        isCoolingDown = false;
      }, COOLDOWN_DURATION);
    }

    function tick(now) {
      if (!isHolding) return;
      var elapsed = now - startTime;
      var ratio = elapsed / HOLD_DURATION;
      setProgress(ratio);

      if (ratio >= 1) {
        completeHold();
        return;
      }
      rafId = window.requestAnimationFrame(tick);
    }

    function beginHold(pointerId) {
      if (isHolding || isCoolingDown) return;
      if (!textEl.value.trim()) {
        showEmptyError();
        return;
      }

      resetHint();
      btn.style.setProperty('--mag-x', '0px');
      btn.style.setProperty('--mag-y', '0px');
      btn.classList.remove('is-magnetic-active');

      isHolding = true;
      activePointerId = pointerId !== undefined ? pointerId : null;
      startTime = performance.now();
      btn.classList.add('is-holding');
      if (labelEl) labelEl.textContent = 'Keep holding...';
      rafId = window.requestAnimationFrame(tick);
    }

    textEl.addEventListener('input', function () {
      if (textEl.value.trim()) {
        resetHint();
      }
    });

    // Gate form submission so plain click / Enter never bypasses hold-to-start
    form.addEventListener('submit', function (event) {
      if (!holdApproved) {
        event.preventDefault();
        event.stopImmediatePropagation();
        if (!textEl.value.trim()) {
          showEmptyError();
        } else if (hintEl) {
          hintEl.textContent = 'Hold the button for 1s to start your topic.';
          hintEl.classList.add('is-error');
        }
      }
    }, true);

    btn.addEventListener('click', function (event) {
      if (!holdApproved) {
        event.preventDefault();
      }
    });

    btn.addEventListener('pointerdown', function (event) {
      if (event.pointerType === 'mouse' && event.button !== 0) return;
      beginHold(event.pointerId);
    });

    btn.addEventListener('pointerleave', function () {
      if (isHolding) cancelHold();
    });

    window.addEventListener('pointerup', function (event) {
      if (isHolding && (activePointerId === null || event.pointerId === activePointerId)) {
        cancelHold();
      }
    });

    window.addEventListener('pointercancel', function () {
      if (isHolding) cancelHold();
    });

    btn.addEventListener('keydown', function (event) {
      if (event.key === ' ' || event.key === 'Enter') {
        event.preventDefault();
        if (!event.repeat) {
          beginHold(null);
        }
      }
    });

    btn.addEventListener('keyup', function (event) {
      if (event.key === ' ' || event.key === 'Enter') {
        event.preventDefault();
        cancelHold();
      }
    });

    btn.addEventListener('blur', cancelHold);
  }

  /* ------------------------------------------------------------------
     BOOT
     ------------------------------------------------------------------ */
  document.addEventListener('DOMContentLoaded', function () {
    initThemeToggle();
    initSquashControls();
    initMagneticButtons();
    initSegmentedNav();
    initExpandableSearch();
    initHoldToStart();
  });
})();
