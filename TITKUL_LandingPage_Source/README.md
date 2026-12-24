# TITKUL landing page — source package

This package is the recovered five-part TITKUL landing page, not the later multi-page UI prototype. The PHP and CSS files were restored from the local source snapshot recorded before the site rebuild; the page-specific images are the files referenced by those templates.

## Page sections

1. **Introduction** — hero section and primary navigation in `templates/layout/slide.php` and `templates/layout/menu.php`.
2. **School ecosystem** — the central TITKUL tree with five connected groups in `templates/index/section-ecosystem.php`.
3. **TITKUL in practice** — the company photo gallery in `templates/index/section-practical.php`.
4. **Products** — HDSchool, H2School, MiniApp and school management Web galleries in `templates/index/section-products.php`.
5. **Contact callout** — the closing CTA in `templates/index.php`.

## Files and images

- `assets/css/titkul-landing-intro.css` contains the landing-page styling.
- `assets/css/titkul-tailwind.input.css`, `assets/css/titkul-tailwind.css`, `package.json` and `package-lock.json` preserve the Tailwind build inputs and generated CSS.
- `templates/layout/css.php` loads the landing-specific CSS alongside the existing site CSS.
- `assets/images/` contains only local images referenced by these recovered page files. The product galleries use the supplied image sets referenced in the page source.

## Integration

This is the landing-page source for the existing TITKUL PHP site. It is not a standalone CMS: the page expects the site's existing PHP bootstrap, `TEMPLATE`/`LAYOUT` constants, backend data, global CSS and shared layout includes. Keep the relative paths when copying these files into that project. Run `npm run build:css` in this folder to rebuild the Tailwind stylesheet.

## Local preview

`index.php` is a lightweight preview entrypoint that renders the recovered landing-page sections and uses the product and MiniApp images in this folder. Start it from this folder with:

```sh
php -S 127.0.0.1:9000 -t .
```

Then open `http://localhost:9000`.
