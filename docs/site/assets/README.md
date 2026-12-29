# Documentation Assets

This folder holds the static assets used by the documentation site (`docs/site`).

## Contents
- `css/` – stylesheets for the static site. Keep them synchronized with the theme in `docs/site/_layouts`.
- `js/` – support scripts for search widgets, navigation helpers, and interactive front-end behavior. Avoid editing them unless you know the site layout (check `docs/site/_layouts/default.html`).
- `img/` – shared images, icons, and diagrams referenced by `docs/` markdown. When adding new assets, document their purpose in the relevant guide.

## Maintenance notes
- These assets are consumed by the Jekyll site configuration in `docs/site/_config.yml`.
- The `docs` CMake target only generates Doxygen API pages in `build/api/html` and does not process these assets.
- Treat this README as the orientation point before touching CSS/JS/Images so you can update relevant guides simultaneously.
