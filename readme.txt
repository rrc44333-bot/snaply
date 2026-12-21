after cloning 
go to vs code go to the folder what you have cloned and in terminal of vs code write "pip install -r requirements.txt"
go to app.py and run the file 
see in the terminal take the site ip address and paste it
sign up first or use email a@gmail.com,  password :123456  
if you have signed up then  log in

---

FRONTEND DETAILS

Tech & Architecture
- Templating: Server-rendered HTML5 using Flask / Jinja2 templates (templates/*.html) with zero additional frontend frameworks or build steps.
- Styling: Vanilla CSS3 (static/snaply.css) using CSS Custom Properties for design tokens, CSS Grid & Flexbox for responsive layouts across desktop, laptop, tablet, and mobile (<= 640px mobile navigation bar), and @media (prefers-reduced-motion: reduce) accessibility support.
- Client Interactivity: Vanilla ES5/ES6 JavaScript (static/snaply.js) plus Socket.IO Client 4.7.5 (CDN) in templates/bitching.html and templates/topic.html for real-time live topics, topic lifetime updates (+2 min per comment), and comments.

Design System
- Strict monochromatic palette: Cream (#F5EBD8), Black (#111111), and Orange (#F07835), with supporting shades derived strictly from these three colors.
- Light & Dark Mode: Dual theme support using html[data-theme="light" | "dark"], persisted in localStorage ("snaply-theme"), defaulting to system preference (prefers-color-scheme) on first visit, and initialized synchronously in <head> to prevent theme flash on load.

Frontend Features & Interactions
- Squash Theme Toggle (#themeToggle): Binary light/dark switch with compression-and-expansion animation across all 8 pages.
- Squash Binary Toggles: Press/release squash feedback on password visibility toggles (login/signup) and Follow/Following controls.
- Hold-to-Start Topic Button (templates/bitching.html): Requires pressing and holding (~950ms) via mouse, touch, or keyboard (Space/Enter) with live progress fill and cooldown protection to prevent accidental clicks or duplicate submissions.
- Magnetic Buttons (.magnetic-btn): Subtle pointer-tracking hover pull on desktop fine-pointer devices, automatically disabled on touch and reduced-motion environments.
- Sliding Followers / Following Pill (templates/followers.html, templates/following.html): Segmented connections switcher with a smoothly gliding active indicator pill.
- Expandable Search (templates/search.html): Compact search pill that smoothly expands on activation/focus and collapses via the clear/close button or Escape.

Frontend File Map
- static/snaply.css — Shared design tokens, light/dark themes, responsive shell, and component animations
- static/snaply.js — Shared theme persistence and UI interaction controllers
- templates/login.html — Login page (email/password + Google OAuth entry)
- templates/signup.html — Registration page with client-side validation
- templates/homescreen.html — Profile avatar upload, follower/following stats, and quick actions
- templates/search.html — Expandable user search and follow/unfollow list
- templates/followers.html & templates/following.html — Connections views with sliding pill navigation
- templates/bitching.html — Live topics composer (hold-to-start) and real-time topic feed
- templates/topic.html — Live topic thread with real-time comments and countdown timer

